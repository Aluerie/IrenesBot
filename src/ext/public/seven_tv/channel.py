# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Connecting a channel to 7TV: the bot as an editor, the emote set, the channel's editors and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from twitchio.ext import commands

from shared import globs
from utils import guards

from .base import (
    SevenTVBase,
    is_broadcaster_dev_or_editor,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("ChannelSetup",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


class ChannelSetup(SevenTVBase):
    """``!7tv editor``, ``!7tv emoteset``, ``!7tv editors`` and ``!7tv settings``."""

    ####################################################################################################################
    # 7TV EDITOR STATUS / ACCEPT
    ####################################################################################################################

    @stv.group(name="editor", invoke_fallback=True)
    async def stv_editor(self, ctx: Context) -> None:
        """Editor Group."""
        await ctx.group_default_response()

    @stv_editor.command(name="status", aliases=["check"])
    async def stv_editor_status(self, ctx: Context) -> None:
        """Show some debug information about state of 7TV editor request for the streamer."""
        await self.validate_editor_status(ctx)
        content = f"7tv editor invite is accepted and permissions are good {self.EMOTE}"
        await ctx.send(content)

    @stv_editor.command(name="guide")
    async def stv_editor_guide(self, ctx: Context) -> None:
        """Send a small guide on how to make the bot your 7TV editor.

        Practically a TL;DR of the "Attention" admonition from above.
        """
        content = (
            f"{globs.DIGITS[1]} Go to 7tv.app/settings/editors "
            f"{globs.DIGITS[2]} Add Editor > @IrenesBot, make sure 'Emote Sets > Manage' permission is given "
            f"{globs.DIGITS[3]} Use '{ctx.prefix}7tv editor accept' command to make the bot accept the editor role "
            f"{self.EMOTE}"
        )
        await ctx.send(content)

    @guards.is_broadcaster_or_dev()
    @stv_editor.command(name="accept")
    async def stv_editor_accept(self, ctx: Context) -> None:
        """Make the bot accept a pending 7TV editor request from the streamer.

        Invoking this command also makes the bot attach to your currently active 7tv emote set.
        Which is identical to performing ``!7tv emoteset attach`` with no arguments.
        """
        partial_user = ctx.bot.stv.create_partial_user(ctx.broadcaster.id)
        res = await partial_user.accept_editor()
        insert_response = await self.insert_into_stv_users(ctx.broadcaster.id)
        content = f"Just {res.lower()} your 7TV editor request; also {insert_response} {self.EMOTE}"
        await ctx.send(content)

    ####################################################################################################################
    # 7TV EMOTESET
    ####################################################################################################################

    @stv.group(name="emoteset", invoke_fallback=True)
    async def stv_emoteset(self, ctx: Context) -> None:
        """Emote Set Group."""
        await ctx.group_default_response()

    @guards.is_broadcaster_or_dev()
    @stv_emoteset.command(name="attach")
    async def stv_emoteset_attach(self, ctx: Context, emote_set_id: str | None = None) -> None:
        """Attach bot's 7tv features to the emote set.

        Parameters
        ----------
        emote_set_id
            Optional, 7TV emote set id for the bot to attach to.
            If not provided - the bot will attach to streamer's currently active emote set. Due to my laziness
            this doesn't accept emote set links, so please, copy only ID part form the emote set's URL.
        """
        insert_response = await self.insert_into_stv_users(ctx.broadcaster.id, emote_set_id=emote_set_id)
        await ctx.send(f"Successfully {insert_response}")

    @stv_emoteset.command(name="status")
    async def stv_emoteset_status(self, ctx: Context) -> None:
        """Show some debug information about currently attached 7tv emote set."""
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        await ctx.send(f"{emote_set!r} {self.EMOTE}")

    #########################################################################################################################
    # 7TV EDITORS
    #########################################################################################################################

    @commands.cooldown(rate=1, per=60, key=commands.BucketType.channel)
    @stv.command(name="editors", aliases=["mods"])
    async def stv_editors(self, ctx: Context) -> None:
        """Get 7tv editors for this broadcaster.

        Important lazy quirk! I'm having troubles setting up receiving automatic updates from 7tv for emote / editor
        updates. Currently the bot does NOT automatically fetch 7tv editors information for the streamers.
        So it does NOT automatically update the list of users who can use elevated 7tv commands (such as ``!7tv add``).

        However, this command does - it refreshes the list of 7tv list editors for the broadcaster in the database.
        So if a broadcaster adds/removes a 7tv editor - they should use this command.

        Hopefully, I solve this quirk in future (stop being lazy and at least make an hourly task or better yet solve my
        problems with 7tv websockets)

        This is lazy and it does not check 7tv editor permissions
        (e.g. it's possible to be a 7tv editor without having add/remove emote permissions),
        but I guess, it's safe to assume that 7tv editors are always allowed to add/remove emotes -
        so the bot will allow them to proxy-manage emotes.
        """
        partial_user = ctx.bot.stv.create_partial_user(ctx.broadcaster.id)
        editors = await partial_user.get_stv_mods()

        editor_ids = [editor["platformId"] for editor in editors]
        # Insert new editors
        query = "INSERT INTO stv_mods (broadcaster_id, editor_id) VALUES ($1, $2) ON CONFLICT DO NOTHING;"
        await self.bot.pool.executemany(query, [(ctx.broadcaster.id, editor_id) for editor_id in editor_ids])
        content = " \N{BULLET} ".join([editor["platformDisplayName"] or "unknown_user" for editor in editors])
        await ctx.send(f"{content} {self.EMOTE}")

        # Delete old editors
        query = "DELETE FROM stv_mods WHERE broadcaster_id = $1 AND editor_id <> ALL($2::text[])"
        await self.bot.pool.execute(query, ctx.broadcaster.id, editor_ids)

    #########################################################################################################################
    # 7TV USER SETTINGS
    #########################################################################################################################

    @stv.group(name="settings", invoke_fallback=True)
    async def stv_settings(self, ctx: Context) -> None:
        """Group command for `!7tv settings`.

        These commands manage 7tv settings channel points reward and related emotes.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()

    @is_broadcaster_dev_or_editor()
    @stv_settings.command(name="allow-common-words", aliases=["allowcommonwords"])  # cSpell: ignore: allowcommonwords
    async def stv_settings_allowcommonwords(self, ctx: Context, new_state: bool | None = None) -> None:  # ruff: ignore[boolean-type-hint-positional-argument]
        """Set whether common words are allowed to be emote aliases in this stream.

        Parameters
        ----------
        new_state
            Optional, boolean-like value, e.g. "yes", "no", "true", "false".
            If omitted, then the command will show current state of ``allow-common-words`` setting in the stream.
        """
        if new_state is None:
            # show status
            allow_common_words: bool = await self.select_allow_common_words(ctx.broadcaster.id)
            content = (
                f"Common words are {'allowed' if allow_common_words else 'not allowed'} "
                f"for 7tv emote aliases in this stream {self.EMOTE}"
            )
            await ctx.send(content)
            return

        # Set new_state
        query = "UPDATE stv_users SET allow_common_words = $1 WHERE broadcaster_id = $2;"
        await self.bot.pool.execute(query, new_state, ctx.broadcaster.id)
        await ctx.send(f"Changed allow-common-words setting to '{new_state!s}' {self.EMOTE}")
