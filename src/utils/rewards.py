# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Twitch channel points rewards: helpers for every feature with its own reward ("First!", the 7TV rewards).

TwitchIO quirk: a redemption from an EventSub event (``ChannelPointsRedemptionAdd``) and one fetched from a reward's
queue (``CustomRewardRedemption``) are the same thing with slightly different methods; these helpers take either.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import twitchio

if TYPE_CHECKING:
    from twitchio import CustomReward, PartialUser

__all__ = ("Redemption", "dashboard_url", "fetch_reward", "fulfill", "is_waiting", "refund", "respond")

type Redemption = twitchio.ChannelPointsRedemptionAdd | twitchio.CustomRewardRedemption
"""A redemption from an EventSub event or from a reward's queue."""


def dashboard_url(broadcaster_name: str | None) -> str:
    """Get the broadcaster's channel points rewards page on the creator dashboard, where they can edit the rewards.

    Without the name, it's the page of whoever opens it: the broadcaster themselves.
    """
    user = f"u/{broadcaster_name}/" if broadcaster_name is not None else ""
    return f"dashboard.twitch.tv/{user}viewer-rewards/channel-points/rewards"


async def fetch_reward(broadcaster: PartialUser, reward_id: str, *, manageable: bool = False) -> CustomReward | None:
    """Fetch the broadcaster's reward, or ``None`` if Twitch has none with ``reward_id`` (e.g. it was deleted).

    ``manageable`` limits the search to rewards the bot created, the only ones whose redemptions it can manage.
    """
    rewards = await broadcaster.fetch_custom_rewards(ids=[reward_id], manageable=manageable)
    return next(iter(rewards), None)


def is_waiting(redemption: Redemption) -> bool:
    """Whether the redemption still waits in the queue: neither fulfilled nor refunded yet.

    Events say ``"unfulfilled"``, the queue says ``"UNFULFILLED"``.
    """
    return redemption.status.upper() == "UNFULFILLED"


async def fulfill(redemption: Redemption) -> None:
    """Mark the redemption fulfilled, unless it's no longer waiting.

    Twitch refusing (e.g. for a reward the bot didn't create) is ignored.
    """
    if not is_waiting(redemption):
        return
    with contextlib.suppress(twitchio.HTTPException):
        if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
            await redemption.fulfill(token_for=redemption.broadcaster.id)
        else:
            await redemption.fulfill()  # it already knows the token to use


async def refund(redemption: Redemption) -> bool:
    """Give the chatter their points back, unless the redemption is no longer waiting.

    Returns
    -------
    bool
        Whether it was refunded: Twitch refuses e.g. for a reward the bot didn't create.
    """
    if not is_waiting(redemption):
        return False
    try:
        if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
            await redemption.refund(token_for=redemption.broadcaster.id)
        else:
            await redemption.refund()  # it already knows the token to use
    except twitchio.HTTPException:
        return False
    return True


async def respond(redemption: Redemption, content: str, *, sender: str) -> None:
    """Answer the redemption in the broadcaster's chat, as ``sender`` (the bot's user ID)."""
    if isinstance(redemption, twitchio.ChannelPointsRedemptionAdd):
        await redemption.respond(content)
    else:
        await redemption.broadcaster.send_message(content, sender=sender)
