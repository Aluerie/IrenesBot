# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tools: translate, define words, calculate, check the time, clip the stream."""

from __future__ import annotations

import asyncio
import datetime as dt
import urllib.parse
import zoneinfo
from typing import TYPE_CHECKING, Any, Final, override

from twitchio.ext import commands

from core import Component
from shared import clock, errors, fmt, translate
from shared.timeparse import resolve_timezone
from utils import calc, const, docs, guards

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Tools",)

DICTIONARY_URL: Final = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
MAX_DEFINITIONS: Final = 3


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


class ClipFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Flags for ``!clip``."""

    title: str | None = commands.flag(positional=True)
    duration: float | None = commands.flag(aliases=["d"])


def format_utc_offset(when: dt.datetime) -> str:
    """Format the UTC offset of an aware datetime, e.g. ``UTC+3``, ``UTC-5`` or ``UTC+5:30``."""
    minutes = int((when.utcoffset() or dt.timedelta()).total_seconds()) // 60
    hours, rest = divmod(abs(minutes), 60)
    return f"UTC{'-' if minutes < 0 else '+'}{hours}" + (f":{rest:02}" if rest else "")


def describe_zone(timezone: str, now: dt.datetime) -> str:
    """Describe a timezone for chat, e.g. ``Europe/Berlin, UTC+1``, ``UTC+3`` or ``UTC``.

    ``now`` is the current time in that timezone.
    """
    if timezone == "UTC":
        return "UTC"
    # "Etc/GMT-3" keys (from "UTC+3") read backwards, so only their offset is shown.
    if timezone.startswith(("Etc/", "UTC")):
        return format_utc_offset(now)
    return f"{timezone}, {format_utc_offset(now)}"


class Tools(Component):
    """Tools: translate, define words, calculate, check the time, clip the stream."""

    @guards.is_online()
    @commands.cooldown(rate=1, per=dt.timedelta(seconds=30), key=commands.BucketType.channel)
    @commands.command()
    async def clip(self, ctx: Context, *, flags: ClipFlags) -> None:
        """Create a clip.

        Parameters
        ----------
        <title>
            Optional, the title of the clip. Twitch picks a default title if not provided.
        --duration
            Optional, the length of the clip in seconds, from 5 to 60. Twitch uses 30 if not provided.
            Short version: ``-d``.

        Examples
        --------
        * ``!clip``
        * ``!clip what a play``
        * ``!clip what a play --duration 15``
        * ``!clip what a play -d 15``
        """
        if flags.duration is not None and not 5 <= flags.duration <= 60:
            msg = "Clip duration must be between 5 and 60 seconds."
            raise errors.BadUserInputError(msg)
        clip = await ctx.broadcaster.create_clip(
            token_for=const.UserID.Bot,
            title=flags.title,
            duration=flags.duration,
        )
        # Twitch makes the clip in the background and it can fail without an error.
        # The clip exists once ``fetch_clips`` finds it; if it is still missing after ~15 seconds, it failed.
        for _ in range(5):
            await asyncio.sleep(3)
            if await ctx.bot.fetch_clips(clip_ids=[clip.id], max_results=1):
                await ctx.send(f"clips.twitch.tv/{clip.id}")
                return
        msg = "Twitch failed to create the clip."
        raise errors.RespondWithError(msg)

    @commands.command(name="calc", aliases=["math", "calculate"])
    async def calculate(self, ctx: Context, *, expression: str) -> None:
        """🧮 Calculate a math expression.

        Knows ``+ - * / // % ^``, brackets, the constants ``pi``, ``e``, ``tau`` and the functions
        ``sqrt``, ``abs``, ``round``, ``floor``, ``ceil``, ``exp``, ``ln``, ``log``, ``log2``, ``log10``,
        ``sin``, ``cos``, ``tan``, ``asin``, ``acos``, ``atan``, ``degrees``, ``radians``, ``factorial``.

        Parameters
        ----------
        expression
            The math to calculate.

        Examples
        --------
        * ``!calc 2^10 / 3``
        * ``!calc sqrt(2) * pi``
        * ``!calc log(1000, 10)``
        """
        result = calc.evaluate(expression)
        await ctx.send(f"🧮 {expression.strip()} = {calc.format_number(result)}")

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

    @commands.command(name="time", aliases=["clock"])
    async def time_command(self, ctx: Context, *, where: str = "") -> None:
        """🕐 Get the current time: the streamer's, in a timezone, or a chatter's.

        People save their timezones with ``!timezone <timezone>``.

        Parameters
        ----------
        where
            Optional, a timezone like ``MSK``, ``EST``, ``UTC+3`` or ``Europe/Berlin``,
            or an @user who saved their timezone. If not provided, shows the streamer's time.

        Examples
        --------
        * ``!time``
        * ``!time MSK``
        * ``!time Europe/Berlin``
        * ``!time @Irene_Adler__``
        """
        where = where.strip()
        if not where:
            streamer = ctx.broadcaster.display_name or ctx.broadcaster.name
            if (timezone := await self.bot.timezones.get(ctx.broadcaster.id)) is not None:
                whose = f"for {streamer}"
            else:
                timezone = "UTC"
                whose = f'in UTC ({streamer} hasn\'t saved a timezone with "!timezone")'
        elif where.startswith("@"):
            user = await self.bot.fetch_user(login=where.removeprefix("@").lower())
            if user is None:
                msg = f"There is no Twitch user {where}."
                raise errors.BadUserInputError(msg)
            timezone = await self.bot.timezones.get(user.id)
            if timezone is None:
                msg = f'{user.display_name} hasn\'t saved a timezone. They can with "!timezone <timezone>".'
                raise errors.BadUserInputError(msg)
            whose = f"for {user.display_name}"
        else:
            timezone = resolve_timezone(where)
            whose = f"in {where}"

        now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(timezone))
        zone = "" if timezone == "UTC" else f" ({describe_zone(timezone, now)})"
        await ctx.send(f"🕐 It's {now:%H:%M} on {now:%a} {now.day} {now:%b} {whose}{zone}.")

    @commands.command(name="timezone", aliases=["tz"])
    async def timezone_command(self, ctx: Context, *, timezone: str = "") -> None:
        """🌍 Save your timezone, show it, or forget it.

        Twitch doesn't tell the bot anybody's timezone. Once you save yours,
        ``!remind`` reads clock times like "3pm" on your clocks, and ``!time @you`` shows your time to others.

        Parameters
        ----------
        timezone
            Optional, your timezone, e.g. ``MSK``, ``EST``, ``CET``, ``UTC+3`` or ``Europe/Berlin``;
            ``clear`` forgets the saved one. If not provided, shows your saved timezone.

        Examples
        --------
        * ``!timezone MSK``
        * ``!timezone Europe/Berlin``
        * ``!timezone``
        * ``!timezone clear``
        """
        mention, query = ctx.chatter.mention, timezone.strip()
        if not query:
            if (saved := await self.bot.timezones.get(ctx.chatter.id)) is None:
                await ctx.send(
                    f"{mention} you haven't saved a timezone, so times are in UTC. Save one with !timezone MSK"
                )
                return
            now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(saved))
            await ctx.send(f"{mention} your timezone is {describe_zone(saved, now)}, it's {now:%H:%M} there now.")
            return
        if query.lower() in {"clear", "reset", "forget", "delete", "none"}:
            await self.bot.timezones.clear(ctx.chatter.id)
            await ctx.send(f"{mention} forgot your timezone, times are in UTC again.")
            return

        key = resolve_timezone(query)
        await self.bot.timezones.set(ctx.chatter.id, key)
        now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(key))
        await ctx.send(
            f"{mention} saved your timezone: {describe_zone(key, now)}, it's {now:%H:%M} there now. "
            f"!remind and !time use it from now on {const.Stv.DankApprove}"
        )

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
    await bot.add_component(Tools(bot))
