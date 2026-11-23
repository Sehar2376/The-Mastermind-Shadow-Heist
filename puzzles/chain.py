"""The clue chain: which room's puzzle needs which clue, and which clue a solved puzzle gives.

A level has CLUES (short texts the crew reads), FREE CLUES (found just by entering a room),
and PUZZLE SLOTS (a puzzle in a room that NEEDS some clues and GIVES some clues when solved).
A slot whose needed clues are not all held is LOCKED: the crew can stand in the room but cannot
try the puzzle. The goal room opens when the crew holds every clue in `goal_needs`.

Pure logic: no engine, no screen. A board is created fresh for every play of a level.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import settings
from core.errors import PuzzleDataError
from puzzles.base import AttemptResult, Puzzle, PuzzleStatus


@dataclass(frozen=True)
class Slot:
    """One puzzle in one room, with the clues it needs and gives."""

    room: str
    puzzle: Puzzle
    needs: tuple[str, ...]
    gives: tuple[str, ...]


@dataclass(frozen=True)
class BoardResult:
    """What happened on one attempt: the puzzle result, clues won, and any lockout penalty."""

    result: AttemptResult
    new_clues: tuple[str, ...]
    penalty_minutes: int  # extra game minutes to charge now (a lockout)


class PuzzleBoard:
    """All puzzle state of one level."""

    def __init__(self, level: str, slots: list[Slot], clues: dict[str, str], free_clues: dict[str, tuple[str, ...]],
                 goal_needs: tuple[str, ...]) -> None:
        self.level = level
        self._slots = {slot.room: slot for slot in slots}
        if len(self._slots) != len(slots):
            raise PuzzleDataError(f"{level}: two puzzles in one room")
        self._clue_text = dict(clues)
        self._free = dict(free_clues)
        self.goal_needs = goal_needs
        self._held: list[str] = []  # clue ids in the order they were found
        self._visited: set[str] = set()
        self._hint_levels: dict[str, int] = {}  # room -> how many hints of its puzzle were asked for (0 to 3)
        self.penalty_minutes = 0  # game minutes charged so far for lockouts (the front end adds them to the route time)

    # ----- reading ---------------------------------------------------------------------
    @property
    def rooms(self) -> tuple[str, ...]:
        """Rooms that have a puzzle, in the order they are listed in the data."""
        return tuple(self._slots)

    @property
    def clues_held(self) -> tuple[str, ...]:
        return tuple(self._held)

    def clue_text(self, clue_id: str) -> str:
        return self._clue_text[clue_id]

    def slot(self, room: str) -> Slot | None:
        return self._slots.get(room)

    def missing_clues(self, room: str) -> tuple[str, ...]:
        """Clues the room's puzzle still needs, or () when it is open or has no puzzle."""
        slot = self._slots.get(room)
        if slot is None:
            return ()
        return tuple(clue for clue in slot.needs if clue not in self._held)

    def is_locked(self, room: str) -> bool:
        return bool(self.missing_clues(room))

    def status(self, room: str) -> PuzzleStatus | None:
        """The puzzle's status, or None when the room has no puzzle."""
        slot = self._slots.get(room)
        return None if slot is None else slot.puzzle.status

    @property
    def all_solved(self) -> bool:
        return all(slot.puzzle.solved for slot in self._slots.values())

    @property
    def solved_count(self) -> int:
        return sum(1 for slot in self._slots.values() if slot.puzzle.solved)

    @property
    def total(self) -> int:
        return len(self._slots)

    def needed_clue_texts(self, room: str) -> tuple[str, ...]:
        """The texts of the clues the room's puzzle needs that the crew already holds (in the order the puzzle lists them)."""
        slot = self._slots.get(room)
        if slot is None:
            return ()
        return tuple(self._clue_text[clue] for clue in slot.needs if clue in self._held)

    def held_clue_texts(self) -> tuple[str, ...]:
        """Every clue found so far, in the order found."""
        return tuple(self._clue_text[clue] for clue in self._held)

    def new_clue_texts(self, clue_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(self._clue_text[clue] for clue in clue_ids)

    def clue_number(self, clue_id: str) -> int:
        """The number a held clue has in the clue file (the order it was found in)."""
        return self._held.index(clue_id) + 1

    def clue_title(self, clue_id: str) -> str:
        """A short name for a clue: the words before the first colon, or else the first few words."""
        text = self._clue_text[clue_id]
        head, colon, _ = text.partition(":")
        if colon and len(head) <= 40:
            return head.strip()
        return " ".join(text.split()[:5]).rstrip(".,;")

    def describe_new_clues(self, clue_ids: tuple[str, ...], show_text: bool) -> tuple[str, ...]:
        """What to tell the player about clues just found: the text (assist mode) or only a numbered title."""
        if show_text:
            return self.new_clue_texts(clue_ids)
        return tuple(f"#{self.clue_number(clue)} {self.clue_title(clue)}. Type clues to read it." for clue in clue_ids)

    @property
    def goal_open(self) -> bool:
        return all(clue in self._held for clue in self.goal_needs)

    # ----- hints (on request only) -------------------------------------------------------
    def hint_count(self, room: str) -> int:
        """How many hint levels exist for the room's puzzle."""
        slot = self._slots.get(room)
        return 0 if slot is None else len(slot.puzzle.hints)

    def hint_level(self, room: str) -> int:
        """How many hints of the room's puzzle the player has asked for so far."""
        return self._hint_levels.get(room, 0)

    def hint_text(self, room: str, level: int) -> str:
        """The text of hint `level` (1 to 3). Only call it for a level that was asked for."""
        return self._slots[room].puzzle.hints[level - 1]

    def reveal_next_hint(self, room: str) -> tuple[int, str] | None:
        """Give the player the next hint level of the room's puzzle: (level, text). None when there are no more."""
        slot = self._slots.get(room)
        if slot is None or self.hint_level(room) >= len(slot.puzzle.hints):
            return None
        level = self.hint_level(room) + 1
        self._hint_levels[room] = level
        return level, slot.puzzle.hints[level - 1]

    # ----- acting ----------------------------------------------------------------------
    def visit(self, room: str) -> tuple[str, ...]:
        """The crew enters a room. Returns the free clues found the first time (none after that)."""
        if room in self._visited:
            return ()
        self._visited.add(room)
        return self._grant(self._free.get(room, ()))

    def attempt(self, room: str, answer: str) -> BoardResult:
        """Try the room's puzzle. A locked room or a room without a puzzle never counts an attempt."""
        slot = self._slots.get(room)
        if slot is None:
            raise PuzzleDataError(f"{self.level}: no puzzle in room {room!r}")
        missing = self.missing_clues(room)
        if missing:
            refused = AttemptResult(False, slot.puzzle.status, slot.puzzle.attempts_left, False,
                                    "Locked. You still need: " + ", ".join(missing) + ".")
            return BoardResult(refused, (), 0)
        result = slot.puzzle.submit(answer)
        new = self._grant(slot.gives) if result.correct and result.counted else ()
        penalty = settings.PUZZLE_LOCKOUT_PENALTY_MINUTES if result.status is PuzzleStatus.LOCKED_OUT and result.counted else 0
        self.penalty_minutes += penalty
        return BoardResult(result, new, penalty)

    def end_lockout(self, room: str) -> None:
        """The lockout penalty has been served: give the room's puzzle its attempts back."""
        slot = self._slots.get(room)
        if slot is not None:
            slot.puzzle.reset_after_lockout()

    def _grant(self, clue_ids: tuple[str, ...]) -> tuple[str, ...]:
        fresh = tuple(clue for clue in clue_ids if clue not in self._held)
        self._held.extend(fresh)
        return fresh


def check_solvable(board: PuzzleBoard, start: str, checkpoint_order: str, checkpoints: tuple[str, ...]) -> None:
    """Raise PuzzleDataError unless the level can be finished by solving puzzles in some legal order.

    For a fixed level the puzzles must work in the checkpoint order (and free clues may only sit in
    the start room, which the crew has always visited). For an "any" level there must be some order.
    """
    level = board.level
    if set(board.rooms) != set(checkpoints):
        raise PuzzleDataError(f"{level}: puzzle rooms {sorted(board.rooms)} must equal the checkpoints {sorted(checkpoints)}")
    held: set[str] = set(board._free.get(start, ()))
    free_rooms = {room for room, clues in board._free.items() if clues}
    if checkpoint_order == settings.CHECKPOINT_ORDER_FIXED:
        if not free_rooms <= {start}:
            raise PuzzleDataError(f"{level}: in a fixed-order level free clues may only be in the start room")
        for room in checkpoints:
            slot = board.slot(room)
            assert slot is not None
            if not set(slot.needs) <= held:
                raise PuzzleDataError(f"{level}: {room} needs {sorted(set(slot.needs) - held)} before it is reached in order")
            held |= set(slot.gives)
    else:
        for room in free_rooms:
            held |= set(board._free[room])
        remaining = list(checkpoints)
        while remaining:
            ready = [room for room in remaining if set(board.slot(room).needs) <= held]  # type: ignore[union-attr]
            if not ready:
                raise PuzzleDataError(f"{level}: stuck, no puzzle can be solved from clues {sorted(held)}")
            for room in ready:
                held |= set(board.slot(room).gives)  # type: ignore[union-attr]
                remaining.remove(room)
    if not set(board.goal_needs) <= held:
        raise PuzzleDataError(f"{level}: the goal needs {sorted(set(board.goal_needs) - held)}, which nothing gives")
    every_clue = set(board._clue_text)
    given = held
    used = set(board.goal_needs).union(*(set(slot.needs) for slot in board._slots.values()))
    if every_clue - given or every_clue - used:
        raise PuzzleDataError(f"{level}: clues never given {sorted(every_clue - given)} or never used {sorted(every_clue - used)}")
