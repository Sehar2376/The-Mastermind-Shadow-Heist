"""A plain snapshot of everything a puzzle screen shows.

The text screen draws it with print; a Panda3D screen can draw the very same fields with widgets.
No engine, no strings tied to one front end.
"""

from __future__ import annotations

from dataclasses import dataclass

from puzzles.base import PuzzleStatus


@dataclass(frozen=True)
class PuzzleView:
    """What to show for one puzzle in one room, right now."""

    puzzle_id: str
    kind: str
    title: str
    room_name: str
    description: str
    instructions: str
    facts: tuple[str, ...]  # panel contents: wires, symbols, shelf ...
    hint: str
    relevant_clues: tuple[str, ...]  # clue texts this puzzle needs that the crew holds
    missing_clues: int  # how many needed clues are still not found
    status: PuzzleStatus
    attempts_left: int
    max_attempts: int
    penalty_minutes: int  # the lockout penalty that applies (shown on the lockout screen)
    clues_shown: bool = True  # False in normal play: the screen does not list the clues; the player reads the clue file
    clue_count: int = 0  # how many clues the crew holds in all
    diagram: tuple[str, ...] = ()  # a text picture of the panel (gears ...)
    practice_commands: tuple[tuple[str, str], ...] = ()  # free test-rig commands, if the puzzle has a rig
    hints_available: int = 0  # how many hint levels exist (0: this puzzle has none)
    hints_used: int = 0  # how many of them the player has asked for (shown NOWHERE until asked)

    @property
    def locked_by_clues(self) -> bool:
        """True when the crew has not found every clue this puzzle needs."""
        return self.missing_clues > 0

    @property
    def solved(self) -> bool:
        return self.status is PuzzleStatus.SOLVED

    @property
    def locked_out(self) -> bool:
        return self.status is PuzzleStatus.LOCKED_OUT

    @property
    def can_answer(self) -> bool:
        """True when typing an answer would count."""
        return self.status is PuzzleStatus.UNSOLVED and not self.locked_by_clues
