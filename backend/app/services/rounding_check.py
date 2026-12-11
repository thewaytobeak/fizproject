"""Check that uncertainty is rounded to the FIRST significant digit (ТЗ 3.2)." """
import math


def first_significant_digit(value: float) -> int:
    """Return the first significant digit (1..9) of a positive value.
    0.00412 -> 4 ; 345 -> 3 ; 27 -> 2"""
    if value <= 0:
        return 0
    exp = math.floor(math.log10(value))
    mantissa = value / 10**exp
    return int(mantissa)


def round_to_first_significant(value: float) -> float:
    """Round a value to ONE significant digit (half-up): 0.0255 -> 0.03 ; 19.34 -> 20."""
    if value is None:
        return None
    value = float(value)
    if value == 0 or not math.isfinite(value):
        return value
    sign = -1.0 if value < 0 else 1.0
    value = abs(value)
    exp = math.floor(math.log10(value))
    mantissa = value / 10**exp
    rounded = math.floor(mantissa + 0.5)
    if rounded >= 10.0:  # e.g. 9.96 -> 10 → order-of-magnitude bump
        rounded = 1.0
        exp += 1
    return sign * rounded * 10.0**exp


def rounds_to_first_significant(value: float, eps: float = 1e-9) -> bool:
    """True if `value` has at most one significant digit, i.e. rounding is correct
    up to float noise: 0.004 -> ok, 0.0041 -> not ok, 34 -> ok, 34.5 -> not ok."""
    if value is None:
        return False
    value = abs(float(value))
    if not math.isfinite(value) or value == 0:
        return True  # zero/infinite — handled by other validators
    exp = math.floor(math.log10(value))
    mantissa = value / 10**exp
    # exact requirement: digits after the first are zero (with a tiny epsilon)
    remainder = mantissa - int(mantissa)
    return remainder < eps or (1 - remainder) < eps


def check_rounding(value: float | None) -> bool:
    """Public helper used by all lab checkers."""
    if value is None:
        return False
    try:
        return rounds_to_first_significant(float(value))
    except (TypeError, ValueError):
        return False
