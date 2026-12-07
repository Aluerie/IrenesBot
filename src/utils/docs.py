# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Links to the bot's documentation on Read the Docs."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from twitchio.ext import commands

__all__ = (
    "DOCS_URL",
    "command_anchor",
    "command_url",
)

DOCS_URL: Final = "irenesbot.readthedocs.io"
DOCS_PAGES: Final = {
    "ext.public.fun": "public/fun",
    "ext.public.lookup": "public/lookup",
    "ext.public.meta": "public/meta",
    "ext.public.mmrbot": "public/dota2",
    "ext.public.reminders": "public/reminders",
    "ext.public.seven_tv": "public/seven_tv",
    "ext.public.tools": "public/tools",
}
"""Docs page (path without ``.html``) for each module whose commands are documented."""


def command_anchor(qualified_name: str) -> str:
    """Get the docs anchor of a command, e.g. ``command-remind-list`` for ``!remind list``.

    The docs give every command section a label with this name.
    """
    return "command-" + re.sub(r"[^a-z0-9]+", "-", qualified_name.lower()).strip("-")


def command_url(command: commands.Command[Any, ...]) -> str | None:
    """Get the link to a command's section in the docs, or ``None`` if its module isn't documented."""
    page = DOCS_PAGES.get(command.callback.__module__)
    if page is None:
        return None
    return f"{DOCS_URL}/{page}.html#{command_anchor(command.qualified_name)}"
