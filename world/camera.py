"""The viewport: which part of a big map is on screen. It follows the player and never shows past the map edge."""

from __future__ import annotations

from world.grid import GridWorld


class Camera:
    def __init__(self, view_width: int, view_height: int) -> None:
        if view_width < 1 or view_height < 1:
            raise ValueError("the view must be at least one tile")
        self.view_width, self.view_height = view_width, view_height
        self.left = self.top = 0

    def follow(self, world: GridWorld, x: float, y: float) -> tuple[int, int]:
        """Centre the view on (x, y), kept inside the map (a map smaller than the view starts at 0). Returns (left, top)."""
        self.left = max(0, min(int(x) - self.view_width // 2, world.width - self.view_width))
        self.top = max(0, min(int(y) - self.view_height // 2, world.height - self.view_height))
        return self.left, self.top

    def contains(self, tile: tuple[int, int]) -> bool:
        return self.left <= tile[0] < self.left + self.view_width and self.top <= tile[1] < self.top + self.view_height
