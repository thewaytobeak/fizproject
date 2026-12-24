"""Lab 8 «Определение молярной массы и плотности воздуха» checker.


Adds non-student environment variables: flask volume (V, from flask_limit)
and P₁ in Па (unit-dependent: гПа → ×100, мм рт. ст. → ×133.322).
"""
from .base import RED, BaseChecker, CheckResult, FieldErrorInfo
from .registry import register_checker


@register_checker(8)
class Lab8Checker(BaseChecker):
    lab_number = 8

    def inject_derived_vars(self, ctx: dict, env: dict) -> None:
        volume = self.num(ctx, "flask_limit")
        if volume is not None:
            env["flask_volume"] = volume
        p1 = self.num(ctx, "pressure_1")
        unit = self.text(ctx, "pressure_1_unit").lower().replace(" ", "")
        if p1 is not None and unit:
            if "гпа" in unit:
                env["pressure_1_pa"] = p1 * 100.0
            elif "мм" in unit and "рт" in unit:
                env["pressure_1_pa"] = p1 * 133.322

    def extra_checks(self, ctx: dict, result: CheckResult) -> None:
        # эскиз установки: подписи C (колба), K (кран), A (резиновая трубка), B (вакуумметр)
        for f in self.config.get("fields", []):
            if not f.get("sketch_label"):
                continue
            given = self.text(ctx, f["key"]).strip().upper()
            expected = str(f.get("expected", "")).strip().upper()
            if given and expected and (not given or given[0] != expected[0]):
                result.add(FieldErrorInfo(f["key"], RED, f"Неверная подпись: ожидалась «{expected}»"))
