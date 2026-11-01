"""Tests for the mission map as a graph."""

import math

import pytest

import settings
from ai.pathfinding import dijkstra_costs
from mission.loader import load_mission, parse_mission
from mission.mission_graph import MissionGraph
from tests.mission_helpers import base_data, base_mission, bundled_mission_paths


def test_neighbors_come_from_the_connections() -> None:
    graph = MissionGraph(base_mission())
    assert graph.neighbors("a") == [("b", 2.0), ("d", 3.0)]
    assert graph.is_open("a") and not graph.is_open("zzz")
    assert graph.locations() == ["a", "b", "c", "d", "e"] and graph.name("d") == "D"


def test_one_way_connection_only_goes_one_way() -> None:
    data = base_data()
    data["connections"][4]["bidirectional"] = False  # c -> e only
    graph = MissionGraph(parse_mission(data, "t.json"))
    assert ("e", 2.0) in graph.neighbors("c") and graph.neighbors("e") == []


def test_closing_a_path_blocks_both_directions_and_reopening_restores_it() -> None:
    graph = MissionGraph(base_mission())
    graph.close_connection("a", "b")
    assert graph.neighbors("a") == [("d", 3.0)] and not graph.is_step_open("b", "a")
    assert ("b", 2.0, False) in graph.connections_from("a")  # still listed, marked blocked
    with pytest.raises(KeyError):
        graph.path_minutes(("a", "b"))
    graph.open_connection("b", "a")
    assert graph.path_minutes(("a", "b", "c")) == 4.0


def test_closing_a_missing_path_raises() -> None:
    with pytest.raises(KeyError):
        MissionGraph(base_mission()).close_connection("a", "e")


def test_path_minutes_and_minutes_between() -> None:
    graph = MissionGraph(base_mission())
    assert graph.minutes_between("a", "d") == 3.0 and graph.path_minutes(("a", "d", "c", "e")) == 9.0
    assert graph.path_minutes(("a",)) == 0


def test_heuristic_is_zero_without_positions() -> None:
    data = base_data()
    for location in data["locations"]:
        for axis in "xyz":
            del location[axis]
    graph = MissionGraph(parse_mission(data, "t.json"))
    assert not graph.has_positions() and graph.heuristic("a", "e") == 0 and graph.position("a") is None


def test_heuristic_scales_distance_by_the_smallest_minutes_per_unit() -> None:
    graph = MissionGraph(base_mission())
    assert graph.has_positions() and graph.position("e") == (6.0, 0.0, 0.0)
    assert graph.heuristic("a", "e") > 0 and graph.heuristic("a", "a") == 0
    assert graph.heuristic("a", "e") == pytest.approx(graph.heuristic("e", "a"))


@pytest.mark.parametrize("path", bundled_mission_paths(), ids=lambda p: p.name)
def test_heuristic_never_over_estimates_on_the_real_missions(path) -> None:
    """The property A* needs: heuristic(a, b) <= the true cheapest time from a to b."""
    graph = MissionGraph(load_mission(path))
    for source in graph.locations():
        true_costs = dijkstra_costs(graph, source)
        for target, cost in true_costs.items():
            assert graph.heuristic(source, target) <= cost + 1e-9
