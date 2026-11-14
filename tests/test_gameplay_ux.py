"""Tests for the gameplay UX pass: what a first-time player types, sees and is told.

Each test names the problem from the play-test report that it protects against.
"""

import pytest

import settings
from core.bootstrap import new_state_manager
from core.states import DataPaths, RoutePlanningState, RouteReviewState
from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route
from mission.scoring import score_route
from ui.text_ui import TextUI, _score_lines, controls_for, render_state


def make_ui(mission: int = 1):
    manager = new_state_manager(paths=DataPaths(mission=settings.MISSIONS_DIR / f"mission{mission}.json"))
    output: list[str] = []
    return manager, TextUI(manager, input_fn=lambda prompt: "", output_fn=output.append), output


def flat(manager) -> str:
    return " ".join(render_state(manager.current).split())


def type_all(ui, *commands: str) -> None:
    for command in commands:
        ui.handle_command(command)


TEAMS = {1: ("1", "2"), 2: ("1", "2", "4"), 3: ("1", "2", "3")}


def planning(mission: int = 1):
    """A game at the first step of route planning for the chosen mission."""
    manager, ui, output = make_ui(mission)
    type_all(ui, "ok", *TEAMS[mission], "ok", "ok")
    assert isinstance(manager.current, RoutePlanningState)
    return manager, ui, output


def best_path(manager) -> tuple[str, ...]:
    state = manager.current
    request = RouteRequest(state.mission.start, state.mission.goal, state.mission.checkpoints,
                           state.mission.checkpoint_order)
    return plan_route(state.graph, request, RouteAlgorithm.A_STAR).path


def walk_best(manager, ui) -> None:
    for room in best_path(manager)[1:]:
        rooms = [r for r, _ in manager.current.options]
        ui.handle_command(f"go {rooms.index(room) + 1}")


# --- "The command `go` was rejected even though the player expected it to mean travel" -------------------
def test_go_travels_to_the_room_at_the_arrow() -> None:
    manager, ui, _ = planning()
    ui.handle_command("go")
    assert manager.current.route.path == ("atrium", "gallery") and ui.last_message == ""


@pytest.mark.parametrize("word", ["go", "walk", "move", "travel", "goto", "visit"])
def test_every_travel_word_works(word) -> None:
    manager, ui, _ = planning()
    ui.handle_command(f"{word} 2")
    assert manager.current.route.path == ("atrium", "corridor")


def test_go_with_a_number_or_a_name() -> None:
    manager, ui, _ = planning()
    type_all(ui, "go 2", "go prototype")                           # a number, then part of a name
    assert manager.current.route.path == ("atrium", "corridor", "lab")
    assert "CHECKPOINT REACHED" in manager.current.announcement
    type_all(ui, "enter archive")
    assert manager.current.route.current == "archive"


def test_a_bare_number_travels_too() -> None:
    manager, ui, _ = planning()
    ui.handle_command("2")
    assert manager.current.route.path == ("atrium", "corridor")


def test_go_to_a_room_that_is_not_connected_explains_the_choices_and_does_not_move() -> None:
    manager, ui, _ = planning()
    ui.handle_command("go lab")
    assert "cannot go straight to Prototype Lab from Atrium" in ui.last_message
    assert "1 = Grand Gallery, 2 = Service Corridor" in ui.last_message
    assert manager.current.route.path == ("atrium",)


def test_go_to_the_room_you_are_already_in_says_so() -> None:
    manager, ui, _ = planning()
    ui.handle_command("go atrium")
    assert "You are already in Atrium" in ui.last_message and manager.current.route.path == ("atrium",)


@pytest.mark.parametrize("typed, expected", [("go 9", "There is no option 9"), ("go 0", "There is no option 0"),
                                             ("go narnia", "I do not know a room called 'narnia'"),
                                             ("7", "There is no option 7")])
def test_go_to_nothing_is_a_helpful_message_not_a_move(typed, expected) -> None:
    manager, ui, _ = planning()
    ui.handle_command(typed)
    assert expected in ui.last_message and ui.last_message.lstrip().startswith("!!")
    assert manager.current.route.path == ("atrium",)


def test_go_is_harmless_on_other_screens() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("go")                                        # the menu: same as ok
    assert manager.current.state_id.name == "TEAM_SELECTION"


# --- "The player can travel beyond the final destination and create unnecessary loops" -----------------------
def test_after_the_goal_every_way_of_moving_is_refused_with_a_clear_next_step() -> None:
    manager, ui, _ = planning()
    walk_best(manager, ui)
    state = manager.current
    assert state.is_route_complete
    for typed in ("go", "go 1", "go archive", "1", "walk", "travel lab"):
        ui.handle_command(typed)
        assert "nowhere left to go" in ui.last_message and "finish" in ui.last_message, typed
        assert state.route.path == best_path(manager) and state.route.total_minutes == 9


def test_the_complete_screen_makes_finish_the_main_action() -> None:
    manager, ui, _ = planning()
    walk_best(manager, ui)
    text = flat(manager)
    assert "YOUR ROUTE IS COMPLETE" in text and "NEXT STEP: type finish (or press Enter) to submit your route." in text
    assert "WHERE TO NEXT" not in text and "> 1." not in text                       # no list of rooms to wander to
    assert "ROUTE COMPLETE! You reached The Vault" in text
    rows = dict(controls_for(manager.current))
    assert list(rows)[0] == "finish" and "undo" in rows and "hint" not in rows and "up / down" not in rows
    ui.handle_command("")                                                          # Enter alone submits
    assert isinstance(manager.current, RouteReviewState)


# --- "The hint system charged 5 points even though the assistant said the route was already complete" --------
@pytest.mark.parametrize("mission", [1, 2, 3])
def test_hints_on_a_complete_route_are_free_in_every_mission(mission) -> None:
    manager, ui, _ = planning(mission)
    walk_best(manager, ui)
    type_all(ui, "hint", "route", "hint")
    state = manager.current
    assert state.hints.count == 0 and state.hints.total_cost == 0
    assert "No points were charged" in flat(manager) and "Hints used: 0" in flat(manager)
    ui.handle_command("finish")
    review = flat(manager)
    assert "Hint penalty 0 no hints used" in review and "FINAL SCORE 100 / 100 Mastermind" in review


def test_a_hint_before_the_end_shows_its_price_and_adds_up_in_the_review() -> None:
    manager, ui, _ = planning()
    ui.handle_command("hint")
    assert "Hints used: 1 (-5 points so far)" in flat(manager)
    walk_best(manager, ui)
    ui.handle_command("hint")                                                       # free
    ui.handle_command("finish")
    review = flat(manager)
    assert "Hint penalty -5 1 next-room x 5" in review and "FINAL SCORE 95 / 100 Professional" in review


# --- "The score reached 0/100, but the scoring explanation was difficult to understand" -----------------------
def explained(minutes: float, best: float, next_room: int, whole_route: int) -> str:
    """The score block for a made-up result, as a single line of text."""
    from ai.assistant import Hint, HintKind, HintLog
    log = HintLog()
    for kind, count in ((HintKind.NEXT_ROOM, next_room), (HintKind.REMAINING_ROUTE, whole_route)):
        for _ in range(count):
            log.record(Hint(log.next_number, kind, "x"))
    score = score_route(minutes, best, log.count, log.total_cost)
    return " ".join("\n".join(_score_lines(score, log)).split())


def test_a_score_of_zero_is_explained_step_by_step() -> None:
    text = explained(minutes=40, best=9, next_room=1, whole_route=2)
    assert "Start 100" in text
    assert "Time penalty -124 31 min slower than the best route x 4 points" in text
    assert "Hint penalty -55 1 next-room x 5 + 2 whole-route x 25" in text
    assert "Total would be -79 (the lowest possible score is 0)" in text
    assert "FINAL SCORE 0 / 100 Rookie" in text
    assert "The penalties (179 points) were more than the 100 you start with, so the score stops at 0" in text
    assert "Most of the loss came from extra travel time" in text


def test_the_zero_explanation_blames_hints_when_hints_were_the_bigger_cost() -> None:
    text = explained(minutes=10, best=9, next_room=0, whole_route=5)
    assert "Most of the loss came from hints" in text


def test_a_normal_score_has_no_zero_explanation() -> None:
    text = explained(minutes=14, best=9, next_room=0, whole_route=0)
    assert "Total would be" not in text and "stops at 0" not in text
    assert "FINAL SCORE 80 / 100 Professional" in text
    assert "Mastermind 90+ (and no hints)" in text


# --- "The route-planning screen repeatedly prints a large amount of information" ------------------------------
@pytest.mark.parametrize("mission", [1, 2, 3])
def test_the_map_is_shown_once_not_on_every_step(mission) -> None:
    manager, ui, _ = planning(mission)
    first = render_state(manager.current)
    assert "MAP" in first
    ui.handle_command("go")
    later = render_state(manager.current)
    assert "MAP" not in later and "\n  OBJECTIVE\n" not in later
    assert len(later.splitlines()) < len(first.splitlines())
    assert len(later.splitlines()) <= 34                                           # a screen, not a scroll


def test_the_map_and_the_objectives_are_available_on_request() -> None:
    manager, ui, _ = planning()
    ui.handle_command("go")
    ui.handle_command("map")
    assert "MAP" in ui.last_message and ">> YOU <<" in ui.last_message and "(visited)" in ui.last_message
    assert "Clock" in ui.last_message and "Corridor" in ui.last_message and "[GOAL]" in ui.last_message
    ui.handle_command("info")
    assert "OBJECTIVE" in ui.last_message and "START" in ui.last_message and "GOAL" in ui.last_message
    assert "The Professor" in ui.last_message and "Alex" in ui.last_message
    assert manager.current.route.path == ("atrium", "gallery")                     # looking costs nothing and moves nothing


def test_the_you_marker_follows_the_team_on_the_map() -> None:
    manager, ui, _ = planning()
    def marker_row() -> int:
        ui.handle_command("map")
        return next(i for i, line in enumerate(ui.last_message.splitlines()) if ">> YOU <<" in line)
    first = marker_row()
    type_all(ui, "go corridor", "go lab")
    assert marker_row() > first                                                    # the lab is lower on the map than the atrium
    assert ui.last_message.count(">> YOU <<") == 1


def test_the_map_names_one_way_paths_in_words() -> None:
    manager, ui, _ = planning(2)
    ui.handle_command("map")
    assert "Balcony -> Rooftop, 6 min (one-way)" in " ".join(ui.last_message.split())
    manager3, ui3, _ = planning(3)
    ui3.handle_command("map")
    assert "Records Room -> Command Centre, 3 min (one-way)" in " ".join(ui3.last_message.split())


# --- Mission objectives are obvious -------------------------------------------------------------------------
@pytest.mark.parametrize("mission, title, level", [(1, "The Clockwork Archive", "Easy"),
                                                   (2, "The Midnight Gala", "Medium"),
                                                   (3, "The Final Protocol", "Hard")])
def test_every_screen_of_a_mission_names_it_and_its_difficulty(mission, title, level) -> None:
    manager, ui, _ = make_ui(mission)
    ui.handle_command("ok")
    assert f"{title}  |  Difficulty: {level}" in render_state(manager.current)
    type_all(ui, *TEAMS[mission], "ok")
    assert f"{title}  |  Difficulty: {level}" in render_state(manager.current)         # briefing
    ui.handle_command("ok")
    assert f"{title}  |  Difficulty: {level}" in render_state(manager.current)         # planning
    walk_best(manager, ui)
    ui.handle_command("finish")
    assert f"{title}  |  Difficulty: {level}" in render_state(manager.current)         # review


def test_the_briefing_labels_start_checkpoint_and_goal_for_a_fixed_order_mission() -> None:
    manager, ui, _ = make_ui(2)
    type_all(ui, "ok", *TEAMS[2], "ok")
    text = " ".join(render_state(manager.current).split())
    assert "START Service Gate CHECKPOINT 1 Control Room CHECKPOINT 2 Ballroom (visit them in this order) GOAL Rooftop" in text
    assert "Visit Control Room and Ballroom in that order, then reach Rooftop." in text


def test_the_progress_list_tracks_each_objective() -> None:
    manager, ui, _ = planning(3)
    text = flat(manager)
    assert "[x] START Harbour Dock you began here" in text
    assert text.count("[ ] CHECKPOINT") == 3 and "[ ] GOAL Command Centre after the checkpoints" in text
    assert "(visit them in any order)" not in text                                  # that belongs on the briefing, not here
    assert "You are in" not in text and "YOU ARE IN: Harbour Dock." in text
    ui.handle_command("info")
    assert "visit them in any order" in ui.last_message


def test_room_options_say_what_each_room_is_and_whether_it_counts() -> None:
    manager, ui, _ = planning()
    type_all(ui, "go corridor", "go lab")
    text = flat(manager)
    assert "1. Service Corridor" in text and "[CHECKPOINT - done]" not in text   # the lab itself is not an option
    assert "3. The Vault [GOAL] 10 min" in text
    ui.handle_command("go archive")
    assert "Prototype Lab [CHECKPOINT - done]" in flat(manager)
    manager2, ui2, _ = planning()
    type_all(ui2, "go gallery", "go tower", "go vault")
    assert "not done" in render_state(manager2.current)                             # the goal before the checkpoints warns


# --- Controls: separate bullets, only the relevant ones, and helpful corrections --------------------------------
def controls_text(manager) -> str:
    text = render_state(manager.current)
    return text.split("  CONTROLS")[1] if "  CONTROLS" in text else ""


def test_every_screen_lists_its_controls_as_separate_bullets() -> None:
    manager, ui, _ = make_ui()
    seen = set()
    for command in ("", "1", "2", "ok", "ok", "go", "go", "go", "finish"):
        block = controls_text(manager)
        bullets = [line for line in block.splitlines() if line.startswith("   * ")]
        assert bullets and len(bullets) >= 3, manager.current
        assert all(len(line) <= settings.TEXT_UI_WIDTH for line in bullets)
        seen.add(type(manager.current).__name__)
        ui.handle_command(command)
    assert {"HeadquartersState", "TeamSelectionState", "MissionBriefingState", "RoutePlanningState"} <= seen


def test_each_screen_shows_only_its_own_commands() -> None:
    manager, ui, _ = planning()
    assert "hint" in controls_text(manager) and "compare" not in controls_text(manager)
    assert "algo" not in controls_text(manager) and "select" not in controls_text(manager)
    walk_best(manager, ui)
    ui.handle_command("finish")
    review = controls_text(manager)
    assert "compare" in review and "algo" in review
    assert "hint" not in review and "undo" not in review and "finish" not in review


def test_hint_prices_are_shown_next_to_the_commands() -> None:
    manager, _, _ = planning()
    text = " ".join(controls_text(manager).split())
    assert "hint Ask for the next room (costs 5 points)" in text
    assert "route Ask for the whole route (costs 25 points)" in text
    assert "undo Take back your last step (free)" in text


def test_the_number_range_in_the_controls_matches_the_options() -> None:
    manager, ui, _ = planning()
    assert "* 1-2 Travel to that room" in " ".join(controls_text(manager).split())
    type_all(ui, "go gallery")
    assert "* 1-3 Travel to that room" in " ".join(controls_text(manager).split())


def test_help_prints_this_screens_controls_only() -> None:
    manager, ui, _ = planning()
    ui.handle_command("help")
    assert "Travel to that room" in ui.last_message and "hint" in ui.last_message
    assert "compare" not in ui.last_message
    ui.handle_command("?")
    assert "Travel to that room" in ui.last_message


def test_a_command_from_another_screen_is_explained_not_ignored() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("undo")
    assert "'undo' is not used on this screen" in ui.last_message and "help" in ui.last_message
    type_all(ui, "ok", "compare")
    assert "'compare' is not used on this screen" in ui.last_message


@pytest.mark.parametrize("typed, suggestion", [("hnt", "hint"), ("finnish", "finish"), ("unod", "undo")])
def test_a_typo_gets_a_did_you_mean(typed, suggestion) -> None:
    manager, ui, _ = planning()
    ui.handle_command(typed)
    assert f"Did you mean '{suggestion}'?" in ui.last_message


def test_nonsense_gets_no_silly_suggestion() -> None:
    manager, ui, _ = planning()
    ui.handle_command("dance")
    assert "I do not know the command 'dance'" in ui.last_message and "Did you mean" not in ui.last_message


@pytest.mark.parametrize("typed", ["²", "٣", "1.5", "-1", "go ²", "select", "   ", "go    ", "!!!", "a" * 500])
def test_odd_input_never_crashes_the_game(typed) -> None:
    manager, ui, _ = planning()
    ui.handle_command(typed)
    assert manager.current is not None and not manager.should_quit
    render_state(manager.current)


@pytest.mark.parametrize("alias, word", [("submit", "finish"), ("done", "finish"), ("yes", "ok"), ("return", "back")])
def test_friendly_alternatives_mean_the_obvious_command(alias, word) -> None:
    manager, ui, _ = planning()
    walk_best(manager, ui)
    if word == "back":
        ui.handle_command("return")
        assert not manager.current.is_route_complete                                # back = take back a step
    else:
        ui.handle_command(alias)
        assert isinstance(manager.current, RouteReviewState)


# --- Numbers and names on the other screens -------------------------------------------------------------------------
def test_menu_options_can_be_chosen_by_number() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("2")
    assert manager.current.state_id.name == "INSTRUCTIONS"
    ui.handle_command("ok")
    ui.handle_command("9")
    assert "There is no option 9. Choose 1-3." in ui.last_message and manager.current.state_id.name == "HEADQUARTERS"
    ui.handle_command("3")
    assert manager.should_quit


def test_specialists_can_be_picked_by_number_or_name() -> None:
    manager, ui, _ = make_ui()
    type_all(ui, "ok", "1", "select nina")
    assert manager.current.selection.chosen_ids == ("alex", "nina")
    ui.handle_command("1")                                                         # picking again drops
    assert manager.current.selection.chosen_ids == ("nina",)
    ui.handle_command("select zorro")
    assert "There is no specialist 'zorro'" in ui.last_message
    ui.handle_command("5")
    assert "There is no specialist '5'" in ui.last_message


def test_a_full_team_message_says_how_to_swap() -> None:
    manager, ui, _ = make_ui()
    type_all(ui, "ok", "1", "2", "3")
    assert "Your team is full" in manager.current.notice and "again to remove" in manager.current.notice
    assert "Your team is full. Type ok to continue" in flat(manager)


def test_continuing_with_an_incomplete_team_says_how_many_are_missing() -> None:
    manager, ui, _ = make_ui()
    type_all(ui, "ok", "1", "ok")
    assert "!! Choose 1 more specialist(s) first." in render_state(manager.current)


def test_numbers_are_not_used_on_the_briefing() -> None:
    manager, ui, _ = make_ui()
    type_all(ui, "ok", "1", "2", "ok")
    ui.handle_command("3")
    assert "Numbers are not used on this screen" in ui.last_message


# --- Plain look: ASCII only, consistent, short lines -----------------------------------------------------------------
@pytest.mark.parametrize("mission", [1, 2, 3])
def test_every_demo_screen_is_plain_ascii_and_fits_the_width(mission) -> None:
    manager, ui, output = make_ui(mission)
    ui.run_demo()
    text = "\n".join(output)
    assert text.isascii()                                                          # safe in any Windows console
    too_wide = [line for line in text.splitlines() if len(line) > settings.TEXT_UI_WIDTH]
    assert too_wide == []


def test_messages_come_last_just_above_the_prompt() -> None:
    manager, ui, _ = planning()
    type_all(ui, "go corridor", "go lab")
    lines = render_state(manager.current).splitlines()
    assert lines[-2].startswith("  >> CHECKPOINT REACHED") or lines[-3].startswith("  >> CHECKPOINT REACHED")
    index = max(i for i, line in enumerate(lines) if line == "  CONTROLS")
    assert index < len(lines) - 1 and any(line.startswith("  >>") for line in lines[index:])


def test_run_prints_a_correction_under_the_next_screen() -> None:
    manager, ui, output = make_ui()
    feed = iter(["dance", "quit"])
    ui._input = lambda prompt: next(feed)
    ui.run()
    assert len(output) == 3                                    # first screen, second screen, then the correction
    assert "I do not know the command 'dance'" in output[2] and output[2].lstrip().startswith("!!")
