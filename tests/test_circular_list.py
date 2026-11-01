"""Tests for our CircularLinkedList."""

import pytest

from ds.circular_list import CircularLinkedList


def make(*values: str) -> CircularLinkedList[str]:
    ring: CircularLinkedList[str] = CircularLinkedList()
    for value in values:
        ring.append(value)
    return ring


def test_empty_list() -> None:
    ring: CircularLinkedList[str] = CircularLinkedList()
    assert ring.head is None and len(ring) == 0 and list(ring) == []


def test_single_node_points_to_itself() -> None:
    ring = make("A")
    assert ring.head.next is ring.head


def test_append_keeps_order_and_wraps() -> None:
    ring = make("A", "B", "C")
    assert list(ring) == ["A", "B", "C"]
    node = ring.head
    visited = []
    for _ in range(7):                 # walk past the end: it must wrap around
        visited.append(node.value)
        node = node.next
    assert visited == ["A", "B", "C", "A", "B", "C", "A"]


def test_insert_after_middle_and_tail() -> None:
    ring = make("A", "B", "C")
    ring.insert_after(ring.head, "X")              # after A
    assert list(ring) == ["A", "X", "B", "C"]
    tail = list(ring.nodes())[-1]
    ring.insert_after(tail, "Z")                   # after the tail: new tail
    assert list(ring) == ["A", "X", "B", "C", "Z"]
    ring.append("W")                               # append must follow the NEW tail
    assert list(ring) == ["A", "X", "B", "C", "Z", "W"]
    assert len(ring) == 6


def test_remove_after_cases() -> None:
    ring = make("A", "B", "C", "D")
    nodes = list(ring.nodes())
    assert ring.remove_after(nodes[0]) == "B"                # middle
    assert list(ring) == ["A", "C", "D"]
    assert ring.remove_after(nodes[3]) == "A"                # removes the head
    assert list(ring) == ["C", "D"] and ring.head.value == "C"
    assert ring.remove_after(nodes[2]) == "D"                # removes the tail (nodes[2] is C)
    assert list(ring) == ["C"]
    ring.append("E")                                         # tail must be valid after removal
    assert list(ring) == ["C", "E"]


def test_remove_after_needs_two_nodes() -> None:
    ring = make("A")
    with pytest.raises(IndexError):
        ring.remove_after(ring.head)
