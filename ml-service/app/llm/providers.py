"""LLM provider abstraction: OpenAIProvider (default), LocalProvider (ollama), MockProvider."""
import json
import logging
import re
from typing import ClassVar, Protocol

import httpx

from app.settings import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты — эксперт-физик, проверяющий лабораторные отчеты студентов УрФУ.
Проверь текст вывода по чек-листу и верни СТРОГО валидный JSON.
Правила:
- Опечатки и перефразирование НЕ считаются нарушением, если физический смысл пункта сохранен.
- covered=true только если содержание пункта явно присутствует в тексте студента.
- Не выдумывай факты; при сомнении — covered=false и короткое explanation.
- Поля explanation и ui_message — на русском. Никакого текста вне JSON.
"""


def build_check_prompt(payload: dict) -> str:
    """User message: reference + checklist + student text."""
    checklist_json = json.dumps(payload.get("checklist", []), ensure_ascii=False, indent=2)
    conditional = json.dumps([c for c in payload.get("conditional_results", [])], ensure_ascii=False, indent=2)
    others = json.dumps([o for o in payload.get("other_conclusions", [])], ensure_ascii=False, indent=2)
    return (
        "Эталонный вывод:\n"
        f"{payload.get('reference_text', '')}\n\n"
        "Чек-лист (пункты для проверки):\n"
        f"{checklist_json}\n\n"
        "Условные пункты (активированы при отклонении численного результата):\n"
        f"{conditional}\n\n"
        "Тексты выводов других студентов (для межстуденческой схожести):\n"
        f"{others}\n\n"
        "Текст вывода студента:\n"
        f"{payload.get('conclusion_text', '')}\n\n"
        "Верни строго JSON без пояснений — см. системный промт."
    )


class LLMProvider(Protocol):
    name: str

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return raw model text (raises on failure — callers degrade gracefully)."""
        ...


class OpenAIProvider:
    """OpenAI-compatible chat completions (default provider)."""

    name = "openai"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        s = get_settings()
        if not s.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY не задан")
        payload = {
            "model": s.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {s.openai_api_key}"}
        response = httpx.post(
            f"{s.openai_base_url.rstrip('/')}/chat/completions",
            json=payload,
            headers=headers,
            timeout=s.llm_timeout_seconds,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


class LocalProvider:
    """Ollama (local GGUF models) — interface-compatible fallback."""

    name = "local"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        s = get_settings()
        payload = {
            "model": s.ollama_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
        }
        response = httpx.post(
            f"{s.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=s.llm_timeout_seconds * 2,
        )
        response.raise_for_status()
        return response.json()["message"]["content"]


class MockProvider:
    """Deterministic provider for tests and offline demo (keyword rules + fuzzy coverage)."""

    name = "mock"

    _MATERIALS = ("стал", "алюмин", "латун", "мед", "титан", "бронз", "желез", "золот")  # основы слов

    # min_hits: сколько ключевых признаков должно найтись; exact_only: без fuzzy (короткие слова дают ложные похожести)
    RULES: ClassVar[dict] = {
        "measured_mass_diameter_height": {"keywords": ["масс", "диам", "высот"], "min_hits": 2},
        "density_computed": {"keywords": ["плотност"], "min_hits": 1},
        "material_identified": {"keywords": list(_MATERIALS), "min_hits": 1, "exact_only": True},
        "dominant_error_source": {
            "keywords": ["вклад", "погрешност", "причин", "неровн", "прибор", "главн", "основн"],
            "min_hits": 2,
        },
        "molar_mass_and_density": {"keywords": ["молярн", "плотност"], "min_hits": 2},
        "compare_with_table_29": {"keywords": ["29", "г/моль"], "min_hits": 1},
        "explain_deviation_gt_10pct": {"keywords": ["причин", "герметичн", "погрешност"], "min_hits": 1},
        "moment_of_inertia_friction_torque": {"keywords": ["момент инерции", "трени"], "min_hits": 2},
        "linear_dependence_basic_law": {"keywords": ["линейн", "закон"], "min_hits": 2},
    }

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        from rapidfuzz import fuzz

        marker = "Текст вывода студента:"
        text = user_prompt.split(marker, 1)[1].lower() if marker in user_prompt else user_prompt.lower()

        ids = re.findall(r'\{\s*"id"\s*:\s*"([^"]+)"', user_prompt)
        results = []
        for item_id in ids:
            rule = self.RULES.get(item_id, {"keywords": [], "min_hits": 1})
            keywords = rule["keywords"]
            exact_hits = sum(1 for k in keywords if k in text)
            fuzzy_hits = exact_hits
            if not rule.get("exact_only"):
                fuzzy_hits = sum(1 for k in keywords if k in text or fuzz.partial_ratio(k, text) >= 75.0)
            hits = max(exact_hits, fuzzy_hits)
            covered = hits >= rule["min_hits"]
            explanation = (
                "Содержание пункта присутствует в тексте" if covered else "Содержание пункта не найдено в тексте"
            )
            results.append(
                {"id": item_id, "covered": covered, "confidence": 0.94 if covered else 0.7, "explanation": explanation}
            )
        payload = {
            "status": "ok",
            "checklist_results": results,
            "all_required_covered": all(r["covered"] for r in results),
        }
        return json.dumps(payload, ensure_ascii=False)


def get_provider(name: str | None = None) -> LLMProvider:
    """Provider factory; unknown/faulty names fall back to MockProvider."""
    chosen = (name or get_settings().llm_provider).lower()
    if chosen == "openai":
        return OpenAIProvider()
    if chosen == "local":
        return LocalProvider()
    if chosen == "mock":
        return MockProvider()
    if chosen == "broken":  # test hook: emulates an LLM crash for graceful degradation tests
        class _Broken:
            name = "broken"

            def complete(self, system_prompt, user_prompt):
                raise RuntimeError("LLM failure emulation")

        return _Broken()
    return MockProvider()
