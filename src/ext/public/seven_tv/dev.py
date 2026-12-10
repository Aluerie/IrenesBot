# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Developer-only commands to test the 7TV features."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, ClassVar

from twitchio.ext import commands

from core import DevComponent
from shared.apis.stv import EmoteNotFoundError
from utils import const

if TYPE_CHECKING:
    from core import Context

__all__ = ("SevenTVDevOnly",)


class SevenTVDevOnly(DevComponent):
    """Developer Only commands related to SevenTV features.

    Just some easy testing commands.
    """

    BALLS: ClassVar[dict[str, str]] = {
        # cSpell: disable
        "Blue": "01J8FC6EN0000DNWJ3ST67HH38",
        "Teal": "01J8FCA6RR0004HJ8DYSFE2PF2",
        "Purple": "01J8FCAY6R0006NP3M7JY4GDAA",
        "Yellow": "01J8FCBGRG000A5QBDAQ50YRYC",
        "Orange": "01J8FCC2B00005G1FWF2H9XPCE",
        "Pink": "01J8FCG750000D15QN0BDGKN3A",
        "Olive": "01J8FCGXKR000E0691W9XKC6X0",
        "LightBlue": "01J8FCHF68000E0691W9XKC6X5",
        "DarkGreen": "01J8FCHZSG000C93G7AYMMNCBC",
        "Brown": "01J8FCK00R0006NP3M7JY4GDB0",
        # cSpell: enable
    }

    @commands.command()
    async def balls(self, ctx: Context) -> None:
        """Balls."""
        content = " ".join(f"{k} {v}" for k, v in self.BALLS.items())
        await ctx.send(content)

    @commands.command(aliases=["dev_reset_cycle"])
    async def dev_cycle_reset(self, ctx: Context) -> None:
        """Developer command for temporary reset / testing.

        This
        * sets @Irene's `emote_limit` to 2;
        * removes all current @Irene's cycling emotes;
        * removes color emotes (Blue, Teal, Yellow, etc.) from Irene's active emote set;
        """
        query = "UPDATE stv_cycle_rewards SET emote_limit = $1 WHERE broadcaster_id = $2;"
        await self.bot.pool.execute(query, 2, const.UserID.Irene)

        query = "DELETE FROM stv_cycle_emotes tce WHERE tce.broadcaster_id = $1;"
        await self.bot.pool.execute(query, const.UserID.Irene)

        partial_emote_set = ctx.bot.stv.create_partial_emote_set(const.StvID.IRENE_EMOTE_SET)
        for emote_id in self.BALLS.values():
            with contextlib.suppress(EmoteNotFoundError):
                await partial_emote_set.remove_emote(emote_id)
        await ctx.send(f"Done {const.Stv.DonkCrayon}")
