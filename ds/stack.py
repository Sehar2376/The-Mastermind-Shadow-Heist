"""Stack (last in, first out), built from scratch with a singly linked list.

Each element lives in a small node that points to the node below it. The
"top" pointer always names the newest node.

Complexity (n = number of items):
    push, pop, peek, is_empty, len   Time O(1) in best, average AND worst case
                                     (a linked list never needs to resize).
    iterate / search                 Time O(n).
    Space                            O(n): one node per item.

Used for the game-state stack and for the explicit stack inside iterative
depth-first search. Phase 5 uses it again for undo (the last action is undone first).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Generic, TypeVar

T = TypeVar("T")


class _Node(Generic[T]):
    """One stack element and the link to the element below it."""

    __slots__ = ("value", "below")

    def __init__(self, value: T, below: _Node[T] | None) -> None:
        self.value = value
        self.below = below


class Stack(Generic[T]):
    """A last-in, first-out collection."""

    def __init__(self) -> None:
        self._top: _Node[T] | None = None
        self._size = 0

    def push(self, value: T) -> None:
        """Put a value on top. O(1)."""
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self) -> T:
        """Remove and return the top value. Raises IndexError if empty. O(1)."""
        if self._top is None:
            raise IndexError("pop from an empty Stack")
        node = self._top
        self._top = node.below
        self._size -= 1
        return node.value

    def peek(self) -> T:
        """Return the top value without removing it. Raises IndexError if empty. O(1)."""
        if self._top is None:
            raise IndexError("peek at an empty Stack")
        return self._top.value

    def is_empty(self) -> bool:
        """True if there are no items. O(1)."""
        return self._top is None

    def clear(self) -> None:
        """Remove every item. O(1) (the garbage collector frees the nodes)."""
        self._top = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        """Yield items from the TOP down to the bottom. O(n)."""
        node = self._top
        while node is not None:
            yield node.value
            node = node.below
