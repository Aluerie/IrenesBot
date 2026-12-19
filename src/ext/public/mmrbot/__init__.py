# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""MMR Bot.

The name is a homage to old-school famous @9kmmrbot which was a twitch bot for Dota 2 streamers
with various chat commands such as `!np`.

Nowadays, @dotabod is quite popular and feature rich, but I always liked simplicity of @9kmmrbot.
Its author (@Hambergo) is a cool guy too.

`MMRBot` is one component made of a mixin per feature, each in its own module, on top of `base.MMRBotBase`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .account import Account
from .hero_emotes import HeroEmotes
from .history import History
from .live import LiveMatch
from .notable import NotablePlayers

if TYPE_CHECKING:
    from core import Bot

__all__ = ("MMRBot",)


class MMRBot(LiveMatch, History, Account, NotablePlayers, HeroEmotes):
    """MMR Bot."""


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(MMRBot(bot))
