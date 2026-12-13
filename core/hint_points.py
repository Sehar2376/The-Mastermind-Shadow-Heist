"""Hint points (final update, 11 Dec 2026).

The player carries a small purse of HINT POINTS. Every puzzle hint is paid from it, and each hint costs more than the
one before (10, then 20, then 30, ...). Nothing is paid until the player confirms the hint (OK); Cancel costs nothing.
The purse is filled again only when a level is completed. Restarting a level does NOT refill it.

This is separate from the level score: the score keeps its own small hint penalty exactly as before.
"""

from __future__ import annotations

from typing import Any

import settings


class HintPoints:
    """The player's hint points. O(1) for every operation."""

    def __init__(self) -> None:
        self.points = settings.HINT_POINTS_START
        self.taken = 0  # hints paid for since the last refill: the next one costs more

    @property
    def next_cost(self) -> int:
        """What the next hint costs: HINT_POINTS_STEP, then twice that, then three times ... ."""
        return settings.HINT_POINTS_STEP * (self.taken + 1)

    @property
    def cost_after_next(self) -> int:
        return settings.HINT_POINTS_STEP * (self.taken + 2)

    def can_afford(self) -> bool:
        return self.points >= self.next_cost

    def spend(self) -> int:
        """Pay for one hint. Returns the price. The caller checks can_afford() first."""
        cost = self.next_cost
        self.points = max(0, self.points - cost)
        self.taken += 1
        return cost

    def refill(self) -> None:
        """A level was completed: full points again, and the price starts from the beginning."""
        self.points = settings.HINT_POINTS_START
        self.taken = 0


def wallet_of(manager: Any) -> HintPoints:
    """The player's hint points, kept on the state manager (made on first use)."""
    wallet = getattr(manager, "hint_points", None)
    if not isinstance(wallet, HintPoints):
        wallet = HintPoints()
        manager.hint_points = wallet
    return wallet
