"""Tests for route planning with required checkpoints."""

import math

import pytest

import settings
from ai.pathfinding import dijkstra_path
from core.errors import RoutePlanError
from core.rng import GameRandom
from mission.loader import load_mission
from mission.mission_graph import MissionGraph
from mission.route_planner import (ALL_ALGORITHMS, RouteAlgorithm, RouteRequest, compare_algorithms,
                                   plan_route, replan_from, verify_route)
from tests.mission_helpers import (base_mission, brute_force_best, bundled_mission_paths, chain_cost,
                                   make_mission)

BFS, DIJKSTRA, A_STAR = ALL_ALGORITHMS


def real(number: int):
    mission = load_mission(settings.MISSIONS_DIR / f"mission{number}.json")
    graph = MissionGraph(mission)
    return mission, graph, RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)


# --- The three bundled missions, with hand-checked numbers ---------------------------------------
def test_mission_one_bfs_and_dijkstra_choose_different_routes() -> None:
    _, graph, request = real(1)
    bfs, dijkstra, a_star = compare_algorithms(graph, request)
    assert bfs.path == ("atrium", "corridor", "lab", "vault") and (bfs.total_hops, bfs.total_minutes) == (3, 14)
    expected = ("atrium", "corridor", "lab", "archive", "vault")
    assert dijkstra.path == a_star.path == expected and (dijkstra.total_hops, dijkstra.total_minutes) == (4, 9)
    assert a_star.nodes_expanded < dijkstra.nodes_expanded       # the heuristic saves work


def test_mission_two_fixed_order_and_one_way_road() -> None:
    _, graph, request = real(2)
    bfs, dijkstra, a_star = compare_algorithms(graph, request)
    assert dijkstra.path == ("service_gate", "loading_bay", "control_room", "ballroom", "balcony", "rooftop")
    assert dijkstra.total_minutes == a_star.total_minutes == 18 and a_star.path == dijkstra.path
    assert bfs.total_minutes == 20 and "stairwell" in bfs.path   # fewest hops is not fastest
    assert dijkstra.stops == ("service_gate", "control_room", "ballroom", "rooftop")
    assert not graph.is_step_open("rooftop", "balcony")           # the zip-line only goes down


def test_mission_three_any_order_finds_the_fastest_order() -> None:
    _, graph, request = real(3)
    dijkstra = plan_route(graph, request, DIJKSTRA)
    assert dijkstra.stops == ("dock", "shaft", "workshop", "records", "control")
    assert dijkstra.total_minutes == 27
    assert plan_route(graph, request, BFS).total_hops == 9


@pytest.mark.parametrize("path", bundled_mission_paths(), ids=lambda p: p.name)
def test_every_algorithm_gives_a_valid_route_on_every_mission(path) -> None:
    mission = load_mission(path)
    graph = MissionGraph(mission)
    request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
    for plan in compare_algorithms(graph, request):
        assert plan.found
        assert verify_route(graph, plan.path, request) == (True, "")
        assert plan.total_minutes == pytest.approx(graph.path_minutes(plan.path))
        assert plan.total_hops == len(plan.path) - 1 and plan.nodes_expanded == len(plan.explored)


@pytest.mark.parametrize("path", bundled_mission_paths(), ids=lambda p: p.name)
def test_time_algorithms_match_a_brute_force_reference(path) -> None:
    mission = load_mission(path)
    graph = MissionGraph(mission)
    request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
    if request.order == "fixed":      # only one order is allowed: the one in the file
        stops = (mission.start, *mission.checkpoints, mission.goal)
        best_minutes, best_hops = chain_cost(graph, stops), chain_cost(graph, stops, use_hops=True)
    else:
        best_minutes = brute_force_best(graph, mission.start, mission.goal, mission.checkpoints)
        best_hops = brute_force_best(graph, mission.start, mission.goal, mission.checkpoints, use_hops=True)
    assert plan_route(graph, request, DIJKSTRA).total_minutes == pytest.approx(best_minutes)
    assert plan_route(graph, request, A_STAR).total_minutes == pytest.approx(best_minutes)
    assert plan_route(graph, request, BFS).total_hops == best_hops


# --- Property test on random graphs (including one-way roads) -------------------------------------
@pytest.mark.parametrize("seed", range(40))
def test_any_order_is_optimal_on_random_graphs(seed) -> None:
    rng = GameRandom(1000 + seed)
    size = rng.randint(5, 9)
    ids = [f"n{i}" for i in range(size)]
    edges, seen = [], set()
    for i in range(1, size):                                   # a random spanning chain keeps it mostly connected
        j = rng.randint(0, i - 1)
        edges.append((ids[j], ids[i], float(rng.randint(1, 9)), True)); seen.add((j, i))
    for _ in range(rng.randint(2, size * 2)):
        a, b = rng.randint(0, size - 1), rng.randint(0, size - 1)
        if a != b and (a, b) not in seen and (b, a) not in seen:
            edges.append((ids[a], ids[b], float(rng.randint(1, 9)), rng.chance(0.8))); seen.add((a, b))
    picks = ids[:]
    chosen = []
    for _ in range(min(3, size - 2) + 2):
        chosen.append(picks.pop(rng.randint(0, len(picks) - 1)))
    start, goal, checkpoints = chosen[0], chosen[1], tuple(chosen[2:])
    graph = MissionGraph(make_mission(ids, edges, start, goal, checkpoints))
    request = RouteRequest(start, goal, checkpoints, "any")

    for algorithm, use_hops in ((DIJKSTRA, False), (A_STAR, False), (BFS, True)):
        expected = brute_force_best(graph, start, goal, checkpoints, use_hops)
        plan = plan_route(graph, request, algorithm)
        if math.isinf(expected):
            assert not plan.found and plan.path == () and plan.reason
        else:
            assert plan.found and verify_route(graph, plan.path, request)[0]
            measured = plan.total_hops if use_hops else plan.total_minutes
            assert measured == pytest.approx(expected)


# --- Order rules ---------------------------------------------------------------------------------------
def test_any_order_is_never_worse_than_fixed_order() -> None:
    _, graph, request = real(3)
    fixed = RouteRequest(request.start, request.goal, request.checkpoints, "fixed")
    assert plan_route(graph, request, DIJKSTRA).total_minutes <= plan_route(graph, fixed, DIJKSTRA).total_minutes
    fixed_plan = plan_route(graph, fixed, DIJKSTRA)
    assert fixed_plan.stops == ("dock", "records", "shaft", "workshop", "control")  # exactly as listed
    assert verify_route(graph, fixed_plan.path, fixed)[0]


def test_a_route_may_revisit_a_location() -> None:
    mission = make_mission(["a", "b", "c", "d"], [("a", "b", 1, True), ("b", "c", 1, True), ("b", "d", 1, True)],
                           "a", "d", ("c",))
    plan = plan_route(MissionGraph(mission), RouteRequest("a", "d", ("c",), "any"), DIJKSTRA)
    assert plan.path == ("a", "b", "c", "b", "d") and plan.total_minutes == 4


def test_passing_through_a_checkpoint_counts_as_visiting_it() -> None:
    graph = MissionGraph(base_mission())
    request = RouteRequest("a", "e", ("c",), "any")
    plan = plan_route(graph, request, DIJKSTRA)
    assert plan.path == ("a", "b", "c", "e") and plan.total_minutes == 6


def test_no_checkpoints_equals_a_plain_shortest_path() -> None:
    graph = MissionGraph(base_mission())
    plan = plan_route(graph, RouteRequest("a", "e"), DIJKSTRA)
    direct = dijkstra_path(graph, "a", "e")
    assert plan.path == direct.path and plan.total_minutes == direct.cost and len(plan.legs) == 1


def test_start_equals_goal_with_no_checkpoints_is_a_zero_length_route() -> None:
    plan = plan_route(MissionGraph(base_mission()), RouteRequest("a", "a"), BFS)
    assert plan.found and plan.path == ("a",) and plan.total_minutes == 0 and plan.total_hops == 0


def test_path_joins_legs_without_repeating_the_junction() -> None:
    _, graph, request = real(2)
    plan = plan_route(graph, request, DIJKSTRA)
    assert len(plan.legs) == 3
    joined = [plan.legs[0].path[0]] + [n for leg in plan.legs for n in leg.path[1:]]
    assert plan.path == tuple(joined)


# --- Blocked roads, failures and replanning ----------------------------------------------------------------
def test_closing_a_road_changes_the_route() -> None:
    _, graph, request = real(2)
    graph.close_connection("ballroom", "balcony")
    plan = plan_route(graph, request, DIJKSTRA)
    assert plan.found and "balcony" not in plan.path and plan.total_minutes == 20
    graph.open_connection("ballroom", "balcony")
    assert plan_route(graph, request, DIJKSTRA).total_minutes == 18


def test_unreachable_checkpoint_gives_a_failed_plan_with_a_reason() -> None:
    _, graph, request = real(2)
    graph.close_connection("loading_bay", "control_room")
    graph.close_connection("control_room", "ballroom")
    graph.close_connection("control_room", "server_nook")
    for algorithm in ALL_ALGORITHMS:
        plan = plan_route(graph, request, algorithm)
        assert not plan.found and plan.path == () and "Control Room" in plan.reason


def test_any_order_with_an_impossible_checkpoint_fails_cleanly() -> None:
    _, graph, request = real(3)
    graph.close_connection("dock", "tunnel"); graph.close_connection("dock", "warehouse")
    plan = plan_route(graph, request, DIJKSTRA)
    assert not plan.found and "No open route" in plan.reason


def test_replan_after_a_road_closes_mid_mission() -> None:
    _, graph, request = real(2)
    graph.close_connection("ballroom", "balcony")
    plan = replan_from(graph, "ballroom", request, {"control_room", "ballroom"}, DIJKSTRA)
    assert plan.request.start == "ballroom" and plan.request.checkpoints == ()
    assert plan.path == ("ballroom", "stairwell", "rooftop") and plan.total_minutes == 11


def test_replan_keeps_checkpoints_not_yet_visited() -> None:
    _, graph, request = real(3)
    plan = replan_from(graph, "shaft", request, {"shaft"}, DIJKSTRA)
    assert set(plan.request.checkpoints) == {"records", "workshop"} and plan.found
    assert verify_route(graph, plan.path, plan.request)[0]


# --- Request validation ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("request_", [
    RouteRequest("zzz", "e"), RouteRequest("a", "zzz"), RouteRequest("a", "e", ("zzz",)),
    RouteRequest("a", "e", ("b", "b")), RouteRequest("a", "e", ("b",), "random"),
    RouteRequest("a", "e", tuple(f"x{i}" for i in range(settings.MISSION_MAX_CHECKPOINTS + 1))),
])
def test_malformed_requests_raise(request_) -> None:
    with pytest.raises(RoutePlanError):
        plan_route(MissionGraph(base_mission()), request_, DIJKSTRA)


# --- verify_route ------------------------------------------------------------------------------------------------------
def test_verify_route_rejects_bad_routes() -> None:
    graph = MissionGraph(base_mission())
    request = RouteRequest("a", "e", ("d",), "any")
    assert verify_route(graph, ("a", "d", "c", "e"), request) == (True, "")
    assert verify_route(graph, (), request)[0] is False
    assert "start" in verify_route(graph, ("b", "c", "e"), request)[1]
    assert "end" in verify_route(graph, ("a", "b", "c"), request)[1]
    assert "No open path" in verify_route(graph, ("a", "c", "e"), request)[1]
    assert "never visited" in verify_route(graph, ("a", "b", "c", "e"), request)[1]
    graph.close_connection("c", "e")
    assert "No open path" in verify_route(graph, ("a", "d", "c", "e"), request)[1]


def test_verify_route_checks_fixed_order() -> None:
    graph = MissionGraph(base_mission())
    ordered = RouteRequest("a", "e", ("d", "c"), "fixed")
    assert verify_route(graph, ("a", "d", "c", "e"), ordered)[0]
    assert "missed or out of order" in verify_route(graph, ("a", "b", "c", "d", "c", "e"), RouteRequest("a", "e", ("d", "b"), "fixed"))[1]
    assert not verify_route(graph, ("a", "b", "c", "e"), ordered)[0]


def test_algorithm_labels() -> None:
    assert BFS.goal_text == "fewest hops" and not BFS.minimises_time
    assert DIJKSTRA.minimises_time and A_STAR.value == "A*" and len(ALL_ALGORITHMS) == 3
