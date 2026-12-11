# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Sphinx directive that draws a piece of Twitch chat, emotes included, to show what the bot answers.

It replaces screenshots: the text stays searchable, follows edits in one line, and needs no re-screenshotting.
Emotes come from ``chat_emotes.json``, which ``docs/_scripts/update_chat_emotes.py`` saves.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple, override

from docutils import nodes
from sphinx.util.docutils import SphinxDirective

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__ = ("TwitchChat", "setup")

EMOTES: Final[dict[str, str]] = json.loads((Path(__file__).parent / "chat_emotes.json").read_text(encoding="utf-8"))

BADGE_URL: Final = "https://static-cdn.jtvnw.net/badges/v1/{}/2"
BROADCASTER: Final = ("Broadcaster", BADGE_URL.format("5527c58c-fb7d-422d-b71b-f309dcb85cc1"))
MODERATOR: Final = ("Moderator", BADGE_URL.format("3267646d-33f0-4b17-b3df-f923a41db1d0"))
# The "Chat Bot" badge, drawn here: a teal square with a robot.
BOT_BADGE_SVG: Final = (
    '<svg class="tc-badge" viewBox="0 0 18 18" role="img" aria-label="Chat Bot"><title>Chat Bot</title>'
    '<rect width="18" height="18" rx="2" fill="#00a3a3"/>'
    '<rect x="4" y="6" width="10" height="8" rx="2" fill="#fff"/>'
    '<rect x="8.4" y="3" width="1.2" height="3" fill="#fff"/><circle cx="9" cy="3" r="1.2" fill="#fff"/>'
    '<circle cx="7" cy="10" r="1.2" fill="#00a3a3"/><circle cx="11" cy="10" r="1.2" fill="#00a3a3"/></svg>'
)


class Chatter(NamedTuple):
    """How a chatter looks in chat."""

    name: str
    color: str
    badges: str  # HTML


def _badge(title: str, url: str) -> str:
    return f'<img class="tc-badge" src="{url}" alt="{title}" title="{title}">'


KNOWN_CHATTERS: Final = {
    "irene_adler__": Chatter("Irene_Adler__", "#8a5cf5", _badge(*BROADCASTER)),
    "irenesbot": Chatter("IrenesBot", "#a970ff", _badge(*MODERATOR) + BOT_BADGE_SVG),
}
# Twitch's default name colors, for chatters without a color of their own.
DEFAULT_COLORS: Final = (
    "#ff0000", "#0000ff", "#008000", "#b22222", "#ff7f50", "#9acd32", "#ff4500", "#2e8b57",
    "#daa520", "#d2691e", "#5f9ea0", "#1e90ff", "#ff69b4", "#8a2be2", "#00ff7f",
)  # fmt: skip

LINK_PATTERN: Final = re.compile(r"^(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?$", re.IGNORECASE)
MESSAGE_PATTERN: Final = re.compile(r"^(?P<name>[\w]+):\s?(?P<text>.*)$")
REWARD_PATTERN: Final = re.compile(r"^@reward\s+(?:(?P<user>\w+):\s+)?(?P<title>.+?)(?:\s+\((?P<cost>\d+)\))?$")


def chatter(name: str) -> Chatter:
    """Get how a chatter looks: known ones have their badges and color, others get a default color."""
    if known := KNOWN_CHATTERS.get(name.lower()):
        return known
    index = int(hashlib.md5(name.lower().encode()).hexdigest(), 16) % len(DEFAULT_COLORS)  # ruff: ignore[hashlib-insecure-hash-function]
    return Chatter(name, DEFAULT_COLORS[index], "")


def render_text(text: str) -> str:
    """Render a message's text as Twitch does: emotes as images, links as links, mentions in bold."""
    words = []
    for word in text.split(" "):
        if url := EMOTES.get(word):
            words.append(f'<img class="tc-emote" src="{url}" alt="{html.escape(word)}" title="{html.escape(word)}">')
        elif LINK_PATTERN.match(word):
            href = word if word.startswith("http") else f"https://{word}"
            words.append(f'<a class="tc-link" href="{html.escape(href)}" rel="nofollow">{html.escape(word)}</a>')
        elif word.startswith("@") and len(word) > 1:
            words.append(f"<strong>{html.escape(word)}</strong>")
        else:
            words.append(html.escape(word))
    return " ".join(words)


def render_line(line: str) -> str:
    """Render one line of the directive's content."""
    if match := REWARD_PATTERN.match(line):
        cost = f' <span class="tc-cost">{match["cost"]}</span>' if match["cost"] else ""
        if match["user"]:  # a reward without text: only "Name redeemed Title"
            who = chatter(match["user"])
            redeemed = f'<span class="tc-name" style="color: {who.color}">{html.escape(who.name)}</span> redeemed'
        else:  # a reward with text: the chatter's message follows on the next line
            redeemed = "Redeemed"
        kind = "tc-reward-named" if match["user"] else "tc-reward-with-text"
        title = html.escape(match["title"])
        return f'<div class="tc-reward {kind}">{redeemed} <strong>{title}</strong>{cost}</div>'
    if line.startswith("@system "):
        return f'<div class="tc-system">{render_text(line.removeprefix("@system "))}</div>'
    if match := MESSAGE_PATTERN.match(line):
        who = chatter(match["name"])
        return (
            f'<div class="tc-message">{who.badges}'
            f'<span class="tc-name" style="color: {who.color}">{html.escape(who.name)}</span>: '
            f"{render_text(match['text'])}</div>"
        )
    msg = f"Can't parse chat line {line!r}: expected 'Name: message', '@reward [Name:] Title (cost)' or '@system text'."
    raise ValueError(msg)


class TwitchChat(SphinxDirective):
    """Draw Twitch chat, one message per line.

    Lines are ``Name: message``, ``@reward Title (cost)`` for a channel points redemption with text
    (the message with the text goes on the next line), ``@reward Name: Title (cost)`` for one without text,
    or ``@system text`` for a grey notice. Words that are emote names become emotes.

    Examples
    --------
    .. code-block:: rst

        .. twitch-chat::

           Irene_Adler__: !gm
           IrenesBot: [Spectating] Zeus Immortal • Morphling Immortal #2096
    """

    has_content = True

    @override
    def run(self) -> list[nodes.Node]:
        """Build the chat node."""
        lines = [line.strip() for line in self.content if line.strip()]
        try:
            body = "".join(render_line(line) for line in lines)
        except ValueError as error:
            raise self.error(str(error)) from None
        return [nodes.raw("", f'<div class="twitch-chat">{body}</div>', format="html")]


def setup(app: Sphinx) -> ExtensionMetadata:
    """Register the directive (Sphinx entry point)."""
    app.add_directive("twitch-chat", TwitchChat)
    app.add_css_file("twitch_chat.css")
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
