# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Test 7TV features."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from ext.public.seven_tv import SevenTVPublic
from ext.public.seven_tv.base import swap_emotes
from shared.apis import stv
from utils import const, docs

if TYPE_CHECKING:
    from shared.apis.stv import PartialEmoteSet

pytest_plugins = ("pytest_asyncio",)


@pytest.fixture
async def stv_client() -> stv.StvClient:
    """7TV client fixture."""
    return stv.StvClient(bot_7tv_user_id=const.StvID.BOT)


@pytest.mark.asyncio
async def test_active_emote_set_by_broadcaster(stv_client: stv.StvClient) -> None:
    """Whether the client can properly fetch Irene's active emote set."""
    partial_emote_set = await stv_client.create_partial_user(const.UserID.Irene).fetch_active_emote_set()
    assert partial_emote_set.id == const.StvID.IRENE_EMOTE_SET


def test_commands_in_submodules_link_to_the_seven_tv_docs_page() -> None:
    """``!help`` links commands from the package's submodules (e.g. ``seven_tv.cycle``) to the 7TV docs page."""
    page = f"{docs.DOCS_URL}/public/seven_tv.html"
    assert docs.command_url(SevenTVPublic.stv_cycle_create) == f"{page}#command-7tv-cycle-create"
    assert docs.command_url(SevenTVPublic.add) == f"{page}#command-add"


class FakeEmoteSet:
    """An emote set in memory: emote id -> alias, with a capacity like 7TV's and emotes that refuse to be added."""

    def __init__(self, emotes: dict[str, str], *, capacity: int = 100, refuse: frozenset[str] = frozenset()) -> None:
        self.id = "set"
        self.emotes = dict(emotes)
        self.capacity = capacity
        self.refuse = refuse

    async def fetch_all_emotes(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(id=emote_id, alias=alias) for emote_id, alias in self.emotes.items()]

    async def remove_emote(self, emote_id: str) -> None:
        if self.emotes.pop(emote_id, None) is None:
            msg = "Emote was not found in set"
            raise stv.EmoteNotFoundError(msg)

    async def add_emote(self, emote_id: str, *, emote_alias: str | None = None) -> None:
        if emote_id in self.refuse:
            msg = "Invalid emote alias"
            raise stv.InvalidEmoteAliasError(msg)
        if len(self.emotes) >= self.capacity:
            msg = "Emote set is at full capacity"
            raise stv.UnsatisfyingResultError(msg)
        self.emotes[emote_id] = emote_alias or emote_id


async def swap(emote_set: FakeEmoteSet, remove: list[str], emote_id: str, alias: str | None = None) -> None:
    await swap_emotes(cast("PartialEmoteSet", emote_set), remove=remove, emote_id=emote_id, emote_alias=alias)


async def test_swap_emotes_frees_a_slot_in_a_full_set() -> None:
    """Cycling works in a full emote set: the old emote leaves before the new one comes in."""
    emote_set = FakeEmoteSet({"old": "OldAlias", "keep": "Keep"}, capacity=2)
    await swap(emote_set, ["old"], "new", "NewAlias")
    assert emote_set.emotes == {"keep": "Keep", "new": "NewAlias"}


async def test_swap_emotes_puts_removed_emotes_back_when_adding_fails() -> None:
    """A failed add leaves the emote set as it was, aliases included, and raises the add's error."""
    emote_set = FakeEmoteSet({"old1": "First", "old2": "Second"}, refuse=frozenset({"new"}))
    with pytest.raises(stv.InvalidEmoteAliasError):
        await swap(emote_set, ["old1", "old2"], "new")
    assert emote_set.emotes == {"old1": "First", "old2": "Second"}


async def test_swap_emotes_skips_emotes_already_gone() -> None:
    """Emotes that are no longer in the set (e.g. a streamer removed them by hand) don't stop the swap."""
    emote_set = FakeEmoteSet({"old": "Old"})
    await swap(emote_set, ["gone", "old"], "new")
    assert emote_set.emotes == {"new": "new"}
