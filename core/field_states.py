"""FIELD MODE: the player really moves on a grid map, infected patrol it, and terminals open the real puzzles.

The level map is built from the campaign level's own rooms and paths (world/levelgen.py), the puzzles are the level's own
PuzzleBoard (clues, three-level hints and scoring penalties included), and the rules to clear the level match route
mode: visit every checkpoint room, solve every puzzle, then use the exit.

FIELD MODE is a TESTING / developer start (from Level Select): finishing a level here never touches the campaign
progress or the save file. The route-planning game stays the main campaign.

This state holds no drawing code. A front end (the text screen or Panda3D) reads `sim`, `messages` and the helpers
below, and sends: `move`, `wait`, `interact`, and the Actions PAUSE, FIELD_RESTART, INTERACT and BACK.
Pure logic: no engine, no screen.
"""

from __future__ import annotations

from collections.abc import Callable

from ai.assistant import HintLog
from core.events import Action
from core.puzzle_states import PuzzleState
from core.state_manager import State, StateId, StateManager
from mission.models import Mission
from puzzles.chain import PuzzleBoard
from world.camera import Camera
from world.levelgen import build_level
from world.simulation import FieldSimulation, SimState

DIRECTIONS = {"w": (0.0, -1.0), "s": (0.0, 1.0), "a": (-1.0, 0.0), "d": (1.0, 0.0),
              "north": (0.0, -1.0), "south": (0.0, 1.0), "west": (-1.0, 0.0), "east": (1.0, 0.0)}
STEP_SECONDS = 0.4  # one typed step in the text screen moves the player for this long


class FieldState(State):
    """Play one campaign level on the grid."""

    state_id = StateId.FIELD

    def __init__(self, manager: StateManager, mission: Mission, board_factory: Callable[[], PuzzleBoard], level_code: str,
                 enemy_count: int, on_leave: Callable[[], None], seed: int = 1,
                 on_complete: Callable[[FieldState], None] | None = None) -> None:
        super().__init__(manager)
        # on_complete: the STORY campaign's next step (score + continue_story) when the exit is used with everything
        # done. None = testing field mode (the level just reports LEVEL CLEAR).
        self._on_complete = on_complete
        self.elapsed = 0.0  # real seconds played in this attempt (the 3D campaign scores with it)
        self.room_notes: dict[str, list[str]] = {}  # room id -> what was read there (story, clues): inspectable documents
        self.mission, self.level_code, self._board_factory = mission, level_code, board_factory
        self._enemy_count, self._on_leave, self._seed = enemy_count, on_leave, seed
        self.camera = Camera(60, 15)
        self.coach = None  # a TrainingCoach in the practice course, else None
        self.messages: list[str] = []
        self.clue_lines: list[str] = []
        self.sim: FieldSimulation
        self.board: PuzzleBoard
        self.hints = HintLog()
        self.visited: set[str] = set()
        self.current_room: str | None = None
        self._start_fresh()

    def _start_fresh(self) -> None:
        self.board = self._board_factory()
        self.hints = HintLog()
        level = build_level(self.mission, self.board.rooms, self._enemy_count)
        self.sim = FieldSimulation(level, self._seed)
        self.visited = set()
        self.current_room = None
        self.elapsed = 0.0
        self.room_notes = {}
        self.messages = [f"{self.mission.title}: {self.mission.objective_text()}"]
        self.clue_lines = []
        self._enter_room_if_new()

    # ----- progress ---------------------------------------------------------------------------------------
    @property
    def solved(self) -> int:
        return self.board.solved_count

    @property
    def total_puzzles(self) -> int:
        return self.board.total

    def remaining_checkpoints(self) -> list[str]:
        return [c for c in self.mission.checkpoints if c not in self.visited]

    @property
    def can_exit(self) -> bool:
        return self.solved == self.total_puzzles and not self.remaining_checkpoints()

    # ----- acting -----------------------------------------------------------------------------------------
    def move(self, direction: tuple[float, float], seconds: float = STEP_SECONDS, mode: str | None = None) -> None:
        """Walk (or run, or sneak) in a direction for a while. Does nothing while paused, caught or finished."""
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        self.messages, self.clue_lines = [], []
        self.sim.advance(seconds, direction, mode)
        self._enter_room_if_new()
        self._report_danger()

    def tick(self, seconds: float, direction: tuple[float, float], mode: str = "walk") -> None:
        """A real-time frame (the graphical front end): advance the world and keep the last few messages."""
        if self.sim.state is not SimState.RUNNING:
            return
        before = self.current_room
        self.elapsed += seconds
        self.sim.advance(seconds, direction, mode)
        self._enter_room_if_new()
        if self.current_room != before:
            self.messages = self.messages[-4:]
        self._report_danger()
        self.messages = self.messages[-4:]

    def wait(self, seconds: float = 0.5) -> None:
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        self.messages, self.clue_lines = [], []
        self.sim.advance(seconds)
        self._report_danger()

    def interact(self) -> None:
        """Use what is next to the player: a terminal opens its puzzle, the exit ends the level if everything is done."""
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        found = self.sim.nearby()
        self.messages, self.clue_lines = [], []
        if found is None:
            self._say("There is nothing here to use. Walk up to a terminal (T) or the exit (X).")
        elif found[0] == "terminal":
            room = found[1]
            assert room is not None
            slot = self.board.slot(room)
            if slot is not None and slot.puzzle.solved:
                self._say("This terminal is already solved.")
                return
            self.sim.pause()  # the world waits while the puzzle screen is open
            self.manager.push(PuzzleState(self.manager, self.board, room, self.mission.name_of(room), self, self.hints))
        elif not self.can_exit:
            needs = []
            if self.solved < self.total_puzzles:
                needs.append(f"solve every puzzle ({self.solved} of {self.total_puzzles} done)")
            if self.remaining_checkpoints():
                needs.append("visit " + ", ".join(self.mission.name_of(c) for c in self.remaining_checkpoints()))
            self._say("The exit is sealed. You still need to " + " and ".join(needs) + ".")
        else:
            self.sim.win()
            if self._on_complete is not None:
                self._say("LEVEL CLEAR. You reached the exit with every puzzle solved.")
                self._on_complete(self)
            else:
                self._say("LEVEL CLEAR (field mode). You reached the exit with every puzzle solved.")

    def puzzle_closed(self, room: str) -> None:
        """The puzzle screen was closed: the world runs again."""
        self.sim.resume()
        slot = self.board.slot(room)
        if slot is not None and slot.puzzle.solved:
            self._say(f"Puzzle solved ({self.solved} of {self.total_puzzles}).")

    def handle_action(self, action: Action) -> None:
        if action is Action.PAUSE:
            if self.sim.state is SimState.PAUSED:
                self.sim.resume()
                self._say("Resumed.")
            else:
                self.sim.pause()
                self._say("Paused. The world is frozen. Type pause again to resume.")
        elif action is Action.FIELD_RESTART:
            self._start_fresh()
            self._say("The level restarted from the beginning.")
        elif action is Action.INTERACT:
            self.interact()
        elif action is Action.BACK:
            self._on_leave()

    # ----- messages ---------------------------------------------------------------------------------------
    def _say(self, text: str) -> None:
        self.messages.append(text)

    def _stopped_reason(self) -> str:
        return {SimState.PAUSED: "The game is paused. Type pause to resume.",
                SimState.CAUGHT: "You were caught. Type restart to try again, or back to leave.",
                SimState.WON: "The level is cleared. Type restart to play again, or back to leave."}[self.sim.state]

    def _enter_room_if_new(self) -> None:
        room = self.sim.room_at(self.sim.player.tile)
        if room is None or room == self.current_room:
            return
        self.current_room = room
        if room in self.visited:
            return
        self.visited.add(room)
        self.clue_lines = list(self.board.describe_new_clues(self.board.visit(room), self.manager.puzzle_assist))
        self.messages += list(self.mission.arrival_lines(room))
        self.room_notes[room] = list(self.mission.arrival_lines(room)) + list(self.clue_lines)
        self._say(f"You enter {self.mission.name_of(room)}.")
        slot = self.board.slot(room)
        if slot is not None and not slot.puzzle.solved:
            self._say(f"An interactive puzzle is here: {slot.puzzle.title}. Walk up to the terminal (T) and use it.")

    def _report_danger(self) -> None:
        if self.sim.state is SimState.CAUGHT:
            self._say(f"CAUGHT by {self.sim.caught_by}. Type restart to try again.")
            return
        chasing = [e for e in self.sim.enemies if e.state.name in ("CHASE", "ATTACK")]
        if chasing:
            self._say(f"DANGER: {len(chasing)} infected {'is' if len(chasing) == 1 else 'are'} after you!")
