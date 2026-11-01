"""Route planning: suggest a route that visits the required checkpoints.

A route request names a start, a goal and some checkpoints that MUST be
visited, either in a FIXED order or in ANY order. Three algorithms can plan it:

    BFS       fewest hops (steps between locations). Ignores travel time.
    DIJKSTRA  least total travel time.
    A_STAR    least total travel time, like Dijkstra but guided by straight-line
              distance, so it usually looks at fewer locations.

FIXED order: the route is the shortest path start -> c1 -> c2 -> ... -> goal,
chained leg by leg. Time O(k * search) for k checkpoints.

ANY order: choosing the best order is a small "travelling salesman" problem
(NP-hard in general, fine for the handful of checkpoints a mission has; the
mission loader caps it at MISSION_MAX_CHECKPOINTS). Method:
    1. Run one single-source search from the start and from every checkpoint
       (k + 1 searches) to build a table of distances between all stops.
    2. Try the orders with BACKTRACKING, abandoning an order as soon as its
       partial cost is no better than the best complete order found so far
       ("pruning"). Worst case k! orders, each extended in O(1) using the table.
    3. Plan the real legs (with explored locations) only for the best order.
    A route may pass through other checkpoints on the way; that counts as a
    visit, and the table already accounts for it, so the result is optimal.
Time: O((k + 1) * search + k! * k) worst case, usually far less because of pruning.
Space: O(k^2) for the table plus the search structures.

Routes may revisit a location (for example a dead-end checkpoint: go in, come out).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

import settings
from ai.pathfinding import (PathResult, astar_path, bfs_distances, bfs_path, dijkstra_costs,
                            dijkstra_path)
from core.errors import RoutePlanError
from core.logging_config import get_logger
from mission.mission_graph import MissionGraph

logger = get_logger("route")


class RouteAlgorithm(Enum):
    """Which search plans the legs of a route."""

    BFS = "BFS"
    DIJKSTRA = "Dijkstra"
    A_STAR = "A*"

    @property
    def minimises_time(self) -> bool:
        """True if the algorithm looks for the least travel time (BFS counts hops instead)."""
        return self is not RouteAlgorithm.BFS

    @property
    def goal_text(self) -> str:
        """What the algorithm optimises, in plain words."""
        return "fewest hops" if self is RouteAlgorithm.BFS else "least time"


ALL_ALGORITHMS: tuple[RouteAlgorithm, ...] = (
    RouteAlgorithm.BFS, RouteAlgorithm.DIJKSTRA, RouteAlgorithm.A_STAR)


@dataclass(frozen=True)
class RouteRequest:
    """What to plan: from start to goal, visiting the checkpoints."""

    start: str
    goal: str
    checkpoints: tuple[str, ...] = ()
    order: str = settings.CHECKPOINT_ORDER_ANY


@dataclass(frozen=True)
class RouteLeg:
    """One stretch of a route between two stops."""

    origin: str
    destination: str
    path: tuple[str, ...]  # locations from origin to destination inclusive
    minutes: float
    hops: int
    nodes_expanded: int  # how many locations the search processed
    explored: tuple[str, ...]  # processed locations in order (for the "visited" display)


@dataclass(frozen=True)
class RoutePlan:
    """The result of planning a route (or why it failed)."""

    algorithm: RouteAlgorithm
    request: RouteRequest
    found: bool
    stops: tuple[str, ...] = ()  # start, checkpoints in the chosen order, goal
    legs: tuple[RouteLeg, ...] = ()
    reason: str = ""  # why planning failed, if it did

    @property
    def path(self) -> tuple[str, ...]:
        """The whole route as one list of locations."""
        if not self.legs:
            return self.stops[:1] if self.found else ()
        full: list[str] = list(self.legs[0].path)
        for leg in self.legs[1:]:
            full.extend(leg.path[1:])  # the first location repeats the previous leg's last
        return tuple(full)

    @property
    def total_minutes(self) -> float:
        """Total travel time."""
        return sum(leg.minutes for leg in self.legs)

    @property
    def total_hops(self) -> int:
        """Total number of steps between locations."""
        return sum(leg.hops for leg in self.legs)

    @property
    def nodes_expanded(self) -> int:
        """Locations processed by the leg searches (a measure of search effort)."""
        return sum(leg.nodes_expanded for leg in self.legs)

    @property
    def explored(self) -> tuple[str, ...]:
        """Every location the leg searches processed, leg after leg."""
        return tuple(node for leg in self.legs for node in leg.explored)


def plan_route(graph: MissionGraph, request: RouteRequest, algorithm: RouteAlgorithm) -> RoutePlan:
    """Plan a route. Returns found=False (with a reason) if some stop cannot be reached.

    Raises RoutePlanError if the request itself is malformed (unknown location,
    duplicate checkpoint, unknown order name, too many checkpoints).
    """
    _validate_request(graph, request)

    if request.order == settings.CHECKPOINT_ORDER_FIXED or not request.checkpoints:
        stops = (request.start, *request.checkpoints, request.goal)
    else:
        ordered = _best_checkpoint_order(graph, request, algorithm)
        if ordered is None:
            return RoutePlan(algorithm, request, False,
                             reason="No open route visits every checkpoint and reaches the goal.")
        stops = (request.start, *ordered, request.goal)

    legs: list[RouteLeg] = []
    for origin, destination in zip(stops, stops[1:]):
        leg = _plan_leg(graph, origin, destination, algorithm)
        if leg is None:
            return RoutePlan(algorithm, request, False, stops=stops, legs=tuple(legs),
                             reason=f"No open route from {graph.name(origin)} to {graph.name(destination)}.")
        legs.append(leg)
    plan = RoutePlan(algorithm, request, True, stops=stops, legs=tuple(legs))
    logger.info("%s plan: %d hops, %.1f min, %d nodes expanded", algorithm.value,
                plan.total_hops, plan.total_minutes, plan.nodes_expanded)
    return plan


def compare_algorithms(graph: MissionGraph, request: RouteRequest) -> list[RoutePlan]:
    """Plan the same request with BFS, Dijkstra and A*, for side-by-side comparison."""
    return [plan_route(graph, request, algorithm) for algorithm in ALL_ALGORITHMS]


def replan_from(graph: MissionGraph, current: str, request: RouteRequest, visited: set[str],
                algorithm: RouteAlgorithm) -> RoutePlan:
    """Plan again from where the team stands now (for example after a path is blocked).

    Checkpoints already visited are dropped from the request.
    """
    remaining = tuple(c for c in request.checkpoints if c not in visited and c != current)
    return plan_route(graph, RouteRequest(current, request.goal, remaining, request.order), algorithm)


def verify_route(graph: MissionGraph, path: tuple[str, ...], request: RouteRequest) -> tuple[bool, str]:
    """Check that a list of locations really is a valid route for the request.

    Rules: it starts at the start, ends at the goal, every step uses an open
    path, and every checkpoint is visited (in order, if the order is fixed).
    Returns (ok, reason). Time O(length * deg).
    """
    if not path:
        return False, "The route is empty."
    if path[0] != request.start:
        return False, f"The route must start at {graph.name(request.start)}."
    if path[-1] != request.goal:
        return False, f"The route must end at {graph.name(request.goal)}."
    for a, b in zip(path, path[1:]):
        if not graph.is_step_open(a, b):
            return False, f"No open path from {graph.name(a)} to {graph.name(b)}."

    if request.order == settings.CHECKPOINT_ORDER_FIXED:
        wanted = 0
        for location in path:
            if wanted < len(request.checkpoints) and location == request.checkpoints[wanted]:
                wanted += 1
        if wanted < len(request.checkpoints):
            return False, f"Checkpoint {graph.name(request.checkpoints[wanted])} is missed or out of order."
    else:
        visited = set(path)
        for checkpoint in request.checkpoints:
            if checkpoint not in visited:
                return False, f"Checkpoint {graph.name(checkpoint)} is never visited."
    return True, ""


# --- Internals ----------------------------------------------------------------------------------
def _validate_request(graph: MissionGraph, request: RouteRequest) -> None:
    stops = (request.start, request.goal, *request.checkpoints)
    for stop in stops:
        if not graph.is_open(stop):
            raise RoutePlanError(f"Unknown location {stop!r}.")
    if request.order not in (settings.CHECKPOINT_ORDER_ANY, settings.CHECKPOINT_ORDER_FIXED):
        raise RoutePlanError(f"Unknown checkpoint order {request.order!r}.")
    if len(set(request.checkpoints)) != len(request.checkpoints):
        raise RoutePlanError("A checkpoint is listed twice.")
    if len(request.checkpoints) > settings.MISSION_MAX_CHECKPOINTS:
        raise RoutePlanError(f"At most {settings.MISSION_MAX_CHECKPOINTS} checkpoints are supported.")


def _search(graph: MissionGraph, algorithm: RouteAlgorithm, origin: str, destination: str) -> PathResult[str]:
    if algorithm is RouteAlgorithm.BFS:
        return bfs_path(graph, origin, destination, record_explored=True,
                        max_expansions=settings.ROUTE_MAX_EXPANSIONS)
    if algorithm is RouteAlgorithm.DIJKSTRA:
        return dijkstra_path(graph, origin, destination, record_explored=True,
                             max_expansions=settings.ROUTE_MAX_EXPANSIONS)
    return astar_path(graph, origin, destination, record_explored=True,
                      max_expansions=settings.ROUTE_MAX_EXPANSIONS)


def _plan_leg(graph: MissionGraph, origin: str, destination: str, algorithm: RouteAlgorithm) -> RouteLeg | None:
    result = _search(graph, algorithm, origin, destination)
    if not result.found:
        return None
    return RouteLeg(origin, destination, result.path, graph.path_minutes(result.path),
                    len(result.path) - 1, result.nodes_expanded, result.explored)


def _distance_table(graph: MissionGraph, sources: list[str], algorithm: RouteAlgorithm) -> dict[str, dict[str, float]]:
    """Cost from each source to every location it can reach: hops for BFS, minutes otherwise.

    One single-source search per source: O(len(sources) * (V + E) log V).
    """
    table: dict[str, dict[str, float]] = {}
    for source in sources:
        if algorithm is RouteAlgorithm.BFS:
            table[source] = {node: float(steps) for node, steps in bfs_distances(graph, source).items()}
        else:
            table[source] = dijkstra_costs(graph, source)
    return table


def _best_checkpoint_order(graph: MissionGraph, request: RouteRequest,
                           algorithm: RouteAlgorithm) -> tuple[str, ...] | None:
    """Cheapest order to visit all checkpoints, by backtracking with pruning. None if impossible."""
    checkpoints = list(request.checkpoints)
    table = _distance_table(graph, [request.start, *checkpoints], algorithm)

    def cost(a: str, b: str) -> float:
        return table[a].get(b, math.inf)

    best_cost = math.inf
    best_order: list[str] | None = None
    chosen: list[str] = []

    def extend(current: str, remaining: list[str], cost_so_far: float) -> None:
        nonlocal best_cost, best_order
        if cost_so_far >= best_cost:
            return  # cannot beat the best complete order: prune this branch
        if not remaining:
            total = cost_so_far + cost(current, request.goal)
            if total < best_cost:
                best_cost, best_order = total, list(chosen)
            return
        for index, checkpoint in enumerate(remaining):
            step = cost(current, checkpoint)
            if step == math.inf:
                continue
            chosen.append(checkpoint)
            extend(checkpoint, remaining[:index] + remaining[index + 1:], cost_so_far + step)
            chosen.pop()

    # Checkpoint tables need the checkpoints as sources too; they were added above.
    extend(request.start, checkpoints, 0.0)
    return None if best_order is None else tuple(best_order)
