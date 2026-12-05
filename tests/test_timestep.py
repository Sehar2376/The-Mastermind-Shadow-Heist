"""Tests for the fixed-timestep accumulator."""

import pytest

from core.errors import ConfigError
from core.timestep import FixedTimestep

DT = 0.1


def make(max_frame: float = 1.0, max_steps: int = 5) -> FixedTimestep:
    return FixedTimestep(DT, max_frame, max_steps)


def test_exact_frame_gives_one_step() -> None:
    assert make().advance(0.1) == 1


def test_short_frames_accumulate() -> None:
    step = make()
    assert step.advance(0.06) == 0
    assert step.advance(0.06) == 1


def test_long_frame_gives_several_steps() -> None:
    assert make().advance(0.35) == 3


def test_negative_frame_time_is_ignored() -> None:
    assert make().advance(-5.0) == 0


def test_frame_time_is_clamped() -> None:
    step = make(max_frame=0.2, max_steps=10)
    assert step.advance(100.0) == 2


def test_spiral_of_death_is_prevented() -> None:
    step = make(max_frame=10.0, max_steps=3)
    assert step.advance(1.0) == 3
    assert step.dropped_updates == 7
    assert step.advance(0.0) == 0  # backlog was discarded


def test_alpha_is_fraction_of_next_step() -> None:
    step = make()
    step.advance(0.05)
    assert step.alpha == pytest.approx(0.5)


@pytest.mark.parametrize("args", [(0, 1, 1), (0.1, 0, 1), (0.1, 1, 0)])
def test_invalid_config_raises(args: tuple[float, float, int]) -> None:
    with pytest.raises(ConfigError):
        FixedTimestep(*args)
