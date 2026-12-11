"""Graceful degradation ML (ТЗ 4.3): при падении LLM/ANN отчет всё равно отправлен,
в report_field_errors появляются надписи «Проверьте … вручную!», пайплайн не ломается."""
import pytest
from sqlalchemy import select

from app import messages
from app.db import SessionLocal
from app.models import LabReport, MLRun, ReportField, ReportFieldError
from app.services import ml_client, orchestrator

from .conftest import auth, login

FULL_VALUES = {
    "sample_number": 27, "mass_name": "Весы электронные цифровые ВК-300", "mass_limit": 300, "mass_limit_unit": "г",
    "mass_division": 0.01, "mass_division_unit": "г", "mass_theta": 0.005, "mass_theta_unit": "г",
    "dia_name": "Микрометр", "dia_limit": 25, "dia_limit_unit": "мм", "dia_division": 0.01,
    "dia_division_unit": "мм", "dia_theta": 0.004, "dia_theta_unit": "мм",
    "mass_m": 47.3, "theta_m_reading": 0.005,
    "d_1": 15.95, "d_2": 15.94, "d_3": 15.96, "d_4": 15.96, "d_5": 15.94, "theta_d_reading": 0.004,
    "h_1": 30.2, "h_2": 30.2, "h_3": 30.1, "h_4": 30.2, "h_5": 30.2, "theta_h_reading": 0.004,
    "delta_m": 0.0078, "d_mean": 15.95, "dia_sum": 0.0004, "s_d": 0.0045, "eps_d": 0.0124, "delta_d": 0.0130,
    "h_mean": 30.18, "height_sum": 0.008, "s_h": 0.0199, "eps_h": 0.0552, "delta_h": 0.0555,
    "density": 7844, "gamma": 0.0025, "delta_rho": 20,
    "conclusion": "Вывод студента",
}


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
        # отчет остался в статусе submitted (отправлен преподавателю)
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
                {"id": "density_computed", "covered": True, "confidence": 0.9, "explanation": "ок"},
                {"id": "material_identified", "covered": False, "confidence": 0.88, "explanation": "Материал не назван"},
                {"id": "dominant_error_source", "covered": True, "confidence": 0.8, "explanation": "ок"},
            ],
            "all_required_covered": False,
            "max_match": None,
            "ui_message": "Не выполнен обязательный пункт: по значению плотности не идентифицирован материал",
        },
    )
    with SessionLocal() as db:
        errors = db.scalars(select(ReportFieldError).where(ReportFieldError.report_id == report_id)).all()
        assert any("Материал" in (e.message or "") for e in errors if e.field_key == "conclusion")


def test_cross_student_similarity_message(client, seeded_users, monkeypatch):
    """Сообщение «Вывод аналогичен на …% отчету Фамилия И.О., группа XX-XXXXXX» (ТЗ 3.2)."""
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
