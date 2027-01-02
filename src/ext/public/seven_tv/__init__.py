# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Seven TV Public Features.

Channel points rewards that let viewers add and remove 7TV emotes, and ``!7tv`` commands to manage them.
`SevenTVPublic` is one component made of a mixin per feature, each in its own module, on top of `base.SevenTVBase`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from .base import Reward, log
from .blacklist import Blacklist
from .channel import ChannelSetup
from .cycle import CycleEmotes
from .dev import SevenTVDevOnly
from .emotes import EmoteCommands
from .page import ChannelPage, register_channel_page
from .permanent import PermanentEmotes

if TYPE_CHECKING:
    from core import Bot

__all__ = (
    "SevenTVDevOnly",
    "SevenTVPublic",
)


class SevenTVPublic(PermanentEmotes, CycleEmotes, ChannelSetup, EmoteCommands, Blacklist, ChannelPage):
    """Cycling Emotes."""

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)

        # Supported Rewards
        self.permanent = Reward(
            code="permanent",
            name="Add Permanent Emote",
            table="stv_permanent_rewards",
            processor=self.process_permanent_redemption,
        )
        self.cycle = Reward(
            code="cycle",
            name="Add Cycle Emote",
            table="stv_cycle_rewards",
            processor=self.process_cycle_redemption,
        )
        self.blacklist = Reward(
            code="blacklist",
            name="Blacklist/Remove Emote",
            table="stv_blacklist_rewards",
            processor=self.process_blacklist_redemption,
        )
        self.rewards = (self.permanent, self.cycle, self.blacklist)

    @override
    async def component_load(self) -> None:
        self.fill_all_caches.start()
        self.double_check_reward_redemptions_queues.start()
        self.double_check_cycle_emotes_existence.start()
        self.expire_blacklisted_emotes.start()
        self.refresh_all_stv_editors.start()
        self.refresh_emote_aliases.start()
        self.save_emote_usage_task.start()
        await self.emote_set_watcher.start()
        await self.watch_attached_emote_sets()
        register_channel_page(self.bot)
        await super().component_load()

    @override
    async def component_teardown(self) -> None:
        self.fill_all_caches.stop()
        self.double_check_reward_redemptions_queues.stop()
        self.double_check_cycle_emotes_existence.stop()
        self.expire_blacklisted_emotes.stop()
        self.refresh_all_stv_editors.stop()
        self.refresh_emote_aliases.stop()
        self.save_emote_usage_task.stop()
        try:
            await self.save_emote_usage()
        except Exception:  # ruff: ignore[catch-exception-or-base-exception], unloading must go on: only the last minute's counts are lost
            log.exception("Failed to save the 7TV emote usage counted in the last minute")
        await self.emote_set_watcher.close()
        await super().component_teardown()


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(SevenTVPublic(bot))
    await bot.add_component(SevenTVDevOnly(bot))
