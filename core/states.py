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

logger = get_logger("states")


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

    def handle_action(self, action: Action) -> None:
        if not self._options:
            return
        if action in (Action.NAV_UP, Action.NAV_LEFT):
            self._selected = (self._selected - 1) % len(self._options)
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT):
            self._selected = (self._selected + 1) % len(self._options)
        elif action is Action.CONFIRM:
            self._options[self._selected].on_select()


class HeadquartersState(OptionsState):
    """The main menu, in the Mastermind's headquarters."""

    state_id = StateId.HEADQUARTERS

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager, settings.TITLE, settings.TAGLINE)
        self._paths = paths
        self._options = [
            MenuOption(settings.TEXT_MENU_NEW_GAME, self._new_game),
            MenuOption(settings.TEXT_MENU_INSTRUCTIONS, self._instructions),
            MenuOption(settings.TEXT_MENU_EXIT, manager.request_quit),
        ]

    def _new_game(self) -> None:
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


class InstructionsState(State):
    """A screen of text explaining how to play."""

    state_id = StateId.INSTRUCTIONS

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager)
        self._paths = paths
        self.lines = settings.TEXT_INSTRUCTIONS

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

    def handle_action(self, action: Action) -> None:
        count = len(self.selection.candidates)
        if action in (Action.NAV_UP, Action.NAV_LEFT):
            self.cursor = (self.cursor - 1) % count
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT):
            self.cursor = (self.cursor + 1) % count
        elif action is Action.SELECT:
            result = self.selection.toggle(self.highlighted.id)
            self.notice = "Your team is full. Remove someone first." if result is ToggleResult.TEAM_FULL else ""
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
                 selection: TeamSelection, hints: HintLog) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.roster = roster
        self.selection = selection
        self.hints = hints
        self.coverage = selection.coverage(mission.required_skills)

    def handle_action(self, action: Action) -> None:
        if action is Action.CONFIRM:
            self.manager.switch(RoutePlanningState(self.manager, self._paths, self.mission,
                                                   self.roster, self.selection, self.hints))
        elif action is Action.BACK:
            self.manager.switch(TeamSelectionState(self.manager, self._paths, self.mission,
                                                   self.roster, self.selection, self.hints))


class RoutePlanningState(State):
    """The PLAYER builds the route: pick the next room, one step at a time.

    The map and the rules are always visible. The assistant says nothing until the
    player asks (ASK_HINT or ASK_ROUTE), and every request is counted.
    """

    state_id = StateId.ROUTE_PLANNING

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, roster: Roster,
                 selection: TeamSelection, hints: HintLog) -> None:
        super().__init__(manager)
        self._paths = paths
        self.mission = mission
        self.roster = roster
        self.selection = selection
        self.hints = hints
        self.graph = MissionGraph(mission)
        self.request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
        self.route = PlayerRoute(self.graph, self.request)
        self.assistant = RouteAssistant(self.graph, self.request, hints)
        self.cursor = 0  # which of the route's options is highlighted
        self.last_hint: Hint | None = None  # shown until the route changes
        self.notice = ""

    @property
    def options(self) -> list[tuple[str, float]]:
        """The rooms the player can walk to now: (room id, minutes)."""
        return self.route.options()

    @property
    def highlighted(self) -> str | None:
        """The room under the cursor, or None if there is nowhere to go."""
        options = self.options
        return options[self.cursor][0] if options else None

    def handle_action(self, action: Action) -> None:
        options = self.options
        if action in (Action.NAV_UP, Action.NAV_LEFT) and options:
            self.cursor = (self.cursor - 1) % len(options)
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT) and options:
            self.cursor = (self.cursor + 1) % len(options)
        elif action is Action.CONFIRM:
            self._walk_to_highlighted()
        elif action is Action.UNDO_STEP:
            self._undo()
        elif action is Action.ASK_HINT:
            self.last_hint = self.assistant.ask_next_room(self.route)
            self.notice = ""
        elif action is Action.ASK_ROUTE:
            self.last_hint = self.assistant.ask_remaining_route(self.route)
            self.notice = ""
        elif action is Action.FINISH_ROUTE:
            self._finish()
        elif action is Action.BACK:
            if self.route.step_count > 0:
                self._undo()  # BACK takes back a step; at the start it leaves the screen
            else:
                self.manager.switch(MissionBriefingState(self.manager, self._paths, self.mission,
                                                         self.roster, self.selection, self.hints))

    def _walk_to_highlighted(self) -> None:
        target = self.highlighted
        if target is None:
            self.notice = "There is nowhere to go from here."
            return
        result = self.route.step_to(target)
        if result is StepResult.MOVED:
            self.cursor = 0
            self.last_hint = None
            self.notice = ""
        elif result is StepResult.TOO_LONG:
            self.notice = f"This route is too long (limit {settings.PLAYER_ROUTE_MAX_STEPS} steps). Undo some steps."
        else:
            self.notice = "You cannot go there from here."

    def _undo(self) -> None:
        if self.route.undo():
            self.cursor = 0
            self.last_hint = None
            self.notice = ""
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
                                                   self.route, self.score))
        elif action is Action.BACK:
            self.notice = "Your route is submitted and cannot be changed."


class PlanConfirmedState(OptionsState):
    """The route and score are final. (Phase 5 will start the mission from here.)"""

    state_id = StateId.PLAN_CONFIRMED

    def __init__(self, manager: StateManager, paths: DataPaths, mission: Mission, selection: TeamSelection,
                 route: PlayerRoute, score: RouteScore) -> None:
        super().__init__(manager, "Plan Confirmed", mission.title)
        self.mission = mission
        self.selection = selection
        self.route = route
        self.score = score
        self._paths = paths
        self._options = [
            MenuOption("Back to Headquarters", self._headquarters),
            MenuOption(settings.TEXT_MENU_EXIT, manager.request_quit),
        ]

    def _headquarters(self) -> None:
        self.manager.switch(HeadquartersState(self.manager, self._paths))
