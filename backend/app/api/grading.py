"""Grading: выставление оценки, возврат на доработку, ПКМ-пометки и комментарии (ТЗ 2.6)."""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RoleStaff, get_report_or_403
from app.messages import GRADE_EMPTY
from app.models import LabReport, ReportFieldError, TeacherComment, TeacherOverride, User
from app.schemas import CommentIn, GradeIn, OverrideIn, ReportOut
from app.services.report_state import assert_transition, is_read_only

router = APIRouter()


def _set_status(db: Session, report: LabReport, new_status: str) -> None:
    assert_transition(report.status, new_status)
    if new_status == "graded":
        report.graded_at = dt.datetime.now(dt.UTC)
    elif new_status == "returned":
        report.returned_at = dt.datetime.now(dt.UTC)
    report.status = new_status


@router.post("/reports/{report_id}/grade", response_model=ReportOut)
def set_grade(report_id: int, payload: GradeIn, user: User = RoleStaff, db: Session = Depends(get_db)):
    """«выставить оценку:» — поле обязательно; после — отчет read-only (ТЗ 2.6)."""
    report = get_report_or_403(report_id, user, db)
    if is_read_only(report.status):
        raise HTTPException(status.HTTP_409_CONFLICT, "Отчет уже оценен")
    grade = (payload.grade or "").strip()
    if not grade:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, GRADE_EMPTY)
    try:
        val = int(grade)
        if not 0 < val <= 5:
            raise ValueError
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Оценка должна быть числом от 1 до 5") from exc
    _set_status(db, report, "graded")
    report.grade = str(val)
    db.commit()
    from app.api.reports import _report_out

    return _report_out(db, report)


@router.post("/reports/{report_id}/return", response_model=ReportOut)
def return_to_revision(report_id: int, user: User = RoleStaff, db: Session = Depends(get_db)):
    """«отправить на доработку» — фиксация даты/времени, студент может править (ТЗ 2.6)."""
    report = get_report_or_403(report_id, user, db)
    if report.status != "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, "Отправить на доработку можно только отчет на проверке")
    _set_status(db, report, "returned")
    db.commit()
    from app.api.reports import _report_out

    return _report_out(db, report)


@router.post("/reports/{report_id}/overrides")
def toggle_override(report_id: int, payload: OverrideIn, user: User = RoleStaff, db: Session = Depends(get_db)):
    """ПКМ: «отметить как верное» (красная рамка исчезает) / «отметить как неверное» (оранжевая)."""
    report = get_report_or_403(report_id, user, db)
    if payload.override_type == "mark_correct":
        # система отметило поле как неверное → все авто-ошибки поля считаются разрешенными
        rows = db.scalars(
            select(ReportFieldError).where(
                ReportFieldError.report_id == report.id,
                ReportFieldError.field_key == payload.field_key,
                ReportFieldError.source == "auto",
            )
        ).all()
        for row in rows:
            row.resolved_by_teacher = True
        db.add(
            TeacherOverride(
                report_id=report.id,
                field_key=payload.field_key,
                teacher_id=user.id,
                override_type="mark_correct",
            )
        )
    elif payload.override_type == "mark_incorrect":
        existing = db.scalar(
            select(ReportFieldError).where(
                ReportFieldError.report_id == report.id,
                ReportFieldError.field_key == payload.field_key,
                ReportFieldError.source == "teacher",
            )
        )
        if existing is None:
            db.add(
                ReportFieldError(
                    report_id=report.id,
                    field_key=payload.field_key,
                    severity="orange",
                    source="teacher",
                    message="Поле отмечено преподавателем как неверное",
                )
            )
        db.add(
            TeacherOverride(
                report_id=report.id,
                field_key=payload.field_key,
                teacher_id=user.id,
                override_type="mark_incorrect",
            )
        )
    else:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Нет такой операции")
    db.commit()
    return {"ok": True, "field_key": payload.field_key, "override_type": payload.override_type}


@router.delete("/reports/{report_id}/overrides/my")
def remove_my_override(report_id: int, field_key: str, user: User = RoleStaff, db: Session = Depends(get_db)):
    """Снятие повторных пометок преподавателя этого же поля."""
    report = get_report_or_403(report_id, user, db)
    rows = db.scalars(
        select(TeacherOverride).where(
            TeacherOverride.report_id == report.id,
            TeacherOverride.field_key == field_key,
            TeacherOverride.teacher_id == user.id,
        )
    ).all()
    for row in rows:
        db.delete(row)
    teacher_errors = db.scalars(
        select(ReportFieldError).where(
            ReportFieldError.report_id == report.id,
            ReportFieldError.field_key == field_key,
            ReportFieldError.source == "teacher",
        )
    ).all()
    for row in teacher_errors:
        db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/reports/{report_id}/comments")
def add_comment(report_id: int, payload: CommentIn, user: User = RoleStaff, db: Session = Depends(get_db)):
    """«оставить комментарий» — поле ввода + «Сохранить» рядом с полем (ТЗ 2.6)."""
    report = get_report_or_403(report_id, user, db)
    if not (payload.text or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Пустой комментарий")
    comment = TeacherComment(
        report_id=report.id,
        field_key=payload.field_key,
        teacher_id=user.id,
        text=payload.text.strip(),
    )
    db.add(comment)
    db.commit()
    return {"id": comment.id, "field_key": comment.field_key, "text": comment.text}
