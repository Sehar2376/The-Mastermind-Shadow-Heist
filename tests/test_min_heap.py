"""Tests for our MinHeap, checked against Python's heapq and sorted()."""

import heapq

import pytest

from core.rng import GameRandom
from ds.min_heap import MinHeap


def drain(heap: MinHeap) -> list:
    out = []
    while not heap.is_empty():
        out.append(heap.pop())
    return out


def test_pops_in_priority_order() -> None:
    heap: MinHeap[str] = MinHeap()
    for priority, item in [(5, "e"), (1, "a"), (3, "c"), (2, "b"), (4, "d")]:
        heap.push(priority, item)
    assert [item for _p, item in drain(heap)] == ["a", "b", "c", "d", "e"]


def test_ties_come_out_in_insertion_order() -> None:
    heap: MinHeap[str] = MinHeap()
    for item in "abcde":
        heap.push(1.0, item)
    assert [item for _p, item in drain(heap)] == list("abcde")


def test_items_never_need_to_be_comparable() -> None:
    heap: MinHeap[object] = MinHeap()
    heap.push(1, object()); heap.push(1, object()); heap.push(0, object())
    assert len(drain(heap)) == 3


def test_peek_and_empty_behaviour() -> None:
    heap: MinHeap[int] = MinHeap()
    with pytest.raises(IndexError):
        heap.pop()
    with pytest.raises(IndexError):
        heap.peek()
    heap.push(2, 20); heap.push(1, 10)
    assert heap.peek() == (1, 10) and len(heap) == 2


def test_matches_heapq_on_random_operations() -> None:
    rng = GameRandom(5)
    ours: MinHeap[int] = MinHeap()
    reference: list[tuple[int, int]] = []
    for step in range(3000):
        if reference and rng.chance(0.4):
            priority, _ = ours.pop()
            assert priority == heapq.heappop(reference)[0]
        else:
            priority = rng.randint(0, 50)
            ours.push(priority, step)
            heapq.heappush(reference, (priority, step))
        assert len(ours) == len(reference)


def test_heapify_equals_repeated_push() -> None:
    rng = GameRandom(8)
    pairs = [(rng.randint(0, 100), n) for n in range(500)]
    built = MinHeap.heapify(pairs)
    expected = sorted(pairs, key=lambda pair: (pair[0], pair[1]))
    assert drain(built) == expected


def test_float_priorities() -> None:
    heap: MinHeap[str] = MinHeap()
    heap.push(1.5, "x"); heap.push(1.4142, "y")
    assert heap.pop() == (1.4142, "y")
