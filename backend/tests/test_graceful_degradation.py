"""Graceful degradation ML: при падении LLM/ANN отчет всё равно отправлен
в report_field_errors появляются надписи «Проверьте … вручную!», пайплайн не ломается."""
import pytest
from sqlalchemy import select

from app import messages
from app.db import SessionLocal
from app.models import LabReport, MLRun, ReportField, ReportFieldError
from app.services import ml_client, orchestrator

from .conftest import auth, login

# Все вычисленные поля студент вводит сам (совпадает с GOOD_LAB1 из test_checkers.py)
from .test_checkers import GOOD_LAB1 as FULL_VALUES


def _store_fields(report_id: int) -> None:
    with SessionLocal() as db:
        if db.scalar(select(ReportField).where(ReportField.report_id == report_id, ReportField.field_key == "mass_m")):
            return
        for key, value in FULL_VALUES.items():
            db.add(
                ReportField(
                    report_id=report_id,
                    field_key=key,
                    field_type="text",
                    value_json={"value": value},
                    is_measurement=False,
                )
            )
        db.commit()


def _submitted_report(client, token: str, lab_number: int = 1) -> int:
    labs = client.get("/labs", headers=auth(token)).json()
    lab = next(l for l in labs if l["number"] == lab_number)
    report = client.post(f"/reports/{lab['id']}/open", headers=auth(token)).json()
    _store_fields(report["id"])
    response = client.post(f"/reports/{report['id']}/submit", headers=auth(token))
    assert response.status_code == 200
    assert response.json()["message"] == messages.SUBMIT_SUCCESS
    return report["id"]


def _run_check_with(monkeypatch, report_id: int, llm_result: dict, graph_result: dict | None = None) -> None:
    with SessionLocal() as db:
        report = db.get(LabReport, report_id)
        assert report is not None
        monkeypatch.setattr(ml_client, "check_conclusions", lambda *a, **kw: llm_result)
        monkeypatch.setattr(ml_client, "check_graph", lambda *a, **kw: graph_result or {"status": "ok"})
        try:
            orchestrator.run_full_check(db, report)
        except Exception as exc:  # пайплайн не должен ломаться
            pytest.fail(f"run_full_check raised: {exc}")


def test_llm_crash_report_still_submitted_with_manual_warning(client, seeded_users, monkeypatch):
    token = login(client, "student1", "student123")
    report_id = _submitted_report(client, token, 1)
    _run_check_with(
        monkeypatch,
        report_id,
        {"status": "error", "ui_message": messages.CONCLUSION_MANUAL},
    )
    with SessionLocal() as db:
        errors = db.scalars(select(ReportFieldError).where(ReportFieldError.report_id == report_id)).all()
        assert any(
            e.field_key == "conclusion" and e.source == "auto" and e.severity == "red"
            and e.message == messages.CONCLUSION_MANUAL
            for e in errors
        ), errors
        runs = db.scalars(select(MLRun).where(MLRun.report_id == report_id)).all()
        assert any(r.kind == "llm_conclusions" and r.status in ("error", "ok") for r in runs)
        # отчет остался в статусе submitted (отправлен)
        report = db.get(LabReport, report_id)
        assert report.status == "submitted"


def test_llm_uncovered_required_item(client, seeded_users, monkeypatch):
    token = login(client, "student1", "student123")
    report_id = _submitted_report(client, token, 1)
    _run_check_with(
        monkeypatch,
        report_id,
        {
            "status": "ok",
            "reference_similarity": 0.4,
            "checklist_results": [
                {"id": "measured_mass_diameter_height", "covered": True, "confidence": 0.9, "explanation": "ок"},
                {"id": "density_computed", "covered": False, "confidence": 0.4, "explanation": ""},
                {"id": "material_identified", "covered": False, "confidence": 0.88, "explanation": "Материал не назван"},
                {"id": "dominant_error_source", "covered": True, "confidence": 0.8, "explanation": "ок"},
            ],
            "all_required_covered": False,
            "max_match": None,
            "ui_message": "Не выполнены обязательные пункты: …",
        },
    )
    with SessionLocal() as db:
        errors = db.scalars(select(ReportFieldError).where(ReportFieldError.report_id == report_id)).all()
        messages_out = [e.message or "" for e in errors if e.field_key == "conclusion"]
        assert any("По значению плотности верно идентифицирован материал" in m for m in messages_out), messages_out
        assert any("на основе измерений определена плотность" in m for m in messages_out), messages_out


def test_cross_student_similarity_message(client, seeded_users, monkeypatch):
    """Сообщение «Вывод аналогичен на …% отчету Фамилия И.О., группа XX-XXXXXX»."""
    token = login(client, "student1", "student123")
    report_id = _submitted_report(client, token, 1)
    _run_check_with(
        monkeypatch,
        report_id,
        {
            "status": "ok",
            "reference_similarity": 0.9,
            "checklist_results": [
                {"id": "measured_mass_diameter_height", "covered": True, "confidence": 0.95, "explanation": "ок"},
                {"id": "density_computed", "covered": True, "confidence": 0.95, "explanation": "ок"},
                {"id": "material_identified", "covered": True, "confidence": 0.95, "explanation": "ок"},
                {"id": "dominant_error_source", "covered": True, "confidence": 0.95, "explanation": "ок"},
            ],
            "all_required_covered": True,
            "max_match": {
                "student_fio": "Михеев Б.А.", "group": "ФТ-210051", "similarity_percent": 92.4,
            },
            "ui_message": None,
        },
    )
    with SessionLocal() as db:
        errors = db.scalars(select(ReportFieldError).where(ReportFieldError.report_id == report_id)).all()
        assert any(
            "Вывод аналогичен на 92% отчету Михеев Б.А., группа ФТ-210051" in (e.message or "") for e in errors
        ), [e.message for e in errors]
