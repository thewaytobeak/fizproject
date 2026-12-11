"""Unit tests for the safe formula evaluator (никакого eval)."""
import pytest

from app.services.formula_engine import FormulaError, evaluate, extract_names


def test_basic_expression():
    assert evaluate("(2+3)*4", {}) == 20
    assert evaluate("2**10", {}) == 1024
    assert evaluate("sqrt(9)+abs(-2)", {}) == 5
    assert evaluate("-(3-5)", {}) == 2


def test_variables():
    assert evaluate("a*b/2", {"a": 6, "b": 7}) == 21


def test_division_by_zero():
    with pytest.raises(FormulaError):
        evaluate("1/0", {})


def test_unknown_variable():
    with pytest.raises(FormulaError):
        evaluate("alpha+1", {})


def test_forbidden_calls():
    with pytest.raises(FormulaError):
        evaluate("__import__('os').system('ls')", {"__import__": 0})
    with pytest.raises(FormulaError):
        evaluate("exec('1')", {})


def test_invalid_nodes():
    with pytest.raises(FormulaError):
        evaluate("[x for x in (1,2)]", {})
    with pytest.raises(FormulaError):
        evaluate("lambda x: x", {})
    with pytest.raises(FormulaError):
        evaluate("'a'+'b'", {})


def test_names_extraction():
    assert extract_names("sqrt(a)+b*2-min(a,b)") == {"a", "b"}
    assert extract_names("sqrt(4)") == set()
