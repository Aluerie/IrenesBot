# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Commands to manage 7TV emotes: add, rename, remove, replace and who added them."""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated

from twitchio.ext import commands

from shared import clock, errors
lazy from shared.apis.stv import PartialEmote

from .base import (
    SearchEmoteConverter,
    SevenTVBase,
    UserEmoteConverter,
    _is_broadcaster_dev_or_editor_predicate,
    is_broadcaster_dev_editor_or_adder,
    is_broadcaster_dev_or_editor,
    swap_emotes,
)

if TYPE_CHECKING:
    from core import Context


__all__ = ("EmoteCommands",)

stv = SevenTVBase.stv
"""The ``!7tv`` group, for the subcommands below."""


class OwnershipEnum(StrEnum):
    """Emote ownership enum."""

    broadcaster_dev_or_editor = "broadcaster_dev_or_editor"
    chatter = "chatter"


class EmoteCommands(SevenTVBase):
    """``!7tv add/rename/remove/replace/who-added``, and their shortcuts without ``!7tv``."""

    # --- 7TV EMOTE MANAGEMENT -----------------------------------------------------------------------------------------

    async def add_helper(self, ctx: Context, emote: PartialEmote, alias: str | None) -> None:
        """Add 7TV emote helper.

        Note that this doesn't use `self.emote_set_add_with_validations` because "!7tv add" commands are
        supposed to be restricted to the broadcaster, developer and 7tv editors only.
        """
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        await emote_set.add_emote(emote_id=emote.id, emote_alias=alias)
        await ctx.send(f"Added {await self.new_emote_name(emote, alias)} {self.EMOTE}")

    @is_broadcaster_dev_or_editor()
    @stv.command(name="add")
    async def stv_add(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, SearchEmoteConverter],
        alias: str | None = None,
    ) -> None:
        """✨ Add a 7TV emote to the channel, by link, ID or name.

        PS. This command also has a short version ``!add`` (so no need to type ``!7tv``).

        An emote name adds the most popular 7TV emote with that name, which might not be the one you mean:
        a link or an ID adds exactly that emote.

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.
        alias
            Optional, if provided then the emote will be added under this alias.

        Examples
        --------
        .. twitch-chat::
           :mods: BanHammer_Bea

           Irene_Adler__: !7tv add https://7tv.app/emotes/01FP8TR8G8000EJT2EVEY3JQTF SMH
           IrenesBot: Added SMH FeelsDankMan
           BanHammer_Bea: !add DinoDance
           IrenesBot: Added DinoDance FeelsDankMan
        """
        await self.add_helper(ctx, emote_id_link_or_name, alias)

    @is_broadcaster_dev_or_editor()
    @commands.command(name="add")
    async def add(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, SearchEmoteConverter],
        alias: str | None = None,
    ) -> None:
        """✨ Add a 7TV emote to the channel, by link, ID or name.

        Shortcut for ``!7tv add``. Consult the documentation for that command.
        """
        await self.add_helper(ctx, emote_id_link_or_name, alias)

    # --- 7TV VIEWER (OR POSSIBLE VIEWER) COMMANDS ---------------------------------------------------------------------

    async def validate_emote_ownership(self, ctx: Context, user_id: str, emote_id: str) -> OwnershipEnum:
        """Validate emote ownership.

        An emote is supposed to be managed by
        * broadcaster
        * developer
        * a person who added it in the first place.
        """
        try:
            await _is_broadcaster_dev_or_editor_predicate(ctx)
        except errors.NotAllowedError:
            pass
        else:
            return OwnershipEnum.broadcaster_dev_or_editor

        query = "SELECT requested_by FROM stv_cycle_emotes WHERE emote_id = $1 AND broadcaster_id = $2"
        requested_by: str | None = await self.bot.pool.fetchval(query, emote_id, ctx.broadcaster.id)
        if requested_by is None:
            msg = f"Invalid emote (probably not temporary one) {self.EMOTE}"
            raise errors.RespondWithError(msg)

        if requested_by != user_id:
            msg = f"You are not allowed to manage this emote {self.EMOTE}"
            raise errors.RespondWithError(msg)

        return OwnershipEnum.chatter

    async def rename_emote_worker(self, ctx: Context, emote: PartialEmote, alias: str) -> None:
        """Rename 7TV emote helper."""
        ownership_type = await self.validate_emote_ownership(ctx, ctx.chatter.id, emote.id)
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        if ownership_type == OwnershipEnum.chatter:
            # Need some validations since it's not an "elevated request"
            await self.validate_is_emote_alias_a_common_word(ctx.broadcaster.id, emote.id, alias)
        old_alias = await emote_set.fetch_emote_alias(emote.id)
        await emote_set.rename_emote(emote_id=emote.id, new_emote_alias=alias)
        await ctx.send(f"Renamed {old_alias} to {alias} {self.EMOTE}")

    @is_broadcaster_dev_editor_or_adder()
    @stv.command(name="rename")
    async def stv_rename(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter],
        new_alias: str,
    ) -> None:
        """✏️ Rename a 7TV emote in the channel.

        PS. This command also has a short version ``!rename`` (so no need to type ``!7tv``).

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.
        new_alias
            New emote alias with which the emote will be renamed.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv rename smh SMH
           IrenesBot: Renamed smh to SMH FeelsDankMan
        """
        await self.rename_emote_worker(ctx, emote_id_link_or_name, new_alias)

    @is_broadcaster_dev_editor_or_adder()
    @commands.command(name="rename")
    async def rename(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter],
        new_alias: str,
    ) -> None:
        """✏️ Rename a 7TV emote in the channel.

        Shortcut for ``!7tv rename``. Consult the documentation for that command.
        """
        await self.rename_emote_worker(ctx, emote_id_link_or_name, new_alias)

    async def remove_emote_worker(self, ctx: Context, emote: PartialEmote) -> None:
        """Remove 7TV emote helper."""
        await self.validate_emote_ownership(ctx, ctx.chatter.id, emote.id)
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        alias = await emote_set.fetch_emote_alias(emote.id)
        await emote_set.remove_emote(emote_id=emote.id)
        await self.delete_from_cycle_emotes(emote.id, emote_set.id)
        await ctx.send(f"Removed {alias} {self.EMOTE}")

    @is_broadcaster_dev_editor_or_adder()
    @stv.command(name="remove")
    async def stv_remove(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter],
    ) -> None:
        """🗑️ Remove a 7TV emote from the channel.

        PS. This command also has a short version ``!remove`` (so no need to type ``!7tv``).

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.

        Examples
        --------
        .. twitch-chat::

           Irene_Adler__: !7tv remove DinoDance
           IrenesBot: Removed DinoDance FeelsDankMan
        """
        await self.remove_emote_worker(ctx, emote_id_link_or_name)

    @is_broadcaster_dev_editor_or_adder()
    @commands.command(name="remove")
    async def remove(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter],
    ) -> None:
        """🗑️ Remove a 7TV emote from the channel.

        Shortcut for ``!7tv remove``. Consult the documentation for that command.
        """
        await self.remove_emote_worker(ctx, emote_id_link_or_name)

    async def replace_emote_worker(self, ctx: Context, emote: PartialEmote, alias: str | None) -> None:
        """Replace 7TV emote helper."""
        # Validate it's been 10 minutes
        query = """
            SELECT emote_id, added_at
            FROM stv_cycle_emotes
            WHERE broadcaster_id = $1 AND requested_by = $2
            ORDER BY added_at DESC
            LIMIT 1
        """
        row = await self.bot.pool.fetchrow(query, ctx.broadcaster.id, ctx.chatter.id)
        if row is None:
            msg = f"It seems you have not added any emotes yet {self.EMOTE}"
            raise errors.RespondWithError(msg)
        if clock.utcnow() - row["added_at"] > dt.timedelta(minutes=10):
            msg = f"It's been more than 10 minutes, I don't allow replacing after so long {self.EMOTE}"
            raise errors.RespondWithError(msg)

        await self.run_add_emote_validators(emote_id=emote.id, broadcaster_id=ctx.broadcaster.id, emote_alias=alias)
        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        async with self.cycle_locks[ctx.broadcaster.id]:
            await swap_emotes(emote_set, remove=[row["emote_id"]], emote_id=emote.id, emote_alias=alias)
            query = """
                UPDATE stv_cycle_emotes
                SET emote_id = $1
                WHERE broadcaster_id = $2 AND emote_id = $3 AND requested_by = $4;
            """
            await self.bot.pool.execute(query, emote.id, ctx.broadcaster.id, row["emote_id"], ctx.chatter.id)
        await ctx.send(f"Replaced your last emote with {await self.new_emote_name(emote, alias)} {self.EMOTE}")

    @is_broadcaster_dev_editor_or_adder()
    @stv.command(name="replace")
    async def stv_replace(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, SearchEmoteConverter],
        alias: str | None = None,
    ) -> None:
        """🔁 Swap the emote you added with a reward in the last 10 minutes for another one, for free.

        If a user who added the emote decides that they want to add a different emote -
        they can replace it with this command.
        For example, if in their redemption they typed "smh", but the bot added some uninteresting version of "smh" -
        they can use ``!replace <some-cool-emote-id>`` without spending any points.
        To prevent abuse, this command only allows replacing your most recent emote request if it was done within
        10 minutes of it. You don't name the emote to replace: the bot knows your most recent one.
        Give the new emote as a link or an ID: a name searches 7TV again and finds the same most popular emote,
        so ``!replace smh`` after the redemption added the wrong "smh" changes nothing.

        PS. This command also has a short version ``!replace`` (so no need to type ``!7tv``).

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.
        alias
            Optional, if provided then the emote will be added under this alias.

        Examples
        --------
        .. twitch-chat::

           @reward Add 7TV emote (limited slots, old cycle out) (10)
           tobi_ttv: smh
           IrenesBot: Added smh, cycled out catJAM FeelsDankMan
           tobi_ttv: !replace 01F6R50PYR0004V0XPDH2CKXCH
           IrenesBot: Replaced your last emote with DuckSmh FeelsDankMan
        """
        await self.replace_emote_worker(ctx, emote_id_link_or_name, alias)

    @is_broadcaster_dev_editor_or_adder()
    @commands.command(name="replace")
    async def replace(
        self,
        ctx: Context,
        emote_id_link_or_name: Annotated[PartialEmote, SearchEmoteConverter],
        alias: str | None = None,
    ) -> None:
        """🔁 Swap the emote you added with a reward in the last 10 minutes for another one, for free.

        Shortcut for ``!7tv replace``. Consult the documentation for that command.
        """
        await self.replace_emote_worker(ctx, emote_id_link_or_name, alias)

    # --- SOME MODERATION RELATED --------------------------------------------------------------------------------------

    async def get_who_added(self, ctx: Context, emote: PartialEmote) -> None:
        """Get username of who added the emote via channel redemption."""
        query = "SELECT requested_by FROM stv_cycle_emotes WHERE broadcaster_id = $1 AND emote_id = $2"
        user_id: str | None = await self.bot.pool.fetchval(query, ctx.broadcaster.id, emote.id)
        if user_id is not None:
            user = await self.bot.fetch_user(id=user_id)
            if user is None:
                msg = f"Could not find the user who added it (did they delete their account?) {self.EMOTE}"
                raise errors.RespondWithError(msg)
            await ctx.send(f"Temp emote: it was added by {user.display_name} {self.EMOTE}")
            return

        emote_set = await self.select_emote_set(ctx.broadcaster.id)
        added_by = await emote_set.get_emote_added_by(emote.id)
        display_name = await self.bot.stv.get_display_name_by_stv_id(added_by)
        await ctx.send(f"Permanent emote: it was added by {display_name} {self.EMOTE}")

    @stv.command(name="who-added", aliases=["whoadded"])  # cSpell: words: whoadded
    async def stv_who_added(
        self, ctx: Context, emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter]
    ) -> None:
        """🕵️ Show who added an emote with a channel points reward.

        PS. This command also has a short version ``!who-added`` (so no need to type ``!7tv``).

        Parameters
        ----------
        emote_id_link_or_name
            is supposed to be an emote identifier:

            * emote link (any link containing its ID, e.g. emote link or its CDN-link),
            * emote ID (characters sequence after the last "/" in the emote link)
            * or emote name that the bot will use to search the desired emote globally across 7TV.

        Examples
        --------
        .. twitch-chat::

           amara_xo: !who-added DinoDance
           IrenesBot: Temp emote: it was added by amara_xo FeelsDankMan
           FelixTheCat9: !who-added Erm
           IrenesBot: Permanent emote: it was added by Irene_Adler__ FeelsDankMan
        """
        await self.get_who_added(ctx, emote_id_link_or_name)

    @commands.command(name="who-added", aliases=["whoadded"])
    async def who_added(self, ctx: Context, emote_id_link_or_name: Annotated[PartialEmote, UserEmoteConverter]) -> None:
        """🕵️ Show who added an emote with a channel points reward.

        Shortcut for ``!7tv who-added``. Consult the documentation for that command.
        """
        await self.get_who_added(ctx, emote_id_link_or_name)
