# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Fun commands: coins, dice and rock-paper-scissors."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Final

from twitchio.ext import commands

from core import Component
from shared import errors
from utils.dice import Dice

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Fun",)

COIN_EDGE_CHANCE: Final = 1 / 1000
"""A coin flip lands on its edge this often."""

SHOWN_ROLLS: Final = 10
"""Up to this many dice, ``!roll`` shows each roll, not only the total."""

RPS_EMOJIS: Final = {"rock": "🪨", "paper": "📄", "scissors": "✂️"}
RPS_BEATS: Final = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
"""What each move beats."""
RPS_ALIASES: Final = {"r": "rock", "p": "paper", "s": "scissors", "🪨": "rock", "📄": "paper", "✂️": "scissors"}


class Fun(Component):
    """Fun commands: coins, dice and rock-paper-scissors."""

    @commands.command(name="coin-flip", aliases=["coin", "flip"])
    async def coin_flip(self, ctx: Context) -> None:
        """🪙 Flip a coin: Heads or Tails?

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !coin
           IrenesBot: ⚪ Heads
        """  # ruff: ignore[docstring-summary-without-period]
        if random.random() < COIN_EDGE_CHANCE:
            await ctx.send("😱 The coin landed on its edge! Nobody wins.")
            return
        await ctx.send(random.choice(["⚪ Heads", "⚫ Tails"]))

    @commands.command(aliases=["dice"])
    async def roll(self, ctx: Context, *, dice: str = "d6") -> None:
        """🎲 Roll dice: a d6, or any dice like d20 or 2d6+3.

        Parameters
        ----------
        dice
            Optional, the dice in the usual notation: ``2d6+3`` is two six-sided dice plus 3.
            A plain number like ``100`` rolls a number from 1 to 100. If not provided, rolls one six-sided die.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !roll
           IrenesBot: 🎲 d6: 4
           CharlotteChatter: !roll 2d6+3
           IrenesBot: 🎲 2d6+3: 5 + 2 + (+3) = 10
           AliceChatter: !roll 100
           IrenesBot: 🎲 d100: 69
        """
        parsed = Dice.parse(dice)
        rolls = parsed.roll()
        total = sum(rolls) + parsed.modifier
        terms = [str(roll) for roll in rolls] + ([f"({parsed.modifier:+})"] if parsed.modifier else [])
        # A single term is the total itself, and too many would flood the chat.
        breakdown = f"{' + '.join(terms)} = " if len(terms) > 1 and len(rolls) <= SHOWN_ROLLS else ""
        await ctx.send(f"🎲 {parsed}: {breakdown}{total}")

    @commands.command(aliases=["rockpaperscissors"])
    async def rps(self, ctx: Context, move: str) -> None:
        """✂️ Play rock-paper-scissors against the bot.

        Parameters
        ----------
        move
            Your move: ``rock``, ``paper`` or ``scissors`` (or just ``r``, ``p``, ``s``).

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !rps rock
           IrenesBot: 🪨 vs ✂️ — you win! 🎉
           AliceChatter: !rps s
           IrenesBot: ✂️ vs 🪨 — I win! 😎
        """
        mine = RPS_ALIASES.get(move.lower(), move.lower())
        if mine not in RPS_BEATS:
            msg = 'Your move should be "rock", "paper" or "scissors".'
            raise errors.BadUserInputError(msg)
        theirs = random.choice(list(RPS_BEATS))
        if mine == theirs:
            result = "it's a draw!"
        elif RPS_BEATS[mine] == theirs:
            result = "you win! 🎉"
        else:
            result = "I win! 😎"
        await ctx.send(f"{RPS_EMOJIS[mine]} vs {RPS_EMOJIS[theirs]} — {result}")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Fun(bot))
