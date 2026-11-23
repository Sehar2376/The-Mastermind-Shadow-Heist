"""The puzzle screen: the state the player is in while solving one puzzle.

It sits on TOP of the route-planning screen (a stack push) and goes away with a pop, so the route
is exactly as it was. All the rules live in puzzles/ (PuzzleBoard); this module only connects a
board to the state machine and keeps the messages the screen shows.

Interaction flow the player meets (labels a graphical front end can use as button names):
    enter the room      a short message says an interactive puzzle is here (nothing is opened, no hint is shown)
    Inspect Puzzle      a closer look at the puzzle object (RoutePlanningState)
    Start Puzzle        opens this screen
    Submit Answer       `submit_answer(text)`
    Ask for a Hint      `request_hint()`, three levels, one at a time, only when asked, each costs points
    Return to Room      Action.BACK

A front end reads `view` (a PuzzleView) and the `notice` / `announcement` / `clue_lines` / `hint_lines` messages,
and sends: `submit_answer(text)` for typed answers, and the Actions CONFIRM, BACK, RESET_PUZZLE and PUZZLE_HINT.
Pure logic: no engine, no screen.
"""

from __future__ import annotations

from typing import Protocol

import settings
from ai.assistant import Hint, HintKind, HintLog
from core.events import Action
from core.state_manager import State, StateId, StateManager
from puzzles.base import Puzzle, PuzzleStatus
from puzzles.chain import PuzzleBoard
from puzzles.view import PuzzleView


class PuzzleParent(Protocol):
    """The screen below the puzzle (the route screen): told when the puzzle screen closes."""

    def puzzle_closed(self, room: str) -> None: ...


class PuzzleState(State):
    """Solve the puzzle in one room."""

    state_id = StateId.PUZZLE

    def __init__(self, manager: StateManager, board: PuzzleBoard, room: str, room_name: str,
                 parent: PuzzleParent | None = None, hints: HintLog | None = None) -> None:
        super().__init__(manager)
        if board.slot(room) is None:
            raise ValueError(f"no puzzle in room {room!r}")
        self.board = board
        self.room = room
        self.room_name = room_name
        self._parent = parent
        self.hint_log = hints if hints is not None else HintLog()  # the level's hint log: puzzle hints count in the score
        self._confirm_last_hint = False  # True after the warning before hint level 3
        self.notice = ""  # a problem, a refused entry or a wrong answer
        self.announcement = ""  # good news
        self.clue_lines: list[str] = []  # clues won by the last answer
        self.story_lines: list[str] = []  # what happens in the story now that the puzzle is solved
        self.hint_lines: list[str] = []  # the hint (or hint warning) just asked for; empty until the player asks
        self.practice_lines: list[str] = []  # the reply of a test rig (the gears)

    # --- What the screen shows ---------------------------------------------------------------------------
    @property
    def puzzle(self) -> Puzzle:
        return self.board.slot(self.room).puzzle  # type: ignore[union-attr]

    @property
    def view(self) -> PuzzleView:
        """A fresh snapshot for the front end."""
        puzzle = self.puzzle
        return PuzzleView(
            puzzle_id=puzzle.puzzle_id, kind=puzzle.kind, title=puzzle.title, room_name=self.room_name,
            description=puzzle.description, instructions=puzzle.instructions(), facts=puzzle.facts(),
            hint="",
            relevant_clues=self.board.needed_clue_texts(self.room) if self.manager.puzzle_assist else (),
            missing_clues=len(self.board.missing_clues(self.room)), status=puzzle.status,
            attempts_left=puzzle.attempts_left, max_attempts=puzzle.max_attempts,
            penalty_minutes=settings.PUZZLE_LOCKOUT_PENALTY_MINUTES,
            clues_shown=self.manager.puzzle_assist, clue_count=len(self.board.clues_held),
            diagram=puzzle.diagram(), practice_commands=puzzle.practice_commands(),
            hints_available=self.board.hint_count(self.room), hints_used=self.board.hint_level(self.room),
        )

    def hints_so_far(self) -> list[tuple[int, str]]:
        """The hints the player ASKED for on this puzzle: [(level, text)]. Never includes one that was not requested."""
        return [(level, self.board.hint_text(self.room, level)) for level in range(1, self.board.hint_level(self.room) + 1)]

    # --- Acting -------------------------------------------------------------------------------------------
    def submit_answer(self, text: str) -> None:
        """The player typed an answer. Sets the messages; never raises for a wrong or odd answer."""
        self._confirm_last_hint = False
        self._clear_messages()
        rig = self.puzzle.practice(text)
        if rig is not None:  # a test-rig command, not an answer: free, no attempt used, nothing submitted
            self.practice_lines = [rig]
            return
        outcome = self.board.attempt(self.room, text)
        result = outcome.result
        if outcome.new_clues:
            self.clue_lines = list(self.board.describe_new_clues(outcome.new_clues, self.manager.puzzle_assist))
        if result.correct and result.counted:
            story = self.puzzle.success
            self.announcement = "CORRECT! " + (story + " " if story else "") + \
                f"Puzzle solved ({self.board.solved_count} of {self.board.total})."
            self.story_lines = list(self.puzzle.story)
        elif result.correct:  # submitted to a puzzle that was already solved
            self.announcement = "This puzzle is already solved."
        elif result.status is PuzzleStatus.LOCKED_OUT and result.counted:
            self.notice = (f"WRONG. The puzzle locks out! {outcome.penalty_minutes} minutes are added to your time. "
                           "Type reset to try again.")
            self.story_lines = list(self.puzzle.lockout_story)  # what the building does about it
            self._add_feedback(text)
        elif result.counted:
            self.notice = f"WRONG. {result.attempts_left} of {self.puzzle.max_attempts} attempts left."
            self._add_feedback(text)
        else:
            self.notice = result.message  # refused: locked, locked out or a badly typed entry (costs nothing)

    def _add_feedback(self, text: str) -> None:
        feedback = self.puzzle.feedback_for(text)
        if feedback:
            self.notice += " " + feedback

    def cancel_hint_warning(self) -> None:
        """Any command other than `hint` cancels a pending hint-3 warning (the player must ask again)."""
        self._confirm_last_hint = False

    def request_hint(self) -> None:
        """Ask for the next hint. Level 1 and 2 are given at once; level 3 first shows a warning and needs a second request."""
        previous_confirm, self._confirm_last_hint = self._confirm_last_hint, False
        self._clear_messages()
        board, room = self.board, self.room
        if self.puzzle.solved:
            self.notice = "This puzzle is already solved. No hint needed."
            return
        if board.hint_count(room) == 0:
            self.notice = "There is no hint for this puzzle."
            return
        if board.is_locked(room):
            self.notice = "This puzzle is still locked. A hint cannot open it: find the missing clue first. (No hint was used.)"
            return
        used = board.hint_level(room)
        if used >= board.hint_count(room):
            self.hint_lines = [f"You have used all {used} hints for this puzzle. Hint {used} again (free): "
                               f"{board.hint_text(room, used)}"]
            return
        level = used + 1
        if level == board.hint_count(room) and not previous_confirm:
            cost = settings.PUZZLE_HINT_COSTS[level - 1]
            self._confirm_last_hint = True
            self.hint_lines = [f"WARNING: hint {level} of {level} gives almost the whole solution and costs {cost} points. "
                               "Type hint again to read it, or keep trying without it."]
            return
        revealed = board.reveal_next_hint(room)
        assert revealed is not None
        number, text = revealed
        hint = self.hint_log.record(Hint(self.hint_log.next_number, HintKind.for_puzzle_level(number), text))
        self.hint_lines = [f"HINT {number} OF {board.hint_count(room)} (-{hint.cost} points): {text}"]

    def handle_action(self, action: Action) -> None:
        if action is Action.PUZZLE_HINT:
            self.request_hint()
            return
        self._confirm_last_hint = False  # any other action cancels a pending hint-3 warning
        if action is Action.RESET_PUZZLE:
            self._reset()
        elif action is Action.BACK:
            self._close()
        elif action is Action.CONFIRM:
            if self.puzzle.solved:
                self._close()
            elif self.puzzle.status is PuzzleStatus.LOCKED_OUT:
                self._clear_messages()
                self.notice = "The puzzle is locked out. Type reset to try again."
            else:
                self._clear_messages()
                self.notice = "Type your answer (or: submit <answer>) and press Enter. Type return to go back to the room."

    def _reset(self) -> None:
        self._clear_messages()
        if self.puzzle.status is PuzzleStatus.LOCKED_OUT:
            self.board.end_lockout(self.room)
            self.announcement = f"The lock resets. You have {self.puzzle.max_attempts} attempts again."
        else:
            self.notice = "There is no lockout to reset."

    def _close(self) -> None:
        self.manager.pop()
        if self._parent is not None:
            self._parent.puzzle_closed(self.room)

    def _clear_messages(self) -> None:
        self.notice = ""
        self.announcement = ""
        self.clue_lines = []
        self.story_lines = []
        self.hint_lines = []
        self.practice_lines = []
