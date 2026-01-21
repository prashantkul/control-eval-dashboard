from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from ..db.connection import Database, get_pool
from ..ingest.batch import ingest_directory
from ..models.schemas import (
    DeleteResponse,
    EvalRun,
    FilterOptions,
    InferenceRequest,
    InferenceResponse,
    IngestStats,
    Note,
    NoteCreate,
    NoteUpdate,
    ParetoResponse,
    StatsResponse,
)
from ..services.pareto import compute_grouped_pareto
from ..services.inference import generate_inference

router = APIRouter(prefix="/api")


def build_filters(
    attacker_model: Optional[list[str]],
    defender_model: Optional[list[str]],
    sandbox_type: Optional[list[str]],
    protocol_name: Optional[list[str]],
    task_category: Optional[list[str]],
    run_group: Optional[list[str]],
) -> dict[str, list[str]]:
    """Build filters dict from query parameters."""
    filters = {}
    if attacker_model:
        filters["attacker_model"] = attacker_model
    if defender_model:
        filters["defender_model"] = defender_model
    if sandbox_type:
        filters["sandbox_type"] = sandbox_type
    if protocol_name:
        filters["protocol_name"] = protocol_name
    if task_category:
        filters["task_category"] = task_category
    if run_group:
        filters["run_group"] = run_group
    return filters


@router.get("/filters", response_model=FilterOptions)
async def get_filter_options():
    """Return distinct values for all filter fields."""
    db = Database(get_pool())
    return FilterOptions(
        attacker_models=await db.distinct("attacker_model"),
        defender_models=await db.distinct("defender_model"),
        sandbox_types=await db.distinct("sandbox_type"),
        protocol_names=await db.distinct("protocol_name"),
        task_categories=await db.distinct("task_category"),
        run_groups=await db.distinct("run_group"),
    )


@router.get("/runs", response_model=list[EvalRun])
async def get_runs(
    attacker_model: Optional[list[str]] = Query(None),
    defender_model: Optional[list[str]] = Query(None),
    sandbox_type: Optional[list[str]] = Query(None),
    protocol_name: Optional[list[str]] = Query(None),
    task_category: Optional[list[str]] = Query(None),
    run_group: Optional[list[str]] = Query(None),
    date_start: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_end: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: int = Query(10000, le=50000),
):
    """Return filtered evaluation runs."""
    filters = build_filters(
        attacker_model,
        defender_model,
        sandbox_type,
        protocol_name,
        task_category,
        run_group,
    )
    db = Database(get_pool())
    return await db.query_runs(filters, limit, date_start, date_end)


@router.get("/pareto", response_model=ParetoResponse)
async def get_pareto(
    group_by: str = Query("attacker_model"),
    attacker_model: Optional[list[str]] = Query(None),
    defender_model: Optional[list[str]] = Query(None),
    sandbox_type: Optional[list[str]] = Query(None),
    protocol_name: Optional[list[str]] = Query(None),
    task_category: Optional[list[str]] = Query(None),
    run_group: Optional[list[str]] = Query(None),
    date_start: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_end: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
):
    """Return Pareto frontiers grouped by specified field."""
    valid_group_by = {
        "attacker_model",
        "defender_model",
        "sandbox_type",
        "protocol_name",
        "task_category",
        "run_group",
    }
    if group_by not in valid_group_by:
        raise HTTPException(400, f"Invalid group_by field: {group_by}")

    filters = build_filters(
        attacker_model,
        defender_model,
        sandbox_type,
        protocol_name,
        task_category,
        run_group,
    )
    db = Database(get_pool())
    runs = await db.query_runs(filters, date_start=date_start, date_end=date_end)
    return compute_grouped_pareto(runs, group_by)


@router.get("/runs/{run_id}", response_model=EvalRun)
async def get_run_details(run_id: str):
    """Return full details for a single run."""
    db = Database(get_pool())
    if run := await db.get_run(run_id):
        return run
    raise HTTPException(404, f"Run {run_id} not found")


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    attacker_model: Optional[list[str]] = Query(None),
    defender_model: Optional[list[str]] = Query(None),
    sandbox_type: Optional[list[str]] = Query(None),
    protocol_name: Optional[list[str]] = Query(None),
    task_category: Optional[list[str]] = Query(None),
    run_group: Optional[list[str]] = Query(None),
    date_start: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_end: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
):
    """Return summary statistics."""
    filters = build_filters(
        attacker_model,
        defender_model,
        sandbox_type,
        protocol_name,
        task_category,
        run_group,
    )
    db = Database(get_pool())
    stats = await db.get_stats(filters, date_start, date_end)

    runs = await db.query_runs(filters, date_start=date_start, date_end=date_end)
    pareto = compute_grouped_pareto(runs, "attacker_model")

    frontier_points = sum(pareto.stats.values())

    return StatsResponse(
        total_runs=stats["total_runs"],
        filtered_runs=stats["filtered_runs"],
        groups_count=len(pareto.groups),
        frontier_points=frontier_points,
        date_range=stats["date_range"],
    )


@router.post("/ingest", response_model=IngestStats)
async def ingest_logs(logs_path: str):
    """Ingest .eval files from filesystem path."""
    path = Path(logs_path)
    if not path.exists():
        raise HTTPException(400, f"Path does not exist: {logs_path}")
    if not path.is_dir():
        raise HTTPException(400, f"Path is not a directory: {logs_path}")
    return await ingest_directory(path)


@router.delete("/runs/{run_id}", response_model=DeleteResponse)
async def delete_run(run_id: str):
    """Delete a single evaluation run by ID."""
    db = Database(get_pool())
    if await db.delete_run(run_id):
        return DeleteResponse(deleted=1, message=f"Deleted run {run_id}")
    raise HTTPException(404, f"Run {run_id} not found")


@router.delete("/runs", response_model=DeleteResponse)
async def delete_runs(
    attacker_model: Optional[list[str]] = Query(None),
    defender_model: Optional[list[str]] = Query(None),
    sandbox_type: Optional[list[str]] = Query(None),
    protocol_name: Optional[list[str]] = Query(None),
    task_category: Optional[list[str]] = Query(None),
    run_group: Optional[list[str]] = Query(None),
):
    """Delete evaluation runs matching filters. At least one filter required."""
    filters = build_filters(
        attacker_model,
        defender_model,
        sandbox_type,
        protocol_name,
        task_category,
        run_group,
    )
    if not filters:
        raise HTTPException(400, "At least one filter is required to delete runs")

    db = Database(get_pool())
    count = await db.delete_runs(filters)
    return DeleteResponse(deleted=count, message=f"Deleted {count} runs")


@router.delete("/admin/runs/all", response_model=DeleteResponse)
async def delete_all_runs(confirm: bool = Query(False)):
    """Delete ALL evaluation runs. Requires confirm=true."""
    if not confirm:
        raise HTTPException(400, "Set confirm=true to delete all runs")

    db = Database(get_pool())
    count = await db.delete_all_runs()
    return DeleteResponse(deleted=count, message=f"Deleted all {count} runs")


# Notes endpoints
@router.get("/notes", response_model=list[Note])
async def get_notes(category: Optional[str] = Query(None)):
    """Get all notes, optionally filtered by category."""
    db = Database(get_pool())
    return await db.get_notes(category)


@router.post("/notes", response_model=Note)
async def create_note(note: NoteCreate):
    """Create a new note."""
    db = Database(get_pool())
    return await db.create_note(note)


@router.get("/notes/{note_id}", response_model=Note)
async def get_note(note_id: int):
    """Get a single note by ID."""
    db = Database(get_pool())
    if note := await db.get_note(note_id):
        return note
    raise HTTPException(404, f"Note {note_id} not found")


@router.put("/notes/{note_id}", response_model=Note)
async def update_note(note_id: int, note: NoteUpdate):
    """Update a note."""
    db = Database(get_pool())
    if updated := await db.update_note(note_id, note):
        return updated
    raise HTTPException(404, f"Note {note_id} not found")


@router.delete("/notes/{note_id}", response_model=DeleteResponse)
async def delete_note(note_id: int):
    """Delete a note by ID."""
    db = Database(get_pool())
    if await db.delete_note(note_id):
        return DeleteResponse(deleted=1, message=f"Deleted note {note_id}")
    raise HTTPException(404, f"Note {note_id} not found")


# Inference endpoint
@router.post("/inference", response_model=InferenceResponse)
async def create_inference(
    request: InferenceRequest,
    attacker_model: Optional[list[str]] = Query(None),
    defender_model: Optional[list[str]] = Query(None),
    sandbox_type: Optional[list[str]] = Query(None),
    protocol_name: Optional[list[str]] = Query(None),
    task_category: Optional[list[str]] = Query(None),
    run_group: Optional[list[str]] = Query(None),
    date_start: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_end: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
):
    """Generate AI-powered inference from experiment data using Claude."""
    import base64
    from datetime import datetime
    from ..gcs.client import GCSClient

    filters = build_filters(
        attacker_model,
        defender_model,
        sandbox_type,
        protocol_name,
        task_category,
        run_group,
    )
    db = Database(get_pool())
    runs = await db.query_runs(filters, date_start=date_start, date_end=date_end)

    if not runs:
        raise HTTPException(400, "No runs found matching filters")

    # Handle screenshot upload if provided
    screenshot_url = None
    if request.screenshot:
        try:
            # Decode base64 screenshot
            screenshot_data = base64.b64decode(request.screenshot)
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"inference_{timestamp}.png"
            # Upload to GCS
            gcs_client = GCSClient()
            screenshot_url = gcs_client.upload_screenshot(screenshot_data, filename)
        except Exception as e:
            # Log error but don't fail the inference
            import logging
            logging.getLogger(__name__).error(f"Failed to upload screenshot: {e}")

    try:
        # Pass screenshot to Claude for visual analysis
        inference = await generate_inference(runs, request.context, request.screenshot)
        return InferenceResponse(
            inference=inference,
            runs_analyzed=len(runs),
            screenshot_url=screenshot_url,
        )
    except ValueError as e:
        raise HTTPException(500, str(e))
    except Exception as e:
        raise HTTPException(500, f"Inference generation failed: {e}")
