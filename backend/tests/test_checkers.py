"""Unit tests for lab checkers (fixtures from report templates)."""

from app.services.checkers import get_checker


def make_ctx(values: dict) -> dict:
    return {"values": {k: {"value": v} for k, v in values.items()}}


# ---------------------------------------------------------------------------- Lab 1
GOOD_LAB1 = {
    "sample_number": 27,
    "scale_name": "Весы электронные цифровые ВК-300",
    "scale_limit": 300, "scale_limit_unit": "г", "scale_division": 0.01, "scale_division_unit": "г",
    "scale_theta": 0.005, "scale_theta_unit": "г",
    "micrometer_name": "Микрометр",
    "micrometer_limit": 25, "micrometer_limit_unit": "мм", "micrometer_division": 0.01, "micrometer_division_unit": "мм",
    "micrometer_theta": 0.004, "micrometer_theta_unit": "мм",
    "caliper_name": "Штангенциркуль",
    "caliper_limit": 250, "caliper_limit_unit": "мм", "caliper_division": 0.05, "caliper_division_unit": "мм",
    "caliper_theta": 0.05, "caliper_theta_unit": "мм",
    "mass_m": 47.27,
    "d_1": 15.94, "d_2": 15.93, "d_3": 15.92, "d_4": 15.93, "d_5": 15.91,
    "d_mean": 15.926, "dia_sum": 0.00052, "s_d": 0.0051, "eps_d": 0.01412, "delta_d": 0.01468,
    "result_d": "15.926 ± 0.01468",
    "h_1": 30.0, "h_2": 30.05, "h_3": 30.1, "h_4": 30.1, "h_5": 30.05,
    "h_mean": 30.06, "height_sum": 0.007, "s_h": 0.01871, "eps_h": 0.05182, "delta_h": 0.0720,
    "result_h": "30.06 ± 0.07664",
    "delta_m": 0.00778,
    "density": 7889.0, "gamma": 0.00315, "delta_rho": 20,
    "rho_result": "7889 ± 20 кг/м³",
    "conclusion": "текст вывода",
}


def test_lab1_good_report_ok():
    checker = get_checker(1)
    result = checker.check(make_ctx(GOOD_LAB1))
    errors = [e for e in result.errors if e.field_key != "__system__"]
    assert not [e for e in errors if e.severity == "red"], errors


def test_lab1_outlier_measurement_flagged():
    values = {**GOOD_LAB1, "d_3": 17.5}  # |d_i − ⟨d⟩| > 0.05·⟨d⟩
    checker = get_checker(1)
    measurement = checker.check_measurements(make_ctx(values))
    assert not measurement.measurement_ok
    keys = {e.field_key for e in measurement.errors}
    assert "d_3" in keys


def test_lab1_sum_not_zero():
    values = {**GOOD_LAB1, "d_1": 15.95, "d_2": 15.95, "d_3": 15.95, "d_4": 15.95, "d_5": 15.95, "dia_sum": 0.0}
    checker = get_checker(1)
    result = checker.check(make_ctx(values))
    pairs = {(e.field_key, e.message) for e in result.errors}
    assert any(k == "dia_sum" for k, _ in pairs)


def test_lab1_mass_mismatch_vs_apparatus():
    values = {**GOOD_LAB1, "mass_m": 15.0}
    checker = get_checker(1)
    measurement = checker.check_measurements(make_ctx(values))
    keys = {e.field_key for e in measurement.errors}
    assert "mass_m" in keys


def test_lab1_wrong_density_is_red():
    values = {**GOOD_LAB1, "density": 5500.0}  # wrong value with same inputs → red own-calculation error
    checker = get_checker(1)
    result = checker.check(make_ctx(values))
    deltas = [(e.field_key, e.severity, e.message) for e in result.errors if e.field_key == "density"]
    assert any(k == "density" and s == "red" and "Ожидаемое значение:" in (m or "") for k, s, m in deltas)
    # downstream fields relying on density must turn yellow (dependency graph)
    yellow = {e.field_key for e in result.errors if e.severity == "yellow"}
    assert "delta_rho" in yellow


def test_lab1_wrong_input_makes_downstream_yellow():
    values = {**GOOD_LAB1, "d_mean": 15.00}  # inconsistent d_mean → downstream yellow, density red...
    checker = get_checker(1)
    result = checker.check(make_ctx(values))
    severity = [(e.field_key, e.severity) for e in result.errors]
    assert ("d_mean", "red") in severity  # несоответствие приложению
    assert ("delta_d", "yellow") in severity  # зависит от некорректного d_mean


def test_lab1_not_rounded_delta_rho():
    values = {**GOOD_LAB1, "delta_rho": 32.41}
    checker = get_checker(1)
    result = checker.check(make_ctx(values))
    assert any(
        e.field_key == "delta_rho" and "округлена до первой значащей цифры" in (e.message or "")
        for e in result.errors
    )


def test_lab1_missing_required():
    values = {k: v for k, v in GOOD_LAB1.items() if k != "mass_m"}
    checker = get_checker(1)
    measurement = checker.check_measurements(make_ctx(values))
    assert not measurement.measurement_ok


def test_lab1_instrument_not_from_list():
    values = {**GOOD_LAB1, "micrometer_name": "Линейка ученическая"}
    checker = get_checker(1)
    result = checker.check(make_ctx(values))
    assert any(e.field_key == "micrometer_name" for e in result.errors)


# ---------------------------------------------------------------------------- Lab 8
GOOD_LAB8 = {
    "scale_name": "Весы электронные цифровые ВК-300", "scale_limit": 500, "scale_limit_unit": "г",
    "scale_division": 0.01, "scale_division_unit": "г", "scale_theta": 0.01, "scale_theta_unit": "г",
    "vacuum_name": "Вакуумметр образцовый", "vacuum_limit": 102, "vacuum_limit_unit": "усл.ед.",
    "vacuum_division": 0.2, "vacuum_division_unit": "усл.ед.", "vacuum_theta": 0.4, "vacuum_theta_unit": "усл.ед.",
    "barometer_name": "Барометр ртутный чашечный", "barometer_limit": 1000, "barometer_limit_unit": "гПа",
    "barometer_division": 0.1, "barometer_division_unit": "гПа", "barometer_theta": 0.05, "barometer_theta_unit": "гПа",
    "thermometer_name": "Термометр ртутный", "thermometer_limit": 50, "thermometer_limit_unit": "°C",
    "thermometer_division": 0.2, "thermometer_division_unit": "°C", "thermometer_theta": 0.2, "thermometer_theta_unit": "°C",
    "flask_name": "Стеклянная колба", "flask_limit": 310, "flask_limit_unit": "см³",
    "flask_theta": 3, "flask_theta_unit": "см³",
    "label_c": "C", "label_k": "K", "label_a": "A", "label_b": "B",
    "mass_1": 100.28, "mass_2": 99.95,
    "pressure_1": 971.2, "pressure_1_unit": "гПа", "pressure_diff": 95.0,
    "temperature": 297.8, "pressure_1_factor": 981.5,
    "molar_mass": 0.028, "density": 1.11,
    "delta_mass": 0.0123, "delta_pressure_diff": 0.4535, "delta_temperature": 0.246, "delta_pressure_1": 0.0778,
    "gamma_m": 0.0538, "delta_molar_mass": 0.002, "gamma_rho": 0.0538, "delta_rho": 0.06,
    "molar_mass_result": "0.028 ± 0.002 кг/моль", "rho_result": "1.11 ± 0.06 кг/м³",
    "conclusion": "текст вывода",
}


def test_lab8_good_report_ok():
    checker = get_checker(8)
    result = checker.check(make_ctx(GOOD_LAB8))
    reds = [e for e in result.errors if e.severity == "red" and e.field_key != "__system__"]
    assert not reds, reds


def test_lab8_mdiff_out_of_range_pair_red():
    values = {**GOOD_LAB8, "mass_2": 111.05}  # m₁−m₂ = 1.3 ∉ [0.2, 0.4]
    checker = get_checker(8)
    result = checker.check(make_ctx(values))
    flagged = {e.field_key for e in result.errors if "интервале" in (e.message or "")}
    assert flagged == {"mass_1", "mass_2"}  # оба поля красные (ТЗ 5.2)


def test_lab8_sketch_labels():
    values = {**GOOD_LAB8, "label_b": "D"}
    checker = get_checker(8)
    result = checker.check(make_ctx(values))
    assert any(e.field_key == "label_b" and "ожидалась" in (e.message or "") for e in result.errors)


def test_lab8_conditional_rounding_and_factor():
    values = {**GOOD_LAB8, "pressure_1_factor": 900.0}
    checker = get_checker(8)
    result = checker.check(make_ctx(values))
    assert any(e.field_key == "pressure_1_factor" for e in result.errors)
