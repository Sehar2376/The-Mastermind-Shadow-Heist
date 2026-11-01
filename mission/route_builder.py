"""The route the PLAYER builds, one room at a time.

The player decides where to go next. The computer only checks the rules: you can
only walk along open paths, and a finished route must start at the start, end at
the goal and visit every required checkpoint (in order, if the mission says so).

Nothing here suggests anything. Suggestions come only from ai/assistant.py, and
only when the player asks for them.

Data structure: the steps taken are kept on our own ds.Stack, so "undo" is a
single pop. Costs: step_to O(deg), undo O(1), path / total_minutes / check
O(n * deg) for a route of n steps (n is capped by settings.PLAYER_ROUTE_MAX_STEPS).
"""

from __future__ import annotations

from enum import Enum, auto

import settings
from ds.stack import Stack
from mission.mission_graph import MissionGraph
from mission.route_planner import RouteRequest, verify_route


class StepResult(Enum):
    """What happened when the player tried to walk to a room."""

    MOVED = auto()
    NOT_CONNECTED = auto()  # there is no open path from here to that room
    TOO_LONG = auto()  # the route reached its step limit


class PlayerRoute:
    """The player's route so far. It always contains at least the start."""

    def __init__(self, graph: MissionGraph, request: RouteRequest) -> None:
        self.graph = graph
        self.request = request
        self._stack: Stack[str] = Stack()
        self._stack.push(request.start)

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
        return self.graph.path_minutes(self.path)

    def options(self) -> list[tuple[str, float]]:
        """The rooms the player can walk to from here: (room id, minutes). O(deg)."""
        return self.graph.neighbors(self.current)

    # --- Changing the route -------------------------------------------------------
    def step_to(self, location_id: str) -> StepResult:
        """Walk to a neighbouring room. Changes nothing if the step is not allowed."""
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
        checkpoints = self.request.checkpoints
        if self.request.order == settings.CHECKPOINT_ORDER_FIXED:
            wanted = 0
            for location in self.path:
                if wanted < len(checkpoints) and location == checkpoints[wanted]:
                    wanted += 1
            return checkpoints[wanted:]
        visited = set(self.path)
        return tuple(c for c in checkpoints if c not in visited)

    def check(self) -> tuple[bool, str]:
        """(True, "") if this is a valid finished route, else (False, why not). O(n * deg)."""
        return verify_route(self.graph, self.path, self.request)

    @property
    def is_complete(self) -> bool:
        """True if the route could be submitted right now."""
        return self.check()[0]
