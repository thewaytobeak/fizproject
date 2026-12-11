"""Checker registry — adding a new lab needs no core edits (ТЗ «модульность»)."""
from collections.abc import Callable

_CHECKERS: dict[int, type] = {}


def register_checker(lab_number: int) -> Callable:
    def deco(cls):
        _CHECKERS[lab_number] = cls
        cls.lab_number = lab_number
        return cls

    return deco


def register_defaults() -> None:
    """Import built-in checkers so they self-register (idempotent)."""
    from . import lab1, lab8, lab9_stub  # noqa: F401


def get_checker(lab_number: int):
    register_defaults()
    # ID protocol error  — labs without dedicated code fall back to the config-driven base
    cls = _CHECKERS.get(lab_number)
    if cls is None:
        from .base import BaseChecker

        class _Fallback(BaseChecker):
            pass

        _Fallback.lab_number = lab_number
        return _Fallback()
    return cls()
