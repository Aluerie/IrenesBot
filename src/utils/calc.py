# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Safe calculator for chat math, e.g. ``2^10 / 3`` or ``sqrt(2) * pi``.

Parses the expression with :mod:`ast` and evaluates only numbers, arithmetic and a few math functions,
with limits on the size of the expression and of the numbers, so nobody can hang the bot with ``9**9**9``.
"""

from __future__ import annotations

import ast
import math
import operator
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from shared import errors

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = (
    "evaluate",
    "format_number",
)

type Number = int | float

MAX_LENGTH: Final = 200
"""Longest expression, in characters."""
MAX_NODES: Final = 100
"""Most syntax tree nodes in an expression."""
MAX_BITS: Final = 4096
"""Largest integer result, in bits (about 1233 digits)."""
MAX_FACTORIAL: Final = 500
MAX_SHOWN_DIGITS: Final = 30
"""Integers with more digits are shown in scientific notation."""

REPLACEMENTS: Final = {"^": "**", "×": "*", "÷": "/", "−": "-"}
"""Symbols that chatters type, and what they mean in Python."""

BINARY_OPERATORS: Final[dict[type[ast.operator], Callable[[Number, Number], Number]]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY_OPERATORS: Final[dict[type[ast.unaryop], Callable[[Number], Number]]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
CONSTANTS: Final[dict[str, Number]] = {"pi": math.pi, "e": math.e, "tau": math.tau}
FUNCTIONS: Final[dict[str, Callable[..., Number]]] = {
    "abs": abs,
    "acos": math.acos,
    "asin": math.asin,
    "atan": math.atan,
    "ceil": math.ceil,
    "cos": math.cos,
    "degrees": math.degrees,
    "exp": math.exp,
    "factorial": math.factorial,
    "floor": math.floor,
    "ln": math.log,
    "log": math.log,
    "log10": math.log10,
    "log2": math.log2,
    "radians": math.radians,
    "round": round,
    "sin": math.sin,
    "sqrt": math.sqrt,
    "tan": math.tan,
}


def _check_result(value: object) -> Number:
    """Make sure a result is a real number of a sane size."""
    if isinstance(value, complex):
        msg = "The result is a complex number, I only do real ones."
        raise errors.BadUserInputError(msg)
    if isinstance(value, float) and not math.isfinite(value):
        msg = "The number is too big."
        raise errors.BadUserInputError(msg)
    if isinstance(value, int) and value.bit_length() > MAX_BITS:
        msg = "The number is too big."
        raise errors.BadUserInputError(msg)
    return value  # ty: ignore[invalid-explicit-return]


def _check_power(base: Number, exponent: Number) -> None:
    """Refuse integer powers too big to compute quickly, before computing them."""
    if (
        isinstance(base, int)
        and isinstance(exponent, int)
        and abs(base) > 1
        and exponent > 0
        and exponent * math.log2(abs(base)) > MAX_BITS
    ):
        msg = "The number is too big."
        raise errors.BadUserInputError(msg)


def _evaluate(node: ast.expr) -> Number:
    match node:
        case ast.Constant(value=bool()):
            pass
        case ast.Constant(value=int() | float() as value):
            return value
        case ast.Name(id=name) if name in CONSTANTS:
            return CONSTANTS[name]
        case ast.BinOp(left=left, op=op, right=right) if type(op) in BINARY_OPERATORS:
            left_value, right_value = _evaluate(left), _evaluate(right)
            if isinstance(op, ast.Pow):
                _check_power(left_value, right_value)
            return _check_result(BINARY_OPERATORS[type(op)](left_value, right_value))
        case ast.UnaryOp(op=op, operand=operand) if type(op) in UNARY_OPERATORS:
            return UNARY_OPERATORS[type(op)](_evaluate(operand))
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in FUNCTIONS:
            values = [_evaluate(arg) for arg in args]
            if name == "factorial" and values and isinstance(values[0], int) and values[0] > MAX_FACTORIAL:
                msg = f"I only do factorials up to {MAX_FACTORIAL}."
                raise errors.BadUserInputError(msg)
            return _check_result(FUNCTIONS[name](*values))
        case ast.Call(func=ast.Name(id=name)):
            msg = f'I don\'t know the function "{name}". I know: {", ".join(FUNCTIONS)}.'
            raise errors.BadUserInputError(msg)
        case ast.Name(id=name):
            msg = f'I don\'t know "{name}". I know the constants: {", ".join(CONSTANTS)}.'
            raise errors.BadUserInputError(msg)
        case _:
            pass
    msg = "I only do numbers, + - * / // % ^, brackets and math functions like sqrt()."
    raise errors.BadUserInputError(msg)


def evaluate(expression: str) -> Number:
    """Evaluate a math expression typed in chat, e.g. ``2^10 / 3`` or ``sqrt(2) * pi``.

    Raises
    ------
    errors.BadUserInputError
        If the expression isn't math, is too long, or its numbers are too big or out of a function's domain.
    """
    if len(expression) > MAX_LENGTH:
        msg = f"The expression is too long, the limit is {MAX_LENGTH} characters."
        raise errors.BadUserInputError(msg)
    for symbol, replacement in REPLACEMENTS.items():
        expression = expression.replace(symbol, replacement)
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError:
        msg = "I can't read that expression. Try e.g. 2^10 / 3 or sqrt(2) * pi."
        raise errors.BadUserInputError(msg) from None
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        msg = "The expression is too complex."
        raise errors.BadUserInputError(msg)
    try:
        return _evaluate(tree.body)
    except ZeroDivisionError:
        msg = "You can't divide by zero."
        raise errors.BadUserInputError(msg) from None
    except OverflowError:
        msg = "The number is too big."
        raise errors.BadUserInputError(msg) from None
    except (TypeError, ValueError) as error:
        msg = f"Math error: {error}."
        raise errors.BadUserInputError(msg) from None


def format_number(value: Number) -> str:
    """Format a result for chat: whole numbers without ``.0``, and huge ones in scientific notation."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = int(value)
    if isinstance(value, int):
        text = str(value)
        return text if len(text.lstrip("-")) <= MAX_SHOWN_DIGITS else f"{Decimal(value):.10E}"
    return f"{value:.12g}"
