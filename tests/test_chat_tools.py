# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tests for the helpers behind the public chat commands: calculator, dice, docs links."""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from shared import errors
from utils import calc, docs
from utils.dice import Dice

DOCS_DIR = Path(__file__).parents[1] / "docs"


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 2", 4),
        ("2^10", 1024),
        ("7 // 2", 3),
        ("7 % 4", 3),
        ("-3 * (2 + 1)", -9),
        ("10 ÷ 4", 2.5),
        ("3 × 3", 9),
        ("sqrt(16)", 4.0),
        ("log(1000, 10)", pytest.approx(3)),
        ("factorial(5)", 120),
        ("round(tau * 10)", 63),
    ],
)
def test_calc_evaluates(expression: str, expected: float) -> None:
    assert calc.evaluate(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "9**9**9",
        "2^5000",
        "factorial(100000)",
        "1/0",
        "sqrt(-1)",
        "(-8) ^ 0.5",
        "10.0 ^ 400",
        "exp(1000)",
        "__import__('os')",
        "().__class__",
        "x + 1",
        "open('file')",
        "True + 1",
        "'a' * 5",
        "2 +",
        "1" * 201,
        "+".join(["1"] * 60),
    ],
)
def test_calc_rejects(expression: str) -> None:
    with pytest.raises(errors.BadUserInputError):
        calc.evaluate(expression)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (4.0, "4"),
        (2.5, "2.5"),
        (1 / 3, "0.333333333333"),
        (2**10, "1024"),
        (10**40, "1.0000000000E+40"),
        (math.pi * 1e20, "3.14159265359e+20"),
    ],
)
def test_calc_format_number(value: float, expected: str) -> None:
    assert calc.format_number(value) == expected


@pytest.mark.parametrize(
    ("text", "expected", "shown"),
    [
        ("d6", Dice(1, 6), "d6"),
        ("D20", Dice(1, 20), "d20"),
        ("2d6+3", Dice(2, 6, 3), "2d6+3"),
        ("3d8 - 1", Dice(3, 8, -1), "3d8-1"),
        ("100", Dice(1, 100), "d100"),
    ],
)
def test_dice_parse(text: str, expected: Dice, shown: str) -> None:
    dice = Dice.parse(text)
    assert dice == expected
    assert str(dice) == shown
    rolls = dice.roll()
    assert len(rolls) == dice.count
    assert all(1 <= roll <= dice.sides for roll in rolls)


@pytest.mark.parametrize("text", ["", "abc", "d", "0d6", "101d6", "d1", "d1000001", "2d6+", "1"])
def test_dice_parse_rejects(text: str) -> None:
    with pytest.raises(errors.BadUserInputError):
        Dice.parse(text)


@pytest.mark.parametrize(
    ("name", "anchor"),
    [
        ("translate", "command-translate"),
        ("coin-flip", "command-coin-flip"),
        ("remind list", "command-remind-list"),
        ("7tv cycle", "command-7tv-cycle"),
        ("twitch_id", "command-twitch-id"),
    ],
)
def test_command_anchor(name: str, anchor: str) -> None:
    assert docs.command_anchor(name) == anchor


@pytest.mark.parametrize(("module", "page"), docs.DOCS_PAGES.items())
def test_docs_pages_document_their_modules(module: str, page: str) -> None:
    """Each docs page that ``!help <command>`` links to exists and documents that module's commands."""
    rst = DOCS_DIR / f"{page}.rst"
    assert rst.exists()
    assert re.search(rf"autochatcommand:: {re.escape(module)}\.", rst.read_text(encoding="utf-8"))
