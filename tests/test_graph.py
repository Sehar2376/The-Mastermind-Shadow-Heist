"""Tests for our Graph."""

import math

import pytest

from core.rng import GameRandom
from ds.graph import Graph


def square() -> Graph[str]:
    graph: Graph[str] = Graph()
    for vertex in "abcd":
        graph.add_vertex(vertex)
    graph.add_edge("a", "b", 1); graph.add_edge("b", "c", 2); graph.add_edge("c", "d", 3); graph.add_edge("a", "d", 4)
    return graph


def test_undirected_edges_work_both_ways_and_count_once() -> None:
    graph = square()
    assert graph.has_edge("a", "b") and graph.has_edge("b", "a")
    assert graph.edge_count == 4 and graph.vertex_count == 4
    assert graph.edge_weight("b", "a") == 1


def test_directed_edges_go_one_way() -> None:
    graph: Graph[str] = Graph(directed=True)
    graph.add_vertex("a"); graph.add_vertex("b")
    graph.add_edge("a", "b", 2)
    assert graph.has_edge("a", "b") and not graph.has_edge("b", "a")
    assert graph.neighbors("b") == [] and graph.neighbors("a") == [("b", 2)]


def test_neighbors_keep_insertion_order_and_vertices_too() -> None:
    graph = square()
    assert graph.neighbors("a") == [("b", 1), ("d", 4)]
    assert graph.vertices() == ["a", "b", "c", "d"]
    assert graph.degree("a") == 2 and graph.degree("zzz") == 0


def test_adding_a_vertex_twice_is_harmless() -> None:
    graph: Graph[str] = Graph()
    graph.add_vertex("a"); graph.add_vertex("a")
    assert graph.vertex_count == 1


def test_closing_and_opening_edges() -> None:
    graph = square()
    graph.set_edge_open("a", "b", False)
    assert not graph.is_edge_open("a", "b") and not graph.is_edge_open("b", "a")  # undirected: both
    assert graph.neighbors("a") == [("d", 4)]
    assert [e.is_open for e in graph.edges_from("a")] == [False, True]  # still listed, marked closed
    graph.set_edge_open("a", "b", True)
    assert graph.neighbors("a") == [("b", 1), ("d", 4)]


def test_closing_a_directed_edge_leaves_the_other_direction() -> None:
    graph: Graph[str] = Graph(directed=True)
    graph.add_vertex("a"); graph.add_vertex("b")
    graph.add_edge("a", "b"); graph.add_edge("b", "a")
    graph.set_edge_open("a", "b", False)
    assert not graph.is_edge_open("a", "b") and graph.is_edge_open("b", "a")


def test_remove_edge() -> None:
    graph = square()
    graph.remove_edge("a", "b")
    assert not graph.has_edge("a", "b") and not graph.has_edge("b", "a") and graph.edge_count == 3
    with pytest.raises(KeyError):
        graph.remove_edge("a", "b")


@pytest.mark.parametrize("a, b, weight", [("a", "zzz", 1), ("zzz", "a", 1), ("a", "a", 1),
                                           ("a", "b", 0), ("a", "b", -2), ("a", "b", math.nan)])
def test_bad_edges_are_rejected(a: str, b: str, weight: float) -> None:
    graph: Graph[str] = Graph()
    graph.add_vertex("a"); graph.add_vertex("b")
    with pytest.raises(ValueError):
        graph.add_edge(a, b, weight)


def test_duplicate_edge_is_rejected() -> None:
    graph = square()
    with pytest.raises(ValueError):
        graph.add_edge("a", "b", 5)
    with pytest.raises(ValueError):
        graph.add_edge("b", "a", 5)


def test_unknown_things_fail_clearly_or_return_empty() -> None:
    graph = square()
    assert not graph.has_edge("zzz", "a") and graph.neighbors("zzz") == [] and graph.edges_from("zzz") == []
    with pytest.raises(KeyError):
        graph.edge_weight("a", "c")
    with pytest.raises(KeyError):
        graph.set_edge_open("a", "c", False)
    assert graph.is_edge_open("zzz", "a") is False


def test_matches_a_reference_on_random_graphs() -> None:
    rng = GameRandom(3)
    graph: Graph[int] = Graph()
    reference: dict[int, dict[int, float]] = {}
    for vertex in range(30):
        graph.add_vertex(vertex); reference[vertex] = {}
    for _ in range(120):
        a, b = rng.randint(0, 29), rng.randint(0, 29)
        weight = float(rng.randint(1, 9))
        if a == b or b in reference[a]:
            continue
        graph.add_edge(a, b, weight)
        reference[a][b] = reference[b][a] = weight
    for vertex in range(30):
        assert dict(graph.neighbors(vertex)) == reference[vertex]
    assert graph.edge_count == sum(len(v) for v in reference.values()) // 2
