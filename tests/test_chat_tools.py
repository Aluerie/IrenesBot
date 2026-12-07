# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tests for the helpers behind the public chat commands: calculator, dice, docs links."""

from __future__ import annotations

import datetime as dt
import math
import re
from pathlib import Path

import pytest
from twitchio.ext import commands

from shared import errors
from utils import calc, docs, units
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


@pytest.mark.parametrize(
    ("text", "amount", "source", "target"),
    [
        ("5 km to mi", 5, "km", "mi"),
        ("5km in miles", 5, "km", "miles"),
        ("-40 c to f", -40, "c", "f"),
        ("1,5 l into ml", 1.5, "l", "ml"),
        ("1,000 g to kg", 1000, "g", "kg"),
        ("100 usd to eur", 100, "usd", "eur"),
        ("60 km/h -> mph", 60, "km/h", "mph"),
        ("3 fl oz to ml", 3, "fl oz", "ml"),
    ],
)
def test_parse_conversion(text: str, amount: float, source: str, target: str) -> None:
    assert units.parse_conversion(text) == (amount, source, target)


@pytest.mark.parametrize("text", ["", "km to mi", "5 km", "five km to mi", "5 km mi"])
def test_parse_conversion_rejects(text: str) -> None:
    with pytest.raises(errors.BadUserInputError):
        units.parse_conversion(text)


@pytest.mark.parametrize(
    ("amount", "source", "target", "expected"),
    [
        (1, "mi", "km", 1.609344),
        (-40, "c", "f", -40),
        (100, "°C", "fahrenheit", 212),
        (0, "k", "c", -273.15),
        (1, "lb", "g", 453.59237),
        (1, "gallon", "l", 3.785411784),
        (36, "km/h", "m/s", 10),
        (1, "GiB", "MB", 1073.741824),
        (2, "hours", "min", 120),
        (12, "inches", "ft", 1),
    ],
)
def test_convert_units(amount: float, source: str, target: str, expected: float) -> None:
    source_unit, target_unit = units.find_unit(source), units.find_unit(target)
    assert source_unit is not None
    assert target_unit is not None
    assert units.convert(amount, source_unit, target_unit) == pytest.approx(expected)


def test_convert_refuses_different_dimensions() -> None:
    km, kg = units.find_unit("km"), units.find_unit("kg")
    assert km is not None
    assert kg is not None
    with pytest.raises(errors.BadUserInputError):
        units.convert(1, km, kg)


def test_unit_names_are_unique() -> None:
    """No name or alias points at two units, or one would silently hide the other."""
    names = [name for unit, aliases in units._UNITS for name in (unit.symbol.lower(), *aliases)]
    assert len(names) == len(set(names))


def _new_callback() -> object:
    """A fresh command callback: ``@commands.cooldown`` stores its cooldowns on the function itself."""

    async def callback(ctx: object) -> None: ...

    return callback


def test_describe_cooldowns() -> None:
    plain = commands.command(name="plain")(_new_callback())
    assert docs.describe_cooldowns(plain) == "None"

    per_channel = commands.command(name="per_channel")(
        commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)(_new_callback())
    )
    assert docs.describe_cooldowns(per_channel) == "1 use per 5 seconds per channel"

    per_chatter = commands.command(name="per_chatter")(
        commands.cooldown(rate=3, per=60, key=commands.BucketType.chatter)(_new_callback())
    )
    assert docs.describe_cooldowns(per_chatter) == "3 uses per minute per chatter in each channel"
