"""Lab 9 checker — config + checklist exist; numeric formulas TODO until xls/pdf arrive."""
from .base import BaseChecker
from .registry import register_checker


@register_checker(9)
class Lab9Checker(BaseChecker):
    lab_number = 9
