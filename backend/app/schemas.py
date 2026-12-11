"""Pydantic schemas for requests/responses."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict

# ---------------------------------------------------------------- auth


class RegisterIn(BaseModel):
    login: str
    password: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    group_name: str
    teacher_id: int
    consent_pd: bool


class LoginIn(BaseModel):
    login: str
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    user_id: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    login: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    group_id: int | None = None
    group_name: str | None = None
    teacher_id: int | None = None
    status: str
    consent_pd: bool
    created_at: datetime | None = None


class TeacherOut(BaseModel):
    id: int
    fio: str


# ---------------------------------------------------------------- labs


class LabOut(BaseModel):
    id: int
    number: int
    title: str
    slug: str
    description: str | None = None
    is_active: bool
    config_path: str | None = None


class LabConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lab_number: int
    title: str
    is_active: bool
    autosave_interval_seconds: int
    form: dict
    calc_deviation_threshold_percent: float


# ---------------------------------------------------------------- reports


class FieldValueIn(BaseModel):
    field_key: str
    value: dict | str | float | int | None


class AutosaveIn(BaseModel):
    fields: list[FieldValueIn]


class AutosaveOut(BaseModel):
    saved_fields: int
    status: str


class FieldValueOut(BaseModel):
    field_key: str
    value: dict | str | float | int | None
    field_type: str
    is_measurement: bool


class FieldErrorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    field_key: str
    severity: str  # red / yellow / orange
    source: str  # auto / teacher
    message: str | None = None
    resolved_by_teacher: bool = False


class CommentOut(BaseModel):
    id: int
    field_key: str
    text: str
    teacher_fio: str | None = None
    created_at: datetime | None = None


class AttachmentOut(BaseModel):
    id: int
    field_key: str
    filename: str
    mime: str
    size: int


class ReportOut(BaseModel):
    id: int
    lab_id: int
    lab_number: str | None = None
    lab_title: str | None = None
    student_id: int
    student_fio: str | None = None
    teacher_id: int | None = None
    status: str
    submitted_at: datetime | None = None
    returned_at: datetime | None = None
    graded_at: datetime | None = None
    grade: str | None = None
    fields: list[FieldValueOut] = []
    errors: list[FieldErrorOut] = []
    comments: list[CommentOut] = []
    attachments: list[AttachmentOut] = []


class CheckMeasurementsOut(BaseModel):
    ok: bool
    message: str
    errors: list[FieldErrorOut] = []


class SubmitOut(BaseModel):
    ok: bool
    message: str
    report_status: str


class GradeIn(BaseModel):
    grade: str


class OverrideIn(BaseModel):
    field_key: str
    override_type: str  # mark_correct | mark_incorrect


class CommentIn(BaseModel):
    field_key: str
    text: str


# ---------------------------------------------------------------- admin


class TeacherCreateIn(BaseModel):
    login: str
    password: str
    last_name: str
    first_name: str
    middle_name: str | None = None


class GroupCreateIn(BaseModel):
    name: str


class UserStatusIn(BaseModel):
    status: str  # pending/active/blocked


class AuditOut(BaseModel):
    id: int
    actor_id: int | None
    action: str
    entity: str | None
    entity_id: int | None
    created_at: datetime | None
