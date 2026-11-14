"""The route the PLAYER builds, one room at a time.

The player decides where to go next. The computer only checks the rules: you can
only walk along open paths, and a finished route must start at the start, end at
the goal and visit every required checkpoint (in order, if the mission says so).

Nothing here suggests anything. Suggestions come only from ai/assistant.py, and
only when the player asks for them.

The goal locks the route: once the team stands on the goal with every checkpoint
done, the route is COMPLETE and no further steps are accepted (otherwise players
wander on and pay for useless minutes). `undo` still works, so a complete route can
be taken back and changed before it is submitted. Passing through the goal EARLY
(checkpoints still missing) is allowed: that is an ordinary room on the way.

Data structure: the steps taken are kept on our own ds.Stack, so "undo" is a
single pop. Costs: step_to O(deg), undo O(1), path / total_minutes / check
O(n * deg) for a route of n steps (n is capped by settings.PLAYER_ROUTE_MAX_STEPS).
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto

import settings
from ds.stack import Stack
from mission.mission_graph import MissionGraph
from mission.route_planner import RouteRequest, completed_checkpoints, verify_route


class StepResult(Enum):
    """What happened when the player tried to walk to a room."""

    MOVED = auto()
    NOT_CONNECTED = auto()  # there is no open path from here to that room
    TOO_LONG = auto()  # the route reached its step limit
    ROUTE_COMPLETE = auto()  # the goal is reached with every checkpoint done: submit instead of walking on


class PlayerRoute:
    """The player's route so far. It always contains at least the start."""

    def __init__(self, graph: MissionGraph, request: RouteRequest) -> None:
        self.graph = graph
        self.request = request
        self._stack: Stack[str] = Stack()
        self._stack.push(request.start)
        # Optional extras a story level plugs in (the puzzle layer); a classic mission leaves them alone.
        self.requirement: Callable[[], str] = lambda: ""  # "" when satisfied, else why the route cannot be finished yet
        self.penalty_minutes: Callable[[], float] = lambda: 0.0  # extra minutes charged to the player (puzzle lockouts)

    # --- Where the player is ------------------------------------------------
    @property
    def path(self) -> tuple[str, ...]:
        """Every room visited, from the start to the current room. O(n)."""
        return tuple(reversed(list(self._stack)))  # the stack iterates from the top down

    @property
    def current(self) -> str:
        """The room the team is in now. O(1)."""
        return self._stack.peek()

    @property
    def step_count(self) -> int:
        """Number of steps taken (the start does not count). O(1)."""
        return len(self._stack) - 1

    @property
    def total_minutes(self) -> float:
        """Travel time of the route so far. O(n * deg)."""
        return self.graph.path_minutes(self.path) + self.penalty_minutes()

    def options(self) -> list[tuple[str, float]]:
        """The rooms the player can walk to from here: (room id, minutes). O(deg).

        Empty once the route is complete (see the module docstring).
        """
        if self.is_complete:
            return []
        return self.graph.neighbors(self.current)

    # --- Changing the route -------------------------------------------------------
    def step_to(self, location_id: str) -> StepResult:
        """Walk to a neighbouring room. Changes nothing if the step is not allowed."""
        if self.is_complete:
            return StepResult.ROUTE_COMPLETE
        if self.step_count >= settings.PLAYER_ROUTE_MAX_STEPS:
            return StepResult.TOO_LONG
        if not any(target == location_id for target, _ in self.options()):
            return StepResult.NOT_CONNECTED
        self._stack.push(location_id)
        return StepResult.MOVED

    def undo(self) -> bool:
        """Take back the last step. False (and no change) if only the start is left. O(1)."""
        if self.step_count == 0:
            return False
        self._stack.pop()
        return True

    # --- The rules ----------------------------------------------------------------
    def remaining_checkpoints(self) -> tuple[str, ...]:
        """Checkpoints still to visit. For a fixed order, the next ones in order. O(n)."""
        done = set(completed_checkpoints(self.path, self.request))
        return tuple(c for c in self.request.checkpoints if c not in done)

    def visited_checkpoints(self) -> tuple[str, ...]:
        """Checkpoints that already count, in mission order. O(n)."""
        remaining = set(self.remaining_checkpoints())
        return tuple(c for c in self.request.checkpoints if c not in remaining)

    def check(self) -> tuple[bool, str]:
        """(True, "") if this is a valid finished route, else (False, why not). O(n * deg)."""
        ok, why = verify_route(self.graph, self.path, self.request)
        if ok:
            reason = self.requirement()
            if reason:
                return False, reason
        return ok, why

    @property
    def is_complete(self) -> bool:
        """True if the route could be submitted right now."""
        return self.check()[0]
