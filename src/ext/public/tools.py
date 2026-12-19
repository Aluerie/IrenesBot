# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Tools: calculate, convert units and currencies, check the time, clip the stream."""

from __future__ import annotations

import asyncio
import datetime as dt
import re
import zoneinfo
from typing import TYPE_CHECKING, Final

from twitchio.ext import commands

from core import Component
from shared import clock, errors
from shared.timeparse import resolve_timezone
from utils import calc, const, guards, units, web

if TYPE_CHECKING:
    from core import Bot, Context

__all__ = ("Tools",)

CURRENCY_URL: Final = "https://api.frankfurter.dev/v1/latest"
CURRENCY_CODE: Final = re.compile(r"[a-z]{3}", re.IGNORECASE)


class ClipFlags(commands.FlagConverter, prefix=("--", "-"), delimiter=" ", case_insensitive=True):
    """Flags for ``!clip``."""

    title: str | None = commands.flag(positional=True)
    duration: float | None = commands.flag(aliases=["d"])


def round_number(value: float) -> str:
    """Format a conversion result for chat, rounded to 6 significant digits: ``3.10686``, ``1000000``."""
    return calc.format_number(float(f"{value:.6g}"))


def with_unit(value: float, unit: units.Unit) -> str:
    """Format a value with its unit for chat: ``3.10686 mi``, but ``-40°C`` without a space."""
    return f"{round_number(value)}{'' if unit.symbol.startswith('°') else ' '}{unit.symbol}"


def format_utc_offset(when: dt.datetime) -> str:
    """Format the UTC offset of an aware datetime, e.g. ``UTC+3``, ``UTC-5`` or ``UTC+5:30``."""
    minutes = int((when.utcoffset() or dt.timedelta()).total_seconds()) // 60
    hours, rest = divmod(abs(minutes), 60)
    return f"UTC{'-' if minutes < 0 else '+'}{hours}" + (f":{rest:02}" if rest else "")


def describe_zone(timezone: str, now: dt.datetime) -> str:
    """Describe a timezone for chat, e.g. ``Europe/Berlin, UTC+1``, ``UTC+3`` or ``UTC``.

    ``now`` is the current time in that timezone.
    """
    if timezone == "UTC":
        return "UTC"
    # "Etc/GMT-3" keys (from "UTC+3") read backwards, so only their offset is shown.
    if timezone.startswith(("Etc/", "UTC")):
        return format_utc_offset(now)
    return f"{timezone}, {format_utc_offset(now)}"


class Tools(Component):
    """Tools: calculate, convert units and currencies, check the time, clip the stream."""

    async def find_timezone(self, query: str) -> tuple[str, str]:
        """Find the timezone a chatter means: a timezone like ``AEST`` or ``Europe/Berlin``, or a city.

        Returns
        -------
        tuple[str, str]
            The IANA key of the zone, and the city it was found by ("Tbilisi, Georgia"), or ``""`` if it wasn't.

        Raises
        ------
        errors.BadUserInputError
            If ``query`` is neither a timezone nor a city.
        """
        try:
            return resolve_timezone(query), ""
        except errors.BadUserInputError:
            pass
        unknown = f"I don't know the timezone or city {query!r}. Try e.g. AEST, EST, UTC+3, Europe/Berlin or Tbilisi."
        try:
            place = await web.find_place(self.bot.session, query)
        except errors.BadUserInputError:
            raise errors.BadUserInputError(unknown) from None
        if not (timezone := place.get("timezone")):
            raise errors.BadUserInputError(unknown)
        return timezone, ", ".join(part for part in (place.get("name"), place.get("country")) if part)

    @guards.is_online()
    @commands.cooldown(rate=1, per=dt.timedelta(seconds=30), key=commands.BucketType.channel)
    @commands.command()
    async def clip(self, ctx: Context, *, flags: ClipFlags) -> None:
        """🎬 Clip the stream, with a title and a length if you like.

        Parameters
        ----------
        <title>
            Optional, the title of the clip. Twitch picks a default title if not provided.
        --duration
            Optional, the length of the clip in seconds, from 5 to 60. Twitch uses 30 if not provided.
            Short version: ``-d``.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !clip what a play -d 15
           IrenesBot: clips.twitch.tv/AwkwardHelplessSalamanderSwiftRage
        """
        if flags.duration is not None and not 5 <= flags.duration <= 60:
            msg = "Clip duration must be between 5 and 60 seconds."
            raise errors.BadUserInputError(msg)
        clip = await ctx.broadcaster.create_clip(
            token_for=const.UserID.Bot,
            title=flags.title,
            duration=flags.duration,
        )
        # Twitch makes the clip in the background and it can fail without an error.
        # The clip exists once ``fetch_clips`` finds it; if it is still missing after ~15 seconds, it failed.
        for _ in range(5):
            await asyncio.sleep(3)
            if await ctx.bot.fetch_clips(clip_ids=[clip.id], max_results=1):
                await ctx.send(f"clips.twitch.tv/{clip.id}")
                return
        msg = "Twitch failed to create the clip."
        raise errors.RespondWithError(msg)

    @commands.cooldown(rate=3, per=dt.timedelta(seconds=10), key=commands.BucketType.channel)
    @commands.command(aliases=["conv"])
    async def convert(self, ctx: Context, *, conversion: str) -> None:
        """📏 Convert units or currencies.

        Units: length (``mm cm m km in ft yd mi``), mass (``g kg t oz lb st``),
        volume (``ml l tsp tbsp cup pt qt gal``), speed (``km/h mph m/s kn``), temperature (``c f k``),
        data (``KB MB GB TB KiB MiB GiB``) and time (``ms s min h day week year``).
        Full names like ``miles`` or ``celsius`` work too.

        Currencies are 3-letter codes like ``usd``, ``eur``, ``gbp``, with daily rates of the European Central Bank
        from `Frankfurter <https://frankfurter.dev>`_. Not every currency is there.

        Parameters
        ----------
        conversion
            ``<amount> <unit> to <unit>``.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !convert 5 km to mi
           IrenesBot: 📏 5 km = 3.10686 mi
           CharlotteChatter: !convert 20 c to f
           IrenesBot: 📏 20°C = 68°F
           ChloeChatter: !convert 100 usd to eur
           IrenesBot: 💱 100.00 USD = 95.37 EUR (rates of 2026-12-18)
        """
        parsed = units.parse_conversion(conversion)
        source, target = units.find_unit(parsed.source), units.find_unit(parsed.target)
        if source is not None and target is not None:
            result = units.convert(parsed.amount, source, target)
            await ctx.send(f"📏 {with_unit(parsed.amount, source)} = {with_unit(result, target)}")
            return
        if CURRENCY_CODE.fullmatch(parsed.source) and CURRENCY_CODE.fullmatch(parsed.target):
            await self.convert_currency(ctx, parsed.amount, parsed.source.upper(), parsed.target.upper())
            return
        unknown = parsed.source if source is None else parsed.target
        msg = f'I don\'t know the unit "{unknown}". See the list with "!help convert".'
        raise errors.BadUserInputError(msg)

    async def convert_currency(self, ctx: Context, amount: float, source: str, target: str) -> None:
        """Convert money with the daily rates from Frankfurter and send the result."""
        if source == target:
            await ctx.send(f"💱 {amount:,.2f} {source} = {amount:,.2f} {target}")
            return
        params = {"base": source, "symbols": target, "amount": str(amount)}
        not_found = f"I don't have rates for {source} or {target}. I know the currencies at frankfurter.dev"
        data = await web.get_json(self.bot.session, CURRENCY_URL, api="Frankfurter", params=params, not_found=not_found)
        await ctx.send(f"💱 {amount:,.2f} {source} = {data['rates'][target]:,.2f} {target} (rates of {data['date']})")

    @commands.command(name="calc", aliases=["math", "calculate"])
    async def calculate(self, ctx: Context, *, expression: str) -> None:
        """🧮 Calculate a math expression.

        Knows ``+ - * / // % ^``, brackets, the constants ``pi``, ``e``, ``tau`` and the functions
        ``sqrt``, ``abs``, ``round``, ``floor``, ``ceil``, ``exp``, ``ln``, ``log``, ``log2``, ``log10``,
        ``sin``, ``cos``, ``tan``, ``asin``, ``acos``, ``atan``, ``degrees``, ``radians``, ``factorial``.

        Parameters
        ----------
        expression
            The math to calculate.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !calc 2^10 / 3
           IrenesBot: 🧮 2^10 / 3 = 341.333333333
           AliceChatter: !calc log(1000, 10)
           IrenesBot: 🧮 log(1000, 10) = 3
        """
        result = calc.evaluate(expression)
        await ctx.send(f"🧮 {expression.strip()} = {calc.format_number(result)}")

    @commands.command(name="time", aliases=["clock"])
    async def time_command(self, ctx: Context, *, where: str = "") -> None:
        """🕐 Show the current time: the streamer's, in a timezone or a city, or a chatter's.

        People save their timezones with ``!timezone <timezone>``.

        Parameters
        ----------
        where
            Optional, a timezone like ``AEST``, ``EST``, ``UTC+3`` or ``Europe/Berlin``, a city,
            or an @user who saved their timezone. If not provided, shows the streamer's time.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !time AEST
           IrenesBot: 🕐 It's 07:37 on Sun 20 Dec in AEST (Australia/Sydney, UTC+11).
           ChloeChatter: !time Tokyo
           IrenesBot: 🕐 It's 05:37 on Sun 20 Dec in Tokyo, Japan (Asia/Tokyo, UTC+9).
           IreneStreamer: !time @AliceChatter
           IrenesBot: 🕐 It's 07:37 on Sun 20 Dec for AliceChatter (Australia/Sydney, UTC+11).
        """
        where = where.strip()
        if not where:
            streamer = ctx.broadcaster.display_name or ctx.broadcaster.name
            if (timezone := await self.bot.timezones.get(ctx.broadcaster.id)) is not None:
                whose = f"for {streamer}"
            else:
                timezone = "UTC"
                whose = f'in UTC ({streamer} hasn\'t saved a timezone with "!timezone")'
        elif where.startswith("@"):
            user = await self.bot.fetch_user(login=where.removeprefix("@").lower())
            if user is None:
                msg = f"There is no Twitch user {where}."
                raise errors.BadUserInputError(msg)
            timezone = await self.bot.timezones.get(user.id)
            if timezone is None:
                msg = f'{user.display_name} hasn\'t saved a timezone. They can with "!timezone <timezone>".'
                raise errors.BadUserInputError(msg)
            whose = f"for {user.display_name}"
        else:
            timezone, city = await self.find_timezone(where)
            whose = f"in {city or where}"

        now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(timezone))
        zone = "" if timezone == "UTC" else f" ({describe_zone(timezone, now)})"
        await ctx.send(f"🕐 It's {now:%H:%M} on {now:%a} {now.day} {now:%b} {whose}{zone}.")

    @commands.command(name="timezone", aliases=["tz"])
    async def timezone_command(self, ctx: Context, *, timezone: str = "") -> None:
        """🌍 Save your timezone, show it, or forget it.

        Twitch doesn't tell the bot anybody's timezone. Once you save yours,
        ``!remind`` reads clock times like "3pm" on your clocks, and ``!time @you`` shows your time to others.

        Parameters
        ----------
        timezone
            Optional, your timezone, e.g. ``AEST``, ``EST``, ``CET``, ``UTC+3`` or ``Europe/Berlin``,
            or just your city (add the country after a comma if the city's name isn't unique: ``Paris, US``);
            ``clear`` forgets the saved one. If not provided, shows your saved timezone.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !timezone AEST
           IrenesBot: @ChloeChatter saved your timezone: Australia/Sydney, UTC+11, it's 07:37 there now. !remind and
              !time use it from now on DankApprove
           CharlotteChatter: !timezone Tbilisi
           IrenesBot: @CharlotteChatter saved your timezone: Asia/Tbilisi, UTC+4 (found by Tbilisi, Georgia), it's 00:37
              there now. !remind and !time use it from now on DankApprove
           ChloeChatter: !timezone
           IrenesBot: @ChloeChatter your timezone is Australia/Sydney, UTC+11, it's 07:37 there now.
        """
        mention, query = ctx.chatter.mention, timezone.strip()
        if not query:
            if (saved := await self.bot.timezones.get(ctx.chatter.id)) is None:
                await ctx.send(
                    f"{mention} you haven't saved a timezone, so times are in UTC. Save one with !timezone AEST"
                )
                return
            now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(saved))
            await ctx.send(f"{mention} your timezone is {describe_zone(saved, now)}, it's {now:%H:%M} there now.")
            return
        if query.lower() in {"clear", "reset", "forget", "delete", "none"}:
            await self.bot.timezones.clear(ctx.chatter.id)
            await ctx.send(f"{mention} forgot your timezone, times are in UTC again.")
            return

        key, city = await self.find_timezone(query)
        await self.bot.timezones.set(ctx.chatter.id, key)
        now = clock.utcnow().astimezone(zoneinfo.ZoneInfo(key))
        by_city = f" (found by {city})" if city else ""
        await ctx.send(
            f"{mention} saved your timezone: {describe_zone(key, now)}{by_city}, it's {now:%H:%M} there now. "
            f"!remind and !time use it from now on {const.Stv.DankApprove}"
        )


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(Tools(bot))
