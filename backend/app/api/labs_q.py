"""Labs endpoints: list + per-lab config for the student report page."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import CurrentUser, get_lab_by_id
from app.messages import LAB_IN_PROGRESS, NOT_FOUND
from app.models import Lab, LabReport, User
from app.services import lab_configs

router = APIRouter()


@router.get("", response_model=list[dict])
def list_labs(user: User = CurrentUser, db: Session = Depends(get_db)):
    """Список «Лабораторная работа №N «…»»; labs 2..7 — inactive stubs."""
    labs = db.scalars(select(Lab).order_by(Lab.number)).all()
    reports_by_lab = {}
    if user.role == "student":
        rows = db.scalars(select(LabReport).where(LabReport.student_id == user.id)).all()
        reports_by_lab = {r.lab_id: r for r in rows}
    out = []
    for lab in labs:
        item = {
            "id": lab.id,
            "number": lab.number,
            "title": f"Лабораторная работа №{lab.number} «{lab.title}»",
            "short_title": lab.title,
            "is_active": lab.is_active,
            "message": None if lab.is_active else LAB_IN_PROGRESS,
        }
        report = reports_by_lab.get(lab.id)
        item["my_report_id"] = report.id if report else None
        item["report_status"] = report.status if report else None
        item["grade"] = report.grade if report else None
        item["returned_at"] = report.returned_at.isoformat() if report and report.returned_at else None
        out.append(item)
    return out


@router.get("/{lab_id}", response_model=dict)
def lab_detail(lab_id: int, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Per-lab page payload: DB row + YAML form schema for the 1:1 renderer."""
    lab = get_lab_by_id(db, lab_id)
    cfg = lab_configs.get_lab_config(lab.number)
    if cfg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    schema = {
        "lab": cfg.get("lab", {}),
        "fields": cfg.get("fields", []),
        "calc_fields": cfg.get("calc_fields", []),
        "instruments": cfg.get("instruments", {}),
        "sketch": cfg.get("sketch"),
        "validators": cfg.get("validators", []),
        "rounding_fields": cfg.get("rounding_fields", []),
        "graphs": cfg.get("graphs", []),
        "derived_vars": cfg.get("derived_vars", []),
    }
    report = None
    if user.role == "student":
        report = db.scalar(select(LabReport).where(LabReport.student_id == user.id, LabReport.lab_id == lab_id))
    return {
        "id": lab.id,
        "number": lab.number,
        "title": f"Лабораторная работа №{lab.number} «{lab.title}»",
        "is_active": lab.is_active,
        "schema": schema,
        "autosave_interval_seconds": get_settings().autosave_interval_seconds,
        "my_report_id": report.id if report else None,
        "report_status": report.status if report else None,
        "grade": report.grade if report else None,
    }
