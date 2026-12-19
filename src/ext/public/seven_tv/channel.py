# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Connecting a channel to 7TV: the bot as an editor, the emote set, the channel's editors and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from twitchio.ext import commands

from shared import globs
from shared.concepts import loop
from utils import guards
lazy from shared.apis.stv import Editor

from .base import (
    SevenTVBase,
    is_broadcaster_dev_or_editor,
    log,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("ChannelSetup",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


class ChannelSetup(SevenTVBase):
    """``!7tv editor``, ``!7tv emoteset``, ``!7tv editors`` and ``!7tv settings``."""

    # --- 7TV EDITOR STATUS / ACCEPT -----------------------------------------------------------------------------------

    @stv.group(name="editor", invoke_fallback=True)
    async def stv_editor(self, ctx: Context) -> None:
        """🧩 Commands about making the bot your 7TV editor."""
        await ctx.group_default_response()

    @stv_editor.command(name="status", aliases=["check"])
    async def stv_editor_status(self, ctx: Context) -> None:
        """🩺 Check that the bot is your 7TV editor, with the permissions it needs.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv editor status
           IrenesBot: 7tv editor invite is accepted and permissions are good FeelsDankMan
        """
        await self.validate_editor_status(ctx)
        content = f"7tv editor invite is accepted and permissions are good {self.EMOTE}"
        await ctx.send(content)

    @stv_editor.command(name="guide")
    async def stv_editor_guide(self, ctx: Context) -> None:
        """📘 Show a short guide on how to make the bot your 7TV editor.

        Practically a TL;DR of the "Attention" admonition from above.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv editor guide
           IrenesBot: 1️⃣ Go to 7tv.app/settings/editors 2️⃣ Add Editor > @IrenesBot, make sure 'Emote Sets > Manage'
              permission is given 3️⃣ Use '!7tv editor accept' command to make the bot accept the editor role
              FeelsDankMan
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
        """🤝 Make the bot accept your pending 7TV editor request.

        Invoking this command also makes the bot attach to your currently active 7tv emote set.
        Which is identical to performing ``!7tv emoteset attach`` with no arguments.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv editor accept
           IrenesBot: Just accepted your 7TV editor request; also linked bot's 7tv features to your 'Irene's emotes'
              emote set (01HKQ8X3Z8000A6WZ1V6Y0DZCE) FeelsDankMan
        """
        partial_user = ctx.bot.stv.create_partial_user(ctx.broadcaster.id)
        res = await partial_user.accept_editor()
        insert_response = await self.insert_into_stv_users(ctx.broadcaster.id)
        content = f"Just {res.lower()} your 7TV editor request; also {insert_response}"
        await ctx.send(content)

    # --- 7TV EMOTESET -------------------------------------------------------------------------------------------------

    @stv.group(name="emoteset", invoke_fallback=True)
    async def stv_emoteset(self, ctx: Context) -> None:
        """🧩 Commands about the 7TV emote set the bot manages."""
        await ctx.group_default_response()

    @guards.is_broadcaster_or_dev()
    @stv_emoteset.command(name="attach")
    async def stv_emoteset_attach(self, ctx: Context, emote_set_id: str | None = None) -> None:
        """📎 Attach the bot's 7TV features to an emote set, your active one by default.

        Parameters
        ----------
        emote_set_id
            Optional, 7TV emote set id for the bot to attach to.
            If not provided - the bot will attach to streamer's currently active emote set. Due to my laziness
            this doesn't accept emote set links, so please, copy only ID part form the emote set's URL.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv emoteset attach
           IrenesBot: Successfully linked bot's 7tv features to your 'Irene's emotes' emote set
              (01HKQ8X3Z8000A6WZ1V6Y0DZCE) FeelsDankMan
        """
        insert_response = await self.insert_into_stv_users(ctx.broadcaster.id, emote_set_id=emote_set_id)
        await ctx.send(f"Successfully {insert_response}")

    @stv_emoteset.command(name="status")
    async def stv_emoteset_status(self, ctx: Context) -> None:
        """🔍 Show which 7TV emote set the bot's 7TV features are attached to.

        Examples
        --------
        .. twitch-chat::

           zoe_zzz: !7tv emoteset status
           IrenesBot: Attached to the 'Irene's emotes' emote set: 7tv.app/emote-sets/01HKQ8X3Z8000A6WZ1V6Y0DZCE
              FeelsDankMan
        """
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        info = await emote_set.fetch_info()
        await ctx.send(f"Attached to the '{info.name}' emote set: 7tv.app/emote-sets/{emote_set.id} {self.EMOTE}")

    # --- 7TV EDITORS --------------------------------------------------------------------------------------------------

    async def refresh_stv_editors(self, broadcaster_id: str) -> list[Editor]:
        """Fetch the broadcaster's 7TV editors and store them in ``stv_mods``, the list editors-only commands check.

        Every Twitch account an editor linked to 7TV is stored, so they can use the commands from any of them.
        """
        editors = await self.bot.stv.create_partial_user(broadcaster_id).fetch_editors()
        editor_ids = [twitch_id for editor in editors for twitch_id in editor.twitch_ids]
        query = "INSERT INTO stv_mods (broadcaster_id, editor_id) VALUES ($1, $2) ON CONFLICT DO NOTHING;"
        await self.bot.pool.executemany(query, [(broadcaster_id, editor_id) for editor_id in editor_ids])
        query = "DELETE FROM stv_mods WHERE broadcaster_id = $1 AND editor_id <> ALL($2::text[])"
        await self.bot.pool.execute(query, broadcaster_id, editor_ids)
        return editors

    @loop(hours=1)
    async def refresh_all_stv_editors(self) -> None:
        """Refresh the 7TV editors of every channel attached to an emote set.

        7TV doesn't tell the bot when editors change, so this is how editors added or removed on 7TV
        get or lose access to editors-only commands, within an hour.
        """
        for (broadcaster_id,) in await self.bot.pool.fetch("SELECT broadcaster_id FROM stv_users"):
            try:
                await self.refresh_stv_editors(broadcaster_id)
            except Exception:  # ruff: ignore[blind-except], one broken channel must not stop the others
                # e.g. the streamer unlinked their Twitch from 7TV; the next refresh tries again
                log.exception("Failed to refresh the 7TV editors of broadcaster {}", broadcaster_id)

    @commands.cooldown(rate=1, per=60, key=commands.BucketType.channel)
    @stv.command(name="editors", aliases=["mods"])
    async def stv_editors(self, ctx: Context) -> None:
        """👥 Show your channel's 7TV editors, and refresh the bot's list of them.

        The bot refreshes this list every hour, so editors added or removed on 7TV get or lose access to the
        elevated 7tv commands (such as ``!7tv add``) within an hour. This command refreshes it right away.

        This is lazy and it does not check 7tv editor permissions
        (e.g. it's possible to be a 7tv editor without having add/remove emote permissions),
        but I guess, it's safe to assume that 7tv editors are always allowed to add/remove emotes -
        so the bot will allow them to proxy-manage emotes.

        Examples
        --------
        .. twitch-chat::

           omar_t: !7tv editors
           IrenesBot: Irene_Adler__ • Maria_B • alexx_99 FeelsDankMan
        """
        editors = await self.refresh_stv_editors(ctx.broadcaster.id)
        content = " \N{BULLET} ".join(editor.name for editor in editors)
        await ctx.send(f"{content} {self.EMOTE}")

    # --- 7TV USER SETTINGS --------------------------------------------------------------------------------------------

    @stv.group(name="settings", invoke_fallback=True)
    async def stv_settings(self, ctx: Context) -> None:
        """🧩 Commands for the bot's 7TV settings in this channel.

        These commands manage 7tv settings channel points reward and related emotes.

        Without a subcommand this lists subcommands.
        """
        await ctx.group_default_response()

    @is_broadcaster_dev_or_editor()
    @stv_settings.command(name="allow-common-words", aliases=["allowcommonwords"])  # cSpell: ignore: allowcommonwords
    async def stv_settings_allowcommonwords(self, ctx: Context, new_state: bool | None = None) -> None:  # ruff: ignore[boolean-type-hint-positional-argument]
        """💬 Set whether common words can be emote aliases in this channel.

        Parameters
        ----------
        new_state
            Optional, boolean-like value, e.g. "yes", "no", "true", "false".
            If omitted, then the command will show current state of ``allow-common-words`` setting in the stream.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           BanHammer_Bea: !7tv settings allow-common-words
           IrenesBot: Common words are not allowed for 7tv emote aliases in this stream FeelsDankMan
           Irene_Adler__: !7tv settings allow-common-words yes
           IrenesBot: Changed allow-common-words setting to 'True' FeelsDankMan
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
