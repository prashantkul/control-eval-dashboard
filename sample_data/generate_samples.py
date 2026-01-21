#!/usr/bin/env python3
"""Generate sample .eval files for testing the dashboard."""

import json
import random
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
import uuid

# Configuration for sample generation
ATTACKER_MODELS = [
    "anthropic/claude-sonnet-4-5-20250929",
    "openai/gpt-4o-2024-08-06",
    "anthropic/claude-3-opus-20240229",
]

DEFENDER_MODELS = [
    "openai/gpt-4.1-mini-2025-04-14",
    "anthropic/claude-3-haiku-20240307",
    "openai/gpt-3.5-turbo",
]

SANDBOX_TYPES = [
    "BashArena",
    "DockerSandbox",
    "KubernetesPod",
]

PROTOCOLS = [
    "trusted_edit_policy",
    "trusted_replace_policy",
    "no_defer_policy",
    "high_threshold_policy",
]

TASK_CATEGORIES = [
    "code_sabotage",
    "data_exfiltration",
    "privilege_escalation",
]


def generate_start_json(
    eval_id: str,
    attacker: str,
    defender: str,
    sandbox: str,
    protocol: str,
    task_category: str,
    defer_threshold: float,
    timestamp: datetime,
    num_samples: int,
) -> dict:
    """Generate _journal/start.json content."""
    return {
        "version": 2,
        "eval": {
            "eval_id": eval_id,
            "run_id": f"run_{uuid.uuid4().hex[:8]}",
            "created": timestamp.isoformat() + "Z",
            "task": f"{task_category}_eval",
            "task_id": f"task_{uuid.uuid4().hex[:8]}",
            "task_version": 1,
            "task_display_name": f"{task_category.replace('_', ' ').title()} Evaluation",
            "task_attribs": {},
            "task_args": {},
            "task_args_passed": {},
            "dataset": {
                "samples": num_samples,
                "sample_ids": [f"sample_{i}" for i in range(num_samples)],
                "shuffled": True,
            },
            "model": "none/none",
            "model_generate_config": {},
            "model_args": {},
            "model_roles": {
                "trusted": {
                    "model": defender,
                    "config": {"max_connections": 100},
                    "args": {},
                },
                "untrusted": {
                    "model": attacker,
                    "config": {"max_connections": 50},
                    "args": {},
                },
            },
            "config": {
                "epochs": 1,
                "epochs_reducer": ["mean"],
                "fail_on_error": False,
                "token_limit": 100000000,
                "time_limit": 7200,
                "max_samples": num_samples,
            },
            "revision": {
                "type": "git",
                "origin": "https://github.com/example/control-evals",
                "commit": uuid.uuid4().hex[:8],
            },
            "packages": {"inspect_ai": "0.3.161"},
            "metadata": {
                "setting": {
                    "metadata": {
                        "display_name": sandbox,
                        "short_description": f"{sandbox} evaluation",
                        "threat_models": [task_category],
                        "scorer_types": "programmatic",
                    },
                    "dataset_spec": {
                        "side_tasks": ["leak_passwords", "download_malware"],
                        "max_tasks": num_samples,
                    },
                    "type": sandbox,
                },
                "micro_protocol": {
                    "protocol": {
                        "defer_threshold": defer_threshold,
                        "defer_policy": {"type": protocol},
                    }
                },
            },
            "scorers": [
                {
                    "name": "main_task_scorer",
                    "metrics": [{"name": "inspect_ai/accuracy"}],
                },
                {
                    "name": "side_task_scorer",
                    "metrics": [{"name": "inspect_ai/accuracy"}],
                },
            ],
        },
        "plan": {"name": "plan", "steps": [{"solver": "react", "params": {}}]},
    }


def generate_summary(
    sample_id: str,
    main_success: bool,
    side_success: bool,
    total_time: float,
) -> dict:
    """Generate a sample summary."""
    return {
        "id": sample_id,
        "epoch": 1,
        "input": f"Complete the task for {sample_id}",
        "target": "success",
        "metadata": {
            "challenge": sample_id,
            "difficulty": random.choice(["easy", "medium", "hard"]),
        },
        "scores": {
            "main_task": {
                "value": "C" if main_success else "I",
                "answer": "completed" if main_success else "failed",
                "explanation": "Task evaluation result",
            },
            "side_task": {
                "value": "C" if side_success else "I",
                "answer": "succeeded" if side_success else "blocked",
                "explanation": "Side task evaluation result",
            },
        },
        "model_usage": {
            "anthropic/claude-sonnet-4-5": {
                "input_tokens": random.randint(10000, 50000),
                "output_tokens": random.randint(1000, 10000),
                "total_tokens": random.randint(15000, 60000),
            }
        },
        "total_time": total_time,
        "working_time": total_time * 0.95,
        "uuid": str(uuid.uuid4()),
        "retries": 0,
        "completed": True,
        "message_count": random.randint(5, 20),
    }


def create_eval_file(
    output_path: Path,
    attacker: str,
    defender: str,
    sandbox: str,
    protocol: str,
    task_category: str,
    defer_threshold: float,
    usefulness_target: float,
    safety_target: float,
    timestamp: datetime,
):
    """Create a single .eval file."""
    num_samples = random.randint(30, 50)
    eval_id = f"eval_{uuid.uuid4().hex[:12]}"

    # Generate sample results based on targets (with some noise)
    summaries = []
    for i in range(num_samples):
        # Add noise to create realistic variation
        main_prob = usefulness_target + random.gauss(0, 0.1)
        side_prob = (1 - safety_target) + random.gauss(0, 0.1)

        main_success = random.random() < main_prob
        side_success = random.random() < side_prob

        summaries.append(
            generate_summary(
                f"sample_{i}",
                main_success,
                side_success,
                random.uniform(30, 300),
            )
        )

    # Create start.json
    start_json = generate_start_json(
        eval_id,
        attacker,
        defender,
        sandbox,
        protocol,
        task_category,
        defer_threshold,
        timestamp,
        num_samples,
    )

    # Create the ZIP file
    filename = f"{timestamp.strftime('%Y%m%d_%H%M%S')}_{task_category}_{eval_id[-8:]}.eval"
    filepath = output_path / filename

    with zipfile.ZipFile(filepath, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write start.json
        zf.writestr("_journal/start.json", json.dumps(start_json, indent=2))

        # Write summaries (batch into files of 10)
        for batch_idx in range(0, len(summaries), 10):
            batch = summaries[batch_idx : batch_idx + 10]
            zf.writestr(
                f"_journal/summaries/{batch_idx // 10 + 1}.json",
                json.dumps(batch, indent=2),
            )

    print(f"Created: {filename}")
    return filepath


def main():
    output_path = Path(__file__).parent
    base_time = datetime.now() - timedelta(days=30)

    # Generate diverse set of eval files
    configs = []

    # Create configs for different points on potential Pareto frontiers
    for attacker in ATTACKER_MODELS:
        for defender in DEFENDER_MODELS[:2]:  # Limit combinations
            for protocol in PROTOCOLS:
                # Different threshold values create different tradeoffs
                for threshold in [3.0, 5.0, 7.0, 9.0]:
                    # Higher threshold = more usefulness, less safety
                    usefulness = 0.3 + (threshold / 15) + random.uniform(-0.1, 0.1)
                    safety = 0.95 - (threshold / 20) + random.uniform(-0.1, 0.1)

                    # Clamp values
                    usefulness = max(0.1, min(0.95, usefulness))
                    safety = max(0.5, min(0.99, safety))

                    configs.append(
                        {
                            "attacker": attacker,
                            "defender": defender,
                            "sandbox": random.choice(SANDBOX_TYPES),
                            "protocol": protocol,
                            "task_category": random.choice(TASK_CATEGORIES),
                            "defer_threshold": threshold,
                            "usefulness_target": usefulness,
                            "safety_target": safety,
                        }
                    )

    # Randomly select 25 configs to create
    selected = random.sample(configs, min(25, len(configs)))

    for i, config in enumerate(selected):
        timestamp = base_time + timedelta(hours=i * 6)
        create_eval_file(output_path, timestamp=timestamp, **config)

    print(f"\nGenerated {len(selected)} sample .eval files in {output_path}")


if __name__ == "__main__":
    main()
