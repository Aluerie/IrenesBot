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
    "get_json",
)

USER_AGENT: Final = "IrenesBot/1.0 (https://github.com/Aluerie/IreBot)"
"""Wikimedia's robot policy wants the bot's name and a contact URL: it rate-limits other User-Agents hard (HTTP 429)."""
TIMEOUT: Final = aiohttp.ClientTimeout(total=15)
TOO_MANY_REQUESTS: Final = 429
SERVER_ERRORS: Final = 500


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
