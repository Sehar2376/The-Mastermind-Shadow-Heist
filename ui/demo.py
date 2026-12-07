"""A scripted "player" for the --demo tour.

It looks at the current screen and returns the one command a sensible player would
type next. It keeps no memory (each answer depends only on the screen), so it works
for any mission: it picks a team that covers the required skills, asks the assistant
for NO hints, walks the best route (which it computes itself) and submits it. It is a
script that already knows the answer, so it does not show how hard the game is for a real player.

Pure logic: it imports no engine.
"""

from __future__ import annotations

import itertools

from core.puzzle_states import PuzzleState
from core.state_manager import State
from core.story_states import CutsceneState, LeadSelectionState
from core.states import (DemoFirstTimeState, TutorialState, HeadquartersState, InstructionsState, MissionBriefingState, PlanConfirmedState, RoutePlanningState,
                         RouteReviewState, TeamSelectionState, WelcomeState)
from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route
from mission.team import TeamSelection


def _wanted_team(state: TeamSelectionState) -> set[str]:
    """Ids of the first group of specialists whose skills cover the mission."""
    selection = state.selection
    groups = list(itertools.combinations(selection.candidates, selection.team_size))
    for group in groups:
        trial = TeamSelection(selection.roster, selection.team_size)
        for person in group:
            trial.toggle(person.id)
        if trial.coverage(state.mission.required_skills).all_met:
            return {person.id for person in group}
    return {person.id for person in groups[0]}  # no group covers everything: take the first


class DemoPlayer:
    """Chooses the next command for each screen."""

    def next_command(self, state: State) -> str | None:
        """The command to type on this screen, or None to stop the demo."""
        if isinstance(state, HeadquartersState) and state.manager.story_finished:
            return str(len(state.options))  # the story is over: Exit
        if isinstance(state, (WelcomeState, HeadquartersState, InstructionsState, CutsceneState)):
            return "ok"
        if isinstance(state, LeadSelectionState):
            return "1"
        if isinstance(state, DemoFirstTimeState):
            return "1"  # "first time - show me how it works" (the demo's original script)
        if isinstance(state, TutorialState):
            return "ok"  # the animated tutorial (3D only): in text it simply finishes
        if isinstance(state, TeamSelectionState):
            return self._team_command(state)
        if isinstance(state, MissionBriefingState):
            return "ok"
        if isinstance(state, RoutePlanningState):
            return self._route_command(state)
        if isinstance(state, PuzzleState):
            return self._puzzle_command(state)
        if isinstance(state, RouteReviewState):
            return "ok" if state.show_comparison else "compare"
        if isinstance(state, PlanConfirmedState):
            if state.manager.session is not None:
                return "ok"  # "Continue the story"
            return "ok" if state.selected_index == len(state.options) - 1 else "down"
        return None

    @staticmethod
    def _team_command(state: TeamSelectionState) -> str:
        if state.selection.is_complete:
            return "ok"
        wanted = _wanted_team(state)
        for number, person in enumerate(state.selection.candidates, start=1):
            if person.id in wanted and not state.selection.is_chosen(person.id):
                return str(number)  # typing a number picks that specialist
        return "ok"

    @staticmethod
    def _puzzle_command(state: PuzzleState) -> str:
        """On a puzzle screen: type the right answer (the demo knows it), then leave."""
        view = state.view
        if view.solved or view.locked_by_clues:
            return "back"
        if view.locked_out:
            return "reset"
        return state.puzzle.solution()

    @staticmethod
    def _route_command(state: RoutePlanningState) -> str | None:
        route = state.route
        board = state.board
        if board is not None and state.puzzle_here:
            slot = board.slot(route.current)
            if slot is not None and not slot.puzzle.solved and not board.is_locked(route.current):
                return "start"  # a puzzle is in this room: start it and solve it before moving on
        if route.is_complete:
            return "finish"
        remaining = route.remaining_checkpoints()
        request = state.request.continue_from(route.current, remaining)
        plan = plan_route(state.graph, request, RouteAlgorithm.A_STAR)
        if not plan.found or len(plan.path) < 2:
            return None
        wanted = plan.path[1]
        rooms = [room for room, _ in state.options]
        if wanted not in rooms:
            return None
        return str(rooms.index(wanted) + 1)  # typing a number travels to that room
