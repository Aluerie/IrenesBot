# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""MMR Bot.

The name is a homage to old-school famous @9kmmrbot which was a twitch bot for Dota 2 streamers
with various chat commands such as `!np`.

Nowadays, @dotabod is quite popular and feature rich, but I always liked simplicity of @9kmmrbot.
Its author (@Hambergo) is a cool guy too.
"""

from __future__ import annotations

import asyncio
import json
import operator
from collections import defaultdict
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING, Any, override
from urllib import parse as url_parse

from steam.ext.dota2 import Hero, Item, LobbyType, MatchOutcome
from twitchio.ext import commands

from config import env
from core import Component, Context
from shared import clock, errors, fmt, fuzzy
from shared.apis import local, steam_web
from shared.models import db_row
from utils import const, guards

if TYPE_CHECKING:
    import datetime as dt

    from core import Bot


__all__ = ("MMRBot",)


@db_row
class NotablePlayersRow:
    friend_id: int
    nickname: str
    """The column is nullable: the queries skip the players without one."""


# Steam gives these ids to players with hidden profiles, they can't identify a player.
ANONYMOUS_ACCOUNT_IDS = frozenset({0, 4294967295})

# /* cSpell:disable */
HERO_ALIASES: dict[Hero, list[str]] = {
    # HERO ALIASES.
    #
    # The list mainly for !profile/!items command so people can just write "!items CM"
    # and the bot will send Crystal Maiden's items.
    #
    # Official names (`Hero.display_name`) are added in `build_aliases`, so they aren't here and
    # heroes without nicknames aren't here at all. The list includes mostly
    # * abbreviations, i.e. "cm";
    # * persona names i.e. "wei";
    # * dota 1 names , i.e. "traxex"
    # * short forms, i.e. "cent": these are exact matches, so they win over other heroes' prefixes,
    #   i.e. "earth" is Earth Spirit, not Earthshaker;
    # * just nicknames, aliases or common names that people sometimes *actually* use for Dota 2 heroes ;
    #
    # It doesn't include aliases that people don't use
    # i.e. nobody calls techies as "Squee, Spleen & Spoon"
    #
    Hero.Abaddon: ["aba"],
    Hero.Alchemist: ["alch"],
    Hero.AncientApparition: ["aa", "apparition"],
    Hero.AntiMage: ["am", "wei", "magina"],
    Hero.ArcWarden: ["aw", "arc", "zett"],
    Hero.Batrider: ["bat"],
    Hero.Beastmaster: ["bm"],
    Hero.BexBogg: ["bex"],
    Hero.Bloodseeker: ["bs", "strygwyr", "seeker", "blood"],
    Hero.BountyHunter: ["bh", "gondar"],
    Hero.Brewmaster: ["brew"],
    Hero.Bristleback: ["bb", "bristle"],
    Hero.Broodmother: ["brood", "spider"],
    Hero.CentaurWarrunner: ["centaur", "cent"],
    Hero.ChaosKnight: ["ck", "chaos"],
    Hero.Clockwerk: ["clock"],
    Hero.CrystalMaiden: ["cm", "rylai"],
    Hero.DarkSeer: ["ds"],
    Hero.DarkWillow: ["dw", "mireska", "oversight"],
    Hero.Dawnbreaker: ["valora", "dawn"],
    Hero.DeathProphet: ["dp", "krobelus"],
    Hero.Disruptor: ["dis"],
    Hero.DragonKnight: ["dk", "davion"],
    Hero.DrowRanger: ["traxex", "drow"],
    Hero.EarthSpirit: ["es", "kaolin", "earth"],
    Hero.Earthshaker: ["es", "shaker"],
    Hero.ElderTitan: ["et"],
    Hero.EmberSpirit: ["xin", "ember", "es"],
    Hero.Enchantress: ["ench"],
    Hero.Enigma: ["nigma"],
    Hero.FacelessVoid: ["fv"],
    Hero.Grimstroke: ["grim"],
    Hero.Gyrocopter: ["gyro"],
    Hero.Hoodwink: ["hood", "hw"],
    Hero.Invoker: ["invo"],
    Hero.Io: ["wisp"],
    Hero.Jakiro: ["thd", "twin headed dragon"],
    Hero.Juggernaut: ["yurnero", "jugg"],
    Hero.KeeperOfTheLight: ["keeper", "ezalor", "kotl"],
    Hero.Kunkka: ["admiral"],
    Hero.LegionCommander: ["tresdin", "legion", "lc"],
    Hero.Leshrac: ["lesh"],
    Hero.Lifestealer: ["ls", "naix"],
    Hero.Lina: ["slayer"],
    Hero.Lion: ["demon witch"],
    Hero.LoneDruid: ["ld"],
    Hero.Luna: ["moon rider"],
    Hero.Magnus: ["mag"],
    Hero.Mirana: ["potm"],
    Hero.MonkeyKing: ["mk", "wukong"],
    Hero.Morphling: ["morph"],
    Hero.NagaSiren: ["naga"],
    Hero.NaturesProphet: ["np", "furion"],
    Hero.Necrophos: ["necro"],
    Hero.NightStalker: ["ns", "balanar"],
    Hero.NyxAssassin: ["nyx"],
    Hero.OgreMagi: ["ogre"],
    Hero.OutworldDestroyer: ["od"],
    Hero.Pangolier: ["ar", "pango"],
    Hero.PhantomAssassin: ["pa", "mortred"],
    Hero.PhantomLancer: ["pl"],
    Hero.PrimalBeast: ["pb"],
    Hero.Pudge: ["butcher"],
    Hero.QueenOfPain: ["qop", "akasha", "queen"],
    Hero.SandKing: ["sk"],
    Hero.ShadowDemon: ["sd"],
    Hero.ShadowFiend: ["sf", "nevermore"],
    Hero.ShadowShaman: ["ss", "rhasta", "shaman"],
    Hero.SkywrathMage: ["sky"],
    Hero.Snapfire: ["snap"],
    Hero.SpiritBreaker: ["sb", "bara"],
    Hero.StormSpirit: ["ss", "storm"],
    Hero.TemplarAssassin: ["ta", "lanaya"],
    Hero.Terrorblade: ["tb"],
    Hero.Tidehunter: ["th"],
    Hero.Timbersaw: ["timber"],
    Hero.TreantProtector: ["tree", "treant"],
    Hero.TrollWarlord: ["troll"],
    Hero.Underlord: ["pitlord"],
    Hero.Undying: ["dirge"],
    Hero.VengefulSpirit: ["vs", "venge"],
    Hero.Venomancer: ["veno"],
    Hero.VoidSpirit: ["void", "vs"],
    Hero.Windranger: ["wr", "lyralei"],
    Hero.WinterWyvern: ["ww"],
    Hero.WitchDoctor: ["wd"],
    Hero.WraithKing: ["wk"],
    Hero.Zeus: ["zuus"],
}
# /* cSpell:enable */


COLOR_ALIASES: dict[int, list[str]] = {
    0: ["blue"],
    1: ["teal"],
    2: ["purple"],
    3: ["yellow"],
    4: ["orange"],
    5: ["pink"],
    6: ["olive", "grey"],  # it was originally grey in WC3, but idk, it's easy to confuse with lightblue I feel like.
    7: ["lightblue", "white"],
    8: ["darkgreen", "green"],
    9: ["brown"],
}


def normalize_alias(text: str) -> str:
    """Lowercase and drop everything but letters and digits, so "Anti-Mage", "anti mage" and "antimage" are equal."""
    return "".join(char for char in text.lower() if char.isalnum())


@dataclass(frozen=True, slots=True)
class Alias:
    """A name chatters can use for a player in a match: a hero alias or a player color."""

    target: str | int
    """Hero name (i.e. "EarthSpirit") for a hero alias, player slot for a color."""
    name: str
    """Normalized alias, i.e. "earthspirit"."""
    words: tuple[str, ...]
    """Normalized words of the alias, i.e. ("earth", "spirit"), to match prefixes of any of them."""

    @classmethod
    def make(cls, target: str | int, alias: str) -> Alias:
        """Make an alias out of a human-written one, i.e. "earth spirit"."""
        words = tuple(word for word in map(normalize_alias, alias.split()) if word)
        return cls(target, "".join(words), words)


def build_aliases() -> list[Alias]:
    """Gather colors, hand-written hero aliases and official hero names (so new heroes work without any work)."""
    aliases = [Alias.make(slot, alias) for slot, color_aliases in COLOR_ALIASES.items() for alias in color_aliases]
    for hero in Hero:
        if hero is not Hero.NONE:
            hero_aliases = [hero.display_name, *HERO_ALIASES.get(hero, [])]
            aliases.extend(Alias.make(hero.name, alias) for alias in hero_aliases)
    return list(dict.fromkeys(aliases))  # drop duplicates, i.e. "anti-mage" and "antimage"


ALIASES = build_aliases()

FUZZY_CUTOFF = 75
"""Minimum `fuzzy.ratio` for a typo to count as a match, i.e. "puge" scores 89 against "pudge".
Words that resemble no alias, like a chatter's nickname "Xasthurize", score about 50-60."""


class MatchTier(IntEnum):
    """How an argument matches an alias: a better tier always wins, whatever the fuzzy ratio says."""

    FUZZY = 1
    """Close enough to the alias, i.e. "puge" for "pudge"."""
    PREFIX = 2
    """The argument starts the alias or any of its words, i.e. "beast" for "primal beast"."""
    EXACT = 3


def match_tier(query: str, alias: Alias) -> MatchTier | None:
    """Return how the normalized query matches the alias, if it does."""
    if query == alias.name:
        return MatchTier.EXACT
    if len(query) < 3:
        # too short to guess: "pa" should not mean "pango" or "pangolier"
        return None
    if alias.name.startswith(query) or any(word.startswith(query) for word in alias.words):
        return MatchTier.PREFIX
    if fuzzy.ratio(query, alias.name) >= FUZZY_CUTOFF:
        return MatchTier.FUZZY
    return None


def extract_player_slot(argument: str, hero_names: list[str]) -> int:
    """Convert command argument provided by user (twitch chatter) into a player index in the match.

    It supports
    * player slot as digits;
    * player colors;
    * hero aliases (official hero names, abbreviations and some common nicknames).

    Aliases match exactly, by prefix ("beast" for "primal beast") or with a typo ("puge" for "pudge"):
    the best of these tiers wins, then players in the match win over the heroes that aren't in it,
    so "es" or "spirit" picks whichever of those heroes is playing.

    Parameters
    ----------
    argument
        What the chatter has typed.
    hero_names
        Names of the heroes in the match, in the order of the player slots.

    Returns
    -------
    int
        Index of the matched player in `hero_names`.
    """
    if argument.isdecimal():
        # then the user typed only a number and our life is easy because it is a player slot
        # let's consider users normal: they start enumerating slots from 1 instead of 0.
        number = int(argument)
        if not 1 <= number <= len(hero_names):
            msg = f"Player slot should be a number from 1 to {len(hero_names)}: that many players are in the match."
            raise errors.RespondWithError(msg)
        return number - 1

    def slot_of(target: str | int) -> int | None:
        if isinstance(target, int):
            return target if target < len(hero_names) else None
        return hero_names.index(target) if target in hero_names else None

    query = normalize_alias(argument)
    candidates = [(tier, alias) for alias in ALIASES if (tier := match_tier(query, alias)) is not None]
    if not candidates:
        msg = 'Sorry, didn\'t understand your query. Try something like "PA / 7 / Phantom Assassin / Blue".'
        raise errors.RespondWithError(msg)

    def rank(candidate: tuple[MatchTier, Alias]) -> tuple[MatchTier, bool, int, bool]:
        tier, alias = candidate
        is_color = isinstance(alias.target, int)
        return tier, slot_of(alias.target) is not None, fuzzy.ratio(query, alias.name), is_color

    _, best = max(candidates, key=rank)
    slot = slot_of(best.target)
    if slot is not None:
        return slot

    if isinstance(best.target, int):
        msg = f"There is no {COLOR_ALIASES[best.target][0]} player in this match."
    else:
        msg = f"{Hero[best.target].display_name} is not in this match."
    raise errors.RespondWithError(msg)


def pick_player(match: local.FriendLiveMatch, argument: str) -> tuple[int, local.FriendLiveMatchPlayer]:
    """Find the match player the chatter is talking about.

    Returns
    -------
    tuple[int, FriendLiveMatchPlayer]
        Index of the player in the match and the player themselves.
    """
    player_slot = extract_player_slot(argument, [player.hero.name for player in match.players])
    return player_slot, match.players[player_slot]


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


SEPARATOR = " \N{BULLET} "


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


def _ago(n: int) -> str:
    """Format a number of matches back as text.

    Parameters
    ----------
    n
        How many matches ago, where ``1`` is the previous game.
    """
    return "last game" if n == 1 else f"{n} matches ago"


class MMRBot(Component):
    """MMR Bot."""

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.steam_web = steam_web.SteamWebAPIClient(session=bot.session, api_key=env.STEAM_API_KEY)
        self.local_api = local.LocalAPI(bot.session, env.LOCAL_API_KEY)

    # --- COMMON -------------------------------------------------------------------------------------------------------

    async def get_friend_id(self, broadcaster_id: str) -> int:
        """Get the friend id of the steam account the broadcaster has been seen last online on."""
        account = await self.local_api.get_streamer(broadcaster_id)
        return account.friend_id

    async def get_friend(self, broadcaster_id: str) -> local.Friend:
        """Find broadcaster's steam friend.

        Note that we only return their last-seen account.
        We assume the last-seen account is the one they want to use commands against.
        """
        friend_id = await self.get_friend_id(broadcaster_id)
        return await self.local_api.get_friend(friend_id)

    # --- LIVE GAME ----------------------------------------------------------------------------------------------------

    async def get_live_match(self, broadcaster_id: str) -> local.FriendLiveMatch:
        """Find broadcaster's active match."""
        streamer = await self.get_friend(broadcaster_id)
        live_match = streamer.live_match
        if live_match is None:
            msg = f"No Active Game Found \N{BULLET} Streamer's status: {streamer.status}"
            raise errors.RespondWithError(msg)
        if live_match.tag == "unsupported":
            raise errors.RespondWithError(live_match.message)
        if live_match.state == local.MatchState.GaveUp:
            msg = "I'm not able to fetch data for this match, sorry."
            raise errors.RespondWithError(msg)
        return live_match

    async def send_with_tag(
        self, ctx: Context, match: local.FriendLiveMatch, content: str, *, delayed: bool = False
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

    @commands.command()
    async def server_steam_id(self, ctx: Context) -> None:
        """Show server steam id for the match.

        Useful if I want to manually request `GetRealTimeStats`.
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        content = "No server data yet." if match.server_steam_id is None else str(match.server_steam_id)
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["matchid"])
    async def match_id(self, ctx: Context) -> None:
        """Show match ID for the current match."""
        match = await self.get_live_match(ctx.broadcaster.id)
        content = "No match data yet." if match.id is None else str(match.id)
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["gm"])
    async def game_medals(self, ctx: Context) -> None:
        """Fetch each player rank medals in the current game."""
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No player data yet"
        else:
            response_parts = [f"{player.identifier} {player.rank_display_name}" for player in match.players]
            prefix = f"[{avg_mmr} avg mmr] " if bool(avg_mmr := match.average_mmr) else ""
            content = prefix + " \N{BULLET} ".join(response_parts)
        await self.send_with_tag(ctx, match, content)

    @commands.command()
    async def ranked(self, ctx: Context) -> None:
        """Show whether the current game is ranked or not."""
        match = await self.get_live_match(ctx.broadcaster.id)
        if match.lobby_type is None or match.game_mode is None:
            content = "No lobby data yet."
        else:
            yes_no = "Yes" if match.lobby_type == LobbyType.Ranked else "No"
            content = f"{yes_no}, it's {match.lobby_type.display_name} ({match.game_mode.display_name})"
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["lifetime"])
    async def smurfs(self, ctx: Context) -> None:
        """Show amount of total games each player has on their accounts.

        Not really a "smurf detector", but it's quite good initial metric.
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No players data yet."
        else:
            response_parts = [
                f"{player.identifier} {'hidden' if player.id in ANONYMOUS_ACCOUNT_IDS else player.lifetime_games}"
                for player in sorted(match.players, key=operator.attrgetter("lifetime_games"))
            ]
            content = "Lifetime Games: " + " \N{BULLET} ".join(response_parts)
        await self.send_with_tag(ctx, match, content)

    @commands.command(name="notable", aliases=["np"])
    async def notable_players(self, ctx: Context) -> None:
        """List notable players for the current match."""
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
                content = " \N{BULLET} ".join(response_parts)
        await self.send_with_tag(ctx, match, content)

    @commands.command(aliases=["player"])
    async def profile(self, ctx: Context, *, player_slot_color_or_hero_name: str) -> None:
        """Get a link to player stats profile.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour.
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            content = "No player data yet."
        else:
            _, player = pick_player(match, player_slot_color_or_hero_name)
            if player.id in ANONYMOUS_ACCOUNT_IDS:
                content = f"{player.identifier} has a hidden profile."
            else:
                content = f"{player.identifier} stratz.com/players/{player.id}"
        await self.send_with_tag(ctx, match, content)

    # --- LIVE GAME THAT REQUIRE REAL TIME STATS -----------------------------------------------------------------------

    async def get_real_time_stats(self, match: local.FriendLiveMatch) -> steam_web.RealTimeStats:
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
        stats: steam_web.RealTimeStats, player: local.FriendLiveMatchPlayer
    ) -> steam_web.RealTimeStatsPlayer:
        """Find the match player in the real time stats, by their hero: hidden profiles all share the same id."""
        api_player = next((p for p in stats.players if p.hero.id == player.hero.id), None)
        if api_player is None:
            msg = f"Somehow couldn't find the player {player.identifier} in the game."
            raise errors.SomethingWentWrongError(msg)
        return api_player

    @commands.command(aliases=["items", "kda"])
    async def stats(self, ctx: Context, *, player_slot_color_or_hero_name: str) -> None:
        """Fetch items and some profile data about a certain player in the game.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour.
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            await ctx.send("No player data yet.")
            return

        _, player = pick_player(match, player_slot_color_or_hero_name)
        stats = await self.get_real_time_stats(match)
        api_player = self.find_stats_player(stats, player)

        item_ids = [item for item in api_player.items if item > 0]
        if not item_ids:
            items = "No items yet"
        else:
            items = ", ".join(Item.DISPLAY_NAMES.get(Item.try_value(item), "Unknown Item") for item in item_ids)

        content = " \N{BULLET} ".join((
            api_player.name,
            f"{player.identifier} lvl {api_player.level}",
            f"NW {api_player.networth / 1000:.1f}k (gold {api_player.gold / 1000:.1f}k)",
            f"KDA {api_player.kills}/{api_player.deaths}/{api_player.assists}",
            f"CS {api_player.creep_score}/{api_player.denies}",
            items,
        ))
        await self.send_with_tag(ctx, match, content, delayed=True)

    @stats.error
    @profile.error
    async def stats_error(self, payload: commands.CommandErrorPayload) -> None:
        """Error for !stats argument."""
        if isinstance(payload.exception, commands.MissingRequiredArgument):
            await payload.context.send(
                "You need to provide a hero name (i.e. VengefulSpirit , PA, Mireska, etc) or "
                "player slot (i.e. 9, DarkGreen )"
            )
        else:
            raise payload.exception

    @commands.command()
    async def gpm(self, ctx: Context, *, player_slot_color_or_hero_name: str | None = None) -> None:
        """Show a player's gold per minute, the streamer's by default.

        Steam only tells the net worth, so it's the net worth per minute: it leaves out the gold spent on consumables
        and buybacks and lost on deaths, which makes it a bit lower than the real GPM from the end screen.

        Parameters
        ----------
        player_slot_color_or_hero_name
            A hero name, hero alias, player slot or colour. The streamer's hero if left out.
        """
        match = await self.get_live_match(ctx.broadcaster.id)
        if not match.players:
            await ctx.send("No player data yet.")
            return

        if player_slot_color_or_hero_name is None:
            friend_id = await self.get_friend_id(ctx.broadcaster.id)
            player = next((p for p in match.players if p.id == friend_id), None)
            if player is None:
                msg = 'The streamer is spectating: say whose GPM, i.e. "!gpm PA".'
                raise errors.RespondWithError(msg)
        else:
            _, player = pick_player(match, player_slot_color_or_hero_name)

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
        """Show which team has a gold lead and by how much, and what the lead was 5 minutes earlier."""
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

    # --- LAST GAME(-S) ------------------------------------------------------------------------------------------------

    @commands.command(name="played", aliases=["last_game", "lg", "lm", "lgs"])
    async def played_with(self, ctx: Context) -> None:
        """List recurring players from the last gaming session present in the current match."""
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

        played_with = await self.local_api.get_played_with(ctx.broadcaster.id, match.id)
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
        """Show summary stats for the previous match.

        Parameters
        ----------
        index
            How far to look back: 0 is the latest match, 1 is the one before it, and so on.
        """
        if not 0 <= index < 20:
            msg = "'index' argument should be an integer and 0 <= index < 20"
            raise errors.RespondWithError(msg)

        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        match = await self.local_api.get_previous_match(friend_id, index=index)

        minimal = await self.local_api.get_minimal_match(match.id)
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

    # --- NOTABLE PEOPLE MANAGEMENT ------------------------------------------------------------------------------------

    @guards.is_production()
    @commands.group(name="npm", aliases=["np-dev"], invoke_fallback=True)
    async def npm_group(self, ctx: Context) -> None:
        """Group command for trusted people to manage the list of notable players in the database."""
        message = (
            '"!npm" is a group command: use it together with its subcommands (add, help, remove, find), '
            'i.e. "!npm add 123 Arteezy"'
        )
        await ctx.send(message)

    @is_allowed_to_add_notable()
    @npm_group.command(name="add", aliases=["edit", "rename"])
    async def npm_add(self, ctx: Context, friend_id: int, *, name: str) -> None:
        """Add a notable player to the database.

        As aliases show - this command is identical to ``!npm rename``.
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
        await ctx.send(f"Added/edited a notable player <friend_id={steam_user.id}, name={name}>")

    @is_allowed_to_add_notable()
    @npm_group.command(name="help")
    async def npm_help(self, ctx: Context) -> None:
        """Show small help for ``!npm`` commands."""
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
        """Remove a notable player from the database."""
        query = """
            DELETE FROM dota_notable_players
            WHERE friend_id = $1
            RETURNING nickname;
        """
        name: str | None = await self.bot.pool.fetchval(query, friend_id)
        if name is None:
            await ctx.send("This is not a notable player.")
            return
        await ctx.send(f"Removed player <friend_id={friend_id}, name={name}> from notable players.")

    @is_allowed_to_add_notable()
    @npm_group.command(name="find")
    async def npm_find(self, ctx: Context, *, name: str) -> None:
        """Find a notable player from the database."""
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
        response = f'3 most similar entries "{name}": ' + " \N{BULLET} ".join(
            f"{row['nickname']} id={row['friend_id']}" for row in rows
        )
        await ctx.send(response)

    # --- PROFILE ------------------------------------------------------------------------------------------------------

    @commands.command(aliases=["rank", "medal"])
    async def mmr(self, ctx: Context) -> None:
        """Show streamer's mmr on the current account."""
        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        profile_card = await self.local_api.get_profile_card(friend_id)
        await ctx.send(profile_card.rank_display_name)

    @commands.command(aliases=["stratz", "opendota"])
    async def dotabuff(self, ctx: Context) -> None:
        """Show stats service profile link for the streamer, i.e. dotabuff / stratz / opendota."""
        friend_id = await self.get_friend_id(ctx.broadcaster.id)
        invoked = (ctx.invoked_with or "stratz").lower()
        await ctx.send(content=f"{invoked}.com/players/{friend_id}")

    @commands.command(aliases=["lastseen"])
    async def status(self, ctx: Context) -> None:
        """Show the steam account the bot has seen you last online on.

        This account is considered to be queried against for the bot's commands.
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
        """Show who is in the streamer's party. Notable players get their nicknames."""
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
        await ctx.send(" \N{BULLET} ".join(party_members))

    # --- WIN / LOSS ---------------------------------------------------------------------------------------------------

    @staticmethod
    def offline_prefix(matches: list[local.SessionMatch], stream_started_at: dt.datetime | None) -> str:
        """Prefix for a response about the whole gaming session, while the streamer is offline: "[Offline, 2h ago] "."""
        if stream_started_at is not None or not matches:
            return ""
        # the matches are ordered newest first, so matches[-1] is the first match of the session
        ago = clock.human_timedelta(clock.utcnow() - matches[-1].start_dt, mode="short")
        return f"[Offline, {ago} ago] "

    async def score_response_helper(self, broadcaster_id: str, stream_started_at: dt.datetime | None = None) -> str:
        """Get !wl commands response."""
        matches = await self.local_api.get_session_matches(broadcaster_id, since=stream_started_at)
        if not matches:
            return "0 W - 0 L"

        # friend_id -> category -> score
        scores: defaultdict[int, defaultdict[local.Category, Score]] = defaultdict(lambda: defaultdict(Score))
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
        users = await asyncio.gather(*(self.local_api.get_steam_user(friend_id) for friend_id in summaries))
        response = " \N{LARGE PURPLE CIRCLE} ".join(
            f"{user.name}: {summary}" for user, summary in zip(users, summaries.values(), strict=True)
        )

        return self.offline_prefix(matches, stream_started_at) + response

    @commands.group(aliases=["wl", "winloss"], invoke_fallback=True)
    async def score(self, ctx: Context) -> None:
        """Show streamer's Win - Loss score ratio during the stream."""
        streamer = self.bot.get_streamer(ctx.broadcaster.id)
        response = await self.score_response_helper(
            ctx.broadcaster.id, streamer.started_dt if streamer.online else None
        )
        await ctx.send(content=response)

    @score.command()
    async def offline(self, ctx: Context) -> None:
        """Show streamer's Win - Loss score ratio during their last gaming session.

        Unlike !wl without any argument - this command counts games that were played off stream.
        Note that for both commands a "gaming session" is considered to be broken if there was a 6 hours break between
        their Dota 2 matches.
        """
        response = await self.score_response_helper(ctx.broadcaster.id)
        await ctx.send(content=response)

    @commands.command()
    async def today(self, ctx: Context) -> None:
        """Show the heroes the streamer has played during the stream, with the score on each of them.

        Offline, it shows the last gaming session instead, like ``!wl offline``.
        """
        streamer = self.bot.get_streamer(ctx.broadcaster.id)
        stream_started_at = streamer.started_dt if streamer.online else None
        matches = await self.local_api.get_session_matches(ctx.broadcaster.id, since=stream_started_at)
        if not matches:
            await ctx.send("No games played yet.")
            return

        # oldest first, so the heroes come in the order they were played
        by_hero: defaultdict[Hero, Score] = defaultdict(Score)
        for match in reversed(matches):
            by_hero[match.hero].record(outcome=match.outcome, player_slot=match.player_slot, abandon=match.abandon)
        response = SEPARATOR.join(f"{hero.display_name} {score}" for hero, score in by_hero.items())
        await ctx.chunk_send(self.offline_prefix(matches, stream_started_at) + response)

    # --- MISC ---------------------------------------------------------------------------------------------------------

    @commands.command(name="d2pt")
    async def dota2protracker_hero_page(self, ctx: Context) -> None:
        """Show Dota 2 Pro Tracker page for the currently played hero."""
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

    @commands.is_owner()
    @commands.command(name="raw_rp")
    async def send_raw_rich_presence(self, ctx: Context) -> None:
        """Send current rich presence state to @irene for debugging reasons."""
        friend = await self.get_friend(ctx.broadcaster.id)
        to_send = fmt.codeblock(json.dumps(friend.raw_rich_presence, indent=2), "json")
        await self.bot.spam_webhook.send(content=to_send)
        await ctx.send(content="Done")

    @commands.is_broadcaster()
    @commands.command(name="steam-invite")
    async def steam_invite(self, ctx: Context, friend_id: int) -> None:
        """Link your Steam account to the channel.

        Then send the bot a friend request from that account within an hour, or before: the order doesn't matter.
        If you're Steam friends already, send the bot any Steam chat message instead.

        Parameters
        ----------
        friend_id
            Your steam account friend id.
            Please send it in steam_32ID format (e.g. for my bot it's 1807243552).
            steam_64ID format (e.g. 76561199767509280) should also work.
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


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(MMRBot(bot))
