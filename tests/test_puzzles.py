"""Tests for the puzzle base class, the keypad and password puzzles, and the factory."""

import pytest

import settings
from core.errors import GameError, PuzzleDataError
from puzzles import KeypadPuzzle, PasswordPuzzle, PuzzleStatus, build_puzzle
from puzzles.base import Puzzle


def keypad(code: str = "4721", **options) -> KeypadPuzzle:
    return KeypadPuzzle("k1", "Guard locker", code, **options)


def password(answer: str = "Erebos", **options) -> PasswordPuzzle:
    return PasswordPuzzle("p1", "Records", answer, **options)


# ----- base behaviour (tested through the keypad) --------------------------------------
def test_starts_unsolved_with_full_attempts() -> None:
    puzzle = keypad()
    assert puzzle.status is PuzzleStatus.UNSOLVED and not puzzle.solved
    assert puzzle.attempts_left == settings.PUZZLE_MAX_ATTEMPTS == 3
    assert puzzle.minutes == settings.PUZZLE_DEFAULT_MINUTES


def test_correct_answer_solves() -> None:
    result = keypad().submit("4721")
    assert result.correct and result.counted and result.status is PuzzleStatus.SOLVED


def test_wrong_answer_uses_one_attempt() -> None:
    puzzle = keypad()
    result = puzzle.submit("1111")
    assert not result.correct and result.counted and result.attempts_left == 2
    assert puzzle.status is PuzzleStatus.UNSOLVED


def test_three_wrong_answers_lock_the_puzzle_out() -> None:
    puzzle = keypad()
    for _ in range(3):
        result = puzzle.submit("0000")
    assert result.status is PuzzleStatus.LOCKED_OUT and result.attempts_left == 0
    assert not puzzle.solved


def test_locked_out_puzzle_refuses_even_the_right_answer() -> None:
    puzzle = keypad()
    for _ in range(3):
        puzzle.submit("0000")
    result = puzzle.submit("4721")
    assert not result.correct and not result.counted and puzzle.status is PuzzleStatus.LOCKED_OUT


def test_reset_after_lockout_gives_full_attempts_back() -> None:
    puzzle = keypad()
    for _ in range(3):
        puzzle.submit("0000")
    puzzle.reset_after_lockout()
    assert puzzle.status is PuzzleStatus.UNSOLVED and puzzle.attempts_left == 3
    assert puzzle.submit("4721").correct


def test_reset_does_not_unsolve_a_solved_puzzle() -> None:
    puzzle = keypad()
    puzzle.submit("4721")
    puzzle.reset_after_lockout()
    assert puzzle.solved


def test_submitting_to_a_solved_puzzle_changes_nothing() -> None:
    puzzle = keypad()
    puzzle.submit("4721")
    result = puzzle.submit("0000")
    assert result.correct and not result.counted and puzzle.solved and puzzle.attempts_left == 3


def test_custom_attempt_limit() -> None:
    puzzle = keypad(max_attempts=1)
    assert puzzle.submit("0000").status is PuzzleStatus.LOCKED_OUT


# ----- keypad ------------------------------------------------------------------------
@pytest.mark.parametrize("typed", ["4721", "47-21", "4 7 2 1", " 4721 "])
def test_keypad_ignores_spaces_and_dashes(typed: str) -> None:
    assert keypad().submit(typed).correct


@pytest.mark.parametrize("typed", ["", "abcd", "47a1", "472", "47211", "47.21"])
def test_keypad_refuses_malformed_entry_without_using_an_attempt(typed: str) -> None:
    puzzle = keypad()
    result = puzzle.submit(typed)
    assert not result.correct and not result.counted
    assert puzzle.attempts_left == 3 and puzzle.status is PuzzleStatus.UNSOLVED


def test_keypad_reports_its_length() -> None:
    assert keypad("472").length == 3 and keypad("47-21-9").length == 5


@pytest.mark.parametrize("code", ["", "12", "123456789", "12a4", "٤٧٢١"])
def test_keypad_rejects_bad_codes_at_build_time(code: str) -> None:
    with pytest.raises(PuzzleDataError):
        keypad(code)


# ----- password ----------------------------------------------------------------------
@pytest.mark.parametrize("typed", ["Erebos", "erebos", "EREBOS", "  erebos  "])
def test_password_ignores_case_and_outer_spaces(typed: str) -> None:
    assert password().submit(typed).correct


def test_password_with_inner_spaces_is_squeezed() -> None:
    assert password("blue  door").submit("BLUE door").correct


def test_wrong_password_counts() -> None:
    puzzle = password()
    result = puzzle.submit("hollow")
    assert not result.correct and result.counted and puzzle.attempts_left == 2


def test_empty_or_oversized_password_entry_is_refused_free() -> None:
    puzzle = password()
    assert not puzzle.submit("   ").counted
    assert not puzzle.submit("x" * 41).counted
    assert puzzle.attempts_left == 3


def test_password_from_fragments_joins_in_order() -> None:
    puzzle = PasswordPuzzle.from_fragments("p2", "Index", ["iron", "gate", "7"], joiner="-")
    assert puzzle.submit("iron-gate-7").correct
    assert not PasswordPuzzle.from_fragments("p3", "Index", ["a", "b"]).submit("b a").correct


@pytest.mark.parametrize("fragments", [[], [" "], ["a", ""]])
def test_password_fragments_must_be_non_empty(fragments: list[str]) -> None:
    with pytest.raises(PuzzleDataError):
        PasswordPuzzle.from_fragments("p4", "Index", fragments)


@pytest.mark.parametrize("answer", ["", "   ", "x" * 41])
def test_password_rejects_bad_answers_at_build_time(answer: str) -> None:
    with pytest.raises(PuzzleDataError):
        password(answer)


# ----- construction checks --------------------------------------------------------------
@pytest.mark.parametrize("kwargs", [{"max_attempts": 0}, {"minutes": -1}])
def test_bad_options_are_rejected(kwargs: dict) -> None:
    with pytest.raises(PuzzleDataError):
        keypad(**kwargs)


def test_blank_id_or_title_is_rejected() -> None:
    with pytest.raises(PuzzleDataError):
        KeypadPuzzle(" ", "Title", "1234")
    with pytest.raises(PuzzleDataError):
        KeypadPuzzle("k", " ", "1234")


def test_puzzle_data_error_is_a_game_error() -> None:
    assert issubclass(PuzzleDataError, GameError)


def test_base_class_cannot_be_built_directly() -> None:
    with pytest.raises(TypeError):
        Puzzle("x", "y")  # type: ignore[abstract]


# ----- factory -----------------------------------------------------------------------
def test_factory_builds_a_keypad() -> None:
    puzzle = build_puzzle({"kind": "keypad", "id": "g", "title": "Guard", "code": "4-7-2", "max_attempts": 2, "minutes": 4, "hint": "Shift note"})
    assert isinstance(puzzle, KeypadPuzzle) and puzzle.max_attempts == 2 and puzzle.minutes == 4 and puzzle.hint == "Shift note"
    assert puzzle.submit("472").correct


def test_factory_builds_a_password_from_an_answer_or_fragments() -> None:
    whole = build_puzzle({"kind": "password", "id": "a", "title": "A", "answer": "Voss"})
    pieces = build_puzzle({"kind": "password", "id": "b", "title": "B", "fragments": ["ho", "llow"]})
    assert isinstance(whole, PasswordPuzzle) and whole.submit("voss").correct
    assert pieces.submit("HOLLOW").correct


@pytest.mark.parametrize(
    "spec",
    [
        None,
        [],
        {},
        {"kind": "wires", "id": "x", "title": "X"},
        {"kind": 5, "id": "x", "title": "X"},
        {"kind": "keypad", "title": "X", "code": "1234"},
        {"kind": "keypad", "id": "x", "title": "X"},
        {"kind": "keypad", "id": "x", "title": "X", "code": "12"},
        {"kind": "keypad", "id": "x", "title": "X", "code": "1234", "max_attempts": 0},
        {"kind": "keypad", "id": "x", "title": "X", "code": "1234", "max_attempts": True},
        {"kind": "keypad", "id": "x", "title": "X", "code": "1234", "minutes": 99},
        {"kind": "keypad", "id": "x", "title": "X", "code": "1234", "hint": 5},
        {"kind": "keypad", "id": "x", "title": "T" * 201, "code": "1234"},
        {"kind": "password", "id": "x", "title": "X"},
        {"kind": "password", "id": "x", "title": "X", "fragments": "abc"},
        {"kind": "password", "id": "x", "title": "X", "fragments": [1, 2]},
        {"kind": "password", "id": "x", "title": "X", "fragments": []},
    ],
)
def test_factory_rejects_bad_specs(spec) -> None:
    with pytest.raises(PuzzleDataError):
        build_puzzle(spec)


def test_factory_error_names_the_place() -> None:
    with pytest.raises(PuzzleDataError, match="level_1_1"):
        build_puzzle({"kind": "keypad", "id": "x", "title": "X"}, "level_1_1")
