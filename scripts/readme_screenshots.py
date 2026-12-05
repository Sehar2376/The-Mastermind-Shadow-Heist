"""Capture the README screenshots from the running game (offscreen, real OpenGL with the shader pipeline).

    MASTERMIND_RENDERER=gl python scripts/readme_screenshots.py docs/screenshots [group]

Groups: menus, story_emma, story_ryan, field, survival, endings, cinematics, text (default: all). Every picture is a
frame the game itself rendered (no mock-ups). The real save/ and profile files are never used (in-memory only).
On a machine without a GPU, Mesa's llvmpipe renders the same shaders on the CPU (slow, but identical output).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("MASTERMIND_RENDERER", "gl")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths, HeadquartersState, InstructionsState, WelcomeState  # noqa: E402
from core.story_states import begin_level, continue_story, play_scenes  # noqa: E402
from persistence.campaign_save import CampaignSave, SavedProgress  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from story.session import CampaignSession  # noqa: E402
from world.enemy import EnemyState  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots")
GROUP = sys.argv[2] if len(sys.argv) > 2 else "all"
OUT.mkdir(parents=True, exist_ok=True)
_app = None


def new_app(lead: str = "emma", progress: int = 3):
    """A window with an in-memory profile and save (`progress` levels of `lead` finished)."""
    global _app
    from ui.panda_app import make_app
    prof = PlayerProfile()
    save = CampaignSave()
    codes = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]
    for c in codes[:progress]:
        prof.mark_completed(lead, c)
    if progress:
        save.write(SavedProgress(lead, codes[progress], tuple((c, 85, "A", 4.0, 0) for c in codes[:progress])))
    from story.collection import reveals_from_progress
    manager = new_state_manager(profile=prof, campaign=load_campaign(), puzzles_required=True, campaign_save=save)
    prof.reveal(reveals_from_progress(manager.campaign, set(codes[:progress])))
    manager.paths = PATHS
    if _app is None:
        _app = make_app(manager, headless=True, size=(1280, 720), cinematics=False)
        _app.audio._settings_file = None
    else:
        _app.manager = manager
        _app.ui._manager = manager
    return _app


def shot(app, name: str, frames: int = 20, dt: float = 1 / 30) -> None:
    for _ in range(frames):
        app.update_frame(dt)
    if frames == 0:  # a frozen moment: no fade-in from black left over
        app._fade = 0.0
        app.fader["frameColor"] = (0, 0, 0, 0)
    app.pipeline.update()
    app.graphicsEngine.renderFrame()
    app.graphicsEngine.renderFrame()
    path = OUT / f"{name}.png"
    app.win.saveScreenshot(str(path))
    try:  # store as JPEG (smaller ZIP); keep PNG if Pillow is missing
        from PIL import Image
        Image.open(path).convert("RGB").save(OUT / f"{name}.jpg", quality=88)
        path.unlink()
    except ImportError:
        pass
    print("saved", name, type(app.manager.current).__name__)


def goto(app, state) -> None:
    app.manager.switch(state)
    app.manager.apply_pending()
    app._screen_key = None
    app._mode = ""
    app.refresh()


def field(app, code: str, lead: str = "emma", real: bool = False):
    manager = app.manager
    if real:
        manager.session = CampaignSession.starting_at(manager.campaign, lead, code) if code != "1.1" else \
            CampaignSession(manager.campaign, lead)
        manager.session.test_mode = False
        begin_level(manager, PATHS)
    else:
        begin_field_level(manager, PATHS, lead, code)
    manager.apply_pending()
    for _ in range(600):
        if isinstance(manager.current, FieldState):
            break
        if type(manager.current).__name__ == "MissionBriefingState":
            app._explore()
        else:
            app.submit("")
        manager.apply_pending()
    app.refresh()
    app.disc_frame.hide()
    return manager.current


def place(app, state, x: float, y: float, yaw: float, pitch: float = 16.0) -> None:
    state.sim.player.x, state.sim.player.y = x + 0.5, y + 0.5
    app.view.cam_yaw, app.view.tp_pitch = yaw, pitch
    app.view._cam_pos = None
    app.refresh(light=True, dt=0.0)


def menus() -> None:
    app = new_app("emma", 3)
    goto(app, WelcomeState(app.manager, PATHS))
    shot(app, "02_intro_title", 60)
    goto(app, HeadquartersState(app.manager, PATHS))
    shot(app, "03_main_menu", 40)
    app.toggle_settings()
    shot(app, "09_settings", 5)
    app.toggle_settings()
    goto(app, InstructionsState(app.manager, PATHS) if "paths" in InstructionsState.__init__.__code__.co_varnames
         else InstructionsState(app.manager))
    shot(app, "10_how_to_play", 10)
    from core.extra_states import ChapterSelectState, CharacterCollectionState
    goto(app, ChapterSelectState(app.manager, PATHS, "emma"))
    shot(app, "05_chapters_emma", 20)
    goto(app, CharacterCollectionState(app.manager))
    app._select_character(0)
    shot(app, "07_characters_emma", 25)
    app._select_character(4)
    shot(app, "08_characters_locked", 25)
    app2 = new_app("ryan", 4)
    goto(app2, ChapterSelectState(app2.manager, PATHS, "ryan"))
    shot(app2, "06_chapters_ryan", 20)
    goto(app2, CharacterCollectionState(app2.manager))
    app2._select_character(1)
    shot(app2, "07b_characters_ryan", 25)


def story(lead: str) -> None:
    app = new_app(lead, 0)
    manager = app.manager
    campaign = manager.campaign
    manager.session = CampaignSession(campaign, lead)
    manager.session.test_mode = False
    first = campaign.missions[0]
    scenes = tuple(campaign.opening_scenes) + tuple(first.intro_scenes) + tuple(first.levels[0].intro_scenes)
    play_scenes(manager, scenes, lambda: None)
    manager.apply_pending()
    app._mode = ""
    app.refresh()
    took_dialogue = took_card = False
    for _ in range(600):
        if type(manager.current).__name__ != "CutsceneState" or (took_dialogue and (took_card or lead != "emma")):
            break
        state = manager.current
        line = state.lines[app._dlg_index] if state.lines and app._dlg_index < len(state.lines) else None
        who = getattr(line, "who", "") or ""
        if not took_dialogue and app._mode == "dialogue" and who and who.split(" ")[0].lower() == lead:
            shot(app, f"11_dialogue_{lead}", 15)
            took_dialogue = True
        if lead == "emma" and app._char_card is not None and not took_card:
            shot(app, "13_new_character_card", 8)
            took_card = True
        app.next_line()
        manager.apply_pending()
        app.refresh()


def field_shots() -> None:
    app = new_app("emma", 0)
    st = field(app, "1.1", "emma", real=True)
    sim = st.sim
    place(app, st, 10, 3, 90)
    shot(app, "14_gameplay_emma_corridor", 25)
    place(app, st, 15, 4, 20)
    shot(app, "15_gameplay_emma_room", 25)
    app._toggle_map()
    shot(app, "16_full_map", 5)
    app._toggle_map()
    # a puzzle: stand on the terminal and press E
    tile, room = sim.level.terminals[0]
    place(app, st, tile[0], tile[1], 0)
    app._use_key()
    app.manager.apply_pending()
    app.refresh()
    shot(app, "17_puzzle", 15)
    app.escape()
    app.manager.apply_pending()
    app.refresh()
    st = app.manager.current
    if isinstance(st, FieldState):
        st.sim.pause()
        app.refresh()
        shot(app, "19_pause_menu", 5)
        app.back_to_main_menu_clicked()
        shot(app, "20_save_confirm", 5)
        app.close_popup()
        st.sim.resume()
    app.view.set_camera_mode("overhead")
    place(app, st, 16, 3, 0)
    shot(app, "28_overhead_view", 20)
    app.view.set_camera_mode("first")
    place(app, st, 16, 4, 20)
    shot(app, "28b_first_person_view", 10)
    app.view.set_camera_mode("third")
    # Ryan's route
    app2 = new_app("ryan", 0)
    st2 = field(app2, "1.1", "ryan", real=True)
    place(app2, st2, 27, 4, 300)
    shot(app2, "14b_gameplay_ryan", 25)


def survival() -> None:
    app = new_app("emma", 3)
    st = field(app, "1.2", "emma")
    sim = st.sim
    enemy = sim.enemies[0]
    # a zombie encounter with the WARNING banner
    import math as _m
    etile = (int(enemy.x), int(enemy.y))
    def room_behind(t):  # how far the camera can go back behind a player standing at t, facing the infected
        dx, dy = enemy.x - (t[0] + 0.5), (t[1] + 0.5) - enemy.y
        n = max(1e-6, _m.hypot(dx, dy))
        pivot = (t[0] + 0.5, -(t[1] + 0.5), 1.02)
        return app.view._free_distance(pivot, [pivot[0] - dx / n * 2.6, pivot[1] - dy / n * 2.6, 1.5])
    options = [(x, y) for y in range(etile[1] - 6, etile[1] + 7) for x in range(etile[0] - 6, etile[0] + 7)
               if sim.world.in_bounds(x, y) and sim.world.walkable(x, y) and sim.world.line_of_sight((x, y), etile)
               and 3.0 <= _m.hypot(x - etile[0], y - etile[1]) <= 5.5]
    stand = max(options, key=room_behind)
    sim.player.x, sim.player.y = stand[0] + 0.5, stand[1] + 0.5
    app.view.cam_yaw = _m.degrees(_m.atan2(enemy.x - sim.player.x, -(enemy.y - sim.player.y))) % 360
    app.view._cam_pos = None
    st.visited.add(sim.room_at(etile) or "")
    enemy.state = EnemyState.CHASE
    app._warning_cooldown = 0
    app._last_enemy_states = {enemy.enemy_id: "PATROL"}
    app._field_sounds(st, {"enemy_states": {enemy.enemy_id: "CHASE"}}, 0.0)
    for _ in range(6):
        app.refresh(light=True, dt=0.0)
        app.warning.update(1 / 30)
        app._update_horror_fx(st, 1 / 30)
    shot(app, "22_zombie_encounter_warning", 0)
    # the early warning before it has seen you: chevron, line, floor ring, zombie symbol on the minimap
    app.warning.time = 0
    app.warning.root.hide()
    enemy.state = EnemyState.PATROL
    for _ in range(6):
        app.refresh(light=True, dt=0.0)
        app._update_horror_fx(st, 1 / 30)
    app.vignette.update(10.0, 0.0, False, enabled=False)
    shot(app, "33_zombie_early_warning", 0)
    # the assistant pointing to a found hiding spot
    app.warning.time = 0
    app.warning.root.hide()
    spot = next(iter(sim.hiding_spots))
    sim.discovered_spots = [spot]
    sim.player.x, sim.player.y = spot[0] + 3.5, spot[1] + 0.5
    if not sim.world.walkable(int(sim.player.x), int(sim.player.y)):
        sim.player.x, sim.player.y = spot[0] + 0.5, spot[1] + 2.5
    enemy.x, enemy.y = sim.player.x + 3, sim.player.y
    enemy.state = EnemyState.CHASE
    app.view.cam_yaw = 270
    app.view._cam_pos = None
    for _ in range(4):
        app.refresh(light=True, dt=0.0)
    app._survival_hud(st)
    shot(app, "23_survival_assistant", 0)
    # the hiding locker seen from two tiles away (found: green floor mark)
    enemy.state = EnemyState.PATROL
    enemy.x, enemy.y = spot[0] + 9.5, spot[1] + 0.5
    import math as _m
    stand = min(((x, y) for y in range(spot[1] - 3, spot[1] + 4) for x in range(spot[0] - 3, spot[0] + 4)
                 if sim.world.in_bounds(x, y) and sim.world.walkable(x, y) and sim.room_at((x, y)) == sim.room_at(spot)
                 and 1.8 <= _m.hypot(x - spot[0], y - spot[1]) <= 2.9),
                key=lambda t: abs(_m.hypot(t[0] - spot[0], t[1] - spot[1]) - 2.4))
    sim.player.x, sim.player.y = stand[0] + 0.5, stand[1] + 0.5
    app.view.cam_yaw = _m.degrees(_m.atan2(spot[0] - stand[0], -(spot[1] - stand[1]))) % 360
    app.view.tp_pitch = 22
    app.view._cam_pos = None
    for _ in range(4):
        app.refresh(light=True, dt=0.0)
    shot(app, "21_hiding_spot", 0)
    # bleeding HUD
    sim.bleeding, sim.blood, sim.wounds = True, 58.0, 1
    app.view.cam_yaw = (app.view.cam_yaw + 180) % 360
    app._last_enemy_states = {}
    for _ in range(10):
        app.refresh(light=True, dt=0.0)
        app._update_horror_fx(st, 1 / 30)
    app._survival_hud(st)
    shot(app, "24_bleeding_hud", 0)
    # game over: caught, and bled out
    sim.catch_player(enemy.enemy_id)
    app._screen_key = None
    app.refresh()
    shot(app, "26_game_over_caught", 5)
    st = field(app, "1.2", "emma")
    st.sim.bleeding, st.sim.blood = True, 0.05
    app.update_frame(0.2)
    app._screen_key = None
    app.refresh()
    shot(app, "27_game_over_bled_out", 5)


def endings() -> None:
    """A mission result card (level / mission completion) and the cleared level."""
    app = new_app("emma", 2)
    manager = app.manager
    manager.session = CampaignSession.starting_at(manager.campaign, "emma", "1.3")
    manager.session.test_mode = False
    st = field(app, "1.3", "emma", real=True)
    continue_story(manager, PATHS, 92, "Mastermind", 6.5, 0, lambda: None)
    manager.apply_pending()
    app._mode = ""
    app.refresh()
    for _ in range(200):
        state = manager.current
        if type(state).__name__ != "CutsceneState":
            break
        title = (getattr(state, "title", "") or "").upper()
        if "COMPLETE" in title or "RESULT" in title or "MISSION 1" in title:
            shot(app, "25_level_complete", 15)
            break
        app.next_line()
        manager.apply_pending()
        app.refresh()


def cinematics() -> None:
    app = new_app("emma", 3)
    goto(app, HeadquartersState(app.manager, PATHS))
    for kind, times in (("opening", (3.0, 10.5)), ("ending", (8.0, 12.2, 15.5))):
        app.play_cinematic(kind)
        t, k = 0.0, 0
        while app.cinematic is not None and k < len(times):
            app.update_frame(1 / 15)
            t += 1 / 15
            if t >= times[k]:
                shot(app, f"{'01' if kind == 'opening' else '29'}_{kind}_cinematic_{k + 1}", 0)
                k += 1
        app.skip_cinematic()
    # a figure in the fog (scare effect), forced for the picture
    st = field(app, "1.2", "emma")
    ap = app.view.apparitions
    sim = st.sim
    for tile in sorted(app.view.arch.corridor_tiles):
        sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
        for facing, yaw in (((1.0, 0.0), 90), ((-1.0, 0.0), 270), ((0.0, 1.0), 180), ((0.0, -1.0), 0)):
            sim.player.facing = facing
            ap.cooldown = 0
            ap.update(sim, 0.01)
            if ap.visible:
                app.view.cam_yaw = yaw
                break
        if ap.visible:
            break
    for _ in range(20):
        ap.update(sim, 0.05)
    app.view.set_camera_mode("first")  # seen through the character's eyes
    app.view.tp_pitch = 12.0
    app.view._cam_pos = None
    for _ in range(4):
        app.refresh(light=True, dt=0.0)
    shot(app, "31_figure_in_the_fog", 0)


def text_mode() -> None:
    """The classic text game: its real screen output, drawn into an image (monospace)."""
    from PIL import Image, ImageDraw, ImageFont
    from ui.text_ui import TextUI, render_state
    out: list[str] = []
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign())
    manager.paths = PATHS
    manager.switch(HeadquartersState(manager, PATHS))
    manager.apply_pending()
    TextUI(manager, output_fn=out.append)
    text = render_state(manager.current)
    font_path = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    mono = next((p for p in font_path.rglob("*.ttf") if "Anonymous" in p.name and "Bold" not in p.name), None)
    font = ImageFont.truetype(str(mono), 18) if mono else ImageFont.load_default()
    lines = text.splitlines()
    img = Image.new("RGB", (1280, max(720, 26 * len(lines) + 60)), (12, 10, 10))
    draw = ImageDraw.Draw(img)
    for k, line in enumerate(lines):
        draw.text((30, 30 + k * 26), line, fill=(230, 220, 215), font=font)
    img.save(OUT / "32_text_mode.jpg", quality=90)
    print("saved 32_text_mode")


GROUPS = {"menus": menus, "story_emma": lambda: story("emma"), "story_ryan": lambda: story("ryan"),
          "field": field_shots, "survival": survival, "endings": endings, "cinematics": cinematics, "text": text_mode}

if __name__ == "__main__":
    for name, fn in GROUPS.items():
        if GROUP in ("all", name):
            fn()
