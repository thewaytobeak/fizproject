"""Pydantic schemas for the ml-service endpoints."""
from pydantic import BaseModel, Field


class ChecklistItemIn(BaseModel):
    id: str
    description: str
    required: bool = True


class OtherConclusionIn(BaseModel):
    student_fio: str
    group: str
    text: str


class CheckConclusionsIn(BaseModel):
    lab_id: str
    conclusion_text: str
    reference_text: str = ""
    checklist: list[ChecklistItemIn] = Field(default_factory=list)
    conditional_results: list[dict] = Field(default_factory=list)
    other_conclusions: list[OtherConclusionIn] = Field(default_factory=list)
    similarity_threshold_percent: int = 80
    reference_similarity_threshold: float = 0.7


class ChecklistResult(BaseModel):
    id: str
    covered: bool
    confidence: float
    explanation: str


class CheckConclusionsOut(BaseModel):
    status: str  # "ok" | "error"
    reference_similarity: float = 0.0
    checklist_results: list[ChecklistResult] = Field(default_factory=list)
    all_required_covered: bool = False
    max_match: dict | None = None
    ui_message: str | None = None


class CheckDecryptionsIn(BaseModel):
    lab_id: str
    fields: dict[str, str] = Field(default_factory=dict)
    reference: dict[str, str] = Field(default_factory=dict)


class CheckDecryptionsOut(BaseModel):
    status: str
    results: list[dict] = Field(default_factory=list)
    ui_message: str | None = None


class CheckGraphIn(BaseModel):
    lab_id: str
    image: str  # base64-encoded image
    expected_points: list[dict] | None = None


class CheckGraphOut(BaseModel):
    status: str
    axis_labels_ok: bool = True
    axis_labels_text: list[str] = Field(default_factory=list)
    values_ok: bool = True
    scale_ok: bool = True
    details: dict = Field(default_factory=dict)
    note: str | None = None
    ui_message: str | None = None
