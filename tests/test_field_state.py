"""Field mode: real movement on the campaign's own levels, terminals open the real puzzles, isolation from the campaign."""

import json

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.extra_states import LevelSelectState, begin_field_level
from core.field_states import FieldState
from core.puzzle_states import PuzzleState
from core.state_manager import StateId
from core.states import DataPaths, HeadquartersState
from core.story_states import CutsceneState
from persistence.campaign_save import CampaignSave, SavedProgress
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from ui.text_ui import TextUI, controls_for, footer_for, render_state
from world.simulation import SimState

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


def game(save=None):
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=save or CampaignSave())
    return manager, TextUI(manager, input_fn=lambda p: "", output_fn=lambda t: None)


def start_field(code="1.1", lead="emma", save=None):
    manager, ui = game(save)
    begin_field_level(manager, PATHS, lead, code)
    manager.apply_pending()
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")
    assert isinstance(manager.current, FieldState)
    return manager, ui, manager.current


def teleport(state, tile):
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    state._enter_room_if_new()


def calm(state):
    state.sim.enemies.clear()  # tests of puzzles and rooms are not about the infected


def solve_everything(state):
    """Walk into every room and solve every puzzle through the real puzzle screen. Returns nothing."""
    board = state.board
    for _ in range(12):
        progressed = False
        for tile, room in state.sim.level.terminals:
            if board.slot(room).puzzle.solved or board.is_locked(room):
                continue
            teleport(state, tile)
            state.interact()
            state.manager.apply_pending()
            screen = state.manager.current
            assert isinstance(screen, PuzzleState)
            screen.submit_answer(screen.puzzle.solution())
            state.manager.handle_action(Action.BACK)
            state.manager.apply_pending()
            progressed = True
        for _, (x, y, w, h) in state.sim.level.rooms:
            teleport(state, (x + 3, y + 2))
        if board.solved_count == board.total:
            return
        assert progressed or board.solved_count == board.total


# ---- direct access --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("code, enemies", [("1.1", 1), ("2.2", 2), ("3.3", 3)])
def test_early_middle_and_final_levels_start_in_field_mode(code, enemies):
    manager, ui, state = start_field(code)
    assert manager.session.test_mode and manager.session.level_code == code
    assert state.level_code == code and len(state.sim.enemies) == enemies and state.sim.state is SimState.RUNNING
    assert state.total_puzzles >= 3 and len(state.sim.level.terminals) == state.total_puzzles
    assert state.messages and state.mission.objective_text() in state.messages[0]


def test_level_select_can_start_field_mode_and_return_to_the_same_list():
    manager, ui = game()
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    labels = [o.label for o in manager.current.options]
    assert any("FIELD MODE" in l for l in labels) and labels[-1] == settings.TEXT_MENU_EXIT
    ui.handle_command(str(1 + next(i for i, l in enumerate(labels) if "FIELD MODE" in l)))
    select = manager.current
    assert isinstance(select, LevelSelectState) and select.field_mode
    ui.handle_command("2.3")
    manager.apply_pending()
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")
    assert isinstance(manager.current, FieldState)
    ui.handle_command("back")
    assert isinstance(manager.current, LevelSelectState) and manager.current.field_mode and manager.session is None
    ui.handle_command("field")                                   # the toggle switches back to route mode
    assert not manager.current.field_mode


# ---- movement, rooms and objects ---------------------------------------------------------------------------------------
def test_typed_commands_walk_run_sneak_wait_and_stay_inside_the_map():
    manager, ui, state = start_field()
    calm(state)
    start = state.sim.player.tile
    ui.handle_command("d 3")
    walked = state.sim.player.tile
    assert walked[0] > start[0] and state.sim.player.mode == "walk"
    ui.handle_command("run d")
    assert state.sim.player.mode == "run"
    ui.handle_command("sneak a")
    assert state.sim.player.mode == "sneak"
    ui.handle_command("w 10")
    for _ in range(30):
        ui.handle_command("a 10")
        ui.handle_command("w 10")
    x, y = state.sim.player.x, state.sim.player.y
    assert 0 < x < state.sim.world.width and 0 < y < state.sim.world.height and state.sim.world.walkable(*state.sim.player.tile)
    ui.handle_command("run")
    assert "Which way" in ui.last_message
    ui.handle_command("wait")
    ui.handle_command("xyzzy")
    assert "do not know the command" in ui.last_message


def test_walking_into_a_room_finds_its_clues_and_announces_a_puzzle():
    manager, ui, state = start_field()
    calm(state)
    room = next(r for r in state.board.rooms if state.board.slot(r).puzzle.title)
    x, y, w, h = dict(state.sim.level.rooms)[room]
    teleport(state, (x + 3, y + 2))
    text = " ".join(state.messages)
    assert state.mission.name_of(room) in text and "interactive puzzle is here" in text
    assert room in state.visited and state.current_room == room


def test_using_nothing_a_locked_terminal_and_the_sealed_exit_are_explained():
    manager, ui, state = start_field()
    calm(state)
    ui.handle_command("e")
    assert "nothing here to use" in state.messages[-1]
    tile, room = state.sim.level.terminals[0]
    teleport(state, tile)
    exit_tile = state.sim.level.exit
    teleport(state, exit_tile)
    ui.handle_command("e")
    assert "exit is sealed" in state.messages[-1] and state.sim.state is SimState.RUNNING


def test_a_terminal_opens_the_real_puzzle_the_world_waits_and_hints_work():
    manager, ui, state = start_field()
    calm(state)
    for tile, room in state.sim.level.terminals:
        if not state.board.is_locked(room):
            break
    teleport(state, tile)
    ui.handle_command("e")
    puzzle = manager.current
    assert isinstance(puzzle, PuzzleState) and state.sim.state is SimState.PAUSED
    assert "PUZZLE INTERFACE" in render_state(puzzle, compact=True)
    ui.handle_command("hint")                                   # final update: a confirmation first, nothing paid
    assert puzzle.hint_pending and puzzle.hint_log.count == 0
    ui.handle_command("ok")
    assert puzzle.hint_log.count == 1 and puzzle.puzzle.hints[0] in puzzle.hint_lines[0]
    ui.handle_command("submit " + puzzle.puzzle.solution())
    assert puzzle.puzzle.solved
    ui.handle_command("")                                       # leave the solved puzzle
    assert manager.current is state and state.sim.state is SimState.RUNNING and state.solved == 1
    assert state.hints.count == 1                               # the hint cost is kept for the level


def test_clearing_a_level_needs_every_puzzle_and_checkpoint_then_the_exit():
    manager, ui, state = start_field("1.1")
    calm(state)
    solve_everything(state)
    assert state.can_exit
    teleport(state, state.sim.level.exit)
    ui.handle_command("e")
    assert state.sim.state is SimState.WON and "LEVEL CLEAR" in " ".join(state.messages)
    assert "LEVEL CLEAR" in render_state(state, compact=True)
    ui.handle_command("d")
    assert "cleared" in state.messages[-1]


def test_every_level_can_be_cleared_in_field_mode():
    for code in load_campaign().level_codes():
        manager, ui, state = start_field(code)
        calm(state)
        solve_everything(state)
        teleport(state, state.sim.level.exit)
        state.interact()
        assert state.sim.state is SimState.WON, code


# ---- danger, pause, restart --------------------------------------------------------------------------------------------
def test_being_caught_stops_the_game_and_restart_resets_world_and_puzzles():
    manager, ui, state = start_field("2.2")
    enemy = state.sim.enemies[0]
    teleport(state, (int(enemy.x), int(enemy.y)))
    enemy.facing = (1.0, 0.0)
    for _ in range(40):
        ui.handle_command("wait")
        if state.sim.state is SimState.CAUGHT:
            break
    assert state.sim.state is SimState.CAUGHT and "CAUGHT" in render_state(state, compact=True)
    ui.handle_command("w")
    assert "caught" in state.messages[-1].lower()
    ui.handle_command("restart")
    assert state.sim.state is SimState.RUNNING and state.sim.time == 0 and state.solved == 0
    assert state.sim.player.tile == state.sim.level.start


def test_pause_freezes_everything_and_resume_continues():
    manager, ui, state = start_field("2.1")
    ui.handle_command("pause")
    frozen = [(e.x, e.y) for e in state.sim.enemies]
    here = state.sim.player.tile
    ui.handle_command("d 3")
    assert state.sim.player.tile == here and "paused" in state.messages[-1].lower()
    assert [(e.x, e.y) for e in state.sim.enemies] == frozen
    ui.handle_command("pause")
    ui.handle_command("d 3")
    assert state.sim.player.tile != here


@pytest.mark.usefixtures("classic_senses")  # Phase 1 upgrade: an infected that sees from afar (earlier ranges)
def test_a_dangerous_run_stops_a_multi_step_command_at_the_first_alarm():
    manager, ui, state = start_field("3.1")
    enemy = state.sim.enemies[0]
    enemy.x, enemy.y = state.sim.player.x + 3, state.sim.player.y
    enemy.facing = (-1.0, 0.0)
    ui.handle_command("w 10")
    assert any(e.state.name in ("CHASE", "ATTACK") for e in state.sim.enemies) or state.sim.state is SimState.CAUGHT
    assert state.sim.time < 10 * 0.4 + 0.5


# ---- screens and isolation -----------------------------------------------------------------------------------------------
def test_the_field_screen_is_plain_ascii_fits_the_width_and_never_shows_solve():
    manager, ui, state = start_field("3.1")
    for command in ("d 3", "help", "e", "pause", "pause"):
        ui.handle_command(command)
        screen = render_state(state, compact=True)
        assert screen.isascii() and max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH
    shown = [render_state(state, compact=True), footer_for(state)] + [f"{c} {m}" for c, m in controls_for(state)]
    assert not any("solve" in t.lower().replace("solved", "") for t in shown)
    assert "@" in screen and "FIELD MODE" in screen


def test_field_mode_never_touches_the_campaign_save(tmp_path):
    path = tmp_path / "c.json"
    save = CampaignSave(path)
    save.write(SavedProgress("emma", "1.3", (("1.1", 900, "Good", 5.0, 0),)))
    before = path.read_bytes()
    manager, ui, state = start_field("3.3", save=CampaignSave(path))
    calm(state)
    solve_everything(state)
    teleport(state, state.sim.level.exit)
    state.interact()
    ui.handle_command("back")
    assert path.read_bytes() == before and manager.session is None and not manager.story_finished
    assert json.loads(path.read_text())["next_level"] == "1.3"
