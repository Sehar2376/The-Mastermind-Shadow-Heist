"""Plain data describing a mission, as read from a mission file.

These classes only HOLD data. The rules live elsewhere:
    mission_graph.py   the map as a graph, used by the searches
    loader.py          reads and validates mission files
    route_planner.py   suggests routes
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import settings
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
    difficulty: str = settings.MISSION_DEFAULT_DIFFICULTY  # "Easy", "Medium", "Hard" (or "Normal" if unset)
    on_arrive: tuple[tuple[str, tuple[str, ...]], ...] = ()  # story lines told the FIRST time a room is entered
    before: tuple[tuple[str, str], ...] = ()  # order rules (first, second) for an any-order mission, from the puzzle clues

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

    def objective_text(self) -> str:
        """The main objective in one plain sentence, built from the mission data."""
        goal = self.name_of(self.goal)
        if not self.checkpoints:
            return f"Travel from {self.name_of(self.start)} to {goal}."
        names = [self.name_of(c) for c in self.checkpoints]
        listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        if len(names) == 1:
            how = ""
        elif self.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED:
            how = " in that order"
        elif self.before:
            how = " (follow the clue rules)"
        else:
            how = " in any order"
        return f"Visit {listed}{how}, then reach {goal}."

    def arrival_lines(self, location_id: str) -> tuple[str, ...]:
        """The story lines (a found note, a radio call) for entering this room, or () if there are none."""
        for room, lines in self.on_arrive:
            if room == location_id:
                return lines
        return ()
