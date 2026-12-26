"""Reports: get/autosave/submit/measurements + grouped listing."""
import datetime as dt

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import messages
from app.db import get_db
from app.deps import CurrentUser, get_report_or_403
from app.messages import (
    FILL_ALL_BEFORE_SUBMIT,
    NO_ACCESS,
    NOT_FOUND,
    REPORT_BUSY,
    SUBMIT_SUCCESS,
)
from app.models import (
    AutosaveSnapshot,
    Lab,
    LabReport,
    ReportAttachment,
    ReportField,
    ReportFieldError,
    TeacherComment,
    User,
)
from app.schemas import (
    AutosaveIn,
    AutosaveOut,
    CheckMeasurementsOut,
    FieldErrorOut,
    ReportOut,
    SubmitOut,
)
from app.services import lab_configs, report_state
from app.services.orchestrator import run_full_check, run_measurement_check

router = APIRouter()


def _field_out(field: ReportField) -> dict:
    return {
        "field_key": field.field_key,
        "value": (field.value_json or {}).get("value"),
        "field_type": field.field_type,
        "is_measurement": field.is_measurement,
    }


def _report_out(db: Session, report: LabReport, for_teacher: bool = False) -> ReportOut:
    lab = report.lab
    student = report.student
    errors = db.scalars(select(ReportFieldError).where(ReportFieldError.report_id == report.id)).all()
    comments = db.scalars(select(TeacherComment).where(TeacherComment.report_id == report.id)).all()
    atts = db.scalars(select(ReportAttachment).where(ReportAttachment.report_id == report.id)).all()
    error_outs = [
        FieldErrorOut(
            field_key=error.field_key,
            severity=error.severity,
            source=error.source,
            message=error.message if for_teacher else messages.for_student(error.message),
            resolved_by_teacher=error.resolved_by_teacher,
        )
        for error in errors
    ]
    comment_outs = []
    for c in comments:
        teacher = db.get(User, c.teacher_id)
        comment_outs.append({"id": c.id, "field_key": c.field_key, "text": c.text, "teacher_fio": teacher.fio if teacher else None, "created_at": c.created_at})
    return ReportOut(
        id=report.id,
        lab_id=report.lab_id,
        lab_number=str(lab.number),
        lab_title=lab.title,
        student_id=report.student_id,
        student_fio=student.fio if student else None,
        teacher_id=report.teacher_id,
        status=report.status,
        submitted_at=report.submitted_at,
        returned_at=report.returned_at,
        graded_at=report.graded_at,
        grade=report.grade,
        fields=[_field_out(f) for f in report.fields],
        errors=error_outs,
        comments=comment_outs,  # type: ignore[arg-type]
        attachments=[{"id": a.id, "field_key": a.field_key, "filename": a.filename, "mime": a.mime, "size": a.size} for a in atts],
    )


@router.post("/reports/{lab_id}/open", response_model=ReportOut)
def open_report(lab_id: int, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Открыть/создать отчет по л/р (студент). Заблокировано, пока «на проверке»."""
    lab = db.get(Lab, lab_id)
    if lab is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if user.role != "student":
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    report = db.scalar(select(LabReport).where(LabReport.student_id == user.id, LabReport.lab_id == lab_id))
    if report is None:
        report = LabReport(
            student_id=user.id,
            lab_id=lab_id,
            status="draft",
            teacher_id=user.teacher_id,
        )
        db.add(report)
        db.commit()
    elif report.status == "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, REPORT_BUSY)
    return _report_out(db, report)


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: int, user: User = CurrentUser, db: Session = Depends(get_db)):
    report = get_report_or_403(report_id, user, db)
    return _report_out(db, report, for_teacher=user.role != "student")


@router.put("/reports/{report_id}/autosave", response_model=AutosaveOut)
def autosave(
    report_id: int,
    payload: AutosaveIn,
    user: User = CurrentUser,
    db: Session = Depends(get_db),
):
    """Автосохранение: upsert report_fields + snapshot."""
    report = get_report_or_403(report_id, user, db)
    if user.role == "student" and not report_state.is_editable(report.status):
        raise HTTPException(status.HTTP_409_CONFLICT, REPORT_BUSY)
    saved = 0
    for item in payload.fields:
        field_type = next(
            (f["type"] for f in lab_configs.get_lab_config(report.lab.number).get("fields", []) if f.get("key") == item.field_key),
            "text",
        )
        existing = db.scalar(
            select(ReportField).where(ReportField.report_id == report_id, ReportField.field_key == item.field_key)
        )
        value_json = {"value": item.value}
        is_measurement = next(
            (
                bool(f.get("measurement"))
                for f in lab_configs.get_lab_config(report.lab.number).get("fields", [])
                if f.get("key") == item.field_key
            ),
            False,
        )
        if existing:
            existing.value_json = value_json
            existing.field_type = field_type
            existing.is_measurement = is_measurement
        else:
            db.add(
                ReportField(
                    report_id=report_id,
                    field_key=item.field_key,
                    field_type=field_type,
                    value_json=value_json,
                    is_measurement=is_measurement,
                )
            )
        saved += 1
    db.add(AutosaveSnapshot(report_id=report_id, payload_json={"fields": [f.model_dump() for f in payload.fields]}))
    db.commit()
    return AutosaveOut(saved_fields=saved, status="ok")


@router.post("/reports/{report_id}/check-measurements", response_model=CheckMeasurementsOut)
def check_measurements(report_id: int, user: User = CurrentUser, db: Session = Depends(get_db)):
    """«проверить измерения» — только измерения (оранжевые поля), синхронно."""
    report = get_report_or_403(report_id, user, db)
    if not report_state.is_editable(report.status):
        raise HTTPException(status.HTTP_409_CONFLICT, "Отчет сейчас недоступен для редактирования")
    ok, message, errors = run_measurement_check(db, report)
    return CheckMeasurementsOut(
        ok=ok,
        message=message,
        errors=[FieldErrorOut(field_key=e.field_key, severity=e.severity, source="auto", message=e.message) for e in errors],
    )


def _all_required_filled(db: Session, report: LabReport) -> bool:
    cfg = lab_configs.get_lab_config(report.lab.number)
    values = {f.field_key: (f.value_json or {}).get("value") for f in report.fields}
    for f in cfg.get("fields", []):
        if not f.get("required") or f.get("type") in ("section", "notice"):
            continue
        if values.get(f["key"]) in (None, "", [], {}):
            return False
    return True


@router.post("/reports/{report_id}/submit", response_model=SubmitOut)
def submit_report(
    report_id: int,
    background: BackgroundTasks,
    user: User = CurrentUser,
    db: Session = Depends(get_db),
    check_now: bool = True,
):
    """Подтверждение отправки отчета (Yes)."""
    report = get_report_or_403(report_id, user, db)
    if user.role != "student":
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    if report.status == "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, REPORT_BUSY)
    if report.status == "graded":
        raise HTTPException(status.HTTP_409_CONFLICT, "Отчет уже оценен; редактирование закрыто")
    if not _all_required_filled(db, report):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, FILL_ALL_BEFORE_SUBMIT)
    report_state.assert_transition(report.status, "submitted")
    report.status = "submitted"
    report.submitted_at = dt.datetime.now(dt.UTC)
    db.commit()
    # Проверка — всегда в фоне; при ошибке кода проверки отчет всё равно отправлен.
    background.add_task(_background_check, report_id)
    return SubmitOut(ok=True, message=SUBMIT_SUCCESS, report_status="submitted")


def _background_check(report_id: int):
    from app.db import SessionLocal

    session = SessionLocal()
    try:
        report = session.get(LabReport, report_id)
        if report is not None:
            try:
                run_full_check(session, report)
            except Exception:
                # даже при ошибке проверки отчет остаётся отправленным
                try:
                    session.commit()
                except Exception:
                    session.rollback()
    finally:
        session.close()


@router.get("/teacher/reports", response_model=list[dict])
def teacher_grouped_reports(user: User = CurrentUser, db: Session = Depends(get_db)):
    """Список отчетов: Группа → Л/р → ФИО + дата/время."""
    if user.role != "teacher":
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    rows = (
        db.scalars(
            select(LabReport)
            .where(LabReport.teacher_id == user.id, LabReport.submitted_at.is_not(None))
            .order_by(LabReport.submitted_at.desc())
        )
        .all()
    )
    out = []
    for report in rows:
        student = report.student
        group_name = student.group.name if student.group else "—"
        out.append(
            {
                "report_id": report.id,
                "group_name": group_name,
                "lab_number": report.lab.number,
                "lab_title": report.lab.title,
                "student_fio": student.fio,
                "submitted_at": report.submitted_at.isoformat() if report.submitted_at else None,
                "status": report.status,
                "grade": report.grade,
            }
        )
    return out
