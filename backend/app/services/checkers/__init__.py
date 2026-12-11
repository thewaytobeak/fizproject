"""Checker subsystem: one checker per lab (ТЗ 3 «отдельный скрипт проверки на каждый вид л/р»)."""
from .base import BaseChecker, CheckResult, FieldErrorInfo
from .lab1 import Lab1Checker
from .lab8 import Lab8Checker
from .lab9_stub import Lab9Checker
from .registry import get_checker, register_checker, register_defaults

__all__ = [
    "BaseChecker",
    "CheckResult",
    "FieldErrorInfo",
    "Lab1Checker",
    "Lab8Checker",
    "Lab9Checker",
    "get_checker",
    "register_checker",
    "register_defaults",
]
