# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Info commands about Irene and the channel: links, setup, chat etiquette."""

from __future__ import annotations

from typing import TYPE_CHECKING

from twitchio.ext import commands

from core import PersonalComponent
from utils import const

if TYPE_CHECKING:
    from core import Bot, Context


__all__ = ("Socials",)


class Socials(PersonalComponent):
    """Info commands about Irene and the channel: links, setup, chat etiquette.

    Notes
    -----
    * Commands in this file are sorted alphabetically.
    """

    @commands.command()
    async def controller(self, ctx: Context) -> None:
        """🎮 Show Irene's controller.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !controller
           IrenesBot: Razer Wolverine V3 Tournament Edition Xbox Black
        """
        await ctx.send("Razer Wolverine V3 Tournament Edition Xbox Black")

    @commands.command()
    async def discord(self, ctx: Context) -> None:
        """💬 Show the link to Irene's Discord server.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !discord
           IrenesBot: discord discord.gg/K8FuDeP
        """
        await ctx.send(f"{const.Stv.discord} discord.gg/K8FuDeP")

    @commands.command()
    async def donate(self, ctx: Context) -> None:
        """💸 Show the link to Irene's donation page.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !donate
           IrenesBot: donationalerts.com/r/irene_adler__
        """
        await ctx.send("donationalerts.com/r/irene_adler__")  # cSpell: ignore donationalerts

    @commands.command()
    async def followage(self, ctx: Context) -> None:  # cSpell: ignore followage
        """📆 Show how long you've followed the channel.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !followage
           IrenesBot: Just click your name 4Head
        """
        # just a small joke to teach people
        await ctx.send("Just click your name 4Head")

    @commands.command()
    async def lurk(self, ctx: Context) -> None:
        """👀 Tell chat that you're lurking.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !lurk
           IrenesBot: @ChloeChatter is now lurking DankLurk Have fun donkHappy
        """
        await ctx.send(f"{ctx.chatter.mention} is now lurking {const.Stv.DankLurk} Have fun {const.Stv.donkHappy}")

    @commands.command()
    async def nomic(self, ctx: Context) -> None:
        """🔇 Point chat to the FAQ about why there's no mic.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !nomic
           IrenesBot: Please read info below the stream, specifically, FAQ
        """
        await ctx.send("Please read info below the stream, specifically, FAQ")

    @commands.command(aliases=["pcparts", "specs"])  # cSpell: ignore pcparts
    async def pc(self, ctx: Context) -> None:
        """🖥️ Show Irene's PC parts.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !pc
           IrenesBot: pcpartpicker.com/user/aluerie/saved/dY497P
        """
        await ctx.send("pcpartpicker.com/user/aluerie/saved/dY497P")  # cSpell: ignore pcpartpicker

    @commands.command()
    async def playlist(self, ctx: Context) -> None:
        """🎵 Show the link to Irene's Spotify playlist.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !playlist
           IrenesBot: open.spotify.com/playlist/7fVAcuDPLVAUL8555vy8Kz?si=b26cecab2cf24608
        """
        await ctx.send("open.spotify.com/playlist/7fVAcuDPLVAUL8555vy8Kz?si=b26cecab2cf24608")  # cSpell: ignore DPLVAUL

    @commands.command()
    async def vods(self, ctx: Context) -> None:
        """📼 Show the link to the YouTube archive of Irene's VODs.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !vods
           IrenesBot: youtube.com/@AluerieVODS/ Cinema
        """
        await ctx.send(f"youtube.com/@AluerieVODS/ {const.Stv.Cinema}")


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Socials(bot))
