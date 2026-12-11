# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Configuration file for the Sphinx documentation builder."""

# -- Project information

import os
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from docutils import nodes
from dotenv import dotenv_values

sys.path.insert(0, str(Path("..", "src").resolve()))
sys.path.append(str(Path("_extensions").resolve()))

# autodoc imports the bot's modules, and `config.py` requires every setting from `.env` on import.
# The placeholder values from `.env.example` are enough for that, so load them unless real ones are already set.
for key, value in dotenv_values(Path("..", ".env.example")).items():
    if value is not None:
        os.environ.setdefault(key, value)

if TYPE_CHECKING:
    from sphinx import application


project = "IrenesBot - Documentation"
copyright = "Copyright &copy; 2020-present; Aluerie (Irene Adler)"  # ruff: ignore[builtin-variable-shadowing]
author = "Aluerie"

# The bot's version, from `pyproject.toml`, so the docs don't need bumping by hand.
release = tomllib.loads(Path("..", "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
version = ".".join(release.split(".")[:2])

html_favicon = "_static/favicon.ico"

language = "en"

html_title = "@IrenesBot"
html_static_path = ["_static"]
html_css_files = [
    "custom.css",
]
html_theme = "shibuya"

# "Edit this page" links to GitHub (the branch and `/docs/` path are Shibuya's defaults)
html_context = {
    "source_type": "github",
    "source_user": "Aluerie",
    "source_repo": "IrenesBot",
}

html_theme_options = {
    "accent_color": "purple",
    "nav_links": [
        {
            "title": "🎥 Twitch",
            "url": "https://twitch.tv/IrenesBot",
        },
        {
            "title": "🐈‍⬛ GitHub",
            "url": "https://github.com/Aluerie/IrenesBot",
        },
        {
            "title": "💋 Irene_Adler__",
            "url": "https://twitch.tv/Irene_Adler__",
        },
    ],
    "page_layout": "default",
    "show_ai_links": False,
    "nav_socials": [],
    "foot_socials": [
        {
            "name": "GitHub",
            "url": "https://github.com/Aluerie",
            "icon": "simple-icons:github",
        }
    ],
    # "globaltoc_expand_depth": 1,
}


extensions = [
    "sphinx.ext.duration",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    # "numpydoc",
    "sphinx_design",
    "sphinx_iconify",
    "chat_command",
    "oauth_link",
    "sphinx_copybutton",
    "sphinx_togglebutton",
    "sphinxext.opengraph",
    "discord_card",
    "translate_lang_table",
    "command_table",
    "twitch_chat",
]

# Link previews (Twitch chat, Discord, ...) for the links that `!help` and others post.
ogp_site_url = "https://irenesbot.readthedocs.io/"
ogp_image = "_static/images/SocialPreview.png"
ogp_site_name = "@IrenesBot"
ogp_description_length = 200
# We have our own image, so no generated social cards (they would need matplotlib).
ogp_social_cards = {"enable": False}

# `make linkcheck`. Twitch and 7TV pages are rendered by JavaScript or need a login, so their anchors can't be checked
# and some answer bots with errors.
linkcheck_anchors = False
linkcheck_timeout = 15
linkcheck_ignore = [
    r"https://dashboard\.twitch\.tv/.*",
    r"https://www\.twitch\.tv/settings/.*",
    r"https://dev\.twitch\.tv/console",
    r"https://7tv\.app/settings/.*",
    # The OAuth links point at the bot's own web-app, which is only up while the bot runs.
    r"https?://localhost:4343/.*",
    r"https://parrot-thankful-trivially\.ngrok-free\.app/.*",
    r"https://id\.twitch\.tv/oauth2/.*",
]

templates_path = ["_templates"]


epub_show_urls = "no"


def describe_page_with_first_paragraph(app: application.Sphinx, doctree: nodes.document) -> None:
    """Use the page's first paragraph as its link preview description, unless the page sets ``:og:description:``.

    sphinxext-opengraph's own description is the text of the whole page cut at ``ogp_description_length``,
    which runs into command sections, and it loses the spaces around inline icons ("is@Irene").
    """
    metadata = app.env.metadata[app.env.docname]
    if "og:description" in metadata:
        return
    paragraph = next(doctree.findall(nodes.paragraph), None)
    if paragraph is not None:
        metadata["og:description"] = " ".join(paragraph.astext().split())


def setup(app: application.Sphinx) -> None:
    """Sphinx framework. Adding some handlers."""
    app.connect("doctree-read", describe_page_with_first_paragraph)
