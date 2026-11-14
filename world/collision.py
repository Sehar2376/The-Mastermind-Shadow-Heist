"""Moving a round body through the tile map without entering a wall, tunnelling, or sticking in corners.

The body is treated as a square of half-size `radius`. A move is cut into small sub-steps (never longer than
`max_substep`, which is less than a tile), and each sub-step moves X and Y separately. Moving one axis at a time
means a body that hits a wall slides along it, and corners never trap it. Nothing outside the map is walkable.
"""

from __future__ import annotations

import math

import settings
from world.grid import GridWorld


def blocked(world: GridWorld, x: float, y: float, radius: float) -> bool:
    """True if a body centred at (x, y) overlaps a solid tile. Checks the four corners of its square. O(1)."""
    for cx in (x - radius, x + radius):
        for cy in (y - radius, y + radius):
            if world.solid(math.floor(cx), math.floor(cy)):
                return True
    return False


def move(world: GridWorld, x: float, y: float, dx: float, dy: float, radius: float,
         max_substep: float = settings.FIELD_MAX_SUBSTEP) -> tuple[float, float, bool, bool]:
    """Move by (dx, dy). Returns the new x, y and whether the X move and the Y move were blocked. O(distance / substep)."""
    longest = max(abs(dx), abs(dy))
    steps = max(1, math.ceil(longest / max_substep)) if longest > 0 else 0
    hit_x = hit_y = False
    for _ in range(steps):
        sx, sy = dx / steps, dy / steps
        if sx and not blocked(world, x + sx, y, radius):
            x += sx
        elif sx:
            hit_x = True
        if sy and not blocked(world, x, y + sy, radius):
            y += sy
        elif sy:
            hit_y = True
    return x, y, hit_x, hit_y
