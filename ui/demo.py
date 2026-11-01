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

from core.state_manager import State
from core.states import (HeadquartersState, MissionBriefingState, PlanConfirmedState, RoutePlanningState,
                         RouteReviewState, TeamSelectionState)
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
        if isinstance(state, HeadquartersState):
            return "ok"
        if isinstance(state, TeamSelectionState):
            return self._team_command(state)
        if isinstance(state, MissionBriefingState):
            return "ok"
        if isinstance(state, RoutePlanningState):
            return self._route_command(state)
        if isinstance(state, RouteReviewState):
            return "ok" if state.show_comparison else "compare"
        if isinstance(state, PlanConfirmedState):
            return "ok" if state.selected_index == len(state.options) - 1 else "down"
        return None

    @staticmethod
    def _team_command(state: TeamSelectionState) -> str:
        if state.selection.is_complete:
            return "ok"
        wanted = _wanted_team(state)
        person = state.highlighted
        if person.id in wanted and not state.selection.is_chosen(person.id):
            return "select"
        return "down"

    @staticmethod
    def _route_command(state: RoutePlanningState) -> str | None:
        route = state.route
        if route.is_complete:
            return "finish"
        remaining = route.remaining_checkpoints()
        request = RouteRequest(route.current, state.request.goal, remaining, state.request.order)
        plan = plan_route(state.graph, request, RouteAlgorithm.A_STAR)
        if not plan.found or len(plan.path) < 2:
            return None
        wanted = plan.path[1]
        rooms = [room for room, _ in state.options]
        if wanted not in rooms:
            return None
        return "ok" if state.highlighted == wanted else "down"
