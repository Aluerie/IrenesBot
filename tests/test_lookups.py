# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tests for the helpers behind the lookup and tool commands: web API errors, places, Urban Dictionary, formatting."""

from __future__ import annotations

import datetime as dt
import zoneinfo
from typing import Any, Self

import aiohttp
import pytest

from ext.public import lookup, tools
from shared import errors
from utils import units, web


class FakeResponse:
    """Just enough of ``aiohttp.ClientResponse`` for ``web.get_json``."""

    def __init__(self, status: int, data: Any = None) -> None:
        self.status = status
        self.ok = status < 400
        self.data = data

    async def json(self) -> Any:
        return self.data

    async def text(self) -> str:
        return str(self.data)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


class FakeSession:
    """A session whose every request answers with ``response``, or raises it if it's an exception."""

    def __init__(self, response: FakeResponse | Exception) -> None:
        self.response = response
        self.headers: dict[str, str] = {}

    def get(self, url: str, *, headers: dict[str, str], **kwargs: Any) -> FakeResponse:
        self.headers = headers
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


async def get_json(response: FakeResponse | Exception, *, not_found: str | None = None) -> Any:
    session = FakeSession(response)
    return await web.get_json(session, "https://example.com", api="Example", not_found=not_found)  # ty: ignore[invalid-argument-type]


async def test_get_json_returns_data_and_names_the_bot() -> None:
    session = FakeSession(FakeResponse(200, {"answer": 42}))
    data = await web.get_json(session, "https://example.com", api="Example")  # ty: ignore[invalid-argument-type]
    assert data == {"answer": 42}
    assert session.headers["User-Agent"] == web.USER_AGENT


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(429),
        FakeResponse(500),
        FakeResponse(503),
        aiohttp.ClientConnectionError("connection refused"),
        TimeoutError(),
    ],
)
async def test_get_json_outages_only_answer_in_chat(response: FakeResponse | Exception) -> None:
    """An API that is down or rate-limits the bot answers "try again later" and doesn't notify the developer."""
    with pytest.raises(errors.RespondWithError) as caught:
        await get_json(response)
    assert not caught.value.policy.notify


async def test_get_json_not_found_is_the_chatters_mistake() -> None:
    with pytest.raises(errors.BadUserInputError, match="no such thing"):
        await get_json(FakeResponse(404), not_found="no such thing")


@pytest.mark.parametrize("status", [400, 403, 404])
async def test_get_json_other_errors_notify(status: int) -> None:
    """Other error answers (and 404 where it isn't expected) are bugs on the bot's side: they notify."""
    with pytest.raises(errors.ResponseNotOkError) as caught:
        await get_json(FakeResponse(status))
    assert caught.value.policy.notify


PLACES = [
    {"name": "Paris", "country": "France", "country_code": "FR", "admin1": "Île-de-France"},
    {"name": "Paris", "country": "United States", "country_code": "US", "admin1": "Texas"},
]


@pytest.mark.parametrize(
    ("region", "country"),
    [("", "France"), ("US", "United States"), ("united states", "United States"), ("texas", "United States")],
)
def test_pick_place(region: str, country: str) -> None:
    place = web.pick_place(PLACES, region)
    assert place is not None
    assert place["country"] == country


def test_pick_place_finds_nothing() -> None:
    assert web.pick_place(PLACES, "Germany") is None
    assert web.pick_place([], "") is None


@pytest.mark.parametrize(
    ("url", "link"),
    [
        ("https://www.speedrun.com/silksong/runs/zxr5wj5z", "speedrun.com/silksong/runs/zxr5wj5z"),
        ("https://en.wikipedia.org/wiki/Hornet", "en.wikipedia.org/wiki/Hornet"),
        ("http://example.com", "example.com"),
    ],
)
def test_chat_link(url: str, link: str) -> None:
    assert web.chat_link(url) == link


def test_sort_by_votes() -> None:
    entries = [
        {"word": "meh", "thumbs_up": 10, "thumbs_down": 9},
        {"word": "best", "thumbs_up": 50, "thumbs_down": 5},
        {"word": "new"},
    ]
    assert [entry["word"] for entry in lookup.sort_by_votes(entries)] == ["best", "meh", "new"]


def test_strip_urban_links() -> None:
    assert lookup.strip_urban_links("[epic]  word.\r\ncan be [used]") == "epic word. can be used"


@pytest.mark.parametrize(("celsius", "fahrenheit"), [(0, 32), (100, 212), (-40, -40)])
def test_fahrenheit(celsius: float, fahrenheit: float) -> None:
    assert lookup.fahrenheit(celsius) == fahrenheit


def at(timezone: str) -> dt.datetime:
    return dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.UTC).astimezone(zoneinfo.ZoneInfo(timezone))


@pytest.mark.parametrize(
    ("timezone", "described"),
    [
        ("UTC", "UTC"),
        ("Europe/Moscow", "Europe/Moscow, UTC+3"),
        ("America/New_York", "America/New_York, UTC-5"),
        ("Asia/Kolkata", "Asia/Kolkata, UTC+5:30"),
        ("Etc/GMT-3", "UTC+3"),  # what "UTC+3" resolves to: the key reads backwards, so only the offset is shown
    ],
)
def test_describe_zone(timezone: str, described: str) -> None:
    assert tools.describe_zone(timezone, at(timezone)) == described


@pytest.mark.parametrize(
    ("value", "symbol", "expected"),
    [(3.106855961, "mi", "3.10686 mi"), (1_000_000.0, "m", "1000000 m"), (-40.0, "°C", "-40°C"), (0.5, "l", "0.5 l")],
)
def test_with_unit(value: float, symbol: str, expected: str) -> None:
    unit = units.find_unit(symbol)
    assert unit is not None
    assert tools.with_unit(value, unit) == expected
