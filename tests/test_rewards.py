# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Test the channel points reward helpers."""

from __future__ import annotations

from typing import Any, cast

import pytest

from utils import rewards


class FakeRedemption:
    """A queue redemption (``CustomRewardRedemption``-like) that records whether it was fulfilled or refunded."""

    def __init__(self, status: str) -> None:
        self.status = status
        self.done: list[str] = []

    async def fulfill(self) -> None:
        self.done.append("fulfill")

    async def refund(self) -> None:
        self.done.append("refund")


@pytest.mark.parametrize("status", ["unfulfilled", "UNFULFILLED"])
async def test_waiting_redemptions_are_handled_whatever_the_case(status: str) -> None:
    """Events say "unfulfilled" and the queue "UNFULFILLED": both get fulfilled and refunded.

    Comparing with "UNFULFILLED" only left every live 7TV redemption in the queue, so it was processed again.
    """
    fulfilled, refunded = FakeRedemption(status), FakeRedemption(status)
    await rewards.fulfill(cast("Any", fulfilled))
    assert await rewards.refund(cast("Any", refunded))
    assert fulfilled.done == ["fulfill"]
    assert refunded.done == ["refund"]


@pytest.mark.parametrize("status", ["fulfilled", "CANCELED"])
async def test_redemptions_no_longer_waiting_are_left_alone(status: str) -> None:
    redemption = FakeRedemption(status)
    await rewards.fulfill(cast("Any", redemption))
    assert not await rewards.refund(cast("Any", redemption))
    assert redemption.done == []


def test_dashboard_url() -> None:
    assert rewards.dashboard_url("irene") == "dashboard.twitch.tv/u/irene/viewer-rewards/channel-points/rewards"
    assert rewards.dashboard_url(None) == "dashboard.twitch.tv/viewer-rewards/channel-points/rewards"
