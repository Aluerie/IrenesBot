# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""The 'Blacklist/Remove Emote' channel points reward."""

from __future__ import annotations

import contextlib
import datetime as dt
from typing import TYPE_CHECKING

from twitchio.ext import commands
lazy import twitchio

from shared import clock, errors
from shared.apis.stv import EmoteNotFoundError
from shared.concepts import loop
from utils import guards, rewards

from .base import (
    BlacklistSettingsRow,
    RewardCreateFlags,
    SevenTVBase,
    StvFlags,
    is_broadcaster_dev_or_editor,
    log,
    parse_remove_reward_input,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("Blacklist",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


class BlacklistSettingsFlags(StvFlags):
    """Flags for ``!7tv blacklist settings``."""

    days: int | None = None
    hours: int | None = None
    remove_only: bool | None = commands.flag(name="remove-only", aliases=["remove_only"])


class Blacklist(SevenTVBase):
    """The 'Blacklist/Remove Emote' reward: ``!7tv blacklist`` commands, its redemptions and blacklist expiry."""

    # --- BLACKLIST ----------------------------------------------------------------------------------------------------

    @stv.group(name="blacklist", invoke_fallback=True)
    async def stv_blacklist(self, ctx: Context) -> None:
        """🧩 Commands for the "Blacklist/Remove Emote" reward.

        These commands manage 7tv blacklist channel points reward and related emotes.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()

    @guards.is_broadcaster_or_dev()
    @stv_blacklist.command(name="create")
    async def stv_blacklist_create(self, ctx: Context, *, flags: RewardCreateFlags) -> None:
        """🚫 Create the "Blacklist/Remove Emote" channel points reward, so chatters can remove 7TV emotes.

        A few notes:

        * Emotes are blocked by emote id. This does mean that bad actors can keep adding emote duplicates.
        * You can read some tips about how bot's channel point rewards related features work here:
          :ref:`channel_points_reward_tips`.
        * The created channel points reward accepts emote links, emote ids and emote names in its user input.
          If emote name was provided then the bot will search for a match within the broadcaster's cycling emotes.

        Parameters
        ----------
        --recreate
            Optional switch. Delete the old reward known to the bot (if any) and create a new one.
            Short version: ``-r``.
        --cost
            Optional, the reward's cost in channel points. Defaults to 10.
        --title
            Optional, the reward's title, up to 45 characters. Defaults to "Remove and blacklist 7TV emote".

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv blacklist create
           IrenesBot: Created Blacklist/Remove Emote channel points reward; PS. if you want to edit it (e.g. text or
              color) - visit your creator dashboard
              (dashboard.twitch.tv/u/irene_adler__/viewer-rewards/channel-points/rewards). Just don't remove `Require
              Viewer to Enter Text`, please FeelsDankMan
           @reward Remove and blacklist 7TV emote (10)
           alexx_99: DinoDance
           IrenesBot: Removed DinoDance and blacklisted it for 7 days FeelsDankMan
        """
        await self.create_custom_reward_helper(
            ctx,
            reward=self.blacklist,
            reward_title="Remove and blacklist 7TV emote",
            reward_prompt=(
                "This only works for emotes that were added via 'Add 7TV emote' redeem. "
                "Give me a 7TV emote name, link or emote ID. "
                'Example: "https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF"'
            ),
            flags=flags,
        )

    @stv_blacklist.command(name="status")
    async def stv_blacklist_status(self, ctx: Context) -> None:
        """📋 Show the "Blacklist/Remove Emote" reward's title, cost and ID.

        Examples
        --------
        .. twitch-chat::

           chloe__: !7tv blacklist status
           IrenesBot: title=Remove and blacklist 7TV emote • cost=10 • reward_id=6e2a4c8b-1f3d-4b5a-9c7e-8d1f2a3b4c5d
              FeelsDankMan
        """
        custom_reward = await self.get_custom_reward(self.blacklist, ctx.broadcaster)
        status = " \N{BULLET} ".join([
            f"title={custom_reward.title}",
            f"cost={custom_reward.cost}",
            f"reward_id={custom_reward.id}",
        ])
        await ctx.send(f"{status} {self.EMOTE}")

    @is_broadcaster_dev_or_editor()
    @stv_blacklist.command(name="settings")
    async def stv_blacklist_settings(self, ctx: Context, *, flags: BlacklistSettingsFlags) -> None:
        """⚙️ Show or change the "Blacklist/Remove Emote" reward's settings: how long it blacklists, or remove only.

        Without any flags, shows the current settings.

        Parameters
        ----------
        --days
            Amount of days the emotes will be blacklisted.
        --hours
            Additionally, amount of hours the emotes will be blacklisted.

            A few notes:

            * The bot removes blacklisted status from emotes every hour at X:00. This means, for example,
              if current blacklist duration is set to 7 days, it's been 5 days since a certain emote was blacklisted and
              now the broadcaster sets new duration to 3 days then
              that emote (and other emotes) will be released at next X:00.
            * I guess, it's pedantic to point out that the emotes are not being blacklisted `precisely` for the inputted
              duration, since the bot does the blacklist-expiry task every hour at X:00. So an emote "AAA" that was
              blacklisted at 2:01AM will
              have its status lifted at the same time as an emote "BBB" that got blacklisted at 2:59AM.

        --remove-only
            Optional switch. If enabled, the reward only removes emotes and does not blacklist them.
            ``--remove-only`` alone turns it on, ``--remove-only no`` turns it off.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           BanHammer_Bea: !7tv blacklist settings
           IrenesBot: duration=7 days • remove_only=False FeelsDankMan
           Irene_Adler__: !7tv blacklist settings --days 3
           IrenesBot: Changed duration to 3 days FeelsDankMan
        """
        days, hours, remove_only = flags.days, flags.hours, flags.remove_only
        await self.validate_reward_exists(self.blacklist, ctx.broadcaster.id)

        if all(x is None for x in (days, hours, remove_only)):
            # ``!7tv blacklist settings`` with no arguments: show current settings
            query = """
                SELECT duration, remove_only
                FROM stv_blacklist_rewards
                WHERE broadcaster_id = $1;
            """
            row = await self.bot.pool.fetchrow_as(BlacklistSettingsRow, query, ctx.broadcaster.id)
            assert row is not None  # `validate_reward_exists` checked it
            response = " \N{BULLET} ".join([
                f"duration={clock.human_timedelta(hours=row.duration)}",
                f"remove_only={row.remove_only}",
            ])
            await ctx.send(f"{response} {self.EMOTE}")
            return

        # Duration
        if days is not None or hours is not None:
            days, hours = days or 0, hours or 0
            new_duration = days * 24 + hours
            if new_duration < 0:
                msg = "Negative blacklist duration is not allowed"
                raise errors.RespondWithError(msg)
            query = "UPDATE stv_blacklist_rewards SET duration = $1 WHERE broadcaster_id = $2"
            await self.bot.pool.execute(query, new_duration, ctx.broadcaster.id)
            await ctx.send(f"Changed duration to {clock.human_timedelta(days=days, hours=hours)} {self.EMOTE}")
        if remove_only is not None:
            query = "UPDATE stv_blacklist_rewards SET remove_only = $2 WHERE broadcaster_id = $1;"
            status: str = await self.bot.pool.execute(query, ctx.broadcaster.id, remove_only)
            if status == "UPDATE 0":
                msg = (
                    f"This broadcaster does not have 'Blacklist/Remove Emote' channel points reward set up {self.EMOTE}"
                )
                raise errors.RespondWithError(msg)
            behavior = "remove-only" if remove_only else "remove and blacklist"
            await ctx.send(
                f"Changed 'Blacklist/Remove Emote' channel points reward behavior to {behavior} {self.EMOTE}"
            )

    async def process_blacklist_redemption(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
    ) -> None:
        """Process 'Blacklist/Remove Emote' Redemption.

        Errors are handled by global error handler and it refunds the points.
        """
        if not await self.validate_reward_id(redemption, self.blacklist):
            return

        log.debug(
            "User @{} ({}) requested blacklist-emote at broadcaster @{} ({}) with input: '{}'",
            redemption.user.display_name,
            redemption.user.id,
            redemption.broadcaster.display_name,
            redemption.broadcaster.id,
            redemption.user_input,
        )

        emote = await parse_remove_reward_input(self.bot.stv, redemption.user_input, redemption.broadcaster.id)
        log.debug("Parsed user input: emote_id={}", emote.id)

        emote_set = await self.select_emote_set(redemption.broadcaster.id)
        log.debug("Operating on emote_set #{}", emote_set.id)

        query = "SELECT emote_id FROM stv_cycle_emotes WHERE emote_id = $1 AND emote_set_id = $2;"
        selected_emote_id: str | None = await self.bot.pool.fetchval(query, emote.id, emote_set.id)
        if selected_emote_id is None:
            msg = f"This is not a known temporary emote {self.EMOTE}"
            raise errors.RespondWithError(msg)
        alias = await self.emote_alias(emote_set, selected_emote_id)
        with contextlib.suppress(EmoteNotFoundError):
            await emote_set.remove_emote(emote_id=selected_emote_id)
        await self.delete_from_cycle_emotes(selected_emote_id, emote_set.id)

        query = "SELECT duration, remove_only FROM stv_blacklist_rewards WHERE broadcaster_id = $1"
        settings = await self.bot.pool.fetchrow_as(BlacklistSettingsRow, query, redemption.broadcaster.id)
        assert settings is not None  # `validate_reward_id` found the reward
        content = f"Removed {alias}"
        if not settings.remove_only:
            # Blacklist the emote.
            query = """
                INSERT INTO stv_blacklist_emotes
                (emote_id, broadcaster_id, requested_by)
                VALUES ($1, $2, $3)
            """
            await self.bot.pool.execute(query, emote.id, redemption.broadcaster.id, redemption.user.id)
            content += f" and blacklisted it for {clock.human_timedelta(hours=settings.duration)}"

        await rewards.respond(redemption, f"{content} {self.EMOTE}", sender=self.bot.bot_id)
        await rewards.fulfill(redemption)
        log.info("Done with blacklist redemption for ({})", emote.id)

    @commands.Component.listener(name="custom_redemption_add")
    async def channel_points_blacklist_redeem(self, redemption: twitchio.ChannelPointsRedemptionAdd) -> None:
        """Somebody redeemed a 'Blacklist/Remove Emote' channel points reward."""
        await self.process_blacklist_redemption(redemption)

    @loop(time=[dt.time(hour=hour) for hour in range(24)])
    async def expire_blacklisted_emotes(self) -> None:
        """Task to expire blacklisted emotes."""
        query = """
            DELETE FROM stv_blacklist_emotes e
            USING stv_blacklist_rewards r
            WHERE r.broadcaster_id = e.broadcaster_id
                AND e.blacklisted_at + make_interval(hours => r.duration) < now() AT TIME zone 'utc';
        """
        await self.bot.pool.execute(query)
