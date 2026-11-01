"""Graph (vertices joined by weighted edges), built from scratch.

The mission map is a graph: locations are VERTICES and the paths between them
are EDGES. Each edge has a weight (for us: minutes of travel) and an open flag,
so a path can be closed during a mission ("the corridor is blocked") and
re-opened later without rebuilding the graph.

Representation: an ADJACENCY LIST. A hash map (our own ds.HashMap) maps each
vertex to the list of edges leaving it, so listing a vertex's neighbours only
costs the number of its neighbours. A separate list remembers the order the
vertices were added, which keeps every search and every printout repeatable.

Directed or undirected: an undirected graph stores each connection as two
edges (a to b and b to a). A directed graph stores only the one you add.

Complexity (V = vertices, E = edges, deg = edges leaving one vertex):
    add_vertex, has_vertex          Time O(1) average
    add_edge, remove_edge, has_edge,
    edge_weight, set_edge_open      Time O(deg) (the list of one vertex is scanned)
    neighbors, edges_from           Time O(deg)
    vertices                        Time O(V)
    Space                           O(V + E)
    (An adjacency MATRIX would need O(V^2) space and is wasteful for sparse maps.)
"""

from __future__ import annotations

from collections.abc import Hashable
from typing import Generic, TypeVar

from ds.hash_map import HashMap

V = TypeVar("V", bound=Hashable)


class Edge(Generic[V]):
    """One directed edge: where it goes, what it costs, and whether it is open."""

    __slots__ = ("target", "weight", "is_open")

    def __init__(self, target: V, weight: float, is_open: bool = True) -> None:
        self.target = target
        self.weight = weight
        self.is_open = is_open

    def __repr__(self) -> str:
        state = "open" if self.is_open else "closed"
        return f"Edge(to={self.target!r}, weight={self.weight}, {state})"


class Graph(Generic[V]):
    """A weighted graph with openable and closable edges."""

    def __init__(self, directed: bool = False) -> None:
        self.directed = directed
        self._edges: HashMap[V, list[Edge[V]]] = HashMap()
        self._order: list[V] = []  # vertices in the order they were added
        self._edge_count = 0  # connections: an undirected edge counts once

    # --- Vertices ---------------------------------------------------------------------
    def add_vertex(self, vertex: V) -> None:
        """Add a vertex. Adding one that exists is harmless. O(1) average."""
        if not self._edges.contains(vertex):
            self._edges.put(vertex, [])
            self._order.append(vertex)

    def has_vertex(self, vertex: V) -> bool:
        """True if the vertex exists. O(1) average."""
        return self._edges.contains(vertex)

    def vertices(self) -> list[V]:
        """All vertices in the order they were added. O(V)."""
        return list(self._order)

    @property
    def vertex_count(self) -> int:
        """Number of vertices."""
        return len(self._order)

    @property
    def edge_count(self) -> int:
        """Number of connections (an undirected connection counts once)."""
        return self._edge_count

    # --- Edges -------------------------------------------------------------------------
    def add_edge(self, a: V, b: V, weight: float = 1.0) -> None:
        """Connect a to b (and b to a if undirected). O(deg).

        Raises ValueError for a missing vertex, a self-loop, a weight that is not
        positive, or a connection that already exists.
        """
        self._require_vertex(a)
        self._require_vertex(b)
        if a == b:
            raise ValueError(f"A vertex cannot connect to itself: {a!r}.")
        if not weight > 0:
            raise ValueError(f"Edge weight must be positive, got {weight}.")
        if self._find_edge(a, b) is not None:
            raise ValueError(f"Edge {a!r} -> {b!r} already exists.")
        self._edges.get(a).append(Edge(b, weight))
        if not self.directed:
            if self._find_edge(b, a) is not None:
                raise ValueError(f"Edge {b!r} -> {a!r} already exists.")
            self._edges.get(b).append(Edge(a, weight))
        self._edge_count += 1

    def has_edge(self, a: V, b: V) -> bool:
        """True if an edge a -> b exists (open or closed). O(deg)."""
        return self.has_vertex(a) and self._find_edge(a, b) is not None

    def edge_weight(self, a: V, b: V) -> float:
        """Weight of edge a -> b. Raises KeyError if there is no such edge. O(deg)."""
        edge = self._find_edge(a, b)
        if edge is None:
            raise KeyError((a, b))
        return edge.weight

    def is_edge_open(self, a: V, b: V) -> bool:
        """True if edge a -> b exists and is open. O(deg)."""
        edge = self._find_edge(a, b) if self.has_vertex(a) else None
        return edge is not None and edge.is_open

    def set_edge_open(self, a: V, b: V, is_open: bool) -> None:
        """Open or close a connection (both directions if undirected). O(deg).

        Raises KeyError if the edge does not exist.
        """
        forward = self._find_edge(a, b) if self.has_vertex(a) else None
        if forward is None:
            raise KeyError((a, b))
        forward.is_open = is_open
        if not self.directed:
            backward = self._find_edge(b, a)
            if backward is not None:
                backward.is_open = is_open

    def remove_edge(self, a: V, b: V) -> None:
        """Delete a connection (both directions if undirected). O(deg).

        Raises KeyError if the edge does not exist.
        """
        if not self.has_edge(a, b):
            raise KeyError((a, b))
        self._remove_one(a, b)
        if not self.directed and self.has_edge(b, a):
            self._remove_one(b, a)
        self._edge_count -= 1

    def neighbors(self, vertex: V) -> list[tuple[V, float]]:
        """Where you can go from a vertex: (neighbour, weight) for OPEN edges, in the
        order the edges were added. Unknown vertex gives an empty list. O(deg)."""
        if not self.has_vertex(vertex):
            return []
        return [(edge.target, edge.weight) for edge in self._edges.get(vertex) if edge.is_open]

    def edges_from(self, vertex: V) -> list[Edge[V]]:
        """Every edge leaving a vertex, open or closed (for drawing the map). O(deg)."""
        if not self.has_vertex(vertex):
            return []
        return list(self._edges.get(vertex))

    def degree(self, vertex: V) -> int:
        """How many edges leave a vertex (open or closed). O(deg)."""
        return len(self._edges.get(vertex)) if self.has_vertex(vertex) else 0

    # --- Internals --------------------------------------------------------------------------
    def _require_vertex(self, vertex: V) -> None:
        if not self.has_vertex(vertex):
            raise ValueError(f"Unknown vertex {vertex!r}. Add it with add_vertex first.")

    def _find_edge(self, a: V, b: V) -> Edge[V] | None:
        for edge in self._edges.get(a):
            if edge.target == b:
                return edge
        return None

    def _remove_one(self, a: V, b: V) -> None:
        edges = self._edges.get(a)
        for index, edge in enumerate(edges):
            if edge.target == b:
                del edges[index]
                return
