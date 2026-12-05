"""GridWorld: the tile map, line of sight, and the two graph views the searches use.

Tile characters in a layout:  '#' wall   '.' floor   'D' closed door (blocks movement and sight until opened)
                              'S' start  'X' exit    'T' terminal (floor with a puzzle)   ' ' empty (counts as wall)
Tile (i, j) covers the world square [i, i+1) x [j, j+1); its centre is (i + 0.5, j + 0.5). Row 0 is the TOP row.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

Tile = tuple[int, int]
_DIAGONAL = math.sqrt(2.0)
_ORTHOGONAL = ((1, 0), (-1, 0), (0, 1), (0, -1))
_DIAGONALS = ((1, 1), (1, -1), (-1, 1), (-1, -1))


class GridWorld:
    """A rectangular tile map."""

    def __init__(self, rows: Sequence[str]) -> None:
        if not rows or not all(len(r) == len(rows[0]) for r in rows) or not rows[0]:
            raise ValueError("a layout needs at least one row, and every row must have the same length")
        bad = {ch for row in rows for ch in row} - set("#.DSXT ")
        if bad:
            raise ValueError(f"unknown tile characters in the layout: {sorted(bad)}")
        self.rows = tuple(rows)
        self.width = len(rows[0])
        self.height = len(rows)
        self._open_doors: set[Tile] = set()

    # ----- queries ---------------------------------------------------------------------------------------
    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def tile_at(self, x: int, y: int) -> str:
        """The tile character, or '#' outside the map (so nothing can ever leave it)."""
        return self.rows[y][x] if self.in_bounds(x, y) else "#"

    def solid(self, x: int, y: int) -> bool:
        """True if a body cannot stand on this tile: a wall, empty space, a closed door, or off the map."""
        ch = self.tile_at(x, y)
        return ch in "# " or (ch == "D" and (x, y) not in self._open_doors)

    def walkable(self, x: int, y: int) -> bool:
        return not self.solid(x, y)

    def blocks_sight(self, x: int, y: int) -> bool:
        return self.solid(x, y)

    def open_door(self, x: int, y: int) -> bool:
        """Open the door at (x, y). False if there is no closed door there."""
        if self.tile_at(x, y) == "D" and (x, y) not in self._open_doors:
            self._open_doors.add((x, y))
            return True
        return False

    def close_door(self, x: int, y: int) -> bool:
        """Close an open door at (x, y). False if there is no open door there."""
        if (x, y) in self._open_doors:
            self._open_doors.discard((x, y))
            return True
        return False

    def is_door(self, x: int, y: int) -> bool:
        return self.tile_at(x, y) == "D"

    def door_open(self, x: int, y: int) -> bool:
        return (x, y) in self._open_doors

    def passable(self, x: int, y: int) -> bool:
        """For route planning: walkable now, or a door (doors open by themselves when a body comes up to them)."""
        return self.walkable(x, y) or self.tile_at(x, y) == "D"

    def find(self, char: str) -> list[Tile]:
        return [(x, y) for y, row in enumerate(self.rows) for x, ch in enumerate(row) if ch == char]

    @staticmethod
    def tile_of(x: float, y: float) -> Tile:
        return (math.floor(x), math.floor(y))

    @staticmethod
    def center_of(tile: Tile) -> tuple[float, float]:
        return (tile[0] + 0.5, tile[1] + 0.5)

    def line_of_sight(self, a: Tile, b: Tile) -> bool:
        """True if no wall or closed door lies on the straight line of tiles between a and b (Bresenham). O(length)."""
        return not any(self.blocks_sight(x, y) for x, y in line_tiles(a, b)[1:-1])


def line_tiles(a: Tile, b: Tile) -> list[Tile]:
    """The tiles on the straight line from a to b, both included (Bresenham's line algorithm)."""
    (x0, y0), (x1, y1) = a, b
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    step_x, step_y = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    error, out = dx + dy, []
    while True:
        out.append((x0, y0))
        if (x0, y0) == (x1, y1):
            return out
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x0 += step_x
        if doubled <= dx:
            error += dx
            y0 += step_y


class GridGraph:
    """The grid as a SearchGraph for A*, BFS and Dijkstra: 8 directions, no cutting corners, octile heuristic."""

    def __init__(self, world: GridWorld) -> None:
        self._world = world

    def is_open(self, node: Tile) -> bool:
        return self._world.passable(*node)

    def neighbors(self, node: Tile) -> list[tuple[Tile, float]]:
        """Doors count as open for planning (automatic doors open for whoever walks up to them); never diagonal."""
        x, y = node
        world, out = self._world, []
        ok = world.passable
        for dx, dy in _ORTHOGONAL:
            if ok(x + dx, y + dy):
                out.append(((x + dx, y + dy), 1.0))
        for dx, dy in _DIAGONALS:  # a diagonal step needs both side tiles free, so bodies never clip a corner
            if world.walkable(x + dx, y + dy) and world.walkable(x + dx, y) and world.walkable(x, y + dy):
                out.append(((x + dx, y + dy), _DIAGONAL))
        return out

    def heuristic(self, a: Tile, b: Tile) -> float:
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        return (dx + dy) + (_DIAGONAL - 2.0) * min(dx, dy)  # octile distance: never over-estimates


class SoundGraph:
    """How sound travels: 4 directions, around corners, never through a wall. A closed door muffles it (cost 3)."""

    def __init__(self, world: GridWorld) -> None:
        self._world = world

    def is_open(self, node: Tile) -> bool:
        return self._world.tile_at(*node) not in "# "

    def neighbors(self, node: Tile) -> list[tuple[Tile, float]]:
        x, y, out = node[0], node[1], []
        for dx, dy in _ORTHOGONAL:
            nxt = (x + dx, y + dy)
            if self.is_open(nxt):
                muffled = self._world.tile_at(*nxt) == "D" and nxt not in self._world._open_doors
                out.append((nxt, 3.0 if muffled else 1.0))
        return out

    def heuristic(self, a: Tile, b: Tile) -> float:
        return 0.0
