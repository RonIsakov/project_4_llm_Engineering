"""Safe arithmetic evaluator using an AST whitelist (never eval/exec)."""
from __future__ import annotations

import ast
import operator
from typing import Union

from ..schemas.tool_io import CalculatorArgs

Number = Union[int, float]

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_FUNCS = {
    "round": round,
    "abs": abs,
    "min": min,
    "max": max,
}


class CalculatorError(ValueError):
    """Raised when an expression is not safe arithmetic."""


def calculate(expression: str) -> Number:
    """Evaluates a pure-arithmetic expression; rejects anything else."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise CalculatorError(f"invalid expression: {expression!r}") from e
    try:
        return _eval(tree.body)
    except ArithmeticError as e:  # e.g. division by zero
        raise CalculatorError(str(e)) from e


def _eval(node) -> Number:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalculatorError(f"non-numeric constant: {node.value!r}")
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARYOPS:
        return _UNARYOPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call):
        return _eval_call(node)
    raise CalculatorError(f"disallowed expression element: {type(node).__name__}")


def _eval_call(node) -> Number:
    if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCS:
        raise CalculatorError("only round/abs/min/max calls are allowed")
    if node.keywords:
        raise CalculatorError("keyword arguments are not allowed")
    return _FUNCS[node.func.id](*(_eval(a) for a in node.args))


NAME = "calculator"
ARGS = CalculatorArgs
DESCRIPTION = (
    "Evaluate a single arithmetic expression safely, e.g. '250 + 4.5', "
    "'80 * 0.9', or '500 / (4*30)'. Use it for ALL arithmetic - the premier "
    "threshold (year-to-date spend + price vs 2000), the 5% premier discount, "
    "and 'how many days will it last' - never do the math yourself. Supports "
    "+ - * / // % ** and round/abs/min/max. Returns {result} or {error}."
)


def run(app, args: CalculatorArgs):
    try:
        return {"result": calculate(args.expression)}
    except CalculatorError as e:
        return {"error": str(e)}
