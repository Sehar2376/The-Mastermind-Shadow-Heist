"""Seedable random number source.

Never call the global `random` module in game code. Use one GameRandom so that
the same seed always produces the same game, which makes bugs reproducible and
tests reliable.
"""

from __future__ import annotations

import random
from typing import Sequence, TypeVar

T = TypeVar("T")


class GameRandom:
    """Small wrapper around random.Random with the operations the game needs."""

    def __init__(self, seed: int) -> None:
        self._seed = seed
        self._rng = random.Random(seed)

    @property
    def seed(self) -> int:
        """The seed this generator was created with."""
        return self._seed

    def randint(self, low: int, high: int) -> int:
        """Random integer N with low <= N <= high."""
        return self._rng.randint(low, high)

    def uniform(self, low: float, high: float) -> float:
        """Random float between low and high."""
        return self._rng.uniform(low, high)

    def chance(self, probability: float) -> bool:
        """True with the given probability (0.0 never, 1.0 always)."""
        return self._rng.random() < probability

    def choice(self, items: Sequence[T]) -> T:
        """Pick one item. Raises IndexError on an empty sequence."""
        return self._rng.choice(items)
