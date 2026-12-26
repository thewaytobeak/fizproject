"""ml-service FastAPI application."""
import base64
import json
import logging

from fastapi import FastAPI

from app.ann.graph_checker import get_graph_checker
from app.llm.providers import SYSTEM_PROMPT, build_check_prompt, get_provider
from app.schemas import (
    CheckConclusionsIn,
    CheckConclusionsOut,
    CheckDecryptionsIn,
    CheckDecryptionsOut,
    CheckGraphIn,
    CheckGraphOut,
    ChecklistResult,
)
from app.settings import get_settings
from app.similarity import find_max_match, reference_similarity

logger = logging.getLogger(__name__)

app = FastAPI(title="УрФУ ML-сервис проверки отчетов", version="0.1.0")

CONCLUSION_MANUAL = "Проверьте текст выводов вручную!"
GRAPHS_MANUAL = "Проверьте файлы графиков вручную!"


@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {"status": "ok", "service": "ml-service", "provider": s.llm_provider}


@app.post("/llm/check-conclusions", response_model=CheckConclusionsOut)
def check_conclusions(payload: CheckConclusionsIn) -> CheckConclusionsOut:
    """Пункты чек-листа + условные пункты + межстуденческая схожесть.


    Graceful degradation: таймаут/невалидный JSON/status error → 200 + ui_message
    «Проверьте текст выводов вручную!» — пайплайн проверки не ломается.
    """
    reference_sim = reference_similarity(payload.conclusion_text, payload.reference_text)
    try:
        provider = get_provider()
        user_prompt = build_check_prompt(payload.model_dump())
        raw = provider.complete(SYSTEM_PROMPT, user_prompt)
        data = json.loads(_strip_json(raw))
        if data.get("status") not in ("ok", None):
            return _degraded(reference_sim)
        results: list[ChecklistResult] = []
        conditional_map = {c.get("id"): c for c in payload.conditional_results or []}
        covered_by_id = {r.get("id"): bool(r.get("covered")) for r in data.get("checklist_results", [])}
        for item in payload.checklist:
            covered = covered_by_id.get(item.id)
            explanation = next((r.get("explanation", "") for r in data.get("checklist_results", []) if r.get("id") == item.id), "")
            confidence = next((float(r.get("confidence", 0.5)) for r in data.get("checklist_results", []) if r.get("id") == item.id), 0.5)
            # условный пункт: активируется только при превышении threshold_percent
            cond = conditional_map.get(item.id)
            if cond is not None:
                deviation = float(cond.get("deviation_percent", 0))
                threshold = float(cond.get("threshold_percent", 10))
                if deviation <= threshold:
                    results.append(
                        ChecklistResult(
                            id=item.id, covered=True, confidence=1.0,
                            explanation="Условие не выполнено — пункт считается выполненным автоматически",
                        )
                    )
                    continue
            if covered is None:
                covered = False
                confidence = 0.4
                explanation = "Ответ модели не содержит пункт чек-листа"
            results.append(ChecklistResult(id=item.id, covered=covered, confidence=confidence, explanation=explanation))

        max_match = find_max_match(
            payload.conclusion_text,
            [o.model_dump() for o in payload.other_conclusions],
            payload.similarity_threshold_percent,
        )
        all_required = all(r.covered for r in results if _is_required(payload, r.id))
        ui_message = _ui_message(payload, results, all_required)
        return CheckConclusionsOut(
            status="ok",
            reference_similarity=round(reference_sim, 3),
            checklist_results=results,
            all_required_covered=all_required,
            max_match=max_match,
            ui_message=ui_message,
        )
    except Exception:
        return _degraded(reference_sim)


def _strip_json(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.removeprefix("json")
    return text.strip()


def _is_required(payload: CheckConclusionsIn, item_id: str) -> bool:
    return any(item.id == item_id and item.required for item in payload.checklist)


def _ui_message(payload: CheckConclusionsIn, results: list[ChecklistResult], all_required: bool) -> str | None:
    if all_required:
        return None
    descriptions = {item.id: item.description for item in payload.checklist}
    missing = [
        descriptions.get(r.id, r.id)
        for r in results
        if not r.covered and _is_required(payload, r.id)
    ]
    if len(missing) == 1:
        return f"Не выполнен обязательный пункт: {missing[0]}"
    return "Не выполнены обязательные пункты: " + "; ".join(missing)


def _degraded(reference_sim: float) -> CheckConclusionsOut:
    return CheckConclusionsOut(status="error", reference_similarity=round(reference_sim, 3), ui_message=CONCLUSION_MANUAL)


@app.post("/llm/check-decryptions", response_model=CheckDecryptionsOut)
def check_decryptions(payload: CheckDecryptionsIn) -> CheckDecryptionsOut:
    """Расшифровки величин — same provider pipeline, simpler output (stub)."""
    try:
        provider = get_provider()
        prompt = build_check_prompt({**payload.model_dump(), "checklist": []})
        raw = provider.complete(SYSTEM_PROMPT, prompt)
        json.loads(_strip_json(raw))
        return CheckDecryptionsOut(status="ok", results=[])
    except Exception:
        return CheckDecryptionsOut(status="error", ui_message="Проверьте расшифровки величин вручную!")


@app.post("/ann/check-graph", response_model=CheckGraphOut)
def check_graph(payload: CheckGraphIn) -> CheckGraphOut:
    """ANN (CV) проверка графика: подписи осей, значения, масштаб."""
    try:
        image_bytes = base64.b64decode(payload.image, validate=False)
        if not image_bytes:
            raise ValueError("пустое изображение")
    except Exception:
        return CheckGraphOut(
            status="error",
            ui_message=GRAPHS_MANUAL,
            details={"error": "invalid base64 image"},
            note="ANN weights not found, manual check required",
        )
    checker = get_graph_checker()
    result = checker.check_image(image_bytes, payload.lab_id, payload.expected_points)
    out = CheckGraphOut(**_filter_check_graph(result))
    if out.status != "ok":
        out.ui_message = GRAPHS_MANUAL
    return out


def _filter_check_graph(raw: dict) -> dict:
    allowed = {"status", "axis_labels_ok", "axis_labels_text", "values_ok", "scale_ok", "details", "note"}
    return {k: v for k, v in raw.items() if k in allowed}
