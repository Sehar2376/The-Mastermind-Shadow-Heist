"""The Panda3D front end, run OFFSCREEN (software renderer): scene, camera, movement, collision, puzzles, menus.

A real on-screen window needs a display; these tests prove everything except that final step. They skip when Panda3D is not installed.
"""

import math
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.extra_states import LevelSelectState, begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.puzzle_states import PuzzleState  # noqa: E402
from core.states import DataPaths, HeadquartersState  # noqa: E402
from core.story_states import CutsceneState  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.panda_app import make_app  # noqa: E402
from world.simulation import SimState  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True)
    window = make_app(manager, headless=True, size=(640, 400))
    yield window
    window.destroy()


def to_field(app, code="1.1"):
    manager = app.manager
    begin_field_level(manager, PATHS, "emma", code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        assert isinstance(manager.current, CutsceneState)
        app.submit("")                                   # the same Enter key a player presses on a story page
        manager.apply_pending()
    app.refresh()
    state = manager.current
    state.sim.enemies.clear()                            # movement tests are not about the infected
    return state


def frames(app, count, dt=1 / 30):
    for _ in range(count):
        app.update_frame(dt)


def distinct_colours(image):
    return len({tuple(round(c, 2) for c in image.getXel(x, y))
                for x in range(0, image.getXSize(), 16) for y in range(0, image.getYSize(), 16)})


def test_the_window_exists_and_a_menu_is_shown_in_the_console_panel(app):
    assert app.win is not None and app.win.getXSize() == 640
    app.refresh()
    assert isinstance(app.manager.current, (CutsceneState, HeadquartersState))
    assert app.console.getText().strip() and not app.hud.getText().strip()


def test_field_mode_builds_a_3d_scene_with_every_object(app):
    state = to_field(app)
    nodes = app.field_nodes
    assert "player" in nodes and "exit" in nodes
    assert sum(1 for k in nodes if k.startswith("terminal:")) == len(state.sim.level.terminals)
    assert not app.scene.isHidden() and app.console.getText() == "" and "FIELD MODE 1.1" in app.hud.getText()
    assert app.scene.find("**/walls").getNumChildren() >= 1


def test_the_camera_follows_the_player(app):
    state = to_field(app)
    before = app.camera.getPos()
    app.press("d")
    frames(app, 45)
    app.release("d")
    after = app.camera.getPos()
    px, py = state.sim.player.x, state.sim.player.y
    # Delivery B: the default camera is over the right shoulder (smooth follow, a small offset to the side)
    # (final 3D update: elevated and mostly centred; backed against a wall it may sit diagonally behind)
    # (camera update: the walk ends in the east corridor with a wall right behind the player; the camera now swings
    # aside along the corridor instead of sitting on the player, so it follows from up to about 3 tiles away)
    assert after.x > before.x and math.hypot(after.x - px, after.y + py) == pytest.approx(2.4, abs=0.9)
    assert app.field_nodes["player"].getPos().x == pytest.approx(px) and app.field_nodes["player"].getPos().y == pytest.approx(-py)
    # the classic overhead view (V) still follows exactly
    app.view.set_camera_mode("overhead")
    frames(app, 2)
    assert app.camera.getPos().x == pytest.approx(px) and app.camera.getPos().y < -py
    app.view.set_camera_mode("third")


def test_keys_move_the_player_and_run_is_faster_than_walk_and_sneak_slower(app):
    distance = {}
    for name, extra in (("sneak", "lcontrol"), ("walk", None), ("run", "lshift")):
        state = to_field(app)
        start = state.sim.player.x
        if extra:
            app.press(extra)
        app.press("d")
        frames(app, 15)
        app.release("d")
        if extra:
            app.release(extra)
        distance[name] = state.sim.player.x - start
    assert distance["sneak"] < distance["walk"] < distance["run"]


def test_walls_stop_the_player_in_3d_too(app):
    state = to_field(app)
    world = state.sim.world
    app.press("a")
    app.press("w")
    frames(app, 400)
    app.release("a")
    app.release("w")
    assert world.walkable(*state.sim.player.tile) and 0 < state.sim.player.x < world.width and 0 < state.sim.player.y < world.height


def test_a_terminal_opens_the_puzzle_screen_hints_work_and_the_player_returns_to_the_room(app):
    state = to_field(app)
    for tile, room in state.sim.level.terminals:
        if not state.board.is_locked(room):
            break
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    app.field_action(Action.INTERACT)
    app.refresh()
    puzzle = app.manager.current
    assert isinstance(puzzle, PuzzleState) and app.scene.isHidden() and "PUZZLE INTERFACE" in app.console.getText()
    app.submit("hint")                                   # final update: OK / CANCEL first, nothing paid yet
    assert puzzle.hint_pending and puzzle.hint_log.count == 0
    app.submit("ok")
    assert puzzle.hint_log.count == 1 and puzzle.puzzle.hints[0].split()[0] in app.console.getText()
    assert puzzle.hint_reveal is not None                # the hint window (GOT IT)
    app.submit("dismiss")
    assert puzzle.hint_reveal is None
    app.submit("submit " + puzzle.puzzle.solution())
    assert puzzle.puzzle.solved
    app.submit("")                                       # Return to Room
    assert app.manager.current is state and not app.scene.isHidden() and state.sim.state is SimState.RUNNING


def test_pause_and_restart_work_from_the_keyboard_actions(app):
    state = to_field(app)
    app.field_action(Action.PAUSE)
    assert state.sim.state is SimState.PAUSED
    here = state.sim.player.x
    app.press("d")
    frames(app, 20)
    app.release("d")
    assert state.sim.player.x == here
    app.field_action(Action.PAUSE)
    app.field_action(Action.FIELD_RESTART)
    assert state.sim.state is SimState.RUNNING and state.sim.time == 0


def test_the_view_actually_renders_and_changes_when_the_player_moves(app):
    state = to_field(app)
    first = app.screenshot_image()
    assert first.getXSize() == 640 and distinct_colours(first) > 8      # floor, walls, player, text: not a blank frame
    app.press("d")
    frames(app, 60)
    app.release("d")
    second = app.screenshot_image()
    assert any(first.getXel(x, y) != second.getXel(x, y) for x in range(0, 640, 8) for y in range(0, 400, 8))


def test_back_returns_to_the_menus_without_crashing_and_the_scene_is_hidden(app):
    to_field(app)
    app.field_action(Action.BACK)
    app.refresh()
    assert isinstance(app.manager.current, LevelSelectState) and app.scene.isHidden() and app.hud.getText() == ""
    app.submit("lead")                                   # menus keep working through the typing box
    assert "You will play as" in app.manager.current.notice or app.manager.current.lead_name


def test_the_graphical_launcher_runs_headless_and_exits_cleanly():
    result = subprocess.run([sys.executable, "main.py", "--graphical", "--headless", "--frames", "3", "--no-log", "--field", "2.3",
                             "--save", str(ROOT / "save" / "panda_test_never_written.json")],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr[-400:]
    assert not (ROOT / "save" / "panda_test_never_written.json").exists()


def test_a_bad_level_code_is_a_clean_error():
    result = subprocess.run([sys.executable, "main.py", "--field", "9.9", "--no-log"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode != 0 and "no level" in result.stderr
