# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Bot."""

from __future__ import annotations

import asyncio
import contextlib
import enum
import importlib
from typing import TYPE_CHECKING, Any, override

import discord
import twitchio
from loguru import logger
from starlette.responses import PlainTextResponse
from twitchio import eventsub
from twitchio.ext import commands
from twitchio.web import StarletteAdapter

import ext
from config import env
from shared import clock, errors, fmt, fuzzy, globs, runtime
from shared.apis import stv
from shared.concepts import BotBase, LogNotifier
from shared.models import db_row
from shared.scheduler import Scheduler
from utils import const, docs

from .context import Context
from .streamers import Streamer, StreamerIndex
from .stv_token import load_stv_token, register_stv_token_page
from .subscriptions import get_eventsub_subscriptions, get_user_subscriptions, subscription_key
from .timezones import ChatterTimezones

if TYPE_CHECKING:
    import datetime as dt

    from aiohttp import ClientSession
    from starlette.requests import Request
    from twitchio.user import PartialUser

    from shared.concepts.db import Pool
    from shared.scheduler import Job


__all__ = (
    "AdapterEnum",
    "Bot",
)


@db_row
class LoadTokensRow:
    user_id: str
    token: str
    refresh: str


def load_subset() -> dict[str, list[str]]:
    """Load the extensions listed in the git-ignored `devtools/subset.py`, or none if that file doesn't exist."""
    try:
        # imported by name: the file exists only on machines that run subset mode (not in CI or on the VPS),
        # so a plain import would need a `ty: ignore` that is unused on one of them either way
        subset = importlib.import_module("devtools.subset")
    except ModuleNotFoundError:
        logger.warning("Subset mode without `devtools/subset.py`: only `ext.beta` will be loaded.")
        return {}
    return subset.SUBSET


class AdapterEnum(enum.Enum):
    """Where the bot's web adapter is reachable from: only this machine, or the public internet via ngrok."""

    local = "http://localhost:4343"
    remote = "https://parrot-thankful-trivially.ngrok-free.app"

    @property
    def domain(self) -> str:
        """Domain the adapter serves its pages (e.g. Twitch OAuth links) at."""
        return self.value


HEALTH_PATH = "/health"
"""Route the healthcheck heartbeat requests through the public ngrok URL to check that the tunnel is up."""


async def _health(_: Request) -> PlainTextResponse:  # ruff: ignore[unused-async] a sync route would run in a thread
    return PlainTextResponse("ok")


async def _get_profile_image(user: twitchio.PartialUser) -> str | None:
    """Return the user's profile image URL, or None if it can't be fetched."""
    with contextlib.suppress(twitchio.HTTPException):
        return (await user.user()).profile_image.url
    return None


class Bot(BotBase, commands.AutoBot):
    """Main class for IrenesBot.

    Essentially subclass over TwitchIO's Client.
    Used to interact with the Twitch API, EventSub and more.
    Includes TwitchIO's `ext.commands` extension to organize components/commands framework.

    """

    if TYPE_CHECKING:
        owner_id: str
        user: twitchio.User

    def __init__(
        self,
        *,
        session: ClientSession,
        pool: Pool,
        adapter_enum: AdapterEnum,
        is_subset_mode: bool,
        is_test_account: bool,
    ) -> None:
        """Initiate IreBot.

        Parameters
        ----------
        session
            Session
        pool
            Pool
        adapter_enum
            AdapterEnum
        is_subset_mode
            A boolean flag indicating whether we launch the whole bot (e.g. production)
            or just a subset of features (e.g. testing environment).
        is_test_account
            bool
        """
        self.domain: str = adapter_enum.domain
        if adapter_enum is AdapterEnum.local:
            adapter = None
        else:
            adapter = StarletteAdapter(
                host="0.0.0.0",  # ruff: ignore[hardcoded-bind-all-interfaces]
                domain=self.domain,
                eventsub_secret=env.EVENTSUB,
            )

        if is_test_account:
            # test account
            client_id = env.TEST_TWITCH_CLIENT_ID
            client_secret = env.TEST_TWITCH_CLIENT_SECRET
            bot_id = const.UserID.Test
            self.prefixes = ("%",)
            dev_ping = "<@&1337106675433340990>"
        else:
            # production account
            client_id = env.TWITCH_CLIENT_ID
            client_secret = env.TWITCH_CLIENT_SECRET
            bot_id = const.UserID.Bot
            self.prefixes = ("!", "?", "$")
            dev_ping = "<@&1116171071528374394>"

        super().__init__(
            session,
            test=is_test_account,
            dev_ping=dev_ping,
            error_webhook_url=env.WEBHOOK_ERRORS,
            spam_webhook_url=env.WEBHOOK_SPAM,
            notification_webhook_url=env.WEBHOOK_NOTIFICATIONS,
        )
        super(commands.AutoBot, self).__init__(
            client_id=client_id,
            client_secret=client_secret,
            bot_id=bot_id,
            owner_id=const.UserID.Irene,
            prefix=self.prefixes,
            adapter=adapter,  # ty: ignore[invalid-argument-type], it's hinted as `NotRequired` while I need to use `None`.
            # no `subscriptions`: `sync_subscriptions` in `setup_hook` subscribes to whatever the conduit is missing
        )
        self.session: ClientSession = session
        self.pool: Pool = pool
        # Components register their job handlers when they are added (see `add_component`);
        # the scheduler starts running jobs in `setup_hook`.
        self.scheduler: Scheduler = Scheduler(pool, on_error=self.on_scheduler_error)
        self.log_notifier: LogNotifier = LogNotifier(self)
        """Sends warnings and logged errors to the notifications channel, once `setup_hook` starts it."""
        self.timezones: ChatterTimezones = ChatterTimezones(pool)
        """Timezones that chatters saved with ``!timezone``."""

        self.extensions_to_load: tuple[str, ...] = self.get_extensions(
            package=ext,
            subset=load_subset() if is_subset_mode else None,
        )
        logger.info("List of modules ({} total) to load: {}", len(self.extensions_to_load), self.extensions_to_load)
        self.failed_modules: dict[str, str] = {}
        """Modules that failed to (re)load, with the error, so `!modules` can show them; `!load` clears them."""

        self.streamers: dict[str, Streamer] = {}
        self.streamers_index_ready: asyncio.Event = asyncio.Event()
        self.streamer_index: StreamerIndex = StreamerIndex(self)
        self.revoked_subscriptions: list[str] = []
        """EventSub subscriptions Twitch revoked recently, collected so one Discord ping covers all of them."""

        self.stv: stv.StvClient = stv.StvClient(
            bearer_token=env.SEVEN_TV_BEARER,
            bot_7tv_user_id=const.StvID.BOT,
        )
        self.health_url: str | None = None
        """Public URL of the adapter's `/health` route, `None` with the local adapter (no tunnel to check)."""
        if adapter is not None:
            register_stv_token_page(adapter, self)
            adapter.add_route(HEALTH_PATH, _health, methods=["GET"])
            self.health_url = f"{self.domain}{HEALTH_PATH}"

        # initialized later
        self.launch_time: dt.datetime

    # --- ERROR HANDLERS -----------------------------------------------------------------------------------------------
    # Bot subclass contains error handlers for exceptions raised in event listeners and in ctx commands.
    # Note, that the files `shared.concepts.tasks` also contain error handler for tasks.

    COMMAND_SUGGESTION_CUTOFF = 75
    """How similar (0-100) a mistyped command must be to a real one to suggest it."""

    def suggest_command(self, name: str, *, group: commands.Group[Any, ...] | None = None) -> str | None:
        """Find the command name or alias closest to a mistyped ``name``, e.g. ``translate`` for ``transalte``.

        With ``group``, look among its subcommands instead, e.g. ``list`` for ``!remind lsit``.
        """
        choices = list(group.commands if group is not None else self.commands)
        match = fuzzy.extract_one(
            name.lower(), choices, scorer=fuzzy.ratio, score_cutoff=self.COMMAND_SUGGESTION_CUTOFF
        )
        return match[0] if match else None

    SOMETHING_WENT_WRONG_MESSAGE = (
        f"Something went wrong; Irene has been notified about this error {globs.TwitchEmote.CaitThinking}"
    )

    @override
    async def event_command_error(self, payload: commands.CommandErrorPayload) -> None:
        """Event called when an error happens during command invoking."""
        command = payload.context.command
        ctx: Context = payload.context  # ty: ignore[invalid-assignment] we do not use Channel Point commands.
        error = payload.exception

        if command and command.has_error and ctx.error_dispatched:
            return

        if isinstance(error, commands.CommandInvokeError) and error.original:
            # we aren't interested in the chain traceback from invoking:
            error = error.original
        if isinstance(error, (commands.GuardFailure, commands.BadArgument)) and isinstance(
            error.__cause__, errors.BotError
        ):
            # We are interested in __cause__ when it's BotError.
            error = error.__cause__

        match error:
            case commands.CommandNotFound():
                if self.test:
                    # if not `self.test` then we don't need to spam the logs with commands from other bots
                    # for streams that use several bots with the same prefix.
                    logger.info("CommandNotFound: {}", error)
                if ctx.broadcaster.id == self.owner_id:
                    suggestion = self.suggest_command(ctx.invoked_with or "")
                    hint = f' Did you mean "{ctx.prefix}{suggestion}"?' if suggestion is not None else ""
                    await ctx.send(f"Command not found.{hint}")
            case commands.CommandOnCooldown():
                command_name = f"{ctx.prefix}{command.name}" if command else "this command"
                await ctx.send(
                    f"Command {command_name} is on cooldown! "
                    f"Try again in {error.remaining:.0f} sec {const.Stv.Timeloth}",
                )
            case commands.GuardFailure():
                # To make custom responses for default `twitchio` guards - need to cook a bit.
                # (or make our own guards with the same predicates, not like it's anything complex)
                guard_response = {
                    "is_moderator": "Only moderators are allowed to use this command",
                    "is_owner": "Only Irene_Adler__ is allowed to use this command",
                    "is_broadcaster": "Only broadcaster is allowed to use this command",
                }.get(
                    # an example of `.__qualname__`: "is_moderator.<locals>.predicate"
                    (
                        guard_name := "Unknown Guard"
                        if error.guard is None
                        else error.guard.__qualname__.removesuffix(".<locals>.predicate")
                    ),
                    f'For some reason ("{guard_name}") you are not allowed to use this command',
                )
                await ctx.send(f"{guard_response} {const.Ffz.peepoPolice}")
            case commands.MissingRequiredArgument():
                await ctx.send(
                    f'You need to provide "{error.param.name}" argument for this command {const.Ffz.peepoPolice}'
                )
            case commands.BadFlagArgument():
                logger.opt(exception=error.original).error("{}: {}", type(error), error)
                await ctx.send(
                    f"Couldn't convert value '{error.argument}' for flag '{error.flag.name}' "
                    f"to required type/format {const.Stv.dankFix}"
                )
            case commands.FlagError():
                # MissingRequiredFlag, MissingFlagArgument, TooManyFlags: their messages are user-friendly.
                await ctx.send(f"{error} {const.Ffz.peepoPolice}")
            case commands.BadArgument():
                logger.error("{}: {} name={} value={}", type(error), error, error.name, error.value)
                if cause := error.__cause__:
                    logger.opt(exception=cause).error("{}: {}", type(cause), cause)
                await ctx.send(
                    content=(
                        f"Couldn't convert value '{error.value}' for argument '{error.name}' "
                        f"to required type/format {const.Stv.dankFix}"
                    ),
                )
            case _:
                if not await self.respond_per_policy(error, respond=ctx.send):
                    return

                chatter_icon = await _get_profile_image(ctx.chatter)
                broadcaster_icon = await _get_profile_image(ctx.broadcaster)
                embed = (
                    discord
                    .Embed(
                        colour=ctx.chatter.colour.code if ctx.chatter.colour else 0x890620,
                        title=f"Command Error: `!{getattr(ctx.command, 'name', '(unknown command)')}`",
                        description=f"`{ctx.message.text}`",
                    )
                    .set_author(name=f"Chatter {ctx.chatter.display_name}", icon_url=chatter_icon)
                    .set_footer(text=f"Broadcaster: {ctx.broadcaster.display_name}", icon_url=broadcaster_icon)
                )
                fmt.add_args_field(embed, "Command Args", *ctx.args)
                fmt.add_mapping_field(embed, "Command Kwargs", ctx.kwargs)
                if isinstance(error, errors.BotError) and error.data:
                    fmt.add_mapping_field(embed, "BotError Data", error.data)
                await self.error_notification_manager.register(error, embed=embed)

    @override
    async def event_error(self, payload: twitchio.EventErrorPayload) -> None:
        """Event Error."""
        error = payload.error
        original = payload.original

        notify = True
        if isinstance(original, twitchio.ChannelPointsRedemptionAdd):
            # Twitch channel point redeems are somewhat like commands
            # So let's answer them in chat if any errors happened
            # Other listeners probably don't need a response since they don't have a user waiting for it.
            refunded = False
            with contextlib.suppress(twitchio.HTTPException):
                await original.refund(token_for=original.broadcaster.id)
                refunded = True
            suffix = " (refunded)" if refunded else ""

            notify = await self.respond_per_policy(
                error,
                respond=lambda msg: original.respond(f"{msg} {globs.TwitchEmote.FeelsDankMan}{suffix}"),
            )
        elif isinstance(error, errors.BotError):
            notify = error.policy.notify

        if not notify:
            return

        embed = discord.Embed(
            title=f"Event Error: `{getattr(payload.listener, '__qualname__', 'unknown_event')}`",
        )
        if user_input := getattr(original, "user_input", None):
            embed.description = user_input
        if chatter := getattr(original, "user", None):
            chatter_icon = await _get_profile_image(chatter)
            embed.set_author(name=f"Chatter {chatter.display_name}", icon_url=chatter_icon)
        if broadcaster := getattr(original, "broadcaster", None):
            broadcaster_icon = await _get_profile_image(broadcaster)
            embed.set_footer(text=f"Broadcaster: {broadcaster.display_name}", icon_url=broadcaster_icon)
        if isinstance(error, errors.BotError) and error.data:
            fmt.add_mapping_field(embed, "BotError Data", error.data)
        await self.error_notification_manager.register(error, embed=embed)

    # --- STARTING THE BOT ---------------------------------------------------------------------------------------------

    @override
    async def setup_hook(self) -> None:
        """Run setup hook. Method called after `.login` has been called but before the bot is ready.

        TwitchIO OAuth Tokens Magic
        ---------------------------
        To get the required OAuth tokens into the database (first launch, new scopes, or a revoked token):
            1. Run the bot as usual, so its web adapter serves the `/oauth` route;
            2. Get the links from the docs (`docs.OAUTH_LINKS_URL`) or `uv run src/main.py oauth-links`
               and open each one logged into the proper account:
                * bot - bot account (@IrenesBot)
                * personal - my own account
                * public - public accounts
            3. The bot saves the tokens to the database and subscribes to the account's EventSub events.
        """
        self.log_notifier.start()
        await load_stv_token(self)
        # jobs of kinds without a handler just wait, and nothing runs before the bot is ready
        await self.scheduler.start(wait_until=self.wait_until_ready)
        # not an extension: many of them depend on the index, so it can't be unloaded
        await self.add_component(self.streamer_index)
        try:
            await self.sync_subscriptions()
        except Exception:
            # the bot still works without the missing events, and the next restart tries again
            logger.exception("Failed to sync EventSub subscriptions")

        for module in self.extensions_to_load:
            logger.debug("Loading module: {}", module)
            try:
                await self.load_module(module)
            except commands.exceptions.ModuleError as error:
                self.failed_modules[module] = f"{type(error).__name__}: {error.__cause__ or error}"
                embed = discord.Embed(title="Module Load Error", colour=0x12A28A)
                await self.error_notification_manager.register(error, embed=embed)

    # SCHEDULER

    @override
    async def add_component(self, component: commands.Component, /) -> None:
        """Add a component and register its scheduler job handlers (methods marked with `@scheduler.handler`)."""
        await super().add_component(component)
        self.scheduler.register_handlers(component)

    @override
    async def remove_component(self, name: str, /) -> commands.Component | None:
        """Remove a component and unregister its scheduler job handlers."""
        component = await super().remove_component(name)
        if component is not None:
            self.scheduler.unregister_handlers(component)
        return component

    async def on_scheduler_error(self, error: BaseException, job: Job | None) -> None:
        """Notify developers about an error of a scheduled job's handler (or of the scheduler itself)."""
        if not isinstance(error, Exception):
            return
        if job is None:
            embed = discord.Embed(colour=0xFF8243, title="Scheduler Error")
        else:
            embed = discord.Embed(
                colour=0xFF8243,
                title=f"Scheduled Job Error: `{job.kind}` #{job.id}",
                description=f"Attempt {job.attempts + 1}, due {clock.discord(job.due_at, 'f', 'R')}.",
            )
            fmt.add_mapping_field(
                embed,
                name="Job",
                mapping={"key": job.key, "user_id": job.user_id, "when": job.when, "rule": job.rule, **job.data},
            )
        await self.error_notification_manager.register(error, embed=embed)

    @override
    async def close(self, **options: Any) -> None:
        """Stop running scheduled jobs (their handlers still need Twitch and the database), then close the bot."""
        await self.scheduler.close()
        await super().close(**options)
        await self.log_notifier.stop()  # last, so warnings from closing get sent too; the session is still open

    @override
    async def event_oauth_authorized(self, payload: twitchio.authentication.UserTokenPayload) -> None:
        """Triggered when a (new) user authorizes the bot scopes using oauth link.

        Conduits require subscribing to new users or updated oauth scopes urls.

        Source
        ------
        Example `basic_conduits.py` by TwitchIO:
        * https://github.com/PythonistaGuild/TwitchIO/blob/main/examples/basic_conduits/main.py
        """
        await self.add_token(payload.access_token, payload.refresh_token)

        if payload.user_id is None:
            return

        if payload.user_id == self.bot_id:
            # The bot's channel itself gets no subscriptions, but every channel's chat ones depend on this account:
            # a password change revokes them all, and authorizing the account again doesn't bring them back.
            await self.sync_subscriptions()
            return

        await self.streamer_index.add([payload.user_id])

        subs: list[eventsub.SubscriptionPayload] = get_user_subscriptions(payload.user_id, self.bot_id)
        resp: twitchio.MultiSubscribePayload = await self.multi_subscribe(subs)
        if resp.errors:
            logger.warning("Failed to subscribe to: {!r}, for user: {}", resp.errors, payload.user_id)

    async def sync_subscriptions(self) -> None:
        """Subscribe to the EventSub subscriptions the bot needs that aren't enabled on its conduit.

        Runs on every start, so subscriptions added in code, revoked ones and a fresh conduit all get fixed by
        a restart. Usually nothing is missing, and it costs one or two requests.
        """
        needed = await get_eventsub_subscriptions(self.pool, test_account=self.test)
        existing = await self.fetch_eventsub_subscriptions(conduit_id=self.conduit_info.id)
        enabled = {
            subscription_key(sub.type, sub.version, sub.condition)
            async for sub in existing.subscriptions
            if sub.status == "enabled"
        }
        missing = [sub for sub in needed if subscription_key(sub.type, sub.version, sub.condition) not in enabled]
        if not missing:
            logger.info("EventSub: all {} subscriptions are enabled", len(needed))
            return

        logger.info("EventSub: subscribing to {} of {}: {}", len(missing), len(needed), [sub.type for sub in missing])
        resp = await self.multi_subscribe(missing)
        if resp.errors:
            logger.warning("EventSub: failed to subscribe to: {!r}", resp.errors)

    async def event_subscription_revoked(self, payload: twitchio.SubscriptionRevoked) -> None:
        """Notify me when Twitch revokes an EventSub subscription of the bot's or my own account.

        That happens after a password change on one of them, and the bot can't fix it by itself: the token behind
        the subscription is dead, so the account has to authorize the bot again, which resubscribes
        (`event_oauth_authorized`). Other streamers' revocations only get logged: they mean the streamer
        disconnected the bot, which is their call, and authorizing again resubscribes them too.
        """
        condition = payload.raw.get("condition", {})
        users = {str(user) for user in condition.values() if user}
        if not users & {self.bot_id, self.owner_id}:
            logger.info("Twitch revoked EventSub {} ({}) for {}", payload.type, payload.reason.value, condition)
            return

        self.revoked_subscriptions.append(f"`{payload.type}` ({payload.reason.value}) for {', '.join(sorted(users))}")
        logger.warning("Twitch revoked EventSub {} ({}) for {}", payload.type, payload.reason.value, condition)
        if len(self.revoked_subscriptions) > 1:
            return  # the first one's notification below includes this one

        # a password change revokes several subscriptions at once: send one notification for all of them
        await asyncio.sleep(10.0)
        revoked, self.revoked_subscriptions = self.revoked_subscriptions, []
        await self.notify_developers(
            f"Twitch revoked {len(revoked)} EventSub subscription(s), the bot no longer gets those events:\n"
            + "\n".join(f"* {line}" for line in revoked)
            + f"\nAuthorize the bot again from those accounts with the links in the docs: <{docs.OAUTH_LINKS_URL}>"
        )

    @override
    async def add_token(self, token: str, refresh: str) -> twitchio.authentication.ValidateTokenPayload:
        """Add token to the twitchio client and into the bot's database.

        Source
        ------
        Quickstart guide by TwitchIO:
        * https://twitchio.dev/en/latest/getting-started/quickstart.html
        """
        # Make sure to call super() as it will add the tokens internally and return us some data...
        resp: twitchio.authentication.ValidateTokenPayload = await super().add_token(token, refresh)

        # TwitchIO refreshes an expired or expiring token while adding it: store the pair it actually holds.
        stored = self.tokens.get(resp.user_id) if resp.user_id is not None else None
        if stored is not None:
            token, refresh = stored["token"], stored["refresh"]

        # Store our tokens in a simple SQLite Database when they are authorized...
        query = """
            INSERT INTO tokens
            (user_id, token, refresh)
            VALUES ($1, $2, $3)
            ON CONFLICT(user_id)
            DO UPDATE SET
                token = excluded.token,
                refresh = excluded.refresh
            RETURNING display_name;
        """
        display_name = await self.pool.fetchval(query, resp.user_id, token, refresh)
        if resp.user_id is not None and display_name is None:
            # Probably new user joined - let's give them a name
            user = await self.create_partialuser(resp.user_id).user()
            query = "UPDATE tokens SET display_name = $1 WHERE user_id = $2;"
            await self.pool.execute(query, user.display_name, user.id)
            logger.info("Added a new streamer {} (@{}) to the database", user.id, user.display_name)

            # let's moderate the bot immediately
            await user.add_moderator(self.user.id)

            try:
                await self.notify_developers(f"New streamer authorized the bot: {user.display_name} (`{user.id}`)")
            except discord.HTTPException:
                # Discord being down must not fail the streamer's authorization: their token is already saved
                logger.exception("Failed to notify developers about the new streamer {}", user.id)

        logger.info("Added token to the database for user: {}", resp.user_id)
        return resp

    @override
    async def load_tokens(self, _: str | None = None) -> None:  # _ is `path`
        # We don't need to call this manually, it is called in .login() from .start() internally...
        query = "SELECT user_id, token, refresh FROM tokens"
        for row in await self.pool.fetch_as(LoadTokensRow, query):
            try:
                await self.add_token(row.token, row.refresh)
            except twitchio.InvalidTokenException:
                # The user revoked the bot's access: skip them instead of failing the whole login.
                # Their row stays, and authorizing again through the OAuth link replaces the token.
                logger.warning("Skipped the token of user {}: it is invalid and could not be refreshed", row.user_id)

    async def event_token_refreshed(self, payload: twitchio.TokenRefreshedPayload) -> None:
        """Save a token TwitchIO refreshed while running, so a restart loads the current pair."""
        query = "UPDATE tokens SET token = $1, refresh = $2 WHERE user_id = $3;"
        await self.pool.execute(query, payload.token, payload.refresh_token, payload.user_id)
        logger.debug("Saved the refreshed token of user {}", payload.user_id)

    @override
    def get_context(
        self,
        payload: twitchio.ChatMessage | twitchio.ChannelPointsRedemptionAdd | twitchio.ChannelPointsRedemptionUpdate,
        *,
        cls: Any = Context,
    ) -> Context:
        # they have channel points commands but I'm not using it (yet)
        return super().get_context(payload, cls=cls)

    # @override  # interesting that it's not an override
    async def event_ready(self) -> None:
        """Event that is dispatched when the `Client` is ready and has completed login."""
        logger.info("{} is ready as @{} (id={})", self.__class__.__name__, self.user.display_name, self.bot_id)
        runtime.notify_ready()

        if not hasattr(self, "launch_time"):
            # who knows maybe it triggers many times like `discord.py`
            self.launch_time = clock.utcnow()

    # SHORTCUTS AND UTILITIES

    def is_online(self, user_id: str) -> bool:
        """Whether the user is online.

        This relies on `self.streamers` index.
        For proper request - we need to use twitchio's `.fetch_streams` method.
        """
        return self.get_streamer(user_id).online

    def get_streamer(self, user_id: str) -> Streamer:
        """Get streamer from the bot's streamer index."""
        try:
            return self.streamers[user_id]
        except KeyError:
            msg = f"{user_id} is not in the bot's streamer index: they haven't authorized the bot."
            raise errors.SomethingWentWrongError(msg) from None

    def irene(self) -> PartialUser:
        """Create partial user for @Irene_Adler__ (the bot's owner)."""
        return self.create_partialuser(self.owner_id)
