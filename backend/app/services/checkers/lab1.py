"""Lab 1 «Определение плотности твердых тел правильной формы» checker.


Instrument thetas come from the instruments table (student values), validators
`sample_match` compare m / ⟨d⟩ / ⟨h⟩ against the appendix table.
"""
from .base import BaseChecker
from .registry import register_checker


@register_checker(1)
class Lab1Checker(BaseChecker):
    lab_number = 1
