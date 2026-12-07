"""Game state manager: a stack of screens such as the menu, team selection and the map.

Pure logic: this module never imports a game engine.

Only the TOP state receives actions and updates. Pushing a Paused screen on top of
the mission (Phase 5) therefore freezes it automatically, and popping it
resumes exactly where it stopped.

Changes requested by states (push, pop, switch, reset) are queued and applied
after the current handler returns. This avoids changing the stack while a
state is still running.

Data structures: the state stack is our own ds.Stack (push and pop are O(1)),
and the queued changes wait in our own ds.Queue (enqueue and dequeue are O(1)).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto

import settings

from core.errors import StateError
from core.events import Action
from core.logging_config import get_logger
from core.rng import GameRandom
from ds.queue import Queue
from ds.stack import Stack
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import Campaign
from story.session import CampaignSession

logger = get_logger("state")


class StateId(Enum):
    """Identifier for each kind of game state."""

    WELCOME = auto()  # the title screen shown at launch
    LEAD_SELECTION = auto()  # story: choose Emma or Ryan
    FIELD = auto()  # moving on the grid map with infected enemies (field mode)
    LEVEL_SELECT = auto()  # TESTING: pick any level and start there
    TEST_LEVEL_DONE = auto()  # TESTING: a test level was completed; replay, next or back to the list
    SYNDROME_FILE = auto()  # the Hollow Syndrome progression panel
    TECH_CHART = auto()  # the Logic and Technology chart (optional, for the project demonstration)
    COLLECTION = auto()  # Delivery A: the character collection
    CUTSCENE = auto()  # story: a scene of narration and dialogue
    TUTORIAL = auto()  # Phase 2: the animated first-time tutorial (replaces "have you played before?")
    DEMO_FIRST_TIME = auto()  # the old "have you played before?", kept only for the automatic text demos
    HEADQUARTERS = auto()  # main menu
    INSTRUCTIONS = auto()
    TEAM_SELECTION = auto()
    MISSION_BRIEFING = auto()
    ROUTE_PLANNING = auto()  # the player builds their own route
    PUZZLE = auto()  # a puzzle in a room (story levels)
    ROUTE_REVIEW = auto()  # the player's route compared with the assistant's best
    PLAN_CONFIRMED = auto()  # temporary end of Phase 4; the mission itself arrives in Phase 5


class State(ABC):
    """Base class for one game state (one screen or mode)."""

    state_id: StateId
    is_overlay: bool = False  # True: the state below is still drawn underneath

    def __init__(self, manager: StateManager) -> None:
        self.manager = manager

    def on_enter(self) -> None:
        """Called once when the state becomes part of the stack."""

    def on_exit(self) -> None:
        """Called once when the state leaves the stack."""

    @abstractmethod
    def handle_action(self, action: Action) -> None:
        """React to one player action."""

    def update(self, dt: float) -> None:
        """Advance logic by dt seconds (a fixed slice). Default: do nothing."""


class _CommandKind(Enum):
    PUSH = auto()
    POP = auto()
    SWITCH = auto()
    RESET = auto()


@dataclass(frozen=True)
class _Command:
    """One queued stack change."""

    kind: _CommandKind
    state: State | None = None


class StateManager:
    """Owns the state stack and applies queued changes safely."""

    def __init__(self, rng: GameRandom | None = None, profile: PlayerProfile | None = None,
                 campaign: Campaign | None = None, puzzles_required: bool = False,
                 campaign_save: CampaignSave | None = None, puzzle_assist: bool = False) -> None:
        # One seeded random source shared by every system, so a run is reproducible.
        self.rng = rng if rng is not None else GameRandom(settings.DEFAULT_SEED)
        self.campaign = campaign  # the story, or None for the classic game
        # True: a story level cannot be finished until its puzzles are solved (the real game). False: the
        # puzzles can be played but the route may be finished without them (the older behaviour, kept for tests).
        self.puzzles_required = puzzles_required
        self.campaign_save = campaign_save if campaign_save is not None else CampaignSave()  # story progress (memory only by default)
        # Phase 1 upgrade: Player Mode (False, the default every time the game starts) shows only what a player needs;
        # Developer Mode (True, switched on from the top corner of the menus) also shows every character, every level,
        # the whole story, the test tools and Auto-Play. It never changes the saved game.
        self.dev_mode = False
        self.field_campaign = False  # True: story levels are walked in 3D (the Panda3D window sets it); False: route planner
        # False (normal play): a clue is announced by its title only and a puzzle screen does not list the clues it
        # needs; the player reads the clue file (`clues`) and works out what matters. True (the automatic demo,
        # practice and tests): the clue text is shown when found and on the puzzle screen.
        self.puzzle_assist = puzzle_assist
        self.session: CampaignSession | None = None  # the current playthrough of the story
        self.story_finished = False  # True once a playthrough has reached THE END
        self.profile = profile if profile is not None else PlayerProfile()  # welcome + one-time tips (memory only by default)
        self._stack: Stack[State] = Stack()
        self._pending: Queue[_Command] = Queue()
        self._quit_requested = False

    # --- Read-only information ---------------------------------------------
    @property
    def current(self) -> State | None:
        """The top state, or None if the stack is empty."""
        return None if self._stack.is_empty() else self._stack.peek()

    @property
    def depth(self) -> int:
        """Number of states on the stack."""
        return len(self._stack)

    @property
    def should_quit(self) -> bool:
        """True once the game has been asked to close."""
        return self._quit_requested

    def visible_states(self) -> list[State]:
        """States to draw, bottom first.

        Walks the stack from the top down while each state is an overlay, so a
        pop-up is drawn on top of the screen below it.
        Time: O(k) where k is the number of visible states (at most the depth).
        """
        visible: list[State] = []
        for state in self._stack:  # the stack iterates top first
            visible.append(state)
            if not state.is_overlay:
                break
        visible.reverse()
        return visible

    # --- Requests (queued, applied by apply_pending) ------------------------
    def push(self, state: State) -> None:
        """Put a state on top of the stack."""
        self._pending.enqueue(_Command(_CommandKind.PUSH, state))

    def pop(self) -> None:
        """Remove the top state."""
        self._pending.enqueue(_Command(_CommandKind.POP))

    def switch(self, state: State) -> None:
        """Replace the top state with another one."""
        self._pending.enqueue(_Command(_CommandKind.SWITCH, state))

    def reset(self, state: State) -> None:
        """Clear the whole stack, then push one state."""
        self._pending.enqueue(_Command(_CommandKind.RESET, state))

    def request_quit(self) -> None:
        """Ask the main loop to stop."""
        if not self._quit_requested:
            logger.info("Quit requested.")
        self._quit_requested = True

    # --- Per-frame entry points --------------------------------------------
    def handle_action(self, action: Action) -> None:
        """Send an action to the top state, then apply queued changes."""
        top = self.current
        if top is not None:
            top.handle_action(action)
        self.apply_pending()

    def update(self, dt: float) -> None:
        """Run one fixed update on the top state, then apply queued changes."""
        top = self.current
        if top is not None:
            top.update(dt)
        self.apply_pending()

    def apply_pending(self) -> None:
        """Apply every queued change, including ones queued by on_enter."""
        while not self._pending.is_empty():
            self._execute(self._pending.dequeue())

    # --- Internals -----------------------------------------------------------
    def _execute(self, command: _Command) -> None:
        kind = command.kind
        if kind is _CommandKind.POP:
            self._leave_top()
            return

        if command.state is None:
            raise StateError(f"{kind.name} needs a state but none was given.")

        if kind is _CommandKind.PUSH:
            self._enter(command.state)
        elif kind is _CommandKind.SWITCH:
            self._leave_top()
            self._enter(command.state)
        elif kind is _CommandKind.RESET:
            while not self._stack.is_empty():
                self._leave_top()
            self._enter(command.state)

    def _enter(self, state: State) -> None:
        self._stack.push(state)
        logger.info("Enter %s (stack depth %d)", state.state_id.name, len(self._stack))
        state.on_enter()

    def _leave_top(self) -> None:
        if self._stack.is_empty():
            logger.warning("Tried to leave a state but the stack is empty.")
            return
        state = self._stack.pop()
        logger.info("Leave %s (stack depth %d)", state.state_id.name, len(self._stack))
        state.on_exit()
