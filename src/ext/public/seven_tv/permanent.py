# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""The 'Add Permanent Emote' channel points reward."""

from __future__ import annotations

from typing import TYPE_CHECKING

from twitchio.ext import commands
lazy import twitchio

from utils import guards, rewards

from .base import (
    RewardCreateFlags,
    SevenTVBase,
    log,
    parse_add_rename_reward_input,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("PermanentEmotes",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


class PermanentEmotes(SevenTVBase):
    """The 'Add Permanent Emote' reward: ``!7tv permanent`` commands and its redemptions."""

    # --- ADD PERMANENT EMOTE CHANNEL POINTS REWARD --------------------------------------------------------------------

    @stv.group(name="permanent", invoke_fallback=True)
    async def stv_permanent(self, ctx: Context) -> None:
        """🧩 Commands for the "Add Permanent Emote" reward.

        These commands manage "Add Permanent Emote" channel points reward.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()

    @guards.is_broadcaster_or_dev()
    @stv_permanent.command(name="create")
    async def stv_permanent_create(self, ctx: Context, *, flags: RewardCreateFlags) -> None:
        """🎁 Create the "Add Permanent Emote" channel points reward, so chatters can add 7TV emotes.

        The bot will listen to the redemptions of this reward and process them to add permanent 7tv emotes.

        A few notes about the created channel points reward:

        * It accepts user input in a format ``<emote_id_link_or_name> <emote_alias>``.
        * If emote name is provided (instead of emote id or emote link within ``<emote_id_link_or_name>``) then
          the bot will search for the most popular emote in 7tv matching it.
        * If ``<emote_alias>`` is also provided then the specified emote will be added with an alias.

          Example: "https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF smh" will add the "MinaSmh" emote as "smh".

        Parameters
        ----------
        --recreate
            Optional switch. Delete the old reward known to the bot (if any) and create a new one.
            Short version: ``-r``.
        --cost
            Optional, the reward's cost in channel points. Defaults to 10.
        --title
            Optional, the reward's title, up to 45 characters. Defaults to "Add 7TV emote".

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !7tv permanent create
           IrenesBot: Created Add Permanent Emote channel points reward; PS. if you want to edit it (e.g. text or color)
              - visit your creator dashboard
              (dashboard.twitch.tv/u/irene_adler__/viewer-rewards/channel-points/rewards). Just don't remove `Require
              Viewer to Enter Text`, please FeelsDankMan
           @reward Add 7TV emote (10)
           CharlotteChatter: https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF smh
           IrenesBot: Added smh FeelsDankMan
        """
        await self.create_custom_reward_helper(
            ctx,
            reward=self.permanent,
            reward_title="Add 7TV emote",
            reward_prompt=(
                "Give me a 7TV emote link or emote ID. Optionally, type an emote alias. "
                'Example: "https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF SMH"'
            ),
            flags=flags,
        )

    @stv_permanent.command(name="status")
    async def stv_permanent_status(self, ctx: Context) -> None:
        """📋 Show the "Add Permanent Emote" reward's title, cost and ID.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !7tv permanent status
           IrenesBot: title=Add 7TV emote • cost=10 • reward_id=8f0a3b2c-5d1e-4f6a-9b7c-2e4d6f8a1b3c FeelsDankMan
        """
        custom_reward = await self.get_custom_reward(self.permanent, ctx.broadcaster)
        status = " \N{BULLET} ".join([
            f"title={custom_reward.title}",
            f"cost={custom_reward.cost}",
            f"reward_id={custom_reward.id}",
        ])
        await ctx.send(f"{status} {self.EMOTE}")

    async def process_permanent_redemption(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
    ) -> None:
        """Process 'Add Permanent Emote' redemption.

        Errors are handled by global error handler and it refunds the points.
        """
        if not await self.validate_reward_id(redemption, self.permanent):
            return

        log.debug(
            "User @{} ({}) requested 'Add Permanent Emote' at broadcaster @{} ({}) with input: '{}'",
            redemption.user.display_name,
            redemption.user.id,
            redemption.broadcaster.display_name,
            redemption.broadcaster.id,
            redemption.user_input,
        )

        # Step 1. Parse User Input

        emote, alias = await parse_add_rename_reward_input(self.bot.stv, redemption.user_input)
        log.debug("Parsed user input: emote_id={} emote_alias={}", emote.id, alias)

        # Step 2. Get Emote Set

        emote_set = await self.select_emote_set(redemption.broadcaster.id)
        log.debug("Operating on emote_set #{}", emote_set.id)

        # Step 3. Add the requested emote

        await self.run_add_emote_validators(
            emote_id=emote.id, broadcaster_id=redemption.broadcaster.id, emote_alias=alias
        )
        await emote_set.add_emote(emote_id=emote.id, emote_alias=alias)
        log.debug("Added #{}", emote.id)

        name = await self.new_emote_name(emote, alias)
        await rewards.respond(redemption, f"Added {name} {self.EMOTE}", sender=self.bot.bot_id)
        await rewards.fulfill(redemption)
        log.info("Done with the redemption '{}' ({})", alias, emote.id)

    @commands.Component.listener(name="custom_redemption_add")
    async def channel_points_permanent_redeem(self, redemption: twitchio.ChannelPointsRedemptionAdd) -> None:
        """Somebody redeemed a custom channel points reward."""
        await self.process_permanent_redemption(redemption)
