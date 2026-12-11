# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Test 7TV features."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast

import aiohttp
import pytest
import seven_tv_events

from ext.public.seven_tv import SevenTVPublic
from ext.public.seven_tv.base import Reward, swap_emotes
from ext.public.seven_tv.live import EmoteSetWatcher
from ext.public.seven_tv.page import ChannelPage, CycleEmoteRow
from ext.public.seven_tv.stats import emotes_in_message, fit_into_message
from shared.apis import stv
from utils import const, docs

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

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


LEGACY_SET_ID = "62cdd34e72a832540de95857"
"""An emote set ID in the legacy hex form, as old ``stv_users`` rows may store it; events use its ULID form."""
SET_ULID = "01G7T02T5G00075A1JAG6YJP2Q"


def emote_set_update(emote_set_id: str, actor_id: str, *, pulled: bool = True) -> seven_tv_events.Dispatch:
    """An ``emote_set.update`` dispatch shaped like the live server's, with one emote added or removed."""
    change = {"key": "emotes", "index": 0, "type": "object"}
    emote = {"id": "01F6QA1VM800015Y8FNQBCV8PA", "name": "apuBand"}
    body: dict[str, object] = {"id": emote_set_id, "kind": 3, "actor": {"id": actor_id, "username": "someone"}}
    body["pulled" if pulled else "pushed"] = [{**change, "old_value" if pulled else "value": emote}]
    return seven_tv_events.Dispatch.from_json({"type": "emote_set.update", "body": body})


@pytest.fixture
async def watcher() -> AsyncIterator[tuple[EmoteSetWatcher, list[str]]]:
    """A watcher that isn't connected (subscriptions just queue up), and the emote set IDs it reported."""
    removed: list[str] = []

    async def on_emotes_removed(emote_set_id: str) -> None:
        removed.append(emote_set_id)

    async def on_stopped(_: Exception) -> None:
        pass

    async with aiohttp.ClientSession() as session:
        watcher = EmoteSetWatcher(
            session=session,
            bot_stv_id=const.StvID.BOT,
            on_emotes_removed=on_emotes_removed,
            on_stopped=on_stopped,
        )
        await watcher.watch([LEGACY_SET_ID])
        yield watcher, removed


async def test_watcher_reports_emotes_removed_by_others(watcher: tuple[EmoteSetWatcher, list[str]]) -> None:
    """A removal by somebody else is reported with the emote set ID as stored, even when events use its ULID."""
    emote_set_watcher, removed = watcher
    await emote_set_watcher.on_emote_set_update(emote_set_update(SET_ULID, "01SOMEBODYELSE000000000000"))
    assert removed == [LEGACY_SET_ID]


async def test_watcher_ignores_the_bots_changes_additions_and_other_sets(
    watcher: tuple[EmoteSetWatcher, list[str]],
) -> None:
    """The bot's own removals, additions and emote sets that aren't watched aren't reported."""
    emote_set_watcher, removed = watcher
    await emote_set_watcher.on_emote_set_update(emote_set_update(SET_ULID, const.StvID.BOT))
    await emote_set_watcher.on_emote_set_update(emote_set_update(SET_ULID, "01SOMEBODYELSE000000000000", pulled=False))
    await emote_set_watcher.on_emote_set_update(
        emote_set_update("01OTHERSET0000000000000000", "01SOMEBODYELSE000000000")
    )
    assert removed == []


async def test_watcher_watches_exactly_the_given_sets(watcher: tuple[EmoteSetWatcher, list[str]]) -> None:
    """``watch`` replaces the watched emote sets: the ones not given are dropped."""
    emote_set_watcher, removed = watcher
    await emote_set_watcher.watch(["01OTHERSET0000000000000000"])
    assert emote_set_watcher.watched == {"01OTHERSET0000000000000000": "01OTHERSET0000000000000000"}
    await emote_set_watcher.on_emote_set_update(emote_set_update(SET_ULID, "01SOMEBODYELSE000000000000"))
    assert removed == []


class FakeRewardsPool:
    """Answers ``SELECT broadcaster_id FROM <table> WHERE reward_id = $1`` from a mapping of table to reward IDs."""

    def __init__(self, rewards: dict[str, set[str]]) -> None:
        self.rewards = rewards

    async def fetchval(self, query: str, reward_id: str) -> str | None:
        table = query.split("FROM ")[1].split(maxsplit=1)[0]
        return "broadcaster" if reward_id in self.rewards.get(table, set()) else None


async def reward_removed(reward_id: str, *, replaced: frozenset[str] = frozenset()) -> tuple[list[str], set[str]]:
    """Run the reward-removal listener for ``reward_id``: get what it said in chat and the IDs still being replaced."""

    async def process(_: object) -> None:
        pass

    rewards = tuple(
        Reward(code=code, name=code, table=f"stv_{code}_rewards", processor=process) for code in REWARD_CODES
    )
    component = SimpleNamespace(
        rewards=rewards,
        rewards_being_replaced=set(replaced),
        bot=SimpleNamespace(pool=FakeRewardsPool({"stv_cycle_rewards": {"cycle-reward"}})),
        EMOTE="FeelsDankMan",
    )
    said: list[str] = []

    async def respond(message: str) -> None:
        said.append(message)

    removed = SimpleNamespace(id=reward_id, broadcaster=SimpleNamespace(mention="@streamer"), respond=respond)
    await SevenTVPublic.remind_stv_reward_remove(cast("Any", component), cast("Any", removed))
    return said, component.rewards_being_replaced


REWARD_CODES: tuple[Literal["permanent", "cycle", "blacklist"], ...] = ("permanent", "cycle", "blacklist")


async def test_deleting_a_7tv_reward_tells_how_to_bring_it_back() -> None:
    """Deleting a 7TV reward on Twitch gets a reminder of the ``--recreate`` command for that reward."""
    said, _ = await reward_removed("cycle-reward")
    assert len(said) == 1
    assert "!7tv cycle create --recreate" in said[0]


async def test_rewards_replaced_by_recreate_or_unknown_get_no_reminder() -> None:
    """No reminder for a reward ``--recreate`` deleted itself (and it's no longer awaited), or for other rewards."""
    said, still_replaced = await reward_removed("cycle-reward", replaced=frozenset({"cycle-reward"}))
    assert said == []
    assert still_replaced == set()
    said, _ = await reward_removed("some-other-reward")
    assert said == []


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


# --- EMOTE USAGE ------------------------------------------------------------------------------------------------------


def test_emotes_in_message_counts_each_emote_once_and_is_case_sensitive() -> None:
    """A message counts once per emote, however many times it repeats it; ``erm`` isn't the ``Erm`` emote."""
    aliases = {"Erm": "erm_id", "ICANT": "icant_id"}
    assert emotes_in_message("Erm Erm ICANT erm hello", aliases) == {"erm_id", "icant_id"}
    assert emotes_in_message("Erm? no punctuation glued", aliases) == set()


def test_fit_into_message_says_how_many_names_did_not_fit() -> None:
    """Names that don't fit into one chat message are counted as ``+N more``, and the result stays within the width."""
    names = [f"emote{i}" for i in range(10)]
    assert fit_into_message("Unused:", names[:3], width=100) == "Unused: emote0 emote1 emote2"
    content = fit_into_message("Unused:", names, width=40)
    assert content == "Unused: emote0 emote1 emote2 +7 more"
    assert len(content) <= 40


def test_channel_page_escapes_emote_aliases_and_chatter_names() -> None:
    """Aliases and display names come from strangers: the page must show them as text, never run them."""
    added_at = dt.datetime(2026, 12, 11, 15, tzinfo=dt.UTC)
    cycle = [CycleEmoteRow(emote_id="id1", added_at=added_at, requested_by="1")]
    section = ChannelPage._cycle_section(cycle, 3, {"id1": "<script>alert(1)</script>"}, {"1": "<b>name</b>"})
    assert "<script>" not in section
    assert "&lt;script&gt;" in section
    assert "&lt;b&gt;name&lt;/b&gt;" in section
