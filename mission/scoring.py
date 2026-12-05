"""The score for a planned route.

Rules (all numbers live in settings.py):
    start with SCORE_MAX points
    minus SCORE_PER_EXTRA_MINUTE for every minute slower than the best route
    minus the price of EVERY hint the player asked the assistant for (a next-room
      hint is cheap, a whole-route hint is expensive)
    never below 0 (when the sum would be negative the score simply stops at 0)
    the top rating needs zero hints

So a perfect route with no hints scores the maximum. Asking for help always costs
something, handing over the whole plan costs a lot, and a slow route costs more.
"""

from __future__ import annotations

from dataclasses import dataclass

import settings


@dataclass(frozen=True)
class RouteScore:
    """The score and how it was worked out."""

    player_minutes: float
    best_minutes: float
    extra_minutes: float  # how much slower than the best route (never negative)
    hints_used: int
    time_penalty: int
    hint_penalty: int
    points: int
    rating: str

    @property
    def raw_points(self) -> int:
        """Start points minus every penalty, BEFORE the score is stopped at 0 (can be negative)."""
        return settings.SCORE_MAX - self.time_penalty - self.hint_penalty

    @property
    def was_capped(self) -> bool:
        """True if the penalties added up to more than the start points, so the score stopped at 0."""
        return self.raw_points < 0

    @property
    def is_best_route(self) -> bool:
        """True if the player's route is as fast as the best one."""
        return self.extra_minutes == 0


def score_route(player_minutes: float, best_minutes: float, hints_used: int, hint_penalty: int) -> RouteScore:
    """Work out the score. `hint_penalty` is the total price of the hints (HintLog.total_cost).

    Raises ValueError for a negative time, hint count or penalty. O(1).
    """
    if player_minutes < 0 or best_minutes < 0:
        raise ValueError("Minutes cannot be negative.")
    if hints_used < 0 or hint_penalty < 0:
        raise ValueError("The hint count and the hint penalty cannot be negative.")
    extra = max(0.0, player_minutes - best_minutes)
    time_penalty = round(extra * settings.SCORE_PER_EXTRA_MINUTE)
    points = max(0, settings.SCORE_MAX - time_penalty - hint_penalty)
    return RouteScore(player_minutes, best_minutes, extra, hints_used, time_penalty, hint_penalty,
                      points, _rating_for(points, hints_used))


def _rating_for(points: int, hints_used: int = 0) -> str:
    top = settings.SCORE_RATINGS[0][1]
    for minimum, title in settings.SCORE_RATINGS:
        if title == top and hints_used > settings.SCORE_TOP_RATING_MAX_HINTS:
            continue  # asking for help rules out the top rating, whatever the points
        if points >= minimum:
            return title
    return settings.SCORE_RATINGS[-1][1]
