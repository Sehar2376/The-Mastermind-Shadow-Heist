"""The route assistant: rule-based help that appears ONLY when the player asks.

Rules of the assistant:
    * It never acts on its own. Nothing is computed or shown unless the player
      asks for a hint (the next room) or for the whole remaining route.
    * EVERY request is counted in the HintLog and has a price, even if the answer is
      "you are done" or "no route from here". The next-room hint is cheap; the
      whole-route hint costs much more because it hands over the plan.
      The score uses the log.
    * The advice is plain A* search from where the team stands now: no machine
      learning. It respects the checkpoints still to visit.

Costs: one A* plan per request, O((V + E) log V) per leg.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

import settings

from mission.mission_graph import MissionGraph
from mission.route_builder import PlayerRoute
from mission.route_planner import RouteAlgorithm, RoutePlan, RouteRequest, plan_route


class HintKind(Enum):
    """The two things the player can ask for."""

    NEXT_ROOM = auto()
    REMAINING_ROUTE = auto()

    @property
    def cost(self) -> int:
        """Score points this kind of hint costs."""
        return settings.SCORE_PER_NEXT_ROOM_HINT if self is HintKind.NEXT_ROOM else settings.SCORE_PER_ROUTE_HINT


@dataclass(frozen=True)
class Hint:
    """One answer the assistant gave."""

    number: int  # 1 for the first hint of the game, 2 for the second, ...
    kind: HintKind
    text: str
    next_location: str | None = None  # the room advised next (NEXT_ROOM only)
    plan: RoutePlan | None = None  # the route advised from here (None if there is none)


class HintLog:
    """Every hint asked for in one game. It lives as long as the game, so backing out
    of a screen and coming back does not reset the count."""

    def __init__(self) -> None:
        self._hints: list[Hint] = []

    @property
    def count(self) -> int:
        """How many hints the player has asked for."""
        return len(self._hints)

    @property
    def hints(self) -> tuple[Hint, ...]:
        """All hints so far, oldest first."""
        return tuple(self._hints)

    @property
    def total_cost(self) -> int:
        """Score points all the hints so far cost. O(n)."""
        return sum(hint.kind.cost for hint in self._hints)

    @property
    def next_number(self) -> int:
        """The number the next hint will get."""
        return len(self._hints) + 1

    def record(self, hint: Hint) -> Hint:
        """Add a hint to the log and return it."""
        self._hints.append(hint)
        return hint


class RouteAssistant:
    """Answers the player's requests for help. It holds no opinions until asked."""

    def __init__(self, graph: MissionGraph, request: RouteRequest, log: HintLog) -> None:
        self._graph = graph
        self._request = request
        self.log = log

    def ask_next_room(self, route: PlayerRoute) -> Hint:
        """Which room to enter next. Counts as one hint."""
        done = self._already_done(route, HintKind.NEXT_ROOM)
        if done is not None:
            return done
        plan = self._plan_from_here(route)
        if not plan.found:
            return self._no_route(route, HintKind.NEXT_ROOM, plan)
        target = plan.path[1]
        step_minutes = self._graph.minutes_between(route.current, target)
        text = (f"Try {self._graph.name(target)} next ({step_minutes:g} min). "
                f"The best route from here needs {plan.total_minutes:g} more minutes.")
        return self.log.record(Hint(self.log.next_number, HintKind.NEXT_ROOM, text, target, plan))

    def ask_remaining_route(self, route: PlayerRoute) -> Hint:
        """The whole best route from here to the goal. Counts as one hint."""
        done = self._already_done(route, HintKind.REMAINING_ROUTE)
        if done is not None:
            return done
        plan = self._plan_from_here(route)
        if not plan.found:
            return self._no_route(route, HintKind.REMAINING_ROUTE, plan)
        names = " -> ".join(self._graph.name(room) for room in plan.path)
        text = f"Best route from here: {names}. That is {plan.total_minutes:g} more minutes."
        return self.log.record(Hint(self.log.next_number, HintKind.REMAINING_ROUTE, text,
                                    plan.path[1] if len(plan.path) > 1 else None, plan))

    # --- Internals --------------------------------------------------------------
    def _plan_from_here(self, route: PlayerRoute) -> RoutePlan:
        request = RouteRequest(route.current, self._request.goal, route.remaining_checkpoints(),
                               self._request.order)
        return plan_route(self._graph, request, RouteAlgorithm.A_STAR)

    def _already_done(self, route: PlayerRoute, kind: HintKind) -> Hint | None:
        if not route.is_complete:
            return None
        text = "Your route is already complete. Press finish to submit it."
        return self.log.record(Hint(self.log.next_number, kind, text))

    def _no_route(self, route: PlayerRoute, kind: HintKind, plan: RoutePlan) -> Hint:
        text = f"No route from here visits every stop ({plan.reason}). Undo some steps and try another way."
        return self.log.record(Hint(self.log.next_number, kind, text, None, plan))
