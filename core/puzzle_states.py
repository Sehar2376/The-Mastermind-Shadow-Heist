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
from core.hint_points import wallet_of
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
        self._confirm_last_hint = False  # True while a hint confirmation is open (same as hint_pending)
        self.hint_pending = False  # final update: a hint confirmation is open (OK / Cancel)
        self.hint_reveal: tuple[int, int, str, int] | None = None  # (number, of, text, points paid): the window's card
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
        self.hint_pending = False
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
        """Any command other than `hint` / `ok` cancels a pending hint confirmation (the player must ask again)."""
        self._confirm_last_hint = False
        self.hint_pending = False

    def request_hint(self) -> None:
        """Ask for the next hint. Nothing is shown or paid yet: first a confirmation explains what it costs in HINT
        POINTS (final update, 11 Dec 2026). confirm_hint() (OK) reveals and pays; cancel_hint() (Cancel) costs nothing."""
        self._confirm_last_hint = False
        self.hint_pending = False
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
        if used >= board.hint_count(room):  # every hint already bought: show the last one again, free
            self.hint_reveal = (used, board.hint_count(room), board.hint_text(room, used), 0)
            self.hint_lines = [f"You have used all {used} hints for this puzzle. Hint {used} again (free): "
                               f"{board.hint_text(room, used)}"]
            return
        wallet = wallet_of(self.manager)
        level = used + 1
        if not wallet.can_afford():
            self.notice = (f"Not enough hint points: the next hint costs {wallet.next_cost}, you have {wallet.points}. "
                           "Your points come back when you complete this level.")
            return
        self.hint_pending = True
        self._confirm_last_hint = True
        strong = " It gives almost the whole solution." if level == board.hint_count(room) else ""
        self.hint_lines = [f"TAKE HINT {level} OF {board.hint_count(room)}? It costs {wallet.next_cost} hint points "
                           f"(you have {wallet.points}). The hint after it costs {wallet.cost_after_next}.{strong} "
                           "Points come back only when you complete the level. Type ok to take it, or cancel to keep "
                           "thinking."]

    def confirm_hint(self) -> None:
        """OK on the hint confirmation: pay the hint points and show the hint."""
        if not getattr(self, "hint_pending", False):
            return
        self.hint_pending = False
        self._confirm_last_hint = False
        self._clear_messages()
        wallet = wallet_of(self.manager)
        if not wallet.can_afford():
            self.notice = f"Not enough hint points (you have {wallet.points})."
            return
        revealed = self.board.reveal_next_hint(self.room)
        if revealed is None:
            return
        number, text = revealed
        paid = wallet.spend()
        self.hint_log.record(Hint(self.hint_log.next_number, HintKind.for_puzzle_level(number), text))
        self.hint_reveal = (number, self.board.hint_count(self.room), text, paid)
        self.hint_lines = [f"HINT {number} OF {self.board.hint_count(self.room)} (-{paid} hint points, "
                           f"{wallet.points} left): {text}"]

    def cancel_hint(self) -> None:
        """Cancel on the hint confirmation: nothing is shown and nothing is paid."""
        was = getattr(self, "hint_pending", False)
        self.hint_pending = False
        self._confirm_last_hint = False
        self._clear_messages()
        if was:
            self.announcement = "Hint cancelled. No points used. Take your time."

    def dismiss_hint(self) -> None:
        """The window's GOT IT button: close the hint card (the hint stays in the hint list)."""
        self.hint_reveal = None

    def handle_action(self, action: Action) -> None:
        if action is Action.PUZZLE_HINT:
            self.request_hint()
            return
        if action is Action.CONFIRM and self.hint_pending:  # OK on the hint confirmation
            self.confirm_hint()
            return
        if action is Action.BACK and self.hint_pending:  # Cancel / Esc closes the confirmation, not the puzzle
            self.cancel_hint()
            return
        if action is Action.BACK and self.hint_reveal is not None:  # Esc on the hint card closes the card first
            self.dismiss_hint()
            return
        self._confirm_last_hint = False  # any other action cancels a pending hint confirmation
        self.hint_pending = False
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
        self.hint_reveal = None
