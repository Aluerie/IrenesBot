# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Meta commands: about the bot itself and about Twitch users."""

from __future__ import annotations

import inspect
import time
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Final

import twitchio  # ruff: ignore[typing-only-third-party-import]
from twitchio.ext import commands

from core import Component
from shared import clock, errors, globs
from utils import const, docs

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Meta",)

REPO_URL: Final = "github.com/Aluerie/IreBot"
REPO_ROOT: Final = Path(__file__).resolve().parents[3]


class Meta(Component):
    """Meta commands: about the bot itself and about Twitch users."""

    def find_command(self, name: str) -> commands.Command[Any, ...]:
        """Find a command by its name, alias or qualified name with subcommands, e.g. ``remind list``.

        Raises
        ------
        errors.BadUserInputError
            If there is no such command, or a subcommand is mistyped: the error suggests the closest name.
        """
        first, *rest = name.removeprefix("!").lower().split()
        command = self.bot.get_command(first)
        if command is None:
            suggestion = self.bot.suggest_command(first)
            msg = f'There is no command "!{first}".' + (
                f' Did you mean "!{suggestion}"?' if suggestion is not None else ""
            )
            raise errors.BadUserInputError(msg)
        for word in rest:
            if not isinstance(command, commands.Group):
                break
            if (subcommand := command.get_command(word)) is None:
                # A word that isn't close to any subcommand can be an argument: "!help remind 10m stretch".
                if (suggestion := self.bot.suggest_command(word, group=command)) is not None:
                    group = f"!{command.qualified_name}"
                    msg = f'{group} has no "{word}". Did you mean "{group} {suggestion}"?'
                    raise errors.BadUserInputError(msg)
                break
            command = subcommand
        return command

    @commands.command(name="commands", aliases=["help", "irenesbot", "docs"])
    async def command_list(self, ctx: Context, *, command: str = "") -> None:
        """📑 Show the link to the bot's documentation (this website), or to a command's section in it.

        Parameters
        ----------
        command
            Optional, a command to link to its section in the documentation.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !help
           IrenesBot: irenesbot.readthedocs.io
           CharlotteChatter: !help remind list
           IrenesBot: irenesbot.readthedocs.io/public/reminders.html#command-remind-list
        """
        if not command.strip():
            await ctx.send(docs.DOCS_URL)
            return
        found = self.find_command(command)
        url = docs.command_url(found)
        if url is None:
            await ctx.send(f"!{found.qualified_name} isn't in the docs, but here they are: {docs.DOCS_URL}")
            return
        await ctx.send(url)

    @commands.command(aliases=["hi", "yo", "hallo"])
    async def hello(self, ctx: Context) -> None:
        """👋 Say hello back.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !hi
           IrenesBot: hello Hello, @CharlotteChatter!
        """
        await ctx.send(f"{const.Stv.hello} Hello, {ctx.chatter.mention}!")

    @commands.command()
    async def irene(self, ctx: Context) -> None:
        """💜 Just a random command that is unlikely to be in other bots.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !irene
           IrenesBot: FeelsDankMan
        """
        await ctx.send(globs.TwitchEmote.FeelsDankMan)

    @commands.command()
    async def ping(self, ctx: Context) -> None:
        """🏓 Check that the bot is alive, and see how fast it answers.

        The answer shows three delays: how long your chat message took to reach the bot,
        how long one request to the Twitch API takes, and how long one query to the bot's database takes.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !ping
           IrenesBot: 🏓 Pong! chat: 112 ms, Twitch API: 87 ms, database: 2 ms
        """
        received = clock.utcnow()
        start = time.perf_counter()
        await self.bot.fetch_users(ids=[self.bot.bot_id])
        api_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        await self.bot.pool.fetchval("SELECT 1")
        database_ms = (time.perf_counter() - start) * 1000

        parts = []
        if (sent := ctx.message.timestamp) is not None:
            # Clamped: the bot's clock can be a few ms behind Twitch's.
            chat_ms = max((received - sent).total_seconds() * 1000, 0)
            parts.append(f"chat: {chat_ms:.0f} ms")
        parts.extend((f"Twitch API: {api_ms:.0f} ms", f"database: {database_ms:.0f} ms"))
        await ctx.send(f"\N{TABLE TENNIS PADDLE AND BALL} Pong! {', '.join(parts)}")

    @commands.command()
    async def source(self, ctx: Context, *, command: str = "") -> None:
        """🐙 Show the link to the bot's GitHub repository, or to a command's source code.

        Parameters
        ----------
        command
            Optional, a command to link to its source code.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !source
           IrenesBot: github.com/Aluerie/IreBot
           AliceChatter: !source remind list
           IrenesBot: github.com/Aluerie/IreBot/blob/main/src/ext/public/reminders.py#L207-L229
        """
        if not command.strip():
            await ctx.send(REPO_URL)
            return
        callback = inspect.unwrap(self.find_command(command).callback)
        file = inspect.getsourcefile(callback)
        if file is None:
            msg = "Couldn't find the source code of this command."
            raise errors.RespondWithError(msg)
        lines, first_line = inspect.getsourcelines(callback)
        path = PurePath(file).relative_to(REPO_ROOT).as_posix()
        await ctx.send(f"{REPO_URL}/blob/main/{path}#L{first_line}-L{first_line + len(lines) - 1}")

    @commands.command(aliases=["id", "twitchid"])
    async def twitch_id(self, ctx: Context, *, user: twitchio.User | None = None) -> None:
        """🆔 Show the numeric Twitch ID of the @user you mention, or your own.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !id @Irene_Adler__
           IrenesBot: Twitch ID for @Irene_Adler__: 180499648 donkDetective
        """
        who = user or ctx.chatter
        await ctx.send(f"Twitch ID for {who.mention}: {who.id} {const.Stv.donkDetective}")

    @commands.command(aliases=["age", "created"])
    async def accountage(self, ctx: Context, *, user: twitchio.User | None = None) -> None:
        """🎂 Show how old the Twitch account of the @user you mention is, or your own.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !accountage
           IrenesBot: @ChloeChatter's account was created 4 years 2 months ago, on 03 October 2022.
        """
        who = user or await ctx.chatter.user()
        age = clock.human_datetime_diff(who.created_at)
        await ctx.send(f"{who.mention}'s account was created {age} ago, on {who.created_at:%d %B %Y}.")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Meta(bot))
