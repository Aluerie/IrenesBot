# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Keep the Dota 2 hero emote set complete.

The bot's Dota commands name heroes by their `Hero` enum names, and the emote set
`const.StvID.DOTA_HEROES_EMOTE_SET` turns those names into hero icons in chat.
When steam.py's `Hero` enum gets a new hero, this uploads its icon from Valve's CDN to 7TV
and adds it to the set under the enum name. It never removes or renames anything:
the set also holds rank medals and player slot colours.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, override

from loguru import logger
from steam.ext.dota2 import Hero
from twitchio.ext import commands

from core import DevComponent
from shared.concepts import loop
from shared.errors import SomethingWentWrongError
from utils import const

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("HeroEmotes",)


HERO_ICON_URL = "https://cdn.steamstatic.com/apps/dota2/images/dota_react/heroes/icons/{slug}.png"


class HeroEmotes(DevComponent):
    """Add the missing hero icons to the Dota 2 hero emote set."""

    @override
    async def component_load(self) -> None:
        self.sync_hero_emotes.start()
        await super().component_load()

    @override
    async def component_teardown(self) -> None:
        self.sync_hero_emotes.cancel()
        await super().component_teardown()

    async def missing_heroes(self) -> list[Hero]:
        """Heroes that have no emote under their enum name in the set."""
        emote_set = self.bot.stv.create_partial_emote_set(const.StvID.DOTA_HEROES_EMOTE_SET)
        names = {emote.alias for emote in await emote_set.fetch_all_emotes()}
        return [hero for hero in Hero if hero and hero.name not in names]

    async def add_hero_emote(self, hero: Hero) -> str:
        """Upload the hero's icon and add it to the set.

        Returns
        -------
        str
            7TV link of the new emote.
        """
        url = HERO_ICON_URL.format(slug=hero.slug_name)
        async with asyncio.timeout(20), self.bot.session.get(url) as response:
            if not response.ok:
                msg = f"Valve's CDN answered {response.status} for {url}"
                raise SomethingWentWrongError(msg)
            image = await response.read()

        emote = await self.bot.stv.upload_emote(hero.name, image, filename=f"{hero.slug_name}.png", tags=["dota2"])
        emote_set = self.bot.stv.create_partial_emote_set(const.StvID.DOTA_HEROES_EMOTE_SET)
        await emote_set.add_emote(emote.id, emote_alias=hero.name)
        return emote.url(no_https=False)

    async def sync(self) -> str:
        """Add every missing hero to the set and tell developers what happened.

        Returns
        -------
        str
            Human-readable outcome.
        """
        missing = await self.missing_heroes()
        if not missing:
            result = "Dota 2 hero emote set has every hero."
            logger.debug(result)
            return result

        lines: list[str] = []
        for hero in missing:
            try:
                link = await self.add_hero_emote(hero)
            except Exception as exc:
                logger.exception("Failed to add the {} hero emote", hero.name)
                lines.append(f"Failed to add {hero.name}: {exc}")
            else:
                logger.info("Added the {} hero emote: {}", hero.name, link)
                lines.append(f"Added {hero.name}: {link}")

        result = "\n".join(lines)
        await self.bot.notify_developers(f"Dota 2 hero emote set:\n{result}")
        return result

    @loop(hours=24, wait_for_ready=True)
    async def sync_hero_emotes(self) -> None:
        """Add new heroes' emotes (on start-up and every day)."""
        await self.sync()

    @commands.command()
    async def hero_emotes(self, ctx: Context) -> None:
        """Add the missing heroes to the Dota 2 hero emote set right now."""
        await ctx.send((await self.sync()).replace("\n", " | "))


async def setup(bot: Bot) -> None:
    """Load HeroEmotes."""
    await bot.add_component(HeroEmotes(bot))
