# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Extensions to load when `--subset-mode` CLI argument is used.

Copy this file to `devtools/subset.py` (git-ignored) and uncomment the extensions you want to load
when the testing version of the bot (`--subset-mode`) is running. `ext/beta.py` is always loaded in that mode.

This is useful when we want to debug select features/modules of the bot without launching the whole thing.
Especially because some modules take quite a long time to launch or have some heavy tasks on startup.
So that would be annoying to have to wait for it to load when testing other features.
"""

# ruff: file-ignore[invalid-module-name] the file is copied to `subset.py`, never imported itself

SUBSET: dict[str, list[str]] = {
    "dev": [
        "control",  # !reload and friends
        # "stv_token",
        # "tools",
        # "webhook_logs",
    ],
    "personal": [
        # "alerts",
        # "discord_notifications",
        # "emotes",
        # "fun",
        # "keywords",
        # "socials",
        # "stream_info",
        # "tags",
        # "temporary",
        # "timers",
    ],
    "public": [
        # "first",
        # "fun",
        # "meta",
        "mmrbot",
        # "reminders",
        # "seven_tv",
        # "tools",
    ],
}
