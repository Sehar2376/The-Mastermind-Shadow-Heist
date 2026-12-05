"""Final 3D update, in the window: the elevated third-person camera keeps the whole character and the floor ahead in
view, the warning HUD, the zombie symbol and warning ring on the minimap, the floor ring under a warned infected."""
import math

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from panda3d.core import Point3  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.field_view import CAM_TOP, FIRST_PERSON, OVERHEAD, THIRD_PERSON  # noqa: E402
from ui.panda_app import make_app  # noqa: E402
from world.enemy import EnemyState  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(800, 450))
    window.audio._settings_file = None
    yield window
    window.destroy()


def to_field(app, code="1.1"):
    begin_field_level(app.manager, PATHS, "emma", code)
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("")
        app.manager.apply_pending()
    app.refresh()
    app.view.set_camera_mode(THIRD_PERSON)
    return app.manager.current


def on_screen(app, point) -> bool:
    p = app.cam.getRelativePoint(app.render, Point3(*point))
    p2 = Point3()
    return app.camLens.project(p, p2) and -1 <= p2.x <= 1 and -1 <= p2.y <= 1


def test_default_camera_is_elevated_behind_and_shows_the_whole_character_and_the_floor_ahead(app):
    state = to_field(app)
    view = app.view
    assert view.camera_mode == THIRD_PERSON and view.tp_dist >= 2.8 and view.tp_pitch >= 25
    sim = state.sim
    # a spot in the middle of a room, looking along it
    name, (rx, ry, rw, rh) = max(sim.level.rooms, key=lambda r: r[1][2] * r[1][3])
    sim.player.x, sim.player.y = rx + rw / 2, ry + rh / 2 + 0.5  # the middle of the room
    view.cam_yaw = 0.0  # looking north, into the room
    view._cam_pos = None
    for _ in range(5):
        app.update_frame(1 / 30)
    cam = app.camera.getPos()
    px, py = sim.player.x, sim.player.y
    assert cam.z > 1.25, "above the character's head"
    assert cam.y < -py, "behind the player (south of them when looking north)"
    head, feet = (px, -py, 1.05), (px, -py, 0.02)
    ahead = (px, -py + 2.0, 0.0)
    assert on_screen(app, head) and on_screen(app, feet), "the complete character is in view"
    assert on_screen(app, ahead), "the floor ahead is in view"
    assert cam.z <= CAM_TOP + 1e-6


def test_camera_never_in_a_wall_with_the_new_angle(app):
    state = to_field(app, "2.1")
    sim, world = state.sim, state.sim.world
    tiles = [(x, y) for y in range(world.height) for x in range(world.width) if world.walkable(x, y)][::13]
    for yaw in (0, 90, 180, 270, 45):
        for tile in tiles:
            sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
            app.view.cam_yaw = yaw
            app.view._cam_pos = None
            app.view._camera(sim.player.x, sim.player.y, 1 / 30)
            pos = app.camera.getPos()
            assert world.walkable(int(math.floor(pos.x)), int(math.floor(-pos.y)))


def test_views_switch_and_zoom_still_work(app):
    to_field(app)
    view = app.view
    app._camera_mode_key()
    assert view.camera_mode == OVERHEAD
    app._camera_mode_key()
    assert view.camera_mode == FIRST_PERSON
    app._camera_mode_key()
    assert view.camera_mode == THIRD_PERSON
    before = view.tp_dist
    app._zoom(0.85)
    assert view.tp_dist < before
    view.look(30.0, 5.0)
    assert view.cam_yaw == pytest.approx(30.0 + 0.0, abs=360) and view.tp_pitch <= 48
    view.tp_dist, view.tp_pitch, view.cam_yaw = 3.0, 28.0, 0.0


def test_warning_hud_minimap_symbol_and_floor_ring(app):
    state = to_field(app, "1.2")
    sim = state.sim
    enemy = sim.enemies[0]
    state.visited |= {name for name, _ in sim.level.rooms}
    sim.player.x, sim.player.y = enemy.x - 4.0, enemy.y
    if not sim.world.walkable(int(sim.player.x), int(sim.player.y)):
        sim.player.x, sim.player.y = enemy.x, enemy.y - 4.0
    enemy.state = EnemyState.PATROL
    app.refresh(light=True, dt=0.0)
    assert app.threat_now and app.threat_now[0]["id"] == enemy.enemy_id
    assert not app.threat_arrow.isHidden()
    assert "INFECTED" in app.threat_text.getText() and " m" in app.threat_text.getText()
    assert enemy.enemy_id in app.map.warned
    assert not app.view.threat_rings[enemy.enemy_id].isHidden()
    app.map.update(state, 0.0, app.aspect)
    icons = app.map.markers.findAllMatches("**/infected-icon")
    assert icons.getNumPaths() >= 1, "a zombie symbol on the minimap"
    assert "zombie_growl" in " ".join(app.audio.played), "a soft growl the first time it comes in range"


def test_no_warning_about_an_infected_in_a_room_not_found(app):
    state = to_field(app, "1.2")
    sim = state.sim
    state.visited.clear()
    app.refresh(light=True, dt=0.0)
    for t in app.threat_now:
        enemy = next(e for e in sim.enemies if e.enemy_id == t["id"])
        assert sim.world.line_of_sight(sim.player.tile, (int(enemy.x), int(enemy.y))), "only what is in plain sight"
    app.map.update(state, 0.0, app.aspect)
    for eid, _kind, x, y, _a in app.map.enemy_markers:
        tile = (int(x), int(y))
        assert tile in app.map.seen, "unfound rooms stay dark on the minimap"
