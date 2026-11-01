"""Queue (first in, first out), built from scratch on a growable circular array.

Items sit in a fixed-size array. `head` is the index of the oldest item and
new items go at (head + size) wrapped around the end of the array. Because the
indices wrap, neither enqueue nor dequeue ever has to shift items. When the
array is full it is replaced by one twice as large.

Complexity (n = number of items):
    enqueue    Time O(1) amortised. Worst case O(n) on the rare call that
               has to grow the array (doubling makes the average cost O(1)).
    dequeue, peek, is_empty, len   Time O(1) in every case.
    iterate    Time O(n).
    Space      O(n): the array is never more than twice the item count
               (after growth), and it does not shrink.

Used for the breadth-first-search frontier and for the state manager's list of
pending screen changes.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Generic, TypeVar, cast

import settings

T = TypeVar("T")


class Queue(Generic[T]):
    """A first-in, first-out collection."""

    def __init__(self, initial_capacity: int = settings.QUEUE_INITIAL_CAPACITY) -> None:
        if initial_capacity < 1:
            raise ValueError("Queue capacity must be at least 1.")
        self._items: list[T | None] = [None] * initial_capacity
        self._head = 0  # index of the oldest item
        self._size = 0

    def enqueue(self, value: T) -> None:
        """Add a value at the back. O(1) amortised."""
        if self._size == len(self._items):
            self._grow()
        tail = (self._head + self._size) % len(self._items)
        self._items[tail] = value
        self._size += 1

    def dequeue(self) -> T:
        """Remove and return the front value. Raises IndexError if empty. O(1)."""
        if self._size == 0:
            raise IndexError("dequeue from an empty Queue")
        value = cast(T, self._items[self._head])
        self._items[self._head] = None  # let the garbage collector free it
        self._head = (self._head + 1) % len(self._items)
        self._size -= 1
        return value

    def peek(self) -> T:
        """Return the front value without removing it. Raises IndexError if empty. O(1)."""
        if self._size == 0:
            raise IndexError("peek at an empty Queue")
        return cast(T, self._items[self._head])

    def is_empty(self) -> bool:
        """True if there are no items. O(1)."""
        return self._size == 0

    def clear(self) -> None:
        """Remove every item, keeping the current capacity. O(capacity)."""
        self._items = [None] * len(self._items)
        self._head = 0
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        """Yield items from the front to the back. O(n)."""
        capacity = len(self._items)
        for offset in range(self._size):
            yield cast(T, self._items[(self._head + offset) % capacity])

    def _grow(self) -> None:
        """Copy the items, in order, into an array twice as large. O(n)."""
        capacity = len(self._items)
        bigger: list[T | None] = [None] * (capacity * settings.QUEUE_GROWTH_FACTOR)
        for offset in range(self._size):
            bigger[offset] = self._items[(self._head + offset) % capacity]
        self._items = bigger
        self._head = 0
