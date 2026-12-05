"""Tests for our Stack."""

import pytest

from ds.stack import Stack


def test_push_pop_is_last_in_first_out() -> None:
    stack: Stack[int] = Stack()
    for value in (1, 2, 3):
        stack.push(value)
    assert [stack.pop(), stack.pop(), stack.pop()] == [3, 2, 1]


def test_peek_does_not_remove() -> None:
    stack: Stack[str] = Stack()
    stack.push("a")
    assert stack.peek() == "a" and len(stack) == 1


def test_empty_behaviour() -> None:
    stack: Stack[int] = Stack()
    assert stack.is_empty() and len(stack) == 0
    with pytest.raises(IndexError):
        stack.pop()
    with pytest.raises(IndexError):
        stack.peek()


def test_iterates_top_first_and_clear() -> None:
    stack: Stack[int] = Stack()
    for value in (1, 2, 3):
        stack.push(value)
    assert list(stack) == [3, 2, 1]
    stack.clear()
    assert stack.is_empty() and list(stack) == []


def test_holds_any_type_including_none() -> None:
    stack: Stack[object] = Stack()
    stack.push(None)
    assert stack.pop() is None
