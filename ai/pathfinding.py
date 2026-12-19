"""Search algorithms on any graph: BFS, DFS, Dijkstra and A*.

Pure logic, no game engine. The algorithms work on ANY graph that offers the
three methods of SearchGraph (below): the mission map of locations, or a tile
grid used in tests. Notation: V = nodes the search can reach, E = edges
between them.

Data structures used (all from scratch except the hash tables):
    ds.Queue     BFS frontier
    ds.Stack     DFS frontier
    ds.MinHeap   Dijkstra and A* open lists (lazy deletion of stale entries)
    dict / set   hash tables: g-scores, came-from links, visited and closed sets,
                 each with O(1) average lookup

All path searches are SAFE to call with bad input. A blocked or off-map start
or goal, or an unreachable goal, returns a PathResult with found=False instead
of raising. Searches can be capped with `max_expansions` so that one call can
never eat a whole frame.

Summary (d = path length in steps):
    BFS       Time O(V + E)          Space O(V)   fewest STEPS, ignores tile weights
    DFS       Time O(V + E)          Space O(V)   reachability only, not shortest
    Dijkstra  Time O((V + E) log V)  Space O(V)   cheapest path, explores in all directions
    A*        Time O((V + E) log V) worst case; far fewer nodes in practice because the
              heuristic steers the search toward the goal. Best case O(d) when the
              heuristic is exact (an open straight corridor).
"""

from __future__ import annotations

import math
from collections.abc import Hashable
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from core.logging_config import get_logger
from ds.min_heap import MinHeap
from ds.queue import Queue
from ds.stack import Stack

N = TypeVar("N", bound=Hashable)  # a node: a location id, a (col, row) tuple, anything hashable


class SearchGraph(Protocol[N]):
    """What a graph must offer so the searches can use it.

    is_open(node)       True if the node exists and can be entered.
    neighbors(node)     legal moves from a node as (next node, step cost) pairs.
    heuristic(a, b)     cheap lower bound on the cost from a to b (0 is always safe;
                        A* then behaves like Dijkstra). It must never over-estimate.
    """

    def is_open(self, node: N) -> bool: ...

    def neighbors(self, node: N) -> list[tuple[N, float]]: ...

    def heuristic(self, a: N, b: N) -> float: ...


logger = get_logger("pathfinding")

_NO_PATH: tuple[()] = ()


@dataclass(frozen=True)
class PathResult(Generic[N]):
    """Outcome of a path search.

    Attributes:
        path: Nodes from start to goal inclusive. Empty if no path was found.
        cost: Total cost of the path (inf if not found).
        found: True if a path was found.
        nodes_expanded: How many nodes the search processed. Compare algorithms by this.
        truncated: True if the search stopped early because of max_expansions.
        closest_node: The processed node nearest the goal (by the graph's
            heuristic). Useful when the goal is unreachable: walk there instead.
        explored: Processed nodes in order, only if record_explored=True (for the
            Phase 7 debug overlay).
    """

    path: tuple[N, ...]
    cost: float
    found: bool
    nodes_expanded: int
    truncated: bool = False
    closest_node: N | None = None
    explored: tuple[N, ...] = ()


def _failure(expanded: int = 0, truncated: bool = False, closest: N | None = None,
             explored: tuple[N, ...] = ()) -> PathResult[N]:
    return PathResult(_NO_PATH, math.inf, False, expanded, truncated, closest, explored)


def _valid_endpoints(graph: SearchGraph[N], start: N, goal: N, who: str) -> bool:
    """Check start and goal are walkable. Logs and returns False if not. O(1)."""
    if not graph.is_open(start):
        logger.debug("%s: start %s is blocked or off the map.", who, start)
        return False
    if not graph.is_open(goal):
        logger.debug("%s: goal %s is blocked or off the map.", who, goal)
        return False
    return True


def _rebuild_path(came_from: dict[N, N], start: N, goal: N) -> tuple[N, ...]:
    """Follow came-from links back from the goal, then reverse. O(path length)."""
    path = [goal]
    while path[-1] != start:
        path.append(came_from[path[-1]])
    path.reverse()
    return tuple(path)


# --- Breadth-first search ----------------------------------------------------------
def bfs_path(graph: SearchGraph[N], start: N, goal: N, *, max_expansions: int | None = None,
             record_explored: bool = False) -> PathResult[N]:
    """Fewest-STEPS path. Ignores tile weights. Time O(V + E), space O(V).

    The result's `cost` is the number of steps. On a graph with diagonals the
    fewest steps is not always the shortest distance; use A* for that.
    """
    if not _valid_endpoints(graph, start, goal, "bfs"):
        return _failure()
    if start == goal:
        return PathResult((start,), 0.0, True, 0)

    frontier: Queue[N] = Queue()
    frontier.enqueue(start)
    came_from: dict[N, N] = {}
    seen: set[N] = {start}
    expanded = 0
    explored: list[N] = []

    while not frontier.is_empty():
        if max_expansions is not None and expanded >= max_expansions:
            return _failure(expanded, truncated=True, explored=tuple(explored))
        current = frontier.dequeue()
        expanded += 1
        if record_explored:
            explored.append(current)
        for neighbor, _cost in graph.neighbors(current):
            if neighbor in seen:
                continue
            seen.add(neighbor)
            came_from[neighbor] = current
            if neighbor == goal:  # early exit: BFS finds the fewest steps on discovery
                path = _rebuild_path(came_from, start, goal)
                return PathResult(path, float(len(path) - 1), True, expanded, explored=tuple(explored))
            frontier.enqueue(neighbor)
    return _failure(expanded, explored=tuple(explored))


def bfs_distances(graph: SearchGraph[N], start: N, max_steps: int | None = None) -> dict[N, int]:
    """Steps from `start` to every node within `max_steps` (all reachable if None).

    Used for "which locations are within N steps of here?" questions.
    Time O(V + E) (less with a small max_steps), space O(V).
    """
    if not graph.is_open(start):
        return {}
    distance: dict[N, int] = {start: 0}
    frontier: Queue[N] = Queue()
    frontier.enqueue(start)
    while not frontier.is_empty():
        current = frontier.dequeue()
        if max_steps is not None and distance[current] >= max_steps:
            continue
        for neighbor, _cost in graph.neighbors(current):
            if neighbor not in distance:
                distance[neighbor] = distance[current] + 1
                frontier.enqueue(neighbor)
    return distance


# --- Depth-first search --------------------------------------------------------------
def dfs_reachable(graph: SearchGraph[N], start: N) -> set[N]:
    """Every node reachable from `start`, using an explicit Stack (no recursion).

    Used at level load to prove the extraction point and targets can be reached.
    Time O(V + E), space O(V). Returns an empty set if start is blocked.
    """
    if not graph.is_open(start):
        return set()
    visited: set[N] = {start}
    pending: Stack[N] = Stack()
    pending.push(start)
    while not pending.is_empty():
        current = pending.pop()
        for neighbor, _cost in graph.neighbors(current):
            if neighbor not in visited:
                visited.add(neighbor)
                pending.push(neighbor)
    return visited


# --- Dijkstra ------------------------------------------------------------------------
def dijkstra_path(graph: SearchGraph[N], start: N, goal: N, *, max_expansions: int | None = None,
                  record_explored: bool = False) -> PathResult[N]:
    """Cheapest path using weighted step costs.

    Explores outward in every direction in order of cost, so it processes many
    more nodes than A*. Time O((V + E) log V), space O(V).
    """
    if not _valid_endpoints(graph, start, goal, "dijkstra"):
        return _failure()
    if start == goal:
        return PathResult((start,), 0.0, True, 0)

    cost_so_far: dict[N, float] = {start: 0.0}
    came_from: dict[N, N] = {}
    done: set[N] = set()
    open_heap: MinHeap[N] = MinHeap()
    open_heap.push(0.0, start)
    expanded = 0
    explored: list[N] = []

    while not open_heap.is_empty():
        _priority, current = open_heap.pop()
        if current in done:  # stale entry: a cheaper one was already processed
            continue
        if max_expansions is not None and expanded >= max_expansions:
            return _failure(expanded, truncated=True, explored=tuple(explored))
        done.add(current)
        expanded += 1
        if record_explored:
            explored.append(current)
        if current == goal:
            return PathResult(_rebuild_path(came_from, start, goal), cost_so_far[goal], True,
                              expanded, explored=tuple(explored))
        for neighbor, step_cost in graph.neighbors(current):
            if neighbor in done:
                continue
            new_cost = cost_so_far[current] + step_cost
            if new_cost < cost_so_far.get(neighbor, math.inf):
                cost_so_far[neighbor] = new_cost
                came_from[neighbor] = current
                open_heap.push(new_cost, neighbor)
    return _failure(expanded, explored=tuple(explored))


def dijkstra_costs(graph: SearchGraph[N], start: N, max_cost: float | None = None) -> dict[N, float]:
    """Cheapest cost from `start` to EVERY node within `max_cost` (single source, all targets).

    Phase 4 uses this for the noise map: a sound of loudness L spreads with
    max_cost = L, and each tile's loudness is L minus its cost.
    Time O((V + E) log V) (only nodes within max_cost are touched), space O(V).
    """
    if not graph.is_open(start):
        return {}
    cost_so_far: dict[N, float] = {start: 0.0}
    done: set[N] = set()
    open_heap: MinHeap[N] = MinHeap()
    open_heap.push(0.0, start)
    while not open_heap.is_empty():
        _priority, current = open_heap.pop()
        if current in done:
            continue
        done.add(current)
        for neighbor, step_cost in graph.neighbors(current):
            if neighbor in done:
                continue
            new_cost = cost_so_far[current] + step_cost
            if max_cost is not None and new_cost > max_cost:
                continue
            if new_cost < cost_so_far.get(neighbor, math.inf):
                cost_so_far[neighbor] = new_cost
                open_heap.push(new_cost, neighbor)
    return {node: cost for node, cost in cost_so_far.items() if node in done}


# --- A* ----------------------------------------------------------------------------------
def astar_path(graph: SearchGraph[N], start: N, goal: N, *, max_expansions: int | None = None,
               record_explored: bool = False) -> PathResult[N]:
    """Cheapest path, guided by the graph's heuristic.

    Each node is ranked by f = g + h, where g is the cost so far and h is the
    heuristic estimate of the cost still to go. Because h never over-estimates
    and is consistent, the first time the goal is taken from the open list the
    path is optimal, and each node is processed at most once.

    Time O((V + E) log V) worst case, space O(V). Typically processes far fewer
    nodes than Dijkstra or BFS.

    If the goal cannot be reached, `closest_node` in the result names the
    processed node nearest to it, so the caller can walk there instead.
    """
    if not _valid_endpoints(graph, start, goal, "astar"):
        return _failure()
    if start == goal:
        return PathResult((start,), 0.0, True, 0, closest_node=start)

    cost_so_far: dict[N, float] = {start: 0.0}  # "g" scores, a hash table
    came_from: dict[N, N] = {}
    closed: set[N] = set()
    open_heap: MinHeap[N] = MinHeap()
    open_heap.push(graph.heuristic(start, goal), start)
    expanded = 0
    explored: list[N] = []
    closest, closest_h = start, graph.heuristic(start, goal)

    while not open_heap.is_empty():
        _priority, current = open_heap.pop()
        if current in closed:  # stale entry (lazy deletion)
            continue
        if max_expansions is not None and expanded >= max_expansions:
            return _failure(expanded, truncated=True, closest=closest, explored=tuple(explored))
        closed.add(current)
        expanded += 1
        if record_explored:
            explored.append(current)
        if current == goal:
            return PathResult(_rebuild_path(came_from, start, goal), cost_so_far[goal], True,
                              expanded, closest_node=goal, explored=tuple(explored))

        h_here = graph.heuristic(current, goal)
        if h_here < closest_h:
            closest, closest_h = current, h_here

        for neighbor, step_cost in graph.neighbors(current):
            if neighbor in closed:
                continue
            new_cost = cost_so_far[current] + step_cost
            if new_cost < cost_so_far.get(neighbor, math.inf):
                cost_so_far[neighbor] = new_cost
                came_from[neighbor] = current
                open_heap.push(new_cost + graph.heuristic(neighbor, goal), neighbor)
    return _failure(expanded, closest=closest, explored=tuple(explored))


# --- The one 4-way walking BFS of the game (19 Dec 2026) ---------------------------------------------------
class WalkGraph:
    """A tile world seen as 4-way walking steps, for BFS: doors count as passable (they open by themselves when a
    body comes up to them). `rect` = (x, y, w, h) keeps every step inside one room (the furniture lanes).

    Before 19 Dec 2026 this BFS was written out three times (core/field_states.py, ui/field_view.py,
    scripts/tour_gui.py, with Python's deque). Now they all call bfs_path / bfs_distances above, on our own Queue.
    The neighbour order (east, west, south, north) is the old one, so every path is the same tile for tile."""

    _STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def __init__(self, world, rect: tuple[int, int, int, int] | None = None, doors: bool = True) -> None:  # noqa: ANN001
        self._world = world
        self._rect = rect
        self._ok = world.passable if doors else world.walkable  # doors=False: a closed door is a wall

    def is_open(self, node: tuple[int, int]) -> bool:
        return self._ok(*node)

    def _inside(self, x: int, y: int) -> bool:
        if self._rect is None:
            return True
        rx, ry, rw, rh = self._rect
        return rx <= x < rx + rw and ry <= y < ry + rh

    def neighbors(self, node: tuple[int, int]) -> list[tuple[tuple[int, int], float]]:
        x, y = node
        return [((x + dx, y + dy), 1.0) for dx, dy in self._STEPS
                if self._inside(x + dx, y + dy) and self._ok(x + dx, y + dy)]

    def heuristic(self, a: tuple[int, int], b: tuple[int, int]) -> float:
        return float(abs(a[0] - b[0]) + abs(a[1] - b[1]))


def walk_path(world, start: tuple[int, int], goal: tuple[int, int],  # noqa: ANN001
              rect: tuple[int, int, int, int] | None = None) -> list[tuple[int, int]]:
    """Shortest 4-way walking path from start to goal (both included), or [] when there is none. BFS, O(V + E)."""
    if start == goal:
        return [start]
    graph = WalkGraph(world, rect)
    if not graph.is_open(start):  # a body may stand on an odd tile: search from it anyway, like the old copies did
        graph = _StartAnywhere(graph, start)
    return list(bfs_path(graph, start, goal).path)


def nearest_walkable(world, start: tuple[int, int], goals) -> tuple[tuple[int, int], list[tuple[int, int]]] | None:  # noqa: ANN001
    """The goal with the fewest walking steps from start, and the path to it. ONE BFS (bfs_distances) ranks every goal
    at once; ties go to the earlier goal in `goals`. None if no goal can be reached."""
    goals = list(goals)
    if not goals:
        return None
    graph = WalkGraph(world)
    if not graph.is_open(start):
        graph = _StartAnywhere(graph, start)
    steps = bfs_distances(graph, start)
    best = None
    for goal in goals:
        d = steps.get(goal)
        if d is not None and (best is None or d < best[0]):
            best = (d, goal)
    if best is None:
        return None
    return best[1], walk_path(world, start, best[1])


class _StartAnywhere:
    """Lets a search start on a tile that is not itself passable (the old copies allowed it)."""

    def __init__(self, graph: WalkGraph, start: tuple[int, int]) -> None:
        self._graph, self._start = graph, start

    def is_open(self, node: tuple[int, int]) -> bool:
        return node == self._start or self._graph.is_open(node)

    def neighbors(self, node: tuple[int, int]) -> list[tuple[tuple[int, int], float]]:
        return self._graph.neighbors(node)

    def heuristic(self, a: tuple[int, int], b: tuple[int, int]) -> float:
        return self._graph.heuristic(a, b)
