"""Ring buffer (circular queue of FIXED size) built from scratch.

When the buffer is full, pushing a new value overwrites the OLDEST one, so
memory never grows. Index 0 is always the oldest value still stored.

Complexity (k = capacity, n = number of stored items, n <= k):
    push, index lookup, latest, oldest, len   Time O(1) in every case.
    iterate / to_list                         Time O(n).
    Space                                     O(k), fixed for the buffer's life.

Kept from Phase 3. The game does not use it yet. Planned use (Phase 5/6): a bounded
history, for example the last few decisions shown to the player or a limit on undo
steps. If it stays unused it will be removed before the final version.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Generic, TypeVar, cast

T = TypeVar("T")


class RingBuffer(Generic[T]):
    """Remembers only the most recent `capacity` values."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("RingBuffer capacity must be at least 1.")
        self._items: list[T | None] = [None] * capacity
        self._start = 0  # index of the oldest value
        self._size = 0

    @property
    def capacity(self) -> int:
        """Maximum number of values stored."""
        return len(self._items)

    def is_full(self) -> bool:
        """True once capacity values are stored. O(1)."""
        return self._size == len(self._items)

    def push(self, value: T) -> None:
        """Store a value, overwriting the oldest one if the buffer is full. O(1)."""
        capacity = len(self._items)
        if self._size < capacity:
            self._items[(self._start + self._size) % capacity] = value
            self._size += 1
        else:
            self._items[self._start] = value
            self._start = (self._start + 1) % capacity

    def oldest(self) -> T:
        """The oldest stored value. Raises IndexError if empty. O(1)."""
        return self[0]

    def latest(self) -> T:
        """The newest stored value. Raises IndexError if empty. O(1)."""
        return self[-1]

    def clear(self) -> None:
        """Forget everything. O(capacity)."""
        self._items = [None] * len(self._items)
        self._start = 0
        self._size = 0

    def to_list(self) -> list[T]:
        """The stored values, oldest first. O(n)."""
        return list(self)

    def __len__(self) -> int:
        return self._size

    def __getitem__(self, index: int) -> T:
        """0 is the oldest value, -1 the newest. Raises IndexError if out of range. O(1)."""
        if index < 0:
            index += self._size
        if not 0 <= index < self._size:
            raise IndexError("RingBuffer index out of range")
        return cast(T, self._items[(self._start + index) % len(self._items)])

    def __iter__(self) -> Iterator[T]:
        """Yield values from oldest to newest. O(n)."""
        for index in range(self._size):
            yield self[index]
