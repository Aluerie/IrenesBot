# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Simple commands."""

from __future__ import annotations

import asyncio
import datetime as dt
import random
from typing import TYPE_CHECKING, override

import twitchio  # ruff: ignore[typing-only-third-party-import]
from twitchio.ext import commands

from core import Component
from shared import errors, globs, translate
from utils import const, guards

if TYPE_CHECKING:
    from core import Bot, Context


__all__ = ("Simple",)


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
        msg = f'Unknown language "{arg}". See !languages for the list of language codes.'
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


class Simple(Component):
    """Simple commands."""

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

    @commands.command(name="coin-flip")
    async def coin_flip(self, ctx: Context) -> None:
        """🪙 Flip a coin: Heads or Tails?"""  # ruff: ignore[missing-trailing-period]
        word = random.choice(["⚪ Heads", "⚫ Tails"])
        await ctx.send(content=word)

    @commands.command(name="commands", aliases=["help", "irenesbot", "docs"])
    async def command_list(self, ctx: Context) -> None:
        """Get link to the bot's documentation (this web-page)."""
        await ctx.send("irenesbot.readthedocs.io")

    @commands.command(aliases=["hi", "yo", "hallo"])
    async def hello(self, ctx: Context) -> None:
        """Say hello back."""
        await ctx.send(f"{const.Stv.hello} Hello!")

    @commands.command()
    async def irene(self, ctx: Context) -> None:
        """Just a random command that is unlikely to be in other bots."""
        await ctx.send(globs.TwitchEmote.FeelsDankMan)

    @commands.command()
    async def ping(self, ctx: Context) -> None:
        """Ping the bot to check that it's alive and responding."""
        await ctx.send("\N{TABLE TENNIS PADDLE AND BALL} Pong!")

    @commands.command()
    async def source(self, ctx: Context) -> None:
        """Get link to the bot's GitHub repository."""
        await ctx.send("github.com/Aluerie/IreBot")

    @commands.command(aliases=["id", "twitchid"])
    async def twitch_id(self, ctx: Context, *, user: twitchio.User | None = None) -> None:
        """Get the numeric Twitch ID of the mentioned @user, or your own if nobody is mentioned."""
        who = user or ctx.author
        await ctx.send(f"Twitch ID for {who.mention}: {who.id} {const.Stv.donkDetective}")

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
            You can see the list of supported languages with ``!languages`` command or in the table below.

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

    @commands.command()
    async def languages(self, ctx: Context) -> None:
        """Get list of supported languages for the ``!translate`` command.

        The language codes from this command are supposed to be used in ``--to``, ``--from`` flags of the said
        command.
        """
        answer = f"{const.Stv.ApuBritish} Supported languages: {' '.join(translate.LANGUAGES)}"
        await ctx.chunk_send(answer)


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Simple(bot))
