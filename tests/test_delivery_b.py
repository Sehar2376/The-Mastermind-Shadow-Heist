"""Delivery B (4 Dec 2026): the 3D upgrade. Modelled architecture around the grid, the third-person camera (and the
overhead view), lights and the flashlight, animated doors, horror effects, the opening and ending cinematics, and the
shader pipeline with its fallback. Offscreen; skipped without Panda3D. The full Auto-Play campaigns of both leads run
in scripts/autoplay_check.py."""
import math

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths, HeadquartersState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui import architecture  # noqa: E402
from ui.field_view import ACTIVE_LIGHTS, FIRST_PERSON, OVERHEAD, THIRD_PERSON  # noqa: E402
from ui.panda_app import make_app  # noqa: E402
from world.enemy import EnemyState  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 400))
    window.audio._settings_file = None
    yield window
    window.destroy()


def to_field(app, code="1.1", lead="emma"):
    manager = app.manager
    begin_field_level(manager, PATHS, lead, code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    if app.view.camera_mode != THIRD_PERSON:
        app.view.toggle_camera_mode()
    return manager.current


def frames(app, n, dt=1 / 30):
    for _ in range(n):
        app.update_frame(dt)


# ----- modelled architecture ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_every_level_is_modelled_around_an_unchanged_grid(app, code):
    state = to_field(app, code)
    world = state.sim.world
    before = ["".join(world.tile_at(x, y) for x in range(world.width)) for y in range(world.height)]
    built = architecture.build(world, tuple(state.sim.level.rooms), seed=code)
    after = ["".join(world.tile_at(x, y) for x in range(world.width)) for y in range(world.height)]
    assert before == after, "building meshes never changes the grid"
    walkable = sum(1 for y in range(world.height) for x in range(world.width) if world.tile_at(x, y) not in "# ")
    assert built.stats["quads_ceiling"] == walkable, "a ceiling over every walkable tile"
    assert built.stats["wall_faces"] > 20 and built.stats["quads_trims"] > built.stats["wall_faces"]
    assert built.stats["quads_services"] > 0, "pipes, trays and vents"
    assert built.stats["doors"] == len(world.find("D"))
    assert built.stats["lights"] >= len(state.sim.level.rooms)
    assert architecture.CEILING > 1.5, "walls taller than the characters"


def test_characters_are_shorter_than_the_ceiling_and_doors(app):
    to_field(app)
    lo, hi = app.view.player.root.getTightBounds()
    height = hi.z - lo.z
    assert 0.9 < height < architecture.DOOR_HEIGHT < architecture.CEILING


def test_door_leaves_open_when_the_player_walks_through(app):
    state = to_field(app)
    sim = state.sim
    world = sim.world
    door_tile = min(world.find("D"), key=lambda t: math.hypot(t[0] - sim.player.x, t[1] - sim.player.y))
    sim.player.x, sim.player.y = door_tile[0] + 0.5, door_tile[1] + 0.5
    frames(app, 45)
    k = next(i for i, (_h, dx, dy, _a) in enumerate(app.view.slide_doors) if (int(dx), int(dy)) == door_tile)
    assert app.view.slide_doors[k][3] > 0.5, "the door is (opening) open around the player"
    door = app.view.arch.doors[door_tile]
    (left, _s1), (right, _s2) = door["leaves"]
    a, b = left.getPos(), right.getPos()
    spread = abs((a.x - b.x) if door["along_x"] else (a.y - b.y))
    assert spread > 0.4, "the two leaves slid apart into the walls"


# ----- camera -------------------------------------------------------------------------------------------------------
def test_third_person_camera_is_behind_the_shoulder_and_never_in_a_wall(app):
    state = to_field(app)
    sim = state.sim
    world = sim.world
    for yaw in (0, 45, 90, 135, 180, 225, 270, 315):
        for tile in [(x, y) for y in range(world.height) for x in range(world.width) if world.walkable(x, y)][::17]:
            sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
            app.view.cam_yaw = yaw
            app.view._cam_pos = None
            app.view._camera(sim.player.x, sim.player.y, 1 / 30)
            pos = app.camera.getPos()
            gx, gy = int(math.floor(pos.x)), int(math.floor(-pos.y))
            assert world.walkable(gx, gy), (yaw, tile, (gx, gy))
            assert pos.z < architecture.CEILING


def test_camera_toggle_overhead_and_back(app):
    to_field(app)
    view = app.view
    assert view.camera_mode == THIRD_PERSON and not view.arch.ceiling.isHidden()
    app._camera_mode_key()
    assert view.camera_mode == OVERHEAD and view.arch.ceiling.isHidden()
    app._camera_mode_key()
    assert view.camera_mode == FIRST_PERSON and not view.arch.ceiling.isHidden()
    frames(app, 2)
    assert view.player.root.isHidden(), "first person: the body is not drawn"
    app._camera_mode_key()
    assert view.camera_mode == THIRD_PERSON and not view.player.root.isHidden()


def test_wheel_zoom_goes_from_first_person_to_eagle_eye_and_back(app):
    to_field(app)
    view = app.view
    for _ in range(30):
        app._zoom(0.85)
    assert view.camera_mode == FIRST_PERSON
    app._zoom(1.18)
    assert view.camera_mode == THIRD_PERSON
    for _ in range(40):
        app._zoom(1.18)
    assert view.camera_mode == OVERHEAD
    for _ in range(40):
        app._zoom(0.85)
    assert view.camera_mode in (THIRD_PERSON, FIRST_PERSON)
    view.set_camera_mode(THIRD_PERSON)
    view.tp_dist = 2.6


def test_brightness_levels_change_fog_and_fill_light(app):
    to_field(app)
    view = app.view
    view.set_brightness(0)
    dark = (view.fog.getExpDensity(), view.amb_np.node().getColor()[0])
    view.set_brightness(4)
    bright = (view.fog.getExpDensity(), view.amb_np.node().getColor()[0])
    assert bright[0] < dark[0] and bright[1] > dark[1]
    view.set_brightness(2)


def test_mouse_look_turns_the_view_and_keeps_movement_relative(app):
    to_field(app)
    view = app.view
    view.cam_yaw, view.tp_pitch = 0.0, 16.0
    view.look(90.0, 500.0)
    assert view.cam_yaw == pytest.approx(90.0) and view.tp_pitch == 48.0, "pitch is clamped"
    gx, gy = view.screen_to_grid(0.0, -1.0)  # W: forward is now east
    assert gx == pytest.approx(1.0) and gy == pytest.approx(0.0, abs=1e-9)
    view.look(-90.0, -500.0)
    assert view.tp_pitch == -18.0
    view.tp_pitch = 16.0


def test_mouse_look_is_off_in_menus_puzzles_and_pause(app):
    state = to_field(app)
    assert app._look_allowed(state)
    state.sim.pause()
    assert not app._look_allowed(state)
    state.sim.resume()
    app.held.add("lalt")
    assert not app._look_allowed(state), "Alt frees the cursor"
    app.held.discard("lalt")


def test_autoplay_keys_are_grid_directions_whatever_the_camera(app):
    to_field(app)
    app.view.cam_yaw = 135.0
    app.held = {"d"}
    assert app.move_vector() != pytest.approx((1.0, 0.0))
    app.autoplay = type("Fake", (), {"paused": False, "step": lambda self, dt: None, "finished": False})()
    try:
        assert app.move_vector() == (1.0, 0.0)
    finally:
        app.autoplay = None
        app.held = set()


# ----- lights, flashlight, atmosphere -------------------------------------------------------------------------------
def test_only_the_nearest_lights_are_on_and_they_follow_the_player(app):
    state = to_field(app)
    frames(app, 3)
    view = app.view
    assert len(view.light_pool) > ACTIVE_LIGHTS and len(view.active_lights) == ACTIVE_LIGHTS
    first = list(view.active_lights)
    far = max(view.light_pool, key=lambda item: item[1][0])[1]
    state.sim.player.x, state.sim.player.y = far[0], -far[1]
    frames(app, 3)
    assert view.active_lights != first


def test_flashlight_toggles(app):
    to_field(app)
    view = app.view
    assert view.flashlight is not None and not view.flashlight_on, "off at the start"
    app._flashlight_key()
    assert view.flashlight_on and app.scene.hasLight(view.flashlight)
    app._flashlight_key()
    assert not view.flashlight_on and not app.scene.hasLight(view.flashlight)


def test_fallback_without_shaders_is_reported(app):
    if app.pipeline.active:
        assert "simplepbr" in app.pipeline.reason
    else:
        assert app.pipeline.reason  # the software renderer: fixed-function lighting, and the reason is shown
    app.toggle_settings()
    assert hasattr(app, "camera_button") and hasattr(app, "scare_button")
    app.toggle_settings()


# ----- horror effects -----------------------------------------------------------------------------------------------
def test_warning_banner_and_heartbeat_when_hunted(app):
    state = to_field(app)
    app._warning_cooldown = 0.0
    app._last_enemy_states = {}
    frames(app, 2)
    enemy = state.sim.enemies[0]
    shown = app.warning.shown_count
    enemy.state = EnemyState.CHASE
    enemy.x, enemy.y = state.sim.player.x + 1.5, state.sim.player.y
    app._last_enemy_states[enemy.enemy_id] = "PATROL"
    app._field_sounds(state, {"enemy_states": {enemy.enemy_id: "CHASE"}}, 1 / 30)
    assert app.warning.shown_count == shown + 1 and app.warning.visible
    app._update_horror_fx(state, 0.2)
    assert app.vignette.level > 0
    for _ in range(60):
        app.warning.update(1 / 30)
    assert not app.warning.visible


def test_scare_effects_can_be_switched_off(app):
    state = to_field(app)
    app.view.scare_effects = False
    app._warning_cooldown = 0.0
    enemy = state.sim.enemies[0]
    shown = app.warning.shown_count
    app._last_enemy_states[enemy.enemy_id] = "PATROL"
    app._field_sounds(state, {"enemy_states": {enemy.enemy_id: "CHASE"}}, 1 / 30)
    assert app.warning.shown_count == shown
    app.view.scare_effects = True


def test_apparitions_are_harmless_far_and_never_in_rooms(app):
    state = to_field(app, "1.2")
    ap = app.view.apparitions
    sim = state.sim
    corridor = app.view.arch.corridor_tiles
    ap.cooldown = 0.0
    shown = False
    for tile in sorted(corridor):  # stand somewhere a figure can appear ahead
        sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
        for facing in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
            sim.player.facing = facing
            ap.cooldown = 0.0
            ap.update(sim, 0.01)
            if ap.visible:
                shown = True
                break
        if shown:
            break
    assert shown, "a figure can appear"
    spot = ap.tile
    assert spot in corridor
    d = math.hypot(spot[0] + 0.5 - sim.player.x, spot[1] + 0.5 - sim.player.y)
    assert 5.0 <= d <= 9.0
    before = [(e.enemy_id, e.x, e.y) for e in sim.enemies]
    sim.player.x, sim.player.y = spot[0] + 0.5, spot[1] + 0.5  # walk up to it: it fades away
    for _ in range(40):
        ap.update(sim, 0.05)
    assert not ap.visible
    assert [(e.enemy_id, e.x, e.y) for e in sim.enemies] == before


def test_caught_screen_shows_hands_on_glass(app):
    state = to_field(app)
    state.sim.catch_player("test")
    app._screen_key = None
    app.refresh()
    assert any(getattr(n, "getTexture", lambda: None)() is not None and
               n.getTexture().getName() == "hands-on-glass" for n in getattr(app, "_frames", []))


# ----- cinematics ---------------------------------------------------------------------------------------------------
def test_opening_plays_and_can_be_skipped_without_changing_the_state(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.refresh()
    before = app.manager.current
    app.play_cinematic("opening")
    assert app._mode == "cinematic" and app.cinematic is not None
    for _ in range(30):
        app.update_frame(0.1)
    assert app.manager.current is before
    app.escape()
    assert app.cinematic is None and app._mode == "menu"


def test_ending_destroys_the_city_then_returns_to_the_menu(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.play_cinematic("ending")
    cine = app.cinematic
    for _ in range(int(14 / 0.1)):
        app.update_frame(0.1)
    assert cine.collapsed > 20 and cine.explosions > 2, "buildings fell and exploded"
    for _ in range(100):
        app.update_frame(0.1)
    assert app.cinematic is None and isinstance(app.manager.current, HeadquartersState)


def test_the_ending_plays_once_after_the_end_of_the_story(app):
    app.cinematics_enabled = True
    app.cinematics_played = []
    try:
        app.manager.story_finished = True
        app.manager.switch(HeadquartersState(app.manager, PATHS))
        app.manager.apply_pending()
        app._mode = ""
        app.refresh()
        assert app.cinematics_played == ["ending"] and app.cinematic is not None
        app.skip_cinematic()
        app.refresh()
        assert app.cinematics_played == ["ending"], "only once"
    finally:
        app.cinematics_enabled = False
        app.manager.story_finished = False


def test_ryan_route_uses_ryan_in_third_person(app):
    to_field(app, "1.1", "ryan")
    assert app.view.player_is_model
    assert app.view.camera_mode == THIRD_PERSON


def test_big_meshes_use_32_bit_indices():
    mesh = architecture.Mesh("big")
    for k in range(17000):  # 68 000 vertices
        mesh.quad((k, 0, 0), (k + 1, 0, 0), (k + 1, 1, 0), (k, 1, 0), (0, 0, 1), (1, 1, 1, 1))
    geom = mesh.node().node().getGeom(0)
    prim = geom.getPrimitive(0)
    assert prim.getMaxVertex() == 68000 - 1


def test_wall_faces_point_into_the_walkable_tile():
    """Every wall quad is counter-clockwise seen from the walkable side (so back-face culling keeps it)."""
    from types import SimpleNamespace
    rows = ["#####", "#...#", "#####"]
    world = SimpleNamespace(width=5, height=3, tile_at=lambda x, y: rows[y][x],
                            in_bounds=lambda x, y: 0 <= x < 5 and 0 <= y < 3, find=lambda ch: [])
    built = architecture.build(world, ())
    walls = built.root.find("**/arch-walls").node().getGeom(0)
    from panda3d.core import GeomVertexReader
    reader_v = GeomVertexReader(walls.getVertexData(), "vertex")
    reader_n = GeomVertexReader(walls.getVertexData(), "normal")
    prim = walls.getPrimitive(0)
    for t in range(prim.getNumPrimitives()):
        idx = [prim.getVertex(prim.getPrimitiveStart(t) + k) for k in range(3)]
        pts = []
        for i in idx:
            reader_v.setRow(i)
            pts.append(reader_v.getData3())
        reader_n.setRow(idx[0])
        n = reader_n.getData3()
        face = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        assert face.dot(n) > 0, "wall triangle wound against its normal (it would be culled from inside)"
