"""A tiny tile-grid graph used ONLY by the tests.

The pathfinding algorithms work on any graph. Phase 3 proved them on tile grids
(random mazes compared against an independent reference), and these tests keep
doing that, so the algorithms stay trustworthy for the mission graph too.
"""

from __future__ import annotations

import settings

Node = tuple[int, int]

_STRAIGHT = ((0, -1), (1, 0), (0, 1), (-1, 0))
_DIAGONAL = ((1, -1), (1, 1), (-1, 1), (-1, -1))
DIAGONAL_COST = 2 ** 0.5


class GridGraph:
    """Walkable '.' tiles and blocked '#' tiles, with optional diagonals and tile weights."""

    def __init__(self, rows: list[str], allow_diagonal: bool = True) -> None:
        self.rows = rows
        self.height = len(rows)
        self.width = len(rows[0]) if rows else 0
        self.allow_diagonal = allow_diagonal
        self._weights: dict[Node, float] = {}

    @classmethod
    def from_rows(cls, rows: list[str], allow_diagonal: bool = True) -> GridGraph:
        return cls(rows, allow_diagonal)

    def nodes(self) -> list[Node]:
        return [(c, r) for r in range(self.height) for c in range(self.width) if self.is_open((c, r))]

    def is_open(self, node: Node) -> bool:
        col, row = node
        return 0 <= col < self.width and 0 <= row < self.height and self.rows[row][col] != "#"

    def weight(self, node: Node) -> float:
        return self._weights.get(node, 1.0)

    def set_weight(self, node: Node, weight: float) -> None:
        if weight < 1.0:
            raise ValueError("weights below 1 break the heuristic")
        self._weights[node] = weight

    def neighbors(self, node: Node) -> list[tuple[Node, float]]:
        col, row = node
        result: list[tuple[Node, float]] = []
        for dc, dr in _STRAIGHT:
            target = (col + dc, row + dr)
            if self.is_open(target):
                result.append((target, 1.0 * self.weight(target)))
        if self.allow_diagonal:
            for dc, dr in _DIAGONAL:
                target = (col + dc, row + dr)
                if self.is_open(target) and self.is_open((col + dc, row)) and self.is_open((col, row + dr)):
                    result.append((target, DIAGONAL_COST * self.weight(target)))
        return result

    def heuristic(self, a: Node, b: Node) -> float:
        dc, dr = abs(a[0] - b[0]), abs(a[1] - b[1])
        if not self.allow_diagonal:
            return float(dc + dr)
        return (dc + dr) - (2 - DIAGONAL_COST) * min(dc, dr)
