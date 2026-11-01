"""Tests for BFS, DFS, Dijkstra and A*.

Correctness is checked three ways: hand-made cases, comparison with an
independent reference (Python's heapq). Mission-map tests are in test_route_planner.py.
"""

import heapq
import math

import pytest

from ai.pathfinding import (astar_path, bfs_distances, bfs_path, dfs_reachable, dijkstra_costs,
                            dijkstra_path)
from core.rng import GameRandom
from tests.grid_support import GridGraph



MAZE = [
    ".......",
    ".#####.",
    ".#...#.",
    ".#.#.#.",
    ".#.#...",
    ".#.####",
    "...#...",
]


def reference_costs(graph: GridGraph, start):
    """Independent Dijkstra using heapq, to check ours against."""
    best = {start: 0.0}
    heap = [(0.0, start)]
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > best[node]:
            continue
        for neighbor, step in graph.neighbors(node):
            new = cost + step
            if new < best.get(neighbor, math.inf):
                best[neighbor] = new
                heapq.heappush(heap, (new, neighbor))
    return best


def walkable(graph: GridGraph) -> list[tuple[int, int]]:
    return graph.nodes()


def legal_path(graph: GridGraph, path) -> bool:
    """Every step must be one of the graph's legal moves."""
    return all(b in {n for n, _ in graph.neighbors(a)} for a, b in zip(path, path[1:]))


# --- Hand-made cases -----------------------------------------------------------------
def test_all_algorithms_find_the_known_straight_path() -> None:
    graph = GridGraph(["....."] * 3, allow_diagonal=False)
    for search in (bfs_path, dijkstra_path, astar_path):
        result = search(graph, (0, 0), (4, 0))
        assert result.found and result.path[0] == (0, 0) and result.path[-1] == (4, 0)
        assert result.cost == pytest.approx(4)


def test_maze_path_goes_around_walls() -> None:
    graph = GridGraph(MAZE, allow_diagonal=False)
    result = astar_path(graph, (0, 0), (2, 3))
    assert result.found and legal_path(graph, result.path)
    assert all(graph.is_open(node) for node in result.path)
    assert result.cost == pytest.approx(dijkstra_path(graph, (0, 0), (2, 3)).cost)


def test_start_equals_goal() -> None:
    graph = GridGraph(["..."] * 3)
    for search in (bfs_path, dijkstra_path, astar_path):
        result = search(graph, (1, 1), (1, 1))
        assert result.found and result.path == ((1, 1),) and result.cost == 0


def test_unreachable_goal_returns_not_found_and_closest_node() -> None:
    graph = GridGraph([".....", ".###.", ".#.#.", ".###.", "....."], allow_diagonal=False)
    for search in (bfs_path, dijkstra_path, astar_path):
        result = search(graph, (0, 0), (2, 2))
        assert not result.found and result.path == () and result.cost == math.inf
    result = astar_path(graph, (0, 0), (2, 2))
    assert result.closest_node is not None
    assert graph.heuristic(result.closest_node, (2, 2)) <= 2  # got as near as the walls allow


@pytest.mark.parametrize("start, goal", [((1, 0), (0, 0)), ((0, 0), (1, 0)), ((-1, 0), (0, 0)),
                                         ((0, 0), (99, 99))])
def test_blocked_or_off_map_endpoints_do_not_crash(start, goal) -> None:
    graph = GridGraph(["#.."] * 3)
    for search in (bfs_path, dijkstra_path, astar_path):
        assert not search(graph, start, goal).found


def test_max_expansions_stops_early_and_reports_it() -> None:
    graph = GridGraph(["." * 30] * 30)
    for search in (bfs_path, dijkstra_path, astar_path):
        result = search(graph, (0, 0), (29, 29), max_expansions=5)
        assert not result.found and result.truncated and result.nodes_expanded == 5
    assert astar_path(graph, (0, 0), (29, 29), max_expansions=10_000).found


def test_record_explored_lists_processed_nodes() -> None:
    graph = GridGraph(["....."] * 5)
    result = astar_path(graph, (0, 0), (4, 4), record_explored=True)
    assert len(result.explored) == result.nodes_expanded and result.explored[0] == (0, 0)
    assert astar_path(graph, (0, 0), (4, 4)).explored == ()


def test_weights_make_paths_avoid_expensive_tiles() -> None:
    graph = GridGraph(["....."] * 3, allow_diagonal=False)
    graph.set_weight((2, 0), 50.0)
    result = astar_path(graph, (0, 0), (4, 0))
    assert (2, 0) not in result.path and result.cost == pytest.approx(
        dijkstra_path(graph, (0, 0), (4, 0)).cost)


def test_bfs_counts_steps_not_weighted_cost() -> None:
    graph = GridGraph(["....."] * 3, allow_diagonal=False)
    graph.set_weight((2, 0), 50.0)
    assert bfs_path(graph, (0, 0), (4, 0)).cost == 4  # fewest steps, ignores weight


def test_bfs_distances_with_limit() -> None:
    graph = GridGraph(["....."], allow_diagonal=False)
    assert bfs_distances(graph, (0, 0)) == {(c, 0): c for c in range(5)}
    assert set(bfs_distances(graph, (0, 0), max_steps=2)) == {(0, 0), (1, 0), (2, 0)}
    assert bfs_distances(GridGraph(["#.."]), (0, 0)) == {}


def test_dijkstra_costs_with_budget() -> None:
    graph = GridGraph(["....."], allow_diagonal=False)
    assert dijkstra_costs(graph, (0, 0)) == {(c, 0): float(c) for c in range(5)}
    assert set(dijkstra_costs(graph, (0, 0), max_cost=2)) == {(0, 0), (1, 0), (2, 0)}


def test_dfs_reachable_respects_walls() -> None:
    graph = GridGraph([".#.", ".#.", ".#."], allow_diagonal=False)
    assert dfs_reachable(graph, (0, 0)) == {(0, 0), (0, 1), (0, 2)}
    assert dfs_reachable(graph, (1, 0)) == set()


# --- Compared with an independent reference ------------------------------------------------
@pytest.mark.parametrize("diagonal", [False, True])
def test_dijkstra_costs_match_reference_on_random_grids(diagonal: bool) -> None:
    rng = GameRandom(21)
    for _ in range(15):
        rows = ["".join("#" if rng.chance(0.25) else "." for _ in range(14)) for _ in range(12)]
        graph = GridGraph(rows, allow_diagonal=diagonal)
        nodes = walkable(graph)
        if not nodes:
            continue
        start = rng.choice(nodes)
        ours = dijkstra_costs(graph, start)
        expected = reference_costs(graph, start)
        assert ours.keys() == expected.keys()
        assert all(ours[node] == pytest.approx(expected[node]) for node in ours)


@pytest.mark.parametrize("diagonal", [False, True])
def test_astar_is_optimal_and_legal_on_random_grids(diagonal: bool) -> None:
    rng = GameRandom(33)
    for _ in range(15):
        rows = ["".join("#" if rng.chance(0.22) else "." for _ in range(16)) for _ in range(12)]
        graph = GridGraph(rows, allow_diagonal=diagonal)
        nodes = walkable(graph)
        if len(nodes) < 2:
            continue
        for _pair in range(8):
            start, goal = rng.choice(nodes), rng.choice(nodes)
            truth = reference_costs(graph, start).get(goal)
            result = astar_path(graph, start, goal)
            if truth is None:
                assert not result.found
            else:
                assert result.found and result.cost == pytest.approx(truth)
                assert legal_path(graph, result.path)
                assert result.path[0] == start and result.path[-1] == goal
                assert dijkstra_path(graph, start, goal).cost == pytest.approx(truth)


def test_bfs_gives_fewest_steps_on_four_direction_grid() -> None:
    rng = GameRandom(4)
    rows = ["".join("#" if rng.chance(0.2) else "." for _ in range(15)) for _ in range(15)]
    graph = GridGraph(rows, allow_diagonal=False)
    nodes = walkable(graph)
    for _ in range(25):
        start, goal = rng.choice(nodes), rng.choice(nodes)
        a, b = bfs_path(graph, start, goal), astar_path(graph, start, goal)
        assert a.found == b.found
        if a.found:
            assert a.cost == pytest.approx(b.cost)  # uniform costs: fewest steps = cheapest
