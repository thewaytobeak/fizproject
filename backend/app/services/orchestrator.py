"""Check orchestrator.


Enforcement of ТЗ: «Если в ходе проверки происходит ошибка в коде, отчет всё равно
отправляется» — every ML sub-step is try/except-guarded and only
produces soft UI errors.
"""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import messages
from app.models import (
    AuditLog,
    LabReport,
    MLRun,
    ReportAttachment,
    ReportFieldError,
)
from app.services import ml_client
from app.services.checkers import get_checker
from app.services.checkers.base import FieldErrorInfo


def _values_dict(db: Session, report: LabReport) -> dict:
    return {f.field_key: f.value_json for f in report.fields}


def _store_auto_errors(db: Session, report_id: int, errors: list[FieldErrorInfo]) -> None:
    for err in errors:
        db.add(
            ReportFieldError(
                report_id=report_id,
                field_key=err.field_key,
                severity=err.severity,
                source="auto",
                message=err.message,
            )
        )


def _replace_errors(db: Session, report_id: int, kinds: set[str] | None = None) -> None:
    """Clear previous `auto` errors (teacher marks live in report_field_errors with source='teacher')."""
    db.execute(delete(ReportFieldError).where(ReportFieldError.report_id == report_id, ReportFieldError.source == "auto"))


def run_measurement_check(db: Session, report: LabReport) -> tuple[bool, str, list[FieldErrorInfo]]:
    """«проверить измерения» — synchronous."""
    checker = get_checker(report.lab.number)
    ctx = {"values": _values_dict(db, report)}
    result = checker.check_measurements(ctx)
    ok = result.measurement_ok and not [e for e in result.errors if e.phase == "measurement"]
    message = messages.MEASUREMENTS_OK if ok else messages.MEASUREMENTS_FAIL
    db.execute(delete(ReportFieldError).where(ReportFieldError.report_id == report.id, ReportFieldError.source == "auto"))
    if not ok:
        _store_auto_errors(db, report.id, [e for e in result.errors if e.phase == "measurement"])
    db.add(
        MLRun(
            report_id=report.id,
            kind="devices",
            status="ok" if ok else "error",
            payload_json={"phase": "measurement"},
        )
    )
    db.commit()
    return ok, message, [e for e in result.errors if e.phase == "measurement"]


def _conclusions_config(report: LabReport):
    from app.services.lab_configs import conclusions_requirements, get_lab_config

    reqs = conclusions_requirements()
    cfg = (get_lab_config(report.lab.number) or {})
    key = f"lab_{report.lab.number}"
    block = reqs.get("labs", {}).get(key)
    if block is None:
        return None
    defaults = reqs.get("defaults", {})
    checklist = block.get("checklist", [])
    cond_results = []
    values = {f.field_key: (f.value_json or {}).get("value") for f in report.fields}
    for item in checklist:
        cond = item.get("conditional")
        if not cond or cond.get("type") != "numeric_deviation":
            continue
        ref = float(cond.get("reference_value", 0))
        src = values.get(cond.get("source_field_key"), "")
        try:
            got = float(src)
        except (TypeError, ValueError):
            item = dict(item)
            item["_skipped"] = True
            continue
        deviation = abs(got - ref) / ref * 100.0
        item = dict(item)
        item["_deviation_percent"] = deviation
        cond_results.append({"id": item["id"], "deviation_percent": deviation, "threshold_percent": cond.get("threshold_percent")})
    return {
        "lab_id": key,
        "conclusion_field_key": cfg.get("conclusion_field_key", "conclusion"),
        "reference_text": block.get("reference_text", ""),
        "checklist": [
            {k: v for k, v in item.items() if not k.startswith("_")} for item in checklist
        ],
        "conditional_results": cond_results,
        "similarity_threshold_percent": float(defaults.get("similarity_threshold_percent", 80)),
        "reference_similarity_threshold": float(defaults.get("reference_similarity_threshold", 0.7)),
    }


def _other_conclusions(db: Session, report: LabReport) -> list[dict]:
    """Массив выводов других студентов по этой же л/р, отправленных по этой же л/р (п. 3.2)."""
    rows = (
        db.query(LabReport)
        .filter(
            LabReport.lab_id == report.lab_id,
            LabReport.teacher_id == report.teacher_id,
            LabReport.id != report.id,
            LabReport.submitted_at.is_not(None),
        )
        .all()
    )
    out = []
    for row in rows:
        field = next((f for f in row.fields if f.field_key == "conclusion"), None)
        if not field or not field.value_json or not field.value_json.get("value"):
            continue
        student = row.student
        out.append(
            {
                "student_fio": student.fio,
                "group": student.group.name if student.group else "",
                "text": str(field.value_json.get("value", "")),
            }
        )
    return out


def _run_llm(db: Session, report: LabReport, ml_runs: list) -> None:
    try:
        cfg = _conclusions_config(report)
        kind = "llm_conclusions"
        if cfg is None:
            ml_runs.append(MLRun(report_id=report.id, kind=kind, status="ok", payload_json={"skipped": True}))
            return
        text = ""
        for f in report.fields:
            if f.field_key == (cfg.get("conclusion_field_key") or "conclusion"):
                text = (f.value_json or {}).get("value") or ""
        other = _other_conclusions(db, report)
        data = ml_client.check_conclusions(
            lab_id=cfg["lab_id"],
            conclusion_text=text,
            reference_text=cfg["reference_text"],
            checklist=cfg["checklist"],
            conditional_results=cfg["conditional_results"],
            other_conclusions=other,
        )
        ml_runs.append(MLRun(report_id=report.id, kind=kind, status=data.get("status", "error"), payload_json=data))
        if data.get("status") != "ok":
            _store_auto_errors(db, report.id, [FieldErrorInfo("conclusion", "red", messages.CONCLUSION_MANUAL)])
            return
        required_ids = {item["id"] for item in cfg["checklist"] if item.get("required", True)}
        descriptions = {item["id"]: item.get("description") or item["id"] for item in cfg["checklist"]}
        missing = []
        for item in data.get("checklist_results", []):
            if not item.get("covered") and item.get("id") in required_ids:
                desc = descriptions.get(item["id"], item["id"])
                explanation = item.get("explanation")
                missing.append(f"{desc} ({explanation})" if explanation and explanation not in desc else desc)
        if missing:
            prefix = "Не выполнен обязательный пункт: " if len(missing) == 1 else "Не выполнены обязательные пункты: "
            db.add(
                ReportFieldError(
                    report_id=report.id,
                    field_key="conclusion",
                    severity="red",
                    source="auto",
                    message=prefix + "; ".join(missing),
                )
            )
        match = data.get("max_match")
        if match and float(match.get("similarity_percent", 0)) >= float(cfg.get("similarity_threshold_percent", 80)):
            db.add(
                ReportFieldError(
                    report_id=report.id,
                    field_key="conclusion",
                    severity="red",
                    source="auto",
                    message=(
                        f"Вывод аналогичен на {match['similarity_percent']:.0f}% отчету "
                        f"{match['student_fio']}, группа {match['group']}"
                    ),
                )
            )
    except Exception as exc:  # 'Пайплайн проверки не должен ломаться'
        try:
            ml_runs.append(MLRun(report_id=report.id, kind="llm_conclusions", status="error", error_text=str(exc)[:500]))
        except Exception:
            pass
        _store_auto_errors(db, report.id, [FieldErrorInfo("conclusion", "red", messages.CONCLUSION_MANUAL)])


def _run_ann(db: Session, report: LabReport, ml_runs: list) -> None:
    from pathlib import Path

    attachments = db.query(ReportAttachment).filter(ReportAttachment.report_id == report.id).all()
    checker = get_checker(report.lab.number)
    graphs_cfg = {g["key"]: g for g in checker.config.get("graphs", [])}
    if not attachments or not graphs_cfg:
        ml_runs.append(MLRun(report_id=report.id, kind="ann_graph", status="ok", payload_json={"skipped": True, "attachments": len(attachments)}))
        return
    for att in attachments:
        if att.field_key not in graphs_cfg:
            continue
        try:
            data = ml_client.check_graph(report.lab.number, Path(att.storage_path), None)
            ml_runs.append(MLRun(report_id=report.id, kind="ann_graph", status=data.get("status", "error"), payload_json={"field_key": att.field_key, **data}))
            if data.get("status") != "ok":
                _store_auto_errors(db, report.id, [FieldErrorInfo(att.field_key, "red", messages.GRAPHS_MANUAL)])
                continue
            if not data.get("axis_labels_ok", True):
                _store_auto_errors(db, report.id, [FieldErrorInfo(att.field_key, "red", "Подписи осей не распознаны или некорректны")])
            if not data.get("scale_ok", True):
                _store_auto_errors(db, report.id, [FieldErrorInfo(att.field_key, "yellow", "Неверный выбор масштаба")])
            if not data.get("values_ok", True):
                _store_auto_errors(db, report.id, [FieldErrorInfo(att.field_key, "red", "Значения на графике не соответствуют таблице")])
        except Exception as exc:
            try:
                ml_runs.append(MLRun(report_id=report.id, kind="ann_graph", status="error", error_text=str(exc)[:500]))
            except Exception:
                pass
            _store_auto_errors(db, report.id, [FieldErrorInfo(att.field_key, "red", messages.GRAPHS_MANUAL)])


def run_full_check(db: Session, report: LabReport) -> None:
    """Background task after submit. Never raises; report stays submitted either way."""
    ml_runs: list[MLRun] = []
    try:
        checker = get_checker(report.lab.number)
        ctx = {"values": _values_dict(db, report)}
        result = checker.check(ctx)
        ml_runs.append(
            MLRun(
                report_id=report.id,
                kind="devices",
                status="ok" if all(e.severity != "red" for e in result.errors) else "error",
                payload_json={"errors": [e.__dict__ | {"phase": e.phase} for e in result.errors]},
            )
        )
        _store_auto_errors(db, report.id, [e for e in result.errors if e.phase == "submit" or e.phase == "measurement"])
    except Exception as exc:
        ml_runs.append(MLRun(report_id=report.id, kind="calc", status="error", error_text=str(exc)[:500]))
    _run_llm(db, report, ml_runs)
    _run_ann(db, report, ml_runs)
    for run in ml_runs:
        db.add(run)
    db.add(
        AuditLog(
            actor_id=report.student_id,
            action="auto_check",
            entity="lab_report",
            entity_id=report.id,
            payload_json={"ml_runs": len(ml_runs)},
        )
    )
    db.commit()
