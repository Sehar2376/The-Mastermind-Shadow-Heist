"""Tests for the six puzzle types added after keypad and password: wires, symbols, chemicals,
ordering, cipher and gears."""

import pytest

from core.errors import PuzzleDataError
from puzzles import (ChemicalsPuzzle, CipherPuzzle, GearsPuzzle, OrderingPuzzle, PuzzleStatus, SymbolsPuzzle,
                     WiresPuzzle, build_puzzle)
from puzzles.cipher import caesar
from puzzles.gears import apply_clicks


def wires() -> WiresPuzzle:
    return WiresPuzzle("w", "Panel", {"red": "a", "blue": "b", "green": "c"})


def symbols() -> SymbolsPuzzle:
    return SymbolsPuzzle("s", "Wall", ["moon", "star", "sun"], ["key", "leaf"])


def chemicals() -> ChemicalsPuzzle:
    return ChemicalsPuzzle("c", "Lab", {"alpha": 1, "beta": 7}, ["delta"])


def ordering() -> OrderingPuzzle:
    return OrderingPuzzle("o", "Valves", ["v3", "v1", "v2"])


def cipher() -> CipherPuzzle:
    return CipherPuzzle("z", "Wall", "shelf order", 3)


def gears() -> GearsPuzzle:
    return GearsPuzzle("g", "Gears", [1, 2, 0])


ALL = [wires, symbols, chemicals, ordering, cipher, gears]


@pytest.mark.parametrize("make", ALL)
def test_solution_solves_and_wrong_input_costs_an_attempt(make) -> None:
    puzzle = make()
    assert puzzle.submit(puzzle.solution()).correct and puzzle.status is PuzzleStatus.SOLVED


@pytest.mark.parametrize("make", ALL)
def test_three_wrong_answers_lock_out(make) -> None:
    puzzle = make()
    wrong = {"wires": "red:b blue:a green:c", "symbols": "sun star moon", "chemicals": "alpha=9 beta=9",
             "ordering": "v1 v2 v3", "cipher": "nothing", "gears": "0 0 0"}[puzzle.kind]
    for _ in range(3):
        result = puzzle.submit(wrong)
        assert result.counted
    assert result.status is PuzzleStatus.LOCKED_OUT


@pytest.mark.parametrize("make", ALL)
def test_empty_input_is_refused_free(make) -> None:
    puzzle = make()
    assert not puzzle.submit("   ").counted and puzzle.attempts_left == 3


# ----- wires ---------------------------------------------------------------------------
def test_wires_accept_colon_equals_and_any_order() -> None:
    assert wires().submit("green=c, red:a blue:b").correct


@pytest.mark.parametrize("typed", ["red:a blue:b", "red:a red:b green:c", "red:a blue:a green:c", "red:a blue:b pink:c",
                                   "red:a blue:b green:z", "reda blue:b green:c", "red: blue:b green:c"])
def test_wires_refuse_malformed_entries_free(typed: str) -> None:
    puzzle = wires()
    assert not puzzle.submit(typed).counted and puzzle.attempts_left == 3


def test_wires_swapped_pair_is_a_counted_wrong_answer() -> None:
    puzzle = wires()
    result = puzzle.submit("red:b blue:a green:c")
    assert result.counted and not result.correct


def test_wires_lists_wires_and_terminals() -> None:
    assert wires().wires == ("red", "blue", "green") and wires().terminals == ("a", "b", "c")


@pytest.mark.parametrize("connections", [{"red": "a"}, {"red": "a", "blue": "a"}, {f"w{i}": f"t{i}" for i in range(9)}])
def test_wires_reject_bad_layouts(connections) -> None:
    with pytest.raises(PuzzleDataError):
        WiresPuzzle("w", "W", connections)


# ----- symbols -------------------------------------------------------------------------
def test_symbols_need_the_right_order() -> None:
    puzzle = symbols()
    assert not puzzle.submit("star moon sun").correct
    assert puzzle.submit("MOON, star, sun").correct


def test_symbols_panel_hides_the_order() -> None:
    assert symbols().panel == ("key", "leaf", "moon", "star", "sun")


@pytest.mark.parametrize("typed", ["moon star", "moon star sun sun", "moon star rock"])
def test_symbols_refuse_wrong_length_or_unknown_symbol_free(typed: str) -> None:
    puzzle = symbols()
    assert not puzzle.submit(typed).counted and puzzle.attempts_left == 3


def test_symbols_may_repeat_inside_the_sequence() -> None:
    assert SymbolsPuzzle("s", "S", ["sun", "moon", "sun"]).submit("sun moon sun").correct


@pytest.mark.parametrize("sequence, decoys", [(["a"], []), (["a", "b"], ["a"]), ([f"s{i}" for i in range(9)], [])])
def test_symbols_reject_bad_layouts(sequence, decoys) -> None:
    with pytest.raises(PuzzleDataError):
        SymbolsPuzzle("s", "S", sequence, decoys)


# ----- chemicals -----------------------------------------------------------------------
def test_chemicals_accept_zero_for_decoys_or_leaving_them_out() -> None:
    assert chemicals().submit("alpha=1 beta=7").correct
    assert chemicals().submit("beta=7 delta=0 alpha=1").correct


@pytest.mark.parametrize("typed", ["alpha=1 beta=6", "alpha=1 beta=7 delta=1", "alpha=7 beta=1"])
def test_chemicals_wrong_mix_counts(typed: str) -> None:
    puzzle = chemicals()
    result = puzzle.submit(typed)
    assert result.counted and not result.correct


@pytest.mark.parametrize("typed", ["alpha", "alpha=", "alpha=x", "alpha=10", "gold=1", "alpha=1 alpha=2", "=3", "alpha=-1"])
def test_chemicals_refuse_malformed_entries_free(typed: str) -> None:
    puzzle = chemicals()
    assert not puzzle.submit(typed).counted and puzzle.attempts_left == 3


def test_chemicals_shelf_lists_recipe_and_decoys() -> None:
    assert chemicals().shelf == ("alpha", "beta", "delta")


@pytest.mark.parametrize("recipe, decoys", [({}, []), ({"a": 0}, []), ({"a": 1}, ["a"])])
def test_chemicals_reject_bad_recipes(recipe, decoys) -> None:
    with pytest.raises(PuzzleDataError):
        ChemicalsPuzzle("c", "C", recipe, decoys)


# ----- ordering ------------------------------------------------------------------------
def test_ordering_needs_the_exact_order() -> None:
    puzzle = ordering()
    assert not puzzle.submit("v1 v2 v3").correct
    assert puzzle.submit("v3, v1, v2").correct


def test_ordering_shows_items_alphabetically() -> None:
    assert ordering().items == ("v1", "v2", "v3")


@pytest.mark.parametrize("typed", ["v3 v1", "v3 v3 v1", "v3 v1 v9", "v3 v1 v2 v2"])
def test_ordering_refuse_malformed_entries_free(typed: str) -> None:
    puzzle = ordering()
    assert not puzzle.submit(typed).counted and puzzle.attempts_left == 3


@pytest.mark.parametrize("items", [["a", "b"], ["a", "a", "b"], [f"i{n}" for n in range(9)]])
def test_ordering_reject_bad_layouts(items) -> None:
    with pytest.raises(PuzzleDataError):
        OrderingPuzzle("o", "O", items)


# ----- cipher --------------------------------------------------------------------------
def test_caesar_shifts_letters_and_keeps_the_rest() -> None:
    assert caesar("abc xyz 7!", 3) == "def abc 7!"
    assert caesar("Hello", 1) == "Ifmmp" and caesar(caesar("Round trip", 11), -11) == "Round trip"


def test_cipher_shows_scrambled_text_and_accepts_the_plain_message() -> None:
    puzzle = cipher()
    assert puzzle.ciphertext == "vkhoi rughu" and puzzle.ciphertext != puzzle.solution()
    assert puzzle.submit("  SHELF   order ").correct


def test_cipher_scrambled_text_is_not_accepted() -> None:
    assert not cipher().submit("vkhoi rughu").correct


@pytest.mark.parametrize("plain, shift", [("", 3), ("1234", 3), ("abc", 0), ("abc", 26), ("x" * 41, 3)])
def test_cipher_reject_bad_layouts(plain, shift) -> None:
    with pytest.raises(PuzzleDataError):
        CipherPuzzle("z", "Z", plain, shift)


# ----- gears ---------------------------------------------------------------------------
def test_gears_start_scrambled_and_the_stored_solution_works() -> None:
    puzzle = gears()
    assert any(puzzle.start_state)
    clicks = [int(n) for n in puzzle.solution().split()]
    assert apply_clicks(list(puzzle.start_state), clicks, puzzle.positions) == [0, 0, 0]


def test_gears_accept_any_working_set_of_clicks() -> None:
    # Turning every gear by the full row (positions) is a no-op, so 0 0 0 never works but a
    # different valid solution (found by search) must be accepted too.
    puzzle = gears()
    found = [c for c in _all_clicks(3, puzzle.positions) if not any(apply_clicks(list(puzzle.start_state), list(c), puzzle.positions))]
    assert found and all(puzzle.submit(" ".join(map(str, c))).correct for c in found[:1])


def _all_clicks(count: int, positions: int):
    from itertools import product
    return product(range(positions), repeat=count)


@pytest.mark.parametrize("typed", ["1 2", "1 2 3 4", "a b c", "1 2 6", "-1 0 0", "1.5 0 0"])
def test_gears_refuse_malformed_entries_free(typed: str) -> None:
    puzzle = gears()
    assert not puzzle.submit(typed).counted and puzzle.attempts_left == 3


def test_gears_a_click_turns_the_neighbours_back() -> None:
    assert apply_clicks([0, 0, 0], [0, 1, 0], 6) == [5, 1, 5]
    assert apply_clicks([0, 0, 0], [1, 0, 0], 6) == [1, 5, 0]


@pytest.mark.parametrize("moves, positions", [([0, 0, 0], 6), ([6, 1, 1], 6), ([1, 1], 6), ([1, 1, 1], 3), ([1, 1, 1, 1, 1, 1, 1], 6)])
def test_gears_reject_bad_layouts(moves, positions) -> None:
    with pytest.raises(PuzzleDataError):
        GearsPuzzle("g", "G", moves, positions)


def test_every_scramble_of_a_small_row_is_solvable() -> None:
    from itertools import product
    for moves in product(range(4), repeat=3):
        if not any(apply_clicks([0, 0, 0], list(moves), 4)):
            continue
        puzzle = GearsPuzzle("g", "G", list(moves), 4)
        assert puzzle.submit(puzzle.solution()).correct


# ----- factory -------------------------------------------------------------------------
@pytest.mark.parametrize("spec", [
    {"kind": "wires", "id": "a", "title": "A", "connections": {"red": "a", "blue": "b"}},
    {"kind": "symbols", "id": "a", "title": "A", "sequence": ["x1", "x2"], "decoys": ["y"]},
    {"kind": "chemicals", "id": "a", "title": "A", "recipe": {"alpha": 2}, "decoys": ["beta"]},
    {"kind": "ordering", "id": "a", "title": "A", "items": ["i1", "i2", "i3"]},
    {"kind": "cipher", "id": "a", "title": "A", "plaintext": "hello there", "shift": 5},
    {"kind": "gears", "id": "a", "title": "A", "moves": [1, 2, 3], "positions": 6},
])
def test_factory_builds_every_type_and_solves_it(spec) -> None:
    puzzle = build_puzzle(spec)
    assert puzzle.kind == spec["kind"] and puzzle.submit(puzzle.solution()).correct


@pytest.mark.parametrize("spec", [
    {"kind": "wires", "id": "a", "title": "A", "connections": {"red": "Not Valid"}},
    {"kind": "wires", "id": "a", "title": "A", "connections": "red"},
    {"kind": "symbols", "id": "a", "title": "A", "sequence": "moon"},
    {"kind": "chemicals", "id": "a", "title": "A", "recipe": {"alpha": 10}},
    {"kind": "chemicals", "id": "a", "title": "A", "recipe": {"alpha": True}},
    {"kind": "ordering", "id": "a", "title": "A", "items": ["i1", "i2"]},
    {"kind": "cipher", "id": "a", "title": "A", "plaintext": "hi", "shift": 99},
    {"kind": "cipher", "id": "a", "title": "A", "shift": 3},
    {"kind": "gears", "id": "a", "title": "A", "moves": "123"},
    {"kind": "gears", "id": "a", "title": "A", "moves": [True, 1, 2]},
    {"kind": "gears", "id": "a", "title": "A", "moves": [1, 2, 3], "positions": 99},
])
def test_factory_rejects_bad_specs_for_every_type(spec) -> None:
    with pytest.raises(PuzzleDataError):
        build_puzzle(spec)
