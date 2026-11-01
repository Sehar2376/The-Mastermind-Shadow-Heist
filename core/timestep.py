"""Fixed-timestep accumulator (pure logic, no engine).

Game logic always advances in equal slices of FIXED_DT seconds, no matter how
fast the computer renders. This makes movement, AI and tests predictable.

How it works: each rendered frame adds its real elapsed time to an
"accumulator". We then run as many fixed updates as fit inside it.
"""

from __future__ import annotations

from core.errors import ConfigError
from core.logging_config import get_logger

logger = get_logger("timestep")


class FixedTimestep:
    """Turns variable frame times into a whole number of fixed updates."""

    def __init__(self, dt: float, max_frame_time: float, max_steps: int) -> None:
        if dt <= 0 or max_frame_time <= 0 or max_steps <= 0:
            raise ConfigError("Timestep values must all be greater than zero.")
        self._dt = dt
        self._max_frame_time = max_frame_time
        self._max_steps = max_steps
        self._accumulator = 0.0
        self.dropped_updates = 0  # total updates skipped because we fell behind

    @property
    def alpha(self) -> float:
        """Fraction (0 to 1) of the next update already elapsed.

        Not used yet. Rendering can use it later to smooth movement.
        """
        return self._accumulator / self._dt

    def advance(self, frame_time: float) -> int:
        """Add one frame's elapsed seconds and return how many updates to run.

        Time: O(max_steps) per call, which is a small constant.
        Space: O(1).
        """
        frame_time = min(max(frame_time, 0.0), self._max_frame_time)
        self._accumulator += frame_time

        steps = 0
        while self._accumulator >= self._dt and steps < self._max_steps:
            self._accumulator -= self._dt
            steps += 1

        if self._accumulator >= self._dt:
            skipped = int(self._accumulator // self._dt)
            self.dropped_updates += skipped
            self._accumulator = 0.0
            logger.warning("Running slowly: dropped %d update(s).", skipped)
        return steps
