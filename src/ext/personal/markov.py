# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""``!chatsays``: the bot makes up a chat message from what my chat said before (a Markov chain)."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any, Final, override

from twitchio.ext import commands

from core import PersonalComponent
from shared import errors
from shared.concepts import loop, prefixed_logger
from utils.markov import MarkovChain, clean_for_markov

if TYPE_CHECKING:
    import twitchio

    from core import Bot, Context


__all__ = ("Markov",)

log = prefixed_logger("🗯️")

MAX_STORED_MESSAGES: Final = 50_000
"""Only the latest messages are kept: older ones are deleted once a day, and the chain is rebuilt without them."""


class Markov(PersonalComponent):
    """Learn my chat's messages and make up new ones with ``!chatsays``.

    Only the text of human messages is stored (``markov_messages``), without who sent them.
    Commands, links and ``@mentions`` are left out (see `clean_for_markov`).
    """

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.chain: MarkovChain = MarkovChain()
        """Built from the stored messages when the module loads, and rebuilt daily after old ones are deleted."""

    @override
    async def component_load(self) -> None:
        self.prune_and_rebuild.start()
        await super().component_load()

    @override
    async def component_teardown(self) -> None:
        self.prune_and_rebuild.stop()
        await super().component_teardown()

    async def build_chain(self) -> None:
        """Build the chain from the stored messages, replacing the current one when it's done."""
        chain = MarkovChain()
        for content in await self.bot.pool.fetchcol_as(str, "SELECT content FROM markov_messages ORDER BY id"):
            chain.learn(content)
        self.chain = chain
        log.debug("Markov chain learned {} messages", len(chain))

    @loop(time=dt.time(hour=9, tzinfo=dt.UTC))
    async def prune_and_rebuild(self) -> None:
        """Keep only the latest `MAX_STORED_MESSAGES` messages and rebuild the chain from them.

        Runs once a day, at a time my stream is usually offline, and once when the module loads.
        """
        query = """
            DELETE FROM markov_messages
            WHERE id <= (SELECT id FROM markov_messages ORDER BY id DESC OFFSET $1 LIMIT 1)
        """
        await self.bot.pool.execute(query, MAX_STORED_MESSAGES)
        await self.build_chain()

    @prune_and_rebuild.before_loop
    async def build_on_load(self) -> None:
        """Build the chain when the module loads, without waiting for the daily run."""
        await self.build_chain()

    @commands.Component.listener(name="message")
    async def learn_message(self, message: twitchio.ChatMessage) -> None:
        """Store a human message from my chat and teach it to the chain."""
        if not self.is_human_dev_message(message):
            return
        content = clean_for_markov(message.text, self.bot.prefixes)
        if content is None:
            return
        await self.bot.pool.execute("INSERT INTO markov_messages (content) VALUES ($1)", content)
        self.chain.learn(content)

    @commands.cooldown(rate=1, per=30, key=commands.BucketType.channel)
    @commands.command(aliases=["markov"])
    async def chatsays(self, ctx: Context, *, word: str | None = None) -> None:
        """🗯️ Make up a chat message from what my chat said before (a Markov chain).

        The bot only remembers the text of chat messages, not who sent them, and only the latest 50,000 of them.
        Commands, links and @mentions aren't remembered.

        Parameters
        ----------
        word
            Optional, a word the message should have.

        Examples
        --------
        * ``!chatsays``
        * ``!chatsays Erm``
        """
        seed = next(iter(word.split()), None) if word is not None else None
        message = self.chain.generate(seed)
        if message is None:
            if seed is not None and len(self.chain) > 0:
                msg = f'Chat never said "{seed}".'
            else:
                msg = "Chat hasn't said enough for that yet."
            raise errors.RespondWithError(msg)
        await ctx.send(f"🗯️ {message}")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Markov(bot))
