# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Lookups on the internet: translations, dictionaries, Wikipedia, weather, speedruns."""

from __future__ import annotations

import datetime as dt
import random
import re
import urllib.parse
import zoneinfo
from typing import TYPE_CHECKING, Any, Final, override

import aiohttp
from twitchio.ext import commands

from core import Component
from shared import clock, errors, fmt, translate
from utils import const, docs, web
from utils.web import USER_AGENT

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Lookup",)

DICTIONARY_URL: Final = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
MAX_DEFINITIONS: Final = 3

URBAN_URL: Final = "https://api.urbandictionary.com/v0/define"
URBAN_RANDOM_URL: Final = "https://api.urbandictionary.com/v0/random"
URBAN_LINK: Final = re.compile(r"[\[\]]")
"""Urban Dictionary marks links to other definitions with brackets: "[epic] word"."""
WIKI_URL: Final = "https://en.wikipedia.org/w/api.php"
SPEEDRUN_URL: Final = "https://www.speedrun.com/api/v1"
SPEEDRUN_GAMES_TTL: Final = dt.timedelta(days=1)
"""How long to remember speedrun.com game searches and category lists."""
SPEEDRUN_RUNS_TTL: Final = dt.timedelta(hours=1)
"""How long to remember speedrun.com leaderboards and personal bests."""
MAX_SPEEDRUN_CACHE: Final = 1000
GEOCODING_URL: Final = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL: Final = "https://api.open-meteo.com/v1/forecast"
WEATHER_CODES: Final[dict[int, tuple[str, str]]] = {
    0: ("☀️", "clear sky"),
    1: ("🌤️", "mainly clear"),
    2: ("⛅", "partly cloudy"),
    3: ("☁️", "overcast"),
    45: ("🌫️", "fog"),
    48: ("🌫️", "freezing fog"),
    51: ("🌦️", "light drizzle"),
    53: ("🌦️", "drizzle"),
    55: ("🌦️", "heavy drizzle"),
    56: ("🌧️", "freezing drizzle"),
    57: ("🌧️", "heavy freezing drizzle"),
    61: ("🌧️", "light rain"),
    63: ("🌧️", "rain"),
    65: ("🌧️", "heavy rain"),
    66: ("🌧️", "freezing rain"),
    67: ("🌧️", "heavy freezing rain"),
    71: ("🌨️", "light snow"),
    73: ("🌨️", "snow"),
    75: ("❄️", "heavy snow"),
    77: ("🌨️", "snow grains"),
    80: ("🌦️", "light rain showers"),
    81: ("🌦️", "rain showers"),
    82: ("⛈️", "violent rain showers"),
    85: ("🌨️", "snow showers"),
    86: ("❄️", "heavy snow showers"),
    95: ("⛈️", "thunderstorm"),
    96: ("⛈️", "thunderstorm with hail"),
    99: ("⛈️", "thunderstorm with heavy hail"),
}
"""WMO weather codes that Open-Meteo uses, with an emoji and a description."""


class LanguageConverter(commands.Converter[str]):
    """Convert a language code or English language name, e.g. ``fr`` or ``French``, to a language code."""

    @override
    async def convert(self, ctx: Context, arg: str) -> str:  # ty: ignore[invalid-method-override]
        """Convert ``arg`` to a language code supported by Google Translate."""
        language = arg.strip().lower()
        if language in translate.LANGUAGES:
            return language
        for code, name in translate.LANGUAGES.items():
            if name.lower() == language:
                return code
        msg = f'Unknown language "{arg}". Look it up with "!languages {arg}" or see the list with "!languages link".'
        raise errors.BadUserInputError(msg)


class SourceLanguageConverter(LanguageConverter):
    """Convert a language code, English language name or ``auto`` (autodetect) to a source language code."""

    @override
    async def convert(self, ctx: Context, arg: str) -> str:
        """Convert ``arg`` to a language code supported by Google Translate, or ``auto``."""
        if arg.strip().lower() == "auto":
            return "auto"
        return await super().convert(ctx, arg)


class TranslateFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Flags for ``!translate``."""

    text: str = commands.flag(positional=True, default="")
    to: str = commands.flag(aliases=["t"], converter=LanguageConverter, default="en")
    from_: str = commands.flag(name="from", aliases=["f"], converter=SourceLanguageConverter, default="auto")


class SpeedrunFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Flags for ``!speedrun``."""

    game: str = commands.flag(positional=True)
    category: str = commands.flag(aliases=["c"], default="")
    runner: str = commands.flag(aliases=["r"], default="")


class UrbanFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Flags for ``!urban``."""

    term: str = commands.flag(positional=True, default="")
    number: int = commands.flag(aliases=["n"], default=1)
    random: bool = commands.flag(aliases=["r"], default=False)


def fahrenheit(celsius: float) -> float:
    """Convert a temperature from Celsius to Fahrenheit."""
    return celsius * 9 / 5 + 32


def pick_place(places: list[dict[str, Any]], region: str = "") -> dict[str, Any] | None:
    """Pick the first geocoding result, or the first in ``region``: a country, a country code or a region."""
    wanted = region.strip().lower()
    for place in places:
        if not wanted or wanted in {str(place.get(key, "")).lower() for key in ("country", "country_code", "admin1")}:
            return place
    return None


def sort_by_votes(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort Urban Dictionary definitions from the most to the least upvoted (upvotes minus downvotes)."""
    return sorted(entries, key=lambda entry: entry.get("thumbs_up", 0) - entry.get("thumbs_down", 0), reverse=True)


def strip_urban_links(text: str) -> str:
    """Remove Urban Dictionary's link brackets and squash whitespace: "[epic]  word" becomes "epic word"."""
    return " ".join(URBAN_LINK.sub("", text).split())


def squash(text: str) -> str:
    """Lowercase ``text`` and keep only letters and digits, so "Any%" and "any" compare equal."""
    return "".join(char for char in text.lower() if char.isalnum())


def format_run_time(seconds: float) -> str:
    """Format a speedrun time like speedrun.com does in short: "1:02:03.450", "24:44.083", "59.900"."""
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    text = f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}" if minutes else f"{secs}"
    return text + (f".{milliseconds:03}" if milliseconds else "")


def pick_game(games: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """Pick the game named exactly ``name`` or with that abbreviation from a speedrun.com search, else the first."""
    wanted = squash(name)
    return next(
        (game for game in games if wanted in {squash(game["names"]["international"]), game["abbreviation"]}),
        games[0],
    )


def subcategory_variables(category: dict[str, Any]) -> list[dict[str, Any]]:
    """Get the variables that split a full-game category into subcategories, e.g. the platform: N64, VC, EMU."""
    return [
        variable
        for variable in category.get("variables", {}).get("data", [])
        if variable.get("is-subcategory")
        and variable.get("scope", {}).get("type") in {"global", "full-game"}
        and variable["values"]["values"]
    ]


def default_subcategories(category: dict[str, Any]) -> dict[str, str]:
    """Get the subcategory that speedrun.com shows first for a category: a mapping of variable id to value id."""
    return {
        variable["id"]: variable["values"].get("default") or next(iter(variable["values"]["values"]))
        for variable in subcategory_variables(category)
    }


def subcategory_labels(category: dict[str, Any], values: dict[str, str]) -> list[str]:
    """Get the names of the subcategory values in ``values``, a mapping of variable id to value id."""
    return [
        variable["values"]["values"][values[variable["id"]]]["label"]
        for variable in subcategory_variables(category)
        if values.get(variable["id"]) in variable["values"]["values"]
    ]


def match_subcategories(category: dict[str, Any], words: list[str]) -> dict[str, str] | None:
    """Find the category's subcategory values named by ``words``, e.g. ``["emu"]``.

    Returns a mapping of variable id to value id, or ``None`` if some words don't name a subcategory value.
    """
    variables = subcategory_variables(category)
    named: dict[str, str] = {}
    start = 0
    while start < len(words):
        for end in range(len(words), start, -1):
            wanted = squash(" ".join(words[start:end]))
            found = next(
                (
                    (variable["id"], value_id)
                    for variable in variables
                    for value_id, value in variable["values"]["values"].items()
                    if squash(value["label"]) == wanted
                ),
                None,
            )
            if found:
                named[found[0]] = found[1]
                start = end
                break
        else:
            return None
    return named


def match_category(categories: list[dict[str, Any]], text: str) -> tuple[dict[str, Any], dict[str, str]] | None:
    """Find the full-game category that ``text`` starts with, and the subcategory values named by the rest of it.

    Empty ``text`` means the game's main category. Exact names win over names that only start with the words.
    Returns the category and a mapping of the named subcategories' variable ids to value ids.
    """
    full_game = [category for category in categories if category.get("type") == "per-game"]
    if not full_game:
        return None
    words = text.split()
    if not words:
        return next((category for category in full_game if not category.get("miscellaneous")), full_game[0]), {}
    for exact in (True, False):
        for end in range(len(words), 0, -1):
            wanted = squash(" ".join(words[:end]))
            for category in full_game:
                name = squash(category["name"])
                if (name == wanted if exact else name.startswith(wanted)) and (
                    named := match_subcategories(category, words[end:])
                ) is not None:
                    return category, named
    return None


class Lookup(Component):
    """Lookups on the internet: translations, dictionaries, Wikipedia, weather, speedruns."""

    def __init__(self, bot: Bot) -> None:
        super().__init__(bot)
        self.speedrun_cache: dict[str, tuple[dt.datetime, Any]] = {}
        self.speedrun_blocked_until: dt.datetime = clock.utcnow()

    async def get_json(
        self, url: str, *, api: str, params: dict[str, str] | None = None, not_found: str | None = None
    ) -> Any:
        """Get JSON from a web API: when it's down or rate-limits the bot, chatters get "try again later"."""
        return await web.get_json(self.bot.session, url, api=api, params=params, not_found=not_found)

    async def get_speedrun(
        self, path: str, params: dict[str, str] | None = None, *, ttl: dt.timedelta, not_found: str | None = None
    ) -> Any:
        """Get the ``data`` of a speedrun.com API answer, remembering it for ``ttl``.

        speedrun.com locks the bot out for about 10 minutes after a short burst of requests (HTTP 429),
        so after one the bot answers with how long to wait and doesn't ask until then.
        """
        key = f"{path}?{urllib.parse.urlencode(sorted((params or {}).items()))}"
        now = clock.utcnow()
        if (cached := self.speedrun_cache.get(key)) and cached[0] > now:
            return cached[1]
        if now < self.speedrun_blocked_until:
            wait = clock.human_timedelta(self.speedrun_blocked_until - now, max_units=1)
            msg = f"speedrun.com asked me to slow down, try again in {wait}."
            raise errors.RespondWithError(msg)

        url = SPEEDRUN_URL + path
        unavailable = "speedrun.com isn't answering right now, try again in a bit."
        try:
            async with self.bot.session.get(
                url, params=params, headers={"User-Agent": USER_AGENT}, timeout=web.TIMEOUT
            ) as resp:
                if resp.status == web.TOO_MANY_REQUESTS:
                    retry_after = resp.headers.get("Retry-After", "")
                    wait = dt.timedelta(seconds=int(retry_after) if retry_after.isdigit() else 60)
                    self.speedrun_blocked_until = now + wait
                    msg = (
                        f"speedrun.com asked me to slow down, try again in {clock.human_timedelta(wait, max_units=1)}."
                    )
                    raise errors.RespondWithError(msg)
                if resp.status == 404 and not_found is not None:
                    raise errors.BadUserInputError(not_found)
                if resp.status >= web.SERVER_ERRORS:
                    raise errors.RespondWithError(unavailable)
                if not resp.ok:
                    msg = f"speedrun.com responded with HTTP Status Code {resp.status}"
                    raise errors.ResponseNotOkError(
                        msg, data={"url": url, "params": params, "response": await resp.text()}
                    )
                data = (await resp.json())["data"]
        except aiohttp.ClientConnectionError, TimeoutError:
            raise errors.RespondWithError(unavailable) from None

        if len(self.speedrun_cache) >= MAX_SPEEDRUN_CACHE:
            self.speedrun_cache = {key: value for key, value in self.speedrun_cache.items() if value[0] > now}
            if len(self.speedrun_cache) >= MAX_SPEEDRUN_CACHE:
                self.speedrun_cache.clear()
        self.speedrun_cache[key] = (now + ttl, data)
        return data

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=10), key=commands.BucketType.channel)
    @commands.command(aliases=["wr"])
    async def speedrun(self, ctx: Context, *, flags: SpeedrunFlags) -> None:
        """🏃 Get the world record, or a runner's personal best, for a game from speedrun.com.

        Full-game categories only, not individual levels.

        Parameters
        ----------
        <game>
            The game's name or its speedrun.com abbreviation, e.g. ``sm64``.
        --category
            Optional, the category. If not provided, the game's main category.
            Category names don't need their ``%`` signs.
            Add a subcategory, such as the platform, after it to pick it instead of the default one.
            Short version: ``-c``.
        --runner
            Optional, a speedrun.com username: shows their personal best instead of the world record.
            Short version: ``-r``.

        Examples
        --------
        * ``!speedrun Celeste``
        * ``!speedrun Celeste 64 --category 100%``
        * ``!speedrun sm64 -c 16 star``
        * ``!speedrun Super Mario 64 --category 120 star emu``
        * ``!speedrun Celeste --runner secureaccount``
        """
        name = flags.game.strip()
        games: list[dict[str, Any]] = await self.get_speedrun(
            "/games", {"name": name, "max": "5"}, ttl=SPEEDRUN_GAMES_TTL
        )
        if not games:
            msg = f'I couldn\'t find the game "{name}" on speedrun.com.'
            raise errors.BadUserInputError(msg)
        game = pick_game(games, name)
        categories: list[dict[str, Any]] = await self.get_speedrun(
            f"/games/{game['id']}/categories", {"embed": "variables"}, ttl=SPEEDRUN_GAMES_TTL
        )
        found = match_category(categories, flags.category)
        if found is None:
            names = [category["name"] for category in categories if category.get("type") == "per-game"]
            msg = (
                f'{game["names"]["international"]} has no category "{flags.category.strip()}". '
                f"Its categories: {', '.join(names)}."
                if names
                else f"{game['names']['international']} has no full-game categories."
            )
            raise errors.BadUserInputError(fmt.shorten(msg, const.MAX_MESSAGE_LENGTH - 2))
        category, named = found
        title = f"{game['names']['international']} - {category['name']}"

        if runner := flags.runner.strip():
            personal_bests: list[dict[str, Any]] = await self.get_speedrun(
                f"/users/{urllib.parse.quote(runner, safe='')}/personal-bests",
                {"game": game["id"], "embed": "players"},
                ttl=SPEEDRUN_RUNS_TTL,
                not_found=f'speedrun.com has no runner "{runner}".',
            )
            entries = [
                entry
                for entry in personal_bests
                if entry["run"]["level"] is None
                and entry["run"]["category"] == category["id"]
                and all(entry["run"]["values"].get(key) == value for key, value in named.items())
            ]
            if not entries:
                labels = subcategory_labels(category, named)
                await ctx.send(f"🏃 {runner} has no {title}" + (f" ({', '.join(labels)})" if labels else "") + " runs.")
                return
            best = min(entries, key=lambda entry: (entry["place"], entry["run"]["times"]["primary_t"]))
            players = [player["names"]["international"] for player in best.get("players", {}).get("data", [])]
            await ctx.send(
                self.describe_run(
                    title, category, best["run"], players, f"PB, {fmt.ordinal(best['place'])} place", platform=""
                )
            )
            return

        subcategories = {**default_subcategories(category), **named}
        leaderboard: dict[str, Any] = await self.get_speedrun(
            f"/leaderboards/{game['id']}/category/{category['id']}",
            {"top": "1", "embed": "players,platforms", **{f"var-{key}": value for key, value in subcategories.items()}},
            ttl=SPEEDRUN_RUNS_TTL,
        )
        runs = [entry["run"] for entry in leaderboard.get("runs", []) if entry.get("place") == 1]
        if not runs:
            labels = subcategory_labels(category, subcategories)
            title += f" ({', '.join(labels)})" if labels else ""
            await ctx.send(f"🏃 {title} has no runs yet. {leaderboard['weblink'].removeprefix('https://')}")
            return

        run = runs[0]
        users = {
            player["id"]: player["names"]["international"]
            for player in leaderboard.get("players", {}).get("data", [])
            if player.get("rel") == "user"
        }
        players = [
            users.get(player.get("id", ""), "?") if player.get("rel") == "user" else player.get("name", "?")
            for player in run.get("players", [])
        ]
        platforms = {platform["id"]: platform["name"] for platform in leaderboard.get("platforms", {}).get("data", [])}
        kind = "WR" if len(runs) == 1 else f"WR, tied with {fmt.plural(len(runs) - 1):other run}"
        platform = platforms.get(run.get("system", {}).get("platform") or "", "")
        await ctx.send(self.describe_run(title, category, run, players, kind, platform=platform))

    @staticmethod
    def describe_run(
        title: str, category: dict[str, Any], run: dict[str, Any], players: list[str], kind: str, *, platform: str
    ) -> str:
        """Describe a speedrun in one chat message: game, category, time, runners, how long ago and the link."""
        labels = subcategory_labels(category, run.get("values", {}))
        title += f" ({', '.join(labels)})" if labels else ""
        details = [kind, platform]
        if run.get("date"):
            when = dt.datetime.fromisoformat(run["date"]).replace(tzinfo=dt.UTC)
            details.append(clock.human_datetime_diff(when, max_units=1, suffix=True))
        runners = fmt.human_join(players or ["?"], final="and")
        return (
            f"🏃 {title}: {format_run_time(run['times']['primary_t'])} by {runners}"
            f" ({', '.join(detail for detail in details if detail)}) {run['weblink'].removeprefix('https://')}"
        )

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["ud"])
    async def urban(self, ctx: Context, *, flags: UrbanFlags) -> None:
        """📕 Look up a word or phrase in Urban Dictionary, the dictionary of slang.

        Shows its most upvoted definition. Beware: definitions there can be rude or NSFW.

        Parameters
        ----------
        <term>
            The word or phrase to look up. Can be omitted with ``--random``.
        --number
            Optional, which definition to show, by votes: ``2`` is the second most upvoted one. Defaults to ``1``.
            Short version: ``-n``.
        --random
            Optional, show a random definition: of the term if given, otherwise of any word.
            Short version: ``-r``.

        Examples
        --------
        * ``!urban poggers``
        * ``!urban touch grass -n 2``
        * ``!urban --random``
        * ``!urban poggers --random``
        """
        term = flags.term.strip()
        if not term and not flags.random:
            msg = 'What should I look up? E.g. "!urban poggers", or "!urban --random" for any word.'
            raise errors.BadUserInputError(msg)
        if term:
            data = await self.get_json(URBAN_URL, api="Urban Dictionary", params={"term": term})
        else:
            data = await self.get_json(URBAN_RANDOM_URL, api="Urban Dictionary")
        entries: list[dict[str, Any]] = data.get("list", [])
        if not entries:
            msg = f'Urban Dictionary doesn\'t know "{term}".'
            raise errors.BadUserInputError(msg)
        entries = sort_by_votes(entries)

        if flags.random:
            position = random.randrange(len(entries)) if term else 0
        elif 1 <= flags.number <= len(entries):
            position = flags.number - 1
        else:
            msg = f'I have only {len(entries)} definitions of "{term}", the number should be from 1 to {len(entries)}.'
            raise errors.BadUserInputError(msg)
        entry = entries[position]
        rank = f" ({position + 1}/{len(entries)})" if term and len(entries) > 1 else ""
        definition = strip_urban_links(entry.get("definition", ""))
        example = strip_urban_links(entry.get("example", ""))
        answer = f"📕 {entry.get('word', term)}{rank}: {definition}" + (f' Example: "{example}"' if example else "")
        await ctx.send(fmt.shorten(answer, const.MAX_MESSAGE_LENGTH - 2))

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["forecast"])
    async def weather(self, ctx: Context, *, place: str) -> None:
        """🌤️ Get the current weather in a city, or tomorrow's forecast.

        Uses `Open-Meteo <https://open-meteo.com>`_.

        Parameters
        ----------
        place
            The city, optionally with its country or region after a comma to pick the right one.
            Add ``tomorrow`` to get the forecast for tomorrow instead.

        Examples
        --------
        * ``!weather London``
        * ``!weather Paris, US``
        * ``!weather Saint Petersburg tomorrow``
        """
        words = place.split()
        tomorrow = any(word.lower() == "tomorrow" for word in words)
        place = " ".join(word for word in words if word.lower() != "tomorrow")
        if not place:
            msg = 'Which city? E.g. "!weather London" or "!weather London tomorrow".'
            raise errors.BadUserInputError(msg)
        found = await self.find_place(place)
        where = ", ".join(part for part in (found.get("name"), found.get("country")) if part)
        coordinates = {
            "latitude": str(found["latitude"]),
            "longitude": str(found["longitude"]),
            "wind_speed_unit": "ms",
        }

        if tomorrow:
            daily_fields = (
                "weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max,wind_speed_10m_max"
            )
            params = {**coordinates, "daily": daily_fields, "timezone": "auto", "forecast_days": "2"}
            daily: dict[str, list[Any]] = (await self.get_json(FORECAST_URL, api="Open-Meteo", params=params))["daily"]
            day = {key: values[1] for key, values in daily.items()}
            emoji, conditions = WEATHER_CODES.get(day["weather_code"], ("🌡️", "unknown weather"))
            low, high = day["temperature_2m_min"], day["temperature_2m_max"]
            rain = day.get("precipitation_probability_max")
            rain_chance = f", chance of rain {rain}%" if rain is not None else ""
            await ctx.send(
                f"{emoji} {where} tomorrow: {low:.0f}..{high:.0f}°C ({fahrenheit(low):.0f}..{fahrenheit(high):.0f}°F), "
                f"{conditions}{rain_chance}, wind up to {day['wind_speed_10m_max']:.0f} m/s."
            )
            return

        current_fields = "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day"
        params = {**coordinates, "current": current_fields}
        current: dict[str, Any] = (await self.get_json(FORECAST_URL, api="Open-Meteo", params=params))["current"]
        emoji, conditions = WEATHER_CODES.get(current["weather_code"], ("🌡️", "unknown weather"))
        if not current.get("is_day", 1) and current["weather_code"] in {0, 1}:
            emoji = "🌙"
        celsius = current["temperature_2m"]
        local = ""
        if timezone := found.get("timezone"):
            local = f", local time {clock.utcnow().astimezone(zoneinfo.ZoneInfo(timezone)):%H:%M}"
        await ctx.send(
            f"{emoji} {where}: {celsius:.0f}°C ({fahrenheit(celsius):.0f}°F), "
            f"feels like {current['apparent_temperature']:.0f}°C, {conditions}, "
            f"wind {current['wind_speed_10m']:.0f} m/s, humidity {current['relative_humidity_2m']}%{local}."
        )

    async def find_place(self, place: str) -> dict[str, Any]:
        """Find a city by its name, optionally followed by its country or region after a comma: ``Paris, US``.

        Raises
        ------
        errors.BadUserInputError
            If there is no such place.
        """
        name, _, region = (part.strip() for part in place.partition(","))
        data = await self.get_json(GEOCODING_URL, api="Open-Meteo Geocoding", params={"name": name, "count": "10"})
        found = pick_place(data.get("results", []), region)
        if found is None:
            msg = f'I couldn\'t find the place "{place.strip()}".'
            raise errors.BadUserInputError(msg)
        return found

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["wikipedia"])
    async def wiki(self, ctx: Context, *, topic: str) -> None:
        """📚 Get the start of a Wikipedia article and the link to it.

        Looks for the article with exactly that title first, then searches Wikipedia.

        Parameters
        ----------
        topic
            The title of the article or what to search for.

        Examples
        --------
        * ``!wiki Dota 2``
        * ``!wiki black hole``
        """
        topic = topic.strip()
        params = {
            "action": "query",
            "prop": "extracts|info|pageprops",
            "exintro": "1",
            "explaintext": "1",
            "exsentences": "2",
            "inprop": "url",
            "ppprop": "disambiguation",
            "redirects": "1",
            "format": "json",
            "formatversion": "2",
        }
        data = await self.get_json(WIKI_URL, api="Wikipedia", params={**params, "titles": topic})
        pages: list[dict[str, Any]] = data.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing") or pages[0].get("invalid"):
            search = {**params, "generator": "search", "gsrsearch": topic, "gsrlimit": "1"}
            data = await self.get_json(WIKI_URL, api="Wikipedia", params=search)
            pages = data.get("query", {}).get("pages", [])
        if not pages:
            msg = f'I couldn\'t find anything about "{topic}" on Wikipedia.'
            raise errors.BadUserInputError(msg)

        page = pages[0]
        # Unquoted, links with accents stay readable and short: "en.wikipedia.org/wiki/Pokémon".
        link = urllib.parse.unquote(page["fullurl"]).removeprefix("https://")
        if "disambiguation" in page.get("pageprops", {}):
            await ctx.send(f'📚 "{page["title"]}" can mean several things, see {link}')
            return
        extract = " ".join(page.get("extract", "").split())
        room = const.MAX_MESSAGE_LENGTH - 2 - len(link) - len("📚  ")
        await ctx.send(f"📚 {fmt.shorten(extract, room)} {link}")

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["dictionary", "dict"])
    async def define(self, ctx: Context, *, word: str) -> None:
        """📖 Look up an English word in the dictionary.

        Shows up to three meanings, one for each part of speech (noun, verb...).
        Uses `Free Dictionary API <https://dictionaryapi.dev>`_.

        Parameters
        ----------
        word
            The word to look up.

        Examples
        --------
        * ``!define serendipity``
        """
        url = DICTIONARY_URL.format(word=urllib.parse.quote(word.strip().lower(), safe=""))
        not_found = f'I couldn\'t find "{word.strip()}" in the dictionary.'
        entries: list[dict[str, Any]] = await self.get_json(url, api="Free Dictionary API", not_found=not_found)

        meanings: dict[str, str] = {}
        for meaning in (meaning for entry in entries for meaning in entry.get("meanings", [])):
            part_of_speech, definitions = meaning.get("partOfSpeech", "?"), meaning.get("definitions", [])
            if definitions and part_of_speech not in meanings:
                meanings[part_of_speech] = definitions[0]["definition"]
        if not meanings:
            msg = "Free Dictionary API returned no definitions"
            raise errors.EmptyResponseError(msg, data={"word": word, "response": entries})

        phonetic = next((entry["phonetic"] for entry in entries if entry.get("phonetic")), "")
        header = " ".join(part for part in (entries[0].get("word", word.strip()), phonetic) if part)
        body = " ".join(
            f"({part_of_speech}) {definition}"
            for part_of_speech, definition in list(meanings.items())[:MAX_DEFINITIONS]
        )
        await ctx.send(fmt.shorten(f"📖 {header}: {body}", const.MAX_MESSAGE_LENGTH - 2))

    @commands.command()
    async def languages(self, ctx: Context, *, language: str = "") -> None:
        """Look up the languages supported by the ``!translate`` command.

        The language codes from this command are supposed to be used in ``--to``, ``--from`` flags of the said
        command.

        Parameters
        ----------
        language
            Optional, a language name or code to look up; ``all`` lists every language code in the chat,
            ``link`` gives the link to the table of languages. If not provided, gives the link.

        Examples
        --------
        * ``!languages french``
        * ``!languages chinese``
        * ``!languages de``
        * ``!languages all``
        * ``!languages link``
        """
        query = language.strip().lower()
        if query in {"", "link"}:
            url = docs.command_url(self.translate) or docs.DOCS_URL
            hint = ' Look one up with "!languages <name or code>".' if not query else ""
            await ctx.send(f"{const.Stv.ApuBritish} Languages for !translate: {url}{hint}")
            return
        if query == "all":
            answer = f"{const.Stv.ApuBritish} Supported languages: {' '.join(translate.LANGUAGES)}"
            await ctx.chunk_send(answer)
            return
        found = [
            f"{code} = {name}" for code, name in translate.LANGUAGES.items() if query == code or query in name.lower()
        ]
        if not found:
            msg = f'There is no language "{language.strip()}". See them all with "!languages link".'
            raise errors.BadUserInputError(msg)
        await ctx.chunk_send(f"{const.Stv.ApuBritish} {', '.join(found)}")

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command()
    async def translate(self, ctx: Context, *, flags: TranslateFlags) -> None:
        """Translate given text.

        Uses Google Translate.

        Nice tip: you can reply to a person's message with ``!translate`` and the bot will translate their message.
        E.g. some chatter comes and says "Hola te amo" - you can reply to it with ``!translate``
        and the bot will use the text of that message to translate it into "Hello I love you".

        Parameters
        ----------
        <text>
            The text to translate. Can be omitted when replying to a message.
        --from
            Optional, the language of the text. If not provided (or given as ``auto``) then the bot autodetects it.
            Short version: ``-f``.
        --to
            Optional, the language to translate into. Defaults to ``en`` (English).
            Short version: ``-t``.

            The languages (for both ``--to`` and ``--from``) can be given as a 2-letter code
            (some languages use 3 letters though), e.g. ``fr`` for French, ``de`` for German,
            or as an English name, e.g. ``french``.
            You can look them up with the ``!languages`` command or in the table below.

            .. language-table::
               :columns: 4

        Examples
        --------
        * ``!translate Je t'aime``
        * ``!translate Ich liebe dich --to fr``
        * ``!translate i love you --to french --from en``
        * ``!translate i love you -t fr -f en``
        * ``!translate`` (but as a reply to somebody's message "Hola te amo")
        """
        text = flags.text or (ctx.message.reply.parent_message_body if ctx.message.reply else "")
        if not text:
            msg = "You need to provide text to translate."
            raise errors.BadUserInputError(msg)

        result = await translate.translate(
            text,
            source_language=flags.from_,
            target_language=flags.to,
            session=self.bot.session,
        )
        answer = f"{const.Stv.ApuBritish} [{result.source_language} to {result.target_language}] {result.translated}"
        await ctx.chunk_send(answer)


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Lookup(bot))
