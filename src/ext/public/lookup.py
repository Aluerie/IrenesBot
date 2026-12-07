# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Lookups on the internet: translations, dictionaries, Wikipedia, weather."""

from __future__ import annotations

import datetime as dt
import re
import urllib.parse
import zoneinfo
from typing import TYPE_CHECKING, Any, Final, override

from twitchio.ext import commands

from core import Component
from shared import clock, errors, fmt, translate
from utils import const, docs

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Lookup",)

DICTIONARY_URL: Final = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
MAX_DEFINITIONS: Final = 3

USER_AGENT: Final = "IrenesBot/1.0 (https://github.com/Aluerie/IreBot)"
"""Wikimedia's robot policy wants the bot's name and a contact URL: it rate-limits other User-Agents hard (HTTP 429)."""
URBAN_URL: Final = "https://api.urbandictionary.com/v0/define"
URBAN_LINK: Final = re.compile(r"[\[\]]")
"""Urban Dictionary marks links to other definitions with brackets: "[epic] word"."""
WIKI_URL: Final = "https://en.wikipedia.org/w/api.php"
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


def strip_urban_links(text: str) -> str:
    """Remove Urban Dictionary's link brackets and squash whitespace: "[epic]  word" becomes "epic word"."""
    return " ".join(URBAN_LINK.sub("", text).split())


class Lookup(Component):
    """Lookups on the internet: translations, dictionaries, Wikipedia, weather."""

    async def get_json(self, url: str, *, api: str, params: dict[str, str] | None = None) -> Any:
        """Get JSON from a web API, raising ``errors.ResponseNotOkError`` if it doesn't answer with 200 OK."""
        async with self.bot.session.get(url, params=params, headers={"User-Agent": USER_AGENT}) as resp:
            if not resp.ok:
                msg = f"{api} responded with HTTP Status Code {resp.status}"
                raise errors.ResponseNotOkError(msg, data={"url": url, "params": params, "response": await resp.text()})
            return await resp.json()

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["ud"])
    async def urban(self, ctx: Context, *, term: str) -> None:
        """📕 Look up a word or phrase in Urban Dictionary, the dictionary of slang.

        Shows its most upvoted definition. Beware: definitions there can be rude or NSFW.

        Parameters
        ----------
        term
            The word or phrase to look up.

        Examples
        --------
        * ``!urban poggers``
        * ``!urban touch grass``
        """
        data = await self.get_json(URBAN_URL, api="Urban Dictionary", params={"term": term.strip()})
        entries: list[dict[str, Any]] = data.get("list", [])
        if not entries:
            msg = f'Urban Dictionary doesn\'t know "{term.strip()}".'
            raise errors.BadUserInputError(msg)
        best = max(entries, key=lambda entry: entry.get("thumbs_up", 0) - entry.get("thumbs_down", 0))
        definition = strip_urban_links(best.get("definition", ""))
        example = strip_urban_links(best.get("example", ""))
        answer = f"📕 {best.get('word', term.strip())}: {definition}" + (f' Example: "{example}"' if example else "")
        await ctx.send(fmt.shorten(answer, const.MAX_MESSAGE_LENGTH - 2))

    @commands.cooldown(rate=1, per=dt.timedelta(seconds=5), key=commands.BucketType.channel)
    @commands.command(aliases=["forecast"])
    async def weather(self, ctx: Context, *, place: str) -> None:
        """🌤️ Get the current weather in a city.

        Uses `Open-Meteo <https://open-meteo.com>`_.

        Parameters
        ----------
        place
            The city, optionally with its country or region after a comma to pick the right one.

        Examples
        --------
        * ``!weather London``
        * ``!weather Paris, US``
        * ``!weather Saint Petersburg``
        """
        name, _, region = (part.strip() for part in place.partition(","))
        data = await self.get_json(GEOCODING_URL, api="Open-Meteo Geocoding", params={"name": name, "count": "10"})
        places: list[dict[str, Any]] = data.get("results", [])
        if region:
            wanted = region.lower()
            places = [
                found
                for found in places
                if wanted in {str(found.get(key, "")).lower() for key in ("country", "country_code", "admin1")}
            ]
        if not places:
            msg = f'I couldn\'t find the place "{place.strip()}".'
            raise errors.BadUserInputError(msg)
        found = places[0]

        params = {
            "latitude": str(found["latitude"]),
            "longitude": str(found["longitude"]),
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
            "wind_speed_unit": "ms",
        }
        current: dict[str, Any] = (await self.get_json(FORECAST_URL, api="Open-Meteo", params=params))["current"]
        emoji, conditions = WEATHER_CODES.get(current["weather_code"], ("🌡️", "unknown weather"))
        if not current.get("is_day", 1) and current["weather_code"] in {0, 1}:
            emoji = "🌙"
        celsius = current["temperature_2m"]
        where = ", ".join(part for part in (found.get("name"), found.get("country")) if part)
        local = ""
        if timezone := found.get("timezone"):
            local = f", local time {clock.utcnow().astimezone(zoneinfo.ZoneInfo(timezone)):%H:%M}"
        await ctx.send(
            f"{emoji} {where}: {celsius:.0f}°C ({celsius * 9 / 5 + 32:.0f}°F), "
            f"feels like {current['apparent_temperature']:.0f}°C, {conditions}, "
            f"wind {current['wind_speed_10m']:.0f} m/s, humidity {current['relative_humidity_2m']}%{local}."
        )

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
        url = page["fullurl"].removeprefix("https://")
        if "disambiguation" in page.get("pageprops", {}):
            await ctx.send(f'📚 "{page["title"]}" can mean several things, see {url}')
            return
        extract = " ".join(page.get("extract", "").split())
        room = const.MAX_MESSAGE_LENGTH - 2 - len(url) - len("📚  ")
        await ctx.send(f"📚 {fmt.shorten(extract, room)} {url}")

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
        async with self.bot.session.get(url) as resp:
            if resp.status == 404:
                msg = f'I couldn\'t find "{word.strip()}" in the dictionary.'
                raise errors.BadUserInputError(msg)
            if not resp.ok:
                msg = f"Free Dictionary API responded with HTTP Status Code {resp.status}"
                raise errors.ResponseNotOkError(msg, data={"word": word, "response": await resp.text()})
            entries: list[dict[str, Any]] = await resp.json()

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
