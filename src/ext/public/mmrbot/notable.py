# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""``!npm`` commands for trusted people to manage the notable players that ``!np`` and ``!party`` name."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from twitchio.ext import commands

from shared import errors
from utils import const, guards

from .base import SEPARATOR, MMRBotBase

if TYPE_CHECKING:
    from core import Context

__all__ = ("NotablePlayers",)


def is_allowed_to_add_notable() -> Any:
    """Allow !npm add/remove/rename to only be invoked by certain people."""

    def predicate(ctx: Context) -> bool:
        # Maybe we will edit this to be some proper dynamic database thing;
        allowed_ids = (const.UserID.Irene, const.UserID.Xas)
        if ctx.chatter.id in allowed_ids:
            return True
        msg = f"You are not allowed to add notable players into the bot's database {const.Ffz.peepoPolice}"
        raise errors.NotAllowedError(msg)

    return commands.guard(predicate)


class NotablePlayers(MMRBotBase):
    """Managing the list of notable players in the database."""

    @guards.is_production()
    @commands.group(name="npm", aliases=["np-dev"], invoke_fallback=True)
    async def npm_group(self, ctx: Context) -> None:
        """🧩 Commands for trusted people to manage the notable players that ``!np`` and ``!party`` name."""
        message = (
            '"!npm" is a group command: use it together with its subcommands (add, help, remove, find), '
            'i.e. "!npm add 123 Arteezy"'
        )
        await ctx.send(message)

    @is_allowed_to_add_notable()
    @npm_group.command(name="add", aliases=["edit", "rename"])
    async def npm_add(self, ctx: Context, friend_id: int, *, name: str) -> None:
        """📝 Add a notable player by their Steam friend ID, or rename one.

        As aliases show - this command is identical to ``!npm rename``.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !npm add 86745912 Arteezy
           IrenesBot: Saved notable player Arteezy (friend_id 86745912)
        """
        steam_user = await self.local_api.get_steam_user(friend_id)
        query = """
            INSERT INTO dota_notable_players
            (friend_id, nickname)
            VALUES ($1, $2)
            ON CONFLICT (friend_id) DO
                UPDATE SET nickname = $2;
        """
        await self.bot.pool.execute(query, steam_user.id, name)
        await ctx.send(f"Saved notable player {name} (friend_id {steam_user.id})")

    @is_allowed_to_add_notable()
    @npm_group.command(name="help")
    async def npm_help(self, ctx: Context) -> None:
        """❓ Show a short help for the ``!npm`` commands.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !npm help
           IrenesBot: !npm add 123 Arteezy • !npm remove 123 • !npm rename 123 SADBOY • where 123 is their friend_id;
              !npm find Arteezy - to get their friend_id.
        """
        response = (
            "!npm add 123 Arteezy \N{BULLET} "
            "!npm remove 123 \N{BULLET} "
            "!npm rename 123 SADBOY \N{BULLET} "
            "where 123 is their friend_id; "
            "!npm find Arteezy - to get their friend_id."
        )
        await ctx.send(response)

    @is_allowed_to_add_notable()
    @npm_group.command(name="remove")
    async def npm_remove(self, ctx: Context, friend_id: int) -> None:
        """🗑️ Remove a notable player.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !npm remove 86745912
           IrenesBot: Removed Arteezy (friend_id 86745912) from notable players
        """
        query = """
            DELETE FROM dota_notable_players
            WHERE friend_id = $1
            RETURNING nickname;
        """
        name: str | None = await self.bot.pool.fetchval(query, friend_id)
        if name is None:
            await ctx.send("This is not a notable player.")
            return
        await ctx.send(f"Removed {name} (friend_id {friend_id}) from notable players")

    @is_allowed_to_add_notable()
    @npm_group.command(name="find")
    async def npm_find(self, ctx: Context, *, name: str) -> None:
        """🔍 Find notable players by name, with their Steam friend IDs.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !npm find arteezy
           IrenesBot: 3 most similar entries "arteezy": Arteezy id=86745912 • Ari id=111620041 • Ame id=898754153
        """
        query = """
            SELECT friend_id, nickname
            FROM dota_notable_players
            ORDER BY public.similarity(nickname, $1) DESC
            LIMIT 3;
        """
        rows = await self.bot.pool.fetch(query, name)
        if not rows:
            await ctx.send("There are no notable players in the database yet.")
            return
        response = f'3 most similar entries "{name}": ' + SEPARATOR.join(
            f"{row['nickname']} id={row['friend_id']}" for row in rows
        )
        await ctx.send(response)
