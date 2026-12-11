"""SQLAlchemy ORM models — full schema per ТЗ 4.1."""
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


# portable JSON: jsonb on PostgreSQL, JSON elsewhere (SQLite) — see DECISIONS.md
JsonCol = JSONB().with_variant(JSON(), "sqlite")


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list["User"]] = relationship(back_populates="group")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # student/teacher/admin/moderator
    login: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(64), nullable=False)
    first_name: Mapped[str] = mapped_column(String(64), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"), nullable=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # teachers: shown in student registration dropdown when True
    selectable_for_students: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending/active/blocked
    consent_pd: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    group: Mapped[Group | None] = relationship(back_populates="users", foreign_keys=[group_id])
    teacher: Mapped["User | None"] = relationship(
        "User", foreign_keys=[teacher_id], remote_side=[id]
    )

    @property
    def fio(self) -> str:
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return " ".join(parts)


class Lab(Base):
    __tablename__ = "labs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)  # 1..8 (and 9)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LabReport(Base):
    __tablename__ = "lab_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)
    # draft -> submitted -> (graded | returned) -> submitted ...
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    grade: Mapped[str | None] = mapped_column(String(32), nullable=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    student: Mapped[User] = relationship("User", foreign_keys=[student_id])
    teacher: Mapped[User | None] = relationship("User", foreign_keys=[teacher_id])
    lab: Mapped[Lab] = relationship("Lab")
    fields: Mapped[list["ReportField"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


Index("ix_lab_reports_teacher_status_submitted", LabReport.teacher_id, LabReport.status, LabReport.submitted_at)
Index("ix_lab_reports_student_lab", LabReport.student_id, LabReport.lab_id)


class ReportField(Base):
    __tablename__ = "report_fields"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    # number / text / image / table_cell / select / unit
    field_type: Mapped[str] = mapped_column(String(16), default="number", nullable=False)
    value_json: Mapped[dict | None] = mapped_column(JsonCol, nullable=True)
    is_measurement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    report: Mapped[LabReport] = relationship(back_populates="fields")

    __table_args__ = (UniqueConstraint("report_id", "field_key", name="uq_report_field"),)


class ReportFieldError(Base):
    __tablename__ = "report_field_errors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)  # red/yellow/orange
    source: Mapped[str] = mapped_column(String(8), nullable=False)  # auto/teacher
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_by_teacher: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


Index("ix_report_field_errors_report", ReportFieldError.report_id)


class TeacherComment(Base):
    __tablename__ = "teacher_comments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TeacherOverride(Base):
    __tablename__ = "teacher_overrides"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    override_type: Mapped[str] = mapped_column(String(16), nullable=False)  # mark_correct/mark_incorrect
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReportAttachment(Base):
    __tablename__ = "report_attachments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MLRun(Base):
    __tablename__ = "ml_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # llm_conclusions/ann_graph/calc/devices
    status: Mapped[str] = mapped_column(String(8), nullable=False)  # ok/error
    payload_json: Mapped[dict | None] = mapped_column(JsonCol, nullable=True)
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutosaveSnapshot(Base):
    __tablename__ = "autosave_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"), nullable=False)
    payload_json: Mapped[dict | None] = mapped_column(JsonCol, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[dict | None] = mapped_column(JsonCol, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


__all__ = [
    "AuditLog",
    "AutosaveSnapshot",
    "Group",
    "Lab",
    "LabReport",
    "MLRun",
    "ReportAttachment",
    "ReportField",
    "ReportFieldError",
    "TeacherComment",
    "TeacherOverride",
    "User",
]
