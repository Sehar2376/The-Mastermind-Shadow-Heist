"""Phase 4: every one of the 31 campaign puzzles has a graphical interface that builds its existing answer format.

The interface only builds text; the puzzle checks it exactly as a typed answer. These tests prove that pressing the
controls for the known solution builds exactly `solution()`, that it solves the puzzle, and that a wrong panel answer
costs one attempt like a wrong typed answer.
"""

from __future__ import annotations

import pytest

from story.campaign import load_campaign
from story.rules import puzzle_book
from ui import puzzle_ui


def _campaign_puzzles():
    book = puzzle_book()
    out = []
    for mission in load_campaign().missions:
        for level in mission.levels:
            board = book.board(level.code)
            for room in board.rooms:
                slot = board.slot(room)
                if slot.puzzle is not None:
                    out.append((level.code, room, slot.puzzle))
    return out


PUZZLES = _campaign_puzzles()


def test_there_are_31_puzzles_23_dedicated_panels_and_8_password_terminals():
    kinds = [p.kind for _, _, p in PUZZLES]
    assert len(kinds) == 31
    assert kinds.count("password") == 8
    assert len(kinds) - kinds.count("password") == 23
    assert all(puzzle_ui.interface_for(p) is not None for _, _, p in PUZZLES)


@pytest.mark.parametrize("code,room,puzzle", PUZZLES, ids=[p.puzzle_id for _, _, p in PUZZLES])
def test_the_panel_builds_the_existing_solution_and_solves_it(code, room, puzzle):
    puzzle = puzzle_book().board(code).slot(room).puzzle  # a fresh copy
    model = puzzle_ui.interface_for(puzzle)
    for action in model.plan(puzzle.solution()):
        model.press(*action)
    assert model.answer() == puzzle.solution()
    before = puzzle.attempts_left
    result = puzzle.submit(model.answer())
    assert result.correct, (puzzle.puzzle_id, model.answer(), result.message)
    assert result.counted and puzzle.attempts_left in (before, before - 1)


@pytest.mark.parametrize("code,room,puzzle", PUZZLES, ids=[p.puzzle_id for _, _, p in PUZZLES])
def test_a_wrong_panel_answer_costs_exactly_one_attempt(code, room, puzzle):
    puzzle = puzzle_book().board(code).slot(room).puzzle  # a fresh copy
    model = puzzle_ui.interface_for(puzzle)
    for action in model.plan(puzzle.solution()):
        model.press(*action)
    wrong = _wrong(model, puzzle)
    before = puzzle.attempts_left
    result = puzzle.submit(wrong)
    assert not result.correct
    assert puzzle.attempts_left == before - 1, (puzzle.puzzle_id, wrong, result)


def _wrong(model, puzzle) -> str:
    """Change one control so the answer is well-formed but wrong."""
    kind = model.kind
    if kind == "keypad":
        model.press("back")
        last = puzzle.solution()[-1]
        model.press("add", "1" if last != "1" else "2")
    elif kind == "password":
        model.press("type", puzzle.solution()[:-1] + ("x" if puzzle.solution()[-1] != "x" else "y"))
    elif kind in ("symbols",):
        model.press("back")
        last = puzzle.solution().split()[-1]
        model.press("add", next(o for o in model.options if o != last))
    elif kind == "ordering":
        model.press("clear")
        items = puzzle.solution().split()
        for item in items[1:] + items[:1]:
            model.press("add", item)
    elif kind == "wires":
        wires = model.wires
        a, b = model.links[wires[0]], model.links[wires[1]]
        model.press("pick", wires[0]); model.press("plug", b)
        model.press("pick", wires[1]); model.press("plug", a)
    elif kind == "chemicals":
        name = next(iter(puzzle.solution().split())).partition("=")[0]
        model.press("more", name) if model.amounts[name] < 9 else model.press("less", name)
    elif kind == "gears":
        model.press("turn", 0)
    elif kind == "cipher":
        model.press("turn", 1)
        model.press("use")
    answer = model.answer()
    assert answer != puzzle.solution()
    return answer


def test_wires_panel_keeps_one_wire_per_terminal():
    puzzle = next(p for _, _, p in PUZZLES if p.kind == "wires")
    model = puzzle_ui.interface_for(puzzle)
    model.press("pick", "red"); model.press("plug", "a")
    model.press("pick", "blue"); model.press("plug", "a")
    assert model.links == {"blue": "a"}


def test_ordering_panel_uses_each_card_once_and_keypad_stops_at_the_code_length():
    order = puzzle_ui.interface_for(next(p for _, _, p in PUZZLES if p.kind == "ordering"))
    first = order.options[0]
    order.press("add", first); order.press("add", first)
    assert order.chosen == [first]
    keypad = puzzle_ui.interface_for(next(p for _, _, p in PUZZLES if p.kind == "keypad"))
    for _ in range(12):
        keypad.press("add", "9")
    assert len(keypad.answer()) == keypad.length


def test_panels_never_show_the_answer_before_it_is_built():
    for _, _, puzzle in PUZZLES:
        model = puzzle_ui.interface_for(puzzle)
        assert model.answer() in ("", " ".join("0" for _ in getattr(model, "clicks", [])))
