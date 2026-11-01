"""Plain data describing a mission, as read from a mission file.

These classes only HOLD data. The rules live elsewhere:
    mission_graph.py   the map as a graph, used by the searches
    loader.py          reads and validates mission files
    route_planner.py   suggests routes
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ds.hash_map import HashMap

Position = tuple[float, float, float]  # x, y, z in map units (used by A* and the 3D scene)


@dataclass(frozen=True)
class Location:
    """A named place on the mission map."""

    id: str
    name: str
    description: str = ""
    position: Position | None = None


@dataclass(frozen=True)
class Connection:
    """A path between two locations. `minutes` is the travel time."""

    a: str
    b: str
    minutes: float
    bidirectional: bool = True  # False: you can only go from a to b


@dataclass(frozen=True)
class Mission:
    """Everything the game needs to know about one mission."""

    id: str
    title: str
    briefing: str
    team_size: int  # specialists to choose (the Professor always leads)
    start: str
    goal: str
    checkpoints: tuple[str, ...]  # locations that must be visited
    checkpoint_order: str  # "fixed" (in this order) or "any"
    required_skills: HashMap[str, int]  # skill name -> level the mission calls for
    locations: tuple[Location, ...]
    connections: tuple[Connection, ...]
    source: Path | str = "<memory>"

    def get_location(self, location_id: str) -> Location:
        """Find a location by id. Raises KeyError if unknown. O(V) (maps are small)."""
        for location in self.locations:
            if location.id == location_id:
                return location
        raise KeyError(location_id)

    def name_of(self, location_id: str) -> str:
        """Display name of a location (the id itself if unknown). O(V)."""
        try:
            return self.get_location(location_id).name
        except KeyError:
            return location_id
