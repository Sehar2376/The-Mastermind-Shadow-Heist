"""Tests for the screen flow: headquarters -> team -> briefing -> route planning -> review -> confirmed.

(The player-built route, the hints and the score have their own tests in test_player_flow.py.)
"""

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.state_manager import StateId
from core.states import DataPaths, RoutePlanningState

PATHS = DataPaths()


def press(manager, *actions: Action) -> None:
    for action in actions:
        manager.handle_action(action)


def at_team_selection():
    manager = new_state_manager(paths=PATHS)
    press(manager, Action.CONFIRM)  # New Game
    return manager


def at_briefing():
    manager = at_team_selection()
    press(manager, Action.SELECT, Action.NAV_DOWN, Action.SELECT, Action.CONFIRM)  # Alex + Sarah
    return manager


def at_planning():
    manager = at_briefing()
    press(manager, Action.CONFIRM)
    return manager


def test_game_starts_at_headquarters() -> None:
    manager = new_state_manager(paths=PATHS)
    assert manager.current.state_id is StateId.HEADQUARTERS and manager.depth == 1
    assert [o.label for o in manager.current.options] == ["New Game", "Instructions", "Exit"]


def test_menu_selection_wraps_and_exit_quits() -> None:
    manager = new_state_manager(paths=PATHS)
    press(manager, Action.NAV_UP)
    assert manager.current.selected_index == 2
    press(manager, Action.NAV_DOWN)                       # wraps from the last option to the first
    assert manager.current.selected_index == 0
    press(manager, Action.NAV_RIGHT, Action.NAV_LEFT)     # right = down, left = up
    assert manager.current.selected_index == 0
    press(manager, Action.NAV_DOWN, Action.NAV_DOWN, Action.CONFIRM)   # Exit
    assert manager.should_quit


def test_instructions_screen_and_back() -> None:
    manager = new_state_manager(paths=PATHS)
    press(manager, Action.NAV_DOWN, Action.CONFIRM)
    assert manager.current.state_id is StateId.INSTRUCTIONS and manager.current.lines == settings.TEXT_INSTRUCTIONS
    press(manager, Action.BACK)
    assert manager.current.state_id is StateId.HEADQUARTERS


def test_new_game_loads_mission_and_roster() -> None:
    manager = at_team_selection()
    state = manager.current
    assert state.state_id is StateId.TEAM_SELECTION and manager.depth == 1
    assert state.mission.title == "The Clockwork Archive" and state.selection.team_size == 2
    assert len(state.selection.candidates) == 4


def test_cursor_wraps_and_highlights() -> None:
    state = at_team_selection().current
    state.handle_action(Action.NAV_UP)
    assert state.highlighted.name == "Nina"
    state.handle_action(Action.NAV_RIGHT)
    assert state.highlighted.name == "Alex"


def test_cannot_continue_with_an_incomplete_team() -> None:
    manager = at_team_selection()
    press(manager, Action.SELECT, Action.CONFIRM)
    assert manager.current.state_id is StateId.TEAM_SELECTION and "1 more" in manager.current.notice


def test_third_pick_is_refused_and_a_pick_can_be_undone() -> None:
    manager = at_team_selection()
    press(manager, Action.SELECT, Action.NAV_DOWN, Action.SELECT, Action.NAV_DOWN, Action.SELECT)
    assert "full" in manager.current.notice and manager.current.selection.chosen_ids == ("alex", "sarah")
    press(manager, Action.SELECT)                       # the cursor is on Daniel, who is not chosen: still full
    press(manager, Action.NAV_UP, Action.SELECT)        # un-pick Sarah
    assert manager.current.selection.chosen_ids == ("alex",) and manager.current.notice == ""


def test_briefing_shows_team_and_skill_check() -> None:
    state = at_briefing().current
    assert state.state_id is StateId.MISSION_BRIEFING
    assert [m.name for m in state.selection.team] == ["The Professor", "Alex", "Sarah"]
    assert state.coverage.all_met


def test_route_planning_starts_at_the_start_and_shows_no_advice() -> None:
    state = at_planning().current
    assert isinstance(state, RoutePlanningState) and state.state_id is StateId.ROUTE_PLANNING
    assert state.route.path == ("atrium",) and state.route.step_count == 0
    assert state.hints.count == 0 and state.last_hint is None      # the assistant says nothing until asked
    assert [room for room, _ in state.options] == ["gallery", "corridor"]


def test_cursor_over_the_options_wraps() -> None:
    manager = at_planning()
    state = manager.current
    assert state.highlighted == "gallery"
    press(manager, Action.NAV_UP)
    assert state.highlighted == "corridor"
    press(manager, Action.NAV_DOWN)
    assert state.highlighted == "gallery"
    press(manager, Action.NAV_RIGHT, Action.NAV_LEFT)
    assert state.highlighted == "gallery"


def test_back_walks_through_the_screens_and_keeps_the_team() -> None:
    manager = at_planning()
    press(manager, Action.BACK)
    assert manager.current.state_id is StateId.MISSION_BRIEFING
    press(manager, Action.BACK)
    assert manager.current.state_id is StateId.TEAM_SELECTION
    assert manager.current.selection.chosen_ids == ("alex", "sarah")      # the picks survived going back
    press(manager, Action.BACK)
    assert manager.current.state_id is StateId.HEADQUARTERS and manager.depth == 1


def test_bad_mission_file_keeps_the_menu_and_explains(tmp_path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"id": "x"}', encoding="utf-8")
    manager = new_state_manager(paths=DataPaths(mission=bad))
    press(manager, Action.CONFIRM)
    assert manager.current.state_id is StateId.HEADQUARTERS
    assert settings.TEXT_LOAD_FAILED in manager.current.notice and "bad.json" in manager.current.notice


def test_missing_roster_file_keeps_the_menu(tmp_path) -> None:
    manager = new_state_manager(paths=DataPaths(roster=tmp_path / "nope.json"))
    press(manager, Action.CONFIRM)
    assert manager.current.state_id is StateId.HEADQUARTERS and "not found" in manager.current.notice


@pytest.mark.parametrize("number, size", [(1, 2), (2, 3), (3, 3)])
def test_each_bundled_mission_can_be_started(number, size) -> None:
    manager = new_state_manager(paths=DataPaths(mission=settings.MISSIONS_DIR / f"mission{number}.json"))
    press(manager, Action.CONFIRM)
    assert manager.current.state_id is StateId.TEAM_SELECTION and manager.current.selection.team_size == size


def test_a_new_game_after_going_home_starts_fresh() -> None:
    manager = at_briefing()
    press(manager, Action.BACK, Action.BACK)                    # to headquarters
    press(manager, Action.CONFIRM)                              # new game again
    assert manager.current.selection.chosen_ids == ()
