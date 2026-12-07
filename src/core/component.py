# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Component."""

from __future__ import annotations

from typing import TYPE_CHECKING

from twitchio.ext import commands

from shared import errors
from utils import const

if TYPE_CHECKING:
    import twitchio

    from . import Bot, Context


__all__ = (
    "Component",
    "DevComponent",
    "PersonalComponent",
)


class ComponentBase(commands.Component):
    """Base component to use within IreBot."""

    def __init__(self, bot: Bot) -> None:
        self.bot: Bot = bot

    def is_dev(self, user_id: str) -> bool:
        """Check whether the user is a bot owner."""
        return user_id == self.bot.owner_id


class Component(ComponentBase):
    """Component."""


class PersonalComponent(ComponentBase):
    """Base component to use for personal components.

    Features in personal components are only available in Irene's main and secondary twitch channels.
    """

    @commands.Component.guard()
    def guard_dev_channel(self, ctx: Context) -> bool:
        """Silently block the commands outside Irene's channel.

        A component guard runs before cooldowns, so a blocked call doesn't use a cooldown token.
        """
        if self.is_dev(ctx.broadcaster.id):
            return True
        msg = "Command is not allowed anywhere except Irene's channel"
        raise errors.NotAllowedError(msg, policy=errors.SILENT)

    def is_human_dev_message(self, message: twitchio.ChatMessage) -> bool:
        """Check that a message has text, was sent in the developer's channel and was not sent by a known bot."""
        return (
            self.is_dev(message.broadcaster.id)
            and bool(message.text)
            and message.chatter.name not in const.BotsLowerName
        )


class DevComponent(ComponentBase):
    """Base component to use for developer components.

    Double-ensures that commands have owner-only check.
    """

    @commands.Component.guard()
    def guard_dev_chatter(self, ctx: Context) -> bool:
        """Block the commands for everybody except Irene.

        A component guard runs before cooldowns, so a blocked call doesn't use a cooldown token.
        """
        if self.is_dev(ctx.chatter.id):
            return True
        msg = f"Command is not allowed by anybody else except Irene {const.Ffz.peepoPolice}"
        if self.is_dev(ctx.broadcaster.id):
            raise errors.NotAllowedError(msg)
        raise errors.NotAllowedError(msg, policy=errors.SILENT)
