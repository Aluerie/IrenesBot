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
from itertools import starmap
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
CHAT_BOT: Final = ("Chat Bot", BADGE_URL.format("3ffa9565-c35b-4cad-800b-041e60659cf2"))
SUBSCRIBER: Final = ("Subscriber", BADGE_URL.format("5d9f2208-5dd8-11e7-8513-2ff4adfae661"))
PRIME_GAMING: Final = ("Prime Gaming", BADGE_URL.format("bbbe0db0-a598-423e-86d0-f9fb98ca1933"))
TURBO: Final = ("Turbo", BADGE_URL.format("bd444ec6-8f34-4bf9-91f4-af1e3428d80f"))
CHEER_100: Final = ("cheer 100", BADGE_URL.format("09d93036-e7ce-431c-9a9e-7044297133f2"))


class Chatter(NamedTuple):
    """How a chatter looks in chat."""

    name: str
    color: str
    badges: str  # HTML


def _badge(title: str, url: str) -> str:
    return f'<img class="tc-badge" src="{url}" alt="{title}" title="{title}">'


KNOWN_CHATTERS: Final = {
    "irene_adler__": Chatter("Irene_Adler__", "#9678b6", _badge(*BROADCASTER)),
    # The cast of the docs' examples: the streamer, a moderator and three chatters.
    "irenestreamer": Chatter("IreneStreamer", "#9678b6", _badge(*BROADCASTER)),
    "bobmoderator": Chatter("BobModerator", "#1e90ff", _badge(*MODERATOR)),
    "alicechatter": Chatter("AliceChatter", "#ff69b4", _badge(*SUBSCRIBER) + _badge(*CHEER_100)),
    "chloechatter": Chatter("ChloeChatter", "#daa520", _badge(*SUBSCRIBER) + _badge(*TURBO)),
    "charlottechatter": Chatter("CharlotteChatter", "#ff7f50", _badge(*PRIME_GAMING)),
    "irenesbot": Chatter("IrenesBot", "#a970ff", _badge(*MODERATOR) + _badge(*CHAT_BOT)),
}
# Twitch's default name colors, for chatters without a color of their own.
DEFAULT_COLORS: Final = (
    "#ff0000", "#0000ff", "#008000", "#b22222", "#ff7f50", "#9acd32", "#ff4500", "#2e8b57",
    "#daa520", "#d2691e", "#5f9ea0", "#1e90ff", "#ff69b4", "#8a2be2", "#00ff7f",
)  # fmt: skip

LINK_IN_WORD: Final = re.compile(
    r"^(?P<before>[(\"']?)(?P<link>(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*?)?)(?P<after>[)\"'.,:;!?]*)$",
    re.IGNORECASE,
)
MESSAGE_PATTERN: Final = re.compile(r"^(?P<name>[\w]+):\s?(?P<text>.*)$")
ANNOUNCEMENT_PATTERN: Final = re.compile(r"^@announcement\s+(?P<message>.+)$")
REWARD_PATTERN: Final = re.compile(r"^@reward\s+(?:(?P<user>\w+):\s+)?(?P<title>.+?)(?:\s+\((?P<cost>\d+)\))?$")


def chatter(name: str) -> Chatter:
    """Get how a chatter looks: known ones have their badges and color.

    Others get a default color and a few everyday badges (subscriber, Prime Gaming, Turbo, bits), picked by their name,
    so a chatter looks the same in every example. Never moderator or VIP: only ``BobModerator`` is a moderator.
    """
    if known := KNOWN_CHATTERS.get(name.lower()):
        return known
    seed = int(hashlib.md5(name.lower().encode()).hexdigest(), 16)  # ruff: ignore[hashlib-insecure-hash-function]
    color, seed = DEFAULT_COLORS[seed % len(DEFAULT_COLORS)], seed // len(DEFAULT_COLORS)
    badges = [SUBSCRIBER] if seed % 3 else []
    extra = (PRIME_GAMING, TURBO, CHEER_100, None, None)[seed // 3 % 5]
    if extra is not None:
        badges.append(extra)
    return Chatter(name, color, "".join(starmap(_badge, badges)))


def render_text(text: str) -> str:
    """Render a message's text as Twitch does: emotes as images, links as links, mentions in bold."""
    words = []
    for word in text.split(" "):
        if (url := EMOTES.get(word)) is not None:
            words.append(f'<img class="tc-emote" src="{url}" alt="{html.escape(word)}" title="{html.escape(word)}">')
        elif match := LINK_IN_WORD.match(word):
            # Twitch links "(dashboard.twitch.tv/...)." without the brackets and punctuation around it.
            before, link, after = match.group("before", "link", "after")
            href = link if link.startswith("http") else f"https://{link}"
            anchor = f'<a class="tc-link" href="{html.escape(href)}" rel="nofollow">{html.escape(link)}</a>'
            words.append(f"{html.escape(before)}{anchor}{html.escape(after)}")
        elif word.startswith("@") and len(word) > 1:
            words.append(f"<strong>{html.escape(word)}</strong>")
        else:
            words.append(html.escape(word))
    return " ".join(words)


def render_message(name: str, text: str) -> str:
    """Render a chat message, or a ``/me`` action message: its whole text in the chatter's color."""
    who = chatter(name)
    name_html = f'<span class="tc-name" style="color: {who.color}">{html.escape(who.name)}</span>'
    if text.startswith("/me "):
        action = render_text(text.removeprefix("/me "))
        return f'<div class="tc-message">{who.badges}{name_html} <span style="color: {who.color}">{action}</span></div>'
    return f'<div class="tc-message">{who.badges}{name_html}: {render_text(text)}</div>'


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
    if (announcement := ANNOUNCEMENT_PATTERN.match(line)) and (match := MESSAGE_PATTERN.match(announcement["message"])):
        message = render_message(match["name"], match["text"])
        return f'<div class="tc-announcement"><div class="tc-announcement-title">📣 Announcement</div>{message}</div>'
    if match := MESSAGE_PATTERN.match(line):
        return render_message(match["name"], match["text"])
    msg = (
        f"Can't parse chat line {line!r}: expected 'Name: message', '@reward [Name:] Title (cost)', "
        "'@announcement Name: message' or '@system text'."
    )
    raise ValueError(msg)


class TwitchChat(SphinxDirective):
    """Draw Twitch chat, one message per line.

    Lines are ``Name: message``, ``@reward Title (cost)`` for a channel points redemption with text
    (the message with the text goes on the next line), ``@reward Name: Title (cost)`` for one without text,
    ``@announcement Name: message`` for an announcement, or ``@system text`` for a grey notice.
    A message that starts with ``/me`` is an action message, all in the chatter's color.
    Words that are emote names become emotes.
    A line indented deeper than the one before it continues that line, to keep long messages under the line length.

    Examples
    --------
    .. code-block:: rst

        .. twitch-chat::

           IreneStreamer: !gm
           IrenesBot: [Spectating] Zeus Immortal • Morphling Immortal #2096 • Tusk Divine
              • Pangolier Ancient • QueenOfPain Legend
    """

    has_content = True

    @override
    def run(self) -> list[nodes.Node]:
        """Build the chat node."""
        lines: list[str] = []
        for line in self.content:
            if not line.strip():
                continue
            if line[0].isspace() and lines:  # a continuation of the message above
                lines[-1] += " " + line.strip()
            else:
                lines.append(line.strip())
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
