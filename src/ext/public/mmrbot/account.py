# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Commands about the streamer's Steam account: rank, profile links, status, party and linking it to the channel."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from twitchio.ext import commands

from shared import clock, errors, fmt
from shared.apis import local

from .base import SEPARATOR, MMRBotBase, NotablePlayersRow

if TYPE_CHECKING:
    from core import Context

__all__ = ("Account",)


class Account(MMRBotBase):
    """Commands about the streamer's Steam account."""

    @commands.command(aliases=["rank", "medal"])
    async def mmr(self, ctx: Context) -> None:
        """🎖️ Show the streamer's rank medal on their current account.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !mmr
           IrenesBot: Ancient 3
        """
        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        profile_card = await self.local_api.get_profile_card(friend_id)
        await ctx.send(profile_card.rank_display_name)

    @commands.command(aliases=["stratz", "opendota"])
    async def dotabuff(self, ctx: Context) -> None:
        """📇 Show a link to the streamer's stats profile on the site the alias names: Dotabuff, Stratz or OpenDota.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !dotabuff
           IrenesBot: dotabuff.com/players/123456789
        """
        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        invoked = (ctx.invoked_with or "stratz").lower()
        await ctx.send(content=f"{invoked}.com/players/{friend_id}")

    @commands.command(aliases=["lastseen"])
    async def status(self, ctx: Context) -> None:
        """👁️ Show the Steam account the bot last spotted the streamer in a match on.

        The bot treats that account as the "active" one for the other Dota 2 commands.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !lastseen
           IrenesBot: Xasthur id=198649370 status=Offline/Invisible - last seen in a match 33m40s ago
        """
        account = await self.local_api.get_streamer(ctx.broadcaster.id)
        streamer = await self.local_api.get_friend(account.friend_id)
        if account.last_seen is None:
            seen = "never seen in a match yet"
        else:
            delta = clock.utcnow() - account.last_seen
            seen = f"last seen in a match {clock.human_timedelta(delta, mode='short')} ago"
        response = f"{streamer.name} id={streamer.id} status={streamer.status} - {seen}"
        await ctx.send(response)

    @commands.command()
    async def party(self, ctx: Context) -> None:
        """🎉 Show who is in the streamer's party. Notable players get their nicknames.

        Only while the streamer appears online in Steam: Steam doesn't show the party of people who appear offline.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !party
           IrenesBot: Irene • Xasthurize (Xas) • Maria
        """
        friend = await self.get_friend(ctx.broadcaster.id)

        # the party includes the streamer themselves
        member_ids = [member_id for member_id in friend.party if member_id != friend.id]
        if not member_ids:
            # the party comes from Rich Presence, which Steam doesn't show for people who appear offline
            msg = "Streamer is not in a party (or appears offline in Steam, then I can't see it)."
            raise errors.RespondWithError(msg)

        query = (
            "SELECT friend_id, nickname FROM dota_notable_players WHERE friend_id = ANY($1) AND nickname IS NOT NULL;"
        )
        rows = await self.bot.pool.fetch_as(NotablePlayersRow, query, member_ids)
        notables = {row.friend_id: row.nickname for row in rows}

        # `gather` instead of `TaskGroup`, so `RespondWithError` is raised as is, not wrapped into an ExceptionGroup
        users = await asyncio.gather(*(self.local_api.get_steam_user(member_id) for member_id in member_ids))
        party_members = [
            f"{user.name} ({notables[member_id]})" if member_id in notables else user.name
            for member_id, user in zip(member_ids, users, strict=True)
        ]
        await ctx.send(SEPARATOR.join(party_members))

    @commands.is_owner()
    @commands.command(name="raw_rp")
    async def send_raw_rich_presence(self, ctx: Context) -> None:
        """Send current rich presence state to @irene for debugging reasons."""
        friend = await self.get_friend(ctx.broadcaster.id)
        to_send = fmt.codeblock(json.dumps(friend.raw_rich_presence, indent=2), "json")
        await self.bot.spam_webhook.send(content=to_send)
        await ctx.send(content="Sent the Rich Presence to the spam channel")

    @commands.is_broadcaster()
    @commands.command(name="steam-invite")
    async def steam_invite(self, ctx: Context, friend_id: int) -> None:
        """🤝 Link your Steam account to the channel, so the bot can find your matches.

        Then send the bot a friend request from that account within an hour, or before: the order doesn't matter.
        If you're Steam friends already, send the bot any Steam chat message instead.

        Parameters
        ----------
        friend_id
            Your steam account friend id.
            Please send it in steam_32ID format (e.g. for my bot it's 1807243552).
            steam_64ID format (e.g. 76561199767509280) should also work.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !steam-invite 123456789
           IrenesBot: Waiting an hour for a friend request from Irene (123456789): add me
              steamcommunity.com/id/irenesbot
        """
        link = await self.local_api.post_accept_invite(friend_id, ctx.broadcaster.id)
        account = f"{link.name} ({link.id})"
        match link.status:
            case local.LinkStatus.Waiting:
                bot_profile_link = f"steamcommunity.com/id/{'irenestest' if self.bot.test else 'irenesbot'}"
                content = f"Waiting an hour for a friend request from {account}: add me {bot_profile_link}"
            case local.LinkStatus.Accepted:
                content = f"Accepted the friend request from {account}, you're all set!"
            case local.LinkStatus.MessageMe:
                content = f"We're Steam friends already: send me any Steam chat message from {account} within an hour"
            case local.LinkStatus.Linked:
                content = f"{account} is linked to this channel already, you're all set!"
        await ctx.send(content)
