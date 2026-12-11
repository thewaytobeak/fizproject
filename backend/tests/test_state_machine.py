"""Report state machine tests (ТЗ 4.2: draft → submitted → graded/returned → submitted …)."""
import pytest
from fastapi import HTTPException

from app.services import report_state


def test_allowed_paths():
    assert report_state.ALLOWED["draft"] == {"submitted"}
    assert "graded" in report_state.ALLOWED["submitted"]
    assert "returned" in report_state.ALLOWED["submitted"]
    assert "submitted" in report_state.ALLOWED["returned"]
    assert "draft" in report_state.ALLOWED["returned"]  # returned → правки → снова draft


def test_graded_is_final():
    assert report_state.ALLOWED["graded"] == set()
    with pytest.raises(HTTPException):
        report_state.assert_transition("graded", "submitted")


def test_invalid_transitions():
    with pytest.raises(HTTPException):
        report_state.assert_transition("draft", "graded")
    with pytest.raises(HTTPException):
        report_state.assert_transition("draft", "returned")


def test_read_only():
    assert report_state.is_read_only("graded")
    assert not report_state.is_read_only("submitted")
    assert report_state.is_editable("returned")
    assert not report_state.is_editable("submitted")
