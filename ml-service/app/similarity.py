"""Cross-student plagiarism check and reference similarity (ТЗ 3.2).

Fast local filter with rapidfuzz normalization (embedding models optional;
LLM only for border cases — handled upstream via `borderline` details).
"""
import re

from rapidfuzz import fuzz

STOP_WORDS = {
    "и", "в", "на", "с", "по", "для", "из", "что", "как", "это", "при", "был", "была", "было", "не", "а", "то",
}


def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text)
    words = [w for w in text.split() if w not in STOP_WORDS]
    return " ".join(words)


def similarity_percent(a: str, b: str) -> float:
    """Combined lexical similarity: token-sort over normalized texts (0..100)."""
    na, nb = normalize_text(a), normalize_text(b)
    if not na or not nb:
        return 0.0
    return float(
        0.5 * fuzz.token_sort_ratio(na, nb) + 0.5 * fuzz.token_set_ratio(na, nb)
    )


def reference_similarity(student_text: str, reference_text: str) -> float:
    """Semantic similarity with the reference (0..1) — normalized word overlap."""
    if not student_text or not reference_text:
        return 0.0
    return similarity_percent(student_text, reference_text) / 100.0


def find_max_match(student_text: str, others: list[dict], threshold_percent: float) -> dict | None:
    """Return {student_fio, group, similarity_percent} for the most similar other report (≥ threshold)."""
    best: dict | None = None
    best_value = 0.0
    for other in others or []:
        value = similarity_percent(student_text, other.get("text", ""))
        if value > best_value:
            best_value = value
            best = {
                "student_fio": other.get("student_fio", ""),
                "group": other.get("group", ""),
                "similarity_percent": round(value, 1),
            }
    if best and best_value >= threshold_percent:
        return best
    return None
