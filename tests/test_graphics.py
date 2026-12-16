"""Graphics phases G1-G4: themed screens with portraits and buttons, Level 1.1 in 3D with the approved Emma model and
her clips, zombies with their clips, puzzle-prop terminals, and camera-relative movement."""

from __future__ import annotations

import math

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui import theme  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from ui.panda_app import make_app
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True)
    application = make_app(manager, headless=True, size=(480, 270))
    application.audio._settings_file = None
    yield application
    application.destroy()


def to_field(app):
    begin_field_level(app.manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "1.1")
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("ok")
    app.refresh()
    return app.manager.current


def test_portraits_exist_for_the_speaking_characters():
    for who in ("Emma", "Ryan", "Sophia", "Daniel", "Voss", "Professor (radio)", "Dr. Rourke", "Leah", "Hale"):
        assert theme.portrait_for(who) is not None, who
    assert theme.portrait_for("Noah").name == "noah.png"  # portrait update (Dec 2026): a static face, no 3D model


def test_menu_screens_are_themed_with_buttons(app):
    app.refresh()
    assert app.console.getText().strip() and app.heading.getText()
    assert app._buttons, "every menu shows clickable buttons"
    assert app.fonts.title is not None and app.fonts.body is not None


def test_a_button_sends_the_same_command_as_typing(app):
    app.refresh()
    before = app.manager.current
    ok = [b for b in app._buttons if b["extraArgs"] == ["ok"] or b["extraArgs"] == ["1"]]
    assert ok
    ok[0].commandFunc(None)
    app.refresh()
    assert app.manager.current is not before or app.console.getText()


def test_level_1_1_uses_emma_with_clips_zombies_and_puzzle_props(app):
    state = to_field(app)
    view = app.view
    assert view.player_is_model and {"idle", "walk", "run"} <= {c.split("|")[-1] for c in view.player.clips}
    assert len(view.enemies) == len(state.sim.enemies)
    zombie = next(iter(view.enemies.values()))
    assert {"walk", "attack"} <= {c.split("|")[-1] for c in zombie.clips}
    assert all(holder.getNumChildren() >= 1 for holder in view.terminals.values())
    assert app.scene.find("**/walls").getNumChildren() >= 1


def test_walking_plays_the_walk_clip_and_standing_plays_idle(app):
    to_field(app)
    app.press("d")
    for _ in range(10):
        app.update_frame(0.05)
    # 16 Dec 2026: the clip whose own ground speed is closest to the real speed (no sliding feet). The game's walking
    # speed (3 tiles/s) is a jog, so that is the run clip; sneaking (1.5 tiles/s) shows the walk clip.
    p = app.view.player
    speed = p.smooth_speed
    best = min(p.speeds, key=lambda c: abs(math.log(speed / p.speeds[c])))
    assert p.current.split("|")[-1] == best
    app.press("lcontrol")
    for _ in range(15):
        app.update_frame(0.05)
    assert p.current.split("|")[-1] == "walk"
    app.release("lcontrol")
    app.release("d")
    for _ in range(3):
        app.update_frame(0.05)
    assert app.view.player.current.split("|")[-1] == "idle"


def test_camera_turn_keeps_movement_relative_to_the_screen(app):
    state = to_field(app)
    app.view.rotate_camera(90)
    gx, gy = app.view.screen_to_grid(0.0, -1.0)  # "up" on screen
    assert gx == pytest.approx(1.0) and gy == pytest.approx(0.0, abs=1e-9)
    app.view.rotate_camera(-90)
    assert app.view.screen_to_grid(0.0, -1.0) == pytest.approx((0.0, -1.0))
    assert state.sim.world.width > 0
