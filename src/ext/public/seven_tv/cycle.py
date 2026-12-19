# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""The 'Add Cycle Emote' channel points reward: emotes that cycle out when newer ones come in."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from twitchio.ext import commands
lazy import twitchio

from shared import errors
from shared.concepts import loop
from shared.models import db_row
from utils import guards, rewards
lazy from shared.apis.stv import PartialEmote, PartialEmoteSet

from .base import (
    RewardCreateFlags,
    SevenTVBase,
    StvFlags,
    UserEmoteConverter,
    is_broadcaster_dev_or_editor,
    log,
    parse_add_rename_reward_input,
    swap_emotes,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("CycleEmotes",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


# --- DATABASE ROWS ----------------------------------------------------------------------------------------------------


@db_row
class CycleStatusRow:
    reward_id: str
    emote_limit: int
    emote_count: int
    emote_set_id: str


class CycleSettingsFlags(StvFlags):
    """Flags for ``!7tv cycle settings``."""

    emote_limit: int | None = commands.flag(name="limit", aliases=["emote-limit", "emote_limit"])


class CycleEmotes(SevenTVBase):
    """The 'Add Cycle Emote' reward: ``!7tv cycle`` commands, its redemptions and keeping its emotes in check."""

    # --- CYCLE TASKS --------------------------------------------------------------------------------------------------

    @loop(hours=8)
    async def double_check_cycle_emotes_existence(self) -> None:
        """Double check database's data.

        Live updates (`prune_cycle_emotes` on 7TV EventAPI events) keep it right while the bot runs.
        This catches what they missed, e.g. the streamer removed emotes while the bot was offline.
        """
        query = "SELECT DISTINCT emote_set_id FROM stv_cycle_emotes"
        for (emote_set_id,) in await self.bot.pool.fetch(query):
            await self.prune_cycle_emotes(emote_set_id)

    # --- 7TV EMOTE CYCLING EMOTES CHANNEL POINTS REWARD ---------------------------------------------------------------

    @stv.group(name="cycle", invoke_fallback=True)
    async def stv_cycle(self, ctx: Context) -> None:
        """🧩 Commands for the "Add Cycle Emote" reward.

        These commands manage 7tv cycle channel points reward and related emotes.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()

    @guards.is_broadcaster_or_dev()
    @stv_cycle.command(name="create")
    async def stv_cycle_create(self, ctx: Context, *, flags: RewardCreateFlags) -> None:
        """🔄 Create the "Add Cycle Emote" channel points reward: chatters add 7TV emotes, the oldest ones cycle out.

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
            Optional, the reward's title, up to 45 characters.
            Defaults to "Add 7TV emote (limited slots, old cycle out)".

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !7tv cycle create
           IrenesBot: Created Add Cycle Emote channel points reward; PS. if you want to edit it (e.g. text or color) -
              visit your creator dashboard (dashboard.twitch.tv/u/irene_adler__/viewer-rewards/channel-points/rewards).
              Just don't remove `Require Viewer to Enter Text`, please FeelsDankMan
           @reward Add 7TV emote (limited slots, old cycle out) (10)
           AliceChatter: DinoDance
           IrenesBot: Added DinoDance, cycled out catJAM FeelsDankMan
        """
        await self.create_custom_reward_helper(
            ctx,
            reward=self.cycle,
            reward_title="Add 7TV emote (limited slots, old cycle out)",
            reward_prompt=(
                "Give me a 7TV emote link or emote ID. Optionally, type an emote alias. "
                'Example: "https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF SMH"'
            ),
            flags=flags,
        )

    @stv_cycle.command(name="status")
    async def stv_cycle_status(self, ctx: Context) -> None:
        """📋 Show the "Add Cycle Emote" reward's settings, and how many of its emotes are in the set.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !7tv cycle status
           IrenesBot: title=Add 7TV emote (limited slots, old cycle out) • cost=10 •
              reward_id=3c1b8a2f-6d4e-4a9b-8c7f-1e2d3f4a5b6c • emote_limit=10 • emote_count=10 •
              emote_set_id=01HKQ8X3Z8000A6WZ1V6Y0DZCE •
              page=https://parrot-thankful-trivially.ngrok-free.app/7tv/irene_adler__ FeelsDankMan
        """
        custom_reward = await self.get_custom_reward(self.cycle, ctx.broadcaster)
        query = """
            SELECT r.reward_id,
                r.emote_limit,
                (SELECT COUNT(*)
                    FROM stv_cycle_emotes e
                    WHERE e.broadcaster_id = r.broadcaster_id) AS emote_count,
                u.emote_set_id
            FROM stv_cycle_rewards r
                JOIN stv_users u ON u.broadcaster_id = r.broadcaster_id
            WHERE u.broadcaster_id = $1;
        """
        row = await self.bot.pool.fetchrow_as(CycleStatusRow, query, ctx.broadcaster.id)
        if row is None:
            msg = f"This channel doesn't have the cycle emote reward set up {self.EMOTE}"
            raise errors.RespondWithError(msg)
        status = " \N{BULLET} ".join([
            f"title={custom_reward.title}",
            f"cost={custom_reward.cost}",
            f"reward_id={custom_reward.id}",
            f"emote_limit={row.emote_limit}",
            f"emote_count={row.emote_count}",
            f"emote_set_id={row.emote_set_id}",
        ])
        if (url := self.channel_page_url(ctx.broadcaster)) is not None:
            status += f" \N{BULLET} page={url}"
        await ctx.send(f"{status} {self.EMOTE}")

    @is_broadcaster_dev_or_editor()
    @stv_cycle.command(name="settings")
    async def stv_cycle_settings(self, ctx: Context, *, flags: CycleSettingsFlags) -> None:
        """⚙️ Change how many emotes the "Add Cycle Emote" reward keeps before the oldest cycle out.

        Parameters
        ----------
        --limit
            Integer, emote limit setting. When total amount of cycle emote becomes more than this number,
            the bot will have to start deleting the oldest cycle emotes.
            When reward is initially created - this equals 10).
            Lowering the limit doesn't trim current "Add Cycle Emote" emotes pool until the next redemption due
            implementation specifics.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !7tv cycle settings --limit 15
           IrenesBot: The Add Cycle Emote reward now keeps up to 15 emotes FeelsDankMan
        """
        emote_limit = flags.emote_limit
        if all(arg is None for arg in (emote_limit,)):
            msg = "You need to input at least one of the settings"
            raise errors.RespondWithError(msg)

        await self.validate_reward_exists(self.cycle, ctx.broadcaster.id)

        # Validate new_limit
        if emote_limit is not None:
            if emote_limit < 1:
                msg = f"Not allowed to have emote limit below 1 {self.EMOTE}"
                raise errors.RespondWithError(msg)
            if emote_limit > 999:
                msg = f"Not allowed to have emote limit above 999 {self.EMOTE}"
                raise errors.RespondWithError(msg)

        query = "UPDATE stv_cycle_rewards SET emote_limit = $1 WHERE broadcaster_id = $2;"
        await self.bot.pool.execute(query, emote_limit, ctx.broadcaster.id)
        await ctx.send(f"The {self.cycle.name} reward now keeps up to {emote_limit} emotes {self.EMOTE}")

    @is_broadcaster_dev_or_editor()
    @stv_cycle.command(name="drop")
    async def stv_cycle_drop(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter],
    ) -> None:
        """📌 Keep an emote from the "Add Cycle Emote" reward for good, so it never cycles out.

        This drops the emote from the bot's database essentially making it "permanent", leaving it
        up to other 7TV editors (or a broadcaster) to manage it.
        In other words, this command stops the emote from being eventually cycled out.

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !7tv cycle drop DinoDance
           IrenesBot: DinoDance won't be cycled out anymore, it stays for good FeelsDankMan
        """
        query = "DELETE FROM stv_cycle_emotes WHERE emote_id = $1 AND broadcaster_id = $2 RETURNING emote_id"
        emote_id: str | None = await self.bot.pool.fetchval(query, emote_id_link_or_name.id, ctx.broadcaster.id)
        if emote_id is None:
            msg = "This emote is not related to 'Add Cycle Emote' reward."
            raise errors.RespondWithError(msg)
        alias = await self.emote_alias(await self.select_emote_set(ctx.broadcaster.id), emote_id)
        await ctx.send(f"{alias} won't be cycled out anymore, it stays for good {self.EMOTE}")

    @stv_cycle.command(name="show-emotes", aliases=["all-emotes"])
    async def stv_cycle_showemotes(self, ctx: Context) -> None:
        """📜 Show the emotes that chatters added with the "Add Cycle Emote" reward.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !7tv cycle show-emotes
           IrenesBot: Who added them and when: https://parrot-thankful-trivially.ngrok-free.app/7tv/irene_adler__ •
              Total: 10; DinoDance smh Erm catJAM peepoHey BOOBA Clueless Aware Okayge xdd
        """
        query = "SELECT emote_id FROM stv_cycle_emotes WHERE broadcaster_id = $1;"
        emote_ids = [e for (e,) in await self.bot.pool.fetch(query, ctx.broadcaster.id)]
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        emote_set_emotes = await emote_set.fetch_all_emotes()
        cycle_emotes = [emote.alias for emote in emote_set_emotes if emote.id in emote_ids]
        content = f"Total: {len(cycle_emotes)}; " + " ".join(cycle_emotes)
        if (url := self.channel_page_url(ctx.broadcaster)) is not None:
            content = f"Who added them and when: {url} \N{BULLET} {content}"
        await ctx.chunk_send(content)

    async def process_cycle_redemption(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
    ) -> None:
        """Process 'Add Cycle Emote' Redemption.

        Errors are handled by global error handler and it refunds the points.
        """
        if not await self.validate_reward_id(redemption, self.cycle):
            return

        log.debug(
            "User @{} ({}) requested cycle-emote at broadcaster @{} ({}) with input: '{}'",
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

        # Step 3. Need to validate the emote before attempting to remove
        await self.run_add_emote_validators(
            emote_id=emote.id, broadcaster_id=redemption.broadcaster.id, emote_alias=alias
        )

        # Step 4. Cycle out the oldest emote(-s) over the limit and add the requested emote.
        # One redemption at a time per channel: two at once would pick the same emotes to cycle out.
        async with self.cycle_locks[redemption.broadcaster.id]:
            cycled_out = await self.cycle_in_emote(redemption, emote_set, emote, alias)

        content = f"Added {await self.new_emote_name(emote, alias)}"
        if cycled_out:
            content += f", cycled out {' '.join(cycled_out)}"
        await rewards.respond(redemption, f"{content} {self.EMOTE}", sender=self.bot.bot_id)
        await rewards.fulfill(redemption)
        log.info("Done with cycle redemption for '{}' ({})", alias, emote.id)

    async def cycle_in_emote(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
        emote_set: PartialEmoteSet,
        emote: PartialEmote,
        alias: str | None,
    ) -> list[str]:
        """Add a cycle emote, removing the oldest cycle emotes that go over the channel's emote limit.

        Returns
        -------
        list[str]
            The names of the emotes it removed.
        """
        query = """
            SELECT e.emote_id
            FROM stv_cycle_emotes e
            WHERE e.broadcaster_id = $1
                AND e.emote_set_id = $2
            ORDER BY e.added_at DESC
            OFFSET (
                SELECT r.emote_limit - 1
                FROM stv_cycle_rewards r
                WHERE r.broadcaster_id = $1
            )
        """
        emote_ids_to_remove: list[str] = [
            r for (r,) in await self.bot.pool.fetch(query, redemption.broadcaster.id, emote_set.id)
        ]
        log.debug("Cycling out emotes #{}", emote_ids_to_remove)
        cycled_out = [await self.emote_alias(emote_set, emote_id) for emote_id in emote_ids_to_remove]
        await swap_emotes(emote_set, remove=emote_ids_to_remove, emote_id=emote.id, emote_alias=alias)

        # only now that the emote set changed: if the swap failed, the cycled-out emotes are still there
        for emote_id_to_remove in emote_ids_to_remove:
            await self.delete_from_cycle_emotes(emote_id_to_remove, emote_set.id)
        query = """
            INSERT INTO stv_cycle_emotes
            (emote_id, broadcaster_id, emote_set_id, requested_by)
            VALUES ($1, $2, $3, $4)
        """
        await self.bot.pool.execute(query, emote.id, redemption.broadcaster.id, emote_set.id, redemption.user.id)
        return cycled_out

    @commands.Component.listener(name="custom_redemption_add")
    async def channel_points_cycle_redeem(self, redemption: twitchio.ChannelPointsRedemptionAdd) -> None:
        """Somebody redeemed a custom channel points reward."""
        await self.process_cycle_redemption(redemption)
