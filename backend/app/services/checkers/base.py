"""Base checker with config-driven validations shared by all labs.


Per-lab checkers are separate scripts; common logic lives here and is
driven entirely by the YAML configs in `backend/labs/`.
"""
import numbers
from abc import ABC
from dataclasses import dataclass
from dataclasses import field as dc_field
from typing import Any

from app.config import get_settings
from app.services import formula_engine, lab_configs, rounding_check

RED = "red"
YELLOW = "yellow"
ORANGE = "orange"


@dataclass
class FieldErrorInfo:
    field_key: str
    severity: str  # red / yellow / orange
    message: str | None = None
    phase: str = "submit"  # measurement | submit


@dataclass
class CheckResult:
    ok: bool = True
    measurement_ok: bool = True
    errors: list[FieldErrorInfo] = dc_field(default_factory=list)
    payload: dict = dc_field(default_factory=dict)

    def add(self, err: FieldErrorInfo) -> None:
        self.errors.append(err)
        if err.phase == "measurement":
            self.measurement_ok = False
        else:
            self.ok = False


def _norm_unit(s: Any) -> str:
    """Точка после единиц не обязательна; пробелы в наименованиях единиц не учитывать."""
    return str(s or "").replace(" ", "").replace(".", "")


def _to_num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, numbers.Number):
        return float(v)
    if isinstance(v, str):
        s = v.strip().replace(" ", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _within(value: float, spec: str | None) -> bool:
    """Match a spec: '25' (exact), '0.02-0.1' (in range), '0.005' (exact), None/'—' (skip)."""
    if spec in (None, "—", "-", "", "=division"):
        return True
    spec_s = str(spec).strip().replace(" ", "").replace(",", ".")
    if "-" in spec_s[1:]:
        lo_s, hi_s = spec_s.split("-", 1)
        try:
            lo, hi = float(lo_s), float(hi_s)
        except ValueError:
            return True
        return lo <= value <= hi
    try:
        num = float(spec_s)
    except ValueError:
        return True
    eps = max(0.005, abs(num) / 20.0)
    return abs(value - num) <= eps


def _norm_name(a: str) -> str:
    for ch in (" ", ".", "«", "»", "\n", "\t"):
        a = a.replace(ch, "")
    return a.lower()


def _fuzzy_name(a: str, b: str) -> bool:
    na, nb = _norm_name(a), _norm_name(b)
    return bool(na) and bool(nb) and (na == nb or na in nb or nb in na)


class BaseChecker(ABC):
    lab_number: int = 0

    def __init__(self) -> None:
        self.config: dict = lab_configs.get_lab_config(self.lab_number) or {}
        self.samples: dict | None = lab_configs.get_lab_samples(self.lab_number)

    # ------------------------------------------------------------- accessors
    def values(self, ctx: dict) -> dict:
        return ctx.get("values", {})

    def num(self, ctx: dict, key: str):
        raw = self.values(ctx).get(key)
        if isinstance(raw, dict):
            raw = raw.get("value")
        return _to_num(raw)

    def text(self, ctx: dict, key: str) -> str:
        raw = self.values(ctx).get(key)
        if isinstance(raw, dict):
            raw = raw.get("value")
        return str(raw or "")

    # ------------------------------------------------------------- top level
    def check(self, ctx: dict) -> CheckResult:
        """Full submit-phase check. Must never raise — orchestrator relies on errors only."""
        result = CheckResult()
        try:
            self.check_required(ctx, result)
            self.check_instruments(ctx, result)
            self.apply_validators(ctx, result, phase="submit")
            self.check_calc_chain(ctx, result)
            self.check_rounding(ctx, result)
            self.extra_checks(ctx, result)
        except Exception:  # pragma: no cover — defensive
            result.add(FieldErrorInfo("__system__", RED, "Ошибка кода проверки"))
        return result

    def check_measurements(self, ctx: dict) -> CheckResult:
        """«проверить измерения» — полнота и корректность непосредственно измерений."""
        result = CheckResult()
        try:
            self.check_required(ctx, result, measurement_only=True)
            self.apply_validators(ctx, result, phase="measurement")
            self.extra_measurement_checks(ctx, result)
        except Exception:  # pragma: no cover
            result.add(FieldErrorInfo("__system__", RED, "Ошибка кода проверки", phase="measurement"))
        return result

    # ------------------------------------------------------------- required fill
    def check_required(self, ctx: dict, result: CheckResult, measurement_only: bool = False) -> None:
        for fld in self.config.get("fields", []):
            if fld.get("type") in ("section", "notice", "formula"):
                continue
            if measurement_only and not fld.get("measurement"):
                continue
            if not fld.get("required"):
                continue
            if self.is_empty(ctx, fld["key"]):
                result.add(
                    FieldErrorInfo(
                        fld["key"],
                        RED,
                        "Поле не заполнено",
                        phase="measurement" if measurement_only else "submit",
                    )
                )

    def is_empty(self, ctx: dict, key: str) -> bool:
        val = self.values(ctx).get(key)
        if isinstance(val, dict):
            val = val.get("value")
        return val in (None, "", [], {})

    # ------------------------------------------------------------- instruments
    def check_instruments(self, ctx: dict, result: CheckResult) -> None:
        for role, spec in (self.config.get("instruments") or {}).items():
            variants = spec.get("variants", [])
            name = self.text(ctx, f"{role}_name")
            if not name:
                continue  # emptiness already reported by required-check
            candidate = next((v for v in variants if _fuzzy_name(name, v["name"])), None)
            if candidate is None:
                result.add(
                    FieldErrorInfo(
                        f"{role}_name",
                        RED,
                        "Прибор не входит в перечень допустимых вариантов; укажите параметры одного из приборов",
                    )
                )
                continue
            for col in ("limit", "division", "theta"):
                fname = f"{role}_{col}"
                spec_val = candidate.get(col)
                if spec_val == "=division":
                    spec_val = candidate.get("division")
                if spec_val in (None, "—", "", "-"):
                    continue
                val = self.num(ctx, fname)
                if val is None:
                    if not self.is_empty(ctx, fname):
                        result.add(FieldErrorInfo(fname, RED, "Некорректное числовое значение"))
                        continue
                    if fld := self._field_def(fname):
                        if fld.get("required"):
                            result.add(FieldErrorInfo(fname, RED, "Поле не заполнено"))
                elif not _within(val, str(spec_val)):
                    result.add(
                        FieldErrorInfo(
                            fname, RED, f"Не соответствует прибору «{candidate['name']}» (допустимо: {spec_val})"
                        )
                    )
                else:
                    unit_field = f"{fname}_unit"
                    expected_unit = _norm_unit(candidate.get(f"{col}_unit") or "")
                    given = _norm_unit(self.text(ctx, unit_field))
                    if expected_unit and given and expected_unit not in given and given not in expected_unit:
                        result.add(FieldErrorInfo(unit_field, RED, f"Единица измерения должна быть «{candidate[f'{col}_unit']}»"))

    def _field_def(self, key: str) -> dict | None:
        return next((f for f in self.config.get("fields", []) if f.get("key") == key), None)

    # ------------------------------------------------------------- validators
    def apply_validators(self, ctx: dict, result: CheckResult, phase: str = "submit") -> None:
        tolerance = get_settings().calc_deviation_threshold_percent
        measurement_keys = {f["key"] for f in self.config.get("fields", []) if f.get("measurement")}
        for v in self.config.get("validators", []):
            v_fields = self._validator_fields(v)
            if phase == "measurement":
                in_phase = v.get("phase", "submit") == "measurement" or (
                    v_fields and v_fields.issubset(measurement_keys)
                )
                if not in_phase:
                    continue
            handler = getattr(self, f"_val_{v['kind']}", None)
            if handler is None:
                continue
            try:
                handler(ctx, result, v, tolerance)
            except Exception:  # a validator bug must not break the pipeline
                continue

    def _validator_fields(self, v: dict) -> set:
        out = set()
        if v.get("field"):
            out.add(v["field"])
        out.update(v.get("values") or [])
        for k in ("a", "b", "mean"):
            if v.get(k):
                out.add(v[k])
        return out

    def _phases(self, v: dict) -> str:
        return v.get("phase", "submit")

    def _fail(self, ctx: dict, result: CheckResult, v: dict, keys: list, message: str) -> None:
        phase = self._phases(v)
        for k in keys:
            result.add(FieldErrorInfo(k, v.get("severity", RED), v.get("message") or message, phase=phase))

    def _val_range(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        val = self.num(ctx, v["field"])
        if val is None:
            return
        if not (v.get("min", -1e30) <= val <= v.get("max", 1e30)):
            self._fail(ctx, result, v, [v["field"]], f"Значение вне диапазона [{v.get('min')}, {v.get('max')}]")

    def _val_match(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        val = self.num(ctx, v["field"])
        expect = v.get("expected")
        if val is None or expect is None:
            return
        tpt = float(v.get("tolerance_percent", tol))
        if abs(val - float(expect)) > float(expect) * tpt / 100.0:
            self._fail(ctx, result, v, [v["field"]], v.get("message") or f"Допустимое значение ≈ {expect}")

    def _val_sample_match(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        if not self.samples:
            return
        sn = self.num(ctx, "sample_number")
        if sn is None:
            return
        sample = str(int(sn))
        ref = (self.samples.get("samples") or {}).get(sample)
        if ref is None:
            self._fail(ctx, result, v, [v["field"]], f"Образец №{sample} отсутствует в приложении")
            return
        mapping = {"mass": "mass_g", "height": "height_mm", "diameter": "diameter_mm"}
        ref_val = ref.get(mapping.get(v["ref"], v["ref"]))
        val = self.num(ctx, v["field"])
        if val is None or ref_val is None:
            return
        tpt = float(v.get("tolerance_percent", tol))
        if abs(val - float(ref_val)) > float(ref_val) * tpt / 100.0:
            self._fail(
                ctx,
                result,
                v,
                [v["field"]],
                f"Не соответствует данным приложения для образца №{sample}",
            )

    def _val_unit_range(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        unit = self.text(ctx, v.get("unit_field", "")).lower().replace(" ", "")
        val = self.num(ctx, v["field"])
        if val is None or not unit:
            return
        for key, (lo, hi) in (v.get("ranges") or {}).items():
            if key.lower().replace(" ", "") in unit:
                if not (lo <= val <= hi):
                    self._fail(ctx, result, v, [v["field"]], f"Значение вне диапазона [{lo}, {hi}] для единицы «{key}»")
                return

    def _val_pair_range(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        a, b = self.num(ctx, v["a"]), self.num(ctx, v["b"])
        if a is None or b is None:
            return
        diff = a - b
        if not (v["diff_min"] <= diff <= v["diff_max"]):
            keys = [v["a"], v["b"]] if v.get("mark_pair") else [v["a"]]
            self._fail(ctx, result, v, keys, v.get("message") or "Разность вне допустимого интервала")

    def _val_deviation_from_mean(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        mean = self.num(ctx, v["mean"])
        if mean is None:
            return
        limit = mean * float(v["limit_fraction_of_mean"])
        for key in v.get("values", []):
            item = self.num(ctx, key)
            if item is None:
                continue
            if abs(item - mean) > limit:
                phase = self._phases(v)
                result.add(
                    FieldErrorInfo(
                        key,
                        RED,
                        v.get("message") or "Значение отклоняется от среднего более чем на допустимую границу",
                        phase=phase,
                    )
                )

    def _val_sum_not_zero(self, ctx: dict, result: CheckResult, v: dict, tol: float) -> None:
        val = self.num(ctx, v["field"])
        if val is None:
            return
        if abs(val) < 1e-12:
            result.add(
                FieldErrorInfo(
                    v["field"], RED, v.get("message") or "Сумма не должна быть равна нулю", phase=self._phases(v)
                )
            )

    # ------------------------------------------------------------- calc chain
    def build_env(self, ctx: dict) -> dict:
        env: dict[str, float] = {}
        for key, raw in self.values(ctx).items():
            val = raw.get("value") if isinstance(raw, dict) else raw
            num = _to_num(val)
            if num is not None:
                env[key] = num
        return env

    def topological(self, calc_fields: list) -> list | None:
        order: list = []
        state: dict[str, int] = {}
        by_key = {f["key"]: f for f in calc_fields}

        def visit(k: str) -> bool:
            if state.get(k) == 2:
                return True
            if state.get(k) == 1:
                return False
            state[k] = 1
            for d in by_key[k].get("deps", []):
                if d in by_key and not visit(d):
                    return False
            state[k] = 2
            order.append(by_key[k])
            return True

        for key in by_key:
            if not visit(key):
                return None
        return order

    def check_calc_chain(self, ctx: dict, result: CheckResult) -> None:
        """Красный — ошибка вычисления данной величины; желтый — она зависит от
        некорректно рассчитанной величины предыдущего этапа (граф зависимостей)."""
        calc_fields = self.config.get("calc_fields") or []
        if not calc_fields:
            return
        order = self.topological(calc_fields)
        if order is None:
            result.add(FieldErrorInfo("__system__", RED, "Ошибка конфигурации формул (цикл зависимостей)"))
            return
        tol_pct = float(
            self.config.get("calc_deviation_threshold_percent")
            or self.config.get("lab", {}).get("calc_deviation_threshold_percent")
            or get_settings().calc_deviation_threshold_percent
        )
        rounding_keys = {r["key"] for r in self.config.get("rounding_fields", [])}
        env = self.build_env(ctx)
        self.inject_derived_vars(ctx, env)
        bad_keys: set[str] = {e.field_key for e in result.errors if e.severity == RED}
        for f in order:
            if f.get("special"):
                continue
            try:
                value = formula_engine.evaluate(f["expr"], env)
            except formula_engine.FormulaError:
                continue  # missing inputs → required/check-fill flags handle it
            env[f["key"]] = value  # later fields compute over the student's own outputs
            student_val = self.num(ctx, f["key"])
            if student_val is None:
                continue  # пустое поле помечено check_required; значения calc/derived_text вводит студент
            targets = [value]
            if f["key"] in rounding_keys:
                # поля погрешности допускают округление до первой значащей цифры
                try:
                    targets.append(rounding_check.round_to_first_significant(value))
                except (ValueError, OverflowError):
                    pass
            if all(abs(student_val - t) / max(abs(t), 1e-15) * 100.0 > tol_pct for t in targets):
                expected_text = f"{value:.6g}"
                result.add(
                    FieldErrorInfo(
                        f["key"],
                        RED,
                        f"Значение не соответствует расчету по введенным данным "
                        f"(допустимое отклонение {tol_pct:g}%). Ожидаемое значение: {expected_text}",
                    )
                )
                bad_keys.add(f["key"])
            else:
                upstream = self._upstream_keys(calc_fields, f["key"]) - {f["key"]}
                if bad_keys & (upstream & set(f.get("deps", [])) | bad_keys & upstream):
                    result.add(
                        FieldErrorInfo(
                            f["key"], YELLOW, "Значение зависит от величины, рассчитанной некорректно на предыдущем этапе"
                        )
                    )
        for f in calc_fields:
            if f.get("special"):
                continue
            if self.is_empty(ctx, f["key"]):
                result.add(FieldErrorInfo(f["key"], RED, "Поле не заполнено"))

    def inject_derived_vars(self, ctx: dict, env: dict) -> None:
        """Subclasses add non-student environment variables (unit conversion, volume…)."""
        return

    def _upstream_keys(self, calc_fields: list, key: str) -> set:
        by_key = {f["key"]: f for f in calc_fields}
        seen: set = set()
        stack = [key]
        while stack:
            cur = stack.pop()
            f = by_key.get(cur)
            if not f:
                continue
            for d in f.get("deps", []):
                if d not in seen:
                    seen.add(d)
                    stack.append(d)
        return seen

    # ------------------------------------------------------------- rounding
    def check_rounding(self, ctx: dict, result: CheckResult) -> None:
        for item in self.config.get("rounding_fields", []):
            if self.is_empty(ctx, item["key"]):
                continue
            val = self.num(ctx, item["key"])
            if val is not None and not rounding_check.check_rounding(val):
                result.add(
                    FieldErrorInfo(
                        item["key"],
                        RED,
                        item.get("message") or "Погрешность не округлена до первой значащей цифры",
                    )
                )

    # ------------------------------------------------------------- hooks
    def extra_checks(self, ctx: dict, result: CheckResult) -> None:
        return

    def extra_measurement_checks(self, ctx: dict, result: CheckResult) -> None:
        return
