"""A plain text front end for the game (no window, no engine).

Why it exists: it lets you play and DEMONSTRATE everything the logic does in a
terminal, it makes end-to-end tests easy, and it is the planned last-resort
fallback if the 3D screens run late. The Panda3D screens (Phase 4B) read the
same state objects and send the same Actions.

Run it with:   python main.py --ui text        (add --demo for a scripted tour)

Layout rules every screen follows (so a first-time player always knows where to look):
    1. A header: which step of the game this is, and the mission name.
    2. Short sections with a CAPITAL title and indented lines.
    3. ONE short footer line naming the main commands (the full list appears when the
       player types `help`, so the same options are not repeated on every screen).
    4. Messages last, right above the prompt where the player is looking:
       good news starts with ">>" and problems or corrections with "!!".
Things the player is told ONCE (the welcome, "have you played before?", a short tip the first
time each screen appears, the map the first time route planning opens) are remembered in the
player profile and never repeated. `help`, `how` and `map` bring them back on request.
Everything is plain ASCII so that every terminal can show it.
"""

from __future__ import annotations

import difflib
import os
import textwrap
from collections.abc import Callable, Iterable

import settings
from ai.assistant import HintKind, HintLog
from core.events import Action
from core.state_manager import State, StateManager
from core.state_manager import StateId
from core.puzzle_states import PuzzleState
from core.extra_states import CharacterCollectionState, LevelSelectState, SyndromeFileState, TechChartState
from core.field_states import DIRECTIONS, FieldState
from world.simulation import SimState
from core.story_states import CutsceneState, LeadSelectionState
from core.states import (HeadquartersState, InstructionsState, TutorialState, MissionBriefingState, OptionsState,
                         PlanConfirmedState, RoutePlanningState, RouteReviewState, TeamSelectionState,
                         WelcomeState)
from mission.characters import Character
from mission.models import Mission
from mission.route_planner import RouteAlgorithm, RoutePlan
from mission.scoring import RouteScore
from mission.team import CoverageReport
from puzzles.chain import PuzzleBoard
from puzzles.view import PuzzleView
from story.briefing import Section
from story.syndrome import SyndromeFile, load_syndrome
from ui import panels
from ui.ascii_map import AsciiMap, Path, render_ascii_map
from ui.demo import DemoPlayer
from ui.panels import theme

# --- Commands ---------------------------------------------------------------------------------------
_ACTION_WORDS: dict[str, Action] = {
    "up": Action.NAV_UP, "down": Action.NAV_DOWN, "left": Action.NAV_LEFT, "right": Action.NAV_RIGHT,
    "select": Action.SELECT, "ok": Action.CONFIRM, "back": Action.BACK,
    "algo": Action.CYCLE_ALGORITHM, "compare": Action.TOGGLE_COMPARE, "undo": Action.UNDO_STEP,
    "finish": Action.FINISH_ROUTE, "hint": Action.ASK_HINT, "route": Action.ASK_ROUTE,
    "inspect": Action.INSPECT_PUZZLE, "start": Action.OPEN_PUZZLE, "solve": Action.OPEN_PUZZLE,  # `solve` is a hidden old alias
    "restart": Action.TEST_RESTART, "levels": Action.TEST_LEVELS,  # testing mode only
    "next": Action.NAV_RIGHT, "prev": Action.NAV_LEFT,
}
# Other words a player may reasonably type, and the command each one means.
_ALIASES: dict[str, str] = {
    "enter": "ok", "yes": "ok", "y": "ok", "confirm": "ok", "continue": "ok",
    "submit": "finish", "done": "finish", "complete": "finish",
    "pick": "select", "choose": "select", "toggle": "select",
    "return": "back", "algorithm": "algo", "tip": "hint",
    "objectives": "info", "objective": "info", "mission": "info", "status": "info", "team": "info",
    "instructions": "how", "guide": "how", "tutorial": "how", "rules": "how",
    "puzzle": "start", "unlock": "start", "interact": "start", "begin": "start", "open": "start", "use": "start",
    "examine": "inspect", "look": "inspect", "clue": "clues", "notes": "clues", "evidence": "clues",
    "stages": "syndrome", "file": "syndrome", "previous": "prev", "hints": "hint", "tab": "next",
}
_GO_WORDS = frozenset({"go", "goto", "walk", "move", "travel", "visit"})  # "enter <room>" works too
_QUIT_WORDS = frozenset({"quit", "exit", "q"})
_HELP_WORDS = frozenset({"help", "?", "h"})
_MENU_WORDS = ("up", "down", "left", "right", "ok")

_ALGORITHM_EXPLAINED: dict[RouteAlgorithm, str] = {
    RouteAlgorithm.BFS: "counts ROOMS, not minutes. It finds the route with the fewest rooms, "
                        "which is not always the fastest.",
    RouteAlgorithm.DIJKSTRA: "adds up MINUTES and always tries the cheapest room first. "
                             "It finds the fastest route.",
    RouteAlgorithm.A_STAR: "is Dijkstra plus a straight-line guess that aims at the goal. "
                           "Same fastest route, but it checks fewer rooms.",
}


# --- Small layout helpers --------------------------------------------------------------------------
def _rule(char: str = "=") -> str:
    return char * settings.TEXT_UI_WIDTH


def _wrap(text: str, indent: str = "   ", later: str | None = None) -> list[str]:
    return textwrap.wrap(text, settings.TEXT_UI_WIDTH, initial_indent=indent,
                         subsequent_indent=indent if later is None else later)


def _header(*lines: str) -> list[str]:
    return [_rule(), *(f" {line}" for line in lines), _rule()]


def _section(title: str) -> list[str]:
    return ["", f"  {title}"]


def _minutes(value: float) -> str:
    return f"{value:g} min"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _relevant_skills(character: Character, mission: Mission) -> str:
    """Only the skills this mission asks for (the others do not matter here)."""
    names = [name for name in settings.SKILL_NAMES if mission.required_skills.contains(name)]
    return " | ".join(f"{name} {character.skill(name)}" for name in names) or "(no special skills needed)"


def _coverage_lines(report: CoverageReport) -> list[str]:
    lines = []
    for entry in report.entries:
        mark = "OK     " if entry.is_met else "MISSING"
        best = f"{entry.best_level} ({entry.best_member})" if entry.best_member else "0"
        lines.append(f"   [{mark}] {entry.skill}: need {entry.required}, best on team {best}")
    return lines


def _step_title(state: State, number: int, text: str) -> str:
    """"STEP 2 OF 4 - MISSION BRIEFING" in the classic game, "LEVEL 1.1 - MISSION BRIEFING" in the story."""
    session = state.manager.session
    return f"LEVEL {session.level_code} - {text}" if session is not None else f"STEP {number} OF 4 - {text}"


def _title_line(mission: Mission) -> str:
    return f"{mission.title}  |  Difficulty: {mission.difficulty}"


def _tag(mission: Mission, room: str) -> str:
    tags = [label for label, test in (("START", room == mission.start),
                                      ("CHECKPOINT", room in mission.checkpoints),
                                      ("GOAL", room == mission.goal)) if test]
    return f" [{' '.join(tags)}]" if tags else ""


def _route_text(mission: Mission, rooms: Iterable[str]) -> str:
    return " -> ".join(f"{mission.name_of(room)}{_tag(mission, room)}" for room in rooms)


# --- Controls (one list per screen; also what "help" prints) ----------------------------------------
def _number_range(count: int) -> str:
    return "1" if count == 1 else f"1-{count}"


def controls_for(state: State) -> list[tuple[str, str]]:
    """(command, what it does) for the commands that work on this screen, and no others."""
    if isinstance(state, WelcomeState):
        rows = [("ok", "Begin (or press Enter)")]
    elif isinstance(state, CutsceneState):
        rows = [("ok", "Continue the story (or press Enter)")]
    elif isinstance(state, (InstructionsState, TutorialState)):
        rows = [("ok", "Go back to the menu (or press Enter)")]
    elif isinstance(state, OptionsState):
        rows = [(_number_range(len(state.options)), "Choose that option"),
                ("up / down", "Move the arrow >"), ("ok", "Confirm the option at the arrow (or press Enter)")]
    elif isinstance(state, TeamSelectionState):
        rows = [(_number_range(len(state.selection.candidates)), "Pick or drop that specialist"),
                ("up / down", "Move the arrow >"), ("select", "Pick or drop the specialist at the arrow"),
                ("ok", "Continue to the briefing (needs a full team)"), ("back", "Return to the menu")]
    elif isinstance(state, FieldState):
        rows = [("w a s d", "Walk north / west / south / east (add a number: w 3)"),
                ("run <dir>  sneak <dir>", "Move fast and loud, or slow and silent"),
                ("e", "Use the terminal (T) or the exit (X) you stand next to"), ("wait", "Stand still and listen for a moment"),
                ("hold", "Hold your breath: the infected lose you until you leave this room (corridor: 30 s); "
                         "then 60 s to recover"),
                ("hide", "Get into a hiding spot (H on the map) you stand at; hide again to come out"),
                ("treat", "Bind a bleeding wound (ONE treatment per level)"),
                ("assistant", "Switch the survival assistant on or off"),
                ("pause", "Freeze or unfreeze the world"), ("restart", "Start this level again"),
                ("back", "Leave the level (testing mode: nothing is saved)")]
    elif isinstance(state, SyndromeFileState) or isinstance(state, TechChartState):
        rows = [("ok", "Close this screen and go back (or press Enter)")]
    elif isinstance(state, LevelSelectState):
        rows = [(f"1-{len(state.entries)}", "Start that level in TEST MODE"), ("2.3  (a level code)", "Start that level"),
                ("m2  (a mission)", "Start from the first level of that mission"), ("lead", "Switch the character you play"),
                ("up / down", "Move the arrow >"), ("ok", "Start the level at the arrow"), ("back", "Return to the main menu")]
    elif isinstance(state, MissionBriefingState) and state.tabs:
        rows = [(f"1-{len(state.tabs)}", "Show that tab"), ("left / right", "Previous or next tab"),
                ("ok", "Start planning the route (or press Enter)"), ("syndrome", "Show the Hollow Syndrome file")]
        rows += _test_rows(state)
    elif isinstance(state, MissionBriefingState):
        rows = [("ok", "Start planning the route (or press Enter)"), ("back", "Change your team")]
    elif isinstance(state, RoutePlanningState):
        rows = _planning_controls(state)
    elif isinstance(state, PuzzleState):
        rows = _puzzle_controls(state)
    elif isinstance(state, RouteReviewState):
        rows = [("ok", "Continue (or press Enter)"), ("algo", "Show the route from another algorithm"),
                ("compare", "Show or hide the BFS / Dijkstra / A* table")]
    else:
        rows = []
    return rows + [("how", "Show how to play"), ("help", "Show these controls again"), ("quit", "Leave the game")]


def _test_rows(state: State) -> list[tuple[str, str]]:
    session = state.manager.session
    if session is None or not session.test_mode:
        return []
    return [("restart", "TESTING: restart this level"), ("levels", "TESTING: back to the level selection")]


def _puzzle_controls(state: PuzzleState) -> list[tuple[str, str]]:
    view = state.view
    rows: list[tuple[str, str]] = []
    if view.can_answer:
        rows.append(("<your answer>", "Type the answer and press Enter = Submit Answer"))
        rows += list(view.practice_commands)
        if view.hints_available:
            from core.hint_points import wallet_of
            wallet = wallet_of(state.manager)
            rows.append(("hint", f"Ask for a hint (asks first; costs {wallet.next_cost} hint points)"))
    if view.locked_out:
        rows.append(("reset", "End the lockout and get your attempts back"))
    if view.solved:
        rows.append(("ok", "Leave the puzzle (or press Enter)"))
    rows += [("clues", "Show every clue you have found"), ("return", "Return to Room (your progress is kept)")]
    return rows


def _planning_controls(state: RoutePlanningState) -> list[tuple[str, str]]:
    extra = [("clues", "Show the clues you have found")] if state.board is not None else []
    if state.puzzle_here:
        extra[0:0] = [("inspect", "Take a closer look at the puzzle here (Inspect Puzzle)"),
                      ("start", "Work on the puzzle here (Start Puzzle)")]
    if state.board is not None:
        extra.append(("syndrome", "Show the Hollow Syndrome file"))
    extra += _test_rows(state)
    if state.is_route_complete:
        return [("finish", "Submit your route (or press Enter)"),
                ("undo", "Take back a step if you want to change the route"),
                ("map", "Show the map"), ("info", "Show the mission objectives"), *extra]
    rows = [*extra, (_number_range(len(state.options)), "Travel to that room (for example: 2)"),
            ("up / down", "Move the arrow >, then ok to travel"),
            ("undo", "Take back your last step (free)"),
            ("hint", f"Ask for the next room (costs {settings.SCORE_PER_NEXT_ROOM_HINT} points)"),
            ("route", f"Ask for the whole route (costs {settings.SCORE_PER_ROUTE_HINT} points)"),
            ("map", "Show the map"), ("info", "Show the mission objectives")]
    if state.route.step_count == 0:
        rows.append(("back", "Return to the briefing"))
    return rows


def _controls_block(state: State) -> list[str]:
    rows = controls_for(state)
    width = max(len(command) for command, _ in rows)
    return ["", "  CONTROLS", *(f"   * {command:<{width}}  {meaning}" for command, meaning in rows)]


def footer_for(state: State) -> str:
    """The one short line shown under a screen. `help` has the full list."""
    if isinstance(state, WelcomeState):
        return "Type quit to leave"
    if isinstance(state, CutsceneState):
        return "Press Enter to continue  |  quit"
    if isinstance(state, (InstructionsState, TutorialState)):
        return "Press Enter to go back  |  quit"
    if isinstance(state, TeamSelectionState):
        return "Type a number to pick  |  ok to continue  |  help  |  quit"
    if isinstance(state, FieldState):
        return "w a s d move  |  run  sneak  e use  |  pause  restart  back  |  help"
    if isinstance(state, SyndromeFileState) or isinstance(state, TechChartState):
        return "Press Enter to go back  |  quit"
    if isinstance(state, CharacterCollectionState):
        return "up / down: next character  |  Enter: back  |  quit"
    if isinstance(state, LevelSelectState):
        return "Type a level (1-%d or 2.3)  |  lead  |  back  |  help  |  quit" % len(state.entries)
    if isinstance(state, MissionBriefingState) and state.tabs:
        return "1-%d or left/right: tabs  |  ok to start  |  help  |  quit" % len(state.tabs)
    if isinstance(state, MissionBriefingState):
        return "ok to start planning  |  back  |  help  |  quit"
    if isinstance(state, PuzzleState):
        view = state.view
        if view.solved:
            return "ok to leave  |  clues  |  help  |  quit"
        if view.locked_out:
            return "reset to try again  |  return  |  help  |  quit"
        hint = "hint  " if view.hints_available else ""
        return f"Type your answer  |  {hint}clues  return  |  help  |  quit"
    if isinstance(state, RoutePlanningState):
        if state.is_route_complete:
            return "finish to submit  |  undo  |  help  |  quit"
        solve = "inspect  start  " if state.puzzle_here else ""
        return f"Type a number  |  {solve}undo  hint  |  help  |  quit"
    if isinstance(state, RouteReviewState):
        return "ok to continue  |  compare  algo  |  help  |  quit"
    return "Type a number  |  help  |  quit"


def _paint_all(role: str, lines: list[str]) -> list[str]:
    return [theme.paint(role, line) for line in lines]


def _messages(state: State) -> list[str]:
    """Messages under a screen, each kind in its own look: story lines, evidence (documents), good news (objectives),
    inspections and hints (puzzle), warnings (danger). Controls hints are never mixed in here."""
    lines: list[str] = []
    W = settings.TEXT_UI_WIDTH - 2  # panels in messages are indented by two spaces
    story = getattr(state, "story_lines", [])
    if story:
        lines.append("")
        for text in story:
            lines += _paint_all("story", _wrap(f"| {text}", "  ", "    "))
    for clue in getattr(state, "clue_lines", []):
        lines += ["", "  " + panels.header("document", "EVIDENCE", width=W)]
        lines += ["  " + panels.rail("document", row) for row in panels.wrap(f"CLUE FOUND: {clue}", W - 4, "", "     ")]
    inspect = getattr(state, "inspect_lines", [])
    if inspect:
        lines += ["", "  " + panels.header("puzzle", "INSPECT PUZZLE", width=W)]
        for text in inspect:
            lines += ["  " + panels.rail("puzzle", row) for row in panels.wrap(text, W - 4)]
    practice = getattr(state, "practice_lines", [])
    for text in practice:
        lines += ["", "  " + panels.header("puzzle", "TEST RIG", width=W)]
        lines += ["  " + panels.rail("puzzle", row) for row in panels.wrap(text, W - 4)]
    for text in getattr(state, "hint_lines", []):
        if text.startswith("WARNING:"):
            lines += ["", *("  " + row for row in panels.warning(text.removeprefix("WARNING: "), "HINT WARNING", W))]
        else:
            lines += ["", "  " + panels.header("puzzle", "HINT", width=W)]
            lines += ["  " + panels.rail("puzzle", row) for row in panels.wrap(text, W - 4)]
    announcement = getattr(state, "announcement", "")
    if announcement:
        lines += ["", *_paint_all("objective", _wrap(f">> {announcement}", "  ", "     "))]
    notice = getattr(state, "notice", "")
    if notice:
        lines += ["", "  " + theme.paint("warning", panels.ICONS["warning"] + " WARNING"),
                  *_paint_all("warning", _wrap(f"!! {notice}", "  ", "     "))]
    return lines


# --- The screens ---------------------------------------------------------------------------------------
def render_state(state: State, compact: bool = False) -> str:
    """The screen for a state as plain text.

    The default ends with the full CONTROLS list (complete, and what tests and other front ends
    can rely on). `compact=True` ends with one short footer line instead: that is what a player sees.
    """
    lines: list[str] = []
    if isinstance(state, WelcomeState):
        lines += _welcome_screen(state)
    elif isinstance(state, CutsceneState):
        lines += _cutscene_screen(state)
    elif isinstance(state, SyndromeFileState):
        lines += _syndrome_screen(state)
    elif isinstance(state, TechChartState):
        lines += _tech_chart_screen(state)
    elif isinstance(state, CharacterCollectionState):
        lines += _collection_screen(state)
    elif isinstance(state, LevelSelectState):
        lines += _level_select_screen(state)
    elif isinstance(state, FieldState):
        lines += _field_screen(state)
    elif isinstance(state, LeadSelectionState):
        lines += [*_menu_screen(state), *_section("ABOUT THEM")]
        for person in state.characters:
            lines += _wrap(f"{person.name}: {person.bio}", "   ", "     ")
    elif isinstance(state, PlanConfirmedState):
        lines += _confirmed_screen(state)
    elif isinstance(state, OptionsState):
        lines += _menu_screen(state)
    elif isinstance(state, (InstructionsState, TutorialState)):
        lines += [*_header("HOW TO PLAY"), "", *state.lines]
    elif isinstance(state, TeamSelectionState):
        lines += _team_screen(state)
    elif isinstance(state, MissionBriefingState):
        lines += _briefing_screen(state)
    elif isinstance(state, RoutePlanningState):
        lines += _planning_screen(state)
    elif isinstance(state, PuzzleState):
        lines += _puzzle_screen(state)
    elif isinstance(state, RouteReviewState):
        lines += _review_screen(state)
    lines += ["", f"  {footer_for(state)}"] if compact else _controls_block(state)
    lines += _messages(state)
    return "\n".join(lines)


def _syndrome_lines(file: SyndromeFile, compact: bool = False) -> list[str]:
    """The Hollow Syndrome progression as a medical research file: every stage, in order, from one data file."""
    role, width = "document", settings.TEXT_UI_WIDTH
    lines = [panels.header(role, "MEDICAL RESEARCH FILE", "RESTRICTED"), panels.rail(role, theme.paint("title", file.title))]
    lines += panels.body(role, panels.wrap(f"{file.source}. {file.note}", width - 4))
    timeline = "  ->  ".join(f"[{st.number} {st.name.upper()}]" for st in file.stages)
    lines += [panels.rail(role), panels.rail(role, theme.paint("objective", timeline)), panels.rail(role)]
    for index, stage in enumerate(file.stages):
        lines.append(panels.rail(role, theme.paint("title", f"STAGE {stage.number} - {stage.name.upper()}")))
        for label, text in (("Symptoms", stage.symptoms), ("Behaviour", stage.behaviour), ("Consequences", stage.consequences)):
            lines += panels.body(role, panels.wrap(f"{label + ':':<14}{text}", width - 4, "  ", "  " + " " * 14))
        if index < len(file.stages) - 1:
            lines += [panels.rail(role)] if compact else [panels.rail(role, "     |"), panels.rail(role, "     v")]
    lines.append(panels.footer(role))
    return lines


def _syndrome_screen(state: SyndromeFileState) -> list[str]:
    return _syndrome_lines(state.file)


def _collection_screen(state: CharacterCollectionState) -> list[str]:
    """Delivery A: the character collection (locked characters stay ???)."""
    lines = _header("CHARACTERS", "Everyone the story has introduced so far")
    for i, e in enumerate(state.entries):
        mark = ">" if i == state.selected else " "
        lines.append(f" {mark} {i + 1:2d}. " + (f"{e.name} - {e.role}" if not e.locked else "??? (locked: not met yet)"))
    entry = state.entries[state.selected] if state.entries else None
    if entry is not None and not entry.locked:
        lines += ["", f"  {entry.name.upper()}  -  {entry.role}" + (f"  [{entry.kind}]" if entry.kind else "")]
        if entry.first_seen:
            lines += _wrap(f"First met: {entry.first_seen}", "  ", "  ")
        facts = state.facts(entry.cid) if hasattr(state, "facts") else None
        if facts:
            seen = ", ".join(facts["levels"]) or "-"
            lines.append(f"  So far: {facts['scenes']} scenes, {facts['lines']} lines heard (levels {seen})")
        if entry.skills:
            lines.append("  Skills: " + "  ".join(f"{k.title()} {v}/10" for k, v in entry.skills))
        if entry.bio:
            lines += _wrap(entry.bio, "  ", "  ")
    return lines


def _tech_chart_screen(state: TechChartState) -> list[str]:
    lines = _header(state.title)
    lines += ["", *_wrap(state.note, "  ")]
    kind = ""
    for row in state.rows:
        if row["kind"] != kind:
            kind = row["kind"]
            lines += ["", f"  {kind.upper()}"]
        lines += _wrap(f"{row['name']}  [{row['cost']}]" if row["cost"] != "-" else row["name"], "   * ", "     ")
        lines += _wrap(row["used"], "       ", "       ")
    return lines


def _level_select_screen(state: LevelSelectState) -> list[str]:
    lines = [*_header("LEVEL SELECT - TESTING / DEVELOPER MODE"),
             *panels.warning("This is a testing feature. A level started here is a temporary copy: your real campaign "
                             "progress and saved game are NOT changed.", "TESTING MODE"),
             "", f"  Playing as: {state.lead_name}   (type lead to switch)"]
    mission = 0
    for index, entry in enumerate(state.entries):
        if entry.mission_number != mission:
            mission = entry.mission_number
            lines += ["", f"  MISSION {mission} - {entry.mission_title}   (type m{mission} to start it)"]
        arrow = ">" if index == state.cursor else " "
        lines.append(f"   {arrow} {index + 1}. Level {entry.code}  {entry.title}")
    return lines


_GLYPH_LEGEND = "@ you  I infected  ! chasing  T terminal  t solved  H hide X exit # wall"


def _field_screen(state: FieldState) -> list[str]:
    """FIELD MODE: the map around the player (the camera follows), the status, and what just happened."""
    sim, world = state.sim, state.sim.world
    left, top = state.camera.follow(world, sim.player.x, sim.player.y)
    solved_rooms = {room for room in state.board.rooms if state.board.slot(room).puzzle.solved}  # type: ignore[union-attr]
    terminals = {tile: room for tile, room in sim.level.terminals}
    enemy_at = {e.tile: e for e in sim.enemies}
    lines = _header(f"FIELD MODE - LEVEL {state.level_code}", state.mission.title)
    if state.coach is not None:  # the practice course: a coach line names the next thing to do
        lines += ["", panels.header("objective", "FIELD TRAINING"), *panels.body("objective", panels.wrap(state.coach.line(state), settings.TEXT_UI_WIDTH - 4)), panels.footer("objective")]
    else:
        lines += ["", "  " + theme.paint("warning", "/!\\ FIELD MODE is a testing start: nothing here is saved.")]
    lines.append("")
    for y in range(top, min(top + state.camera.view_height, world.height)):
        row = []
        for x in range(left, min(left + state.camera.view_width, world.width)):
            ch = world.tile_at(x, y)
            if (x, y) == sim.player.tile:
                ch = "@"
            elif (x, y) in enemy_at:
                ch = "!" if enemy_at[(x, y)].state.name in ("CHASE", "ATTACK") else "I"
            elif ch == "T":
                ch = "t" if terminals[(x, y)] in solved_rooms else "T"
            elif (x, y) in getattr(sim, "discovered_spots", ()):  # Delivery A: only spots already found
                ch = "H"
            elif ch == "S":
                ch = "."
            row.append(ch)
        lines.append("  " + "".join(row))
    lines += ["", f"  {_GLYPH_LEGEND}"]
    room = state.sim.room_at(sim.player.tile)
    status = (f"Room: {state.mission.name_of(room) if room else 'corridor'}   Mode: {sim.player.mode}   "
              f"Puzzles: {state.solved}/{state.total_puzzles}   Infected: {len(sim.enemies)}"
              + (f" ({', '.join(getattr(e, 'kind', 'normal') for e in sim.enemies)})" if sim.enemies else ""))
    lines += _wrap(status, "  ", "    ")
    if hasattr(state, "stealth_status"):
        lines += _wrap(state.stealth_status() + ("   (type hold)" if state.stealth_status() == "STEALTH READY" else ""),
                       "  ", "    ")
    if hasattr(state, "survival_status"):
        lines += _wrap(state.survival_status(), "  ", "    ")
        advice = state.survival_advice()
        if advice is not None:
            lines += _wrap("ASSISTANT: " + advice["text"], "  ", "    ")
    left_to_visit = state.remaining_checkpoints()
    if left_to_visit:
        lines += _wrap("Still to visit: " + ", ".join(state.mission.name_of(c) for c in left_to_visit), "  ", "    ")
    banner = {SimState.PAUSED: "PAUSED. The world is frozen.", SimState.CAUGHT: f"CAUGHT by {sim.caught_by}. Type restart.",
              SimState.WON: "LEVEL CLEAR (field mode). Type back to leave or restart to play again."}.get(sim.state)
    if banner:
        lines += ["", *("  " + row for row in panels.warning(banner, "STATUS", settings.TEXT_UI_WIDTH - 2))]
    near = sim.nearby()
    if near is not None and sim.state is SimState.RUNNING:
        lines += ["", "  " + panels.control_hint("e = " + ("use the terminal" if near[0] == "terminal" else "use the exit"))]
    for text in state.messages:
        lines += _wrap(text, "  ", "    ")
    return lines


def _test_banner(state: State) -> list[str]:
    session = state.manager.session
    if session is None or not session.test_mode:
        return []
    return ["", "  " + theme.paint("warning", "/!\\ TESTING MODE: nothing is saved.  restart | levels")]


def _cutscene_screen(state: CutsceneState) -> list[str]:
    """A cutscene page in the look of its kind: story (present), memory (flashback), document, or a title card."""
    scene, width = state.scene, settings.TEXT_UI_WIDTH
    number = f"RECORD {state.record_number:03d}"
    if scene.kind == "card":
        frame = scene.label or "MISSION"
        lines = [panels.header("story", frame, number), "", theme.paint("title", state.title.center(width).rstrip()), ""]
        for line in state.lines:
            lines += [row.center(width).rstrip() for row in panels.wrap(line.text, width - 10)] + [""]
        return lines + [panels.footer("story")]
    memory = scene.is_flashback
    role = "memory" if memory else ("document" if scene.kind == "document" else "story")
    label = {"story": "STORY", "memory": "MEMORY", "document": "DOCUMENT"}[role]
    if memory:  # a memory: a wavy frame and the name of the person who remembers it. No record number.
        lines = [panels.header(role, label), panels.rail(role, theme.paint("dim", settings.TITLE_STORY_HEADER)),
                 *panels.body(role, [theme.paint("memory", f"FLASHBACK // {scene.subtitle.upper()}")])]
    else:
        lines = [panels.header(role, label, number),
                 panels.rail(role, theme.paint("dim", f"{settings.TITLE_STORY_HEADER}  //  CLASSIFIED RECORD // {state.record_number:03d}"))]
    if role == "document":
        lines.append(panels.stamp("CONFIDENTIAL"))
    lines += ["", "  " + theme.paint("title", state.title.upper()), ""]
    way_in_and_out = (scene.transition_in, scene.transition_out) if memory else ()
    if scene.panel == "syndrome" and state.is_first_page_of_scene:
        lines = [panels.header(role, label, number), *_syndrome_lines(load_syndrome())[1:]]
    else:
        for line in state.lines:
            if line.text in way_in_and_out and not line.who:
                lines += [theme.paint("memory", "  " + row) for row in panels.wrap(f"~ {line.text} ~", width - 4, "", "  ")]
            elif line.who:
                lines += panels.dialogue(role, line.who, line.text)
            else:
                lines += panels.wrap(line.text, width - 4, "  ", "  ")
            lines.append("")
    left = {"story": " TRANSMISSION IN PROGRESS...", "memory": " MEMORY IN PROGRESS...", "document": " DOCUMENT ON SCREEN..."}[role]
    right = f"{state.page_number:02d} / {state.page_count:02d} "
    lines += [theme.paint(role, ("~" if memory else "-") * width), left + right.rjust(width - len(left))]
    return lines


def _welcome_screen(state: WelcomeState) -> list[str]:
    width = settings.TEXT_UI_WIDTH
    tagline = textwrap.wrap(state.tagline, width - 10) or [""]
    subtitle = [state.subtitle.center(width).rstrip()] if getattr(state, "subtitle", "") else []
    lines = [_rule(), "", state.title.upper().center(width).rstrip(), *subtitle, *(t.center(width).rstrip() for t in tagline),
             "", _rule(), ""]
    lines += [f"   {line}" for line in state.lines]
    lines += ["", f"   {state.prompt}"]
    return lines


def _option_lines(state: OptionsState) -> list[str]:
    lines = []
    for index, option in enumerate(state.options):
        arrow = ">" if index == state.selected_index else " "
        lines.append(f"   {arrow} {index + 1}. {option.label}")
    return lines


def _menu_screen(state: OptionsState) -> list[str]:
    lines = _header(state.title.upper(), state.subtitle) if state.subtitle else _header(state.title.upper())
    return [*lines, "", *_option_lines(state)]


def _team_screen(state: TeamSelectionState) -> list[str]:
    mission, selection = state.mission, state.selection
    lines = _header("STEP 1 OF 4 - CHOOSE YOUR TEAM", _title_line(mission))
    if selection.is_complete:
        intro = "Your team is full. Type ok to continue, or pick a name again to swap someone out."
    else:
        intro = (f"Pick {_plural(selection.team_size, 'specialist')} ({selection.slots_left} left to pick). "
                 "Skills shown are the ones this mission needs.")
    lines += ["", *_wrap(intro, "  ")]
    lines += _section("SPECIALISTS")
    for index, person in enumerate(selection.candidates):
        arrow = ">" if index == state.cursor else " "
        box = "x" if selection.is_chosen(person.id) else " "
        lines.append(f"   {arrow} {index + 1}. [{box}] {person.name} - {person.role}")
        lines.append(f"            {_relevant_skills(person, mission)}")
    professor = selection.roster.professor
    lines += _section("ALWAYS ON YOUR TEAM")
    lines.append(f"     {professor.name}: {_relevant_skills(professor, mission)}")
    lines += _section("SKILL CHECK (the best person on the team counts)")
    lines += _coverage_lines(state.coverage())
    return lines


def _mission_panel(mission: Mission, team: Iterable[Character], coverage: CoverageReport | None,
                   you: str | None = None) -> list[str]:
    """Objective, the three kinds of location, and the team: used by the briefing and by `info`."""
    lines = _section("OBJECTIVE")
    lines += _wrap(mission.objective_text())
    lines += _section("PLACES")
    lines.append(f"   START       {mission.name_of(mission.start)}")
    fixed = mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED
    for number, checkpoint in enumerate(mission.checkpoints, start=1):
        label = f"CHECKPOINT {number}" if fixed else "CHECKPOINT"
        lines.append(f"   {label:<11} {mission.name_of(checkpoint)}")
    if len(mission.checkpoints) > 1:
        lines.append("               (visit them in this order)" if fixed else "               (visit them in any order)")
    for first, second in mission.before:
        lines.append(f"   RULE        {mission.name_of(first)} before {mission.name_of(second)}")
    lines.append(f"   GOAL        {mission.name_of(mission.goal)}")
    lines += _section("YOUR TEAM (skills this mission needs)")
    crew = list(team)
    labels = [f"{person.name} (you)" if person.id == you else person.name for person in crew]
    width = max([14, *(len(label) for label in labels)])
    for person, label in zip(crew, labels):
        lines.append(f"   {label:<{width}} {_relevant_skills(person, mission)}")
    if coverage is not None:
        lines += _section("SKILL CHECK")
        lines += _coverage_lines(coverage)
    return lines


def _section_lines(section: Section) -> list[str]:
    """One briefing section in the look of its style (objectives, warnings, controls, documents or plain story)."""
    W = settings.TEXT_UI_WIDTH
    if section.style == "document" and not section.lines:
        return _syndrome_lines(load_syndrome(), compact=True)
    role = {"objective": "objective", "warning": "warning", "document": "document", "controls": "controls"}.get(section.style, "story")
    if role == "controls":
        rows = [row for line in section.lines for row in panels.wrap(line, W - 4, "", "    ")]
        return [panels.control_hint(section.heading.lower()), *(f"  {panels.theme.paint('controls', row)}" for row in rows)]
    lines = [panels.header(role, section.heading)]
    for line in section.lines:
        lines += panels.body(role, panels.wrap(line, W - 4, "", "  "))
    return lines + [panels.footer(role)]


def _briefing_tabs(state: MissionBriefingState) -> list[str]:
    mission = state.mission
    lines = _header(_step_title(state, 2, "MISSION BRIEFING"), _title_line(mission))
    lines += _test_banner(state)
    bar = " ".join(f"[{i + 1} {t.title}]" if i == state.tab_index else f"{i + 1} {t.title}" for i, t in enumerate(state.tabs))
    lines += ["", "  " + theme.paint("title", bar), ""]
    tab = state.tab
    assert tab is not None
    for section in tab.sections:
        lines += _section_lines(section)
    return lines


def _briefing_screen(state: MissionBriefingState) -> list[str]:
    if state.tabs:
        return _briefing_tabs(state)
    mission = state.mission
    lines = _header(_step_title(state, 2, "MISSION BRIEFING"), _title_line(mission))
    lines += _section("STORY")
    lines += _wrap(mission.briefing)
    session = state.manager.session
    lines += _mission_panel(mission, state.selection.team, state.coverage, session.lead.id if session else None)
    if not state.coverage.all_met:
        lines += ["", *_wrap("!! Some skills are missing. You can still go, or type back to change the team.", "  ", "     ")]
    return lines


def _path_text(mission: Mission, path: Path) -> str:
    """One path as a plain sentence fragment: 'Prototype Lab <-> The Vault, 10 min'."""
    arrow = "->" if path.one_way else "<->"
    notes = (" (one-way)" if path.one_way else "") + (", BLOCKED" if not path.is_open else "")
    return f"{mission.name_of(path.origin)} {arrow} {mission.name_of(path.target)}, {_minutes(path.minutes)}{notes}"


def _map_lines(state: RoutePlanningState) -> list[str]:
    """The picture of the building (see ui/ascii_map.py), or a plain list if it cannot be drawn."""
    mission, route = state.mission, state.route
    picture = render_ascii_map(mission, state.graph, route.current, set(route.path) - {route.current},
                               settings.TEXT_UI_WIDTH - 4)
    if picture is None:
        return _map_list_lines(state)
    lines = ["  MAP  (numbers are minutes of travel; the marker shows where the team is)", ""]
    lines += [f"  {line}" if line else "" for line in picture.lines]
    lines += ["", "  Key: [START] [CHECKPOINT] [GOAL]   ---- path   > one-way path"]
    lines += _map_extra_lines(mission, picture)
    return lines


def _map_extra_lines(mission: Mission, picture: AsciiMap) -> list[str]:
    """Paths the picture could not show clearly, and every one-way path, as plain text."""
    lines: list[str] = []
    if picture.listed:
        lines.append("  Also on the map:")
        for path in picture.listed:
            lines += _wrap(_path_text(mission, path), "   - ", "     ")
    one_way = [p for p in picture.one_way if p not in picture.listed]
    if one_way:
        lines.append("  One-way (you cannot walk it backwards):")
        for path in one_way:
            lines += _wrap(_path_text(mission, path), "   - ", "     ")
    return lines


def _map_list_lines(state: RoutePlanningState) -> list[str]:
    """Fallback when there are no positions: every room with its exits, as a list."""
    mission, graph = state.mission, state.graph
    visited = set(state.route.path)
    lines = ["  MAP  (@ you are here, * visited; numbers are minutes of travel)"]
    for room in graph.locations():
        marker = "@" if room == state.route.current else ("*" if room in visited else " ")
        exits = []
        for target, minutes, is_open in graph.connections_from(room):
            note = "" if is_open else ", BLOCKED"
            if not graph.is_step_open(target, room):
                note += ", one-way"
            exits.append(f"{mission.name_of(target)} {minutes:g}{note}")
        text = f"{marker} {mission.name_of(room)}{_tag(mission, room)}: {' | '.join(exits) or 'no exits'}"
        lines += _wrap(text, "   ", "       ")
    return lines


def render_map(state: RoutePlanningState) -> str:
    """The map on request (the `map` command). Not drawn on every step."""
    return "\n".join(["", *_map_lines(state)])


def render_info(state: RoutePlanningState) -> str:
    """The mission objectives on request (the `info` command)."""
    session = state.manager.session
    return "\n".join(["", *_mission_panel(state.mission, state.selection.team, None,
                                         session.lead.id if session else None)])


def _objectives_panel(state: RoutePlanningState) -> list[str]:
    """The dedicated objective panel: the MAIN objective first, then the steps with a progress bar, then bonus goals."""
    mission, W, role = state.mission, settings.TEXT_UI_WIDTH, "objective"
    rows = state.objectives()
    done = sum(1 for row in rows if row.done)
    lines = ["", panels.header(role, "OBJECTIVES", "PROGRESS " + panels.progress_bar(done, len(rows)))]
    lines += panels.body(role, panels.wrap(f"MAIN  Reach {mission.name_of(mission.goal)} with every step below done.", W - 4, "", "      "))
    lines.append(panels.rail(role, "STEPS"))
    for row in _objective_lines(state):
        lines += panels.body(role, panels.wrap(row.strip(), W - 4, "  ", "        "))
    if state.board is not None:
        no_hints = "ok" if state.hints.count == 0 else "lost"
        no_lock = "ok" if state.board.penalty_minutes == 0 else "lost"
        lines.append(panels.rail(role, f"BONUS  no hints [{no_hints}]   no puzzle lockouts [{no_lock}]"))
    return lines + [panels.footer(role)]


def _objective_lines(state: RoutePlanningState) -> list[str]:
    mission = state.mission
    fixed = mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED
    lines = []
    count = 0
    rows = state.objectives()
    name_width = max(len(mission.name_of(row.location_id)) for row in rows)
    for row in rows:
        label = row.role
        if row.role == "CHECKPOINT":
            count += 1
            label = f"CHECKPOINT {count}" if fixed else "CHECKPOINT"
        box = "x" if row.done else " "
        lines.append(f"   [{box}] {label:<13} {mission.name_of(row.location_id):<{name_width}}  {row.note}")
    return lines


def _option_label(state: RoutePlanningState, room: str) -> str:
    """The room's name plus what it is for (CHECKPOINT, GOAL) and whether it counts right now."""
    mission, route = state.mission, state.route
    name = mission.name_of(room)
    remaining = route.remaining_checkpoints()
    notes = []
    if room in mission.checkpoints:
        if room not in remaining:
            notes.append("CHECKPOINT - done")
        elif (mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED and room != remaining[0]):
            notes.append("CHECKPOINT - not next yet")
        else:
            notes.append("CHECKPOINT")
    if room == mission.goal:
        notes.append("GOAL - checkpoints missing" if remaining else "GOAL - locked" if state.goal_locked else "GOAL")
    if room == mission.start:
        notes.append("START")
    if tag := state.puzzle_tag(room):
        notes.append(tag)
    return f"{name}  [{'; '.join(notes)}]" if notes else name


def _planning_screen(state: RoutePlanningState) -> list[str]:
    mission, route = state.mission, state.route
    lines = _header(_step_title(state, 3, "PLAN YOUR ROUTE"), _title_line(mission))
    if route.step_count == 0:
        lines += _section("OBJECTIVE")
        lines += _wrap(mission.objective_text())
    lines += _test_banner(state)
    lines += _objectives_panel(state)
    if route.step_count == 0 and state.show_overview:
        lines += ["", *_map_lines(state)]
    lines += _section(f"YOUR ROUTE SO FAR ({_plural(route.step_count, 'step')}, {_minutes(route.total_minutes)})")
    lines += _wrap(_route_text(mission, route.path))
    if state.board is not None and state.board.penalty_minutes:
        lines += _wrap(f"Puzzle lockout penalties: {_minutes(state.board.penalty_minutes)} (already in the time above).")
    if state.puzzle_here and state.board is not None and not state.board.slot(route.current).puzzle.solved:  # type: ignore[union-attr]
        lines += _section("INTERACTIVE PUZZLE IN THIS ROOM")
        lines += _wrap(f"{state.board.slot(route.current).puzzle.title} - " + state.puzzle_note(route.current) + ".")  # type: ignore[union-attr]
        if state.inspect_lines:
            lines += _wrap(" ".join(state.inspect_lines))

    if state.is_route_complete:
        lines += ["", "  *** YOUR ROUTE IS COMPLETE ***",
                  *_wrap(f"You are at {mission.name_of(route.current)} and every checkpoint is done. "
                         "There is nothing more to visit.")]
        lines += ["", "  NEXT STEP:  type finish (or press Enter) to submit your route."]
    else:
        lines += _section(f"YOU ARE IN: {mission.name_of(route.current)}.  WHERE TO NEXT?")
        if not state.options:
            lines.append("     No exits from here. Type undo to step back.")
        labels = [_option_label(state, room) for room, _ in state.options]
        width = max((len(label) for label in labels), default=0)
        for index, ((room, minutes), label) in enumerate(zip(state.options, labels)):
            arrow = ">" if index == state.cursor else " "
            lines.append(f"   {arrow} {index + 1}. {label:<{width}}   {_minutes(minutes)}")

    if state.hints.count or state.last_hint is not None:  # nothing about the assistant until it has been used
        lines += _section("ASSISTANT")
        spent = state.hints.total_cost
        lines.append(f"   Hints used: {state.hints.count}" + (f" (-{spent} points so far)" if state.hints.count else ""))
    if state.last_hint is not None:
        hint = state.last_hint
        label = "free" if not hint.charged else f"hint {hint.number}, -{hint.cost} points"
        lines += _wrap(f"Assistant ({label}): {hint.text}", "   ", "     ")
    return lines


def _plan_lines(plan: RoutePlan, mission: Mission) -> list[str]:
    if not plan.found:
        return [f"   No route: {plan.reason}"]
    lines = [*_wrap(_route_text(mission, plan.path)),
             f"   {_plural(plan.total_hops, 'step')}, {_minutes(plan.total_minutes)}, "
             f"{_plural(plan.nodes_expanded, 'room')} checked by the search."]
    for number, leg in enumerate(plan.legs, start=1):
        lines.append(f"   Leg {number}: {mission.name_of(leg.origin)} to {mission.name_of(leg.destination)} "
                     f"({_minutes(leg.minutes)})")
    return lines


def _hint_penalty_text(score: RouteScore, hints: HintLog | None) -> str:
    if score.hints_used == 0:
        return "no hints used"
    if hints is None:
        return f"{_plural(score.hints_used, 'hint')}"
    parts = []
    next_room = hints.count_of(HintKind.NEXT_ROOM)
    whole = hints.count_of(HintKind.REMAINING_ROUTE)
    if next_room:
        parts.append(f"{next_room} next-room x {settings.SCORE_PER_NEXT_ROOM_HINT}")
    if whole:
        parts.append(f"{whole} whole-route x {settings.SCORE_PER_ROUTE_HINT}")
    return " + ".join(parts)


def _score_lines(score: RouteScore, hints: HintLog | None) -> list[str]:
    """The score as simple arithmetic: start, minus each penalty, equals the final score."""
    if score.is_best_route:
        time_why = "your route is as fast as the best route"
    else:
        time_why = (f"{score.extra_minutes:g} min slower than the best route "
                    f"x {settings.SCORE_PER_EXTRA_MINUTE} points")
    lines = _section("SCORE")
    lines += [f"   Your travel time: {score.player_minutes:g} min   (best possible: {score.best_minutes:g} min)",
              "",
              f"   Start             {settings.SCORE_MAX:>5}",
              f"   Time penalty      {-score.time_penalty:>5}   {time_why}",
              f"   Hint penalty      {-score.hint_penalty:>5}   {_hint_penalty_text(score, hints)}",
              "                     -----"]
    if score.was_capped:
        lines.append(f"   Total would be    {score.raw_points:>5}   (the lowest possible score is 0)")
    lines.append(f"   FINAL SCORE       {score.points:>5} / {settings.SCORE_MAX}   {score.rating}")
    if score.was_capped:
        reason = ("extra travel time" if score.time_penalty >= score.hint_penalty else "hints")
        lines += _wrap(f"The penalties ({score.time_penalty + score.hint_penalty} points) were more than the "
                       f"{settings.SCORE_MAX} you start with, so the score stops at 0. "
                       f"Most of the loss came from {reason}.")
    top_hints = settings.SCORE_TOP_RATING_MAX_HINTS
    top_rule = " (and no hints)" if top_hints == 0 else f" (and at most {_plural(top_hints, 'hint')})"
    ratings = ", ".join(f"{title} {minimum}+" + (top_rule if i == 0 else "")
                        for i, (minimum, title) in enumerate(settings.SCORE_RATINGS[:-1]))
    lines += _wrap(f"Ratings: {ratings}, otherwise {settings.SCORE_RATINGS[-1][1]}.", "   ")
    return lines


def _takeaway_lines(state: RouteReviewState) -> list[str]:
    plans = {plan.algorithm: plan for plan in state.plans if plan.found}
    lines: list[str] = []
    bfs, dijkstra, a_star = (plans.get(a) for a in (RouteAlgorithm.BFS, RouteAlgorithm.DIJKSTRA, RouteAlgorithm.A_STAR))
    if bfs and dijkstra:
        if bfs.total_minutes > dijkstra.total_minutes:
            lines.append(f"BFS found the route with the fewest rooms ({bfs.total_hops}) but it takes "
                         f"{bfs.total_minutes:g} min. Dijkstra needs {dijkstra.total_minutes:g} min "
                         "(fewest rooms is not always fastest).")
        else:
            lines.append("On this map the fewest-rooms route is also the fastest route, so BFS, "
                         "Dijkstra and A* agree on the time.")
    if dijkstra and a_star:
        saved = dijkstra.nodes_expanded - a_star.nodes_expanded
        if saved > 0:
            lines.append(f"A* gets the same time as Dijkstra but checks {_plural(saved, 'room')} fewer.")
        else:
            lines.append("A* and Dijkstra checked the same number of rooms on this small map.")
    return lines


def _review_screen(state: RouteReviewState) -> list[str]:
    mission, route = state.mission, state.route
    lines = _header(_step_title(state, 4, "ROUTE REVIEW"), _title_line(mission))
    lines += _section(f"YOUR ROUTE ({_plural(route.step_count, 'step')}, {_minutes(route.total_minutes)})")
    lines += _wrap(_route_text(mission, route.path))
    lines += _score_lines(state.score, state.hints)
    lines += _section(f"BEST ROUTE BY {state.algorithm.value.upper()} ({state.algorithm.goal_text})")
    lines += _wrap(f"{state.algorithm.value} {_ALGORITHM_EXPLAINED[state.algorithm]}")
    lines += _plan_lines(state.selected_plan, mission)
    if state.show_comparison:
        lines += _section("COMPARISON")
        lines += ["   Method        Steps  Minutes  Rooms checked",
                  f"   Your route    {route.step_count:>5}  {route.total_minutes:>7g}  {'-':>13}"]
        for other in state.plans:
            marker = ">" if other.algorithm is state.algorithm else " "
            if other.found:
                lines.append(f" {marker} {other.algorithm.value:<12}{other.total_hops:>5}  "
                             f"{other.total_minutes:>7g}  {other.nodes_expanded:>13}")
            else:
                lines.append(f" {marker} {other.algorithm.value:<12}  no route found")
        lines += _section("WHAT THIS MEANS")
        for algorithm, text in _ALGORITHM_EXPLAINED.items():
            lines += _wrap(f"{algorithm.value}: {text}", "   ", "     ")
        for sentence in _takeaway_lines(state):
            lines += _wrap(f"-> {sentence}", "   ", "      ")
    return lines


def _confirmed_screen(state: PlanConfirmedState) -> list[str]:
    mission, route = state.mission, state.route
    lines = _header("ROUTE CONFIRMED", _title_line(mission))
    lines += _section(f"YOUR FINAL ROUTE ({_plural(route.step_count, 'step')}, {_minutes(route.total_minutes)})")
    lines += _wrap(_route_text(mission, route.path))
    lines += _score_lines(state.score, state.hints)
    lines += ["", *_option_lines(state)]
    return lines


# --- Typing commands -------------------------------------------------------------------------------------------
def _indent(lines: list[str]) -> list[str]:
    """Panel body lines for the puzzle screen: indented, with no rail character, so sentences stay in one piece."""
    return ["  " + line for line in lines]


def _puzzle_panel(view: PuzzleView, asked: list[tuple[int, str]] | None = None, hint_points: bool = True) -> list[str]:
    """The puzzle as lines, from a PuzzleView (a Panda3D screen draws the same fields). `asked` are the hints the
    player requested: nothing else about the hints is ever shown here."""
    W, role = settings.TEXT_UI_WIDTH, "puzzle"
    lines = _header(f"PUZZLE: {view.title}", view.room_name)
    if view.description:
        lines += _section("THE SCENE")
        lines += _wrap(view.description)
    lines += ["", panels.header(role, "PUZZLE INTERFACE", view.puzzle_id)]
    lines += _indent([theme.paint("title", "WHAT TO DO")])
    lines += _indent(panels.wrap(view.instructions, W - 4, "  ", "  "))
    for fact in view.facts:
        lines += _indent(panels.wrap(fact, W - 4, "    ", "    "))
    if view.diagram:
        lines += ["", *_indent([theme.paint("title", "THE PANEL")]), *_indent(list(view.diagram))]
    lines.append(panels.footer(role))
    lines += ["", panels.header("document", "CLUES FOR THIS PUZZLE" if view.clues_shown else "CLUE FILE")]
    if view.clues_shown:
        for clue in view.relevant_clues:
            lines += _indent(panels.wrap(f"- {clue}", W - 4, "", "  "))
    elif view.clue_count:
        word = "clue" if view.clue_count == 1 else "clues"
        lines += _indent(panels.wrap(f"You have found {view.clue_count} {word}. Type clues to read them, "
                                     "then work out which ones matter here.", W - 4))
    else:
        lines.append("  You have not found any clues yet.")
    if view.locked_by_clues:
        word = "clue" if view.missing_clues == 1 else "clues"
        lines += _indent(panels.wrap(f"You have not found {view.missing_clues} {word} this puzzle needs. "
                                                      "Explore other rooms, then come back.", W - 4))
    elif view.clues_shown and not view.relevant_clues:
        lines.append("  This puzzle needs no clue. Look at the panel.")
    lines.append(panels.footer("document"))
    if asked:  # only hints the player explicitly asked for
        lines += ["", panels.header(role, f"HINTS YOU ASKED FOR ({len(asked)} of {view.hints_available})")]
        for level, text in asked:
            lines += _indent(panels.wrap(f"Hint {level}: {text}", W - 4, "", "  "))
        lines.append(panels.footer(role))
    lines += _section("STATUS")
    if view.solved:
        lines.append("   SOLVED. Press Enter to return to the room.")
    elif view.locked_by_clues:
        lines.append("   LOCKED until you find the missing clue. Answers are refused.")
    elif view.locked_out:
        lines += _wrap(f"LOCKED OUT after {view.max_attempts} wrong answers. {view.penalty_minutes} minutes were "
                       "added to your time. Type reset to get your attempts back.")
    else:
        lines.append(f"   Attempts left: {view.attempts_left} of {view.max_attempts}")
        if view.hints_available:
            nxt = view.hints_used + 1
            if nxt <= view.hints_available:
                if hint_points:  # final update: hints are paid from the hint points, after a confirmation
                    lines += _wrap(f"Hints: {view.hints_used} of {view.hints_available} used. Type hint for level "
                                   f"{nxt} (you are asked first: it costs hint points). Only if you want one.",
                                   "   ", "     ")
                else:  # the automatic text demos (--demo) print exactly what they always printed
                    lines += _wrap(f"Hints: {view.hints_used} of {view.hints_available} used. Type hint for level {nxt} "
                                   f"(-{settings.PUZZLE_HINT_COSTS[nxt - 1]} points). Only if you want one.", "   ", "     ")
            else:
                lines.append(f"   Hints: all {view.hints_available} used.")
    return lines


def _puzzle_screen(state: PuzzleState) -> list[str]:
    from core.hint_points import wallet_of
    wallet = wallet_of(state.manager)
    demo = bool(getattr(state.manager, "demo_mode", False))
    points = _wrap(f"HINT POINTS: {wallet.points}  (next hint costs {wallet.next_cost}; points come back when the "
                   "level is completed)", "   ", "     ") \
        if state.view.can_answer and state.view.hints_available and not demo else []
    return [*_puzzle_panel(state.view, state.hints_so_far(), hint_points=not demo), *points, *_test_banner(state)]


def render_clues(board: PuzzleBoard) -> str:
    """Every clue found so far, as plain text (the `clues` command)."""
    texts = board.held_clue_texts()
    lines = ["", f"  CLUES YOU HAVE FOUND ({len(texts)})"]
    if not texts:
        lines.append("   None yet. Explore the rooms.")
    for number, text in enumerate(texts, start=1):
        lines += _wrap(f"{number}. {text}", "   ", "      ")
    return "\n".join(lines)


class TextUI:
    """Reads typed commands, turns them into Actions and prints the current screen.

    Anything the program wants to say about a command (a correction, help) is kept in
    `last_message` and printed under the next screen, right above the prompt.
    """

    def __init__(self, manager: StateManager, input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print, clear_screen: bool = False,
                 clear_fn: Callable[[], None] | None = None, typing_delay: float = 0.0, color: bool = False) -> None:
        theme.enabled = color  # ANSI colours only on a real terminal (main.py decides); tests and piped output stay plain
        self._typing_delay = typing_delay  # seconds per character for cutscenes; 0 prints the whole screen at once
        self._manager = manager
        self._input = input_fn
        self._output = output_fn
        self._clear_screen = clear_screen
        self._clear_fn = clear_fn if clear_fn is not None else _clear_terminal
        self.last_message = ""
        self._message_is_plain_output = False  # True for help, map and info (shown as they are)

    def run(self) -> None:
        """Show screens and handle commands until the player quits."""
        while not self._manager.should_quit:
            state = self._manager.current
            if state is None:
                break
            self._show(state)
            try:
                line = self._input(settings.TEXT_UI_PROMPT)
            except EOFError:  # input ended (for example a piped file)
                break
            self.handle_command(line)

    def _type_out(self, screen: str) -> None:
        """Print a cutscene one character at a time, like a transmission being typed. Ctrl+C shows the rest at once."""
        import sys
        import time
        written = 0
        try:
            for written, char in enumerate(screen, start=1):
                sys.stdout.write(char)
                sys.stdout.flush()
                if char not in " \n":
                    time.sleep(self._typing_delay)
        except KeyboardInterrupt:
            sys.stdout.write(screen[written:])
        sys.stdout.write("\n")
        sys.stdout.flush()

    def _show(self, state: State) -> None:
        """Draw one screen: clear the old one, then the screen, a one-time tip if due, and any message."""
        if self._clear_screen:
            self._clear_fn()
        screen = render_state(state, compact=True)
        if self._typing_delay > 0 and isinstance(state, CutsceneState):
            self._type_out(screen)
        else:
            self._output(screen)
        for tip in self._due_tips(state):
            self._output("\n".join(["", *_wrap(f"TIP: {tip}", "  ", "       ")]))
        if self.last_message:
            self._output(self.last_message)
            self.last_message = ""

    def _due_tips(self, state: State) -> list[str]:
        """The one-time tips for this screen that were never shown before. Showing them marks them seen."""
        profile, tips = self._manager.profile, []
        tip_id = _TIP_OF.get(state.state_id)
        if tip_id is not None and not profile.has_seen(tip_id):
            tips.append(settings.TEXT_TIPS[tip_id])
            profile.mark_seen(tip_id)
        if isinstance(state, RoutePlanningState) and state.show_overview and state.route.step_count == 0:
            tips.append(settings.TEXT_TIPS["route_map"])
            state.overview_was_shown()
        return tips

    # --- Understanding one line ------------------------------------------------------------------------------------
    def handle_command(self, line: str) -> None:
        """Turn one typed line into an Action (or a helpful message). Never raises on bad input."""
        self.last_message = ""
        self._message_is_plain_output = False
        self._interpret(line)
        if self.last_message and not self._message_is_plain_output:  # a correction: same look everywhere
            text = self.last_message.removeprefix("!! ")
            self.last_message = "\n".join(["", *_wrap(f"!! {text}", "  ", "     ")])

    def _interpret(self, line: str) -> None:
        state = self._manager.current
        words = line.strip().lower().split()
        if state is None:
            return
        if isinstance(state, PuzzleState):
            self._puzzle_line(state, line)  # on a puzzle screen a typed line is usually an answer
            return
        if not words:
            self._manager.handle_action(Action.CONFIRM)  # pressing Enter alone means ok
            return
        verb, argument = words[0], " ".join(words[1:])
        if verb in _QUIT_WORDS:
            self._manager.request_quit()
        elif verb in _HELP_WORDS:
            self.last_message = self._help_text(state)
            self._message_is_plain_output = True
        elif _is_number(verb):
            self._choose_number(state, int(verb))
        elif isinstance(state, LevelSelectState) and self._level_select_word(state, verb):
            pass
        elif isinstance(state, FieldState) and self._field_word(state, verb, argument):
            pass
        elif _canonical(verb) == "syndrome":
            self._show_syndrome(state)
        elif verb in _GO_WORDS or (verb == "enter" and argument):
            self._go(state, argument)
        elif _canonical(verb) in ("map", "info", "clues"):
            self._show_extra(state, _canonical(verb))
        elif _canonical(verb) == "how":
            guide = settings.TEXT_STORY_INSTRUCTIONS if self._manager.campaign else settings.TEXT_INSTRUCTIONS
            self.last_message = "\n".join(["", "  HOW TO PLAY", "", *(f"  {line}" if line else "" for line in guide)])
            self._message_is_plain_output = True
        elif verb == "reset":
            self._reset_profile(state)
        else:
            self._run_word(state, _canonical(verb), argument)

    def _puzzle_line(self, state: PuzzleState, line: str) -> None:
        """One typed line on a puzzle screen: a screen command, or else the player's answer (original spelling kept)."""
        text = line.strip()
        words = text.lower().split()
        if not words:
            self._manager.handle_action(Action.CONFIRM)
            return
        word = _canonical(words[0]) if len(words) == 1 else ""
        raw = words[0] if len(words) == 1 else ""
        if getattr(state, "hint_pending", False) and (word == "ok" or raw in ("take", "okay")):
            state.confirm_hint()  # final update: OK on the hint confirmation
        elif raw in ("cancel", "no", "n", "nope") or (getattr(state, "hint_pending", False) and word == "back"):
            state.cancel_hint()  # Cancel: no hint, no points (never sent as an answer)
        elif raw == "dismiss":
            state.dismiss_hint()
        elif word in _QUIT_WORDS:
            self._manager.request_quit()
        elif word in _HELP_WORDS:
            self.last_message = self._help_text(state)
            self._message_is_plain_output = True
        elif word == "back":
            self._manager.handle_action(Action.BACK)
        elif word == "hint":
            self._manager.handle_action(Action.PUZZLE_HINT)
        elif word == "clues":
            state.cancel_hint_warning()
            self.last_message = render_clues(state.board)
            self._message_is_plain_output = True
        elif word == "reset":
            self._manager.handle_action(Action.RESET_PUZZLE)
        elif word == "clues":
            self.last_message = render_clues(state.board)
            self._message_is_plain_output = True
        elif word == "how":
            self.last_message = "\n".join(["", "  HOW TO PLAY", "",
                                           *(f"  {row}" if row else "" for row in settings.TEXT_STORY_INSTRUCTIONS)])
            self._message_is_plain_output = True
        else:
            if words[0] in ("answer", "enter", "try", "submit") and len(words) > 1:
                text = text.split(None, 1)[1]  # "answer 472" means the answer is 472
            state.submit_answer(text)

    def _show_syndrome(self, state: State) -> None:
        """Open the Hollow Syndrome file on top of the current screen (story game only)."""
        if self._manager.campaign is None or not isinstance(state, (RoutePlanningState, MissionBriefingState, HeadquartersState)):
            self.last_message = "The syndrome file is not available on this screen."
            return
        self._manager.push(SyndromeFileState(self._manager))
        self._manager.apply_pending()

    def _field_word(self, state: FieldState, verb: str, argument: str) -> bool:
        """FIELD MODE words: walking, running, sneaking, waiting, using things, pausing. True when the word was one of these."""
        mode, direction_word, count_word = None, verb, argument
        if verb in ("run", "sneak"):
            mode = verb
            parts = argument.split()
            direction_word, count_word = (parts[0] if parts else ""), (parts[1] if len(parts) > 1 else "")
        if direction_word in DIRECTIONS:
            steps = int(count_word) if count_word.isdigit() and 1 <= int(count_word) <= 10 else 1
            for _ in range(steps):  # one typed step is a short walk; several steps stop at the first danger
                state.move(DIRECTIONS[direction_word], mode=mode or "walk")
                if state.sim.state is not SimState.RUNNING or any(e.state.name in ("CHASE", "ATTACK") for e in state.sim.enemies):
                    break
            return True
        if mode is not None:
            self.last_message = f"Which way? Type {mode} w, {mode} a, {mode} s or {mode} d."
            return True
        if verb in ("hold", "breath"):
            state.hold_breath()
        elif verb in ("hide", "unhide"):  # Delivery A: hiding spots (was an alias of hold before)
            state.hide()
        elif verb in ("treat", "bandage"):
            state.treat()
        elif verb == "assistant":
            state.assistant_enabled = not state.assistant_enabled
            FieldState.assistant_enabled = state.assistant_enabled
            state.messages.append(f"Survival assistant {'ON' if state.assistant_enabled else 'OFF'}.")
        elif verb in ("wait", "rest"):
            state.wait()
        elif verb in ("e", "use", "interact", "inspect", "start"):
            self._manager.handle_action(Action.INTERACT)
        elif verb in ("pause", "resume", "p"):
            self._manager.handle_action(Action.PAUSE)
        elif verb == "restart":
            self._manager.handle_action(Action.FIELD_RESTART)
        elif verb in ("back", "leave"):
            self._manager.handle_action(Action.BACK)
        elif verb == "map":
            self.last_message = "The map is always shown above. @ is you."
            self._message_is_plain_output = True
        else:
            return False
        return True

    def _level_select_word(self, state: LevelSelectState, verb: str) -> bool:
        """TESTING screen shortcuts: `lead`, a mission (m2) or a level code (2.3). True when the word was one of these."""
        if verb == "lead":
            self._manager.handle_action(Action.SELECT)
            return True
        if verb == "field":
            state.toggle_field_mode()
            return True
        target: int | None = None
        if verb.startswith("m") and _is_number(verb[1:]):
            target = state.first_level_of_mission(int(verb[1:]))
        elif verb.replace(".", "", 1).isdigit():
            target = state.index_of(verb)
        else:
            return False
        if target is None:
            self.last_message = f"There is no such mission or level '{verb}'. Choose from the list."
        else:
            state.move_cursor_to(target)
            self._manager.handle_action(Action.CONFIRM)
        return True

    def _run_word(self, state: State, word: str, argument: str) -> None:
        if word == "select" and isinstance(state, TeamSelectionState) and argument:
            self._choose_specialist(state, argument)
            return
        if word in _ACTION_WORDS and word in _available_words(state):
            self._manager.handle_action(_ACTION_WORDS[word])
            return
        if word in _ACTION_WORDS:
            self.last_message = f"'{word}' is not used on this screen. Type help to see what you can do here."
            return
        self.last_message = self._unknown_text(state, word)

    def _help_text(self, state: State) -> str:
        lines = ["", "  You can type:"]
        rows = controls_for(state)
        width = max(len(command) for command, _ in rows)
        lines += [f"   * {command:<{width}}  {meaning}" for command, meaning in rows]
        tip_id = _TIP_OF.get(state.state_id)
        if tip_id is not None:
            lines += ["", *_wrap(f"TIP: {settings.TEXT_TIPS[tip_id]}", "  ", "       ")]
        return "\n".join(lines)

    def _reset_profile(self, state: State) -> None:
        if isinstance(state, HeadquartersState):
            self._manager.profile.reset()
            self.last_message = ("The welcome and the one-time tips are reset. "
                                 "Quit and start the game again to see them.")
        else:
            self.last_message = "'reset' only works on the main menu."

    def _unknown_text(self, state: State, word: str) -> str:
        pool = sorted(_available_words(state) | {"help", "quit"} | ({"go"} if isinstance(state, RoutePlanningState) else set()))
        close = difflib.get_close_matches(word, pool, n=settings.TEXT_UI_MAX_COMMAND_SUGGESTIONS, cutoff=0.7)
        suggestion = " Did you mean " + " or ".join(f"'{c}'" for c in close) + "?" if close else ""
        return f"I do not know the command '{word}'.{suggestion} Type help to see the commands for this screen."

    # --- Numbers and names -------------------------------------------------------------------------------------------
    def _choose_number(self, state: State, number: int) -> None:
        if isinstance(state, RoutePlanningState):
            self._go(state, str(number))
        elif isinstance(state, TeamSelectionState):
            self._choose_specialist(state, str(number))
        elif isinstance(state, MissionBriefingState) and state.tabs:
            if not state.move_tab_to(number - 1):
                self.last_message = f"There is no tab {number}. Choose {_number_range(len(state.tabs))}."
        elif isinstance(state, LevelSelectState):
            if state.move_cursor_to(number - 1):
                self._manager.handle_action(Action.CONFIRM)
            else:
                self.last_message = f"There is no level {number}. Choose {_number_range(len(state.entries))}."
        elif isinstance(state, OptionsState):
            if state.move_cursor_to(number - 1):
                self._manager.handle_action(Action.CONFIRM)
            else:
                self.last_message = f"There is no option {number}. Choose {_number_range(len(state.options))}."
        else:
            self.last_message = "Numbers are not used on this screen. Type help to see the controls."

    def _choose_specialist(self, state: TeamSelectionState, argument: str) -> None:
        candidates = state.selection.candidates
        index = int(argument) - 1 if _is_number(argument) else _match_name([c.name for c in candidates], argument)
        if index is None or not state.move_cursor_to(index):
            self.last_message = (f"There is no specialist '{argument}'. Choose {_number_range(len(candidates))} "
                                 "or type a name.")
            return
        self._manager.handle_action(Action.SELECT)

    def _go(self, state: State, argument: str) -> None:
        """'go' and its friends: travel on the route screen, otherwise the same as ok."""
        if not isinstance(state, RoutePlanningState):
            if _is_number(argument):
                self._choose_number(state, int(argument))
            else:
                self._manager.handle_action(Action.CONFIRM)
            return
        if state.is_route_complete:
            self.last_message = ("You have already reached the goal with every checkpoint done, so there is "
                                 "nowhere left to go. Type finish to submit your route, or undo to change it.")
            return
        if not argument:
            self._manager.handle_action(Action.CONFIRM)  # travel to the room at the arrow
            return
        rooms = [room for room, _ in state.options]
        names = [state.mission.name_of(room) for room in rooms]
        index = int(argument) - 1 if _is_number(argument) else _match_name(names, argument)
        if index is not None and 0 <= index < len(rooms):
            state.move_cursor_to(index)
            self._manager.handle_action(Action.CONFIRM)
            return
        here = state.mission.name_of(state.route.current)
        choices = ", ".join(f"{i + 1} = {name}" for i, name in enumerate(names)) or "none (type undo)"
        if _is_number(argument):
            self.last_message = f"There is no option {argument}. From {here} you can go to: {choices}."
        elif (room_name := _known_room_name(state.mission, argument)) == state.mission.name_of(state.route.current):
            self.last_message = f"You are already in {room_name}. From here you can go to: {choices}."
        elif room_name is not None:
            self.last_message = (f"You cannot go straight to {room_name} from {here}. "
                                 f"From here you can go to: {choices}.")
        else:
            self.last_message = f"I do not know a room called '{argument}'. From {here} you can go to: {choices}."

    def _show_extra(self, state: State, word: str) -> None:
        if not isinstance(state, RoutePlanningState):
            self.last_message = f"'{word}' is only used while planning the route."
        elif word == "clues":
            self.last_message = render_clues(state.board) if state.board is not None else "There are no clues on this mission."
            self._message_is_plain_output = True
        else:
            self.last_message = render_map(state) if word == "map" else render_info(state)
            self._message_is_plain_output = True

    # --- The automatic demo ------------------------------------------------------------------------------------------
    def run_demo(self, max_commands: int = 400) -> None:
        """Play a whole mission automatically (the --demo tour), echoing every command.

        The demo player reads each screen and decides what to type, so it works
        for every mission, not only the first one.
        """
        player = DemoPlayer()
        sent = 0
        self._output("\n".join(textwrap.wrap(
            "AUTOMATIC DEMO: a script plays this mission. It already knows the best route and asks "
            "for no hints, so a real player will find it harder.", settings.TEXT_UI_WIDTH)))
        while not self._manager.should_quit and sent < max_commands:
            state = self._manager.current
            if state is None:
                break
            self._show(state)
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


_TIP_OF: dict[StateId, str] = {StateId.TEAM_SELECTION: "team", StateId.MISSION_BRIEFING: "briefing",
                               StateId.ROUTE_PLANNING: "route", StateId.ROUTE_REVIEW: "review",
                               StateId.PUZZLE: "puzzle"}


def _clear_terminal() -> None:
    """Wipe the terminal so only the current screen is visible."""
    os.system("cls" if os.name == "nt" else "clear")  # noqa: S605 - fixed command, no user input


# --- Command tables ------------------------------------------------------------------------------------------------------
def _is_number(text: str) -> bool:
    """True for plain digits such as '2'. (str.isdigit() also accepts characters like a superscript 2.)"""
    return text.isascii() and text.isdigit()


def _canonical(word: str) -> str:
    return _ALIASES.get(word, word)


def _available_words(state: State) -> set[str]:
    """Command words that do something on this screen."""
    if isinstance(state, (WelcomeState, CutsceneState)):
        return {"ok"}
    if isinstance(state, (InstructionsState, TutorialState)):
        return {"ok", "back"}
    if isinstance(state, PlanConfirmedState) or isinstance(state, OptionsState):
        return set(_MENU_WORDS)
    if isinstance(state, TeamSelectionState):
        return {"up", "down", "left", "right", "select", "ok", "back"}
    if isinstance(state, FieldState):
        return set(DIRECTIONS) | {"run", "sneak", "wait", "e", "use", "interact", "pause", "resume", "restart", "back", "map",
                                  "hold", "hide", "treat", "assistant"}
    if isinstance(state, (SyndromeFileState, TechChartState)):
        return {"ok", "back"}
    if isinstance(state, CharacterCollectionState):
        return {"ok", "back", "up", "down"}
    if isinstance(state, LevelSelectState):
        return {"up", "down", "left", "right", "ok", "back", "lead"}
    if isinstance(state, MissionBriefingState):
        words = {"ok", "back", "syndrome"}
        if state.tabs:
            words |= {"left", "right", "next", "prev"}
        session = state.manager.session
        return words | ({"restart", "levels"} if session is not None and session.test_mode else set())
    if isinstance(state, PuzzleState):
        return {"ok", "back", "reset", "clues", "hint"}
    if isinstance(state, RoutePlanningState):
        words = {"up", "down", "left", "right", "ok", "undo", "hint", "route", "finish", "back", "map", "info"}
        if state.board is not None:
            words |= {"clues", "solve", "inspect", "start", "syndrome"}  # in a room without a puzzle they say there is none
        session = state.manager.session
        if session is not None and session.test_mode:
            words |= {"restart", "levels"}
        return words if not state.is_route_complete else words - {"up", "down", "left", "right"}
    if isinstance(state, RouteReviewState):
        return {"ok", "algo", "compare", "back"}
    return set()


def _match_name(names: list[str], typed: str) -> int | None:
    """Index of the one name that `typed` clearly means (exact, then starts-with, then contains)."""
    typed = typed.strip().lower()
    lowered = [name.lower() for name in names]
    for test in (lambda n: n == typed, lambda n: n.startswith(typed), lambda n: typed in n):
        hits = [i for i, name in enumerate(lowered) if test(name)]
        if len(hits) == 1:
            return hits[0]
    return None


def _known_room_name(mission: Mission, typed: str) -> str | None:
    """The real name of the room `typed` clearly means anywhere on the map, or None."""
    names = [location.name for location in mission.locations]
    index = _match_name(names, typed)
    return None if index is None else names[index]
