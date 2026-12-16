"""Zombie update in the Panda3D window (offscreen, software renderer): the C key and stealth display, silent breathing and
steps, the live minimap markers with fog of war, the four infected models, darker materials and the Screamer alert."""
import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.field_view import ZOMBIE_LOOKS, ZOMBIE_TINT  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 400))
    yield window
    window.destroy()


def to_field(app, code):
    manager = app.manager
    begin_field_level(manager, PATHS, "emma", code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    return manager.current


def frames(app, n):
    for _ in range(n):
        app.update_frame(1 / 30)


def test_c_key_starts_stealth_and_the_screen_shows_status_countdown_and_cooldown(app):
    state = to_field(app, "1.1")
    frames(app, 2)
    assert "STEALTH READY" in app.hud.getText()
    app.messenger.send("c")
    frames(app, 2)
    assert state.sim.stealth_active
    assert "STEALTH ON" in app.hud.getText() and "HOLDING BREATH" in app.alert.getText()
    state.sim._end_stealth("test")
    frames(app, 2)
    assert "STEALTH COOLDOWN: 60 s" in app.hud.getText() or "STEALTH COOLDOWN: 59 s" in app.hud.getText()
    app.messenger.send("c")
    frames(app, 1)
    assert not state.sim.stealth_active and "CATCH YOUR BREATH" in app.toast.getText()


def test_c_does_nothing_outside_the_level_or_while_typing(app):
    state = to_field(app, "1.1")
    state.sim.enemies.clear()
    tile, room = state.sim.level.terminals[0]
    state.board.missing_clues = lambda _r: ()
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    app.field_action(Action.INTERACT)
    app.refresh()
    assert type(app.manager.current).__name__ == "PuzzleState"
    app.messenger.send("c")
    assert not state.sim.stealth_active
    app.escape()


def test_holding_breath_silences_breathing_and_footsteps(app):
    state = to_field(app, "1.1")
    played = []
    real = app.audio.sfx
    app.audio.sfx = lambda name, *a, **k: played.append(name)
    try:
        app.press("d")
        frames(app, 30)
        app.release("d")
        assert "footstep" in played
        played.clear()
        app.messenger.send("c")
        app.press("a")
        frames(app, 30)
        app.release("a")
        assert state.sim.stealth_active and "footstep" not in played and "breathing" not in played
    finally:
        app.audio.sfx = real


def test_minimap_shows_live_infected_only_in_found_places(app):
    state = to_field(app, "3.1")
    sim = state.sim
    frames(app, 2)
    rects = dict(sim.level.rooms)

    def inside(enemy, room):
        x, y, w, h = rects[room]
        return x <= enemy.x < x + w and y <= enemy.y < y + h

    hidden = [e for e in sim.enemies if not any(inside(e, r) for r in state.visited)
              and (int(e.x), int(e.y)) not in app.map.seen]
    assert hidden, "every infected already in a found place: the fog test needs one that is not"
    assert {m[0] for m in app.map.enemy_markers}.isdisjoint({e.enemy_id for e in hidden})  # fog of war kept
    state.visited |= set(rects)  # (test) every room found: every infected appears, with its type
    frames(app, 2)
    marks = {m[0]: m for m in app.map.enemy_markers}
    assert {m[1] for m in marks.values()} == {"normal", "strong", "screamer"} and len(marks) == 3
    walker = sim.enemies[0]
    before = marks[walker.enemy_id][2:4]
    frames(app, 60)
    after = {m[0]: m for m in app.map.enemy_markers}[walker.enemy_id][2:4]
    assert before != after and after == (round(walker.x, 2), round(walker.y, 2))  # live position
    # into another room: the marker follows into that room
    for e in sim.enemies:  # (test) nobody notices the player, so the patrols keep walking
        e.sees = lambda _sim: False
        e.breathes_near = lambda _sim: False
    room_now = sim.room_at(walker.tile)
    for _ in range(600):
        frames(app, 5)
        if sim.room_at(walker.tile) not in (None, room_now):
            break
    assert sim.room_at(walker.tile) not in (None, room_now), "the patrol never reached another room"
    m = {m[0]: m for m in app.map.enemy_markers}[walker.enemy_id]
    assert sim.room_at((int(m[2]), int(m[3]))) == sim.room_at(walker.tile)


@pytest.mark.usefixtures("classic_senses")  # Phase 1: an infected that sees from afar
def test_a_chasing_infected_pulses_on_the_map(app):
    state = to_field(app, "1.1")
    state.visited |= {r for r, _ in state.sim.level.rooms}
    enemy = state.sim.enemies[0]
    fx, fy = enemy.facing
    state.sim.player.x, state.sim.player.y = enemy.x + fx * 2.0, enemy.y + fy * 2.0
    for _ in range(30):
        frames(app, 1)
        if enemy.state.name == "CHASE":
            break
    assert enemy.state.name in ("CHASE", "ATTACK")
    assert {m[0]: m for m in app.map.enemy_markers}[enemy.enemy_id][4] is True


@pytest.mark.parametrize("code,kinds", [("1.2", ["normal"]), ("2.2", ["normal", "fast"]),
                                        ("3.3", ["normal", "strong", "screamer"])])
def test_every_infected_type_loads_its_own_model_darkened_and_opaque(app, code, kinds):
    from panda3d.core import TransparencyAttrib
    state = to_field(app, code)
    view = app.view
    assert [view.enemy_kinds[e.enemy_id] for e in state.sim.enemies] == kinds
    for e in state.sim.enemies:
        body = view.enemies[e.enemy_id]
        assert e.enemy_id in view._enemy_real  # the supplied model loaded (not the placeholder box)
        assert tuple(round(v, 2) for v in body.model.getColorScale()) == ZOMBIE_TINT
        assert body.model.getTransparency() == TransparencyAttrib.MNone
        assert not view.missing_assets
    frames(app, 40)
    for e in state.sim.enemies:
        body = view.enemies[e.enemy_id]
        # 16 Dec 2026: the Screamer was a static mesh (it slid around as a statue); it is now rigged with the Normal
        # infected's skeleton and clips, so every type plays an animation clip
        assert body.current is not None


def test_darker_material_is_darker_but_never_black_under_two_lights(app):
    """Render the same infected with and without the red-grey tint, near the player's lamp and away from it."""
    import random
    from panda3d.core import ClockObject, PNMImage
    random.seed(7)  # demo update: the same lamp flicker every run (the level's lights pick random flicker seeds)
    clock = ClockObject.getGlobalClock()
    mode, frame_time = clock.getMode(), clock.getFrameTime()
    clock.setMode(ClockObject.MSlave)
    clock.setFrameTime(12.0)  # a moment when no lamp is in a flicker gap
    state = to_field(app, "1.1")
    enemy = state.sim.enemies[0]
    body = app.view.enemies[enemy.enemy_id]
    state.sim.pause()
    app.view.set_camera_mode("third")  # final 3D update: whatever an earlier test chose
    lamp_was_on = app.view.flashlight_on
    if not lamp_was_on:  # demo update: the flashlight (the player's own light) always reaches the measured infected
        app.view.toggle_flashlight()
    followers, app.view.followers = app.view.followers, []  # demo update: no companion in front of the infected
    for _cid, follower in followers:
        follower.root.hide()
    app.view.cam_yaw = 90.0  # Delivery B: the shoulder camera looks east, at the infected
    app.view._cam_pos = None
    for offset in (1.2, 3.0):  # lamp close / lamp far (camera update: 4.0 put the player against a wall, where
        # the camera now swings aside instead of sitting inside the body; 3.0 is still away from the lamp)
        state.sim.player.x, state.sim.player.y = enemy.x - offset, enemy.y
        app.view.update(state, 1 / 30, False, "walk")
        app.view.set_threat_marks(set())  # final 3D update: no warning ring in the measured area
        means = []
        for tinted in (False, True):
            body.model.setColorScale(*(ZOMBIE_TINT if tinted else (1, 1, 1, 1)))
            app.graphicsEngine.renderFrame()
            app.graphicsEngine.renderFrame()
            img = PNMImage()
            app.win.getScreenshot(img)
            lo, hi = body.root.getTightBounds()
            pts = []
            for corner in (lo, hi):
                p2 = app.cam.getRelativePoint(app.render, corner)
                p = __import__("panda3d.core", fromlist=["Point2"]).Point2()
                app.camLens.project(p2, p)
                pts.append(p)
            xs = sorted(int((p.x + 1) / 2 * img.getXSize()) for p in pts)
            ys = sorted(int((1 - p.y) / 2 * img.getYSize()) for p in pts)
            vals = [sum(img.getXel(x, y)) / 3 for x in range(max(0, xs[0]), min(img.getXSize(), xs[1] + 1))
                    for y in range(max(0, ys[0]), min(img.getYSize(), ys[1] + 1))]
            means.append(sum(vals) / max(1, len(vals)))
        plain, dark = means
        assert dark < plain and dark > 0.02
    body.model.setColorScale(*ZOMBIE_TINT)
    app.view.followers = followers
    if app.view.flashlight_on != lamp_was_on:
        app.view.toggle_flashlight()
    state.sim.resume()
    clock.setMode(mode)
    if mode == ClockObject.MSlave:
        clock.setFrameTime(frame_time)


@pytest.mark.usefixtures("classic_senses")  # Phase 1: an infected that sees from afar
def test_a_screamer_scream_is_shown_and_heard_in_the_window(app):
    state = to_field(app, "3.1")
    screamer = next(e for e in state.sim.enemies if e.kind == "screamer")
    for e in state.sim.enemies:
        if e is not screamer:
            e.sees = lambda _sim: False  # (test) only the Screamer may notice the player
    played = []
    real = app.audio.sfx
    app.audio.sfx = lambda name, *a, **k: played.append(name)
    try:
        screamer.facing = (-1.0, 0.0)
        state.sim.player.x, state.sim.player.y = screamer.x - 2.0, screamer.y
        frames(app, 6)
        assert getattr(app, "scream_count", 0) >= 1 and "SCREAMER" in app.toast.getText()
        assert "alarm" in played and "zombie_growl" in played
    finally:
        app.audio.sfx = real


def test_assets_of_the_four_types_are_the_supplied_ones():
    assert {k: v[0] for k, v in ZOMBIE_LOOKS.items()} == {"normal": "zombie_draft", "fast": "zombie_crawl",
                                                         "strong": "crawling_zombie", "screamer": "female_zombie_b"}
