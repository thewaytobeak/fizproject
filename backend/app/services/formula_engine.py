"""Safe formula evaluator (no eval/exec): a minimal AST interpreter.


Supports numeric literals, + - * / **, unary minus, parentheses, functions
sqrt / abs / min / max, and variables supplied via an environment dict.
Any other node type is rejected.
"""
import ast
import math
import operator

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCS = {"sqrt": math.sqrt, "abs": abs, "min": min, "max": max}


class FormulaError(ValueError):
    """Formula parse/evaluation failure."""


def _eval(node: ast.AST, env: dict[str, float]) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, env)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        raise FormulaError("В формуле разрешены только числа")
    if isinstance(node, ast.Name):
        try:
            return float(env[node.id])
        except KeyError:
            raise FormulaError(f"Неизвестная переменная: {node.id}") from None
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        left = _eval(node.left, env)
        right = _eval(node.right, env)
        if type(node.op) is ast.Pow:
            if abs(right) > 12:
                raise FormulaError("Слишком большая степень")
            if left < 0 and abs(right) < 1:
                raise FormulaError("Корень из отрицательного числа")
        if type(node.op) is ast.Div and right == 0:
            raise FormulaError("Деление на ноль")
        return _BINOPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand, env))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCS:
            raise FormulaError("Вызов этой функции запрещен")
        if node.keywords:
            raise FormulaError("Именованные аргументы запрещены")
        args = [_eval(a, env) for a in node.args]
        if len(args) == 1:
            return float(FUNCS[node.func.id](args[0]))
        if len(args) == 2:
            return float(FUNCS[node.func.id](args[0], args[1]))
        raise FormulaError("Неверное число аргументов")
    raise FormulaError("Недопустимое выражение в формуле")


def evaluate(expr: str, env: dict[str, float]) -> float:
    """Parse and evaluate `expr` safely. Raises FormulaError on any problem."""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise FormulaError(f"Синтаксическая ошибка в формуле: {exc.msg}") from None
    return _eval(tree, env)


def extract_names(expr: str) -> set[str]:
    """Variable/function names used by the formula (for dependency graphs)."""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return set()
    names = {
        n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
    }
    return {n for n in names if n not in FUNCS}
