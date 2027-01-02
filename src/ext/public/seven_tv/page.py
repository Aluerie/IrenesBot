# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""A read-only web page per channel with its 7TV features: cycle emotes, blacklist and emote stats.

Chat messages are too short for lists like ``!7tv cycle show-emotes``: the page has room for all of it.
It's served by the bot's web adapter at ``/7tv/<channel>``, so it only exists when the bot runs with the remote
adapter (ngrok), not the local one.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Protocol, cast

from starlette.responses import HTMLResponse
from twitchio.web import StarletteAdapter

from shared import clock
from shared.models import db_row

from .base import CHANNEL_PAGE_PATH, log
from .stats import STATS_DAYS, EmoteStats, format_day

if TYPE_CHECKING:
    from collections.abc import Iterable

    from starlette.requests import Request

    from core import Bot


__all__ = (
    "CHANNEL_PAGE_PATH",
    "ChannelPage",
    "register_channel_page",
)

COMPONENT_NAME: Final = "SevenTVPublic"
CACHE_SECONDS: Final = 60
"""How long a rendered page is reused: each render asks Twitch and 7TV, and the page is public."""
TOP_EMOTES: Final = 25
LOGIN_PATTERN: Final = re.compile(r"[a-z0-9_]{1,25}")
CDN: Final = "https://cdn.7tv.app/emote"


# --- DATABASE ROWS ----------------------------------------------------------------------------------------------------


@db_row
class CycleEmoteRow:
    emote_id: str
    added_at: dt.datetime
    requested_by: str


@db_row
class BlacklistedRow:
    emote_id: str
    expires_at: dt.datetime
    requested_by: str


# --- ROUTE ------------------------------------------------------------------------------------------------------------


class _PageRenderer(Protocol):
    async def render_channel_page(self, login: str) -> HTMLResponse: ...


def register_channel_page(bot: Bot) -> None:
    """Add the ``/7tv/<channel>`` route to the bot's web adapter, once: it outlives reloads of the component.

    The route finds the component by name on every request, so it always uses the currently loaded one.
    """
    adapter = bot.adapter
    if not isinstance(adapter, StarletteAdapter):
        return
    if any(getattr(route, "path", None) == CHANNEL_PAGE_PATH for route in adapter.routes):
        return

    async def channel_page(request: Request) -> HTMLResponse:
        component = bot.get_component(COMPONENT_NAME)
        if component is None:
            return HTMLResponse("7TV features are not loaded right now, try again in a minute.", status_code=503)
        return await cast("_PageRenderer", component).render_channel_page(request.path_params["channel"].lower())

    adapter.add_route(CHANNEL_PAGE_PATH, channel_page, methods=["GET"])


# --- RENDERING --------------------------------------------------------------------------------------------------------


def esc(value: object) -> str:
    return html.escape(str(value))


def emote_img(emote_id: str, title: str) -> str:
    return (
        f'<a href="https://7tv.app/emotes/{esc(emote_id)}" target="_blank" rel="noreferrer">'
        f'<img src="{CDN}/{esc(emote_id)}/2x.webp" alt="{esc(title)}" title="{esc(title)}" loading="lazy"></a>'
    )


def format_moment(when: dt.datetime) -> str:
    return f"{format_day(when.date())}, {when:%H:%M} UTC"


STYLE: Final = """
:root { color-scheme: light dark; --muted: #8a8a9a; --line: #8884; --bar: #9146ff; }
body { font-family: system-ui, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.4; }
header { display: flex; align-items: center; gap: 1rem; }
header img { width: 4rem; height: 4rem; border-radius: 50%; }
h1 { margin: 0; } h2 { margin-top: 2.5rem; border-bottom: 1px solid var(--line); padding-bottom: .3rem; }
.muted { color: var(--muted); font-size: .9rem; }
table { border-collapse: collapse; width: 100%; }
td, th { padding: .35rem .5rem; text-align: left; border-bottom: 1px solid var(--line); vertical-align: middle; }
th { font-weight: 600; font-size: .9rem; color: var(--muted); }
td:first-child { width: 100px; overflow: hidden; }
td img { height: 32px; max-width: 96px; object-fit: contain; display: block; }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.bar { height: .6rem; background: var(--bar); border-radius: .3rem; min-width: 2px; }
.next { font-size: .8rem; color: var(--bar); font-weight: 600; }
.grid { display: flex; flex-wrap: wrap; gap: .4rem; }
.grid img { height: 32px; max-width: 96px; object-fit: contain; }
"""


def page(title: str, body: str, *, status: int = 200) -> HTMLResponse:
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{STYLE}</style></head>
<body>{body}</body></html>"""
    return HTMLResponse(document, status_code=status, headers={"Cache-Control": f"public, max-age={CACHE_SECONDS}"})


def not_found(message: str) -> HTMLResponse:
    return page("Not found", f"<h1>🤷 Not found</h1><p>{esc(message)}</p>", status=404)


@dataclass
class _CachedPage:
    response: HTMLResponse
    expires_at: dt.datetime


class ChannelPage(EmoteStats):
    """Render the ``/7tv/<channel>`` page: `register_channel_page` routes it here."""

    def __init__(self, bot: Bot, *args: Any, **kwargs: Any) -> None:
        super().__init__(bot, *args, **kwargs)
        self.page_cache: dict[str, _CachedPage] = {}
        """Rendered pages by channel login, reused for `CACHE_SECONDS`."""

    async def render_channel_page(self, login: str) -> HTMLResponse:
        """Return the channel's page, rendered at most once per `CACHE_SECONDS`."""
        if LOGIN_PATTERN.fullmatch(login) is None:
            return not_found("That's not a Twitch channel name.")
        now = clock.utcnow()
        self.page_cache = {key: cached for key, cached in self.page_cache.items() if cached.expires_at > now}
        cached = self.page_cache.get(login)
        if cached is not None:
            return cached.response
        try:
            response = await self._render(login)
        except Exception:  # ruff: ignore[catch-exception-or-base-exception], the visitor gets an error page, developers get the log
            log.exception("Failed to render the 7TV page of {}", login)
            return page("Error", "<h1>💥 Something went wrong</h1><p>Try again in a minute.</p>", status=500)
        self.page_cache[login] = _CachedPage(response, now + dt.timedelta(seconds=CACHE_SECONDS))
        return response

    async def _user_names(self, user_ids: Iterable[str]) -> dict[str, str]:
        """Return Twitch display names by user ID, 100 IDs per request."""
        unique = list(dict.fromkeys(user_ids))
        names: dict[str, str] = {}
        for start in range(0, len(unique), 100):
            for user in await self.bot.fetch_users(ids=list(unique[start : start + 100])):
                names[user.id] = user.display_name or user.name or user.id
        return names

    async def _render(self, login: str) -> HTMLResponse:
        users = await self.bot.fetch_users(logins=[login])
        if not users:
            return not_found(f"There is no Twitch channel {login!r}.")
        user = users[0]
        broadcaster_id = user.id
        attached = await self.bot.pool.fetchval("SELECT 1 FROM stv_users WHERE broadcaster_id = $1", broadcaster_id)
        if attached is None:
            return not_found(f"{user.display_name} doesn't use IrenesBot's 7TV features.")

        aliases = await self.fetch_emote_aliases(broadcaster_id)
        names_by_id = {emote_id: alias for alias, emote_id in aliases.items()}

        query = "SELECT emote_id, added_at, requested_by FROM stv_cycle_emotes WHERE broadcaster_id = $1 ORDER BY id"
        cycle = await self.bot.pool.fetch_as(CycleEmoteRow, query, broadcaster_id)
        query = "SELECT emote_limit FROM stv_cycle_rewards WHERE broadcaster_id = $1"
        emote_limit = await self.bot.pool.fetchval_as(int, query, broadcaster_id)
        query = """
            SELECT e.emote_id, e.blacklisted_at + make_interval(hours => r.duration) AS expires_at, e.requested_by
            FROM stv_blacklist_emotes e
                JOIN stv_blacklist_rewards r ON r.broadcaster_id = e.broadcaster_id
            WHERE e.broadcaster_id = $1
            ORDER BY expires_at
        """
        blacklist = await self.bot.pool.fetch_as(BlacklistedRow, query, broadcaster_id)
        requesters = await self._user_names([row.requested_by for row in [*cycle, *blacklist]])

        sections = [
            self._cycle_section(cycle, emote_limit, names_by_id, requesters),
            self._stats_section(await self._stats(broadcaster_id), aliases),
            self._blacklist_section(blacklist, requesters),
        ]
        avatar = f'<img src="{esc(user.profile_image.url)}" alt="">' if user.profile_image else ""
        header = (
            f"<header>{avatar}<div><h1>{esc(user.display_name)}'s 7TV emotes</h1>"
            f'<div class="muted">{len(aliases)} emotes in the attached emote set · '
            f"updated {format_moment(clock.utcnow())} · by IrenesBot</div></div></header>"
        )
        return page(f"{user.display_name}'s 7TV emotes", header + "".join(sections))

    async def _stats(self, broadcaster_id: str) -> tuple[dt.date, str, dict[str, int]] | None:
        """Return the first tracked day, the period's wording and uses per emote ID, or None if nothing is tracked."""
        query = "SELECT MIN(day) FROM stv_emote_usage WHERE broadcaster_id = $1"
        tracking_start = await self.bot.pool.fetchval_as(dt.date, query, broadcaster_id)
        if tracking_start is None:
            return None
        window_start = clock.utcnow().date() - dt.timedelta(days=STATS_DAYS - 1)
        period = (
            f"since {format_day(tracking_start)}" if tracking_start > window_start else f"in the last {STATS_DAYS} days"
        )
        return tracking_start, period, await self.fetch_uses(broadcaster_id, window_start)

    @staticmethod
    def _cycle_section(
        cycle: list[CycleEmoteRow],
        emote_limit: int | None,
        names_by_id: dict[str, str],
        requesters: dict[str, str],
    ) -> str:
        if emote_limit is None:
            return ""
        title = f"<h2>🔁 Cycle emotes · {len(cycle)} / {emote_limit}</h2>"
        if not cycle:
            return title + '<p class="muted">Nobody redeemed "Add Cycle Emote" yet.</p>'
        explanation = (
            '<p class="muted">Emotes added with the "Add Cycle Emote" reward, oldest first. '
            "When a new one comes in and the limit is reached, the oldest one leaves.</p>"
        )
        rows = []
        for index, row in enumerate(cycle):
            alias = names_by_id.get(row.emote_id, row.emote_id)
            next_out = '<span class="next">next out</span>' if index == 0 and len(cycle) >= emote_limit else ""
            rows.append(
                f"<tr><td>{emote_img(row.emote_id, alias)}</td><td>{esc(alias)} {next_out}</td>"
                f"<td>{esc(requesters.get(row.requested_by, row.requested_by))}</td>"
                f'<td class="num">{format_moment(row.added_at)}</td></tr>'
            )
        head = "<tr><th></th><th>Emote</th><th>Added by</th><th class='num'>Added</th></tr>"
        return f"{title}{explanation}<table>{head}{''.join(rows)}</table>"

    @staticmethod
    def _stats_section(stats: tuple[dt.date, str, dict[str, int]] | None, aliases: dict[str, str]) -> str:
        title = "<h2>📊 Emote stats</h2>"
        if stats is None:
            return title + '<p class="muted">No emote of the set was used in chat since the bot started counting.</p>'
        tracking_start, period, uses = stats
        ranking = sorted(aliases.items(), key=lambda item: uses.get(item[1], 0), reverse=True)
        used = [(alias, emote_id, uses[emote_id]) for alias, emote_id in ranking if uses.get(emote_id, 0) > 0]
        unused = sorted((alias, emote_id) for alias, emote_id in aliases.items() if uses.get(emote_id, 0) == 0)
        explanation = (
            f'<p class="muted">Chat messages that used each emote {esc(period)}. A message counts once per emote. '
            f"Counting since {format_day(tracking_start)}.</p>"
        )
        top = used[:TOP_EMOTES]
        most = top[0][2] if top else 1
        rows = "".join(
            f"<tr><td>{emote_img(emote_id, alias)}</td><td>{esc(alias)}</td>"
            f'<td style="width:50%"><div class="bar" style="width:{100 * count / most:.1f}%"></div></td>'
            f'<td class="num">{count}</td></tr>'
            for alias, emote_id, count in top
        )
        table = f"<h3>Most used</h3><table>{rows}</table>" if top else ""
        grid = "".join(emote_img(emote_id, alias) for alias, emote_id in unused)
        unused_block = (
            f"<h3>🪦 Unused {esc(period)} · {len(unused)}</h3><div class='grid'>{grid}</div>" if unused else ""
        )
        return title + explanation + table + unused_block

    @staticmethod
    def _blacklist_section(blacklist: list[BlacklistedRow], requesters: dict[str, str]) -> str:
        if not blacklist:
            return ""
        rows = "".join(
            f"<tr><td>{emote_img(row.emote_id, row.emote_id)}</td>"
            f"<td>{esc(requesters.get(row.requested_by, row.requested_by))}</td>"
            f'<td class="num">{format_moment(row.expires_at)}</td></tr>'
            for row in blacklist
        )
        head = "<tr><th></th><th>Blacklisted by</th><th class='num'>Can be added again</th></tr>"
        return (
            f"<h2>🐦‍⬛ Blacklist · {len(blacklist)}</h2>"
            '<p class="muted">Emotes removed with the "Blacklist/Remove Emote" reward: nobody can add them '
            "until the time below.</p>"
            f"<table>{head}{rows}</table>"
        )
