"""The mission map as a graph, ready for the search algorithms.

Locations are vertices and connections are edges of a ds.Graph. This class
adds what the searches need (is_open, neighbors, heuristic), the 3D positions,
and open/close control for connections that get blocked during a mission.

Internally the graph is directed: a two-way connection is stored as two edges.

The A* heuristic (straight-line distance scaled to minutes):
    Every connection has a travel time and, if positions are known, a length.
    Let r be the smallest (minutes / length) over all connections. Any route's
    total time is at least r times its total length, and a route is never
    shorter than the straight line between its ends, so
        heuristic(a, b) = r * straight_line_distance(a, b)
    never over-estimates. It is therefore safe for A*. Without positions the
    heuristic is 0 and A* behaves exactly like Dijkstra.

Complexity: building is O(V + E). is_open O(1) average, neighbors O(deg),
heuristic O(1), close/open a connection O(deg). Space O(V + E).
"""

from __future__ import annotations

import math

from ds.graph import Graph
from ds.hash_map import HashMap
from mission.models import Mission, Position


class MissionGraph:
    """A mission's locations and connections, as seen by the route searches."""

    def __init__(self, mission: Mission) -> None:
        self.mission = mission
        self._graph: Graph[str] = Graph(directed=True)
        self._positions: HashMap[str, Position] = HashMap()

        for location in mission.locations:
            self._graph.add_vertex(location.id)
            if location.position is not None:
                self._positions.put(location.id, location.position)
        for connection in mission.connections:
            self._graph.add_edge(connection.a, connection.b, connection.minutes)
            if connection.bidirectional:
                self._graph.add_edge(connection.b, connection.a, connection.minutes)

        self._minutes_per_unit = self._smallest_minutes_per_unit()

    # --- What the search algorithms need (SearchGraph) ---------------------------------
    def is_open(self, node: str) -> bool:
        """True if the location exists. O(1) average."""
        return self._graph.has_vertex(node)

    def neighbors(self, node: str) -> list[tuple[str, float]]:
        """Where you can go from a location: (location id, minutes) over OPEN paths. O(deg)."""
        return self._graph.neighbors(node)

    def heuristic(self, a: str, b: str) -> float:
        """Lower bound on the minutes from a to b (see the module docstring). O(1)."""
        if self._minutes_per_unit <= 0 or not self._positions.contains(a) or not self._positions.contains(b):
            return 0.0
        return self._minutes_per_unit * _distance(self._positions.get(a), self._positions.get(b))

    # --- Map information -----------------------------------------------------------------
    def locations(self) -> list[str]:
        """All location ids, in file order. O(V)."""
        return self._graph.vertices()

    def name(self, location_id: str) -> str:
        """Display name of a location. O(V)."""
        return self.mission.name_of(location_id)

    def position(self, location_id: str) -> Position | None:
        """3D position of a location, or None if the mission has no positions. O(1) average."""
        return self._positions.get_or(location_id, None)

    def has_positions(self) -> bool:
        """True if every location has a position (the loader enforces all-or-none)."""
        return len(self._positions) == self._graph.vertex_count

    def connections_from(self, location_id: str) -> list[tuple[str, float, bool]]:
        """(neighbour, minutes, is_open) for every path leaving a location. O(deg)."""
        return [(edge.target, edge.weight, edge.is_open) for edge in self._graph.edges_from(location_id)]

    def minutes_between(self, a: str, b: str) -> float:
        """Travel time of the OPEN path a -> b. Raises KeyError if there is none. O(deg)."""
        if not self._graph.is_edge_open(a, b):
            raise KeyError((a, b))
        return self._graph.edge_weight(a, b)

    def path_minutes(self, path: tuple[str, ...]) -> float:
        """Total travel time along a list of locations. Raises KeyError on a missing or
        closed step. O(length * deg)."""
        return sum(self.minutes_between(a, b) for a, b in zip(path, path[1:]))

    def is_step_open(self, a: str, b: str) -> bool:
        """True if you can walk directly from a to b right now. O(deg)."""
        return self._graph.is_edge_open(a, b)

    # --- Blocking and re-opening paths (events use this in Phase 5) -----------------------
    def close_connection(self, a: str, b: str) -> None:
        """Block the path between a and b (both directions if both exist). O(deg).

        Raises KeyError if no such path exists.
        """
        self._set_connection(a, b, False)

    def open_connection(self, a: str, b: str) -> None:
        """Re-open a blocked path. O(deg). Raises KeyError if no such path exists."""
        self._set_connection(a, b, True)

    def _set_connection(self, a: str, b: str, is_open: bool) -> None:
        found = False
        for first, second in ((a, b), (b, a)):
            if self._graph.has_edge(first, second):
                self._graph.set_edge_open(first, second, is_open)
                found = True
        if not found:
            raise KeyError((a, b))

    # --- Internals -----------------------------------------------------------------------------
    def _smallest_minutes_per_unit(self) -> float:
        """Smallest minutes/length ratio over all connections that have a positive length."""
        smallest = math.inf
        for connection in self.mission.connections:
            first = self._positions.get_or(connection.a, None)
            second = self._positions.get_or(connection.b, None)
            if first is None or second is None:
                return 0.0  # a location without a position: do not trust the heuristic
            length = _distance(first, second)
            if length > 0:
                smallest = min(smallest, connection.minutes / length)
        return 0.0 if smallest is math.inf else smallest


def _distance(a: Position, b: Position) -> float:
    return math.dist(a, b)
