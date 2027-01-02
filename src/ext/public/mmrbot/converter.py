# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Turn what a chatter typed ("pa", "7", "blue", "puge") into a player of the streamer's live match."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast, override

from rapidfuzz import fuzz
from steam.ext.dota2 import Hero
from twitchio.ext import commands

from shared import errors

if TYPE_CHECKING:
    from collections.abc import Sequence

    from core import Context
    from shared.apis import dota2bot

    from .base import MMRBotBase

__all__ = (
    "MatchPlayer",
    "PlayerConverter",
    "extract_player_slot",
)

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
    """A name chatters can use for a player in a match: a hero alias or a player color.

    Exactly one of `hero` and `color` is set.
    """

    name: str
    """Normalized alias, i.e. "earthspirit"."""
    words: tuple[str, ...]
    """Normalized words of the alias, i.e. ("earth", "spirit"), to match prefixes of any of them."""
    hero: Hero | None = None
    color: int | None = None
    """Player slot the color belongs to."""

    @classmethod
    def make(cls, text: str, *, hero: Hero | None = None, color: int | None = None) -> Alias:
        """Make an alias out of a human-written one, i.e. "earth spirit"."""
        words = tuple(word for word in map(normalize_alias, text.split()) if word)
        return cls("".join(words), words, hero, color)

    def slot_in(self, heroes: Sequence[Hero]) -> int | None:
        """Find the player slot this alias points to in a match with these heroes, if it's there."""
        if self.hero is not None:
            return heroes.index(self.hero) if self.hero in heroes else None
        slot = cast("int", self.color)
        return slot if slot < len(heroes) else None

    def not_in_match_message(self) -> str:
        """Tell the chatter the player they asked for isn't in the match."""
        if self.hero is not None:
            return f"{self.hero.display_name} is not in this match."
        return f"There is no {COLOR_ALIASES[cast('int', self.color)][0]} player in this match."


def build_aliases() -> list[Alias]:
    """Gather colors, hand-written hero aliases and official hero names (so new heroes work without any work)."""
    aliases = [Alias.make(text, color=slot) for slot, texts in COLOR_ALIASES.items() for text in texts]
    for hero in Hero:
        if hero is not Hero.NONE:
            texts = [hero.display_name, *HERO_ALIASES.get(hero, [])]
            aliases.extend(Alias.make(text, hero=hero) for text in texts)
    return list(dict.fromkeys(aliases))  # drop duplicates, i.e. "Axe" the official name and "axe" the alias


ALIASES = build_aliases()

ALIASES_BY_NAME: defaultdict[str, list[Alias]] = defaultdict(list)
"""Aliases by their normalized name: several heroes can share one, i.e. "vs" for Vengeful Spirit and Void Spirit."""
for _alias in ALIASES:
    ALIASES_BY_NAME[_alias.name].append(_alias)

MIN_GUESS_LENGTH = 3
"""Shorter queries must match an alias exactly: "pa" should not mean "pango" or "pangolier"."""

FUZZY_CUTOFF = 75
"""Minimum `fuzz.ratio` for a typo to count as a match, i.e. "puge" scores 89 against "pudge".
Words that resemble no alias, like a chatter's nickname "Xasthurize", score about 50-60."""


def closest_aliases(query: str) -> list[Alias]:
    """Find the aliases a normalized query means, the closest first.

    Only the best way of matching counts: exact matches, else the aliases that start with the query
    (or have a word that does, i.e. "beast" for "primal beast"), else the ones it's a typo of.
    A better way always wins, whatever the fuzzy ratio says:
    "earth" is Earth Spirit's alias, not a prefix of Earthshaker.
    """
    if query in ALIASES_BY_NAME:
        matches = ALIASES_BY_NAME[query]
    elif len(query) < MIN_GUESS_LENGTH:
        return []
    else:
        matches = [alias for alias in ALIASES if any(word.startswith(query) for word in (alias.name, *alias.words))]
        if not matches:
            matches = [alias for alias in ALIASES if fuzz.ratio(query, alias.name) >= FUZZY_CUTOFF]
    # colors go first on a tie: there are only a few of them and they're never typos
    return sorted(matches, key=lambda alias: (-fuzz.ratio(query, alias.name), alias.hero is not None))


def extract_player_slot(argument: str, heroes: Sequence[Hero]) -> int:
    """Convert command argument provided by user (twitch chatter) into a player index in the match.

    It supports
    * player slot as digits, counting from 1;
    * player colors;
    * hero aliases (official hero names, abbreviations and some common nicknames), see `closest_aliases`.

    Among the closest aliases the players in the match win, so "es" or "spirit" picks whichever of those heroes plays.

    Parameters
    ----------
    argument
        What the chatter has typed.
    heroes
        The heroes in the match, in the order of the player slots.

    Returns
    -------
    int
        Index of the matched player in `heroes`.
    """
    if argument.isdecimal():
        number = int(argument)
        if not 1 <= number <= len(heroes):
            msg = f"Player slot should be a number from 1 to {len(heroes)}: that many players are in the match."
            raise errors.RespondWithError(msg)
        return number - 1

    aliases = closest_aliases(normalize_alias(argument))
    if not aliases:
        msg = 'Sorry, didn\'t understand your query. Try something like "PA / 7 / Phantom Assassin / Blue".'
        raise errors.RespondWithError(msg)
    for alias in aliases:
        if (slot := alias.slot_in(heroes)) is not None:
            return slot
    raise errors.RespondWithError(aliases[0].not_in_match_message())


@dataclass(frozen=True, slots=True)
class MatchPlayer:
    """A player of the streamer's live match, together with the match."""

    match: dota2bot.FriendLiveMatch
    slot: int
    player: dota2bot.FriendLiveMatchPlayer


class PlayerConverter(commands.Converter[MatchPlayer]):
    """Find the player of the streamer's live match a chatter means: "!stats pa", "!stats 7", "!stats blue".

    twitchio doesn't run converters for a left-out optional argument: commands get the streamer with
    `MMRBotBase.get_match_player` then.
    """

    @override
    async def convert(self, ctx: Context, argument: str) -> MatchPlayer:  # ty: ignore[incompatible-method-override]
        mmrbot = cast("MMRBotBase", ctx.component)
        return await mmrbot.get_match_player(ctx.broadcaster.id, argument)
