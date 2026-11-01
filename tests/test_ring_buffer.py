"""Tests for our RingBuffer."""

import pytest

from ds.ring_buffer import RingBuffer


def test_fills_then_overwrites_oldest() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    for value in (1, 2, 3):
        ring.push(value)
    assert ring.is_full() and ring.to_list() == [1, 2, 3]
    ring.push(4)
    assert ring.to_list() == [2, 3, 4] and len(ring) == 3
    ring.push(5); ring.push(6); ring.push(7)
    assert ring.to_list() == [5, 6, 7]


def test_indexing_oldest_and_newest() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    for value in range(1, 6):
        ring.push(value)               # holds 3, 4, 5
    assert (ring[0], ring[2], ring[-1], ring.oldest(), ring.latest()) == (3, 5, 5, 3, 5)


def test_out_of_range_and_empty() -> None:
    ring: RingBuffer[int] = RingBuffer(2)
    with pytest.raises(IndexError):
        ring.latest()
    ring.push(1)
    with pytest.raises(IndexError):
        ring[1]
    with pytest.raises(IndexError):
        ring[-2]


def test_invalid_capacity() -> None:
    with pytest.raises(ValueError):
        RingBuffer(0)


def test_capacity_one_keeps_only_latest() -> None:
    ring: RingBuffer[str] = RingBuffer(1)
    ring.push("a"); ring.push("b")
    assert ring.to_list() == ["b"]


def test_clear_and_reuse() -> None:
    ring: RingBuffer[int] = RingBuffer(2)
    ring.push(1); ring.push(2); ring.push(3)
    ring.clear()
    assert len(ring) == 0 and not ring.is_full()
    ring.push(9)
    assert ring.to_list() == [9]
