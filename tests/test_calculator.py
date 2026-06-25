"""Tests for the safe arithmetic calculator, including adversarial inputs."""
import pytest

from hw4_agent.tools.calculator import CalculatorError, calculate


# --- valid arithmetic (the spec's use cases) ---

def test_premier_threshold_sum():
    assert calculate("1700 + 314.99") == pytest.approx(2014.99)


def test_premier_discount():
    assert calculate("11.99 * 0.95") == pytest.approx(11.39, abs=0.01)


def test_division_for_days_it_lasts():
    assert calculate("250 / (4 * 5)") == pytest.approx(12.5)


def test_unary_minus():
    assert calculate("-5 + 8") == 3


def test_whitelisted_round_call():
    assert calculate("round(11.99 * 0.95, 2)") == pytest.approx(11.39)


def test_whitelisted_min_max_abs():
    assert calculate("max(1, 2, 3)") == 3
    assert calculate("min(4, 2)") == 2
    assert calculate("abs(-7)") == 7


# --- adversarial: must reject, never execute ---

@pytest.mark.parametrize("expr", [
    "__import__('os').system('echo hi')",
    "(1).__class__",
    "().__class__.__bases__",
    "x + 1",
    "eval('1+1')",
    "exec('x=1')",
    "open('f')",
    "'a' * 1000000",
    "[i for i in range(3)]",
    "lambda: 1",
    "1 if True else 2",
    "1 < 2",
])
def test_rejects_unsafe(expr):
    with pytest.raises(CalculatorError):
        calculate(expr)


def test_rejects_division_by_zero():
    with pytest.raises(CalculatorError):
        calculate("1 / 0")


def test_rejects_garbage_syntax():
    with pytest.raises(CalculatorError):
        calculate("1 +")
