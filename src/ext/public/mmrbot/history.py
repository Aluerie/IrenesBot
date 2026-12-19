# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Commands about the streamer's past matches: the win-loss score, today's heroes, the previous match."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from steam.ext.dota2 import Hero, MatchOutcome
from twitchio.ext import commands

from shared import clock, errors

from .base import SEPARATOR, MMRBotBase

if TYPE_CHECKING:
    import datetime as dt

    from core import Context
    from shared.apis import dota2bot

__all__ = ("History",)


@dataclass
class Score:
    """Win-loss record for one category of matches."""

    wins: int = 0
    losses: int = 0
    abandons: int = 0
    pending: int = 0

    @override
    def __str__(self) -> str:
        wl = f"{self.wins} W - {self.losses} L"
        if self.abandons:
            wl += f", Abandons: {self.abandons}"
        if self.pending:
            wl += f", Pending: {self.pending}"
        return wl

    def record(self, outcome: int | None, *, player_slot: int, abandon: bool | None) -> None:
        """Add a single match to the score.

        Parameters
        ----------
        outcome
            Match outcome, ``None`` if it is not known yet.
        player_slot
            The player's slot, where slots below 5 belong to Radiant.
        abandon
            Whether the player abandoned the match.
        """
        if bool(abandon):
            self.abandons += 1
        elif outcome is None:
            self.pending += 1
        elif outcome in {MatchOutcome.RadiantVictory, MatchOutcome.DireVictory}:
            is_radiant = player_slot < 5
            if (outcome == MatchOutcome.RadiantVictory) == is_radiant:
                self.wins += 1
            else:
                self.losses += 1


def _ago(n: int) -> str:
    """Format a number of matches back as text.

    Parameters
    ----------
    n
        How many matches ago, where ``1`` is the previous game.
    """
    return "last game" if n == 1 else f"{n} matches ago"


class History(MMRBotBase):
    """Commands about the streamer's past matches."""

    # --- LAST GAME(-S) ------------------------------------------------------------------------------------------------

    @commands.command(name="played", aliases=["last_game", "lg", "lm", "lgs"])
    async def played_with(self, ctx: Context) -> None:
        """🧑‍🤝‍🧑 Show the players in the current match whom the streamer has played with in recent matches.

        Only for the matches the streamer plays, not the ones they spectate.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !played
           IrenesBot: Pugna played as CrystalMaiden last game • Lycan played as QueenOfPain 3 matches ago
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            await ctx.send("No player data yet.")
            return

        if match.tag != "playing":
            await ctx.send("This command only works for the matches the streamer is playing in, not spectating.")
            return

        if match.id is None:
            await ctx.send("No match data yet.")
            return

        played_with = await self.dota2bot_api.get_played_with(ctx.broadcaster.id, match.id)
        previous = {entry.friend_id: entry for entry in played_with}

        response_parts = [
            f"{player.identifier} played as {prev.hero.display_name} {_ago(prev.matches_ago)}"
            for player in match.players
            if (prev := previous.get(player.id))
        ]
        content = (
            SEPARATOR.join(response_parts)
            if response_parts
            else "No players from the last game(-s) present in the match"
        )
        await ctx.chunk_send(content)

    @commands.command(aliases=["pm"])
    async def previous_match(self, ctx: Context, index: int = 0) -> None:
        """⏮️ Show a short summary of the streamer's previous match.

        Parameters
        ----------
        index
            How far to look back: 0 is the latest match, 1 is the one before it, and so on.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !pm
           IrenesBot: Previous Match - Ranked: Win as DrowRanger 21/5/21 • ended 1d14h ago •
              stratz.com/matches/8648472385
        """
        if not 0 <= index < 20:
            msg = "'index' argument should be an integer and 0 <= index < 20"
            raise errors.RespondWithError(msg)

        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        match = await self.dota2bot_api.get_previous_match(friend_id, index=index)

        minimal = await self.dota2bot_api.get_minimal_match(match.id)
        player = next((p for p in minimal.players if p.hero.id == match.hero.id), None)
        if player is None:
            msg = "Somehow can't find streamer's account in their previous match uuh weird"
            raise errors.SomethingWentWrongError(msg)

        response = (
            f"Previous Match - {match.category.name}: {'Win' if match.win else 'Loss'} as "
            f"{player.hero.name} {player.kills}/{player.deaths}/{player.assists} "
            f"\N{BULLET} ended {clock.human_datetime_diff(match.end_dt, mode='short')} ago "
            f"\N{BULLET} stratz.com/matches/{match.id}"
        )
        await ctx.send(response)

    # --- WIN / LOSS ---------------------------------------------------------------------------------------------------

    @staticmethod
    def offline_prefix(matches: list[dota2bot.SessionMatch], stream_started_at: dt.datetime | None) -> str:
        """Prefix for a response about the whole gaming session, while the streamer is offline: "[Offline, 2h ago] "."""
        if stream_started_at is not None or not matches:
            return ""
        # the matches are ordered newest first, so matches[-1] is the first match of the session
        ago = clock.human_timedelta(clock.utcnow() - matches[-1].start_dt, mode="short")
        return f"[Offline, {ago} ago] "

    async def score_response_helper(self, broadcaster_id: str, stream_started_at: dt.datetime | None = None) -> str:
        """Get !wl commands response."""
        matches = await self.dota2bot_api.get_session_matches(broadcaster_id, since=stream_started_at)
        if not matches:
            return "0 W - 0 L"

        # friend_id -> category -> score
        scores: defaultdict[int, defaultdict[dota2bot.Category, Score]] = defaultdict(lambda: defaultdict(Score))
        for match in matches:
            scores[match.friend_id][match.category].record(
                outcome=match.outcome,
                player_slot=match.player_slot,
                abandon=match.abandon,
            )

        summaries = {
            friend_id: SEPARATOR.join(f"{category.name} {score}" for category, score in by_category.items())
            for friend_id, by_category in scores.items()
        }
        users = await asyncio.gather(*(self.dota2bot_api.get_steam_user(friend_id) for friend_id in summaries))
        response = " \N{LARGE PURPLE CIRCLE} ".join(
            f"{user.name}: {summary}" for user, summary in zip(users, summaries.values(), strict=True)
        )

        return self.offline_prefix(matches, stream_started_at) + response

    @commands.group(aliases=["wl", "winloss"], invoke_fallback=True)
    async def score(self, ctx: Context) -> None:
        """✅ Show the streamer's win-loss score during the stream.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !wl
           IrenesBot: IreneStreamer: Turbo 3 W - 2 L • Unranked 1 W - 1 L
        """
        streamer = self.bot.get_streamer(ctx.broadcaster.id)
        response = await self.score_response_helper(
            ctx.broadcaster.id, streamer.started_dt if streamer.online else None
        )
        await ctx.send(content=response)

    @score.command()
    async def offline(self, ctx: Context) -> None:
        """🌙 Show the streamer's win-loss score for their last gaming session, off-stream matches included.

        A gaming session ends when there's a 6 hour break between matches.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !wl offline
           IrenesBot: [Offline, 2h ago] IreneStreamer: Ranked 4 W - 1 L • Turbo 3 W - 2 L
        """
        response = await self.score_response_helper(ctx.broadcaster.id)
        await ctx.send(content=response)

    @commands.command()
    async def today(self, ctx: Context) -> None:
        """📅 Show the heroes the streamer has played during the stream, with the score on each of them.

        Offline, it shows the last gaming session instead, like ``!wl offline``.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !today
           IrenesBot: Pudge 2 W - 1 L • Lina 1 W - 0 L • Invoker 0 W - 0 L, Pending: 1
        """
        streamer = self.bot.get_streamer(ctx.broadcaster.id)
        stream_started_at = streamer.started_dt if streamer.online else None
        matches = await self.dota2bot_api.get_session_matches(ctx.broadcaster.id, since=stream_started_at)
        if not matches:
            await ctx.send("No games played yet.")
            return

        # oldest first, so the heroes come in the order they were played
        by_hero: defaultdict[Hero, Score] = defaultdict(Score)
        for match in reversed(matches):
            by_hero[match.hero].record(outcome=match.outcome, player_slot=match.player_slot, abandon=match.abandon)
        response = SEPARATOR.join(f"{hero.display_name} {score}" for hero, score in by_hero.items())
        await ctx.chunk_send(self.offline_prefix(matches, stream_started_at) + response)
