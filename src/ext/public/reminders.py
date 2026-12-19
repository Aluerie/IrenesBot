# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Reminders: ``!remind 10m stretch`` pings you in chat when the time comes.

* One-off ("10m", "tomorrow 3pm", "18:00 AEST") or repeating ("every friday 18:00") reminders.
* ``!remind live <text>`` pings you when the channel goes live.
* ``!remind here <text>`` waits for you instead: it arrives the next time you come back to the chat.
* A ping you don't answer within 10 minutes counts as missed: the bot repeats it on your next message.
* A timezone saved with ``!timezone AEST`` makes "3pm" mean 3pm on your clocks.

Reminders are jobs of `shared.scheduler`, so they survive restarts. A reminder arrives as a reply
to the chat message it was set with (or as a plain message if that one is gone).
"""

from __future__ import annotations

import datetime as dt
import textwrap
from typing import TYPE_CHECKING, Final, TypedDict, override

import twitchio
from loguru import logger
from twitchio.ext import commands

from core import Component
from shared import clock, errors, scheduler
from shared.timeparse import describe, describe_rule, split_time
from utils import const
lazy from shared.scheduler import Job

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Reminders",)

KIND: Final = "reminder"
LIVE_KIND: Final = "live_reminder"
"""Reminders for when the stream starts: the `stream_online` event runs them right away (`Scheduler.run_now`)."""
LIVE_EXPIRES_AFTER: Final = dt.timedelta(days=30)
"""A stream-start reminder whose stream didn't start this long is dropped quietly (its due time is this expiry)."""
HERE_KIND: Final = "here_reminder"
"""Reminders that wait for the chatter to come back to the chat (``!remind here``) instead of a time."""
MISSED_KIND: Final = "missed_reminder"
"""Pings the chatter didn't answer: repeated on their next message, unless that message shows they saw the ping."""
WAITING_KINDS: Final = (HERE_KIND, MISSED_KIND)
"""Reminders that arrive on the chatter's next message in the channel."""
USER_KINDS: Final = (KIND, LIVE_KIND, HERE_KIND)
"""Reminders chatters set themselves: they count towards the limit and show in ``!remind list``."""
WAIT_EXPIRES_AFTER: Final = dt.timedelta(days=30)
"""A reminder waiting for the chatter's message this long is dropped quietly (its due time is this expiry)."""
PRESENCE_WINDOW: Final = dt.timedelta(minutes=10)
"""A message this soon after a ping means the chatter saw it. ``!remind here`` waits for a message after
this much silence, so it doesn't arrive while the chatter is still chatting."""
TIMEZONE: Final = "UTC"
"""Clock times like "3pm" are read on these clocks, unless the chatter saved a timezone (``!timezone``)
or names one ("3pm EST", "18:00 AEST"): Twitch doesn't tell the bot anybody's timezone."""
MAX_TEXT_LENGTH: Final = 300
MAX_REMINDERS_PER_USER: Final = 10
"""Limit per chatter (the bot owner has none), so the chat doesn't turn into a reminder spam."""
LATE_AFTER: Final = dt.timedelta(minutes=5)
"""Reminders later than this apologize for it (e.g. the bot was offline at the time)."""
USAGE: Final = (
    'Usage: "!remind 10m stretch", "!remind tomorrow 3pm water the plants", "!remind every friday 18:00 AEST lunch", '
    '"!remind live <text>", "!remind here <text>". Also: "!remind list", "!remind delete <id>", "!remind clear". '
    'Save your timezone with "!timezone <timezone>".'
)


class ReminderData(TypedDict, closed=True):
    """Data of a reminder job; the chatter is the job's `user_id`, the channel (broadcaster) its `guild_id`."""

    text: str
    user_name: str
    """Display name of the chatter, to mention them."""
    message_id: str | None
    """The chat message the reminder replies to when it arrives."""


def shorten(text: str, width: int = 60) -> str:
    """Shorten the text of a reminder for chat replies."""
    return textwrap.shorten(text, width=width, placeholder="…")


def missed_key(job_id: int) -> str:
    """Get the key of a reminder's missed-ping job: one per reminder, so the repeats of one don't pile up."""
    return f"missed:{job_id}"


class Reminders(Component):
    """Reminders in chat."""

    def __init__(self, bot: Bot) -> None:
        super().__init__(bot)
        self.jobs: scheduler.Scheduler = bot.scheduler
        self.waiting: dict[tuple[int, int], dt.datetime | None] = {}
        """(chatter ID, channel ID) of chatters with reminders waiting for their message, so the message listener
        only queries the database for them. Values are when they last chatted there (`None`: not since the start)."""

    @override
    async def component_load(self) -> None:
        for kind in WAITING_KINDS:
            for job in await self.jobs.fetch(kind):
                if job.user_id is not None and job.guild_id is not None:
                    self.waiting[job.user_id, job.guild_id] = None
        await super().component_load()

    # --- COMMANDS -----------------------------------------------------------------------------------------------------

    def name_of(self, ctx: Context) -> str:
        """Get the chatter's name to mention them."""
        return ctx.chatter.display_name or ctx.chatter.name or ctx.chatter.id

    def check_length(self, text: str) -> None:
        """Refuse reminders too long for chat."""
        if len(text) > MAX_TEXT_LENGTH:
            msg = f"Reminders must be at most {MAX_TEXT_LENGTH} characters long."
            raise errors.BadUserInputError(msg)

    async def check_limit(self, ctx: Context) -> None:
        """Refuse a new reminder to chatters (but the owner) who have the most they may have."""
        if self.is_dev(ctx.chatter.id):
            return
        user_id = int(ctx.chatter.id)
        total = sum([await self.jobs.count(kind, user_id=user_id) for kind in USER_KINDS])
        if total >= MAX_REMINDERS_PER_USER:
            msg = f"You have {MAX_REMINDERS_PER_USER} reminders already, delete some with !remind delete <id> first."
            raise errors.BadUserInputError(msg)

    @commands.cooldown(rate=3, per=30, key=commands.BucketType.chatter)
    @commands.group(name="remind", aliases=["remindme", "reminder"], invoke_fallback=True)
    async def remind_group(self, ctx: Context, *, text: str = "") -> None:
        """⏰ Remind you in chat after some time, at some time, or again and again.

        Start with the time, then say what to remind of: ``!remind 10m stretch``,
        ``!remind tomorrow 3pm water the plants``, ``!remind every friday 18:00 lunch``.
        Clock times like "3pm" are in UTC, unless you name your timezone (``!remind 18:00 AEST stretch``)
        or save it with ``!timezone AEST``. The reminder arrives as a reply to your message.
        If you don't write in chat within 10 minutes after it, it arrives again on your next message.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !remind tomorrow 3pm water the plants
           IrenesBot: @AliceChatter okay, reminder #42: Sun 20 Dec 2026, 15:00 UTC (in 22 hours) DankApprove
           ChloeChatter: !remind every friday 18:00 AEST pay the bills
           IrenesBot: @ChloeChatter okay, reminder #43: every Fri, first: Fri 25 Dec 2026, 18:00 AEDT (in 5 days 14
              hours) DankApprove
           IrenesBot: @ChloeChatter ⏰ pay the bills (🔁 every Fri, !remind delete 43 to stop)
        """
        if not text.strip():
            raise errors.BadUserInputError(USAGE)

        now = clock.utcnow()
        timezone = await self.bot.timezones.get(ctx.chatter.id) or TIMEZONE
        parsed, rest = split_time(text, now=now, timezone=timezone)
        rest = rest or "⏰"
        self.check_length(rest)
        await self.check_limit(ctx)

        data: ReminderData = {"text": rest, "user_name": self.name_of(ctx), "message_id": ctx.message.id}
        job = await self.jobs.schedule(
            KIND,
            parsed.when,
            data=data,
            user_id=int(ctx.chatter.id),
            guild_id=int(ctx.broadcaster.id),
            rule=parsed.rule,
        )
        await ctx.send(
            f"@{self.name_of(ctx)} okay, reminder #{job.id}: "
            f"{describe(parsed, now=now, timezone=timezone)} {const.Stv.DankApprove}"
        )

    @remind_group.command(name="live", aliases=["stream", "online"])
    async def remind_live(self, ctx: Context, *, text: str = "") -> None:
        """🔴 Remind you when this channel goes live, e.g. ``!remind live watch the start``.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !remind live watch the start
           IrenesBot: @AliceChatter okay, reminder #44: I'll ping you when the stream starts (if it does within 30 days)
              DankApprove
           IrenesBot: @AliceChatter 🔴 the stream is live: watch the start
        """
        self.check_length(text)
        await self.check_limit(ctx)
        data: ReminderData = {"text": text or "🔴", "user_name": self.name_of(ctx), "message_id": ctx.message.id}
        job = await self.jobs.schedule(
            LIVE_KIND,
            clock.utcnow() + LIVE_EXPIRES_AFTER,
            data=data,
            user_id=int(ctx.chatter.id),
            guild_id=int(ctx.broadcaster.id),
        )
        days = LIVE_EXPIRES_AFTER.days
        await ctx.send(
            f"@{self.name_of(ctx)} okay, reminder #{job.id}: I'll ping you when the stream starts "
            f"(if it does within {days} days) {const.Stv.DankApprove}"
        )

    @remind_group.command(name="here", aliases=["back"])
    async def remind_here(self, ctx: Context, *, text: str = "") -> None:
        """👀 Remind you the next time you come back to this chat, e.g. ``!remind here check the clip``.

        It arrives as a reply to your first message here after at least 10 minutes of silence
        (if you come back within 30 days).

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !remind here check the clip
           IrenesBot: @AliceChatter okay, reminder #45: I'll remind you when you're back in this chat DankApprove
           AliceChatter: hi chat
           IrenesBot: @AliceChatter 👋 check the clip (reminder #45, set 3 hours ago)
        """
        if not text.strip():
            msg = 'Say what to remind you of, e.g. "!remind here check the clip".'
            raise errors.BadUserInputError(msg)
        self.check_length(text)
        await self.check_limit(ctx)
        user_id, channel_id = int(ctx.chatter.id), int(ctx.broadcaster.id)
        data: ReminderData = {"text": text, "user_name": self.name_of(ctx), "message_id": ctx.message.id}
        now = clock.utcnow()
        job = await self.jobs.schedule(
            HERE_KIND, now + WAIT_EXPIRES_AFTER, data=data, user_id=user_id, guild_id=channel_id
        )
        self.waiting[user_id, channel_id] = now
        await ctx.send(
            f"@{self.name_of(ctx)} okay, reminder #{job.id}: I'll remind you when you're back in this chat "
            f"{const.Stv.DankApprove}"
        )

    @remind_group.command(name="list", aliases=["all"])
    async def remind_list(self, ctx: Context) -> None:
        """📋 Show your reminders in this channel.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !remind list
           IrenesBot: @AliceChatter your reminders: #42 in 22 hours: water the plants | #44 🔴 when live: watch the
              start | #45 👋 when you're back: check the clip
        """
        user_id, channel_id = int(ctx.chatter.id), int(ctx.broadcaster.id)
        jobs: list[Job[ReminderData]] = [
            job for kind in USER_KINDS for job in await self.jobs.fetch(kind, user_id=user_id, guild_id=channel_id)
        ]
        if not jobs:
            await ctx.send(f"@{self.name_of(ctx)} you don't have any reminders here.")
            return
        now = clock.utcnow()
        entries: list[str] = []
        for job in jobs:
            if job.kind == LIVE_KIND:
                when = "🔴 when live"
            elif job.kind == HERE_KIND:
                when = "👋 when you're back"
            else:
                when = f"in {clock.human_datetime_diff(job.fire_at, relative_to=now, max_units=1)}"
                if job.rule is not None:
                    when += f" (🔁 {describe_rule(job.rule)})"
            entries.append(f"#{job.id} {when}: {shorten(job.data['text'], 40)}")
        await ctx.chunk_send(f"@{self.name_of(ctx)} your reminders: " + " | ".join(entries))

    @remind_group.command(name="delete", aliases=["cancel", "remove", "del", "stop"])
    async def remind_delete(self, ctx: Context, reminder_id: int) -> None:
        """🗑️ Delete one of your reminders by its ID (a repeating one stops).

        For example ``!remind delete 12``; the IDs are in ``!remind list``.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !remind delete 43
           IrenesBot: @ChloeChatter deleted reminder #43: pay the bills
        """
        user_id = int(ctx.chatter.id)
        deleted = None
        for kind in USER_KINDS:
            deleted = await self.jobs.delete(reminder_id, kind=kind, user_id=user_id)
            if deleted is not None:
                break
        if deleted is None:
            msg = f"You don't have a reminder #{reminder_id}, see !remind list."
            raise errors.BadUserInputError(msg)
        await self.jobs.delete_by_key(missed_key(reminder_id))  # its missed ping isn't wanted either
        await ctx.send(f"@{self.name_of(ctx)} deleted reminder #{reminder_id}: {shorten(deleted.data['text'])}")

    @remind_group.command(name="clear")
    async def remind_clear(self, ctx: Context) -> None:
        """🧹 Delete all your reminders in this channel, and the missed pings waiting for you here.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !remind clear
           IrenesBot: @AliceChatter deleted 3 reminders.
        """
        user_id, channel_id = int(ctx.chatter.id), int(ctx.broadcaster.id)
        deleted = [
            job
            for kind in USER_KINDS
            for job in await self.jobs.delete_where(kind, user_id=user_id, guild_id=channel_id)
        ]
        await self.jobs.delete_where(MISSED_KIND, user_id=user_id, guild_id=channel_id)
        self.waiting.pop((user_id, channel_id), None)
        await ctx.send(f"@{self.name_of(ctx)} deleted {len(deleted)} reminders.")

    # --- ARRIVING -----------------------------------------------------------------------------------------------------

    @commands.Component.listener(name="stream_online")
    async def run_live_reminders(self, online: twitchio.StreamOnline) -> None:
        """Fire the stream-start reminders of the channel that just went live."""
        jobs = await self.jobs.fetch(LIVE_KIND, guild_id=int(online.broadcaster.id))
        for job in jobs:
            await self.jobs.run_now(job.id, kind=LIVE_KIND)
        if jobs:
            logger.info("Stream of {} is live: firing {} stream-start reminders.", online.broadcaster.id, len(jobs))

    @scheduler.handler(KIND, retry_delay=dt.timedelta(seconds=30))
    async def send_reminder(self, job: Job[ReminderData]) -> None:
        """Ping the chatter in the channel: a reply to the message the reminder was set with."""
        data = job.data
        message = f"@{data['user_name']} ⏰ {data['text']}"
        if job.lateness > LATE_AFTER:
            late = clock.human_timedelta(job.lateness, max_units=1)
            message += f" (sorry, {late} late, I was offline {const.Stv.uuh})"
        elif job.rule is not None:
            message += f" (🔁 {describe_rule(job.rule)}, !remind delete {job.id} to stop)"
        else:
            message += f" (set {clock.human_datetime_diff(job.created_at, max_units=1)} ago)"
        if await self.send(job, message, reply_to=data["message_id"]):
            await self.wait_for_answer(job, f"⏰ {data['text']}")

    @scheduler.handler(LIVE_KIND, retry_delay=dt.timedelta(seconds=30))
    async def send_live_reminder(self, job: Job[ReminderData]) -> scheduler.Outcome:
        """Ping the chatter once when the stream started (`run_now` sets `retry_at`); at the expiry, drop it quietly."""
        if job.retry_at is None:
            logger.info("Stream-start reminder {} expired: the stream didn't start in time.", job.id)
            return None
        text = f"🔴 the stream is live: {job.data['text']}"
        if await self.send(job, f"@{job.data['user_name']} {text}", reply_to=job.data["message_id"]):
            await self.wait_for_answer(job, text)
        # fired before its due time (the expiry), so the scheduler would keep the job for the next stream otherwise
        return scheduler.STOP

    @scheduler.handler(HERE_KIND)
    async def expire_here_reminder(self, job: Job[ReminderData]) -> None:
        """Drop a ``!remind here`` reminder whose chatter didn't come back in time (it fires only at its expiry)."""
        logger.info("Reminder {} expired: its chatter didn't come back in time.", job.id)

    @scheduler.handler(MISSED_KIND)
    async def expire_missed_ping(self, job: Job[ReminderData]) -> None:
        """Drop a missed ping whose chatter didn't come back in time (it fires only at its expiry)."""
        logger.info("Missed ping {} expired: its chatter didn't come back in time.", job.id)

    async def wait_for_answer(self, job: Job[ReminderData], text: str) -> None:
        """Keep a ping that was just sent, so it repeats on the chatter's next message unless they saw it.

        The missed-ping job is created right after the ping, so its `created_at` is when the ping was sent.
        """
        if job.user_id is None or job.guild_id is None:
            return
        key = missed_key(job.id)
        await self.jobs.delete_by_key(key)  # an unanswered ping of the previous repeat: this one replaces it
        data: ReminderData = {"text": text, "user_name": job.data["user_name"], "message_id": None}
        await self.jobs.schedule(
            MISSED_KIND,
            clock.utcnow() + WAIT_EXPIRES_AFTER,
            data=data,
            key=key,
            user_id=job.user_id,
            guild_id=job.guild_id,
        )
        self.waiting.setdefault((job.user_id, job.guild_id), None)

    @commands.Component.listener(name="message")
    async def deliver_waiting_reminders(self, message: twitchio.ChatMessage) -> None:
        """Deliver the reminders waiting for this chatter's message in this channel, as replies to it.

        * A missed ping is dropped quietly if the message came within the presence window after it (they saw it),
          and repeated otherwise.
        * A ``!remind here`` reminder arrives if the chatter was silent here for the presence window before.
        """
        key = (int(message.chatter.id), int(message.broadcaster.id))
        if key not in self.waiting:
            return
        now = clock.utcnow()
        last_message = self.waiting[key]
        self.waiting[key] = now

        user_id, channel_id = key
        name = message.chatter.display_name or message.chatter.name or str(user_id)
        still_waiting = False
        for kind in WAITING_KINDS:
            for job in await self.jobs.fetch(kind, user_id=user_id, guild_id=channel_id):
                ago = clock.human_datetime_diff(job.created_at, max_units=1)
                if kind == MISSED_KIND:
                    seen = now - job.created_at < PRESENCE_WINDOW
                    reply = f"@{name} {job.data['text']} (you missed it {ago} ago)"
                else:
                    away_since = max(job.created_at, last_message or job.created_at)
                    if now - away_since < PRESENCE_WINDOW:
                        still_waiting = True  # they haven't left yet
                        continue
                    seen = False
                    reply = f"@{name} 👋 {job.data['text']} (reminder #{job.id}, set {ago} ago)"
                if await self.jobs.delete(job.id, kind=kind) is None:
                    continue  # an earlier message delivered it already
                if not seen:
                    await self.send(job, reply, reply_to=message.id)
        if not still_waiting:
            self.waiting.pop(key, None)

    async def send(self, job: Job[ReminderData], message: str, *, reply_to: str | None) -> bool:
        """Send a message of a reminder to the job's channel, as a reply to `reply_to` if that still works.

        Returns
        -------
        bool
            Whether the message reached the chat (Twitch may drop it, e.g. AutoMod).
        """
        message = message[: const.MAX_MESSAGE_LENGTH]
        broadcaster = self.bot.create_partialuser(str(job.guild_id))
        try:
            sent = await broadcaster.send_message(message, sender=self.bot.bot_id, reply_to_message_id=reply_to)
        except twitchio.HTTPException as exc:
            if reply_to is None or exc.status >= 500:
                raise  # retried
            # the message to reply to is gone (deleted, or too old to reply to): no reply then
            sent = await broadcaster.send_message(message, sender=self.bot.bot_id)
        if not sent.sent:
            # dropped by Twitch (e.g. AutoMod): retrying would be dropped again
            logger.warning("Reminder {} was dropped: {} {}", job.id, sent.dropped_code, sent.dropped_message)
        return sent.sent


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Reminders(bot))
