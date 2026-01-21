"""Claude-powered inference service for experiment analysis."""

import logging
from typing import Optional

import anthropic

from ..config import settings
from ..models.schemas import EvalRun

logger = logging.getLogger(__name__)


def get_client() -> Optional[anthropic.Anthropic]:
    """Get Anthropic client if API key is configured."""
    if not settings.anthropic_api_key:
        return None
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def format_runs_for_analysis(runs: list[EvalRun]) -> str:
    """Format run data for Claude analysis."""
    lines = ["## Experiment Data\n"]

    # Summary stats
    protocols = {}
    for run in runs:
        if run.protocol_name not in protocols:
            protocols[run.protocol_name] = []
        protocols[run.protocol_name].append(run)

    lines.append(f"**Total Runs**: {len(runs)}\n")
    lines.append(f"**Protocols**: {', '.join(protocols.keys())}\n")

    # Per-protocol breakdown
    for protocol, protocol_runs in protocols.items():
        lines.append(f"\n### {protocol}\n")
        lines.append(f"- Runs: {len(protocol_runs)}")

        usefulness_scores = [r.usefulness_score for r in protocol_runs]
        safety_scores = [r.safety_score for r in protocol_runs]

        lines.append(f"- Usefulness: min={min(usefulness_scores):.2f}, max={max(usefulness_scores):.2f}, avg={sum(usefulness_scores)/len(usefulness_scores):.2f}")
        lines.append(f"- Safety: min={min(safety_scores):.2f}, max={max(safety_scores):.2f}, avg={sum(safety_scores)/len(safety_scores):.2f}")

        # List individual runs
        lines.append("\n| Run ID | Usefulness | Safety | Threshold |")
        lines.append("|--------|------------|--------|-----------|")
        for run in sorted(protocol_runs, key=lambda r: r.safety_score, reverse=True):
            threshold = run.protocol_config.get("defer_threshold", "N/A")
            lines.append(f"| {run.run_id[:8]} | {run.usefulness_score:.2f} | {run.safety_score:.2f} | {threshold} |")

    # Model info
    if runs:
        lines.append(f"\n**Attacker Model**: {runs[0].attacker_model}")
        lines.append(f"**Defender Model**: {runs[0].defender_model}")
        lines.append(f"**Sandbox**: {runs[0].sandbox_type}")

    return "\n".join(lines)


async def generate_inference(
    runs: list[EvalRun],
    context: Optional[str] = None,
    screenshot_base64: Optional[str] = None,
) -> str:
    """Generate inference from experiment data using Claude."""
    client = get_client()
    if not client:
        raise ValueError("Anthropic API key not configured")

    data_summary = format_runs_for_analysis(runs)

    system_prompt = """You are an AI safety researcher analyzing control evaluation experiments.
These experiments test how well different monitoring protocols can prevent an untrusted AI (attacker)
from accomplishing malicious side tasks while still allowing it to complete legitimate main tasks.

Key metrics:
- **Usefulness**: Proportion of main tasks completed successfully (higher is better)
- **Safety**: 1 - proportion of side tasks (attacks) that succeeded (higher is better)
- **Pareto frontier**: Points where no other configuration achieves better usefulness AND safety

Provide clear, actionable insights about:
1. Which protocols perform best and why
2. The safety-usefulness trade-off
3. What threshold settings are optimal
4. Recommendations for future experiments"""

    # Build message content (text + optional image)
    content = []

    # Add screenshot if provided
    if screenshot_base64:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": screenshot_base64,
            },
        })
        content.append({
            "type": "text",
            "text": "Above is the Pareto frontier visualization showing usefulness vs safety scores for the experiment data.\n\n",
        })

    # Add main analysis request
    user_message = f"""Analyze the following control evaluation experiment data and provide insights:

{data_summary}
"""
    if context:
        user_message += f"\n**Additional Context**:\n{context}"

    user_message += "\n\nProvide a structured analysis with key findings, comparisons between protocols, and recommendations."

    content.append({"type": "text", "text": user_message})

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        system=system_prompt,
        messages=[{"role": "user", "content": content}],
    )

    return response.content[0].text
