# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Sphinx extension that gives every page a Discord card: a Components V2 message shown when its link is posted.

Discord reads the card from a ``<script id="discord:component-embed" type="application/json">`` in the page's
``<head>``, in place of the usual OpenGraph embed. It's the same setup as https://aluerie.github.io (its README has
the details). To see a change in Discord, post the link with a new query, e.g. ``...index.html?v=2``,
so Discord fetches it fresh instead of using its cache.
"""

from __future__ import annotations

import html
import json
import re
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import urljoin

from docutils import nodes

from core.bot import AdapterEnum
from core.subscriptions import get_oauth_urls

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__ = ("discord_card", "setup")

# Custom emojis uploaded to Discord for the aluerie.github.io card (from its `img/emojis`).
# The card refers to them by ID only: adding their `name` makes Discord drop the buttons altogether.
TWITCH_EMOJI: Final = {"id": "1574793756203552848"}
GITHUB_EMOJI: Final = {"id": "1574793669519613992"}

ACCENT_COLOR: Final = 0x8E4EC6  # the docs' purple accent
GALLERY_LIMIT: Final = 4  # a Media Gallery takes up to 10 items, but more than 4 get tiny
DEFAULT_IMAGE: Final = "_static/images/SocialPreview.png"

COMPONENT_CONTAINER: Final = 17
COMPONENT_TEXT: Final = 10
COMPONENT_GALLERY: Final = 12
COMPONENT_ROW: Final = 1
COMPONENT_BUTTON: Final = 2
COMPONENT_SEPARATOR: Final = 14
BUTTON_LINK: Final = 5


def _button(label: str, url: str, emoji: dict[str, str] | None = None) -> dict[str, Any]:
    button: dict[str, Any] = {"type": COMPONENT_BUTTON, "style": BUTTON_LINK, "label": label, "url": url}
    if emoji is not None:
        button["emoji"] = emoji
    return button


def _page_images(doctree: nodes.document | None, site_url: str) -> list[str]:
    """Get absolute URLs of the page's images, or the default social preview image if it has none."""
    uris = [] if doctree is None else [image["uri"] for image in doctree.findall(nodes.image)]
    raster = [uri.lstrip("/") for uri in uris if uri.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))]
    return [urljoin(site_url, uri) for uri in dict.fromkeys(raster or [DEFAULT_IMAGE])][:GALLERY_LIMIT]


def discord_card(*, title: str, description: str, page_url: str, site_url: str, images: list[str]) -> dict[str, Any]:
    """Build the Components V2 card for a page."""
    invite_url = get_oauth_urls(AdapterEnum.remote.domain)["public"]
    components: list[dict[str, Any]] = [
        {"type": COMPONENT_TEXT, "content": f"### {title}\n-# @IrenesBot documentation"},
    ]
    if description:
        components.append({"type": COMPONENT_TEXT, "content": description})
    components.extend((
        {
            "type": COMPONENT_GALLERY,
            "items": [{"media": {"url": url}, "description": title} for url in images],
        },
        {
            "type": COMPONENT_ROW,
            "components": [
                _button("📖 Open page", page_url),
                _button("💌 Invite the bot", invite_url),
                _button("📋 All commands", urljoin(site_url, "starting/commands.html")),
                _button("Twitch", "https://www.twitch.tv/irenesbot", TWITCH_EMOJI),
                _button("GitHub", "https://github.com/Aluerie/IrenesBot", GITHUB_EMOJI),
            ],
        },
        {"type": COMPONENT_SEPARATOR, "divider": True, "spacing": 1},
        {
            "type": COMPONENT_TEXT,
            "content": "-# A multipurpose Twitch bot by [@Irene_Adler__](https://www.twitch.tv/irene_adler__)",
        },
    ))
    return {"component": {"type": COMPONENT_CONTAINER, "accent_color": ACCENT_COLOR, "components": components}}


def add_discord_card(
    app: Sphinx,
    pagename: str,
    templatename: str,  # ruff: ignore[unused-function-parameter]
    context: dict[str, Any],
    doctree: nodes.document | None,
) -> None:
    """Add the page's Discord card to its ``<head>`` (``html-page-context`` handler)."""
    if doctree is None:  # generated pages: search, genindex
        return
    site_url: str = app.config.ogp_site_url
    title = html.unescape(re.sub(r"<[^>]+>", "", context.get("title") or "")).strip() or "@IrenesBot"
    metadata = app.env.metadata.get(pagename, {})
    card = discord_card(
        title=title,
        description=str(metadata.get("og:description", "")),
        page_url=urljoin(site_url, app.builder.get_target_uri(pagename)),
        site_url=site_url,
        images=_page_images(doctree, site_url),
    )
    # `</` can't appear inside a <script>, and JSON allows escaping `/`
    payload = json.dumps(card, ensure_ascii=False).replace("</", "<\\/")
    script = f'<script id="discord:component-embed" type="application/json">{payload}</script>\n'
    context["metatags"] = context.get("metatags", "") + script


def setup(app: Sphinx) -> ExtensionMetadata:
    """Register the handler (Sphinx entry point)."""
    # after sphinxext-opengraph (priority 500), which sets `metatags` rather than adding to them
    app.connect("html-page-context", add_discord_card, priority=600)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
