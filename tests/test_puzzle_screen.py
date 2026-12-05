"""Stage 3 tests: the interactive puzzle screen, the clue rules, lockout, objectives and all nine levels."""

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.puzzle_states import PuzzleState
from core.state_manager import StateId
from core.states import DataPaths, MissionBriefingState, RoutePlanningState, RouteReviewState
from core.story_states import begin_level
from persistence.profile import PlayerProfile
from puzzles.base import PuzzleStatus
from puzzles.loader import read_puzzle_file
from story.campaign import load_campaign
from story.rules import puzzle_book
from story.session import CampaignSession
from ui.demo import DemoPlayer
from ui.text_ui import TextUI, render_clues, render_state, _puzzle_panel

LEVELS = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


def level_game(code: str = "1.1", required: bool = True, lead: str = "emma", assist: bool = True):
    """A story game standing in the route-planning screen of one level, with a text UI that collects its output.

    `assist` is the practice mode (clue text shown when found and on the puzzle screen); most tests here use it so they
    can read the clues. The tests for normal play pass assist=False.
    """
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign, puzzles_required=required, puzzle_assist=assist)
    session = CampaignSession(campaign, lead)
    while session.level_code != code:
        session.finish_level(100, "A", 10.0, 0)
    manager.session = session
    begin_level(manager, DataPaths())
    manager.apply_pending()
    output: list[str] = []
    ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=output.append)
    assert isinstance(manager.current, MissionBriefingState)
    ui.handle_command("ok")
    assert isinstance(manager.current, RoutePlanningState)
    return manager, ui


def go(ui: TextUI, *rooms: str) -> None:
    for room in rooms:
        ui.handle_command(f"go {room}")


def open_puzzle(manager, ui) -> PuzzleState:
    ui.handle_command("solve")
    assert isinstance(manager.current, PuzzleState), ui.last_message
    return manager.current


def at_guard_post(required: bool = True):
    manager, ui = level_game("1.1", required)
    go(ui, "guard post")
    return manager, ui


# ----- opening and reading a puzzle --------------------------------------------------------------------------
def test_solve_opens_the_puzzle_screen_with_title_description_and_instructions() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    assert manager.depth == 2 and state.state_id is StateId.PUZZLE
    screen = render_state(state, compact=True)
    assert "PUZZLE: Guard Locker" in screen and "THE SCENE" in screen and "dented steel locker" in screen
    assert "WHAT TO DO" in screen and "3-digit code" in screen
    assert "Attempts left: 3 of 3" in screen and "locker code" in screen  # the clue from the gate


def test_screens_fit_the_width_and_are_plain_ascii() -> None:
    manager, ui = at_guard_post()
    screen = render_state(open_puzzle(manager, ui))
    assert screen.isascii() and max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH


def test_the_view_carries_everything_a_screen_needs() -> None:
    manager, ui = at_guard_post()
    view = open_puzzle(manager, ui).view
    assert view.title == "Guard Locker" and view.room_name == "Guard Post" and view.kind == "keypad"
    assert view.can_answer and not view.solved and not view.locked_out and not view.locked_by_clues
    assert view.attempts_left == view.max_attempts == 3 and len(view.relevant_clues) == 1


def test_solve_in_a_room_without_a_puzzle_says_so() -> None:
    manager, ui = level_game("1.1")
    ui.handle_command("solve")
    assert isinstance(manager.current, RoutePlanningState) and "no puzzle" in manager.current.notice


def test_the_classic_game_has_no_puzzle_commands() -> None:
    manager = new_state_manager()
    ui = TextUI(manager, input_fn=lambda p: "", output_fn=lambda t: None)
    ui.handle_command("solve")
    assert "'solve' is not used on this screen" in ui.last_message
    ui.handle_command("1")  # New Game: the classic team selection, which has no puzzle layer
    assert manager.current.state_id is StateId.TEAM_SELECTION


# ----- answers -------------------------------------------------------------------------------------------------
def test_a_correct_answer_solves_the_puzzle_and_gives_the_clue() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command("472")
    assert state.puzzle.solved and "CORRECT!" in state.announcement and "(1 of 3)" in state.announcement
    assert any("Security card" in clue for clue in state.clue_lines)
    screen = render_state(state, compact=True)
    assert "SOLVED" in screen and "CLUE FOUND" in screen and "pops open" in screen


def test_a_wrong_answer_uses_an_attempt_and_says_how_many_are_left() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command("111")
    assert state.notice == "WRONG. 2 of 3 attempts left." and state.puzzle.attempts_left == 2 and not state.puzzle.solved
    assert "Attempts left: 2 of 3" in render_state(state, compact=True)


@pytest.mark.parametrize("typed", ["abc", "47", "47211", "4 7 x"])
def test_invalid_input_is_refused_without_using_an_attempt(typed: str) -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command(typed)
    assert state.puzzle.attempts_left == 3 and state.notice and "WRONG" not in state.notice


def test_answer_prefix_and_dashes_work() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command("answer 4-7-2")
    assert state.puzzle.solved


def test_passwords_ignore_capitals_and_keep_their_spelling_for_checking() -> None:
    manager, ui = level_game("1.1")
    go(ui, "guard post")
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("back")
    go(ui, "records closet")
    state = open_puzzle(manager, ui)
    ui.handle_command("HoLLoW")
    assert state.puzzle.solved and "door code" in " ".join(state.clue_lines)


def test_enter_alone_on_an_unsolved_puzzle_asks_for_an_answer() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command("")
    assert "Type your answer" in state.notice and manager.current is state


def test_help_quit_and_how_work_on_the_puzzle_screen() -> None:
    manager, ui = at_guard_post()
    open_puzzle(manager, ui)
    ui.handle_command("help")
    assert "Type the answer" in ui.last_message and "clues" in ui.last_message
    ui.handle_command("how")
    assert "PUZZLE" in ui.last_message
    ui.handle_command("quit")
    assert manager.should_quit


# ----- three attempts, lockout, reset -----------------------------------------------------------------------------
def test_three_wrong_answers_lock_the_puzzle_and_charge_the_penalty() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    before = planning.route.total_minutes
    state = open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("111")
    assert state.puzzle.status is PuzzleStatus.LOCKED_OUT and "locks out" in state.notice
    assert state.board.penalty_minutes == settings.PUZZLE_LOCKOUT_PENALTY_MINUTES == 3
    assert planning.route.total_minutes == before + 3
    screen = render_state(state, compact=True)
    assert "LOCKED OUT" in screen and "3 minutes" in screen and "reset to try again" in screen


def test_a_locked_out_puzzle_refuses_even_the_right_answer() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("111")
    ui.handle_command("472")
    assert not state.puzzle.solved and "Locked out" in state.notice
    assert state.board.penalty_minutes == 3  # no second penalty


def test_reset_gives_the_attempts_back_and_the_puzzle_can_then_be_solved() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("111")
    ui.handle_command("reset")
    assert state.puzzle.status is PuzzleStatus.UNSOLVED and state.puzzle.attempts_left == 3
    assert "attempts again" in state.announcement
    ui.handle_command("472")
    assert state.puzzle.solved and state.board.penalty_minutes == 3


def test_reset_without_a_lockout_changes_nothing() -> None:
    manager, ui = at_guard_post()
    state = open_puzzle(manager, ui)
    ui.handle_command("111")
    ui.handle_command("reset")
    assert state.puzzle.attempts_left == 2 and "no lockout" in state.notice


def test_the_penalty_shows_on_the_route_screen_and_stays_after_undo() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("111")
    ui.handle_command("back")
    assert manager.current is planning
    assert "Puzzle lockout penalties: 3 min" in render_state(planning, compact=True)
    ui.handle_command("undo")
    assert planning.route.total_minutes >= 3


# ----- clue requirements ----------------------------------------------------------------------------------------------
def test_a_puzzle_is_locked_until_its_clue_is_found() -> None:
    manager, ui = level_game("1.1")
    go(ui, "guard post", "records closet")
    state = open_puzzle(manager, ui)
    view = state.view
    assert view.locked_by_clues and not view.can_answer and view.missing_clues == 1
    screen = render_state(state, compact=True)
    assert "LOCKED until you find the missing clue" in screen and "not found 1 clue" in screen
    ui.handle_command("hollow")  # the right answer, but too early
    assert not state.puzzle.solved and state.puzzle.attempts_left == 3 and "Locked" in state.notice


def test_a_puzzle_unlocks_when_the_clue_is_collected() -> None:
    manager, ui = level_game("1.1")
    go(ui, "guard post")
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("back")
    go(ui, "records closet")
    assert open_puzzle(manager, ui).view.can_answer


def test_free_clues_are_found_on_entering_a_room_once() -> None:
    manager, ui = level_game("1.1")
    planning = manager.current
    assert "Notice board" in render_state(planning, compact=True)  # the gate clue, at the start
    go(ui, "service yard")
    assert planning.clue_lines and "diagram" in planning.clue_lines[0]
    go(ui, "facility gate", "service yard")
    assert planning.clue_lines == []


def test_the_clues_command_lists_everything_found() -> None:
    manager, ui = level_game("1.1")
    ui.handle_command("clues")
    assert "CLUES YOU HAVE FOUND (1)" in ui.last_message and "Notice board" in ui.last_message
    go(ui, "service yard")
    assert "(2)" in render_clues(manager.current.board)


def test_arriving_at_a_locked_puzzle_says_it_is_locked() -> None:
    manager, ui = level_game("1.1")
    go(ui, "guard post", "records closet")
    assert "It is locked" in manager.current.announcement


# ----- leaving, progress, objectives -------------------------------------------------------------------------------------
def test_back_leaves_the_puzzle_and_the_route_is_untouched() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    path = planning.route.path
    open_puzzle(manager, ui)
    ui.handle_command("111")
    ui.handle_command("back")
    assert manager.current is planning and manager.depth == 1
    assert planning.route.path == path
    reopened = open_puzzle(manager, ui)
    assert reopened.puzzle.attempts_left == 2  # progress is kept


def test_solving_updates_the_objectives_and_announces_it() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    rows = {(row.role, row.location_id): row for row in planning.objectives()}
    assert not rows[("PUZZLE", "guard_post")].done and "ready" in rows[("PUZZLE", "guard_post")].note
    assert "locked" in rows[("PUZZLE", "records")].note
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("")  # Enter on a solved puzzle leaves it
    assert manager.current is planning
    rows = {(row.role, row.location_id): row for row in planning.objectives()}
    assert rows[("PUZZLE", "guard_post")].done and rows[("PUZZLE", "guard_post")].note == "solved"
    assert "ready" in rows[("PUZZLE", "records")].note  # its clue is now in hand
    assert "PUZZLE SOLVED: Guard Locker (1 of 3)" in planning.announcement
    screen = render_state(planning, compact=True)
    assert "[x] PUZZLE        Guard Post" in screen
    assert "Records Closet  [CHECKPOINT; PUZZLE]" in screen  # the solved one is not an option from its own room


def test_solved_puzzles_stay_solved_after_undo() -> None:
    manager, ui = at_guard_post()
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("back")
    ui.handle_command("undo")
    assert manager.current.board.status("guard_post") is PuzzleStatus.SOLVED


def test_the_option_list_marks_rooms_with_puzzles() -> None:
    manager, ui = at_guard_post()
    assert "Records Closet  [CHECKPOINT; PUZZLE]" in render_state(manager.current, compact=True)


# ----- puzzles must be solved to finish (the real game) ---------------------------------------------------------------------
def walk_everything_without_solving(ui) -> None:
    go(ui, "service yard", "generator room", "service yard", "guard post", "records closet", "main door")


def test_the_goal_room_stays_sealed_while_puzzles_are_unsolved() -> None:
    manager, ui = level_game("1.1", required=True)
    walk_everything_without_solving(ui)
    planning = manager.current
    assert isinstance(planning, RoutePlanningState) and planning.route.current == "records"  # the door did not open
    assert "Main Door is locked. Solve the remaining puzzles first (0 of 3 done)" in planning.notice
    assert planning.goal_locked and not planning.is_route_complete
    assert "GOAL - locked" in render_state(planning, compact=True)
    ui.handle_command("finish")
    assert isinstance(manager.current, RoutePlanningState)


def test_without_the_requirement_the_old_behaviour_is_kept() -> None:
    manager, ui = level_game("1.1", required=False)
    walk_everything_without_solving(ui)
    assert manager.current.is_route_complete
    ui.handle_command("finish")
    assert isinstance(manager.current, RouteReviewState)


def test_solving_the_last_puzzle_completes_the_route() -> None:
    manager, ui = level_game("1.1", required=True)
    planning = manager.current
    go(ui, "service yard", "generator room")
    open_puzzle(manager, ui)
    ui.handle_command("red:a blue:b green:c")
    ui.handle_command("back")
    go(ui, "service yard", "guard post")
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("back")
    go(ui, "records closet")
    open_puzzle(manager, ui)
    ui.handle_command("hollow")
    ui.handle_command("back")
    assert "Every puzzle is solved" in planning.announcement and "GOAL" in planning.announcement
    go(ui, "main door")
    assert planning.is_route_complete and "ROUTE COMPLETE" in planning.announcement
    ui.handle_command("finish")
    assert isinstance(manager.current, RouteReviewState)


def test_the_goal_unlocks_after_the_last_puzzle() -> None:
    manager, ui = level_game("1.1", required=True)
    planning = manager.current
    for command in ("go service yard", "go generator room"):
        ui.handle_command(command)
    open_puzzle(manager, ui)
    ui.handle_command("red:a blue:b green:c")
    ui.handle_command("back")
    go(ui, "service yard", "guard post")
    open_puzzle(manager, ui)
    ui.handle_command("472")
    ui.handle_command("back")
    go(ui, "records closet")
    open_puzzle(manager, ui)
    ui.handle_command("hollow")
    ui.handle_command("back")
    assert not planning.goal_locked
    go(ui, "main door")
    assert planning.route.current == "door" and planning.is_route_complete


def test_a_lockout_penalty_lowers_the_time_score() -> None:
    manager, ui = level_game("1.1", required=True)
    planning = manager.current
    board = planning.board
    go(ui, "guard post")
    open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("111")
    assert board.penalty_minutes == 3 and planning.route.total_minutes == planning.route.graph.path_minutes(planning.route.path) + 3


# ----- all nine levels, through the typed commands -------------------------------------------------------------------------
@pytest.mark.parametrize("code", LEVELS)
def test_every_level_can_be_played_through_the_puzzle_screen(code: str) -> None:
    manager, ui = level_game(code, required=True)
    planning = manager.current
    board = planning.board
    player = DemoPlayer()
    for _ in range(500):
        if isinstance(manager.current, RouteReviewState):
            break
        command = player.next_command(manager.current)
        assert command is not None, render_state(manager.current)
        ui.handle_command(command)
    assert isinstance(manager.current, RouteReviewState)
    assert board.all_solved and board.goal_open and board.solved_count == board.total
    assert planning.route.check() == (True, "")


def walk_to_the_goal_door(manager, ui, expect_locked: bool) -> None:
    """Walk the planner's route, never opening a puzzle, up to and including the step into the goal room."""
    from mission.route_planner import RouteAlgorithm, plan_route
    planning = manager.current
    for _ in range(60):
        route = planning.route
        remaining = route.remaining_checkpoints()
        if route.current == planning.mission.goal and not remaining:
            return
        plan = plan_route(planning.graph, planning.request.continue_from(route.current, remaining), RouteAlgorithm.A_STAR)
        assert plan.found and len(plan.path) > 1
        rooms = [room for room, _ in planning.options]
        step = plan.path[1]
        ui.handle_command(str(rooms.index(step) + 1))
        if expect_locked and step == planning.mission.goal:
            assert route.current != step and "is locked" in planning.notice
            return
    raise AssertionError("never reached the goal door")


@pytest.mark.parametrize("code", LEVELS)
def test_every_level_keeps_its_goal_sealed_while_a_puzzle_is_missing(code: str) -> None:
    """Solve every puzzle but the last one the demo meets, then walk everywhere: the goal room stays sealed."""
    manager, ui = level_game(code, required=True)
    planning = manager.current
    board = planning.board
    player = DemoPlayer()
    for _ in range(500):
        state = manager.current
        if isinstance(state, PuzzleState) and board.solved_count == board.total - 1 and not state.puzzle.solved:
            ui.handle_command("back")  # leave the very last puzzle unsolved
            break
        ui.handle_command(player.next_command(state))
    assert board.solved_count == board.total - 1
    walk_to_the_goal_door(manager, ui, expect_locked=True)
    assert planning.route.current != planning.mission.goal and not planning.is_route_complete
    assert "Solve the remaining puzzles first" in planning.route.requirement()
    ui.handle_command("finish")
    assert isinstance(manager.current, RoutePlanningState)


# ----- every puzzle of every level can be shown --------------------------------------------------------------------------------
def all_puzzle_ids():
    return [(code, spec["room"]) for code, level in read_puzzle_file(settings.PUZZLE_FILE).items() for spec in level["puzzles"]]


@pytest.mark.parametrize("code, room", all_puzzle_ids())
def test_every_puzzle_has_a_readable_screen_and_solves_through_the_ui(code: str, room: str) -> None:
    board = puzzle_book().board(code)
    for clue_room in read_puzzle_file(settings.PUZZLE_FILE)[code]["free_clues"]:
        board.visit(clue_room)
    for other in board.rooms:  # give the crew every clue so this puzzle is open
        for clue in board.slot(other).gives:
            board._grant((clue,))  # noqa: SLF001 - test shortcut
    manager = new_state_manager(profile=PlayerProfile())
    state = PuzzleState(manager, board, room, room)
    lines = _puzzle_panel(state.view)
    screen = "\n".join(lines)
    puzzle = board.slot(room).puzzle
    flat = " ".join(screen.split())
    assert puzzle.title in screen and puzzle.description in flat and puzzle.instructions() in flat
    for fact in puzzle.facts():
        assert " ".join(fact.split()) in flat
    assert screen.isascii() and max(len(line) for line in lines) <= settings.TEXT_UI_WIDTH
    state.submit_answer(puzzle.solution())
    assert puzzle.solved and state.announcement.startswith("CORRECT!")


def test_every_puzzle_in_the_data_file_has_a_scene_and_something_to_tell_when_solved() -> None:
    for level in read_puzzle_file(settings.PUZZLE_FILE).values():
        for spec in level["puzzles"]:
            assert spec["description"].strip(), spec["id"]
            assert spec.get("success", "").strip() or spec.get("story"), spec["id"]


# ----- the puzzle state itself, driven by Actions ----------------------------------------------------------------------------------
def test_actions_drive_the_puzzle_state() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    state = open_puzzle(manager, ui)
    manager.handle_action(Action.CONFIRM)
    assert "Type your answer" in state.notice
    state.submit_answer("472")
    manager.handle_action(Action.CONFIRM)  # solved: confirm leaves
    assert manager.current is planning


def test_back_action_closes_and_tells_the_route_screen() -> None:
    manager, ui = at_guard_post()
    planning = manager.current
    state = open_puzzle(manager, ui)
    state.submit_answer("472")
    manager.handle_action(Action.BACK)
    assert manager.current is planning and "PUZZLE SOLVED" in planning.announcement


def test_a_puzzle_state_needs_a_room_with_a_puzzle() -> None:
    board = puzzle_book().board("1.1")
    with pytest.raises(ValueError):
        PuzzleState(new_state_manager(), board, "gate", "Gate")


def test_a_story_level_missing_from_the_puzzle_file_still_plays_without_puzzles(monkeypatch) -> None:
    import story.rules as rules
    from puzzles.loader import PuzzleBook
    only_first = {"1.1": read_puzzle_file(settings.PUZZLE_FILE)["1.1"]}
    monkeypatch.setattr(rules, "_book", PuzzleBook(only_first))
    manager, ui = level_game("1.2", required=True)  # 1.2 is a fixed-order level: no rules needed, no puzzle data
    planning = manager.current
    assert planning.board is None and planning.puzzle_here is False
    ui.handle_command("solve")
    assert "'solve' is not used on this screen" in ui.last_message
    walk_to_the_goal_door(manager, ui, expect_locked=False)
    assert planning.is_route_complete


# ----- the review findings: results are told AFTER the puzzle, never on arrival -----------------------------------------
def test_the_vault_does_not_open_before_the_password_is_solved() -> None:
    manager, ui = level_game("3.3", required=True)
    planning = manager.current
    go(ui, "chemical bay")
    open_puzzle(manager, ui)
    ui.handle_command("alpha=3 omega=1")
    ui.handle_command("back")
    go(ui, "power junction")
    open_puzzle(manager, ui)
    ui.handle_command("red:a blue:b green:c yellow:d white:e black:f")
    ui.handle_command("back")
    go(ui, "memory room")
    open_puzzle(manager, ui)
    ui.handle_command("m2 m1 m3")
    ui.handle_command("back")
    go(ui, "password console")
    assert "vault door opens" not in render_state(planning, compact=True)  # arriving at the console is not solving it
    go(ui, "vault chamber")
    assert planning.route.current == "password" and "locked" in planning.notice
    state = open_puzzle(manager, ui)
    ui.handle_command("hollow lazarus remember")
    assert "The final password is accepted. The vault door opens." in render_state(state, compact=True)
    ui.handle_command("back")
    go(ui, "vault chamber")
    screen = " ".join(render_state(planning, compact=True).split())  # lines are wrapped on screen
    assert planning.route.current == "vault" and "FORMULA X-17 - ORIGINAL STABLE SAMPLE" in screen and "DISARMED" in screen


def test_arrival_text_never_tells_the_result_of_a_puzzle_in_that_room() -> None:
    import json
    import glob
    data = read_puzzle_file(settings.PUZZLE_FILE)
    for code, level in data.items():
        arrival = json.load(open(settings.STORY_DIR / f"level_{code.replace('.', '_')}.json", encoding="utf-8"))["on_arrive"]
        for spec in level["puzzles"]:
            told_on_solve = set(spec.get("story", []))
            assert not told_on_solve & set(arrival.get(spec["room"], [])), (code, spec["room"])
    final = json.load(open(settings.STORY_DIR / "level_3_3.json", encoding="utf-8"))["on_arrive"]
    assert all(room not in final for room in ("chem", "circuit", "password"))


def test_story_lines_of_a_solved_puzzle_appear_on_the_puzzle_screen() -> None:
    manager, ui = level_game("1.2", required=True)
    go(ui, "junction box")
    state = open_puzzle(manager, ui)
    ui.handle_command("red:a blue:b green:c yellow:d")
    assert state.story_lines == ["Sparks jump as the last wire clicks in. The corridor lights hold steady."]
    assert "| Sparks jump" in render_state(state, compact=True)


def test_the_level_3_3_briefing_names_all_four_puzzles() -> None:
    manager, ui = level_game("3.3", required=True)
    briefing_text = manager.current.mission.briefing
    assert "four connected puzzles" in briefing_text and "memory wall" in briefing_text
    assert manager.current.board.total == 4


def test_every_briefing_is_in_line_with_the_puzzles_of_its_level() -> None:
    import json
    expectations = {"2.2": ("symbols", "ventilation", "terminal"), "2.3": ("desk", "records wall", "computer", "recordings"),
                    "3.1": ("encrypted message", "three stacks", "index terminal")}
    for code, words in expectations.items():
        text = json.load(open(settings.STORY_DIR / f"level_{code.replace('.', '_')}.json", encoding="utf-8"))["briefing"].lower()
        assert all(word in text for word in words), code


def test_the_final_password_is_typed_with_spaces_and_says_so() -> None:
    board = puzzle_book().board("3.3")
    puzzle = board.slot("password").puzzle
    assert puzzle.solution() == "hollow lazarus remember"
    assert "23 characters, spaces count" in puzzle.instructions()
    assert puzzle.submit("hollowlazarusremember").counted and not puzzle.solved  # no spaces: a wrong answer
    assert puzzle.submit("HOLLOW  Lazarus remember").correct


def test_a_password_without_spaces_says_no_spaces() -> None:
    puzzle = puzzle_book().board("3.1").slot("index").puzzle
    assert puzzle.solution() == "iron-gate-seven" and "no spaces" in puzzle.instructions()


def test_a_joiner_of_one_space_is_kept() -> None:
    from puzzles import build_puzzle
    puzzle = build_puzzle({"kind": "password", "id": "j", "title": "J", "fragments": ["red", "door"], "joiner": " "})
    assert puzzle.solution() == "red door" and puzzle.submit("RED DOOR").correct


@pytest.mark.parametrize("story", ["text", [], ["x"] * 7, [""], [5], ["x" * 401]])
def test_bad_story_lines_are_rejected(story) -> None:
    from core.errors import PuzzleDataError
    from puzzles import build_puzzle
    with pytest.raises(PuzzleDataError, match="story"):
        build_puzzle({"kind": "keypad", "id": "k", "title": "K", "code": "123", "story": story})


def test_the_final_cutscene_builds_on_the_testimony() -> None:
    import json
    outro = json.dumps(load_campaign_outro())
    assert "suddenly opens" not in outro and "Her testimony is true" in outro and "walks into the light" not in outro and "a hidden door beside it opens" in outro


def load_campaign_outro():
    import json
    return json.load(open(settings.STORY_DIR / "campaign.json", encoding="utf-8"))["missions"][2]["levels"][2]["outro"]   # the confrontation after the vault
