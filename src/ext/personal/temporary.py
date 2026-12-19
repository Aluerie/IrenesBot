# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Temporary Personal Commands."""

from __future__ import annotations

import datetime as dt
import re
from typing import TYPE_CHECKING

from twitchio.ext import commands

from core import PersonalComponent
from shared import errors
from utils import const

if TYPE_CHECKING:
    from core import Bot, Context


__all__ = ("TemporaryCommands",)


class TemporaryCommands(PersonalComponent):
    """Miscellaneous commands.

    Commands that are likely to be removed in future.
    """

    @commands.command(name="is")
    async def immortal_severance(self, ctx: Context) -> None:
        """🗡️ Show the speedrun order of the dialogs for the Immortal Severance ending.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !is
           IrenesBot: 👶 Kuro: 1. Quit 2. Skip → Ask "About the flower" → Skip until item → Quit 3. Skip until item →
              Quit 4. Quit 5. Skip until item → Quit 💃 Emma: Quit 3 dialogs 👶 Kuro again: 1. Quit 2. Burn incense →
              Skip till cutscene → Quit
        """
        msg = (
            "👶 Kuro: "
            "1. Quit "
            '2. Skip → Ask "About the flower" → Skip until item → Quit '
            "3. Skip until item → Quit "
            "4. Quit "
            "5. Skip until item → Quit "
            "💃 Emma: "
            "Quit 3 dialogs "
            "👶 Kuro again: "
            "1. Quit "
            "2. Burn incense → Skip till cutscene → Quit"
        )
        await ctx.send(msg)

    @commands.command(name="iss")
    async def immortal_severance_short(self, ctx: Context) -> None:
        """🗡️ Show the same dialog order as ``!is``, in emojis.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !iss
           IrenesBot: Kuro: 1️⃣🟥2️⃣🟩🌸🟩3️⃣🟩4️⃣🟥5️⃣🟩 → Emma:🟥3x → Kuro:1️⃣🟥2️⃣🔥🟩
        """
        msg = "Kuro: 1️⃣🟥2️⃣🟩🌸🟩3️⃣🟩4️⃣🟥5️⃣🟩 → Emma:🟥3x → Kuro:1️⃣🟥2️⃣🔥🟩 "
        await ctx.send(msg)

    @commands.command()
    async def abc(self, ctx: Context) -> None:
        """🔤 Send every ``*uh`` emote, from auh to zuh.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !abc
           IrenesBot: auh buh cuh duh euh fuh guh huh iuh juh kuh luh muh nuh ouh puh quh ruh suh tuh uuh vuh wuh xuh
              yuh zuh
        """
        # fmt: off
        alphabet = [
            "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
            "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"
        ]
        # fmt: on
        text: str = " ".join(f"{letter}uh" for letter in alphabet)
        await ctx.send(text)

    @commands.command()
    async def based(self, ctx: Context) -> None:
        """⚔️ Explain Irene's "Sword BASED" rules for the run.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !based
           IrenesBot: Sword ✨ BASED ✨ is my vision of how 'Sword Damage Only' restriction should have been defined.
              Boss-combat is sword-only, while Stealth/QoL actives are okay (i.e. gachiin , Bloodsmoke, Ceramics). This
              way the core spirit of the run is the same but running sections/SDB setups are a bit better. I don't use
              yash / ako but they would be allowed I guess CaitThinking
        """
        msg = (
            "Sword ✨ BASED ✨ is my vision of how 'Sword Damage Only' restriction "
            "should have been defined. Boss-combat is sword-only, while Stealth/QoL actives "
            "are okay (i.e. gachiin , Bloodsmoke, Ceramics). "
            "This way the core spirit of the run is the same but running sections/SDB setups are a bit better. "
            f"I don't use yash / ako but they would be allowed I guess {const.Global.CaitThinking} "
        )
        await ctx.send(msg)

    @commands.command()
    async def run(self, ctx: Context) -> None:
        """🏃 Explain the run Irene is doing.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !run
           IrenesBot: All Unique Bosses, which means I need to kill at least one boss from the same 'type', e.g. I have
              to choose 1 Headless (but skip other 2), 1 Lone Shadow, etc. On paper, it becomes All Memories + some
              extra minibosses. I also load a save-state for Emma + Isshin + Inner Father to cover them too.
        """
        msg = (
            "All Unique Bosses, which means I need to kill at least one boss from the same 'type', "
            "e.g. I have to choose 1 Headless (but skip other 2), 1 Lone Shadow, etc. "
            "On paper, it becomes All Memories + some extra minibosses. "
            "I also load a save-state for Emma + Isshin + Inner Father to cover them too."
        )
        await ctx.send(msg)

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=60), key=commands.BucketType.channel)
    @commands.command()
    async def chat(self, ctx: Context, *, argument: str) -> None:
        """💬 Repeat your ``!chat`` message, so cyan-chat shows it.

        This is useful to bypass mod-only restriction of cyan-chat.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !chat hello chat -d 10
           IrenesBot: !chat hello chat -d 10
        """
        if self.is_dev(ctx.chatter.id):
            return

        match = re.search(r"-d\s+(?P<duration>\d+)", argument)
        if match is not None:
            # Check duration
            duration = match.group("duration")
            if int(duration) > 30:
                msg = f"Not allowed to put duration more than 30 {const.Ffz.peepoPolice}"
                raise errors.RespondWithError(msg)

        await ctx.send(f"!chat {argument}")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(TemporaryCommands(bot))
