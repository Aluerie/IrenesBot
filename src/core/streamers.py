# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Index of the streamers who authorized the bot, with their online state."""

from __future__ import annotations

import datetime as dt
import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from loguru import logger
from twitchio.ext import commands

from shared.concepts import loop
from shared.models import db_row

if TYPE_CHECKING:
    import twitchio

    from .bot import Bot


__all__ = (
    "Streamer",
    "StreamerIndex",
)


@db_row
class StreamerNameRow:
    user_id: str
    display_name: str | None
    """`None` for a moment after a streamer authorizes the bot: the name is saved right after the token."""


# The most user ids Twitch accepts in one "Get Streams" or "Get Users" request, and the largest page size.
TWITCH_MAX_IDS = 100


@dataclass
class Streamer:
    """A streamer who authorized the bot, as stored in `Bot.streamers`."""

    id: str
    online: bool = False
    started_dt: dt.datetime | None = None


class StreamerIndex(commands.Component):
    """Keep `Bot.streamers` up to date: who authorized the bot and whether they are live.

    TwitchIO doesn't cache streams, it only fetches their state at the moment of the request.
    Keeping the online state here saves a `fetch_streams` call every time a feature asks whether a channel is live.

    The bot adds this component itself before it loads any extension, since many of them depend on the index.
    """

    def __init__(self, bot: Bot) -> None:
        self.bot: Bot = bot

    @override
    async def component_load(self) -> None:
        self.fill_index.start()
        self.sync_display_names.start()

    @override
    async def component_teardown(self) -> None:
        self.fill_index.cancel()
        self.sync_display_names.cancel()

    async def add(self, user_ids: list[str]) -> None:
        """Add streamers to the index, fetching which of them are live right now."""
        for user_id in user_ids:
            self.bot.streamers.setdefault(user_id, Streamer(user_id))
        if not user_ids:
            # with no `user_ids`, `fetch_streams` returns the top live streams on all of Twitch
            return
        # Twitch takes at most 100 ids per request, and `await fetch_streams(...)` would return only the first page
        # (20 streams by default): iterate over every page instead.
        for batch in itertools.batched(user_ids, TWITCH_MAX_IDS, strict=False):
            async for stream in self.bot.fetch_streams(user_ids=list(batch), first=TWITCH_MAX_IDS):
                streamer = self.bot.streamers[stream.user.id]
                streamer.online = True
                streamer.started_dt = stream.started_at

    @loop(count=1)
    async def fill_index(self) -> None:
        """Fill the index with every streamer from the `tokens` table on startup."""
        logger.debug("Filling `bot.streamers` index")
        query = "SELECT user_id FROM tokens WHERE user_type != 'bot';"
        await self.add(await self.bot.pool.fetchcol_as(str, query))
        logger.debug("Finished filling `bot.streamers` index")
        self.bot.streamers_index_ready.set()

    @commands.Component.listener(name="stream_online")
    async def mark_online(self, online: twitchio.StreamOnline) -> None:
        """Mark the streamer as live."""
        streamer = self.bot.streamers.setdefault(online.broadcaster.id, Streamer(online.broadcaster.id))
        streamer.online = True
        streamer.started_dt = online.started_at

    @commands.Component.listener(name="stream_offline")
    async def mark_offline(self, offline: twitchio.StreamOffline) -> None:
        """Mark the streamer as offline."""
        streamer = self.bot.streamers.setdefault(offline.broadcaster.id, Streamer(offline.broadcaster.id))
        streamer.online = False
        streamer.started_dt = None

    @commands.Component.listener(name="user_update")
    async def rename(self, update: twitchio.UserUpdate) -> None:
        """Save the new display name of a streamer who renamed themselves on Twitch."""
        query = "UPDATE tokens SET display_name = $1 WHERE user_id = $2 AND display_name IS DISTINCT FROM $1;"
        await self.bot.pool.execute(query, update.user.display_name, update.user.id)

    @loop(time=dt.time(hour=6, minute=34, second=10))
    async def sync_display_names(self) -> None:
        """Update `tokens.display_name` for streamers who renamed themselves on Twitch.

        `rename` keeps the names up to date as it happens, this catches the renames it missed,
        e.g. while the bot was down. The bot identifies everyone by their Twitch id, but Dota2Bot's
        owner-only `!spectate` finds streamers by these names, and they keep the database readable.
        """
        query = "SELECT user_id, display_name FROM tokens;"
        rows = await self.bot.pool.fetch_as(StreamerNameRow, query)
        database_names = {row.user_id: row.display_name for row in rows}
        if not database_names:
            return

        # `fetch_users` raises ValueError for more than 100 ids.
        for batch in itertools.batched(database_names, TWITCH_MAX_IDS, strict=False):
            for user in await self.bot.fetch_users(ids=list(batch)):
                if user.display_name is not None and user.display_name != database_names[user.id]:
                    query = "UPDATE tokens SET display_name = $1 WHERE user_id = $2"
                    await self.bot.pool.execute(query, user.display_name, user.id)
