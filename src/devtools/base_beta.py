# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Base class `BetaCog` and a pile of star-importable names for `ext/beta.py`.

`ext/beta.py` is a git-ignored module where I quickly beta-test things; the bot loads it in subset mode.

It might be a bit silly, but the purpose of the current file is to minimize amount of imports and lines of code
for anything we're going to do in `ext/beta.py`. The performance cost of extra imports is probably
negligible compared to annoyance of typing them manually out every time we need them.

A starting template for `ext/beta.py` is `devtools/templates/fresh_beta.py`.
"""

# ruff: file-ignore[unused-import]

from __future__ import annotations

import asyncio
import datetime as dt
import itertools
import platform
from typing import TYPE_CHECKING, Any, Literal, override

import aiohttp
import twitchio
from twitchio.ext import commands

from config import env
from core import DevComponent
from shared import clock, errors
from shared.concepts import loop
from utils import const

if TYPE_CHECKING:
    from core import Bot, Context


class BetaCog(DevComponent):
    """Base Class for BetaTest cog.

    Used to test random code snippets.
    """

    def __init__(self, bot: Bot) -> None:
        super().__init__(bot)
        self.beta_test.start()

    @loop(count=10)
    async def beta_test(self) -> None:
        """Task that is supposed to run just once to test stuff out."""
        await self.beta_test_task_count_1()

    async def beta_test_task_count_1(self) -> None:
        """Worker function for `self.beta_test` task."""
        raise NotImplementedError
