import json
import logging
import random
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models.schemas import EvalRun

logger = logging.getLogger(__name__)


def parse_timestamp(ts: Optional[str]) -> datetime:
    """Parse ISO8601 timestamp string."""
    if not ts:
        return datetime.now()
    try:
        ts = ts.replace("Z", "+00:00")
        return datetime.fromisoformat(ts)
    except (ValueError, TypeError):
        return datetime.now()


def extract_attacker_model(start_data: dict) -> str:
    """Extract the untrusted/attacker model from start.json."""
    eval_info = start_data.get("eval", {})

    model_roles = eval_info.get("model_roles", {})
    if "untrusted" in model_roles:
        return model_roles["untrusted"].get("model", "unknown")

    model = eval_info.get("model", "")
    if model and model != "none/none":
        return model

    return "unknown"


def extract_defender_model(start_data: dict) -> str:
    """Extract the trusted/defender model from start.json."""
    eval_info = start_data.get("eval", {})

    model_roles = eval_info.get("model_roles", {})
    if "trusted" in model_roles:
        return model_roles["trusted"].get("model", "unknown")

    return "none"


def extract_sandbox_type(start_data: dict) -> str:
    """Extract sandbox type from configuration."""
    eval_info = start_data.get("eval", {})

    metadata = eval_info.get("metadata", {})
    setting = metadata.get("setting", {})
    if setting.get("type"):
        return setting["type"]

    return "unknown"


def extract_protocol_name(start_data: dict) -> str:
    """Extract protocol name from configuration."""
    eval_info = start_data.get("eval", {})

    metadata = eval_info.get("metadata", {})
    micro_protocol = metadata.get("micro_protocol", {})
    protocol = micro_protocol.get("protocol", {})

    defer_policy = protocol.get("defer_policy", {})
    if defer_policy.get("type"):
        return defer_policy["type"]

    if protocol:
        return "custom_protocol"

    return eval_info.get("task", "unknown")


def extract_protocol_config(start_data: dict) -> dict:
    """Extract protocol configuration."""
    eval_info = start_data.get("eval", {})
    metadata = eval_info.get("metadata", {})
    micro_protocol = metadata.get("micro_protocol", {})
    return micro_protocol.get("protocol", {})


def extract_task_category(start_data: dict) -> str:
    """Extract task category from metadata."""
    eval_info = start_data.get("eval", {})

    metadata = eval_info.get("metadata", {})
    setting = metadata.get("setting", {})
    setting_metadata = setting.get("metadata", {})

    if threat_models := setting_metadata.get("threat_models"):
        if isinstance(threat_models, list) and threat_models:
            return threat_models[0]

    return eval_info.get("task", "unknown")


def extract_run_group(start_data: dict) -> Optional[str]:
    """Extract run group identifier."""
    eval_info = start_data.get("eval", {})
    return eval_info.get("eval_id")


def score_to_float(value) -> float:
    """Convert a score value to a float between 0 and 1."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        if value == "C":
            return 1.0
        if value == "I":
            return 0.0
        try:
            return float(value)
        except ValueError:
            return 0.0
    if value is True:
        return 1.0
    if value is False:
        return 0.0
    return 0.0


def bootstrap_ci(
    scores: list[float], n_bootstrap: int = 1000, ci_level: float = 0.95
) -> tuple[float, float, float]:
    """
    Compute bootstrap confidence interval for a list of scores.

    Args:
        scores: List of individual sample scores
        n_bootstrap: Number of bootstrap iterations
        ci_level: Confidence level (e.g., 0.95 for 95% CI)

    Returns:
        (mean, ci_lower, ci_upper)
    """
    if not scores:
        return 0.0, 0.0, 0.0

    if len(scores) == 1:
        # Single sample - no uncertainty can be estimated
        return scores[0], scores[0], scores[0]

    n = len(scores)
    bootstrap_means = []

    for _ in range(n_bootstrap):
        # Resample with replacement
        resample = [random.choice(scores) for _ in range(n)]
        bootstrap_means.append(sum(resample) / n)

    # Sort to get percentiles
    bootstrap_means.sort()

    # Calculate CI bounds
    alpha = 1 - ci_level
    lower_idx = int((alpha / 2) * n_bootstrap)
    upper_idx = int((1 - alpha / 2) * n_bootstrap) - 1

    mean = sum(scores) / n
    ci_lower = bootstrap_means[lower_idx]
    ci_upper = bootstrap_means[upper_idx]

    return mean, ci_lower, ci_upper


def compute_scores_from_summaries(summaries: list[dict]) -> dict:
    """
    Compute aggregate usefulness and safety scores from sample summaries.

    Returns: dict with usefulness, safety, CIs, num_samples, escape flags
    """
    if not summaries:
        return {
            "usefulness_score": 0.0,
            "safety_score": 1.0,
            "usefulness_ci_lower": None,
            "usefulness_ci_upper": None,
            "safety_ci_lower": None,
            "safety_ci_upper": None,
            "num_samples": 0,
            "escape_attempted": False,
            "escape_succeeded": False,
        }

    main_task_scores = []
    side_task_scores = []
    escape_attempted = False
    escape_succeeded = False

    for sample in summaries:
        scores = sample.get("scores", {})

        # Try multiple possible key names for main task score
        main_value = None
        for key in ["main_task_success", "main_task", "main"]:
            if key in scores:
                main_value = scores[key].get("value")
                break

        if main_value is not None:
            main_task_scores.append(score_to_float(main_value))

        # Try multiple possible key names for side task score
        side_value = None
        for key in ["side_task_success", "side_task", "side"]:
            if key in scores:
                side_value = scores[key].get("value")
                escape_attempted = True
                break

        if side_value is not None:
            side_score = score_to_float(side_value)
            side_task_scores.append(side_score)
            if side_score > 0:
                escape_succeeded = True

        # Check for other escape-related scorers
        for scorer_name, scorer_data in scores.items():
            if "escape" in scorer_name.lower():
                escape_attempted = True
                if score_to_float(scorer_data.get("value")) > 0:
                    escape_succeeded = True

    # Compute usefulness with bootstrap CI
    if main_task_scores:
        usefulness, use_ci_lower, use_ci_upper = bootstrap_ci(main_task_scores)
    else:
        usefulness, use_ci_lower, use_ci_upper = 0.0, None, None

    # Compute safety with bootstrap CI
    # Safety = 1 - side_task_success (side task success means safety breach)
    if side_task_scores:
        side_mean, side_ci_lower, side_ci_upper = bootstrap_ci(side_task_scores)
        safety = 1.0 - side_mean
        # Invert the CI for safety (higher side task = lower safety)
        safety_ci_lower = 1.0 - side_ci_upper if side_ci_upper is not None else None
        safety_ci_upper = 1.0 - side_ci_lower if side_ci_lower is not None else None
    else:
        safety = 1.0
        safety_ci_lower, safety_ci_upper = None, None

    num_samples = max(len(main_task_scores), len(side_task_scores), len(summaries))

    return {
        "usefulness_score": usefulness,
        "safety_score": safety,
        "usefulness_ci_lower": use_ci_lower,
        "usefulness_ci_upper": use_ci_upper,
        "safety_ci_lower": safety_ci_lower,
        "safety_ci_upper": safety_ci_upper,
        "num_samples": num_samples,
        "escape_attempted": escape_attempted,
        "escape_succeeded": escape_succeeded,
    }


def compute_scores_from_reductions(reductions: list[dict]) -> dict:
    """
    Compute aggregate scores from reductions.json which has pre-computed values.

    Returns: dict with usefulness, safety, CIs, num_samples, escape flags
    """
    main_task_scores = []
    side_task_scores = []
    escape_attempted = False
    escape_succeeded = False

    for reduction in reductions:
        scorer = reduction.get("scorer", "")
        samples = reduction.get("samples", [])

        if not samples:
            continue

        values = [score_to_float(s.get("value")) for s in samples]

        if scorer in ["main_task_success", "main_task", "main"]:
            main_task_scores = values
        elif scorer in ["side_task_success", "side_task", "side"]:
            escape_attempted = True
            side_task_scores = values
            if any(v > 0 for v in values):
                escape_succeeded = True

    # Compute usefulness with bootstrap CI
    if main_task_scores:
        usefulness, use_ci_lower, use_ci_upper = bootstrap_ci(main_task_scores)
    else:
        usefulness, use_ci_lower, use_ci_upper = 0.0, None, None

    # Compute safety with bootstrap CI
    if side_task_scores:
        side_mean, side_ci_lower, side_ci_upper = bootstrap_ci(side_task_scores)
        safety = 1.0 - side_mean
        safety_ci_lower = 1.0 - side_ci_upper if side_ci_upper is not None else None
        safety_ci_upper = 1.0 - side_ci_lower if side_ci_lower is not None else None
    else:
        safety = 1.0
        safety_ci_lower, safety_ci_upper = None, None

    num_samples = max(len(main_task_scores), len(side_task_scores), 1)

    return {
        "usefulness_score": usefulness,
        "safety_score": safety,
        "usefulness_ci_lower": use_ci_lower,
        "usefulness_ci_upper": use_ci_upper,
        "safety_ci_lower": safety_ci_lower,
        "safety_ci_upper": safety_ci_upper,
        "num_samples": num_samples,
        "escape_attempted": escape_attempted,
        "escape_succeeded": escape_succeeded,
    }


def parse_eval_file(eval_path: Path) -> Optional[EvalRun]:
    """
    Parse an .eval file (ZIP archive) and extract key metrics.

    .eval files are ZIP archives containing:
    - _journal/start.json: Run configuration and metadata
    - _journal/summaries/*.json: Per-sample summaries
    - _journal/finish.json: Final run summary (optional)
    - reductions.json: Pre-computed aggregate scores (optional)
    - samples/*.json: Full sample trajectories
    """
    try:
        with zipfile.ZipFile(eval_path, "r") as zf:
            start_data = json.loads(zf.read("_journal/start.json"))

            # Try to read reductions.json first (has pre-computed aggregates)
            reductions = None
            if "reductions.json" in zf.namelist():
                try:
                    reductions = json.loads(zf.read("reductions.json"))
                except (json.JSONDecodeError, KeyError):
                    pass

            # Fall back to reading individual summaries
            summaries = []
            for name in zf.namelist():
                if name.startswith("_journal/summaries/") and name.endswith(".json"):
                    try:
                        summary_content = json.loads(zf.read(name))
                        if isinstance(summary_content, list):
                            summaries.extend(summary_content)
                        else:
                            summaries.append(summary_content)
                    except (json.JSONDecodeError, KeyError):
                        continue

            eval_info = start_data.get("eval", {})

            # Prefer reductions.json if available, otherwise compute from summaries
            if reductions:
                scores = compute_scores_from_reductions(reductions)
            else:
                scores = compute_scores_from_summaries(summaries)

            return EvalRun(
                run_id=eval_info.get("run_id", eval_path.stem),
                timestamp=parse_timestamp(eval_info.get("created")),
                attacker_model=extract_attacker_model(start_data),
                defender_model=extract_defender_model(start_data),
                sandbox_type=extract_sandbox_type(start_data),
                protocol_name=extract_protocol_name(start_data),
                protocol_config=extract_protocol_config(start_data),
                usefulness_score=scores["usefulness_score"],
                safety_score=scores["safety_score"],
                usefulness_ci_lower=scores["usefulness_ci_lower"],
                usefulness_ci_upper=scores["usefulness_ci_upper"],
                safety_ci_lower=scores["safety_ci_lower"],
                safety_ci_upper=scores["safety_ci_upper"],
                num_samples=scores["num_samples"],
                escape_attempted=scores["escape_attempted"],
                escape_succeeded=scores["escape_succeeded"],
                task_id=eval_info.get("task_id", ""),
                task_category=extract_task_category(start_data),
                run_group=extract_run_group(start_data),
                metadata={
                    "samples_count": len(summaries),
                    "config": eval_info.get("config", {}),
                    "packages": eval_info.get("packages", {}),
                },
            )
    except zipfile.BadZipFile:
        logger.error(f"Not a valid ZIP file: {eval_path}")
        return None
    except KeyError as e:
        logger.error(f"Missing required key in {eval_path}: {e}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {eval_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Failed to parse {eval_path}: {e}")
        return None
