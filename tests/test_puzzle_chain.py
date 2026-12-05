"""Tests for the clue chain (PuzzleBoard) and for the real puzzle data of all nine levels."""

import json
import re

import pytest

import settings
from core.errors import PuzzleDataError
from mission.loader import load_mission
from puzzles.chain import PuzzleBoard, Slot, check_solvable
from puzzles.keypad import KeypadPuzzle
from puzzles.loader import PuzzleBook, build_board, read_puzzle_file
from puzzles import PuzzleStatus
from story.campaign import load_campaign

LEVELS = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


def tiny_data() -> dict:
    return {
        "clues": {"c_a": "The door code is 123.", "c_b": "Second clue.", "c_end": "Done."},
        "free_clues": {"start": ["c_a"]},
        "goal_needs": ["c_end"],
        "puzzles": [
            {"kind": "keypad", "id": "p1", "room": "r1", "title": "One", "code": "123", "needs": ["c_a"], "gives": ["c_b"]},
            {"kind": "password", "id": "p2", "room": "r2", "title": "Two", "answer": "open", "needs": ["c_b"], "gives": ["c_end"]},
        ],
    }


def tiny_board() -> PuzzleBoard:
    return build_board("t", tiny_data())


# ----- the board ---------------------------------------------------------------------------
def test_free_clue_is_found_once_on_first_entry() -> None:
    board = tiny_board()
    assert board.visit("start") == ("c_a",) and board.visit("start") == ()
    assert board.clues_held == ("c_a",)


def test_room_is_locked_until_its_clues_are_held() -> None:
    board = tiny_board()
    assert board.is_locked("r1") and board.missing_clues("r1") == ("c_a",)
    board.visit("start")
    assert not board.is_locked("r1")


def test_locked_attempt_is_refused_and_costs_nothing() -> None:
    board = tiny_board()
    outcome = board.attempt("r1", "123")
    assert not outcome.result.correct and not outcome.result.counted and "c_a" in outcome.result.message
    assert board.slot("r1").puzzle.attempts_left == 3  # type: ignore[union-attr]


def test_solving_gives_clues_and_unlocks_the_next_room() -> None:
    board = tiny_board()
    board.visit("start")
    outcome = board.attempt("r1", "123")
    assert outcome.result.correct and outcome.new_clues == ("c_b",)
    assert not board.is_locked("r2")
    assert board.attempt("r2", "OPEN").result.correct
    assert board.all_solved and board.goal_open


def test_wrong_answer_gives_no_clue_and_no_penalty() -> None:
    board = tiny_board()
    board.visit("start")
    outcome = board.attempt("r1", "999")
    assert outcome.new_clues == () and outcome.penalty_minutes == 0 and board.status("r1") is PuzzleStatus.UNSOLVED


def test_lockout_charges_a_penalty_once_then_end_lockout_resets() -> None:
    board = tiny_board()
    board.visit("start")
    penalties = [board.attempt("r1", "999").penalty_minutes for _ in range(3)]
    assert penalties == [0, 0, settings.PUZZLE_LOCKOUT_PENALTY_MINUTES]
    assert board.status("r1") is PuzzleStatus.LOCKED_OUT
    assert board.attempt("r1", "123").penalty_minutes == 0 and not board.slot("r1").puzzle.solved  # type: ignore[union-attr]
    board.end_lockout("r1")
    assert board.attempt("r1", "123").result.correct


def test_goal_stays_closed_until_every_goal_clue_is_held() -> None:
    board = tiny_board()
    assert not board.goal_open and not board.all_solved


def test_attempt_in_a_room_without_a_puzzle_raises() -> None:
    with pytest.raises(PuzzleDataError):
        tiny_board().attempt("nowhere", "1")


def test_clue_text_and_rooms() -> None:
    board = tiny_board()
    assert board.rooms == ("r1", "r2") and "123" in board.clue_text("c_a")


def test_two_puzzles_in_one_room_are_rejected() -> None:
    puzzle = KeypadPuzzle("k", "K", "123")
    with pytest.raises(PuzzleDataError):
        PuzzleBoard("t", [Slot("r", puzzle, (), ()), Slot("r", puzzle, (), ())], {}, {}, ())


# ----- loader checks -----------------------------------------------------------------------
@pytest.mark.parametrize("change", [
    lambda d: d.pop("clues"),
    lambda d: d.update(clues={}),
    lambda d: d["clues"].update(Bad_Id="x"),
    lambda d: d["clues"].update(c_x=" "),
    lambda d: d["clues"].update(c_x="x" * 301),
    lambda d: d.update(free_clues=[]),
    lambda d: d.update(free_clues={"start": ["c_nope"]}),
    lambda d: d.update(goal_needs=["c_nope"]),
    lambda d: d.update(puzzles=[]),
    lambda d: d.update(puzzles=["x"]),
    lambda d: d["puzzles"][0].pop("room"),
    lambda d: d["puzzles"][0].update(needs=["c_nope"]),
    lambda d: d["puzzles"][0].update(gives="c_b"),
    lambda d: d["puzzles"][0].update(kind="teleport"),
])
def test_build_board_rejects_bad_data(change) -> None:
    data = tiny_data()
    change(data)
    with pytest.raises(PuzzleDataError):
        build_board("t", data)


def test_build_board_rejects_non_objects() -> None:
    with pytest.raises(PuzzleDataError):
        build_board("t", [])


def test_book_gives_a_fresh_board_each_time() -> None:
    book = PuzzleBook({"t": tiny_data()})
    first = book.board("t")
    first.visit("start")
    first.attempt("r1", "123")
    assert book.board("t").clues_held == () and book.level_codes == ("t",)


def test_book_unknown_level_and_bad_file(tmp_path) -> None:
    with pytest.raises(PuzzleDataError):
        PuzzleBook({"t": tiny_data()}).board("nope")
    for text in ("", "not json", "[]", '{"levels": {}}'):
        path = tmp_path / "p.json"
        path.write_text(text, encoding="utf-8")
        with pytest.raises(PuzzleDataError):
            read_puzzle_file(path)
    with pytest.raises(PuzzleDataError):
        read_puzzle_file(tmp_path / "missing.json")


# ----- check_solvable -----------------------------------------------------------------------
def test_solvable_passes_for_the_tiny_level() -> None:
    check_solvable(tiny_board(), "start", settings.CHECKPOINT_ORDER_FIXED, ("r1", "r2"))
    check_solvable(tiny_board(), "start", settings.CHECKPOINT_ORDER_ANY, ("r2", "r1"))


def test_fixed_level_in_the_wrong_order_is_caught() -> None:
    with pytest.raises(PuzzleDataError, match="before it is reached"):
        check_solvable(tiny_board(), "start", settings.CHECKPOINT_ORDER_FIXED, ("r2", "r1"))


def test_puzzle_rooms_must_match_the_checkpoints() -> None:
    with pytest.raises(PuzzleDataError, match="must equal the checkpoints"):
        check_solvable(tiny_board(), "start", settings.CHECKPOINT_ORDER_ANY, ("r1",))


def test_a_clue_nobody_gives_is_caught() -> None:
    data = tiny_data()
    data["puzzles"][0]["gives"] = []
    with pytest.raises(PuzzleDataError):
        check_solvable(build_board("t", data), "start", settings.CHECKPOINT_ORDER_ANY, ("r1", "r2"))


def test_a_circular_chain_is_caught() -> None:
    data = tiny_data()
    data["free_clues"] = {}
    with pytest.raises(PuzzleDataError, match="stuck"):
        check_solvable(build_board("t", data), "start", settings.CHECKPOINT_ORDER_ANY, ("r1", "r2"))


def test_free_clue_outside_the_start_room_is_caught_in_a_fixed_level() -> None:
    data = tiny_data()
    data["free_clues"] = {"elsewhere": ["c_a"]}
    with pytest.raises(PuzzleDataError, match="start room"):
        check_solvable(build_board("t", data), "start", settings.CHECKPOINT_ORDER_FIXED, ("r1", "r2"))


def test_an_unused_clue_is_caught() -> None:
    data = tiny_data()
    data["clues"]["c_spare"] = "Unused."
    data["puzzles"][1]["gives"] = ["c_end", "c_spare"]
    with pytest.raises(PuzzleDataError, match="never used"):
        check_solvable(build_board("t", data), "start", settings.CHECKPOINT_ORDER_ANY, ("r1", "r2"))


# ----- the real data of the nine levels ---------------------------------------------------------
@pytest.fixture(scope="module")
def book() -> PuzzleBook:
    return PuzzleBook.load(settings.PUZZLE_FILE)


@pytest.fixture(scope="module")
def missions():
    campaign = load_campaign()
    return {level.code: load_mission(level.path) for mission in campaign.missions for level in mission.levels}


def test_every_level_has_puzzles_and_the_counts_match_the_plan(book: PuzzleBook) -> None:
    assert list(book.level_codes) == LEVELS
    counts = {code: len(book.board(code).rooms) for code in LEVELS}
    assert counts == {"1.1": 3, "1.2": 3, "1.3": 3, "2.1": 3, "2.2": 3, "2.3": 4, "3.1": 5, "3.2": 3, "3.3": 4}
    assert sum(counts.values()) == 31


def test_all_eight_puzzle_types_are_used(book: PuzzleBook) -> None:
    kinds = {slot.puzzle.kind for code in LEVELS for slot in (book.board(code).slot(r) for r in book.board(code).rooms)}  # type: ignore[union-attr]
    assert kinds == {"keypad", "password", "wires", "symbols", "chemicals", "ordering", "cipher", "gears"}


@pytest.mark.parametrize("code", LEVELS)
def test_puzzle_rooms_are_the_level_checkpoints_and_can_be_finished(code: str, book: PuzzleBook, missions) -> None:
    mission = missions[code]
    check_solvable(book.board(code), mission.start, mission.checkpoint_order, mission.checkpoints)


@pytest.mark.parametrize("code", LEVELS)
def test_free_clue_rooms_and_puzzle_rooms_exist_on_the_map(code: str, book: PuzzleBook, missions) -> None:
    mission = missions[code]
    ids = {location.id for location in mission.locations}
    data = read_puzzle_file(settings.PUZZLE_FILE)[code]
    assert set(data["free_clues"]) <= ids and set(book.board(code).rooms) <= ids


@pytest.mark.parametrize("code", LEVELS)
def test_playing_the_chain_with_the_stored_solutions_opens_the_goal(code: str, book: PuzzleBook, missions) -> None:
    mission = missions[code]
    board = book.board(code)
    free_rooms = read_puzzle_file(settings.PUZZLE_FILE)[code]["free_clues"]
    for room in (mission.start, *free_rooms, *mission.checkpoints):  # free-clue rooms must be walked through
        board.visit(room)
    pending = list(board.rooms)
    for _ in range(len(pending) + 1):
        for room in list(pending):
            if not board.is_locked(room):
                assert board.attempt(room, board.slot(room).puzzle.solution()).result.correct  # type: ignore[union-attr]
                pending.remove(room)
    assert not pending and board.all_solved and board.goal_open


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def _needed_text(board: PuzzleBoard, room: str) -> str:
    slot = board.slot(room)
    return " ".join(board.clue_text(c) for c in slot.needs) + " " + slot.puzzle.hint  # type: ignore[union-attr]


@pytest.mark.parametrize("code", LEVELS)
def test_the_clues_a_puzzle_needs_actually_contain_its_answer(code: str, book: PuzzleBook) -> None:
    """A player who reads the needed clues must be able to work out the answer (cipher and gears are worked out, not read)."""
    board = book.board(code)
    raw = {spec["room"]: spec for spec in read_puzzle_file(settings.PUZZLE_FILE)[code]["puzzles"]}
    for room in board.rooms:
        puzzle = board.slot(room).puzzle  # type: ignore[union-attr]
        text = _needed_text(board, room)
        words = _tokens(text)
        if puzzle.kind == "keypad":
            assert puzzle.solution() in re.sub(r"\D", "", text), room
        elif puzzle.kind == "password":
            spec = raw[room]
            for part in spec.get("fragments", [spec.get("answer")]):
                assert part in words, (room, part)
        elif puzzle.kind in ("symbols", "ordering"):
            position = -1
            for token in puzzle.solution().split():
                position = words.index(token, position + 1)
        elif puzzle.kind == "wires":
            for pair in puzzle.solution().split():
                wire, terminal = pair.split(":")
                i = words.index(wire)
                assert terminal in words[i + 1:i + 4], (room, pair)
        elif puzzle.kind == "chemicals":
            for part in puzzle.solution().split():
                name, amount = part.split("=")
                i = words.index(name)
                assert words[i + 1] == amount, (room, part)


def test_cipher_clue_names_the_shift_and_gears_clue_explains_the_turn(book: PuzzleBook) -> None:
    cipher_slot = book.board("3.1").slot("cipher")
    assert cipher_slot.puzzle.shift == 3 and "shift 3" in book.board("3.1").clue_text("c_entry")  # type: ignore[union-attr]
    assert "other way" in book.board("2.1").clue_text("c_note")


def test_data_file_is_valid_json_with_no_duplicate_puzzle_ids() -> None:
    data = json.loads(settings.PUZZLE_FILE.read_text(encoding="utf-8"))["levels"]
    ids = [spec["id"] for level in data.values() for spec in level["puzzles"]]
    assert len(ids) == len(set(ids)) == 31
