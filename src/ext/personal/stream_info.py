# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Stream information: title, game, markers, ads, uptime, current song."""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
from typing import TYPE_CHECKING, Any, TypedDict

import twitchio
from twitchio.ext import commands

from config import env
from core import PersonalComponent
from shared import clock
from shared.concepts import loop
from utils import const, guards

if TYPE_CHECKING:
    from core import Bot, Context

    class Tracked(TypedDict):
        game: str
        title: str
        game_dt: dt.datetime
        title_dt: dt.datetime


__all__ = ("StreamInformation",)


# specific exception so I can use shortcuts over typing full names
GAME_KEYWORDS = {
    "dota": "Dota 2",
    "er": "Elden Ring",
    "sk": "Sekiro",
    "hk": "Hollow Knight",
    "ss": "Hollow Knight: Silksong",
    "mom": "With Your Mom's Tits",
    "dev": "Software and Game Development",
    "code": "Software and Game Development",
}


class StreamInformation(PersonalComponent):
    """Commands about the stream itself.

    * Show or edit the stream title and game, replicating the "Edit Stream Information" window
    * Announce title and game changes in chat, and mark game changes with stream markers
    * Run or snooze ads, shout out other streamers
    * Show the uptime and the song that's playing
    """

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)

        self.game: str = "idk"
        self.game_dt: dt.datetime = clock.utcnow() - dt.timedelta(hours=1)
        self.title: str = "idk"
        self.title_dt: dt.datetime = clock.utcnow() - dt.timedelta(hours=1)
        self.yt_music_on: asyncio.Event = asyncio.Event()

        self.start_tracking.start()

    @loop(count=1)
    async def start_tracking(self) -> None:
        """Start tracking my channel info.

        Unfortunately, twitch eventSub payloads for channel update events do not have before/after and
        do not say what exactly changed, they just send newest `twitchio.ChannelUpdate` payload.

        This is why we need to track the past ourselves.
        """
        channel_info = await self.bot.create_partialuser(self.bot.owner_id).fetch_channel_info()
        self.game = channel_info.game_name
        self.title = channel_info.title

    @commands.command(name="game", aliases=["category"])
    async def game_command(self, ctx: Context, *, game_name: str | None = None) -> None:
        """🎮 Show the stream's game, or change it.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !game
           IrenesBot: Sekiro DankDolmes
           IreneStreamer: !game er
           IrenesBot: Changed game to "Elden Ring" DankMods
        """
        if game_name is None:
            # 1. No argument
            # respond with current game name the channel is playing
            channel_info = await ctx.broadcaster.fetch_channel_info()
            game_name = channel_info.game_name or "No game category"
            await ctx.send(f"{game_name} {const.Stv.DankDolmes}")
            return

        # 2. Argument "game_name" is provided
        # Set the game to it
        if not ctx.chatter.moderator:
            # a. non-mod case
            await ctx.send(f"Only moderators are allowed to change game name {const.Ffz.peepoPolice}")
            return

        if game_name.lower() == "clear":
            # b. A keyword to clear the game category, sets it uncategorized
            self.game_dt = clock.utcnow()
            await ctx.broadcaster.modify_channel(game_id="0")
            await ctx.send(f'Set game to "No game category" {const.Stv.uuh}')
            return

        # c. specified game
        game_name = GAME_KEYWORDS.get(game_name, game_name)

        game = next(iter(await self.bot.fetch_games(names=[game_name])), None)
        if not game:
            await ctx.send(f"Couldn't find any games with such a name {const.Stv.How2Read}")
            return

        self.game_dt = clock.utcnow()
        await ctx.broadcaster.modify_channel(game_id=game.id)
        await ctx.send(f'Changed game to "{game.name}" {const.Stv.DankMods}')
        return

    async def update_title(self, broadcaster: twitchio.PartialUser, title: str) -> None:
        """Update broadcaster's stream title."""
        self.title_dt = clock.utcnow()
        await broadcaster.modify_channel(title=title)

    @commands.group(name="title", invoke_fallback=True)
    async def title_group(self, ctx: Context, *, title: str = "") -> None:
        """🏷️ Show the stream's title, or change it.

        Everybody can see the title. Moderators change it by adding the new one after the command,
        like ``!title set``.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !title
           IrenesBot: Sekiro All Unique Bosses, sword based ✨
           IreneStreamer: !title Elden Ring blind first playthrough
           IrenesBot: donkHappy Changed title to "Elden Ring blind first playthrough"
        """
        if not title:
            # 1. No argument
            # respond with current game name the channel is playing
            channel_info = await ctx.broadcaster.fetch_channel_info()
            await ctx.send(channel_info.title)
        # 2. Argument "title" is provided
        elif not ctx.chatter.moderator:
            # a. non-mod case: give a warning for the chatter
            await ctx.send(f"Only moderators are allowed to change title {const.Ffz.peepoPolice}")
        else:
            # b. mod case: actually update the title
            await self.update_title(ctx.broadcaster, title=title)
            await ctx.send(f'{const.Stv.donkHappy} Changed title to "{title}"')

    @commands.is_moderator()
    @title_group.command(name="set")
    async def title_set(self, ctx: Context, *, title: str) -> None:
        """✏️ Change the stream's title.

        Examples
        --------
        .. twitch-chat::

           BobModerator: !title set Elden Ring blind first playthrough
           IrenesBot: donkHappy Set title to "Elden Ring blind first playthrough"
        """
        await self.update_title(ctx.broadcaster, title=title)
        await ctx.send(f'{const.Stv.donkHappy} Set title to "{title}"')

    @commands.Component.listener(name="channel_update")
    async def channel_update(self, update: twitchio.ChannelUpdate) -> None:
        """Channel Info (game, title, etc) got updated."""
        if not self.is_dev(update.broadcaster.id):
            return

        now = clock.utcnow()
        # time check is needed so we don't repeat notification that comes from !game !title commands.

        if self.game != update.category_name:
            new_category = update.category_name or "No category"
            if (now - self.game_dt).seconds > 15:
                # time condition so the bot doesn't announce changes done via !game command
                await update.respond(f'{const.Stv.donkDetective} Game was changed to "{new_category}"')

            if self.bot.is_online(update.broadcaster.id):
                with contextlib.suppress(twitchio.HTTPException):
                    await update.broadcaster.create_stream_marker(
                        token_for=const.UserID.Irene, description=f"Game: {new_category}"
                    )

        if self.title != update.title and (now - self.title_dt).seconds > 15:
            # time condition so the bot doesn't announce changes done via !title command
            await update.respond(f'{const.Stv.DankThink} Title was changed to "{update.title}"')

        self.game = update.category_name
        self.title = update.title

    @guards.is_online()
    @commands.cooldown(rate=1, per=60, key=commands.BucketType.channel)
    @commands.command()
    async def marker(self, ctx: Context, description: str) -> None:
        """📍 Mark this moment of the stream, to find it in the VOD later.

        Stream marker is a just a timestamp to mark in Twitch.tv Video Highlighter.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !marker Isshin
           IrenesBot: Successfully created a marker. DankApprove
        """
        await ctx.broadcaster.create_stream_marker(token_for=const.UserID.Irene, description=description)
        await ctx.send(f"Successfully created a marker. {const.Stv.DankApprove}")

    @commands.group(name="ads", aliases=["ad", "commercial"])
    async def ads_group(self, ctx: Context) -> None:
        """🧩 Commands for the stream's ads."""

    @ads_group.command(name="start", aliases=["run"])
    async def ads_start(self, ctx: Context, length: int = 180) -> None:
        """📺 Run ads now.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !ads start
           IrenesBot: Running ads in 3 2 1 (if possible)
        """
        await ctx.broadcaster.start_commercial(length=length)
        await ctx.send("Running ads in 3 2 1 (if possible)")

    @ads_group.command(name="snooze")
    async def ads_snooze(self, ctx: Context) -> None:
        """😴 Snooze the next ad.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !ads snooze
           IrenesBot: Snoozing next ad for 5 min DankApprove
        """
        await ctx.broadcaster.snooze_next_ad()
        await ctx.send(f"Snoozing next ad for 5 min {const.Stv.DankApprove}")

    @guards.is_online()
    @commands.is_moderator()
    @commands.command(aliases=["so"])
    async def shoutout(self, ctx: Context, user: twitchio.User) -> None:
        """📢 Give a Twitch shoutout to a streamer.

        Examples
        --------
        .. twitch-chat::

           BobModerator: !so @CharlotteChatter
           @system IrenesBot gave a shoutout to CharlotteChatter
        """
        await ctx.broadcaster.send_shoutout(to_broadcaster=user.id, moderator=const.UserID.Bot)

    async def check_youtube_music(self) -> None:
        """Wait if StreamerBot responds to the message indicating that I'm probably listening to YT Music atm."""

        async def predicate(payload: twitchio.ChatMessage) -> bool:  # ruff: ignore[unused-async]
            """Check whether the message is likely to be a response from StreamerBot !song request functionality.

            * They are sent by @IrenesBot
            * All such messages should start with `dankJAM`.
            """
            return payload.chatter.id == const.UserID.Bot and payload.text.startswith(const.Stv.YouTube)

        try:
            _: twitchio.ChatMessage = await self.bot.wait_for("message", predicate=predicate, timeout=5.0)
        except TimeoutError:
            return
        else:
            self.yt_music_on.set()

    async def check_spotify(self, ctx: Context) -> None:
        """Check irene's spotify status, if there is none - it tries to wait for YT Music status."""
        url = f"https://spotify.aidenwallis.co.uk/u/{env.SPOTIFY_AIDENWALLIS}"
        async with self.bot.session.get(url) as resp:
            resp_text = await resp.text()

        if not resp.ok:
            await ctx.send(
                f"{const.Stv.Spotify} Irene needs to login + authorize for the tool to work {const.Stv.dankFix}"
            )
            return

        if resp_text.startswith("Error:"):
            # not sure how else to handle "Error: Request failed with status code 429" and such
            # if this keeps happening - we can scrape the overlay page for the song title / artist lol;
            # but we need selenium bcs the text is generated by JavaScript which is extremely over
            # the top to include as dependency for this
            # f"https://nowplaying.aidenwallis.co.uk/{env.SPOTIFY_AIDENWALLIS}"
            await ctx.send(
                f"{const.Stv.Spotify} {resp_text} {const.Stv.DankThink} "
                "You can probably look the song title on the screen in one of the corners."
            )
            return

        # Sometimes it's `"No song playing"`, sometimes it's `"No song playing."` with a dot hence `in resp_text`.
        if "No song playing" in resp_text:
            # In this case we should probably check whether
            # StreamerBot with YouTube Music Song Request functionality is active

            try:
                async with asyncio.timeout(5.0):
                    await self.yt_music_on.wait()
            except TimeoutError:
                # No YT Music
                await ctx.send(f"{const.Stv.Spotify} No song playing {const.Stv.donkJam}")
                return
            else:
                # Yes YT Music
                return

        await ctx.send(f"{const.Stv.Spotify} {resp_text} {const.Stv.donkJam}")

    # @commands.cooldown(rate=1, per=10, key=commands.BucketType.channel)
    @commands.command()
    async def song(self, ctx: Context) -> None:
        """🎶 Show the song playing on Spotify.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !song
           IrenesBot: Spotify Daft Punk - Something About Us donkJam
        """
        self.yt_music_on.clear()
        await asyncio.gather(
            self.check_spotify(ctx),
            self.check_youtube_music(),
        )

    @commands.command()
    async def uptime(self, ctx: Context) -> None:
        """⏱️ Show how long the stream has been live.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !uptime
           IrenesBot: 3 hours 12 minutes peepoDapper
        """
        stream = next(iter(await self.bot.fetch_streams(user_ids=[ctx.broadcaster.id])), None)
        if stream is None:
            await ctx.send(f"Stream is offline {const.Bttv.Offline}")
        else:
            uptime = clock.utcnow() - stream.started_at
            await ctx.send(f"{clock.human_timedelta(uptime)} {const.Stv.peepoDapper}")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(StreamInformation(bot))
