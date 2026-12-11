# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Save the emotes that the ``twitch-chat`` directive draws in the docs to ``docs/_extensions/chat_emotes.json``.

These are 7TV global emotes, Irene's channel emotes (7TV, BTTV, FFZ)
and the Dota 2 hero emote set the bot's Dota commands use.
The file is in the repository so the docs build doesn't depend on those APIs. Run it again when emotes change:

    make chat-emotes
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

IRENE_TWITCH_ID = "180499648"
IRENE_7TV_EMOTE_SET = "01FAQVCS500002EV4FV330P46A"
DOTA_7TV_EMOTE_SET = "01JS1XW1PAAKP34984FDYZVDR7"

OUTPUT = Path(__file__).resolve().parent.parent / "_extensions" / "chat_emotes.json"


def fetch(url: str) -> Any:
    """GET a JSON API."""
    request = urllib.request.Request(url, headers={"User-Agent": "IrenesBot-docs"})  # ruff: ignore[suspicious-url-open-usage]
    with urllib.request.urlopen(request, timeout=30) as response:  # ruff: ignore[suspicious-url-open-usage]
        return json.load(response)


def seven_tv(emote_set_id: str) -> dict[str, str]:
    """Emotes of a 7TV emote set."""
    emote_set = fetch(f"https://7tv.io/v3/emote-sets/{emote_set_id}")
    return {emote["name"]: f"https://cdn.7tv.app/emote/{emote['id']}/2x.webp" for emote in emote_set["emotes"]}


def bttv(twitch_id: str) -> dict[str, str]:
    """BTTV emotes of a Twitch channel."""
    user = fetch(f"https://api.betterttv.net/3/cached/users/twitch/{twitch_id}")
    emotes = user["channelEmotes"] + user["sharedEmotes"]
    return {emote["code"]: f"https://cdn.betterttv.net/emote/{emote['id']}/2x.webp" for emote in emotes}


def ffz(twitch_id: str) -> dict[str, str]:
    """FFZ emotes of a Twitch channel."""
    room = fetch(f"https://api.frankerfacez.com/v1/room/id/{twitch_id}")
    emotes = [emote for emote_set in room["sets"].values() for emote in emote_set["emoticons"]]
    return {emote["name"]: emote["urls"].get("2") or emote["urls"]["1"] for emote in emotes}


def main() -> None:
    """Fetch the emotes and save them, sorted by name."""
    emotes: dict[str, str] = {}
    # Later sources win name clashes, like in chat where 7TV draws over BTTV and FFZ.
    for source in (seven_tv("global"), ffz(IRENE_TWITCH_ID), bttv(IRENE_TWITCH_ID), seven_tv(IRENE_7TV_EMOTE_SET)):
        emotes |= source
    # The hero icons win too: the Dota commands' examples are drawn with the hero set merged in.
    emotes |= seven_tv(DOTA_7TV_EMOTE_SET)
    text = json.dumps(dict(sorted(emotes.items())), indent=1, ensure_ascii=False) + "\n"
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Saved {len(emotes)} emotes to {OUTPUT}")  # ruff: ignore[print]


if __name__ == "__main__":
    main()
