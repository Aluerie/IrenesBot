# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Dice in the usual notation, e.g. ``2d6+3``: two six-sided dice plus 3."""

from __future__ import annotations

import random
import re
from typing import Final, NamedTuple, override

from shared import errors

__all__ = ("Dice",)

MAX_DICE: Final = 100
MAX_SIDES: Final = 1_000_000
DICE_PATTERN: Final = re.compile(r"(?P<count>\d*)d(?P<sides>\d+)(?P<modifier>[+-]\d+)?")


class Dice(NamedTuple):
    """Dice to roll, in the ``2d6+3`` notation: ``count`` dice with ``sides`` sides each, plus ``modifier``."""

    count: int
    sides: int
    modifier: int = 0

    @classmethod
    def parse(cls, text: str) -> Dice:
        """Parse ``text`` like ``d20``, ``2d6+3``, ``3d8 - 1``, or a plain number ``100`` (one die with 100 sides).

        Raises
        ------
        errors.BadUserInputError
            If ``text`` isn't dice, or the dice are too many or too big.
        """
        compact = "".join(text.lower().split())
        if compact.isdecimal():
            dice = cls(1, int(compact))
        elif match := DICE_PATTERN.fullmatch(compact):
            dice = cls(int(match["count"] or 1), int(match["sides"]), int(match["modifier"] or 0))
        else:
            msg = f'"{text}" isn\'t a dice roll. Try e.g. "!roll", "!roll d20", "!roll 2d6+3" or "!roll 100".'
            raise errors.BadUserInputError(msg)
        if not 1 <= dice.count <= MAX_DICE:
            msg = f"You can roll from 1 to {MAX_DICE} dice at once."
            raise errors.BadUserInputError(msg)
        if not 2 <= dice.sides <= MAX_SIDES:
            msg = f"A die can have from 2 to {MAX_SIDES:,} sides."
            raise errors.BadUserInputError(msg)
        return dice

    def roll(self) -> list[int]:
        """Roll the dice: the result of each die, without the modifier."""
        return [random.randint(1, self.sides) for _ in range(self.count)]

    @override
    def __str__(self) -> str:
        count = self.count if self.count > 1 else ""
        modifier = f"{self.modifier:+}" if self.modifier else ""
        return f"{count}d{self.sides}{modifier}"
