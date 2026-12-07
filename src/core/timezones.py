# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Timezones that chatters save with ``!timezone``, used by ``!remind``, ``!time`` and others."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from shared.concepts.db import PoolTypedWithAny

__all__ = ("ChatterTimezones",)


class ChatterTimezones:
    """The chatters' saved timezones (IANA keys like ``Europe/Moscow``), cached in memory.

    Twitch doesn't tell the bot anybody's timezone, so chatters save theirs themselves.
    """

    def __init__(self, pool: PoolTypedWithAny) -> None:
        self.pool: PoolTypedWithAny = pool
        self._cache: dict[int, str | None] = {}
        """Saved timezone of each chatter looked up so far (`None`: they have none)."""

    async def get(self, user_id: int | str) -> str | None:
        """Get the timezone a chatter saved, if any."""
        user_id = int(user_id)
        if user_id not in self._cache:
            query = "SELECT timezone FROM chatter_timezones WHERE user_id = $1"
            self._cache[user_id] = await self.pool.fetchval(query, user_id)
        return self._cache[user_id]

    async def set(self, user_id: int | str, timezone: str) -> None:
        """Save a chatter's timezone, given as an IANA key."""
        user_id = int(user_id)
        query = """
            INSERT INTO chatter_timezones (user_id, timezone) VALUES ($1, $2)
            ON CONFLICT (user_id) DO UPDATE SET timezone = EXCLUDED.timezone, updated_at = NOW()
        """
        await self.pool.execute(query, user_id, timezone)
        self._cache[user_id] = timezone

    async def clear(self, user_id: int | str) -> None:
        """Forget a chatter's timezone."""
        user_id = int(user_id)
        await self.pool.execute("DELETE FROM chatter_timezones WHERE user_id = $1", user_id)
        self._cache[user_id] = None
