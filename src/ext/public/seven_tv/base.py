# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""What the 7TV features share: parsing emotes, validations, rewards plumbing and the ``!7tv`` group."""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, override

import discord
import twitchio
from twitchio.ext import commands

from core import Component
from shared import clock, errors, globs, ut
from shared.apis.stv import EmoteNotFoundError, PartialEmote, PartialEmoteSet, StvClient, UnsatisfyingResultError
from shared.concepts import loop, prefixed_logger
from shared.models import db_row
from utils import const

from .common_words import COMMON_WORDS
from .live import EmoteSetWatcher

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from core import Bot, Context


__all__ = (
    "BlacklistSettingsRow",
    "Reward",
    "RewardCreateFlags",
    "SearchEmoteConverter",
    "SevenTVBase",
    "StvFlags",
    "UserEmoteConverter",
    "is_broadcaster_dev_editor_or_adder",
    "is_broadcaster_dev_or_editor",
    "log",
    "parse_add_rename_reward_input",
    "parse_remove_reward_input",
    "swap_emotes",
)

log = prefixed_logger("🤯")


# --- DATABASE ROWS ----------------------------------------------------------------------------------------------------


@db_row
class BlacklistSettingsRow:
    """A channel's 'Blacklist/Remove Emote' reward settings."""

    duration: int
    """Hours."""
    remove_only: bool


@db_row
class BlacklistedEmoteRow(BlacklistSettingsRow):
    """A blacklisted emote, with the settings of its channel's reward."""

    emote_id: str
    blacklisted_at: dt.datetime


# --- REWARDS ----------------------------------------------------------------------------------------------------------


@dataclass
class Reward:
    """A channel points reward type the bot processes: its database table and redemption processor."""

    code: Literal["blacklist", "permanent", "cycle"]
    name: str
    table: str
    processor: Callable[[twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption], Awaitable[Any]]
    cache: set[str] = field(default_factory=set)


# --- USER INPUT PARSERS -----------------------------------------------------------------------------------------------


def regex_to_emote(stv: StvClient, emote_id_or_link: str) -> PartialEmote:
    """Convert a string containing 7TV emote id or link to `PartialEmote`.

    Does not do anything if the user input is already an emote_id.
    If no emote_id is provided then it errors out.

    Note
    ----
    The regex in this function is not restrictive for `emote_id_or_link`.
    It allows any strings that contain 7TV ids.

    This way all these are valid:
    * 01GEQCQVM0000B6WHR50T3PTZY
    * 7tv.app/emotes/01GEQCQVM0000B6WHR50T3PTZY
    * https://old.7tv.app/emotes/01GEQCQVM0000B6WHR50T3PTZY
    * https://www.7tv.app/emotes/01GEQCQVM0000B6WHR50T3PTZY
    * https://cdn.7tv.app/emote/01HNK8DGF0000FG935RNS75APG/4x.avif
    * https://7tv.app/emotes/669ea9ca106a10c8be7c621d

    Regex101 playground link: https://regex101.com/r/UYfHD6

    This ignores an extremely rare edge-case where emote's name can match emote_id's regex.

    Raises
    ------
    errors.BadUserInputError
        Could not parse emote id / emote link.
    """
    search = re.search(
        # Valid 7tv ids are
        # * new format - ULID format: [0-7][0-9A-HJKMNP-TV-Z]{25}
        # * old format - MongoDB ObjectID format: [0-9a-fA-F]{24}
        pattern=r"\b(?P<emote_id>[0-7][0-9A-HJKMNP-TV-Z]{25}|[0-9a-fA-F]{24})\b",
        string=emote_id_or_link,
    )
    if search is None:
        msg = "Bad <emote_id_or_link>, check the input"
        raise errors.BadUserInputError(msg)
    return stv.create_partial_emote(search["emote_id"])


async def parse_emote(stv: StvClient, emote_id_link_or_name: str, broadcaster_id: str | None = None) -> PartialEmote:
    """Parse or search."""
    try:
        # try parsing `emote_id`
        return regex_to_emote(stv, emote_id_link_or_name)
    except errors.BadUserInputError:
        # `emote_name` was provided to search
        if broadcaster_id is not None:
            # search within the broadcaster
            user = stv.create_partial_user(broadcaster_id)
            return await user.search_emote(emote_id_link_or_name)
        # search top globally
        return await stv.search_emote(emote_id_link_or_name)


async def parse_add_rename_reward_input(
    stv: StvClient, user_input: str, broadcaster_id: str | None = None
) -> tuple[PartialEmote, str | None]:
    """Get emote_id from `user_input`.

    Parameters
    ----------
    stv
        SevenTV GraphQL client
    user_input
        User input
    broadcaster_id
        If provided then the 7tv client will search for the emote within the user emotes,
        if not - it will search globally.
    """
    split = user_input.split()
    if len(split) > 2:
        msg = "Bad Input; I require '<emote_link_or_id> <optional_emote_alias>' - no extra words"
        raise errors.BadUserInputError(msg)
    if not split:
        msg = "Bad Input; why would you type an empty text?"
        raise errors.BadUserInputError(msg)

    # Either
    # 2 words - 'emote_id_link_or_name + emote_alias' were provided
    # 1 word - just 'emote_id_link_or_name'
    try:
        emote_alias = split[1]
    except IndexError:
        emote_alias = None

    emote = await parse_emote(stv, split[0], broadcaster_id)
    return (emote, emote_alias)


async def parse_remove_reward_input(stv: StvClient, user_input: str, broadcaster_id: str) -> PartialEmote:
    """Get emote_id from `user_input`."""
    split = user_input.split()
    if len(split) > 1:
        msg = "Bad Input; I require '<emote_link_or_id>' - no extra words"
        raise errors.BadUserInputError(msg)
    if len(split) <= 0:
        msg = "Bad Input; why would you type an empty text?"
        raise errors.BadUserInputError(msg)

    return await parse_emote(stv, split[0], broadcaster_id)


# --- EMOTE SET CHANGES ------------------------------------------------------------------------------------------------


async def swap_emotes(
    emote_set: PartialEmoteSet,
    *,
    remove: list[str],
    emote_id: str,
    emote_alias: str | None,
) -> None:
    """Remove the emotes ``remove``, then add the emote ``emote_id``; if adding fails, put the removed ones back.

    The removal goes first so a full emote set gets the free slot it needs. Emotes already gone from the set
    are skipped. Whoever calls this updates the database only after it returns: if it raises, the emote set is
    as it was (unless putting an emote back failed too, which is logged).
    """
    aliases = {emote.id: emote.alias for emote in await emote_set.fetch_all_emotes()} if remove else {}
    removed: list[str] = []
    for old_emote_id in remove:
        try:
            await emote_set.remove_emote(emote_id=old_emote_id)
        except EmoteNotFoundError:
            log.debug("Emote Not Found #{} - skipping", old_emote_id)
        else:
            removed.append(old_emote_id)
            log.debug("Removed emote #{}", old_emote_id)

    try:
        await emote_set.add_emote(emote_id=emote_id, emote_alias=emote_alias)
    except Exception:
        for old_emote_id in removed:
            try:
                await emote_set.add_emote(emote_id=old_emote_id, emote_alias=aliases.get(old_emote_id))
            except Exception:
                log.exception("Failed to put emote #{} back into emote set #{}", old_emote_id, emote_set.id)
        raise
    log.debug("Added emote #{}", emote_id)


# --- ARGUMENT CONVERTERS ----------------------------------------------------------------------------------------------


class SearchEmoteConverter(commands.Converter[PartialEmote]):
    """Seven TV Emote Converter.

    Converts user_input from `str` type into 7TV emote_id.

    Format: ``<global_emote_id_name_or_link> <alias>`` -> emote, alias
    """

    @override
    async def convert(self, ctx: Context, emote_id_link_or_name: str) -> PartialEmote:  # ty: ignore[invalid-method-override]
        """Convert `user_input` to 7TV emote_id."""
        return await parse_emote(ctx.bot.stv, emote_id_link_or_name)


class UserEmoteConverter(commands.Converter[PartialEmote]):
    """Seven TV Emote Converter.

    Converts user_input from `str` type into 7TV emote_id.

    Format: ``<user_emote_id_name_or_link>`` -> emote
    """

    @override
    async def convert(self, ctx: Context, emote_id_link_or_name: str) -> PartialEmote:  # ty: ignore[invalid-method-override]
        """Convert `user_input` to 7TV emote_id."""
        return await parse_emote(ctx.bot.stv, emote_id_link_or_name, ctx.broadcaster.id)


# --- FLAGS ------------------------------------------------------------------------------------------------------------


class StvFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Base flag converter for 7TV commands: POSIX-like ``--flag value`` (or ``-flag value``) syntax."""


class RewardCreateFlags(StvFlags):
    """Flags for ``!7tv <reward> create`` commands."""

    recreate: bool = commands.flag(aliases=["r"], default=False)
    cost: int | None = None
    title: str | None = None


# --- GUARDS -----------------------------------------------------------------------------------------------------------


async def _is_broadcaster_dev_or_editor_predicate(ctx: Context) -> Literal[True]:
    if ctx.chatter.id in {ctx.broadcaster.id, ctx.bot.owner_id}:
        return True

    query = "SELECT editor_id FROM stv_mods WHERE broadcaster_id = $1 AND editor_id = $2"
    editor_id: str | None = await ctx.bot.pool.fetchval(query, ctx.broadcaster.id, ctx.chatter.id)
    if editor_id is None:
        msg = "Only broadcaster and 7tv editors can use this command"
        raise errors.NotAllowedError(msg)
    return True


def is_broadcaster_dev_or_editor() -> Any:
    """Allow the command to be completed only by the following people.

    * broadcaster
    * developer
    * editor
    """
    return commands.guard(_is_broadcaster_dev_or_editor_predicate)


def is_broadcaster_dev_editor_or_adder() -> Any:
    """Allow the command to be completed only by emote owners.

    An emote is supposed to be managed by
    * broadcaster
    * developer
    * 7tv emote editor
    * a person who added it in the first place.

    PS. This is a fake guard as validation happens elsewhere because it needs command arguments
    (twitchio sets ``ctx.args`` after command invocation).

    This guard is needed solely for documentation quirks purposes.
    """

    def predicate(_: Context) -> Literal[True]:
        return True

    return commands.guard(predicate)


# --- BASE COMPONENT ---------------------------------------------------------------------------------------------------


class SevenTVBase(Component):
    """Base of the 7TV feature mixins that make up `SevenTVPublic`: what they all use, and the ``!7tv`` group."""

    EMOTE = globs.TwitchEmote.FeelsDankMan

    permanent: Reward
    cycle: Reward
    blacklist: Reward
    rewards: tuple[Reward, ...]
    """The channel points rewards the bot processes: `SevenTVPublic` sets them up with their mixins' processors."""

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.caches_ready: asyncio.Event = asyncio.Event()
        self.cycle_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        """Per broadcaster: cycle redemptions take turns, so two of them don't cycle out the same emotes."""
        self.rewards_being_replaced: set[str] = set()
        """IDs of rewards that ``--recreate`` deleted itself: their removal events need no reminder."""
        self.emote_set_watcher: EmoteSetWatcher = EmoteSetWatcher(
            session=bot.session,
            bot_stv_id=const.StvID.BOT,
            on_emotes_removed=self.prune_cycle_emotes,
            on_stopped=self.on_emote_set_watcher_stopped,
        )
        """Live updates of the attached emote sets: `SevenTVPublic` starts and closes it."""

    # --- LIVE EMOTE SET UPDATES ---------------------------------------------------------------------------------------

    async def watch_attached_emote_sets(self) -> None:
        """Watch the emote sets the channels attached the bot to (``stv_users``) for live updates."""
        query = "SELECT emote_set_id FROM stv_users"
        await self.emote_set_watcher.watch([emote_set_id for (emote_set_id,) in await self.bot.pool.fetch(query)])

    async def prune_cycle_emotes(self, emote_set_id: str) -> None:
        """Forget the cycle emotes that are gone from the emote set, e.g. a streamer removed them by hand.

        Runs when the 7TV EventAPI tells that somebody removed emotes from an attached emote set, and every 8 hours
        for the changes the bot missed while it was offline. Takes each channel's cycle lock, so a cycle redemption
        in progress finishes first.
        """
        query = "SELECT DISTINCT broadcaster_id FROM stv_cycle_emotes WHERE emote_set_id = $1"
        for (broadcaster_id,) in await self.bot.pool.fetch(query, emote_set_id):
            async with self.cycle_locks[broadcaster_id]:
                query = "SELECT emote_id FROM stv_cycle_emotes WHERE emote_set_id = $1 AND broadcaster_id = $2"
                emote_ids = [emote_id for (emote_id,) in await self.bot.pool.fetch(query, emote_set_id, broadcaster_id)]
                if not emote_ids:
                    continue
                emote_set = PartialEmoteSet(self.bot.stv, emote_set_id)
                present = {emote.id for emote in await emote_set.fetch_all_emotes()}
                for emote_id in emote_ids:
                    if emote_id not in present:
                        log.debug("Cycle emote #{} is gone from emote set #{}: forgetting it", emote_id, emote_set_id)
                        await self.delete_from_cycle_emotes(emote_id, emote_set_id)

    async def on_emote_set_watcher_stopped(self, error: Exception) -> None:
        """Notify developers that live emote set updates stopped: only the 8-hour checks are left until a restart."""
        embed = discord.Embed(
            colour=0x345245,
            title="7TV: live emote set updates stopped",
            description="The 7TV EventAPI client gave up; cycle emotes are only checked every 8 hours until a restart.",
        )
        await self.bot.error_notification_manager.register(error, embed=embed)

    # --- COMMON TASKS -------------------------------------------------------------------------------------------------

    async def fill_cache(self, reward: Reward) -> None:
        """Fill cache.

        Just a convenience so we don't query database each redemption.
        """
        query = f"SELECT reward_id FROM {reward.table}"  # ruff: ignore[hardcoded-sql-expression]
        reward.cache = {r for (r,) in await self.bot.pool.fetch(query)}

    @loop(seconds=10)
    async def fill_all_caches(self) -> None:
        """Task to fill caches on startup."""
        try:
            for literal in self.rewards:
                await self.fill_cache(literal)
        except Exception:  # ruff: ignore[blind-except]
            return
        else:
            self.caches_ready.set()
            self.fill_all_caches.stop()

    @loop(hours=8)
    async def double_check_reward_redemptions_queues(self) -> None:
        """Double-check the reward redemption queues.

        This double-checks the redemption queue for the following channel points rewards:
        * "Add cycle emote"
        * "Remove + blacklist emote"
        * "Add permanent emote"
        """
        for reward in self.rewards:
            query = f"SELECT reward_id, broadcaster_id FROM {reward.table}"  # ruff: ignore[hardcoded-sql-expression]
            for row in await self.bot.pool.fetch(query):
                try:
                    await self.process_redemption_queue(reward, row["broadcaster_id"], row["reward_id"])
                except Exception as error:  # ruff: ignore[blind-except], one broken channel must not stop the others
                    embed = discord.Embed(
                        colour=0x345245,
                        title=f"7TV: re-checking the {reward.name!r} queue failed",
                        description=f"Broadcaster {row['broadcaster_id']}, reward {row['reward_id']}",
                    )
                    await self.bot.error_notification_manager.register(error, embed=embed)

    async def process_redemption_queue(self, reward: Reward, broadcaster_id: str, reward_id: str) -> None:
        """Process the redemptions left unfulfilled in one channel's reward queue, refunding the ones that fail.

        The first unexpected error stops processing this queue: it propagates after its redemption is refunded.
        """
        custom_reward = ut.ni(
            await self.bot.create_partialuser(broadcaster_id).fetch_custom_rewards(ids=[reward_id], manageable=True)
        )
        if custom_reward is None:
            return

        async for redemption in custom_reward.fetch_redemptions(status="UNFULFILLED", sort="OLDEST"):
            try:
                await reward.processor(redemption)
            except (
                UnsatisfyingResultError,
                errors.BadUserInputError,
                errors.NotAllowedError,
                errors.RespondWithError,
            ):
                await self.redemption_refund(redemption)
            except Exception:
                await self.redemption_refund(redemption)
                raise

    # --- COMMON QUERIES -----------------------------------------------------------------------------------------------

    async def select_allow_common_words(self, broadcaster_id: str) -> bool:
        """Select broadcaster's allow common words boolean."""
        query = "SELECT allow_common_words FROM stv_users WHERE broadcaster_id = $1;"
        return await self.bot.pool.fetchval(query, broadcaster_id)

    async def select_emote_set(self, broadcaster_id: str) -> PartialEmoteSet:
        """Select emote set id."""
        query = "SELECT emote_set_id FROM stv_users WHERE broadcaster_id = $1;"
        emote_set_id: str | None = await self.bot.pool.fetchval(query, broadcaster_id)
        if emote_set_id is None:
            msg = f"7tv features are not attached to any of the emote sets {self.EMOTE}"
            raise errors.RespondWithError(msg)
        return PartialEmoteSet(self.bot.stv, emote_set_id=emote_set_id)

    async def insert_into_stv_users(self, broadcaster_id: str, emote_set_id: str | None = None) -> str:
        """Add to `stv_users` table."""
        partial_user = self.bot.stv.create_partial_user(broadcaster_id)
        user_info = await partial_user.fetch_info()

        if emote_set_id is not None and emote_set_id != user_info.active_emote_set_id:
            # we need to validate ownership and get its name
            emote_set_info = await self.bot.stv.create_partial_emote_set(emote_set_id).fetch_info()
            if emote_set_info.owner_id != user_info.id:
                msg = "You are not allowed to attach to emote sets you don't own"
                raise errors.RespondWithError(msg)

            emote_set_name = emote_set_info.name
        else:
            emote_set_name = user_info.active_emote_set_name
            emote_set_id = user_info.active_emote_set_id

        query = """
            INSERT INTO stv_users
                (broadcaster_id, stv_user_id, emote_set_id)
            VALUES ($1, $2, $3)
            ON CONFLICT(broadcaster_id)
                DO UPDATE SET stv_user_id  = $2,
                            emote_set_id = $3;
        """
        await self.bot.pool.execute(query, broadcaster_id, user_info.id, emote_set_id)
        await self.watch_attached_emote_sets()
        return f"linked bot's 7tv features to your '{emote_set_name}' emote set ({emote_set_id}) {self.EMOTE}"

    async def delete_from_cycle_emotes(self, emote_id: str, emote_set_id: str) -> None:
        """Delete an emote from ``stv_cycle_emotes``."""
        query = "DELETE FROM stv_cycle_emotes WHERE emote_id = $1 AND emote_set_id = $2"
        await self.bot.pool.execute(query, emote_id, emote_set_id)

    # --- COMMON UTILS -------------------------------------------------------------------------------------------------

    async def fulfil_redemption(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
    ) -> None:
        """Fulfil redemption.

        TwitchIO quirk - the interface for ``ChannelPointsRedemptionAdd`` and ``CustomRewardRedemption`` is slightly
        different despite essentially representing the same thing, but we still need to account for the differences.
        """
        if redemption.status != "UNFULFILLED":
            # Already done
            return

        with contextlib.suppress(twitchio.HTTPException):
            if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
                await redemption.fulfill(token_for=redemption.broadcaster.id)
            else:
                await redemption.fulfill()

    async def redemption_refund(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
    ) -> None:
        """Redemption refund.

        TwitchIO quirk - the interface for ``ChannelPointsRedemptionAdd`` and ``CustomRewardRedemption`` is slightly
        different despite essentially representing the same thing, but we still need to account for the differences.
        """
        if redemption.status != "UNFULFILLED":
            # Already done
            return

        with contextlib.suppress(twitchio.HTTPException):
            if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
                await redemption.refund(token_for=redemption.broadcaster.id)
            else:
                # ``CustomRewardRedemption`` automatically puts proper token
                await redemption.refund()

    async def redemption_respond(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
        content: str,
    ) -> None:
        """Redemption respond.

        TwitchIO quirk - the interface for ``ChannelPointsRedemptionAdd`` and ``CustomRewardRedemption`` is slightly
        different despite essentially representing the same thing, but we still need to account for the differences.
        """
        if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
            await redemption.respond(content)
        else:
            await redemption.broadcaster.send_message(content, sender=self.bot.bot_id)

    # --- VALIDATIONS --------------------------------------------------------------------------------------------------

    NO_REWARD_ERROR_MSG = "This broadcaster does not have {0!r} channel points reward set up " + EMOTE

    async def validate_reward_exists(self, reward: Reward, broadcaster_id: str) -> None:
        """Validate whether the broadcaster has reward within the database."""
        query = f"SELECT COUNT(1) FROM {reward.table} WHERE broadcaster_id = $1"  # ruff: ignore[hardcoded-sql-expression]
        count: int = await self.bot.pool.fetchval(query, broadcaster_id)
        if count == 0:
            msg = self.NO_REWARD_ERROR_MSG.format(reward.name)
            raise errors.RespondWithError(msg)

    async def validate_editor_status(self, ctx: Context) -> None:
        """Validate whether the bot is currently a 7TV editor for the ctx.broadcaster."""
        partial_user = ctx.bot.stv.create_partial_user(ctx.broadcaster.id)
        editor_for = await partial_user.check_bot_editor()

        if not editor_for.is_enough_permissions:
            msg = (
                "7tv editor invite was sent but it does not have required permissions "
                f"(it needs 'Emote Sets > Manage') {self.EMOTE}"
            )
            raise errors.RespondWithError(msg)
        if editor_for.state != "ACCEPTED":
            msg = (
                f"7tv editor invite was sent, permissions are okay, invite state={editor_for.state}, "
                f"please use '{ctx.prefix}7tv editor accept' command to make the bot accept it {self.EMOTE}"
            )
            raise errors.RespondWithError(msg)

    async def validate_reward_id(
        self,
        redemption: twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption,
        reward: Reward,
    ) -> bool:
        """Validate reward id.

        Also refunds points to Irene because you know, testing costs :D
        """
        await self.caches_ready.wait()  # need cache to be filled.
        if redemption.reward.id not in reward.cache:
            return False

        if self.is_dev(redemption.user.id):
            # Refund the points for Irene because you know, testing costs :D
            await self.redemption_refund(redemption)
        return True

    async def validate_is_emote_blacklisted(self, broadcaster_id: str, emote_id: str) -> Literal[True]:
        """Validate whether the emote is blacklisted.

        Raises
        ------
        errors.NotAllowedError
            Emote is blacklisted.
        """
        query = """
            SELECT e.emote_id, e.blacklisted_at, r.duration, r.remove_only
            FROM stv_blacklist_emotes e
                    JOIN stv_blacklist_rewards r
                        ON r.broadcaster_id = e.broadcaster_id
            WHERE e.emote_id = $1
                AND r.broadcaster_id = $2;
        """
        row = await self.bot.pool.fetchrow_as(BlacklistedEmoteRow, query, emote_id, broadcaster_id)
        if row is None:
            # Emote is not blacklisted.
            return True
        if row.remove_only:
            # Blacklist is turned off.
            return True

        expire_dt = clock.get_next_hour_start(row.blacklisted_at + dt.timedelta(hours=row.duration))
        msg = (
            "The requested emote is blacklisted; "
            f"{clock.human_datetime_diff(expire_dt, mode='short')} until it is allowed {self.EMOTE}"
        )
        raise errors.NotAllowedError(msg)

    async def validate_is_emote_alias_a_common_word(
        self, broadcaster_id: str, emote_id: str, emote_alias: str | None = None
    ) -> Literal[True]:
        """Validate whether the emote alias is a common word.

        Internally, this just checks against a list of common words.
        Only lowercase strings are not allowed.
        For example, it's fine to have an emote "HELLO" because it's not a common word anymore.

        Raises
        ------
        errors.NotAllowedError
            Emote alias is a common word and the broadcaster does not allow such.
        """
        if await self.select_allow_common_words(broadcaster_id):
            # Common words are allowed as emote aliases
            return True
        if emote_alias is None:
            # we have to check emote's default name
            emote = await self.bot.stv.fetch_emote(emote_id)
            emote_alias = emote.default_name
        if emote_alias in COMMON_WORDS:
            msg = "Common words are not allowed to be used as emote aliases"
            raise errors.NotAllowedError(msg)
        if emote_alias.isnumeric():
            msg = "Numbers are considered as a common words and as such not allowed"
            raise errors.NotAllowedError(msg)
        return True

    async def run_add_emote_validators(
        self,
        emote_id: str,
        broadcaster_id: str,
        emote_alias: str | None = None,
    ) -> None:
        """Run all existing validations for 'Add Permanent/Cycle Emote' redemptions."""
        # Validations
        await self.validate_is_emote_blacklisted(broadcaster_id, emote_id)
        await self.validate_is_emote_alias_a_common_word(broadcaster_id, emote_id, emote_alias)

    # --- REWARD REMOVAL -----------------------------------------------------------------------------------------------

    @commands.Component.listener(name="custom_reward_remove")
    async def remind_stv_reward_remove(self, removed: twitchio.ChannelPointsRewardRemove) -> None:
        """Tell the streamer how to bring back a 7TV channel points reward they deleted on Twitch.

        The reward's database row stays: deleting it would also delete its settings and the channel's cycle emotes
        or blacklist, while ``--recreate`` brings the reward back with all of them.
        """
        if removed.id in self.rewards_being_replaced:
            self.rewards_being_replaced.discard(removed.id)
            return
        for reward in self.rewards:
            query = f"SELECT broadcaster_id FROM {reward.table} WHERE reward_id = $1"  # ruff: ignore[hardcoded-sql-expression]
            if await self.bot.pool.fetchval(query, removed.id) is None:
                continue
            await removed.respond(
                f"{removed.broadcaster.mention} I've noticed you've just removed the '{reward.name}' channel points "
                f"reward. To bring it back with the same settings, use '!7tv {reward.code} create --recreate' "
                f"{self.EMOTE}"
            )
            return

    # --- HELPERS ------------------------------------------------------------------------------------------------------

    async def create_custom_reward_helper(
        self,
        ctx: Context,
        *,
        reward: Reward,
        reward_title: str,
        reward_prompt: str,
        flags: RewardCreateFlags,
    ) -> str:
        """Create reward helper."""
        await self.validate_editor_status(ctx)
        # Validate arguments
        reward_title = flags.title or reward_title
        reward_cost = 10 if flags.cost is None else flags.cost
        if len(reward_title) > 45:
            msg = "Custom reward title is not allowed to be more than 45 characters"
            raise errors.BadUserInputError(msg)
        if reward_cost < 1:
            msg = "Custom reward cost must be at least 1"
            raise errors.BadUserInputError(msg)
        if len(reward_prompt) > 200:
            msg = "Custom reward prompt is not allowed to be more than 200 characters"
            raise ValueError(msg)

        query = f"SELECT reward_id FROM {reward.table} WHERE broadcaster_id = $1"  # ruff: ignore[hardcoded-sql-expression]
        old_reward_id: str | None = await self.bot.pool.fetchval(query, ctx.broadcaster.id)

        # Validate database data
        if old_reward_id is not None:
            if not flags.recreate:
                msg = (
                    f"The bot's database already has information about {reward.name} channel points reward "
                    "for this channel;"
                    " if it's not a mistake and you really want to delete old reward record, create a new reward and "
                    "override old information then use '--recreate' command flag "
                    f"{self.EMOTE}"
                )
                raise errors.RespondWithError(msg)
            # Recreate: I guess we are deleting the old reward
            self.rewards_being_replaced.add(old_reward_id)
            try:
                await ctx.broadcaster.delete_custom_reward(old_reward_id)
            except twitchio.HTTPException:
                self.rewards_being_replaced.discard(old_reward_id)  # e.g. already deleted: no removal event comes

        # Validate same title
        streamer_rewards = await ctx.broadcaster.fetch_custom_rewards()
        same_title_reward = next(
            (r for r in streamer_rewards if r.title == reward_title and r.id != old_reward_id), None
        )
        if same_title_reward is not None:
            msg = (
                f"This channel already has a channel points reward with a title '{reward_title}'? "
                "is it intentional that you call this command? If yes then rename/delete that reward then."
            )
            raise errors.RespondWithError(msg)

        custom_reward = await ctx.broadcaster.create_custom_reward(
            title=reward_title,
            cost=reward_cost,
            prompt=reward_prompt,
        )
        query = f"""
            INSERT INTO {reward.table}
            (broadcaster_id, reward_id)
            VALUES ($1, $2)
            ON CONFLICT (broadcaster_id)
                DO UPDATE SET reward_id = $2
        """  # ruff: ignore[hardcoded-sql-expression], table is developer-given.
        await self.bot.pool.execute(query, ctx.broadcaster.id, custom_reward.id)

        await self.fill_cache(reward)
        await ctx.send(
            f"Created {reward.name} channel points reward; "
            "PS. if you want to edit it (e.g. text or color) - visit your creator dashboard "
            f"(dashboard.twitch.tv/u/{ctx.broadcaster.name}/viewer-rewards/channel-points/rewards). "
            f"Just don't remove `Require Viewer to Enter Text`, please {self.EMOTE}",
        )
        return custom_reward.id

    async def get_custom_reward(self, reward: Reward, broadcaster: twitchio.PartialUser) -> twitchio.CustomReward:
        """Get custom reward helper."""
        query = f"SELECT reward_id FROM {reward.table} WHERE broadcaster_id = $1"  # ruff: ignore[hardcoded-sql-expression]
        reward_id: str | None = await self.bot.pool.fetchval(query, broadcaster.id)
        if reward_id is None:
            msg = f"Broadcaster does not have {reward.name} channel points reward set up {self.EMOTE}"
            raise errors.RespondWithError(msg)

        custom_reward = ut.ni(await broadcaster.fetch_custom_rewards(ids=[reward_id]))
        if custom_reward is None:
            msg = (
                f"It seems the {reward.name} reward was deleted? "
                f"Please, recreate it using `!7tv {reward.code} create --recreate`"
            )
            raise errors.RespondWithError(msg)

        return custom_reward

    # --- MAIN COMMAND -------------------------------------------------------------------------------------------------

    @commands.group(name="7tv", aliases=["stv"], invoke_fallback=True)
    async def stv(self, ctx: Context) -> None:
        """Group command for `!7tv`.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()
