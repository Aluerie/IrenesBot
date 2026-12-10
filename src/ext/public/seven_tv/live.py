# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Live updates of the emote sets the bot works with, over the 7TV EventAPI (``seven-tv-events``)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import seven_tv_events

from shared.concepts import prefixed_logger

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable

    import aiohttp

__all__ = ("EmoteSetWatcher",)

log = prefixed_logger("🤯")


class EmoteSetWatcher:
    """Tell when somebody other than the bot removes emotes from the watched emote sets.

    The bot's own changes are ignored: it updates its database itself, and handling its events could interfere
    with a change still in progress (e.g. `swap_emotes` putting an emote back).

    Parameters
    ----------
    session
        The bot's session, for the WebSocket connection.
    bot_stv_id
        The bot's 7TV user ID: emote set changes made by it are ignored.
    on_emotes_removed
        Called with the emote set ID (as given to `watch`) when emotes are removed from it.
    on_stopped
        Called with the error when the client stops for good: it reconnects by itself otherwise.
    """

    def __init__(
        self,
        *,
        session: aiohttp.ClientSession,
        bot_stv_id: str,
        on_emotes_removed: Callable[[str], Awaitable[None]],
        on_stopped: Callable[[Exception], Awaitable[None]],
    ) -> None:
        self.client = seven_tv_events.Client(session=session)
        self.client.add_dispatch_handler(seven_tv_events.SubscriptionType.EMOTE_SET_UPDATE, self.on_emote_set_update)
        self.bot_stv_id = seven_tv_events.legacy_id_to_ulid(bot_stv_id)
        self.on_emotes_removed = on_emotes_removed
        self.on_stopped = on_stopped
        self.watched: dict[str, str] = {}
        """Watched emote sets: their ID in the ULID form events use -> the ID as given to `watch`."""
        self._supervisor: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Connect in the background: the bot doesn't wait for 7TV, subscriptions are sent once connected."""
        await self.client.start(wait=False)
        self._supervisor = asyncio.create_task(self._supervise(), name="seven_tv:emote_set_watcher")

    async def close(self) -> None:
        """Disconnect."""
        await self.client.close()
        if self._supervisor is not None:
            await self._supervisor

    async def _supervise(self) -> None:
        try:
            await self.client.wait_closed()
        except Exception as error:
            log.exception("7TV EventAPI client stopped for good")
            await self.on_stopped(error)

    async def watch(self, emote_set_ids: Iterable[str]) -> None:
        """Watch exactly these emote sets: subscribe to the new ones, unsubscribe from the ones not given."""
        wanted = {seven_tv_events.legacy_id_to_ulid(emote_set_id): emote_set_id for emote_set_id in emote_set_ids}
        for ulid in self.watched.keys() - wanted.keys():
            del self.watched[ulid]
            await self.client.unsubscribe(seven_tv_events.SubscriptionType.EMOTE_SET_UPDATE, object_id=ulid)
        for ulid, emote_set_id in wanted.items():
            if ulid in self.watched:
                continue
            # recorded before awaiting, so a concurrent `watch` doesn't subscribe a second time
            self.watched[ulid] = emote_set_id
            try:
                await self.client.subscribe(seven_tv_events.SubscriptionType.EMOTE_SET_UPDATE, object_id=ulid)
            except seven_tv_events.SubscriptionError as error:
                del self.watched[ulid]
                log.warning("Can't watch 7TV emote set {} for live updates: {}", emote_set_id, error)

    async def on_emote_set_update(self, event: seven_tv_events.Dispatch) -> None:
        """Call `on_emotes_removed` for emotes that somebody but the bot removed from a watched emote set."""
        emote_set_id = self.watched.get(event.body.id)
        if emote_set_id is None:
            return
        if event.body.actor is not None and event.body.actor.id == self.bot_stv_id:
            return
        if not any(change.key == "emotes" for change in event.body.pulled):
            return
        try:
            await self.on_emotes_removed(emote_set_id)
        except Exception:
            log.exception("Failed to process emotes removed from 7TV emote set {}", emote_set_id)
