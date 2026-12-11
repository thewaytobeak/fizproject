"""ML-service HTTP client with timeouts and graceful degradation (ТЗ 4.3)."""
import base64
from pathlib import Path

import httpx

from app.config import get_settings

CONCLUSION_MANUAL = "Проверьте текст выводов вручную!"
GRAPHS_MANUAL = "Проверьте файлы графиков вручную!"


def _client() -> httpx.Client:
    s = get_settings()
    return httpx.Client(timeout=s.ml_call_timeout_seconds)


def _base() -> str:
    return get_settings().ml_service_url.rstrip("/")


def check_conclusions(
    lab_id: str,
    conclusion_text: str,
    reference_text: str,
    checklist: list[dict],
    conditional_results: list[dict] | None = None,
    other_conclusions: list[dict] | None = None,
) -> dict:
    """POST /llm/check-conclusions — never raises; degraded → {'status': 'error', ...}."""
    payload = {
        "lab_id": lab_id,
        "conclusion_text": conclusion_text,
        "reference_text": reference_text,
        "checklist": checklist,
        "conditional_results": conditional_results or [],
        "other_conclusions": other_conclusions or [],
    }
    try:
        response = _client().post(f"{_base()}/llm/check-conclusions", json=payload)
        response.raise_for_status()
        data = response.json()
        if data.get("status") not in ("ok", "error"):
            return {"status": "error", "ui_message": CONCLUSION_MANUAL}
        return data
    except Exception as exc:  # timeout, connection, invalid JSON — graceful degradation
        return {"status": "error", "ui_message": CONCLUSION_MANUAL, "detail": str(exc)}


def check_decryptions(lab_id: str, fields: dict) -> dict:
    """POST /llm/check-decryptions — расшифровок величин check stub (same degradation)."""
    payload = {"lab_id": lab_id, "fields": fields}
    try:
        response = _client().post(f"{_base()}/llm/check-decryptions", json=payload)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        return {"status": "error", "ui_message": "Проверьте расшифровки величин вручную!", "detail": str(exc)}


def check_graph(lab_id: str, image_path: Path, expected_points: list | None = None) -> dict:
    """POST /ann/check-graph with base64-encoded image."""
    try:
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {"lab_id": lab_id, "image": b64}
        if expected_points:
            payload["expected_points"] = expected_points
        response = _client().post(f"{_base()}/ann/check-graph", json=payload)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        return {"status": "error", "ui_message": GRAPHS_MANUAL, "detail": str(exc)}
