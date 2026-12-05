"""Tests for our Queue, including growth and wrap-around."""

from collections import deque

import pytest

from core.rng import GameRandom
from ds.queue import Queue


def test_first_in_first_out() -> None:
    queue: Queue[int] = Queue()
    for value in (1, 2, 3):
        queue.enqueue(value)
    assert [queue.dequeue(), queue.dequeue(), queue.dequeue()] == [1, 2, 3]


def test_empty_behaviour() -> None:
    queue: Queue[int] = Queue()
    assert queue.is_empty()
    with pytest.raises(IndexError):
        queue.dequeue()
    with pytest.raises(IndexError):
        queue.peek()


def test_invalid_capacity() -> None:
    with pytest.raises(ValueError):
        Queue(0)


def test_grows_past_initial_capacity_keeping_order() -> None:
    queue: Queue[int] = Queue(initial_capacity=2)
    for value in range(100):
        queue.enqueue(value)
    assert len(queue) == 100 and list(queue) == list(range(100))


def test_wraps_around_then_grows_correctly() -> None:
    queue: Queue[int] = Queue(initial_capacity=4)
    for value in range(4):
        queue.enqueue(value)
    queue.dequeue(); queue.dequeue()          # head moves forward
    queue.enqueue(4); queue.enqueue(5)        # tail wraps to the start of the array
    queue.enqueue(6)                          # full: grows while wrapped
    assert list(queue) == [2, 3, 4, 5, 6]


def test_matches_reference_deque_on_random_operations() -> None:
    rng = GameRandom(99)
    ours: Queue[int] = Queue(initial_capacity=3)
    reference: deque[int] = deque()
    for step in range(2000):
        if reference and rng.chance(0.45):
            assert ours.dequeue() == reference.popleft()
        else:
            ours.enqueue(step)
            reference.append(step)
        assert len(ours) == len(reference)
    assert list(ours) == list(reference)


def test_clear() -> None:
    queue: Queue[int] = Queue()
    queue.enqueue(1)
    queue.clear()
    assert queue.is_empty()
    queue.enqueue(2)
    assert queue.dequeue() == 2
