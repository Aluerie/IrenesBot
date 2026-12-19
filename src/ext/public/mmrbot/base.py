# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""What the MMR Bot features share: the API clients and finding the streamer, their match and its players."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from config import env
from core import Component
from shared import errors
from shared.apis import dota2bot, steam_web
from shared.models import db_row

from .converter import MatchPlayer, extract_player_slot

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = (
    "SEPARATOR",
    "MMRBotBase",
    "NotablePlayersRow",
)


SEPARATOR = " \N{BULLET} "


@db_row
class NotablePlayersRow:
    """A row of ``dota_notable_players`` with a nickname."""

    friend_id: int
    nickname: str
    """The column is nullable: the queries skip the players without one."""


class MMRBotBase(Component):
    """The base for the MMR Bot features."""

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.steam_web = steam_web.SteamWebAPIClient(session=bot.session, api_key=env.STEAM_API_KEY)
        self.dota2bot_api = dota2bot.Dota2BotAPI(bot.session, env.DOTA2BOT_API_KEY)

    async def get_friend_id(self, broadcaster_id: str) -> int:
        """Get the friend id of the steam account the broadcaster has been seen last online on."""
        account = await self.dota2bot_api.get_streamer(broadcaster_id)
        return account.friend_id

    async def get_friend(self, broadcaster_id: str) -> dota2bot.Friend:
        """Find broadcaster's steam friend.

        Note that we only return their last-seen account.
        We assume the last-seen account is the one they want to use commands against.
        """
        friend_id = await self.get_friend_id(broadcaster_id)
        return await self.dota2bot_api.get_friend(friend_id)

    async def get_live_match(self, broadcaster_id: str) -> dota2bot.FriendLiveMatch:
        """Find broadcaster's active match."""
        streamer = await self.get_friend(broadcaster_id)
        live_match = streamer.live_match
        if live_match is None:
            msg = f"No Active Game Found \N{BULLET} Streamer's status: {streamer.status}"
            raise errors.RespondWithError(msg)
        if live_match.tag == "unsupported":
            raise errors.RespondWithError(live_match.message)
        if live_match.state == dota2bot.MatchState.GaveUp:
            msg = "I'm not able to fetch data for this match, sorry."
            raise errors.RespondWithError(msg)
        return live_match

    async def get_match_player(self, broadcaster_id: str, argument: str | None) -> MatchPlayer:
        """Find the player of broadcaster's active match a chatter means, see `extract_player_slot`.

        Parameters
        ----------
        broadcaster_id
            The channel the command is used in.
        argument
            What the chatter has typed, or ``None`` for the streamer themselves.
        """
        match = await self.get_live_match(broadcaster_id)
        if not match.players:
            msg = "No player data yet."
            raise errors.RespondWithError(msg)
        if argument is not None:
            slot = extract_player_slot(argument, [player.hero for player in match.players])
        else:
            friend_id = await self.get_friend_id(broadcaster_id)
            slot = next((slot for slot, player in enumerate(match.players) if player.id == friend_id), None)
            if slot is None:
                msg = 'The streamer is spectating: name the player, i.e. "PA", "7" or "blue".'
                raise errors.RespondWithError(msg)
        return MatchPlayer(match, slot, match.players[slot])

    async def send_with_tag(
        self, ctx: Context, match: dota2bot.FriendLiveMatch, content: str, *, delayed: bool = False
    ) -> None:
        """Send the response with a prefix describing where the data comes from, if it's not a regular case.

        Parameters
        ----------
        ctx
            Command context.
        match
            The live match the response is about.
        content
            The response itself.
        delayed
            Whether the data lags behind the game. This applies to matches the streamer is playing.
        """
        if match.tag == "spectating":
            prefix = "[Spectating] "
        elif delayed:
            prefix = "[2m delay] "
        else:
            prefix = ""
        await ctx.send(f"{prefix}{content}")
