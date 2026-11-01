"""Min-heap priority queue, built from scratch on an array (binary heap).

The heap is a complete binary tree stored in a list. For the item at index i:
    parent         is at (i - 1) // 2
    left child     is at 2 * i + 1
    right child    is at 2 * i + 2
Rule: every parent has priority <= its children, so the smallest priority is
always at index 0.

Ties (equal priority) are broken by insertion order, so results are
predictable and items themselves never need to be comparable.

There is no decrease-key operation. Pathfinding instead pushes a second entry
with the better priority and ignores the stale one when it pops ("lazy
deletion"). That keeps this class small and is fast enough on our small maps.

Complexity (n = number of items):
    push                  Time O(log n) worst case, O(1) on average for random input.
    pop                   Time O(log n) in best, average and worst case.
    peek, is_empty, len   Time O(1).
    heapify (n pairs)     Time O(n), much better than n pushes at O(n log n).
    Space                 O(n).

Used for the A* open list and Dijkstra's frontier now, and for the unexpected-event
priority queue in Phase 5 (the most urgent event comes out first).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Generic, TypeVar

T = TypeVar("T")

_Entry = tuple[float, int, T]  # (priority, insertion number, item)


class MinHeap(Generic[T]):
    """Always gives back the item with the smallest priority first."""

    def __init__(self) -> None:
        self._entries: list[_Entry[T]] = []
        self._counter = 0  # insertion number: breaks ties and avoids comparing items

    @classmethod
    def heapify(cls, pairs: Iterable[tuple[float, T]]) -> MinHeap[T]:
        """Build a heap from (priority, item) pairs in O(n).

        Copy everything in, then fix the tree from the last parent upward.
        """
        heap: MinHeap[T] = cls()
        for priority, item in pairs:
            heap._entries.append((priority, heap._counter, item))
            heap._counter += 1
        for index in range(len(heap._entries) // 2 - 1, -1, -1):
            heap._sift_down(index)
        return heap

    def push(self, priority: float, item: T) -> None:
        """Add an item with a priority (smaller means sooner). O(log n)."""
        self._entries.append((priority, self._counter, item))
        self._counter += 1
        self._sift_up(len(self._entries) - 1)

    def pop(self) -> tuple[float, T]:
        """Remove and return (priority, item) with the smallest priority. O(log n).

        Raises IndexError if the heap is empty.
        """
        if not self._entries:
            raise IndexError("pop from an empty MinHeap")
        top = self._entries[0]
        last = self._entries.pop()
        if self._entries:
            self._entries[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def peek(self) -> tuple[float, T]:
        """Return (priority, item) with the smallest priority, without removing. O(1)."""
        if not self._entries:
            raise IndexError("peek at an empty MinHeap")
        return self._entries[0][0], self._entries[0][2]

    def is_empty(self) -> bool:
        """True if there are no items. O(1)."""
        return not self._entries

    def clear(self) -> None:
        """Remove every item. O(1)."""
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)

    # --- Internals -------------------------------------------------------------
    def _before(self, i: int, j: int) -> bool:
        """True if entry i should come out before entry j."""
        a, b = self._entries[i], self._entries[j]
        return (a[0], a[1]) < (b[0], b[1])

    def _swap(self, i: int, j: int) -> None:
        self._entries[i], self._entries[j] = self._entries[j], self._entries[i]

    def _sift_up(self, index: int) -> None:
        """Move an entry up while it beats its parent. O(log n)."""
        while index > 0:
            parent = (index - 1) // 2
            if not self._before(index, parent):
                break
            self._swap(index, parent)
            index = parent

    def _sift_down(self, index: int) -> None:
        """Move an entry down while a child beats it. O(log n)."""
        size = len(self._entries)
        while True:
            smallest = index
            for child in (2 * index + 1, 2 * index + 2):
                if child < size and self._before(child, smallest):
                    smallest = child
            if smallest == index:
                return
            self._swap(index, smallest)
            index = smallest
