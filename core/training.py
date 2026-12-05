"""FIELD TRAINING: a short, optional practice course that teaches the controls by doing them.

It reuses FIELD MODE on a tiny three-room map (no infected, nothing saved, no story): the player walks, enters a room, uses a
terminal, asks for a hint, solves a puzzle and reaches the exit. A coach line on the screen always names the NEXT thing to do.
It teaches movement, inspection and interaction, entering a puzzle screen, hints and submitting an answer. It is not an exam.
Survival mechanics are taught by the real levels (the infected are not part of this course).
"""

from __future__ import annotations

import settings
from core.field_states import FieldState
from core.state_manager import StateManager
from core.states import DataPaths, HeadquartersState
from mission.loader import load_mission
from puzzles.loader import build_board, read_puzzle_file

CODE = "T.0"
STEPS = ("walk", "room", "terminal", "puzzle", "exit")


class TrainingCoach:
    """Says what to do next, from what the player has already done."""

    def __init__(self) -> None:
        self._start: tuple[int, int] | None = None

    def current_step(self, state: FieldState) -> str:
        player = state.sim.player
        if self._start is None:
            self._start = state.sim.level.start
        if abs(player.tile[0] - self._start[0]) + abs(player.tile[1] - self._start[1]) < 3 and not state.visited - {"yard"}:
            return "walk"
        if "workshop" not in state.visited:
            return "room"
        if state.solved == 0 and state.sim.nearby() is None:
            return "terminal"
        if state.solved == 0:
            return "puzzle"
        return "exit"

    def line(self, state: FieldState) -> str:
        from world.simulation import SimState
        if state.sim.state is SimState.WON:
            return "TRAINING COMPLETE. You know the controls. Type back to return to the menu."
        return {
            "walk": "STEP 1 of 5: walk with w a s d. Try  d 3  to take three steps east. (run d is faster and louder; sneak d is slower and silent.)",
            "room": "STEP 2 of 5: keep walking east into the Practice Workshop. Entering a room can show a clue.",
            "terminal": "STEP 3 of 5: walk up to the terminal T until the screen says  e = use the terminal.",
            "puzzle": "STEP 4 of 5: type e to open the puzzle screen. There, type hint once, then type your answer (the note shows it).",
            "exit": "STEP 5 of 5: puzzle solved! Walk east to the exit X and type e.",
        }[self.current_step(state)]


def begin_training(manager: StateManager, paths: DataPaths) -> None:
    """Start the practice course (from the main menu). Leaves the story, the save and the score untouched."""
    mission = load_mission(settings.STORY_DIR / "training_mission.json")
    data = read_puzzle_file(settings.STORY_DIR / "training_puzzles.json")[CODE]
    manager.session = None
    state = FieldState(manager, mission, lambda: build_board(CODE, data), CODE, 0,
                       lambda: manager.switch(HeadquartersState(manager, paths)))
    state.coach = TrainingCoach()
    manager.switch(state)
