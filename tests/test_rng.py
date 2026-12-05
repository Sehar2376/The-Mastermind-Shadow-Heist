"""Tests for the seedable random source."""

from core.rng import GameRandom


def test_same_seed_same_sequence() -> None:
    a, b = GameRandom(7), GameRandom(7)
    assert [a.randint(0, 1000) for _ in range(20)] == [b.randint(0, 1000) for _ in range(20)]


def test_different_seed_differs() -> None:
    a, b = GameRandom(1), GameRandom(2)
    assert [a.randint(0, 10**6) for _ in range(5)] != [b.randint(0, 10**6) for _ in range(5)]


def test_chance_extremes() -> None:
    rng = GameRandom(3)
    assert not any(rng.chance(0.0) for _ in range(50))
    assert all(rng.chance(1.0) for _ in range(50))
