# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""7TV emote usage: counting the attached emote set's emotes in chat, ``!7tv stats`` and ``!7tv unused``."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from typing import TYPE_CHECKING, Any, Final

from twitchio.ext import commands

from shared import clock, errors
from shared.concepts import loop
from shared.models import db_row
from utils import const
lazy from shared.apis.stv import PartialEmoteSet

from .base import SevenTVBase, log

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    import twitchio

    from core import Bot, Context


__all__ = (
    "EmoteStats",
    "emotes_in_message",
    "fit_into_message",
)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""

STATS_DAYS: Final = 30
"""The default period of ``!7tv stats`` and ``!7tv unused``, in days."""
MAX_UNUSED_DAYS: Final = 365
TOP_EMOTES: Final = 10

type UsageKey = tuple[dt.date, str, str]
"""The UTC day, the broadcaster's ID and the emote's ID."""


# --- DATABASE ROWS ----------------------------------------------------------------------------------------------------


@db_row
class EmoteUsesRow:
    emote_id: str
    uses: int


# --- HELPERS ----------------------------------------------------------------------------------------------------------


def emotes_in_message(text: str, aliases: Mapping[str, str]) -> set[str]:
    """Return the IDs of the emotes a chat message uses: its words that are aliases in the emote set.

    Case-sensitive, like 7TV itself: ``erm`` isn't ``Erm``. Each emote counts once, however many times it repeats.
    """
    return {aliases[word] for word in text.split() if word in aliases}


def fit_into_message(header: str, names: Sequence[str], width: int = const.MAX_MESSAGE_LENGTH - 2) -> str:
    """Put ``header`` and as many ``names`` as fit into one chat message, then say how many are left: ``+12 more``.

    The default width leaves room for the 2 characters that `Context.send` may append to a rejected message.
    """
    content = header
    for index, name in enumerate(names):
        candidate = f"{content} {name}"
        left = len(names) - index - 1
        if len(candidate) + (len(f" +{left} more") if left else 0) > width:
            return f"{content} +{len(names) - index} more"
        content = candidate
    return content


def format_day(day: dt.date) -> str:
    """Format a date for chat: ``11 Dec 2026``."""
    return f"{day.day} {day:%b %Y}"


# --- COMPONENT --------------------------------------------------------------------------------------------------------


class EmoteStats(SevenTVBase):
    """Counting the attached emote sets' emotes in chat, ``!7tv stats`` and ``!7tv unused``.

    The counts are kept in memory and saved to ``stv_emote_usage`` every minute, so a busy chat doesn't write to
    the database on every message. `SevenTVPublic` starts the loops and saves what's left when it unloads.
    """

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.emote_aliases: dict[str, dict[str, str]] = {}
        """Per broadcaster with an attached emote set: emote alias -> emote ID. Refreshed every 10 minutes."""
        self.alias_refresh_failures: set[str] = set()
        """Broadcasters whose emote set couldn't be fetched last time: their next failures aren't logged again."""
        self.emote_usage: Counter[UsageKey] = Counter()
        """Emote uses counted since they were last saved to the database."""

    # --- COUNTING -----------------------------------------------------------------------------------------------------

    @loop(minutes=10)
    async def refresh_emote_aliases(self) -> None:
        """Refresh which words are emotes in each attached emote set.

        A channel whose emote set can't be fetched keeps its previous aliases.
        """
        aliases: dict[str, dict[str, str]] = {}
        query = "SELECT broadcaster_id, emote_set_id FROM stv_users"
        for broadcaster_id, emote_set_id in await self.bot.pool.fetch(query):
            try:
                emotes = await PartialEmoteSet(self.bot.stv, emote_set_id).fetch_all_emotes()
            except Exception:  # ruff: ignore[catch-exception-or-base-exception], one broken emote set must not stop the others
                if broadcaster_id not in self.alias_refresh_failures:
                    self.alias_refresh_failures.add(broadcaster_id)
                    log.exception("Can't fetch 7TV emote set {} to count its emotes in chat", emote_set_id)
                if broadcaster_id in self.emote_aliases:
                    aliases[broadcaster_id] = self.emote_aliases[broadcaster_id]
                continue
            self.alias_refresh_failures.discard(broadcaster_id)
            aliases[broadcaster_id] = {emote.alias: emote.id for emote in emotes}
        self.emote_aliases = aliases

    @commands.Component.listener(name="message")
    async def count_emote_usage(self, message: twitchio.ChatMessage) -> None:
        """Count the attached emote set's emotes in a chat message.

        Skips commands (they name emotes rather than use them), the bot's own messages and other known bots.
        """
        aliases = self.emote_aliases.get(message.broadcaster.id)
        if aliases is None or not message.text or message.text.startswith("!"):
            return
        if message.chatter.id == self.bot.bot_id or message.chatter.name in const.BotsLowerName:
            return
        day = clock.utcnow().date()
        for emote_id in emotes_in_message(message.text, aliases):
            self.emote_usage[day, message.broadcaster.id, emote_id] += 1

    async def save_emote_usage(self) -> None:
        """Add the counted emote uses to ``stv_emote_usage``.

        Counts of channels that detached their emote set meanwhile are dropped. If the query fails, the counts go
        back into memory for the next try.
        """
        if not self.emote_usage:
            return
        usage, self.emote_usage = self.emote_usage, Counter()  # swapped before the await: new uses go to the new one
        days, broadcaster_ids, emote_ids = (list(column) for column in zip(*usage, strict=True))
        query = """
            INSERT INTO stv_emote_usage (broadcaster_id, emote_id, day, uses)
            SELECT u.broadcaster_id, u.emote_id, u.day, u.uses
            FROM unnest($1::date[], $2::text[], $3::text[], $4::int[]) AS u (day, broadcaster_id, emote_id, uses)
            WHERE u.broadcaster_id IN (SELECT broadcaster_id FROM stv_users)
            ON CONFLICT (broadcaster_id, emote_id, day)
                DO UPDATE SET uses = stv_emote_usage.uses + excluded.uses;
        """
        try:
            await self.bot.pool.execute(query, days, broadcaster_ids, emote_ids, list(usage.values()))
        except Exception:
            self.emote_usage.update(usage)
            raise

    @loop(minutes=1)
    async def save_emote_usage_task(self) -> None:
        """Save the counted emote uses every minute."""
        await self.save_emote_usage()

    # --- QUERIES ------------------------------------------------------------------------------------------------------

    async def fetch_emote_aliases(self, broadcaster_id: str) -> dict[str, str]:
        """Return the channel's emote alias -> emote ID mapping, fetching the emote set if it isn't cached yet.

        `select_emote_set` raises `errors.RespondWithError` if the channel didn't attach an emote set.
        """
        aliases = self.emote_aliases.get(broadcaster_id)
        if aliases is None:
            emote_set = await self.select_emote_set(broadcaster_id)
            aliases = {emote.alias: emote.id for emote in await emote_set.fetch_all_emotes()}
            self.emote_aliases[broadcaster_id] = aliases
        return aliases

    async def fetch_tracking_start(self, broadcaster_id: str) -> dt.date:
        """Return the first day with recorded emote uses in the channel.

        Raises
        ------
        errors.RespondWithError
            Nothing is recorded yet.
        """
        query = "SELECT MIN(day) FROM stv_emote_usage WHERE broadcaster_id = $1"
        since = await self.bot.pool.fetchval_as(dt.date, query, broadcaster_id)
        if since is None:
            msg = f"I haven't seen any emotes of the attached emote set in chat yet {self.EMOTE}"
            raise errors.RespondWithError(msg)
        return since

    async def fetch_uses(self, broadcaster_id: str, since: dt.date) -> dict[str, int]:
        """Return how many messages used each emote in the channel since the day (included)."""
        query = """
            SELECT emote_id, SUM(uses)::int AS uses FROM stv_emote_usage
            WHERE broadcaster_id = $1 AND day >= $2
            GROUP BY emote_id
        """
        rows = await self.bot.pool.fetch_as(EmoteUsesRow, query, broadcaster_id, since)
        return {row.emote_id: row.uses for row in rows}

    # --- COMMANDS -----------------------------------------------------------------------------------------------------

    @commands.cooldown(rate=1, per=15, key=commands.BucketType.channel)
    @stv.command(name="stats", aliases=["top"])
    async def stv_stats(self, ctx: Context, emote: str | None = None) -> None:
        """📊 Show the most used emotes of the attached emote set in the last 30 days, or how much an emote is used.

        The bot counts the chat messages that use the attached emote set's emotes. A message counts once per emote,
        however many times it repeats it. Commands and known bots' messages don't count.

        Parameters
        ----------
        emote
            Optional, the emote's name in the attached emote set. If not provided, shows the top 10 emotes.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !7tv stats
           IrenesBot: 📊 Top emotes in the last 30 days: Erm 412, xdd 301, Aware 187, Clueless 154, BOOBA 98,
              pepeJAM 77, Okayge 61, peepoHey 45, smh 33, FurinaDance 12 • more:
              parrot-thankful-trivially.ngrok-free.app/7tv/irene_adler__
           CharlotteChatter: !7tv stats Erm
           IrenesBot: 📊 Erm: 412 uses in the last 30 days (#1 of 254 emotes), 2318 since 3 Jun 2026
        """
        broadcaster_id = ctx.broadcaster.id
        aliases = await self.fetch_emote_aliases(broadcaster_id)
        tracking_start = await self.fetch_tracking_start(broadcaster_id)
        window_start = clock.utcnow().date() - dt.timedelta(days=STATS_DAYS - 1)
        period = (
            f"since {format_day(tracking_start)}" if tracking_start > window_start else f"in the last {STATS_DAYS} days"
        )
        uses = await self.fetch_uses(broadcaster_id, window_start)
        ranking = sorted(aliases.items(), key=lambda item: uses.get(item[1], 0), reverse=True)

        if emote is None:
            top = [f"{alias} {uses[emote_id]}" for alias, emote_id in ranking[:TOP_EMOTES] if uses.get(emote_id, 0) > 0]
            content = f"📊 Top emotes {period}: {', '.join(top)}"
            if (url := self.channel_page_url(ctx.broadcaster)) is not None:
                content += f" \N{BULLET} more: {url}"
            await ctx.send(content)
            return

        alias = self.resolve_alias(aliases, emote)
        emote_id = aliases[alias]
        recent = uses.get(emote_id, 0)
        rank = 1 + sum(1 for other_id in aliases.values() if uses.get(other_id, 0) > recent)
        content = f"📊 {alias}: {recent} uses {period} (#{rank} of {len(aliases)} emotes)"
        if tracking_start <= window_start:
            total = (await self.fetch_uses(broadcaster_id, tracking_start)).get(emote_id, 0)
            content += f", {total} since {format_day(tracking_start)}"
        await ctx.send(content)

    @commands.cooldown(rate=1, per=15, key=commands.BucketType.channel)
    @stv.command(name="unused")
    async def stv_unused(self, ctx: Context, days: int = STATS_DAYS) -> None:
        """🪦 Show the emotes of the attached emote set that nobody used in chat lately.

        Emotes added recently are listed too until somebody uses them.

        Parameters
        ----------
        days
            Optional, how many days to look back, up to 365. Default is 30.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !7tv unused 7
           IrenesBot: 🪦 8 emotes unused in the last 7 days
              (parrot-thankful-trivially.ngrok-free.app/7tv/irene_adler__): AINTNOWAY Bedge COPIUM DankG DankL
              monkaW PepeLaugh Sadge
        """
        if not 1 <= days <= MAX_UNUSED_DAYS:
            msg = f"Days must be from 1 to {MAX_UNUSED_DAYS}."
            raise errors.BadUserInputError(msg)
        broadcaster_id = ctx.broadcaster.id
        aliases = await self.fetch_emote_aliases(broadcaster_id)
        tracking_start = await self.fetch_tracking_start(broadcaster_id)
        window_start = clock.utcnow().date() - dt.timedelta(days=days - 1)
        period = f"since {format_day(tracking_start)}" if tracking_start > window_start else f"in the last {days} days"
        uses = await self.fetch_uses(broadcaster_id, window_start)

        unused = sorted((alias for alias, emote_id in aliases.items() if uses.get(emote_id, 0) == 0), key=str.casefold)
        if not unused:
            await ctx.send(f"Every emote was used {period} {const.Stv.wow}")
            return
        url = self.channel_page_url(ctx.broadcaster)
        header = f"🪦 {len(unused)} emotes unused {period}" + (f" ({url})" if url is not None else "") + ":"
        await ctx.send(fit_into_message(header, unused))

    def resolve_alias(self, aliases: Mapping[str, str], name: str) -> str:
        """Find the emote's alias in the emote set: as written, or the only one that matches it ignoring case.

        Raises
        ------
        errors.BadUserInputError
            No emote, or several emotes, match the name.
        """
        if name in aliases:
            return name
        matches = [alias for alias in aliases if alias.casefold() == name.casefold()]
        if len(matches) == 1:
            return matches[0]
        msg = (
            f"Several emotes match {name!r} ignoring case: {', '.join(matches)}"
            if matches
            else f"{name!r} isn't in the attached emote set {self.EMOTE}"
        )
        raise errors.BadUserInputError(msg)
