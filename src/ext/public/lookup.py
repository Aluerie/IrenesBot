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

from twitchio.ext import commands

from core import Component
from shared import clock, errors, fmt, translate
from shared.apis import speedrun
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


def sort_by_votes(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort Urban Dictionary definitions from the most to the least upvoted (upvotes minus downvotes)."""
    return sorted(entries, key=lambda entry: entry.get("thumbs_up", 0) - entry.get("thumbs_down", 0), reverse=True)


def strip_urban_links(text: str) -> str:
    """Remove Urban Dictionary's link brackets and squash whitespace: "[epic]  word" becomes "epic word"."""
    return " ".join(URBAN_LINK.sub("", text).split())


def describe_run(title: str, category: speedrun.Category, run: speedrun.Run, kind: str) -> str:
    """Describe a speedrun in one chat message: game, category, time, runners, how long ago and the link."""
    labels = category.labels(run.values)
    title += f" ({', '.join(labels)})" if labels else ""
    details = [kind, run.platform]
    if run.date is not None:
        when = dt.datetime.combine(run.date, dt.time(), tzinfo=dt.UTC)
        details.append(clock.human_datetime_diff(when, max_units=1, suffix=True))
    runners = fmt.human_join(run.players or ["?"], final="and")
    return (
        f"🏃 {title}: {run.time} by {runners}"
        f" ({', '.join(detail for detail in details if detail)}) {web.chat_link(run.weblink)}"
    )


class Lookup(Component):
    """Lookups on the internet: translations, dictionaries, Wikipedia, weather, speedruns."""

    def __init__(self, bot: Bot) -> None:
        super().__init__(bot)
        self.speedrun = speedrun.SpeedrunClient(session=bot.session, user_agent=USER_AGENT)

    async def get_json(
        self, url: str, *, api: str, params: dict[str, str] | None = None, not_found: str | None = None
    ) -> Any:
        """Get JSON from a web API: when it's down or rate-limits the bot, chatters get "try again later"."""
        return await web.get_json(self.bot.session, url, api=api, params=params, not_found=not_found)

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=10), key=commands.BucketType.channel)
    @commands.command(aliases=["wr"])
    async def speedrun(self, ctx: Context, *, flags: SpeedrunFlags) -> None:
        """🏃 Show the world record, or a runner's personal best, for a game from speedrun.com.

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
        .. twitch-chat::

           AliceChatter: !wr Silksong
           IrenesBot: 🏃 Hollow Knight: Silksong - Any% (No Major Glitches, Cloakless): 47:52 by LoLNebula
              (WR, PC, 2 months ago) speedrun.com/silksong/runs/zxr5wj5z
           ChloeChatter: !wr Silksong -c true ending
           IrenesBot: 🏃 Hollow Knight: Silksong - True Ending (No Major Glitches): 2:38:18 by LaneOrLaine
              (WR, PC, 1 week ago) speedrun.com/silksong/runs/zg5k1ody
           AliceChatter: !wr Silksong -c true ending --runner LoLNebula
           IrenesBot: 🏃 Hollow Knight: Silksong - True Ending (No Major Glitches): 2:55:59 by LoLNebula
              (PB, 13th place, 11 months ago) speedrun.com/silksong/runs/y2rkkpwm
           CharlotteChatter: !wr Hollow Knight -c 112 apb
           IrenesBot: 🏃 Hollow Knight - 112% APB (No Major Glitches): 2:48:27 by ScottyBVB
              (WR, PC, 1 month ago) speedrun.com/hollowknight/runs/znnwqk8z
        """
        name = flags.game.strip()
        game = await self.speedrun.find_game(name)
        if game is None:
            msg = f'I couldn\'t find the game "{name}" on speedrun.com.'
            raise errors.BadUserInputError(msg)
        categories = await self.speedrun.categories(game)
        found = speedrun.match_category(categories, flags.category)
        if found is None:
            names = [category.name for category in categories if category.full_game]
            msg = (
                f'{game.name} has no category "{flags.category.strip()}". Its categories: {", ".join(names)}.'
                if names
                else f"{game.name} has no full-game categories."
            )
            raise errors.BadUserInputError(fmt.shorten(msg, const.MAX_MESSAGE_LENGTH - 2))
        category, named = found
        title = f"{game.name} - {category.name}"

        if runner := flags.runner.strip():
            entries = [
                entry
                for entry in await self.speedrun.personal_bests(runner, game)
                if entry.run.full_game
                and entry.run.category_id == category.id
                and all(entry.run.values.get(key) == value for key, value in named.items())
            ]
            if not entries:
                labels = category.labels(named)
                await ctx.send(f"🏃 {runner} has no {title}" + (f" ({', '.join(labels)})" if labels else "") + " runs.")
                return
            best = min(entries, key=lambda entry: (entry.place, entry.run.seconds))
            await ctx.send(describe_run(title, category, best.run, f"PB, {fmt.ordinal(best.place)} place"))
            return

        runs, weblink = await self.speedrun.world_records(game, category, named)
        if not runs:
            labels = category.labels({**category.default_values(), **named})
            title += f" ({', '.join(labels)})" if labels else ""
            await ctx.send(f"🏃 {title} has no runs yet. {web.chat_link(weblink)}")
            return
        kind = "WR" if len(runs) == 1 else f"WR, tied with {fmt.plural(len(runs) - 1):other run}"
        await ctx.send(describe_run(title, category, runs[0], kind))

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
        .. twitch-chat::

           ChloeChatter: !urban copium
           IrenesBot: 📕 Copium (1/10): Lying to yourself in order to cope with something. Example: ""My hairline is
              totally fine" "You're high on copium dude...""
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
        """🌤️ Show the current weather in a city, or tomorrow's forecast.

        Uses `Open-Meteo <https://open-meteo.com>`_.

        Parameters
        ----------
        place
            The city, optionally with its country or region after a comma to pick the right one.
            Add ``tomorrow`` to get the forecast for tomorrow instead.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !weather London
           IrenesBot: ☀️ London, United Kingdom: 9°C (48°F), feels like 7°C, clear sky, wind 3 m/s, humidity 89%, local
              time 09:09.
           AliceChatter: !weather Saint Petersburg tomorrow
           IrenesBot: 🌦️ St Petersburg, Russia tomorrow: 1..3°C (34..37°F), drizzle, chance of rain 98%, wind up to 5
              m/s.
        """
        words = place.split()
        tomorrow = any(word.lower() == "tomorrow" for word in words)
        place = " ".join(word for word in words if word.lower() != "tomorrow")
        if not place:
            msg = 'Which city? E.g. "!weather London" or "!weather London tomorrow".'
            raise errors.BadUserInputError(msg)
        found = await web.find_place(self.bot.session, place)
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

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["wikipedia"])
    async def wiki(self, ctx: Context, *, topic: str) -> None:
        """📚 Show the start of a Wikipedia article and the link to it.

        Looks for the article with exactly that title first, then searches Wikipedia.

        Parameters
        ----------
        topic
            The title of the article or what to search for.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !wiki Dota 2
           IrenesBot: 📚 Dota 2 is a 2013 multiplayer online battle arena (MOBA) video game by Valve. The game is a
              sequel to Defense of the Ancients (DotA), a community-created mod for Blizzard Entertainment's Warcraft
              III: Reign of Chaos. en.wikipedia.org/wiki/Dota_2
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
        link = web.chat_link(urllib.parse.unquote(page["fullurl"]))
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
        .. twitch-chat::

           ChloeChatter: !define serendipity
           IrenesBot: 📖 serendipity /ˌsɛ.ɹən.ˈdɪ.pɪ.ti/: (noun) A combination of events which have come together by
              chance to make a surprisingly good or wonderful outcome.
        """  # ruff: ignore[ambiguous-unicode-character-docstring], the IPA is the dictionary's own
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
        """🗣️ Look up the languages that ``!translate`` knows, and their codes.

        The language codes from this command are supposed to be used in ``--to``, ``--from`` flags of the said
        command.

        Parameters
        ----------
        language
            Optional, a language name or code to look up; ``all`` lists every language code in the chat,
            ``link`` gives the link to the table of languages. If not provided, gives the link.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !languages french
           IrenesBot: ApuBritish fr = French
           AliceChatter: !languages de
           IrenesBot: ApuBritish de = German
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
        """🌐 Translate text into English, or into another language, with Google Translate.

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
        .. twitch-chat::

           AliceChatter: !translate Je t'aime
           IrenesBot: ApuBritish [French to English] I love you
           ChloeChatter: !translate i love you -t fr -f en
           IrenesBot: ApuBritish [English to French] Je vous aime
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
