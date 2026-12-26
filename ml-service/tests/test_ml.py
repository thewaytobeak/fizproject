"""ml-service tests: LLM checklist logic, conditional items, similarity, graceful degradation, ANN stub."""
import base64

import pytest
from fastapi.testclient import TestClient

from app.llm.providers import MockProvider, get_provider
from app.main import app
from app.similarity import find_max_match, reference_similarity, similarity_percent

CHECKLIST_LAB1 = [
    {"id": "measured_mass_diameter_height", "description": "Сформулировано, что измерены масса, диаметр и высота образца", "required": True},
    {"id": "density_computed", "description": "Сформулировано, что на основе измерений определена плотность", "required": True},
    {"id": "material_identified", "description": "По значению плотности верно идентифицирован материал", "required": True},
    {"id": "dominant_error_source", "description": "Определено, погрешность какой из величин дает главный вклад", "required": True},
]


@pytest.fixture()
def ml_client(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    return TestClient(app)


def _payload(text: str, checklist=None, extras=None):
    return {
        "lab_id": "lab_1",
        "conclusion_text": text,
        "reference_text": "В работе измерены масса, диаметр и высота образца; определена плотность.",
        "checklist": checklist or CHECKLIST_LAB1,
        "conditional_results": [],
        "other_conclusions": [],
        "similarity_threshold_percent": 80,
        "reference_similarity_threshold": 0.7,
        **(extras or {})
    }


def test_health(ml_client):
    data = ml_client.get("/health").json()
    assert data["status"] == "ok"


def test_all_items_covered(ml_client):
    good = (
        "В работе измерены масса, диаметр и высота образца. По результатам определена плотность "
        "образца, она соответствует стали. Гланый вклад в общую погрешность даёт измерение высоты."
    )
    response = ml_client.post("/llm/check-conclusions", json=_payload(good))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["all_required_covered"] is True
    assert all(r["covered"] for r in data["checklist_results"])


def test_one_required_uncovered_ui_message(ml_client):
    no_material = (
        "В работе измерены масса, диаметр и высота образца. Определена плотность; "
        "главный вклад в погрешность дает масса."
    )
    data = ml_client.post("/llm/check-conclusions", json=_payload(no_material)).json()
    uncovered = [r["id"] for r in data["checklist_results"] if not r["covered"]]
    assert uncovered == ["material_identified"]
    assert data["ui_message"] == "Не выполнен обязательный пункт: По значению плотности верно идентифицирован материал"


def test_multiple_required_uncovered_ui_message_lists_all(ml_client):
    data = ml_client.post("/llm/check-conclusions", json=_payload("Ничего не измеряли и не считали.")).json()
    missing = [r["id"] for r in data["checklist_results"] if not r["covered"]]
    assert len(missing) >= 2
    assert data["ui_message"].startswith("Не выполнены обязательные пункты: ")
    descriptions = {c["id"]: c["description"] for c in CHECKLIST_LAB1}
    for item_id in missing:
        assert descriptions[item_id] in data["ui_message"]


def test_typos_and_rephrasing_passed(ml_client):
    text = (
        "мы намеряли масу, диамерт и высату образчика.defined плотность. материал — сталь. "
        "оснавной вклад в общюю погрешнасть дает диамерт"
    )
    data = ml_client.post("/llm/check-conclusions", json=_payload(text)).json()
    covered = {r["id"]: r["covered"] for r in data["checklist_results"]}
    # опечатки и перефразирование не считаются нарушением
    assert covered["measured_mass_diameter_height"] is True
    assert covered["material_identified"] is True
    assert covered["dominant_error_source"] is True


def test_conditional_item_inactive_when_deviation_small(ml_client):
    checklist_lab8 = [
        {"id": "molar_mass_and_density", "description": "Определены молярная масса и плотность", "required": True},
        {"id": "explain_deviation_gt_10pct", "description": "Объяснены причины отклонения > 10%", "required": False},
    ]
    payload = _payload(
        "Определена молярная масса и плотность воздуха.",
        checklist_lab8,
        {"conditional_results": [{"id": "explain_deviation_gt_10pct", "deviation_percent": 4.0, "threshold_percent": 10}]},
    )
    data = ml_client.post("/llm/check-conclusions", json=payload).json()
    item = next(r for r in data["checklist_results"] if r["id"] == "explain_deviation_gt_10pct")
    assert item["covered"] is True  # условие не выполнено → пункт выполнен автоматически


def test_conditional_item_active_when_deviation_big(ml_client):
    checklist_lab8 = [
        {"id": "molar_mass_and_density", "description": "Определены молярная масса и плотность", "required": True},
        {"id": "explain_deviation_gt_10pct", "description": "Объяснены причины отклонения > 10%", "required": False},
    ]
    payload = _payload(
        "Определена молярная масса и плотность воздуха.",
        checklist_lab8,
        {"conditional_results": [{"id": "explain_deviation_gt_10pct", "deviation_percent": 24.0, "threshold_percent": 10}]},
    )
    data = ml_client.post("/llm/check-conclusions", json=payload).json()
    item = next(r for r in data["checklist_results"] if r["id"] == "explain_deviation_gt_10pct")
    # отклонение > 10% и объяснения причин нет → пункт не покрыт (LLM-модель решает; mock-правило ищет «герметичн»)
    assert item["covered"] is False


def test_broken_provider_degrades(ml_client):
    """LLM падает / возвращает невалидный JSON → 200 + status error + «Проверьте текст выводов вручную!»."""
    from app.settings import get_settings

    get_settings.cache_clear()
    import os

    os.environ["LLM_PROVIDER"] = "broken"
    get_settings.cache_clear()
    try:
        data = ml_client.post("/llm/check-conclusions", json=_payload("любой текст")).json()
        assert data["status"] == "error"
        assert data["ui_message"] == "Проверьте текст выводов вручную!"
    finally:
        os.environ["LLM_PROVIDER"] = "mock"
        get_settings.cache_clear()


def test_invalid_json_degrades(monkeypatch, ml_client):
    class BadJson:
        name = "badjson"

        def complete(self, system_prompt, user_prompt):
            return "это не json"

    monkeypatch.setattr("app.main.get_provider", lambda: BadJson())
    data = ml_client.post("/llm/check-conclusions", json=_payload("текст")).json()
    assert data["status"] == "error"


def test_code_block_json_accepted(monkeypatch, ml_client):
    class CodeBlock:
        name = "codeblock"

        def complete(self, system_prompt, user_prompt):
            import json

            return "```json\n" + json.dumps(
                {
                    "status": "ok",
                    "checklist_results": [
                        {"id": c["id"], "covered": True, "confidence": 0.9, "explanation": "присутствует"}
                        for c in CHECKLIST_LAB1
                    ],
                    "all_required_covered": True,
                },
                ensure_ascii=False,
            ) + "\n```"

    monkeypatch.setattr("app.main.get_provider", lambda: CodeBlock())
    data = ml_client.post("/llm/check-conclusions", json=_payload("хороший текст со сталью")).json()
    assert data["status"] == "ok" and data["all_required_covered"] is True


# --------------------------------------------------------------- similarity
def test_similarity_high_copies_detected():
    text_a = "В работе измерены масса, диаметр и высота образца цилиндрической формы и определена плотность стали"
    text_b = "В работе измерены маса, диамерт и высота образца цилиндрической формы и определена плотность стали"
    value = similarity_percent(text_a, text_b)
    assert value > 80
    match = find_max_match(text_a, [{"student_fio": "Михеев Б.А.", "group": "ФТ-210051", "text": text_b}], 80)
    assert match is not None and match["student_fio"] == "Михеев Б.А." and match["similarity_percent"] > 80


def test_similarity_different_conclusions_below_threshold():
    text_a = "Плотность соответствует стали, главный вклад дает измерение диаметра"
    text_b = "Молярная масса воздуха получилась около тридцати грамм на моль"
    assert find_max_match(text_a, [{"student_fio": "X", "group": "G", "text": text_b}], 80) is None


def test_reference_similarity_range():
    value = reference_similarity("плотность стали 7844 кг/м3", "определена плотность стали")
    assert 0.0 <= value <= 1.0


# --------------------------------------------------------------- ANN
def _png_bytes() -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(buf, format="PNG")
    return buf.getvalue()


import io


def test_ann_stub_ok_with_note(ml_client):
    encoded = base64.b64encode(_png_bytes()).decode()
    data = ml_client.post("/ann/check-graph", json={"lab_id": "lab_1", "image": encoded}).json()
    # в окружении тестов opencv может отсутствовать — либо ok с note, либо полный анализ по наличию cv2
    assert data["status"] in ("ok", "error")
    assert "note" in data


def test_ann_invalid_image_degrades(ml_client):
    data = ml_client.post("/ann/check-graph", json={"lab_id": "lab_1", "image": "###"}).json()
    assert data["status"] == "error"
    assert data["ui_message"] == "Проверьте файлы графиков вручную!"


def test_provider_factory_unknown_falls_to_mock():
    assert get_provider("unknown").name == "mock"
    assert get_provider(None).name == "mock"
    assert isinstance(get_provider("mock"), MockProvider)
