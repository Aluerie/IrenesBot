# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Requests to the public web APIs behind chat commands: Wikipedia, Open-Meteo, Urban Dictionary..."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import aiohttp

from shared import errors

if TYPE_CHECKING:
    from collections.abc import Mapping

__all__ = (
    "USER_AGENT",
    "chat_link",
    "find_place",
    "get_json",
    "pick_place",
)

USER_AGENT: Final = "IrenesBot/1.0 (https://github.com/Aluerie/IreBot)"
"""Wikimedia's robot policy wants the bot's name and a contact URL: it rate-limits other User-Agents hard (HTTP 429)."""
TIMEOUT: Final = aiohttp.ClientTimeout(total=15)
TOO_MANY_REQUESTS: Final = 429
SERVER_ERRORS: Final = 500
GEOCODING_URL: Final = "https://geocoding-api.open-meteo.com/v1/search"


def chat_link(url: str) -> str:
    """Shorten a link for a chat message: Twitch chat makes "speedrun.com/..." clickable without "https://www."."""
    return url.removeprefix("https://").removeprefix("http://").removeprefix("www.")


async def get_json(
    session: aiohttp.ClientSession,
    url: str,
    *,
    api: str,
    params: Mapping[str, str] | None = None,
    not_found: str | None = None,
) -> Any:
    """Get JSON from a web API.

    An API that is down, slow or rate-limiting the bot is a normal thing for chat commands, not a bug:
    the chatter gets a short "try again later" and nobody is notified. Any other error answer is a bug
    on the bot's side (e.g. a changed API), so it notifies the developer.

    Parameters
    ----------
    session
        The bot's HTTP session.
    url
        The API endpoint.
    api
        The API's name for chat messages and error reports, e.g. "Wikipedia".
    params
        The query parameters.
    not_found
        If given, an HTTP 404 answer means the chatter asked for something that doesn't exist:
        they get this message.

    Raises
    ------
    errors.BadUserInputError
        On HTTP 404, if ``not_found`` is given.
    errors.RespondWithError
        If the API is unreachable, too slow, rate-limits the bot (HTTP 429) or has a server error (HTTP 5xx).
    errors.ResponseNotOkError
        On any other error answer.
    """
    unavailable = f"{api} isn't answering right now, try again in a bit."
    try:
        async with session.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT) as resp:
            if resp.status == 404 and not_found is not None:
                raise errors.BadUserInputError(not_found)
            if resp.status == TOO_MANY_REQUESTS or resp.status >= SERVER_ERRORS:
                raise errors.RespondWithError(unavailable)
            if not resp.ok:
                msg = f"{api} responded with HTTP Status Code {resp.status}"
                raise errors.ResponseNotOkError(msg, data={"url": url, "params": params, "response": await resp.text()})
            return await resp.json()
    except aiohttp.ClientConnectionError, TimeoutError:
        raise errors.RespondWithError(unavailable) from None


def pick_place(places: list[dict[str, Any]], region: str = "") -> dict[str, Any] | None:
    """Pick the first geocoding result, or the first in ``region``: a country, a country code or a region."""
    wanted = region.strip().lower()
    for place in places:
        if not wanted or wanted in {str(place.get(key, "")).lower() for key in ("country", "country_code", "admin1")}:
            return place
    return None


async def find_place(session: aiohttp.ClientSession, place: str) -> dict[str, Any]:
    """Find a city with Open-Meteo Geocoding by its name, optionally followed by its country after a comma.

    A country, country code or region after a comma picks among same-named cities: ``Paris, US``.
    The result has the city's ``name``, ``country``, ``latitude``, ``longitude`` and ``timezone`` (an IANA key).

    Raises
    ------
    errors.BadUserInputError
        If there is no such place.
    """
    name, _, region = (part.strip() for part in place.partition(","))
    data = await get_json(session, GEOCODING_URL, api="Open-Meteo Geocoding", params={"name": name, "count": "10"})
    found = pick_place(data.get("results", []), region)
    if found is None:
        msg = f'I couldn\'t find the place "{place.strip()}".'
        raise errors.BadUserInputError(msg)
    return found
