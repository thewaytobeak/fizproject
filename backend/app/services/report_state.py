"""Report state machine: draft → submitted → (graded | returned) → submitted …

Transition rules are validated centrally (ТЗ 4.2 «машина состояний»).
"""
ALLOWED = {
    "draft": {"submitted"},
    "submitted": {"graded", "returned", "draft"},  # draft used on 'returned' editing restart
    "returned": {"submitted", "draft"},
    "graded": set(),  # final — no edits / resubmits
}

from fastapi import HTTPException, status

from app import messages


def can_transition(title: str) -> str:
    return "draft" if title.startswith("draft") else title


def assert_transition(source: str, target: str) -> None:
    if target not in ALLOWED.get(source, set()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Недопустимый переход статуса отчета: {source} → {target}",
        )


def assert_submittable(report_status: str, filled: bool) -> None:
    if report_status == "submitted":
        # Idempotency: resend of an already submitted report
        raise HTTPException(status.HTTP_409_CONFLICT, messages.REPORT_BUSY)
    if report_status == "graded":
        raise HTTPException(status.HTTP_409_CONFLICT, "Отчет уже оценен преподавателем")
    if not filled:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, messages.FILL_ALL_BEFORE_SUBMIT)


def is_read_only(status: str) -> bool:
    """Поля не редактируются after grading; student edits only in draft/returned."""
    return status == "graded"


def is_editable(status: str) -> bool:
    return status in ("draft", "returned")
