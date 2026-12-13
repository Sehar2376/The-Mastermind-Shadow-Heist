"""The game states of the planning phase.

Flow:  Headquarters -> Team selection -> Mission briefing -> Route planning
       (the PLAYER builds the route) -> Route review (compared with the
       assistant's best route, with a score) -> Plan confirmed.
       BACK goes one step back, except after submitting a route.
       The mission itself and its puzzles arrive in Phase 5.

The assistant never acts on its own: hints appear only when the player asks,
and every hint is counted in a HintLog that lives for the whole game.

Pure logic: these classes know nothing about any engine. A drawing layer (the
text screen now, Panda3D from Phase 4B) reads their public properties and sends
Actions back. Every screen change goes through the state manager.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import settings
from core.errors import MissionDataError
from core.events import Action
from core.logging_config import get_logger
from core.puzzle_states import PuzzleState
from core.state_manager import State, StateId, StateManager
from mission.characters import Character, Roster
from mission.loader import load_mission, load_roster
from ai.assistant import Hint, HintLog, RouteAssistant
from mission.mission_graph import MissionGraph
from mission.models import Mission
from mission.route_builder import PlayerRoute, StepResult
from mission.route_planner import (ALL_ALGORITHMS, RouteAlgorithm, RoutePlan, RouteRequest,
                                   compare_algorithms)
from mission.scoring import RouteScore, score_route
from mission.team import CoverageReport, TeamSelection, ToggleResult
from puzzles.base import PuzzleStatus
from puzzles.chain import PuzzleBoard
from story.briefing import Tab, build_tabs

logger = get_logger("states")


def _test_action(state: State, action: Action) -> None:
    """TESTING only: restart the level, or go back to the level selection. Refused outside test mode."""
    session = state.manager.session
    if session is None or not session.test_mode:
        state.notice = "That command only exists in the testing mode (Level Select)."  # type: ignore[attr-defined]
        return
    from core.extra_states import test_back_to_selection, test_restart  # local import: builds on this module
    paths = state._paths  # type: ignore[attr-defined]
    if action is Action.TEST_RESTART:
        test_restart(state.manager, paths)
    else:
        test_back_to_selection(state.manager, paths)


@dataclass(frozen=True)
class DataPaths:
    """Where the data files are. Screens pass this along so BACK can reload them."""

    mission: Path | str = settings.DEFAULT_MISSION_PATH
    roster: Path | str = settings.CHARACTERS_FILE


@dataclass(frozen=True)
class MenuOption:
    """One selectable line in a menu."""

    label: str
    on_select: Callable[[], None]


class OptionsState(State):
    """A state that shows a title and a vertical list of options.

    Up/Down moves the selection (wrapping around). Confirm runs the option.
    """

    def __init__(self, manager: StateManager, title: str, subtitle: str = "") -> None:
        super().__init__(manager)
        self.title = title
        self.subtitle = subtitle
        self.notice = ""  # a message for the player, such as an error
        self._options: list[MenuOption] = []
        self._selected = 0

    @property
    def options(self) -> tuple[MenuOption, ...]:
        """The menu options, in display order."""
        return tuple(self._options)

    @property
    def selected_index(self) -> int:
        """Index of the highlighted option."""
        return self._selected

    def on_enter(self) -> None:
        self._selected = 0

    def move_cursor_to(self, index: int) -> bool:
        """Put the highlight on option `index` (0-based). False, and no change, if there is no such option."""
        if not 0 <= index < len(self._options):
            return False
        self._selected = index
        return True

    def handle_action(self, action: Action) -> None:
        if not self._options:
            return
        if action in (Action.NAV_UP, Action.NAV_LEFT):
            self._selected = (self._selected - 1) % len(self._options)
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT):
            self._selected = (self._selected + 1) % len(self._options)
        elif action is Action.CONFIRM:
            self._options[self._selected].on_select()


class WelcomeState(State):
    """The title screen at launch. Any confirm moves on.

    A returning player goes straight to the main menu. A new player (Phase 2) sees the animated tutorial in the 3D
    game (TutorialState), or the HOW TO PLAY guide in the text game, then the main menu. The old "Have you played
    before?" question is gone.
    """

    state_id = StateId.WELCOME

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager)
        self._paths = paths
        story = manager.campaign
        self.title = story.title if story else settings.TITLE
        self.tagline = story.tagline if story else settings.TAGLINE
        self.subtitle = settings.SUBTITLE if story else ""  # the storyline title (THE LAST FORMULA)
        self.lines = settings.TEXT_STORY_WELCOME_LINES if story else settings.TEXT_WELCOME_LINES
        self.prompt = settings.TEXT_WELCOME_PROMPT

    def handle_action(self, action: Action) -> None:
        if action is not Action.CONFIRM:
            return
        if getattr(self.manager, "cinematic_tutorial", False) and self.manager.campaign is not None \
                and getattr(self.manager, "play_tutorial_every_launch", False) \
                and not getattr(self.manager, "demo_mode", False):
            # final update (11 Dec 2026): the 3D window plays the How-to-Play tutorial on EVERY launch (SKIP goes on
            # to the main menu; a skip is not remembered)
            self.manager.switch(TutorialState(self.manager, self._paths))
        elif self.manager.profile.intro_seen:
            self.manager.switch(HeadquartersState(self.manager, self._paths))
        elif getattr(self.manager, "demo_mode", False):
            # the automatic text demos (--demo) must print exactly what they always printed: only they keep the old
            # question screen; a player never sees it
            self.manager.switch(DemoFirstTimeState(self.manager, self._paths))
        elif getattr(self.manager, "cinematic_tutorial", False) and self.manager.campaign is not None:
            self.manager.switch(TutorialState(self.manager, self._paths))  # the 3D game: the animated tutorial
        else:
            self.manager.profile.mark_intro_seen()
            self.manager.switch(InstructionsState(self.manager, self._paths))  # the text game: the guide, then the menu


class DemoFirstTimeState(OptionsState):
    """The original "Have you played before?" screen, kept ONLY so the automatic text demos (--demo, --classic --demo)
    stay byte-for-byte the same as the original game (tests/test_classic_demo_preserved.py). Players never see it:
    a new player gets the animated tutorial (3D) or the HOW TO PLAY guide (text)."""

    state_id = StateId.DEMO_FIRST_TIME

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager, "Welcome" if manager.campaign else "Welcome, Professor", "Have you played before?")
        self._paths = paths
        self._options = [
            MenuOption("First time - show me how it works", self._new_player),
            MenuOption("I have played before", self._returning_player),
        ]

    def _new_player(self) -> None:
        self.manager.profile.mark_intro_seen()
        self.manager.switch(InstructionsState(self.manager, self._paths))

    def _returning_player(self) -> None:
        self.manager.profile.mark_intro_seen()
        self.manager.switch(HeadquartersState(self.manager, self._paths))


class TutorialState(State):
    """Phase 2: the animated first-time tutorial (drawn and played by ui/tutorial.py in the 3D window).

    The window plays it on a throw-away sandbox and calls finish() when it ends or is skipped: the player is then
    marked as having seen the introduction and goes to the main menu. `replay` is True when it was chosen from the
    main menu (WATCH TUTORIAL). In a text window there is nothing to animate: Enter (or Back) simply finishes it."""

    state_id = StateId.TUTORIAL

    def __init__(self, manager: StateManager, paths: DataPaths, replay: bool = False) -> None:
        super().__init__(manager)
        self._paths = paths
        self.replay = replay
        self.lines = settings.TEXT_STORY_INSTRUCTIONS if manager.campaign else settings.TEXT_INSTRUCTIONS
        self.done = False

    def finish(self) -> None:
        if self.done:
            return
        self.done = True
        self.manager.profile.mark_intro_seen()
        self.manager.switch(HeadquartersState(self.manager, self._paths))

    def handle_action(self, action: Action) -> None:
        if action in (Action.BACK, Action.CONFIRM):
            self.finish()


class HeadquartersState(OptionsState):
    """The main menu, in the Mastermind's headquarters."""

    state_id = StateId.HEADQUARTERS

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        story = manager.campaign
        super().__init__(manager, story.title if story else settings.TITLE, story.tagline if story else settings.TAGLINE)
        self._paths = paths
        self._options = [MenuOption(settings.TEXT_MENU_NEW_GAME, self._new_game)]
        if story is not None and manager.campaign_save.exists:
            self._options.append(MenuOption(settings.TEXT_MENU_CONTINUE, self._continue))
        if story is not None and (manager.campaign_save.exists
                                  or any(manager.profile.completed_levels(lead) for lead in story.leads)):
            self._options.append(MenuOption(settings.TEXT_MENU_CHAPTERS, self._chapters))
        self._options.append(MenuOption(settings.TEXT_MENU_INSTRUCTIONS, self._instructions))
        if story is not None:
            self._options.append(MenuOption(settings.TEXT_MENU_LEVEL_SELECT, self._level_select))
            self._options.append(MenuOption(settings.TEXT_MENU_FIELD, self._field_select))
        if story is not None:
            self._options.append(MenuOption(settings.TEXT_MENU_TRAINING, self._training))
            self._options.append(MenuOption(settings.TEXT_MENU_TECH_CHART, self._tech_chart))
            if not getattr(manager, "demo_mode", False):  # the automatic --demo keeps its original menu and script
                self._options.append(MenuOption(settings.TEXT_MENU_CHARACTERS, self._characters))
        self._options.append(MenuOption(settings.TEXT_MENU_EXIT, manager.request_quit))

    def _new_game(self) -> None:
        if self.manager.campaign is not None:  # the story: choose Emma or Ryan, the crew is decided for you
            from core.story_states import LeadSelectionState  # local import: story_states builds on this module
            self.notice = ""
            self.manager.switch(LeadSelectionState(self.manager, self._paths))
            return
        try:
            roster = load_roster(self._paths.roster)
            mission = load_mission(self._paths.mission)
            selection = TeamSelection(roster, mission.team_size)
        except (MissionDataError, ValueError) as exc:
            # Fail gracefully: stay on the menu and explain what went wrong.
            logger.error("Cannot start a new game: %s", exc)
            self.notice = f"{settings.TEXT_LOAD_FAILED}: {exc}"
            return
        self.notice = ""
        # One HintLog per game: it is passed along every screen so hints are never forgotten.
        self.manager.switch(TeamSelectionState(self.manager, self._paths, mission, roster, selection,
                                               HintLog()))

    def _instructions(self) -> None:
        self.manager.switch(InstructionsState(self.manager, self._paths))

    def _continue(self) -> None:
        from core.extra_states import continue_saved_game  # local import: extra_states builds on this module
        self.notice = continue_saved_game(self.manager, self._paths)

    def _chapters(self) -> None:
        from core.extra_states import ChapterSelectState
        self.manager.switch(ChapterSelectState(self.manager, self._paths))

    def _level_select(self) -> None:
        from core.extra_states import LevelSelectState
        self.manager.switch(LevelSelectState(self.manager, self._paths))

    def _training(self) -> None:
        from core.training import begin_training
        begin_training(self.manager, self._paths)

    def _field_select(self) -> None:
        from core.extra_states import LevelSelectState
        self.manager.switch(LevelSelectState(self.manager, self._paths, field_mode=True))

    def _tech_chart(self) -> None:
        from core.extra_states import TechChartState
        self.manager.push(TechChartState(self.manager))

    def _characters(self) -> None:
        from core.extra_states import CharacterCollectionState
        self.manager.push(CharacterCollectionState(self.manager))


class InstructionsState(State):
    """A screen of text explaining how to play."""

    state_id = StateId.INSTRUCTIONS

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager)
        self._paths = paths
        self.lines = settings.TEXT_STORY_INSTRUCTIONS if manager.campaign else settings.TEXT_INSTRUCTIONS

    def handle_action(self, action: Action) -> None:
        if action in (Action.BACK, Action.CONFIRM):
            self.manager.switch(HeadquartersState(self.manager, self._paths))


class TeamSelectionState(State):
    """Choose the specialists for the mission."""

    state_id = StateId.TEAM_SELECTION

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, roster: Roster,
                 selection: TeamSelection, hints: HintLog) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.roster = roster
        self.selection = selection
        self.hints = hints
        self.cursor = 0
        self.notice = ""

    @property
    def highlighted(self) -> Character:
        """The specialist under the cursor."""
        return self.selection.candidates[self.cursor]

    def coverage(self) -> CoverageReport:
        """How well the CURRENT choice covers the mission's required skills."""
        return self.selection.coverage(self.mission.required_skills)

    def move_cursor_to(self, index: int) -> bool:
        """Put the highlight on specialist `index` (0-based). False, and no change, if there is none."""
        if not 0 <= index < len(self.selection.candidates):
            return False
        self.cursor = index
        return True

    def handle_action(self, action: Action) -> None:
        count = len(self.selection.candidates)
        if action in (Action.NAV_UP, Action.NAV_LEFT):
            self.cursor = (self.cursor - 1) % count
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT):
            self.cursor = (self.cursor + 1) % count
        elif action is Action.SELECT:
            result = self.selection.toggle(self.highlighted.id)
            self.notice = ("Your team is full. Pick the name again to remove someone first."
                           if result is ToggleResult.TEAM_FULL else "")
        elif action is Action.CONFIRM:
            if self.selection.is_complete:
                self.manager.switch(MissionBriefingState(self.manager, self._paths, self.mission,
                                                         self.roster, self.selection, self.hints))
            else:
                self.notice = f"Choose {self.selection.slots_left} more specialist(s) first."
        elif action is Action.BACK:
            self.manager.switch(HeadquartersState(self.manager, self._paths))


class MissionBriefingState(State):
    """Read the mission and check the team's skills against it."""

    state_id = StateId.MISSION_BRIEFING

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, roster: Roster,
                 selection: TeamSelection, hints: HintLog, board: PuzzleBoard | None = None) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.roster = roster
        self.selection = selection
        self.hints = hints
        self.board = board  # the level's puzzles (story levels), or None
        self.coverage = selection.coverage(mission.required_skills)
        self.notice = ""
        session = manager.session
        self.tabs: tuple[Tab, ...] = ()  # the briefing as tabs (story levels only)
        if session is not None:
            self.tabs = build_tabs(mission, session.level_code, tuple(selection.team), session.lead.id, board)
        self.tab_index = 0

    @property
    def tab(self) -> Tab | None:
        return self.tabs[self.tab_index] if self.tabs else None

    def move_tab_to(self, index: int) -> bool:
        """Show tab `index` (0-based). False, and no change, if there is no such tab."""
        if not 0 <= index < len(self.tabs):
            return False
        self.tab_index = index
        return True

    def handle_action(self, action: Action) -> None:
        if self.tabs and action in (Action.NAV_LEFT, Action.NAV_UP):
            self.tab_index = (self.tab_index - 1) % len(self.tabs)
        elif self.tabs and action in (Action.NAV_RIGHT, Action.NAV_DOWN):
            self.tab_index = (self.tab_index + 1) % len(self.tabs)
        elif action in (Action.TEST_RESTART, Action.TEST_LEVELS):
            _test_action(self, action)
        elif action is Action.CONFIRM:
            if getattr(self.manager, "field_campaign", False) and self.manager.session is not None:
                self.start_exploration()
            else:
                self.start_route_planner()
        elif action is Action.BACK and self.manager.session is None:  # in the story the crew is fixed
            self.manager.switch(TeamSelectionState(self.manager, self._paths, self.mission,
                                                   self.roster, self.selection, self.hints))


    def start_route_planner(self) -> None:
        """The classic way to play a level: plan the route room by room (always available)."""
        self.manager.switch(RoutePlanningState(self.manager, self._paths, self.mission,
                                               self.roster, self.selection, self.hints, self.board))

    def start_exploration(self) -> None:
        """The 3D way to play a story level: walk it in field mode (needs the story session)."""
        from core.story_states import begin_field_campaign  # local import: story_states builds on this module
        begin_field_campaign(self.manager, self._paths)


@dataclass(frozen=True)
class Objective:
    """One line of the objectives checklist: START, a CHECKPOINT or the GOAL."""

    role: str  # "START", "CHECKPOINT" or "GOAL"
    location_id: str
    done: bool
    note: str = ""  # a short plain-language status, e.g. "next" or "reached"


class RoutePlanningState(State):
    """The PLAYER builds the route: pick the next room, one step at a time.

    The rules the player sees on this screen:
      * travel only along open paths, one room per step;
      * every CHECKPOINT must be visited (in order, if the mission says so);
      * when the team stands on the GOAL with every checkpoint done, the route is
        COMPLETE: walking stops and the primary action becomes "finish" (submit).
        `undo` still works if the player wants to change something first.

    The assistant says nothing until the player asks (ASK_HINT or ASK_ROUTE), and every
    request that gives advice is counted. Asking after the route is complete is free.
    """

    state_id = StateId.ROUTE_PLANNING

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, roster: Roster,
                 selection: TeamSelection, hints: HintLog, board: PuzzleBoard | None = None) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.roster = roster
        self.selection = selection
        self.hints = hints
        self.board = board  # the level's puzzles (story levels), or None: then nothing below changes
        self.graph = MissionGraph(mission)
        self.request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before)
        self.route = PlayerRoute(self.graph, self.request)
        self.assistant = RouteAssistant(self.graph, self.request, hints)
        self.cursor = 0  # which of the route's options is highlighted
        self.last_hint: Hint | None = None  # shown until the route changes
        self.notice = ""  # a problem or warning ("you cannot go there")
        self.announcement = ""  # good news ("checkpoint reached", "route complete")
        self.story_lines: list[str] = []  # a found note or a radio call, told once per room
        self.clue_lines: list[str] = []  # clues found by the last step (free clues in a room)
        self.inspect_lines: list[str] = []  # what Inspect Puzzle showed
        self._told: set[str] = set()
        if board is not None:  # the puzzle layer; when the game requires puzzles, the route cannot finish without them
            self.route.requirement = self._puzzle_requirement
            self.route.penalty_minutes = lambda: float(board.penalty_minutes)
            self.clue_lines = list(board.describe_new_clues(board.visit(mission.start), manager.puzzle_assist))
        # The map opens by itself at the first step only for a player who has never seen it. After the
        # front end has shown it once, it appears only when the player asks (`map`).
        self.show_overview = not manager.profile.has_seen("route_map")

    def overview_was_shown(self) -> None:
        """The front end calls this after drawing the map once: never draw it by itself again."""
        self.show_overview = False
        self.manager.profile.mark_seen("route_map")

    # --- What the screen shows --------------------------------------------------------------------
    @property
    def options(self) -> list[tuple[str, float]]:
        """The rooms the player can walk to now: (room id, minutes). Empty once the route is complete."""
        return self.route.options()

    @property
    def highlighted(self) -> str | None:
        """The room under the cursor, or None if there is nowhere to go."""
        options = self.options
        return options[self.cursor][0] if options else None

    @property
    def is_route_complete(self) -> bool:
        """True when the goal is reached with every checkpoint done: time to submit."""
        return self.route.is_complete

    def objectives(self) -> list[Objective]:
        """The checklist: START, each CHECKPOINT, then the GOAL, with their current status."""
        mission, route = self.mission, self.route
        fixed = mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED
        remaining = route.remaining_checkpoints()
        rows = [Objective("START", mission.start, True, "you began here")]
        for checkpoint in mission.checkpoints:
            done = checkpoint not in remaining
            note = "visited" if done else ("next" if fixed and checkpoint == remaining[0] else "still to visit")
            rows.append(Objective("CHECKPOINT", checkpoint, done, note))
        board = self.board
        if board is not None:
            for room in board.rooms:
                rows.append(Objective("PUZZLE", room, board.status(room) is PuzzleStatus.SOLVED, self.puzzle_note(room)))
        if self.is_route_complete:
            goal_note, done = "reached", True
        elif remaining:
            goal_note, done = "after the checkpoints", False
        elif self._puzzle_requirement():
            goal_note, done = "after the puzzles", False
        elif any(room == mission.goal for room, _ in self.options):
            goal_note, done = "open: go there now", False
        else:
            goal_note, done = "open: keep going", False
        rows.append(Objective("GOAL", mission.goal, done, goal_note))
        return rows

    def room_tags(self, location_id: str) -> tuple[str, ...]:
        """The plain labels of a room: START, CHECKPOINT, GOAL."""
        tags = []
        if location_id == self.mission.start:
            tags.append("START")
        if location_id in self.mission.checkpoints:
            tags.append("CHECKPOINT")
        if location_id == self.mission.goal:
            tags.append("GOAL")
        return tuple(tags)

    # --- Choosing and acting ----------------------------------------------------------------------------
    def move_cursor_to(self, index: int) -> bool:
        """Put the highlight on option `index` (0-based). False, and no change, if there is no such option."""
        if not 0 <= index < len(self.options):
            return False
        self.cursor = index
        return True

    def handle_action(self, action: Action) -> None:
        options = self.options
        if action in (Action.NAV_UP, Action.NAV_LEFT) and options:
            self.cursor = (self.cursor - 1) % len(options)
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT) and options:
            self.cursor = (self.cursor + 1) % len(options)
        elif action is Action.CONFIRM:
            if self.is_route_complete:
                self._finish()  # the primary action once the goal is reached
            else:
                self._walk_to_highlighted()
        elif action is Action.UNDO_STEP:
            self._undo()
        elif action is Action.ASK_HINT:
            self._ask(self.assistant.ask_next_room)
        elif action is Action.ASK_ROUTE:
            self._ask(self.assistant.ask_remaining_route)
        elif action in (Action.TEST_RESTART, Action.TEST_LEVELS):
            _test_action(self, action)
        elif action is Action.INSPECT_PUZZLE:
            self._inspect_puzzle()
        elif action is Action.OPEN_PUZZLE:
            self._open_puzzle()
        elif action is Action.FINISH_ROUTE:
            self._finish()
        elif action is Action.BACK:
            if self.route.step_count > 0:
                self._undo()  # BACK takes back a step; at the start it leaves the screen
            else:
                self.manager.switch(MissionBriefingState(self.manager, self._paths, self.mission,
                                                         self.roster, self.selection, self.hints, self.board))

    def _ask(self, question: Callable[[PlayerRoute], Hint]) -> None:
        self.last_hint = question(self.route)
        self.notice = ""
        self.announcement = ""
        self.story_lines = []
        self.clue_lines = []

    def _walk_to_highlighted(self) -> None:
        target = self.highlighted
        if target is None:
            self.notice = "There is nowhere to go from here. Type undo to step back."
            return
        before = self.route.remaining_checkpoints()
        if target == self.mission.goal and self.goal_locked:
            self.notice = f"{self.mission.name_of(target)} is locked. {self._puzzle_requirement()}"
            return
        result = self.route.step_to(target)
        if result is StepResult.MOVED:
            self.cursor = 0
            self.last_hint = None
            self.notice = ""
            self.announcement = ""
            self.story_lines = []
            self.clue_lines = []
            self.inspect_lines = []
            self._explain_arrival(target, before)
            self._tell_story(target)
            self._arrive_puzzle_layer(target)
        elif result is StepResult.ROUTE_COMPLETE:
            self.notice = "Your route is complete. Type finish to submit it (or undo to change it)."
        elif result is StepResult.TOO_LONG:
            self.notice = f"This route is too long (limit {settings.PLAYER_ROUTE_MAX_STEPS} steps). Undo some steps."
        else:
            self.notice = "You cannot go there from here."

    def _explain_arrival(self, room: str, before: tuple[str, ...]) -> None:
        """Announce what the step just achieved (checkpoint, goal, route complete) or warn about it."""
        mission, name = self.mission, self.mission.name_of
        after = self.route.remaining_checkpoints()
        newly = [c for c in before if c not in after]
        total = len(mission.checkpoints)
        if self.is_route_complete:
            self.announcement = (f"ROUTE COMPLETE! You reached {name(room)} and every checkpoint is done. "
                                 "Type finish to submit your route.")
        elif newly:
            done = total - len(after)
            names = ", ".join(name(c) for c in newly)
            self.announcement = f"CHECKPOINT REACHED: {names} ({done} of {total} done)."
            if after:
                self.announcement += f" Next: {name(after[0])}."
            else:
                self.announcement += f" Now travel to the GOAL: {name(mission.goal)}."
        elif room in mission.checkpoints and room in after:
            # Entered too early, so it does not count: a fixed order, or a clue room that must come first.
            waiting = [first for first, second in mission.before if second == room and first in after]
            if waiting:
                self.notice = (f"{name(room)} does not count yet. Visit {', '.join(name(r) for r in waiting)} first, "
                               "then come back.")
            else:
                self.notice = (f"{name(room)} does not count yet. The checkpoints must be visited in order: "
                               f"next is {name(after[0])}.")
        elif room == mission.goal and after:
            self.notice = (f"You are at the GOAL, but the mission is not done: still to visit "
                           f"{', '.join(name(c) for c in after)}.")
        elif room == mission.goal and self._puzzle_requirement():
            self.notice = f"You are at the GOAL, but puzzles are still unsolved. {self._puzzle_requirement()}"

    def _tell_story(self, room: str) -> None:
        """The first time a room is entered, show its story lines (and never again)."""
        if room not in self._told:
            self._told.add(room)
            self.story_lines = list(self.mission.arrival_lines(room))

    # --- The puzzle layer (story levels only) -----------------------------------------------------------------------
    @property
    def puzzle_here(self) -> bool:
        """True when the room the team stands in has a puzzle."""
        return self.board is not None and self.board.slot(self.route.current) is not None

    @property
    def goal_locked(self) -> bool:
        """True while the goal room is sealed: the game requires puzzles and some are still unsolved."""
        return bool(self._puzzle_requirement())

    def puzzle_tag(self, room: str) -> str:
        """Empty for a room without a puzzle, else "PUZZLE" or "PUZZLE - solved"."""
        if self.board is None or self.board.slot(room) is None:
            return ""
        return "PUZZLE - solved" if self.board.status(room) is PuzzleStatus.SOLVED else "PUZZLE"

    def puzzle_note(self, room: str) -> str:
        board = self.board
        assert board is not None
        status = board.status(room)
        if status is PuzzleStatus.SOLVED:
            return "solved"
        if status is PuzzleStatus.LOCKED_OUT:
            return "locked out: type reset in the puzzle"
        if board.is_locked(room):
            return "locked: you still need a clue"
        return "ready: type start here"

    def _puzzle_requirement(self) -> str:
        """Empty when nothing is required or every puzzle is solved, else a sentence naming the puzzles still open."""
        board = self.board
        if board is None or not self.manager.puzzles_required or board.all_solved:
            return ""
        open_rooms = [self.mission.name_of(room) for room in board.rooms if board.status(room) is not PuzzleStatus.SOLVED]
        return f"Solve the remaining puzzles first ({board.solved_count} of {board.total} done): {', '.join(open_rooms)}."

    def _arrive_puzzle_layer(self, room: str) -> None:
        """On entering a room: collect its free clues and point out its puzzle."""
        board = self.board
        if board is None:
            return
        self.clue_lines = list(board.describe_new_clues(board.visit(room), self.manager.puzzle_assist))
        slot = board.slot(room)
        if slot is None or slot.puzzle.solved:
            return
        if board.is_locked(room):
            extra = f"An interactive puzzle is here: {slot.puzzle.title}. It is locked and cannot be started yet: you still need a clue from somewhere else."
        else:
            extra = f"An interactive puzzle is here: {slot.puzzle.title}. Type inspect to take a closer look, or start to begin it."
        self.announcement = f"{self.announcement} {extra}".strip()

    def _inspect_puzzle(self) -> None:
        """INSPECT PUZZLE: look at the puzzle object. Opens nothing, shows no clue answer and no hint."""
        if not self.puzzle_here:
            self.notice = "There is no puzzle in this room."
            return
        board, room = self.board, self.route.current
        assert board is not None
        puzzle = board.slot(room).puzzle  # type: ignore[union-attr]
        lines = [f"{puzzle.title}: {puzzle.description}" if puzzle.description else puzzle.title]
        if puzzle.solved:
            lines.append("It is already solved.")
        elif board.is_locked(room):
            lines.append("It will not respond yet. Something found elsewhere in the building is needed first.")
        elif puzzle.status is PuzzleStatus.LOCKED_OUT:
            lines.append("It is locked out. Start it, then type reset.")
        else:
            lines.append("Type start to work on it.")
        self.notice = ""
        self.announcement = ""
        self.story_lines = []
        self.clue_lines = []
        self.inspect_lines = lines

    def _open_puzzle(self) -> None:
        if not self.puzzle_here:
            self.notice = "There is no puzzle in this room."
            return
        self.notice = ""
        self.inspect_lines = []
        room = self.route.current
        self.manager.push(PuzzleState(self.manager, self.board, room, self.mission.name_of(room), self,  # type: ignore[arg-type]
                                      self.hints))

    def puzzle_closed(self, room: str) -> None:
        """The puzzle screen was closed: say what changed for the route."""
        board = self.board
        assert board is not None
        self.notice = ""
        self.story_lines = []
        self.clue_lines = []
        self.announcement = ""
        if board.status(room) is not PuzzleStatus.SOLVED:
            return
        title = board.slot(room).puzzle.title  # type: ignore[union-attr]
        text = f"PUZZLE SOLVED: {title} ({board.solved_count} of {board.total})."
        if self.is_route_complete:
            text += " ROUTE COMPLETE! Type finish to submit your route."
        elif board.all_solved and not self.route.remaining_checkpoints():
            text += f" Every puzzle is solved. Now travel to the GOAL: {self.mission.name_of(self.mission.goal)}."
        elif board.all_solved:
            text += f" Every puzzle is solved. Still to visit: {', '.join(self.mission.name_of(c) for c in self.route.remaining_checkpoints())}."
        self.announcement = text

    def _undo(self) -> None:
        if self.route.undo():
            self.inspect_lines = []
            self.cursor = 0
            self.last_hint = None
            self.notice = ""
            self.announcement = ""
            self.story_lines = []
            self.clue_lines = []
        else:
            self.notice = "Nothing to undo."

    def _finish(self) -> None:
        ok, reason = self.route.check()
        if not ok:
            self.notice = reason
            return
        self.manager.switch(RouteReviewState(self.manager, self._paths, self.mission, self.selection,
                                             self.route, self.hints))


class RouteReviewState(State):
    """After the route is submitted: compare it with the assistant's best routes and score it.

    The review is final. BACK does nothing, so a player cannot peek at the best route and
    then fix their own for free.
    """

    state_id = StateId.ROUTE_REVIEW

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, selection: TeamSelection,
                 route: PlayerRoute, hints: HintLog) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.selection = selection
        self.route = route
        self.hints = hints
        self.plans: list[RoutePlan] = compare_algorithms(route.graph, route.request)
        times = [plan.total_minutes for plan in self.plans if plan.found and plan.algorithm.minimises_time]
        self.best_minutes = min(times) if times else route.total_minutes
        self.score: RouteScore = score_route(route.total_minutes, self.best_minutes, hints.count, hints.total_cost)
        self._algorithm_index = ALL_ALGORITHMS.index(RouteAlgorithm.A_STAR)  # the best route first
        self.show_comparison = False
        self.notice = ""

    @property
    def algorithm(self) -> RouteAlgorithm:
        """The algorithm whose route is compared with the player's."""
        return ALL_ALGORITHMS[self._algorithm_index]

    @property
    def selected_plan(self) -> RoutePlan:
        """The assistant's route from the current algorithm."""
        return self.plans[self._algorithm_index]

    def handle_action(self, action: Action) -> None:
        if action is Action.CYCLE_ALGORITHM:
            self._algorithm_index = (self._algorithm_index + 1) % len(ALL_ALGORITHMS)
        elif action is Action.TOGGLE_COMPARE:
            self.show_comparison = not self.show_comparison
        elif action is Action.CONFIRM:
            self.manager.switch(PlanConfirmedState(self.manager, self._paths, self.mission, self.selection,
                                                   self.route, self.score, self.hints))
        elif action is Action.BACK:
            self.notice = "Your route is submitted and cannot be changed."


class PlanConfirmedState(OptionsState):
    """The route and score are final. (Phase 5 will start the mission from here.)"""

    state_id = StateId.PLAN_CONFIRMED

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, selection: TeamSelection,
                 route: PlayerRoute, score: RouteScore, hints: HintLog | None = None) -> None:
        super().__init__(manager, "Plan Confirmed", mission.title)
        self.mission = mission
        self.selection = selection
        self.route = route
        self.score = score
        self.hints = hints if hints is not None else HintLog()
        self._paths = paths
        self._options = [
            MenuOption("Back to Headquarters", self._headquarters),
            MenuOption(settings.TEXT_MENU_EXIT, manager.request_quit),
        ]
        if manager.session is not None:  # the story: the next thing that happens is the next scene
            label = "Finish this test level" if manager.session.test_mode else "Continue the story"
            self._options = [MenuOption(label, self._continue_story),
                             MenuOption(settings.TEXT_MENU_EXIT, manager.request_quit)]

    def _continue_story(self) -> None:
        from core.story_states import continue_story  # local import: story_states builds on this module
        continue_story(self.manager, self._paths, self.score.points, self.score.rating, self.route.total_minutes,
                       self.hints.count, self._headquarters)

    def _headquarters(self) -> None:
        self.manager.switch(HeadquartersState(self.manager, self._paths))
