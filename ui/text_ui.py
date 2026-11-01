"""A plain text front end for the game (no window, no engine).

Why it exists: it lets you play and DEMONSTRATE everything the logic does in a
terminal, it makes end-to-end tests easy, and it is the planned last-resort
fallback if the 3D screens run late. The Panda3D screens (Phase 4B) read the
same state objects and send the same Actions.

Run it with:   python main.py --ui text        (add --demo for a scripted tour)
"""

from __future__ import annotations

import textwrap
from collections.abc import Callable, Iterable

import settings
from core.events import Action
from core.state_manager import State, StateManager
from core.states import (HeadquartersState, InstructionsState, MissionBriefingState, OptionsState,
                         PlanConfirmedState, RoutePlanningState, RouteReviewState, TeamSelectionState)
from mission.characters import Character
from mission.route_planner import RoutePlan
from mission.team import CoverageReport
from ui.demo import DemoPlayer

_COMMANDS: dict[str, Action] = {
    "up": Action.NAV_UP, "down": Action.NAV_DOWN, "left": Action.NAV_LEFT, "right": Action.NAV_RIGHT,
    "select": Action.SELECT, "ok": Action.CONFIRM, "enter": Action.CONFIRM, "yes": Action.CONFIRM,
    "back": Action.BACK, "algo": Action.CYCLE_ALGORITHM, "compare": Action.TOGGLE_COMPARE,
    "undo": Action.UNDO_STEP, "finish": Action.FINISH_ROUTE, "hint": Action.ASK_HINT, "route": Action.ASK_ROUTE,
}

_HINTS: dict[type, str] = {
    HeadquartersState: "up / down to move, ok to choose, quit to leave",
    InstructionsState: "ok or back to return",
    TeamSelectionState: "up / down to move, select to pick or drop, ok to confirm, back",
    MissionBriefingState: "ok to plan the route, back to change the team",
    RoutePlanningState: ("up / down to choose a room, ok = go there, undo, finish = submit, back; "
                         f"hint = next room (-{settings.SCORE_PER_NEXT_ROOM_HINT}), "
                         f"route = whole route (-{settings.SCORE_PER_ROUTE_HINT})"),
    RouteReviewState: "algo = compare another algorithm, compare = show/hide table, ok = continue",
    PlanConfirmedState: "up / down to move, ok to choose",
}


def _rule(char: str = "=") -> str:
    return char * settings.TEXT_UI_WIDTH


def _wrap(text: str, indent: str = "  ") -> list[str]:
    return textwrap.wrap(text, settings.TEXT_UI_WIDTH, initial_indent=indent, subsequent_indent=indent)


def _skills(character: Character) -> str:
    return " | ".join(f"{name} {character.skill(name)}" for name in settings.SKILL_NAMES)


def _coverage_lines(report: CoverageReport) -> list[str]:
    lines = []
    for entry in report.entries:
        mark = "OK     " if entry.is_met else "MISSING"
        best = f"{entry.best_level} ({entry.best_member})" if entry.best_member else "0"
        lines.append(f"  [{mark}] {entry.skill}: needs {entry.required}, best on team {best}")
    return lines


def render_state(state: State) -> str:
    """The screen for a state as plain text."""
    lines: list[str] = []
    if isinstance(state, OptionsState):
        lines += [_rule(), f" {state.title.upper()}", f" {state.subtitle}", _rule()]
        if isinstance(state, PlanConfirmedState):
            lines += _confirmed_lines(state)
        for index, option in enumerate(state.options):
            arrow = ">" if index == state.selected_index else " "
            lines.append(f"  {arrow} {index + 1}. {option.label}")
        if state.notice:
            lines += ["", f"  ! {state.notice}"]
    elif isinstance(state, InstructionsState):
        lines += [_rule(), " HOW TO PLAY", _rule(), *state.lines]
    elif isinstance(state, TeamSelectionState):
        lines += _team_screen(state)
    elif isinstance(state, MissionBriefingState):
        lines += _briefing_screen(state)
    elif isinstance(state, RoutePlanningState):
        lines += _planning_screen(state)
    elif isinstance(state, RouteReviewState):
        lines += _review_screen(state)
    hint = _HINTS.get(type(state), "")
    if hint:
        lines += ["", f"[commands: {hint}]"]
    return "\n".join(lines)


def _team_screen(state: TeamSelectionState) -> list[str]:
    selection = state.selection
    lines = [_rule(), f" CHOOSE YOUR TEAM - {state.mission.title}",
             f" Pick {selection.team_size} specialists ({selection.slots_left} left to choose)", _rule()]
    for index, person in enumerate(selection.candidates):
        arrow = ">" if index == state.cursor else " "
        box = "x" if selection.is_chosen(person.id) else " "
        lines.append(f"  {arrow} [{box}] {person.name} - {person.role}")
        lines.append(f"        {_skills(person)}")
    professor = selection.roster.professor
    lines += ["", f"  Always on the team: {professor.name} ({_skills(professor)})", "",
              "  Mission needs:"] + _coverage_lines(state.coverage())
    if state.notice:
        lines += ["", f"  ! {state.notice}"]
    return lines


def _briefing_screen(state: MissionBriefingState) -> list[str]:
    mission = state.mission
    lines = [_rule(), f" MISSION BRIEFING - {mission.title}", _rule(), *_wrap(mission.briefing), ""]
    lines.append(f"  From: {mission.name_of(mission.start)}   To: {mission.name_of(mission.goal)}")
    if mission.checkpoints:
        names = ", ".join(mission.name_of(c) for c in mission.checkpoints)
        how = "in this order" if mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED else "in any order"
        lines.append(f"  Required checkpoints ({how}): {names}")
    lines += ["", "  Your team: " + ", ".join(person.name for person in state.selection.team), "",
              "  Skill check:"] + _coverage_lines(state.coverage)
    if not state.coverage.all_met:
        lines.append("  (Some skills are missing. You can still go, or press back to change the team.)")
    return lines


def _map_lines(state: RoutePlanningState) -> list[str]:
    mission, graph = state.mission, state.graph
    lines = ["  Map (minutes of travel):"]
    for location_id in graph.locations():
        links = ", ".join(
            f"{mission.name_of(target)} ({minutes:g}{'' if is_open else ', BLOCKED'})"
            for target, minutes, is_open in graph.connections_from(location_id))
        marks = []
        if location_id == mission.start:
            marks.append("START")
        if location_id == mission.goal:
            marks.append("GOAL")
        if location_id in mission.checkpoints:
            marks.append("CHECKPOINT")
        tag = f" [{' '.join(marks)}]" if marks else ""
        lines.append(f"   - {mission.name_of(location_id)}{tag}: {links or 'no exits'}")
    return lines


def _planning_screen(state: RoutePlanningState) -> list[str]:
    mission, route = state.mission, state.route
    lines = [_rule(), f" ROUTE PLANNING - {mission.title}", _rule(), *_map_lines(state), ""]
    names = " -> ".join(mission.name_of(room) for room in route.path)
    lines += _wrap(f"Your route: {names}", "  ")
    lines.append(f"  So far: {route.step_count} steps, {route.total_minutes:g} minutes.")
    remaining = route.remaining_checkpoints()
    if remaining:
        how = "in this order" if mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED else "any order"
        lines.append(f"  Still to visit ({how}): " + ", ".join(mission.name_of(c) for c in remaining))
    else:
        lines.append("  All checkpoints visited." + (" Press finish when you reach the goal."
                                                    if route.current != mission.goal else " You can finish."))
    lines += ["", f"  You are in: {mission.name_of(route.current)}. Where next?"]
    for index, (room, minutes) in enumerate(state.options):
        arrow = ">" if index == state.cursor else " "
        lines.append(f"   {arrow} {index + 1}. {mission.name_of(room)} ({minutes:g} min)")
    lines += ["", f"  Hints used: {state.hints.count} (cost so far: {state.hints.total_cost} points; "
                  f"hint = {settings.SCORE_PER_NEXT_ROOM_HINT}, route = {settings.SCORE_PER_ROUTE_HINT})"]
    if state.last_hint is not None:
        lines += _wrap(f"Assistant (hint {state.last_hint.number}): {state.last_hint.text}", "  ")
    if state.notice:
        lines += ["", f"  ! {state.notice}"]
    return lines


def _plan_lines(plan: RoutePlan, mission) -> list[str]:
    if not plan.found:
        return [f"  No route: {plan.reason}"]
    names = " -> ".join(mission.name_of(location) for location in plan.path)
    lines = [*_wrap(names, "   "),
             f"   Total: {plan.total_hops} hops, {plan.total_minutes:g} minutes."]
    for number, leg in enumerate(plan.legs, start=1):
        examined = ", ".join(mission.name_of(node) for node in leg.explored)
        header = (f"Leg {number}: {mission.name_of(leg.origin)} to {mission.name_of(leg.destination)} "
                  f"({leg.minutes:g} min). Examined {leg.nodes_expanded}: {examined}")
        lines += _wrap(header, "   ")
    return lines


def _score_lines(score) -> list[str]:
    if score.is_best_route:
        verdict = "Your route is as fast as the best route."
    else:
        verdict = f"Your route takes {score.extra_minutes:g} minutes longer than the best route."
    return [f"  {verdict}",
            f"  Hints used: {score.hints_used}",
            f"  Score: {score.points} / {settings.SCORE_MAX} ({score.rating})",
            f"     time penalty -{score.time_penalty}, hint penalty -{score.hint_penalty}"]


def _review_screen(state: RouteReviewState) -> list[str]:
    mission, route, score = state.mission, state.route, state.score
    lines = [_rule(), f" ROUTE REVIEW - {mission.title}", _rule(), "  YOUR route:"]
    names = " -> ".join(mission.name_of(room) for room in route.path)
    lines += [*_wrap(names, "   "), f"   Total: {route.step_count} steps, {route.total_minutes:g} minutes.", ""]
    lines.append(f"  The assistant's route by {state.algorithm.value} ({state.algorithm.goal_text}):")
    lines += _plan_lines(state.selected_plan, mission)
    lines += ["", *_score_lines(score)]
    if state.show_comparison:
        lines += ["", "  Route                steps   minutes   locations examined",
                  f"  * Your route         {route.step_count:>5}   {route.total_minutes:>7g}   {'-':>10}"]
        for other in state.plans:
            marker = ">" if other.algorithm is state.algorithm else " "
            if other.found:
                lines.append(f"  {marker} {other.algorithm.value:<17}{other.total_hops:>5}   "
                             f"{other.total_minutes:>7g}   {other.nodes_expanded:>10}")
            else:
                lines.append(f"  {marker} {other.algorithm.value:<17}  no route found")
    if state.notice:
        lines += ["", f"  ! {state.notice}"]
    return lines


def _confirmed_lines(state: PlanConfirmedState) -> list[str]:
    mission, route = state.mission, state.route
    names = " -> ".join(mission.name_of(room) for room in route.path)
    return [*_wrap(names, "   "), f"   Total: {route.step_count} steps, {route.total_minutes:g} minutes.",
            *_score_lines(state.score)]


class TextUI:
    """Reads typed commands, turns them into Actions and prints the current screen."""

    def __init__(self, manager: StateManager, input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print) -> None:
        self._manager = manager
        self._input = input_fn
        self._output = output_fn

    def run(self) -> None:
        """Show screens and handle commands until the player quits."""
        while not self._manager.should_quit:
            state = self._manager.current
            if state is None:
                break
            self._output(render_state(state))
            try:
                line = self._input(settings.TEXT_UI_PROMPT)
            except EOFError:  # input ended (for example a piped file)
                break
            self.handle_command(line)

    def handle_command(self, line: str) -> None:
        """Turn one typed command into an Action (or handle quit and help)."""
        word = line.strip().lower()
        if word in ("quit", "exit", "q"):
            self._manager.request_quit()
        elif word == "help":
            self._output("Commands: " + ", ".join(sorted(_COMMANDS)) + ", quit")
        elif word == "":
            self._manager.handle_action(Action.CONFIRM)  # pressing Enter alone means ok
        elif word in _COMMANDS:
            self._manager.handle_action(_COMMANDS[word])
        else:
            self._output(f"Unknown command '{word}'. Type help to see the commands.")

    def run_demo(self, max_commands: int = 400) -> None:
        """Play a whole mission automatically (the --demo tour), echoing every command.

        The demo player reads each screen and decides what to type, so it works for
        every mission, not only the first one.
        """
        player = DemoPlayer()
        sent = 0
        self._output("AUTOMATIC DEMO: a script plays this mission. It already knows the best route "
                     "and asks for no hints,\nso a real player will find it harder.")
        while not self._manager.should_quit and sent < max_commands:
            state = self._manager.current
            if state is None:
                break
            self._output(render_state(state))
            command = player.next_command(state)
            if command is None:
                break
            self._output(f"{settings.TEXT_UI_PROMPT}{command}")
            self.handle_command(command)
            sent += 1

    def run_script(self, commands: Iterable[str]) -> None:
        """Play a fixed list of commands, echoing each one (the --demo tour)."""
        script = iter(commands)

        def scripted_input(prompt: str) -> str:
            try:
                command = next(script)
            except StopIteration:
                raise EOFError from None
            self._output(f"{prompt}{command}")
            return command

        self._input = scripted_input
        self.run()
