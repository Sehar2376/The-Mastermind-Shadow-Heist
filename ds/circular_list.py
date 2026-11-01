"""Circular singly linked list, built from scratch.

Every node points to the next one, and the last node points back to the first,
so following `next` goes around forever: `current = current.next` always gives
the next item and wraps at the end. Kept from Phase 3; the game does not use it yet.
Planned use: cycling through options (for example the team members in the 3D view).
If it stays unused it will be removed before the final version.

Complexity (n = number of nodes):
    append, insert_after, remove_after, head, len   Time O(1).
    iterate / find                                  Time O(n).
    Space                                           O(n): one node per value.

Note: removing a given node would need its predecessor (O(n) in a singly
linked list), so we offer remove_after(node) instead, which is O(1).

Callers must only pass nodes that belong to this list. That cannot be checked
in O(1), so it is the caller's responsibility.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Generic, TypeVar

T = TypeVar("T")


class Node(Generic[T]):
    """One element of the ring. A single-node ring points to itself."""

    __slots__ = ("value", "next")

    def __init__(self, value: T) -> None:
        self.value = value
        self.next: Node[T] = self


class CircularLinkedList(Generic[T]):
    """A ring of values with an O(1) append and insert."""

    def __init__(self) -> None:
        self._head: Node[T] | None = None
        self._tail: Node[T] | None = None
        self._size = 0

    @property
    def head(self) -> Node[T] | None:
        """The first node, or None if the ring is empty. O(1)."""
        return self._head

    def append(self, value: T) -> Node[T]:
        """Add a value just before the head (the end of the route). O(1)."""
        node = Node(value)
        if self._head is None or self._tail is None:
            self._head = self._tail = node
        else:
            node.next = self._head
            self._tail.next = node
            self._tail = node
        self._size += 1
        return node

    def insert_after(self, node: Node[T], value: T) -> Node[T]:
        """Insert a value right after `node`, for example a detour waypoint. O(1)."""
        new_node = Node(value)
        new_node.next = node.next
        node.next = new_node
        if node is self._tail:
            self._tail = new_node
        self._size += 1
        return new_node

    def remove_after(self, node: Node[T]) -> T:
        """Remove and return the value of the node after `node`. O(1).

        Raises IndexError if the ring has only one node (nothing else to remove).
        """
        if self._size <= 1:
            raise IndexError("remove_after needs a ring with at least two nodes")
        target = node.next
        node.next = target.next
        if target is self._head:
            self._head = target.next
        if target is self._tail:
            self._tail = node
        self._size -= 1
        return target.value

    def nodes(self) -> Iterator[Node[T]]:
        """Yield each node once, starting at the head. O(n)."""
        node = self._head
        for _ in range(self._size):
            if node is None:
                return
            yield node
            node = node.next

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        """Yield each value once, starting at the head. O(n)."""
        for node in self.nodes():
            yield node.value
