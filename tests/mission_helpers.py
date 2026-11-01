"""Shared helpers for the mission tests."""

from __future__ import annotations

import copy
import heapq
import itertools
import math

import settings
from mission.loader import parse_mission
from mission.mission_graph import MissionGraph
from mission.models import Connection, Location, Mission

BASE: dict = {
    "id": "test", "title": "Test Mission", "briefing": "A small test mission.", "team_size": 2,
    "start": "a", "goal": "e", "checkpoints": [], "checkpoint_order": "any",
    "required_skills": {"logic": 5},
    "locations": [
        {"id": "a", "name": "A", "x": 0, "y": 0, "z": 0}, {"id": "b", "name": "B", "x": 2, "y": 0, "z": 0},
        {"id": "c", "name": "C", "x": 4, "y": 0, "z": 0}, {"id": "d", "name": "D", "x": 1, "y": 3, "z": 0},
        {"id": "e", "name": "E", "x": 6, "y": 0, "z": 0}],
    "connections": [
        {"from": "a", "to": "b", "minutes": 2}, {"from": "b", "to": "c", "minutes": 2},
        {"from": "a", "to": "d", "minutes": 3}, {"from": "d", "to": "c", "minutes": 4},
        {"from": "c", "to": "e", "minutes": 2}],
}


def base_data() -> dict:
    """A fresh copy of a small valid mission, as parsed JSON."""
    return copy.deepcopy(BASE)


def base_mission(**changes) -> Mission:
    data = base_data()
    data.update(changes)
    return parse_mission(data, "test.json")


def bundled_mission_paths():
    return sorted(settings.MISSIONS_DIR.glob("mission*.json"))


def make_mission(node_ids: list[str], edges: list[tuple[str, str, float, bool]], start: str, goal: str,
                 checkpoints: tuple[str, ...] = (), order: str = "any") -> Mission:
    """Build a Mission directly (skipping the loader's checks) for property tests."""
    from ds.hash_map import HashMap
    return Mission("m", "M", "b", 2, start, goal, checkpoints, order, HashMap.from_pairs([("logic", 5)]),
                   tuple(Location(n, n.upper()) for n in node_ids),
                   tuple(Connection(a, b, w, two) for a, b, w, two in edges))


def reference_distances(graph: MissionGraph, source: str, use_hops: bool) -> dict[str, float]:
    """Independent Dijkstra (Python's heapq) for checking our own implementation."""
    best = {source: 0.0}
    heap = [(0.0, source)]
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > best[node]:
            continue
        for neighbor, minutes in graph.neighbors(node):
            new = cost + (1.0 if use_hops else minutes)
            if new < best.get(neighbor, math.inf):
                best[neighbor] = new
                heapq.heappush(heap, (new, neighbor))
    return best


def brute_force_best(graph: MissionGraph, start: str, goal: str, checkpoints: tuple[str, ...],
                     use_hops: bool = False) -> float:
    """Try every checkpoint order and return the cheapest total (inf if impossible)."""
    cache = {s: reference_distances(graph, s, use_hops) for s in (start, *checkpoints)}
    best = math.inf
    for order in itertools.permutations(checkpoints):
        stops = (start, *order, goal)
        total = 0.0
        for a, b in zip(stops, stops[1:]):
            total += cache[a].get(b, math.inf)
        best = min(best, total)
    return best


def chain_cost(graph: MissionGraph, stops: tuple[str, ...], use_hops: bool = False) -> float:
    """Cost of visiting the stops exactly in this order, using independent shortest distances."""
    total = 0.0
    for a, b in zip(stops, stops[1:]):
        total += reference_distances(graph, a, use_hops).get(b, math.inf)
    return total
