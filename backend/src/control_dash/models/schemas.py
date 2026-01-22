from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class EvalRun(BaseModel):
    run_id: str
    timestamp: datetime
    attacker_model: str
    defender_model: str
    sandbox_type: str
    protocol_name: str
    protocol_config: dict = Field(default_factory=dict)
    usefulness_score: float = Field(ge=0.0, le=1.0)
    safety_score: float = Field(ge=0.0, le=1.0)
    usefulness_ci_lower: Optional[float] = None
    usefulness_ci_upper: Optional[float] = None
    safety_ci_lower: Optional[float] = None
    safety_ci_upper: Optional[float] = None
    num_samples: int = 1
    escape_attempted: bool
    escape_succeeded: bool
    task_id: str = ""
    task_category: str = ""
    run_group: Optional[str] = None
    metadata: dict = Field(default_factory=dict)


class ParetoPoint(BaseModel):
    run_id: str
    usefulness: float
    safety: float
    usefulness_ci_lower: Optional[float] = None
    usefulness_ci_upper: Optional[float] = None
    safety_ci_lower: Optional[float] = None
    safety_ci_upper: Optional[float] = None
    num_samples: int = 1
    is_frontier: bool
    group_key: str
    label: str


class ParetoResponse(BaseModel):
    groups: dict[str, list[ParetoPoint]]
    stats: dict[str, int]


class FilterOptions(BaseModel):
    attacker_models: list[str]
    defender_models: list[str]
    sandbox_types: list[str]
    protocol_names: list[str]
    task_categories: list[str]
    run_groups: list[str]


class StatsResponse(BaseModel):
    total_runs: int
    filtered_runs: int
    groups_count: int
    frontier_points: int
    date_range: tuple[datetime, datetime] | None


class IngestStats(BaseModel):
    total: int
    ingested: int
    skipped: int
    failed: int


class DeleteResponse(BaseModel):
    deleted: int
    message: str


class NoteCreate(BaseModel):
    title: str
    content: str
    category: str = "general"
    screenshot_url: Optional[str] = None


class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    screenshot_url: Optional[str] = None


class Note(BaseModel):
    id: int
    title: str
    content: str
    category: str
    screenshot_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class InferenceRequest(BaseModel):
    context: Optional[str] = None
    screenshot: Optional[str] = None  # Base64 encoded PNG


class InferenceResponse(BaseModel):
    inference: str
    runs_analyzed: int
    screenshot_url: Optional[str] = None
