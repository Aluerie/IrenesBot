# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Developer controls: load/reload/unload modules, restart or stop the bot, the healthcheck heartbeat.

Also the "I reloaded myself" announcement in my chat.
"""

from __future__ import annotations

import asyncio
import re
from typing import TYPE_CHECKING, ClassVar, override

import aiohttp
from loguru import logger
from twitchio.ext import commands

import ext
from config import env
from core import DevComponent
from shared import errors, fmt, fuzzy, gh, runtime
from shared.concepts import loop
from utils import const, guards

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable

    from core import Bot, Context


__all__ = ("Control",)

PREFIX = f"{ext.__name__}."


def short_name(module: str) -> str:
    """Strip the `ext.` prefix: `ext.public.seven_tv` -> `public.seven_tv`."""
    return module.removeprefix(PREFIX)


class Control(DevComponent):
    """Developer controls: load/reload/unload modules, restart or stop the bot, the healthcheck heartbeat.

    It also announces in my chat that the bot is up, with the commit it runs.
    """

    ALIASES: ClassVar[dict[str, str]] = {
        "7tv": "public.seven_tv",
        "stv": "public.seven_tv",
    }
    """Nicknames for modules whose short name is ambiguous or hard to type."""

    def __init__(self, bot: Bot) -> None:
        super().__init__(bot)
        self.heartbeat_task.add_exception_type(aiohttp.ClientError, TimeoutError)

    @override
    async def component_load(self) -> None:
        # only prod (`BOT_ENV=prod`) pings, so a bot running at home doesn't keep the check green
        if runtime.is_prod():
            self.heartbeat_task.start()
        await super().component_load()

    @override
    async def component_teardown(self) -> None:
        self.heartbeat_task.stop()
        await super().component_teardown()

    @commands.Component.listener(name="ready")
    async def announce_reloaded(self) -> None:
        """Say in my chat that the bot is up, with the commit it runs, so a deploy or a restart shows up there."""
        if not runtime.is_prod():
            return
        commit = gh.get_last_commit()
        message = (
            f"{const.Stv.hi} I reloaded myself: <{commit.short_sha2}> "
            f"({commit.utc_dt:%H:%M %d/%b/%y} UTC) {commit.emojified_full_title}"
        )
        await self.bot.irene().send_message(
            sender=self.bot.bot_id, message=fmt.shorten(message, const.MAX_MESSAGE_LENGTH)
        )

    # --- PROCESS ------------------------------------------------------------------------------------------------------

    @guards.is_production()
    @commands.command(aliases=["kill"])
    async def maintenance(self, ctx: Context) -> None:
        """Kill the bot process on VPS.

        Usable for bot testing so I don't have double responses.

        Note that this will turn off the whole bot functionality so things like main bot alerts will also stop.
        """
        await ctx.send("Shutting down the bot in 3 2 1")
        await asyncio.sleep(3.0)
        try:
            await asyncio.create_subprocess_shell("sudo systemctl stop irebot")
        except Exception:
            logger.exception("Failed to Stop the bot's process")
            # it might not go off
            await ctx.send("Something went wrong.")

    @guards.is_production()
    @commands.command(aliases=["restart"])
    async def reboot(self, ctx: Context) -> None:
        """Restart the bot process on VPS.

        Usable to restart the bot without logging to VPS machine or committing something.
        """
        await ctx.send("Rebooting in 3 2 1")
        await asyncio.sleep(3.0)
        try:
            await asyncio.create_subprocess_shell("sudo systemctl restart irebot")
        except Exception:
            logger.exception("Failed to Restart the bot's process")
            # it might not go off
            await ctx.send("Something went wrong.")

    # --- MODULES ------------------------------------------------------------------------------------------------------

    def loaded_modules(self) -> list[str]:
        """Names of the loaded extension modules, e.g. `ext.public.seven_tv`."""
        return sorted(name for name in self.bot.modules if name.startswith(PREFIX))

    def resolve(self, query: str, candidates: Iterable[str]) -> str:
        """Turn what I typed into the full name of one of `candidates`.

        Accepts the full name (`ext.public.seven_tv`), the name without `ext.` (`public.seven_tv`),
        the bare module name (`seven_tv`), a nickname from `ALIASES` (`stv`) or a fuzzy abbreviation (`svntv`).

        Raises
        ------
        errors.BadUserInputError
            Nothing matches, or several modules match equally well.
        """
        by_short = {short_name(name): name for name in candidates}
        query = query.lower().removeprefix(PREFIX).replace("/", ".")
        query = self.ALIASES.get(query, query)

        if query in by_short:
            return by_short[query]

        same_stem = [short for short in by_short if short.rpartition(".")[2] == query]
        if len(same_stem) == 1:
            return by_short[same_stem[0]]
        if same_stem:
            matches = same_stem
        else:
            # (length of the matched span, its start, name): a shorter span is a closer match
            scored = fuzzy.finder(query, by_short, raw=True)
            if len(scored) == 1 or (len(scored) > 1 and scored[0][0] < scored[1][0]):
                return by_short[scored[0][2]]
            matches = [short for _, _, short in scored]

        if not matches:
            msg = f'No module matches "{query}" {const.Stv.How2Read}'
            raise errors.BadUserInputError(msg)
        msg = f'"{query}" is ambiguous, did you mean: {", ".join(matches[:5])}?'
        raise errors.BadUserInputError(msg)

    async def run_on_modules(
        self,
        ctx: Context,
        action: Callable[[str], Awaitable[None]],
        verb: str,
        modules: list[str],
    ) -> None:
        """Run `action` on each module, then report in one message which ones succeeded and which ones failed."""
        done: list[str] = []
        failed: list[str] = []
        for module in modules:
            try:
                await action(module)
            except Exception as exc:  # report every failure in chat and keep going
                logger.exception("!{} - failed for {}", verb, module)
                self.bot.failed_modules[module] = f"{type(exc).__name__}: {exc.__cause__ or exc}"
                failed.append(f"{short_name(module)} ({type(exc).__name__})")
            else:
                logger.info("!{} - {} {}", verb, verb, module)
                self.bot.failed_modules.pop(module, None)
                done.append(short_name(module))

        parts = []
        if done:
            parts.append(f"{const.Stv.DankApprove} {verb}ed {', '.join(done)}")
        if failed:
            parts.append(f"{const.Stv.dankFix} failed: {', '.join(failed)}")
        await ctx.send(" \N{BULLET} ".join(parts))

    @staticmethod
    def split(names: str) -> list[str]:
        """Split `"mmrbot, tags  stv"` into `["mmrbot", "tags", "stv"]`."""
        return [name for name in re.split(r"[\s,]+", names) if name]

    @commands.command()
    async def load(self, ctx: Context, *, names: str) -> None:
        """Load one or more modules that aren't loaded yet, e.g. `!load tags timers`."""
        loaded = set(self.loaded_modules())
        available = [name for name in self.bot.get_extensions(package=ext) if name not in loaded]
        modules = [self.resolve(name, available) for name in self.split(names)]
        await self.run_on_modules(ctx, self.bot.load_module, "load", modules)

    @commands.command()
    async def reload(self, ctx: Context, *, names: str) -> None:
        """Reload one or more loaded modules, e.g. `!reload stv tags`, or every one of them with `!reload all`."""
        loaded = self.loaded_modules()
        if names.strip().lower() == "all":
            modules = loaded
        else:
            modules = [self.resolve(name, loaded) for name in self.split(names)]
        await self.run_on_modules(ctx, self.bot.reload_module, "reload", modules)

    @commands.command()
    async def unload(self, ctx: Context, *, names: str) -> None:
        """Unload one or more loaded modules, e.g. `!unload timers`."""
        loaded = self.loaded_modules()
        modules = [self.resolve(name, loaded) for name in self.split(names)]
        await self.run_on_modules(ctx, self.bot.unload_module, "unload", modules)

    @commands.command(name="modules", aliases=["extensions", "components"])  # module != component but whatever
    async def list_modules(self, ctx: Context) -> None:
        """List loaded modules by category, then the ones that failed to load.

        Example response: "public: first, fun, meta" and "failed: personal.tags (ModuleLoadFailure: ...)".
        """
        index: dict[str, list[str]] = {}
        for module in self.loaded_modules():
            category, _, name = short_name(module).rpartition(".")
            index.setdefault(category or "other", []).append(name)

        for category, names in index.items():
            await ctx.send(f"{const.Stv.DankDolmes} {category}: {', '.join(names)}")

        if self.bot.failed_modules:
            failed = " \N{BULLET} ".join(
                f"{short_name(module)} ({error})"[:120] for module, error in self.bot.failed_modules.items()
            )
            await ctx.send(f"{const.Stv.dankFix} failed: {failed}")

    # --- HEALTHCHECK --------------------------------------------------------------------------------------------------

    @loop(minutes=5, wait_for_ready=True)
    async def heartbeat_task(self) -> None:
        """Ping the healthchecks.io check, which alerts me when these pings stop coming.

        Skips the ping unless every conduit websocket shard is connected to Twitch, the database answers
        and the bot's web pages (Twitch OAuth, the 7TV token page) are reachable through the public ngrok URL.
        """
        if not env.HEALTHCHECK_URL:
            return
        sockets = self.bot.conduit_info.websockets
        if not sockets or not all(socket.connected for socket in sockets.values()):
            logger.warning("Healthcheck: skipping the ping, not every conduit websocket is connected: {}", sockets)
            return
        try:
            await self.bot.pool.fetchval("SELECT 1")
        except Exception as exc:  # ruff: ignore[blind-except] any database failure just means "not healthy"
            logger.warning("Healthcheck: skipping the ping, the database doesn't answer: {!r}", exc)
            return
        if (problem := await self.check_tunnel()) is not None:
            logger.warning("Healthcheck: skipping the ping, the ngrok tunnel is down: {}", problem)
            return
        async with self.bot.session.get(env.HEALTHCHECK_URL, timeout=aiohttp.ClientTimeout(total=10)) as response:
            response.raise_for_status()

    async def check_tunnel(self) -> str | None:
        """Request the bot's own `/health` route through the public ngrok URL.

        Returns
        -------
        str | None
            What went wrong, or `None` when the bot answered (or runs with the local adapter, so there's no tunnel).
            A dropped tunnel shows up as a connection error or as ngrok's own error page, e.g. `ERR_NGROK_3200`.
        """
        if self.bot.health_url is None:
            return None
        try:
            async with self.bot.session.get(
                self.bot.health_url,
                # without it, ngrok's free plan may answer with its "you are about to visit" page instead of the bot
                headers={"ngrok-skip-browser-warning": "1"},
                timeout=aiohttp.ClientTimeout(total=10),
                allow_redirects=False,
            ) as response:
                if (error_code := response.headers.get("ngrok-error-code")) is not None:
                    return f"ngrok answered {response.status} {error_code}"
                body = await response.text()
                if response.status != 200 or body != "ok":
                    return f"unexpected answer {response.status}: {body[:100]!r}"
        except (aiohttp.ClientError, TimeoutError) as exc:
            return repr(exc)
        return None


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Control(bot))
