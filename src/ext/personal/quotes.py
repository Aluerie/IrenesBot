# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Quotes: funny moments from the stream that moderators save and anybody can replay with ``!quote``."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Final

from twitchio.ext import commands

from core import PersonalComponent
from shared import errors
from shared.models import db_row

if TYPE_CHECKING:
    from core import Bot, Context


__all__ = ("Quotes",)


@db_row
class QuoteRow:
    id: int
    content: str
    game: str | None
    added_at: dt.datetime
    matches: int = 1
    """How many quotes the search matched, for the queries that count them."""


MAX_QUOTE_LENGTH: Final = 400
"""Longest quote, so it fits into one chat message with its number, game and date."""
WRAPPING_QUOTES: Final = ('"', "“", "”", "«", "»", "'")
"""Quote marks that a moderator may put around the text: the bot adds its own."""


def clean_quote(text: str) -> str:
    """Strip the text of a new quote and the quote marks around it: ``"what a play"`` becomes ``what a play``.

    Raises
    ------
    errors.BadUserInputError
        If the quote is empty or too long.
    """
    text = text.strip()
    while len(text) >= 2 and text[0] in WRAPPING_QUOTES and text[-1] in WRAPPING_QUOTES:
        text = text[1:-1].strip()
    if not text:
        msg = "The quote is empty."
        raise errors.BadUserInputError(msg)
    if len(text) > MAX_QUOTE_LENGTH:
        msg = f"The quote is too long: {len(text)} characters, the limit is {MAX_QUOTE_LENGTH}."
        raise errors.BadUserInputError(msg)
    return text


def format_quote(row: QuoteRow, *, matches: int = 1) -> str:
    """Format a quote for chat: ``💬 #12: "what a play" (Dota 2, 7 Dec 2026)``."""
    added = row.added_at
    date = f"{added.day} {added:%b %Y}"
    details = date if row.game is None else f"{row.game}, {date}"
    found = f" [1 of {matches} matches]" if matches > 1 else ""
    return f'💬 #{row.id}: "{row.content}" ({details}){found}'


def no_quote_error(number: int) -> errors.BadUserInputError:
    """Create an error for a quote number that doesn't exist."""
    return errors.BadUserInputError(f"There is no quote #{number}.")


class Quotes(PersonalComponent):
    """Quotes: funny moments from the stream that moderators save and anybody can replay."""

    @commands.group(invoke_fallback=True, name="quote", aliases=["quotes", "q"])
    async def quote_group(self, ctx: Context, *, query: str = "") -> None:
        """💬 Show a random quote, the quote with a number, or a random quote with some words.

        Moderators save quotes with ``!quote add <text>``.

        Parameters
        ----------
        query
            Optional, the quote's number, or words to look for in the quotes.
            If not provided, shows a random quote.

        Examples
        --------
        .. twitch-chat::

           mateo_04: !quote
           IrenesBot: 💬 #12: "what a play" (Sekiro, 7 Dec 2026)
           chloe__: !quote 3
           IrenesBot: 💬 #3: "gg" (Dota 2, 14 Mar 2025)
           mateo_04: !quote play
           IrenesBot: 💬 #12: "what a play" (Sekiro, 7 Dec 2026) [1 of 4 matches]
        """
        query = query.strip().removeprefix("#")
        if query.isdecimal():
            sql = "SELECT id, content, game, added_at FROM quotes WHERE id = $1"
            row = await self.bot.pool.fetchrow_as(QuoteRow, sql, int(query))
            if row is None:
                raise no_quote_error(int(query))
            await ctx.send(format_quote(row))
            return

        # A random quote, or a random one of the quotes with the words, and how many quotes have them.
        sql = """
            SELECT id, content, game, added_at, COUNT(*) OVER () AS matches FROM quotes
            WHERE strpos(lower(content), lower($1)) > 0
            ORDER BY random()
            LIMIT 1
        """
        row = await self.bot.pool.fetchrow_as(QuoteRow, sql, query)
        if row is None:
            msg = f'No quote has "{query}" in it.' if query else 'There are no quotes yet. Add one with "!quote add".'
            raise errors.BadUserInputError(msg)
        await ctx.send(format_quote(row, matches=row.matches if query else 1))

    @commands.is_moderator()
    @quote_group.command(name="add", aliases=["a", "new"])
    async def quote_add(self, ctx: Context, *, text: str) -> None:
        """Save a new quote. The bot remembers the stream's game and the date.

        Parameters
        ----------
        text
            The quote.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           BanHammer_Bea: !quote add what a play
           IrenesBot: 💬 Saved quote #12.
        """
        content = clean_quote(text)
        channel_info = await ctx.broadcaster.fetch_channel_info()
        query = "INSERT INTO quotes (content, game, added_by) VALUES ($1, $2, $3) RETURNING id"
        added_by = ctx.chatter.display_name or ctx.chatter.name or ctx.chatter.id
        number: int = await self.bot.pool.fetchval(query, content, channel_info.game_name or None, added_by)
        await ctx.send(f"💬 Saved quote #{number}.")

    @commands.is_moderator()
    @quote_group.command(name="edit", aliases=["e"])
    async def quote_edit(self, ctx: Context, number: int, *, text: str) -> None:
        """Change the text of a quote.

        Parameters
        ----------
        number
            The quote's number.
        text
            The new text.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           BanHammer_Bea: !quote edit 12 what a play 🔥
           IrenesBot: 💬 Edited quote #12.
        """
        query = "UPDATE quotes SET content = $2 WHERE id = $1 RETURNING id"
        if await self.bot.pool.fetchval(query, number, clean_quote(text)) is None:
            raise no_quote_error(number)
        await ctx.send(f"💬 Edited quote #{number}.")

    @commands.is_moderator()
    @quote_group.command(name="delete", aliases=["del", "remove"])
    async def quote_delete(self, ctx: Context, number: int) -> None:
        """Delete a quote. Its number isn't reused.

        Parameters
        ----------
        number
            The quote's number.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           BanHammer_Bea: !quote delete 12
           IrenesBot: 💬 Deleted quote #12.
        """
        if await self.bot.pool.fetchval("DELETE FROM quotes WHERE id = $1 RETURNING id", number) is None:
            raise no_quote_error(number)
        await ctx.send(f"💬 Deleted quote #{number}.")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Quotes(bot))
