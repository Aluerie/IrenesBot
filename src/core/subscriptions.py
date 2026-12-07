# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Subscriptions and Oath.

Contains functions to subscribe to proper EventSub subscriptions as well as helper functions for twitch permissions.

A lot of confusion and pain about Twitch Dev is related to Event Sub subscriptions.
So much that I've decided to devote a separate file for it. Also here are some notes.

Notes
-----
* On every start, the bot subscribes to whatever `get_eventsub_subscriptions` lists that isn't enabled on its conduit
  (`Bot.sync_subscriptions`). So after adding a subscription here, or after Twitch revoked some, restart the bot.

Links
----------
TwitchDev Docs
    * Eventsub:  https://dev.twitch.tv/docs/eventsub/eventsub-subscription-types
    * Scopes: https://dev.twitch.tv/docs/authentication/scopes/
TwitchIO  Docs
    * Event Reference: https://twitchio.dev/en/latest/references/events/events.html
    * Models: https://twitchio.dev/en/latest/references/eventsub/index.html
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any, Literal, TypedDict

import twitchio
from twitchio import eventsub

from utils import const

if TYPE_CHECKING:
    from collections.abc import Mapping

    from shared.concepts.db import PoolTypedWithAny

    class GetMemberAccountsQueryRow(TypedDict):
        user_id: str


__all__ = (
    "get_eventsub_subscriptions",
    "get_oauth_urls",
    "get_user_subscriptions",
    "subscription_key",
)


type SubscriptionKey = tuple[str, str, frozenset[tuple[str, str]]]


def subscription_key(type_: Any, version: Any, condition: Mapping[str, Any]) -> SubscriptionKey:
    """Identify a subscription by its type, version and condition, to compare ours with the ones Twitch has.

    Twitch's copy of a condition lists every field of the type, the unused ones as empty strings,
    so empty fields don't count.
    """
    return (
        str(getattr(type_, "value", type_)),
        str(version),
        frozenset((key, str(value)) for key, value in condition.items() if value),
    )


def get_user_subscriptions(
    user: twitchio.PartialUser | str,
    bot: twitchio.PartialUser | str,
) -> list[eventsub.SubscriptionPayload]:
    """Get user-specific EventSub subscriptions that are required for the bot's EventSub related features to work.

    This function separates Irene's personal EventSubs (with more features) and public EventSubs (a bit less features).
    The function also includes (in code) a table showcasing which subscriptions/scopes are required for what.
    """
    if user == const.UserID.Irene:
        # My personal account to have all the features on.
        return [
            *get_public_subscriptions(user, bot),
            # EventSub Subscriptions Table (order - function name sorted by alphabet).
            # Subscription Name                         Permission
            # ----------------------------------------------------
            # ✅ Ad break begin                         channel:read:ads
            eventsub.AdBreakBeginSubscription(broadcaster_user_id=user),
            # ✅ Bans                                   channel:moderate
            eventsub.ChannelBanSubscription(broadcaster_user_id=user),
            # ✅ Follows                                moderator:read:followers
            eventsub.ChannelFollowSubscription(broadcaster_user_id=user, moderator_user_id=bot),
            # ✅ Raids to the channel                   No authorization required
            eventsub.ChannelRaidSubscription(to_broadcaster_user_id=user),
            # ✅ Channel Update (title/game)            No authorization required
            eventsub.ChannelUpdateSubscription(broadcaster_user_id=user),
            # ❓ Channel Subscribe (paid)              channel:read:subscriptions
            eventsub.ChannelSubscribeSubscription(broadcaster_user_id=user),
            # ❓ Channel Subscribe Message (paid)       channel:read:subscriptions
            eventsub.ChannelSubscribeMessageSubscription(broadcaster_user_id=user),
        ]
    return get_public_subscriptions(user, bot)


def get_public_subscriptions(
    user: twitchio.PartialUser | str,
    bot: twitchio.PartialUser | str,
) -> list[eventsub.SubscriptionPayload]:
    # Then it's a public member
    # Public accounts are people who are only allowed to use public features.
    # Their accounts do not need all EventSub models activated.
    return [
        # EventSub Subscriptions Table (order - function name sorted by alphabet).
        # Subscription Name                                 Permission
        # ------------------------------------------------------------
        # ✅ Channel Points Redeem                         channel:read:redemptions or channel:manage:redemptions
        eventsub.ChannelPointsRedeemAddSubscription(broadcaster_user_id=user),
        # ✅ Channel Points Custom Reward Update           channel:read:redemptions or channel:manage:redemptions
        eventsub.ChannelPointsRewardUpdateSubscription(broadcaster_user_id=user),
        # Channel Points Custom Reward Remove               channel:read:redemptions or channel:manage:redemptions
        eventsub.ChannelPointsRewardRemoveSubscription(broadcaster_user_id=user),
        # ✅ Message                                       user:read:chat from the chatbot, channel:bot from broadcaster
        eventsub.ChatMessageSubscription(broadcaster_user_id=user, user_id=bot),
        # ✅ Stream went offline                           No authorization required
        eventsub.StreamOfflineSubscription(broadcaster_user_id=user),
        # ✅ Stream went live                              No authorization required
        eventsub.StreamOnlineSubscription(broadcaster_user_id=user),
    ]


async def get_eventsub_subscriptions(
    pool: PoolTypedWithAny, *, test_account: bool
) -> list[twitchio.eventsub.SubscriptionPayload]:
    """Get all EventSub subscriptions that are required for the bot's EventSub related features to work."""
    bot = const.UserID.Test if test_account else const.UserID.Bot
    subscriptions: list[eventsub.SubscriptionPayload] = []

    # 1. My personal account
    subscriptions.extend(get_user_subscriptions(const.UserID.Irene, bot))

    # 2. Public member accounts
    query = "SELECT user_id FROM tokens WHERE user_type = 'public';"
    public_rows: list[GetMemberAccountsQueryRow] = await pool.fetch(query)
    for user in public_rows:
        subscriptions.extend(get_user_subscriptions(user["user_id"], bot))
    return subscriptions


type OAuthAccount = Literal["bot", "public", "personal"]
"""The kind of Twitch account an OAuth link is for."""


def get_oauth_scopes() -> dict[OAuthAccount, twitchio.Scopes]:
    """Get the scopes each kind of account should authorize the bot with.

    Users need to authorize the bot via Twitch OAuth link with proper scopes, so EventSub events and
    Helix API requests work for their channels. There are three sets of scopes:

    * bot - the bot's own account (@IrenesBot) authorizes these, e.g. to read and send chat messages;
    * public - broadcasters that add the bot authorize these for the public features;
    * personal - Irene authorizes these: the public scopes plus some extras for her personal features.
    """
    bot_scopes = twitchio.Scopes(
        user_read_chat=True,
        user_write_chat=True,
        user_bot=True,
        moderator_read_followers=True,
        moderator_manage_shoutouts=True,
        moderator_manage_announcements=True,
        moderator_manage_banned_users=True,
        clips_edit=True,
    )
    public_scopes = twitchio.Scopes(
        channel_bot=True,
        channel_read_redemptions=True,
        channel_manage_redemptions=True,
        channel_manage_moderators=True,
    )
    personal_scopes = copy.deepcopy(public_scopes)
    personal_scopes.channel_edit_commercial = True
    personal_scopes.channel_read_ads = True
    personal_scopes.channel_moderate = True
    personal_scopes.channel_manage_broadcast = True
    personal_scopes.channel_read_subscriptions = True

    return {"bot": bot_scopes, "public": public_scopes, "personal": personal_scopes}


def get_oauth_urls(domain: str) -> dict[OAuthAccount, str]:
    """Get the OAuth links each kind of account should authorize the bot with.

    Parameters
    ----------
    domain
        Domain of the bot's web adapter that serves the `/oauth` route and Twitch's callback,
        e.g. `http://localhost:4343` or the bot's public ngrok URL.
    """
    # `Scopes.urlsafe()` joins them in set order, which changes between runs, so sort them for links that stay the same.
    return {
        account: f"{domain}/oauth?scopes={'+'.join(sorted(scopes))}&force_verify=true"
        for account, scopes in get_oauth_scopes().items()
    }
