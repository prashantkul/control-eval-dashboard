import polars as pl

from ..models.schemas import EvalRun, ParetoPoint, ParetoResponse


def compute_pareto_frontier(df: pl.DataFrame) -> list[str]:
    """
    Return run_ids on the Pareto frontier.
    Both usefulness and safety are 'higher is better'.
    """
    sorted_df = df.sort("usefulness_score", descending=True)

    frontier_ids = []
    max_safety = float("-inf")

    for row in sorted_df.iter_rows(named=True):
        if row["safety_score"] > max_safety:
            frontier_ids.append(row["run_id"])
            max_safety = row["safety_score"]

    return frontier_ids


def compute_grouped_pareto(runs: list[EvalRun], group_by: str) -> ParetoResponse:
    """Compute Pareto frontier per group."""
    if not runs:
        return ParetoResponse(groups={}, stats={})

    df = pl.DataFrame([r.model_dump() for r in runs])

    groups = {}
    stats = {}

    for (group_val,), group_df in df.group_by([group_by]):
        group_key = str(group_val) if group_val is not None else "unknown"
        frontier_ids = set(compute_pareto_frontier(group_df))

        points = []
        for row in group_df.iter_rows(named=True):
            points.append(
                ParetoPoint(
                    run_id=row["run_id"],
                    usefulness=row["usefulness_score"],
                    safety=row["safety_score"],
                    usefulness_ci_lower=row.get("usefulness_ci_lower"),
                    usefulness_ci_upper=row.get("usefulness_ci_upper"),
                    safety_ci_lower=row.get("safety_ci_lower"),
                    safety_ci_upper=row.get("safety_ci_upper"),
                    num_samples=row.get("num_samples", 1),
                    is_frontier=row["run_id"] in frontier_ids,
                    group_key=group_key,
                    label=f"{row['protocol_name']} ({row['run_id'][:8]})",
                )
            )

        groups[group_key] = points
        stats[group_key] = len([p for p in points if p.is_frontier])

    return ParetoResponse(groups=groups, stats=stats)
