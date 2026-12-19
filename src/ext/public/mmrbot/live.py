# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Commands about the streamer's live match: its players, their medals, items and the gold lead."""

from __future__ import annotations

import operator
from typing import TYPE_CHECKING, Annotated
from urllib import parse as url_parse

from steam.ext.dota2 import Item, LobbyType
from twitchio.ext import commands

from shared import errors

from .base import SEPARATOR, MMRBotBase, NotablePlayersRow
from .converter import MatchPlayer, PlayerConverter

if TYPE_CHECKING:
    from core import Context
    from shared.apis import dota2bot, steam_web

__all__ = ("LiveMatch",)


# Steam gives these ids to players with hidden profiles, they can't identify a player.
ANONYMOUS_ACCOUNT_IDS = frozenset({0, 4294967295})

LEAD_LOOKBACK = 5 * 60
"""Seconds back in the match that ``!lead`` compares the gold lead with."""


def fmt_lead(lead: int) -> str:
    """Format Radiant's net worth lead, i.e. "Dire +1.2k" for -1200."""
    if lead == 0:
        return "even"
    return f"{'Radiant' if lead > 0 else 'Dire'} +{abs(lead) / 1000:.1f}k"


def fmt_game_time(seconds: int) -> str:
    """Format the in-game clock, i.e. "23:07"."""
    sign = "-" if seconds < 0 else ""
    minutes, seconds = divmod(abs(seconds), 60)
    return f"{sign}{minutes}:{seconds:02}"


class LiveMatch(MMRBotBase):
    """Commands about the streamer's live match."""

    @commands.command()
    async def server_steam_id(self, ctx: Context) -> None:
        """🖥️ Show the server Steam ID of the current match.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !server_steam_id
           IrenesBot: 90295464167395331
        """
        # Useful to request `GetRealTimeStats` by hand.
        match = await self.get_live_match(ctx.broadcaster.id)
        content = "No server data yet." if match.server_steam_id is None else str(match.server_steam_id)
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["matchid"])
    async def match_id(self, ctx: Context) -> None:
        """🔢 Show the match ID of the current match.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !matchid
           IrenesBot: 8123456789
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        content = "No match data yet." if match.id is None else str(match.id)
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["gm"])
    async def game_medals(self, ctx: Context) -> None:
        """🏅 Show the rank medal of each player in the match.

        While the streamer appears online in Steam, it starts with the match's average MMR.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !gm
           IrenesBot: [Spectating] Zeus Immortal • Morphling Immortal #2096 • Tusk Divine • Pangolier Ancient •
              QueenOfPain Legend • Tidehunter Archon • Earthshaker Crusader • ChaosKnight Guardian • Clockwerk Herald •
              Io Immortal #1
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No player data yet"
        else:
            response_parts = [f"{player.identifier} {player.rank_display_name}" for player in match.players]
            prefix = f"[{avg_mmr} avg mmr] " if bool(avg_mmr := match.average_mmr) else ""
            content = prefix + SEPARATOR.join(response_parts)
        await self.send_with_tag(ctx, match, content)

    @commands.command()
    async def ranked(self, ctx: Context) -> None:
        """⚔️ Show whether the current match is ranked or not.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !ranked
           IrenesBot: Yes, it's Ranked (All Draft)
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if match.lobby_type is None or match.game_mode is None:
            content = "No lobby data yet."
        else:
            yes_no = "Yes" if match.lobby_type == LobbyType.Ranked else "No"
            content = f"{yes_no}, it's {match.lobby_type.display_name} ({match.game_mode.display_name})"
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["lifetime"])
    async def smurfs(self, ctx: Context) -> None:
        """🎮 Show how many games in total each player in the match has played.

        Not really a smurf detector, but a decent first hint.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !smurfs
           IrenesBot: Lifetime Games: Largo 9546 • Morphling 6580 • Zeus 9526 • Lina 5094 • Broodmother 5423 • Timbersaw
              2455 • Warlock 6712 • EarthSpirit 926 • TemplarAssassin 994 • MonkeyKing 6056
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No players data yet."
        else:
            response_parts = [
                f"{player.identifier} {'hidden' if player.id in ANONYMOUS_ACCOUNT_IDS else player.lifetime_games}"
                for player in sorted(match.players, key=operator.attrgetter("lifetime_games"))
            ]
            content = "Lifetime Games: " + SEPARATOR.join(response_parts)
        await self.send_with_tag(ctx, match, content)

    @commands.command(name="notable", aliases=["np"])
    async def notable_players(self, ctx: Context) -> None:
        """⭐ Show the notable players in the match: streamers, chatters, pro players and other known people.

        Everybody is welcome to be added as a notable player, just ask.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !np
           IrenesBot: AbyssalAurora as AncientApparition • Xas as Ringmaster • Maez as Spectre
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No player data yet."
        else:
            query = (
                "SELECT friend_id, nickname FROM dota_notable_players "
                "WHERE friend_id = ANY($1) AND nickname IS NOT NULL;"
            )
            rows = await self.bot.pool.fetch_as(NotablePlayersRow, query, [p.id for p in match.players])
            if not rows:
                content = "No notable players found"
            else:
                nickname_mapping = {row.friend_id: row.nickname for row in rows}
                response_parts = [
                    f"{nick} as {player.identifier}"
                    for player in match.players
                    if (nick := nickname_mapping.get(player.id)) is not None
                ]
                content = SEPARATOR.join(response_parts)
        await self.send_with_tag(ctx, match, content)

    async def player_or_streamer(self, ctx: Context, target: MatchPlayer | None) -> MatchPlayer:
        """Get the player a chatter named, or the streamer if they left the argument out."""
        return target or await self.get_match_player(ctx.broadcaster.id, None)

    @commands.command(aliases=["player"])
    async def profile(
        self, ctx: Context, *, player_slot_color_or_hero_name: Annotated[MatchPlayer, PlayerConverter] | None = None
    ) -> None:
        """🔗 Show a link to a player's stats profile, the streamer's by default.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour. The streamer if left out.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !profile ta
           IrenesBot: [Spectating] TemplarAssassin stratz.com/players/113609656
        """
        target = await self.player_or_streamer(ctx, player_slot_color_or_hero_name)
        match, player = target.match, target.player
        if player.id in ANONYMOUS_ACCOUNT_IDS:
            content = f"{player.identifier} has a hidden profile."
        else:
            content = f"{player.identifier} stratz.com/players/{player.id}"
        await self.send_with_tag(ctx, match, content)

    # --- LIVE GAME THAT REQUIRE REAL TIME STATS -----------------------------------------------------------------------

    async def get_real_time_stats(self, match: dota2bot.FriendLiveMatch) -> steam_web.RealTimeStats:
        """Get real time stats of the match from Steam Web API."""
        if match.lobby_type == LobbyType.NewPlayerMode:
            msg = "New Player Mode matches do not support real time stats."
            raise errors.RespondWithError(msg)
        if match.server_steam_id is None:
            msg = "No match data yet."
            raise errors.RespondWithError(msg)
        return await self.steam_web.get_real_time_stats(match.server_steam_id)

    @staticmethod
    def find_stats_player(
        stats: steam_web.RealTimeStats, player: dota2bot.FriendLiveMatchPlayer
    ) -> steam_web.RealTimeStatsPlayer:
        """Find the match player in the real time stats, by their hero: hidden profiles all share the same id."""
        api_player = next((p for p in stats.players if p.hero.id == player.hero.id), None)
        if api_player is None:
            msg = f"Somehow couldn't find the player {player.identifier} in the game."
            raise errors.SomethingWentWrongError(msg)
        return api_player

    @commands.command(aliases=["items", "kda"])
    async def stats(
        self, ctx: Context, *, player_slot_color_or_hero_name: Annotated[MatchPlayer, PlayerConverter] | None = None
    ) -> None:
        """📈 Show live stats and items of a player in the match (2 minutes delay), the streamer's by default.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour. The streamer if left out.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !stats ta
           IrenesBot: [Spectating] [2m delay] CHLOE • TemplarAssassin lvl 12 • NW 6.8k (gold 0.4k) • KDA 0/3/3 • CS
              104/12 • Mithril Hammer, Magic Wand, Power Treads, Orb of Blight, Falcon Blade
        """
        target = await self.player_or_streamer(ctx, player_slot_color_or_hero_name)
        match, player = target.match, target.player
        stats = await self.get_real_time_stats(match)
        api_player = self.find_stats_player(stats, player)

        item_ids = [item for item in api_player.items if item > 0]
        if not item_ids:
            items = "No items yet"
        else:
            items = ", ".join(Item.DISPLAY_NAMES.get(Item.try_value(item), "Unknown Item") for item in item_ids)

        content = SEPARATOR.join((
            api_player.name,
            f"{player.identifier} lvl {api_player.level}",
            f"NW {api_player.networth / 1000:.1f}k (gold {api_player.gold / 1000:.1f}k)",
            f"KDA {api_player.kills}/{api_player.deaths}/{api_player.assists}",
            f"CS {api_player.creep_score}/{api_player.denies}",
            items,
        ))
        await self.send_with_tag(ctx, match, content, delayed=True)

    @commands.command()
    async def gpm(
        self, ctx: Context, *, player_slot_color_or_hero_name: Annotated[MatchPlayer, PlayerConverter] | None = None
    ) -> None:
        """💰 Show a player's gold per minute (2 minutes delay), the streamer's by default.

        Steam only tells the net worth, so it's the net worth per minute: it leaves out the gold spent on consumables
        and buybacks and lost on deaths, which makes it a bit lower than the real GPM from the end screen.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour. The streamer if left out.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !gpm ta
           IrenesBot: [Spectating] [2m delay] TemplarAssassin ~612 GPM (net worth 12.3k at 20:07)
        """
        target = await self.player_or_streamer(ctx, player_slot_color_or_hero_name)
        match, player = target.match, target.player
        stats = await self.get_real_time_stats(match)
        if stats.game_time <= 0:
            await self.send_with_tag(ctx, match, "The game hasn't started yet: no GPM before the horn.", delayed=True)
            return
        api_player = self.find_stats_player(stats, player)
        gpm = round(api_player.networth / (stats.game_time / 60))
        content = (
            f"{player.identifier} ~{gpm} GPM "
            f"(net worth {api_player.networth / 1000:.1f}k at {fmt_game_time(stats.game_time)})"
        )
        await self.send_with_tag(ctx, match, content, delayed=True)

    @commands.command()
    async def lead(self, ctx: Context) -> None:
        """⚖️ Show which team has a gold lead and by how much, and what the lead was 5 minutes earlier.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !lead
           IrenesBot: [Spectating] [2m delay] Radiant 24 - Dire 17: Radiant is leading by 8.1k (5 min ago: Dire +1.2k)
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        stats = await self.get_real_time_stats(match)
        if stats.radiant_nw is None or stats.dire_nw is None:
            # e.g. event games: a single team of 4 players
            await self.send_with_tag(ctx, match, "There's no lead in a match without two teams.", delayed=True)
            return
        lead = stats.radiant_nw - stats.dire_nw
        if lead == 0:
            summary = "Net worth is even"  # is it even possible in Dota :D
        else:
            summary = f"{'Radiant' if lead > 0 else 'Dire'} is leading by {abs(lead) / 1000:.1f}k"
        content = f"Radiant {stats.radiant_score} - Dire {stats.dire_score}: {summary}"
        earlier = stats.gold_lead_at(stats.game_time - LEAD_LOOKBACK)
        if earlier is not None:
            content += f" ({LEAD_LOOKBACK // 60} min ago: {fmt_lead(earlier)})"
        await self.send_with_tag(ctx, match, content, delayed=True)

    @commands.command(name="d2pt")
    async def dota2protracker_hero_page(self, ctx: Context) -> None:
        """🛠️ Show the Dota 2 ProTracker page of the hero the streamer is playing.

        It knows the hero once the draft comes through the 2 minutes of spectator delay.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !d2pt
           IrenesBot: dota2protracker.com/hero/Templar%20Assassin
        """
        friend = await self.get_friend(ctx.broadcaster.id)
        match = friend.live_match
        player = None if match is None else next((p for p in match.players if p.id == friend.id), None)
        if player is not None and player.hero:
            response = url_parse.quote(f"dota2protracker.com/hero/{player.hero.display_name}")
        elif match is not None and match.tag == "spectating":
            response = "The streamer is spectating, not playing."
        else:
            response = "The streamer has not picked a hero yet (or it hasn't come through the 2 minutes delay)."
        await ctx.send(response)
