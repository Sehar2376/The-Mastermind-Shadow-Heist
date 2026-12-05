"""The base class every puzzle shares.

A puzzle is a small state machine: UNSOLVED -> SOLVED, or UNSOLVED -> LOCKED_OUT after too
many wrong answers. The crew can try again only after the game applies the lockout penalty
(`reset_after_lockout`). Malformed input (for example letters on a keypad) is refused WITHOUT
costing an attempt, because a typo is not a wrong guess.

Pure logic: no engine, no screen. A subclass only has to say what a correct answer is.

Cost: every operation here is O(1); a subclass check is O(length of the answer).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar

import settings
from core.errors import PuzzleDataError


class PuzzleStatus(Enum):
    """Where a puzzle stands."""

    UNSOLVED = "unsolved"
    SOLVED = "solved"
    LOCKED_OUT = "locked_out"


@dataclass(frozen=True)
class AttemptResult:
    """What happened when the crew submitted an answer."""

    correct: bool  # True only when the puzzle is solved (now or earlier)
    status: PuzzleStatus
    attempts_left: int
    counted: bool  # False when the input was refused and no attempt was used
    message: str


def read_text(spec: dict[str, Any], key: str, where: str, *, required: bool = True, default: str = "",
              strip: bool = True) -> str:
    """Read one short text field from a puzzle spec, or raise PuzzleDataError. `strip=False` keeps edge spaces (a joiner)."""
    value = spec.get(key, None)
    if value is None:
        if required:
            raise PuzzleDataError(f"{where}: missing '{key}'")
        return default
    if not isinstance(value, str) or (required and not value.strip()):
        raise PuzzleDataError(f"{where}: '{key}' must be a non-empty text")
    if len(value) > settings.PUZZLE_MAX_TEXT:
        raise PuzzleDataError(f"{where}: '{key}' is longer than {settings.PUZZLE_MAX_TEXT} characters")
    return value.strip() if strip else value


def read_lines(spec: dict[str, Any], key: str, where: str) -> tuple[str, ...]:
    """Read an optional list of 1 to 6 story lines (each up to 400 characters) from a puzzle spec."""
    value = spec.get(key)
    if value is None:
        return ()
    if (not isinstance(value, list) or not 1 <= len(value) <= 6
            or not all(isinstance(line, str) and line.strip() and len(line) <= 400 for line in value)):
        raise PuzzleDataError(f"{where}: '{key}' must be 1 to 6 text lines of at most 400 characters")
    return tuple(line.strip() for line in value)


def read_hints(spec: dict[str, Any], where: str) -> tuple[str, ...]:
    """The three progressive hints of a puzzle: () when there are none, else exactly three different texts."""
    value = spec.get("hints")
    if value is None:
        return ()
    if (not isinstance(value, list) or len(value) != settings.PUZZLE_HINT_LEVELS
            or not all(isinstance(h, str) and h.strip() and len(h) <= 600 for h in value)
            or len({h.strip().casefold() for h in value}) != len(value)):
        raise PuzzleDataError(f"{where}: 'hints' must be exactly {settings.PUZZLE_HINT_LEVELS} different texts")
    return tuple(h.strip() for h in value)


def read_int(spec: dict[str, Any], key: str, where: str, default: int, low: int, high: int) -> int:
    """Read one whole number from a puzzle spec (booleans are refused), or raise PuzzleDataError."""
    value = spec.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise PuzzleDataError(f"{where}: '{key}' must be a whole number from {low} to {high}")
    return value


class Puzzle(ABC):
    """One puzzle in one room. Subclasses set `kind` and implement `_format_problem` and `_is_correct`."""

    kind: ClassVar[str] = ""

    def __init__(
        self,
        puzzle_id: str,
        title: str,
        *,
        max_attempts: int = settings.PUZZLE_MAX_ATTEMPTS,
        minutes: int = settings.PUZZLE_DEFAULT_MINUTES,
        hint: str = "",
        description: str = "",
        success: str = "",
        story: tuple[str, ...] = (),
        lockout: tuple[str, ...] = (),
        hints: tuple[str, ...] = (),
    ) -> None:
        if not puzzle_id.strip() or not title.strip():
            raise PuzzleDataError("a puzzle needs an id and a title")
        if max_attempts < 1:
            raise PuzzleDataError(f"{puzzle_id}: max_attempts must be at least 1")
        if minutes < 0:
            raise PuzzleDataError(f"{puzzle_id}: minutes cannot be negative")
        self.puzzle_id = puzzle_id.strip()
        self.title = title.strip()
        self.max_attempts = max_attempts
        self.minutes = minutes
        self.hint = hint.strip()
        self.description = description.strip()  # the scene: what the crew sees (story text)
        self.success = success.strip()  # one short line told when the puzzle is solved
        self.story = tuple(story)  # story lines (radio calls, discoveries) told only AFTER the puzzle is solved
        self.lockout_story = tuple(lockout)  # what the building does when the puzzle locks out (the story's consequence)
        self.hints = tuple(hints)  # three progressive hints, shown only when the player asks (see PuzzleBoard.reveal_hint)
        self._attempts_used = 0
        self._status = PuzzleStatus.UNSOLVED

    # ----- state -----------------------------------------------------------------
    @property
    def status(self) -> PuzzleStatus:
        return self._status

    @property
    def solved(self) -> bool:
        return self._status is PuzzleStatus.SOLVED

    @property
    def attempts_left(self) -> int:
        return self.max_attempts - self._attempts_used

    # ----- what a subclass provides ------------------------------------------------
    @abstractmethod
    def _format_problem(self, answer: str) -> str | None:
        """Return why `answer` is not even a valid entry, or None. A refused entry costs no attempt."""

    @abstractmethod
    def _is_correct(self, answer: str) -> bool:
        """Return True when a well-formed `answer` solves the puzzle."""

    def instructions(self) -> str:
        """How to type an answer to this puzzle, in one or two plain sentences. Subclasses override this."""
        return "Type your answer."

    def facts(self) -> tuple[str, ...]:
        """Plain lines of what is on the panel (wires, symbols, shelf ...). Subclasses override this; default: none."""
        return ()

    def diagram(self) -> tuple[str, ...]:
        """A picture of the puzzle as plain text lines (a front end may draw it with graphics instead). Default: none."""
        return ()

    def practice(self, text: str) -> str | None:
        """A puzzle may have a free test rig (the gears). Return the rig's reply when `text` is a rig command, else None."""
        return None

    def practice_commands(self) -> tuple[tuple[str, str], ...]:
        """(command, meaning) of the rig commands, for the controls list. Default: none."""
        return ()

    def feedback_for(self, answer: str) -> str:
        """After a WRONG answer: what the answer would have done, without giving the solution. Default: nothing."""
        return ""

    @abstractmethod
    def solution(self) -> str:
        """The canonical correct answer, typed the way a player would type it (for tests, demos and hints)."""

    # ----- the one public action -----------------------------------------------------
    def submit(self, answer: str) -> AttemptResult:
        """Try an answer. Never raises for a wrong answer; read the returned AttemptResult."""
        if self._status is PuzzleStatus.SOLVED:
            return self._result(True, False, "Already solved.")
        if self._status is PuzzleStatus.LOCKED_OUT:
            return self._result(False, False, "Locked out. Wait for the lockout to end.")
        problem = self._format_problem(answer)
        if problem is not None:
            return self._result(False, False, problem)
        if self._is_correct(answer):
            self._status = PuzzleStatus.SOLVED
            return self._result(True, True, "Correct.")
        self._attempts_used += 1
        if self._attempts_used >= self.max_attempts:
            self._status = PuzzleStatus.LOCKED_OUT
            return self._result(False, True, "Wrong. The puzzle locks out.")
        return self._result(False, True, f"Wrong. {self.attempts_left} attempt(s) left.")

    def reset_after_lockout(self) -> None:
        """End a lockout: the crew may try again with a full set of attempts. A solved puzzle stays solved."""
        if self._status is PuzzleStatus.LOCKED_OUT:
            self._status = PuzzleStatus.UNSOLVED
            self._attempts_used = 0

    def _result(self, correct: bool, counted: bool, message: str) -> AttemptResult:
        return AttemptResult(correct, self._status, self.attempts_left, counted, message)

    # ----- loading -------------------------------------------------------------------
    @classmethod
    def _common(cls, spec: dict[str, Any], where: str) -> dict[str, Any]:
        """The keyword arguments every puzzle spec can carry."""
        return {
            "max_attempts": read_int(spec, "max_attempts", where, settings.PUZZLE_MAX_ATTEMPTS, 1, 10),
            "minutes": read_int(spec, "minutes", where, settings.PUZZLE_DEFAULT_MINUTES, 0, 30),
            "hint": read_text(spec, "hint", where, required=False),
            "description": read_text(spec, "description", where, required=False),
            "success": read_text(spec, "success", where, required=False),
            "story": read_lines(spec, "story", where),
            "lockout": read_lines(spec, "lockout", where),
            "hints": read_hints(spec, where),
        }

    @classmethod
    @abstractmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> Puzzle:
        """Build this puzzle from a JSON-style dict. `where` names the file or level for error messages."""
