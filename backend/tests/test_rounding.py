"""Unit tests: проверка округления погрешности до первой значащей цифры (ТЗ 3 п.2)."""
from app.services.rounding_check import check_rounding, first_significant_digit, rounds_to_first_significant


def test_zero_significant_digits():
    assert first_significant_digit(0.00412) == 4
    assert first_significant_digit(345) == 3
    assert first_significant_digit(27) == 2
    assert first_significant_digit(0.900) == 9
    assert first_significant_digit(0.0999) == 9


def test_rounded_correct():
    assert rounds_to_first_significant(0.004) is True
    assert rounds_to_first_significant(30) is True
    assert rounds_to_first_significant(0.5) is True
    assert rounds_to_first_significant(0.10) is True
    assert rounds_to_first_significant(300) is True
    assert rounds_to_first_significant(1) is True


def test_rounded_incorrect():
    assert rounds_to_first_significant(0.0041) is False
    assert rounds_to_first_significant(34) is False      # 34 → должно быть 30
    assert rounds_to_first_significant(34.5) is False
    assert rounds_to_first_significant(0.123) is False
    assert rounds_to_first_significant(None) is False


def test_helper():
    assert check_rounding(0.06) is True
    assert check_rounding("0.063") is False  # strings accepted but must still round correctly
    assert check_rounding(None) is False
