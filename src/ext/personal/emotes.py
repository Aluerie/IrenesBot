# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Emote Management.

7TV, FFZ, BTTV.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Annotated, Any, override

from discord import Embed
from loguru import logger
from pydantic import Field
from twitchio.ext import commands

from core import PersonalComponent
from shared import clock
from shared.concepts import loop
from shared.models import api_model, parse_json
from utils import const

if TYPE_CHECKING:
    from enum import StrEnum

    from core import Bot, Context


__all__ = ("EmoteChecker",)


# --- API RESPONSES (only the fields we need) --------------------------------------------------------------------------


@api_model
class StvEmote:
    name: str


@api_model
class StvEmoteSet:
    emotes: list[StvEmote]


@api_model
class StvUser:
    """`GET https://7tv.io/v3/users/twitch/{twitch_id}`."""

    emote_set: StvEmoteSet


@api_model
class FfzEmote:
    name: str


@api_model
class FfzSet:
    emoticons: list[FfzEmote]


@api_model
class FfzRoomInfo:
    set_id: Annotated[int, Field(alias="set")]


@api_model
class FfzRoom:
    """`GET https://api.frankerfacez.com/v1/room/id/{twitch_id}`."""

    room: FfzRoomInfo
    sets: dict[str, FfzSet]


@api_model
class BttvEmote:
    code: str


@api_model
class BttvUser:
    """`GET https://api.betterttv.net/3/cached/users/twitch/{twitch_id}`."""

    channel_emotes: Annotated[list[BttvEmote], Field(alias="channelEmotes")]
    shared_emotes: Annotated[list[BttvEmote], Field(alias="sharedEmotes")]


class EmoteChecker(PersonalComponent):
    """Check if emotes from 3rd party services like 7TV, FFZ, BTTV are valid.

    Usable in case I remove an emote that is used in bot's responses.
    Bot will notify me that emote was used so I can make adjustments.
    """

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)

    @override
    async def component_load(self) -> None:
        self.check_emotes.start()
        await super().component_load()

    @override
    async def component_teardown(self) -> None:
        self.check_emotes.cancel()
        await super().component_teardown()

    async def send_error_embed(self, emotes_to_send: list[str], service: str, colour: int) -> None:
        """Send ping to developers that something is wrong with emote services."""
        embed = Embed(
            title=f"Problem with {service} emotes",
            description=(
                "Looks like the following emote(-s) are no longer present in the channel.\n"
                f"```\n{', '.join(emotes_to_send)}```"
            ),
            colour=colour,
        ).set_footer(text="but it was previously used for @IrenesBot emotes")
        await self.bot.notify_developers(embed=embed)

    async def cross_check_emotes(self, api_emotes: list[str], bot_emotes: type[StrEnum], color: int) -> None:
        """Cross check between emote list in `utils.const` and list from 3rd party emote service API."""
        emotes_to_send: list[str] = [e for e in bot_emotes if e not in api_emotes]

        log_prefix = "Checked 7TV, FFZ & BTTV emotes from 'const.py'"
        if emotes_to_send:
            await self.send_error_embed(emotes_to_send, bot_emotes.__name__, color)
            logger.debug(
                "{} - {} emotes are not in order: {}", log_prefix, len(emotes_to_send), ", ".join(emotes_to_send)
            )
        else:
            logger.debug("Checked 7TV, FFZ & BTTV emotes from 'const.py' - all seems good.")

    @loop(time=[dt.time(hour=5, minute=59)])
    async def check_emotes(self) -> None:
        """Task to check emotes."""
        if clock.utcnow().weekday() != 5:
            # simple way to make a task run once/week
            return

        broadcaster_id = const.UserID.Irene
        # SEVEN TV
        async with self.bot.session.get(f"https://7tv.io/v3/users/twitch/{broadcaster_id}") as resp:
            stv_user = parse_json(StvUser, await resp.read())
            stv_emote_list = [emote.name for emote in stv_user.emote_set.emotes]
            await self.cross_check_emotes(stv_emote_list, const.Stv, 0x3493EE)

        # FFZ
        async with self.bot.session.get(f"https://api.frankerfacez.com/v1/room/id/{broadcaster_id}") as resp:
            ffz_room = parse_json(FfzRoom, await resp.read())
            ffz_emote_list = [emote.name for emote in ffz_room.sets[str(ffz_room.room.set_id)].emoticons]
            await self.cross_check_emotes(ffz_emote_list, const.Ffz, 0x271F3E)

        # BTTV
        async with self.bot.session.get(f"https://api.betterttv.net/3/cached/users/twitch/{broadcaster_id}") as resp:
            bttv_user = parse_json(BttvUser, await resp.read())
            bttv_emote_list = [emote.code for emote in bttv_user.channel_emotes + bttv_user.shared_emotes]
            await self.cross_check_emotes(bttv_emote_list, const.Bttv, 0xD50014)

    @commands.command(aliases=["potatbotat"])
    async def potat(self, ctx: Context) -> None:
        """🥔 Show the @PotatBotat command that merges Irene's 7TV emote set with the Dota 2 hero emotes.

        Link to the tool: https://potat.app/help/mergeset.
        Using this command will trigger @PotatBotat automatically as it listens to other bots messages too.

        Examples
        --------
        .. twitch-chat::

           IreneStreamer: !potat
           IrenesBot: (#)mergeset 01FAQVCS500002EV4FV330P46A 01JS1XW1PAAKP34984FDYZVDR7 as:"Default but Dota 2"
        """
        await ctx.send(
            f'(#)mergeset {const.StvID.IRENE_EMOTE_SET} {const.StvID.DOTA_HEROES_EMOTE_SET} as:"Default but Dota 2"'
        )


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(EmoteChecker(bot))
