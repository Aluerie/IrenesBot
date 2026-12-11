# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Links to the bot's documentation on Read the Docs."""

from __future__ import annotations

import enum
import re
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import datetime as dt

    from twitchio.ext import commands

__all__ = (
    "DOCS_URL",
    "OAUTH_LINKS_URL",
    "command_anchor",
    "command_url",
    "describe_cooldowns",
)

DOCS_URL: Final = "irenesbot.readthedocs.io"
OAUTH_LINKS_URL: Final = f"https://{DOCS_URL}/developers/setup.html#adapter-setup"
"""The developer docs section with the OAuth links for the bot, public and personal accounts."""
DOCS_PAGES: Final = {
    "ext.personal": "appendix/irene_stream",
    "ext.public.first": "public/first",
    "ext.public.fun": "public/fun",
    "ext.public.lookup": "public/lookup",
    "ext.public.meta": "public/meta",
    "ext.public.mmrbot": "public/dota2",
    "ext.public.reminders": "public/reminders",
    "ext.public.seven_tv": "public/seven_tv",
    "ext.public.tools": "public/tools",
}
"""Docs page (path without ``.html``) for each module whose commands are documented.

A package's page also covers its submodules, e.g. ``ext.public.seven_tv.cycle``.
"""
COOLDOWN_SCOPES: Final = {
    "default": "for everybody everywhere",
    "user": "per chatter",
    "channel": "per channel",
    "chatter": "per chatter in each channel",
}
"""How each ``commands.BucketType`` shares a cooldown."""


def command_anchor(qualified_name: str) -> str:
    """Get the docs anchor of a command, e.g. ``command-remind-list`` for ``!remind list``.

    The docs give every command section a label with this name.
    """
    return "command-" + re.sub(r"[^a-z0-9]+", "-", qualified_name.lower()).strip("-")


def command_url(command: commands.Command[Any, ...]) -> str | None:
    """Get the link to a command's section in the docs, or ``None`` if its module isn't documented."""
    module = command.callback.__module__
    while module not in DOCS_PAGES:
        if "." not in module:
            return None
        module = module.rpartition(".")[0]  # a submodule of a documented package, e.g. `ext.public.seven_tv.cycle`
    return f"{DOCS_URL}/{DOCS_PAGES[module]}.html#{command_anchor(command.qualified_name)}"


def _describe_period(period: dt.timedelta) -> str:
    seconds = round(period.total_seconds())
    if seconds % 3600 == 0:
        amount, unit = seconds // 3600, "hour"
    elif seconds % 60 == 0:
        amount, unit = seconds // 60, "minute"
    else:
        amount, unit = seconds, "second"
    return unit if amount == 1 else f"{amount} {unit}s"


def describe_cooldowns(command: commands.Command[Any, ...]) -> str:
    """Describe a command's cooldowns for people, e.g. ``1 use per 5 seconds per channel``, or ``None``."""
    descriptions = []
    # twitchio keeps the cooldowns from ``@commands.cooldown`` as private buckets, with no public API to read them.
    for bucket in getattr(command, "_buckets", []):
        cooldown = bucket._cooldown  # ruff: ignore[private-member-access]
        rate: int = cooldown._rate  # ruff: ignore[private-member-access]
        key = bucket._key  # ruff: ignore[private-member-access]
        scope = COOLDOWN_SCOPES.get(key.name, "") if isinstance(key, enum.Enum) else "with custom rules"
        uses = "1 use" if rate == 1 else f"{rate} uses"
        descriptions.append(" ".join(part for part in (uses, "per", _describe_period(cooldown.per), scope) if part))
    return "; ".join(descriptions) or "None"
