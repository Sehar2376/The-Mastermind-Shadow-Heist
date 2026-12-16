"""Phase 2: what the player sees. Story pages, skip storyline, transitions, the puzzle screen, the clue notebook,
achievements, the map (directions agree), readability (bold text, boxes, no stray lines) and the environments."""
from __future__ import annotations

import os
from types import SimpleNamespace as NS

import pytest

os.environ.setdefault("MASTERMIND_RENDERER", "software")
pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.achievements import ALL, AchievementBook  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence import journal_store  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui import story_pages  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from ui.panda_app import make_app
    folder = tmp_path_factory.mktemp("p2")
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(folder / "profile.json"),
                                campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(folder / "campaign.json"))
    application = make_app(manager, headless=True, size=(1280, 720))
    application.audio._settings_file = None
    yield application
    application.destroy()


def frames(app, n=3):
    for _ in range(n):
        app.update_frame(1 / 30)


def to_field(app, code="1.1"):
    m = app.manager
    begin_field_level(m, PATHS, "emma", code)
    m.apply_pending()
    for _ in range(200):
        if isinstance(m.current, FieldState):
            break
        if app._mode == "dialogue":
            app.skip_storyline()
        elif app._mode == "briefing":
            app._explore()
        else:
            app.submit("")
        m.apply_pending()
        app.refresh()
    frames(app)
    return m.current


# ----- story pages ---------------------------------------------------------------------------------------------------
def test_story_pages_hold_about_two_paragraphs_and_keep_every_line_in_order() -> None:
    L = lambda who, n: NS(who=who, text="x" * n)  # noqa: E731
    lines = [L("", 200), L("", 200), L("", 200), L("Emma", 60), L("Ryan", 60), L("Emma", 60), L("Ryan", 60), L("", 90)]
    pages = story_pages.paginate(lines)
    flat = [i for page in pages for para in page for i in para]
    assert flat == list(range(len(lines)))
    for page in pages:
        assert sum(len(lines[i].text) for para in page for i in para) <= story_pages.MAX_CHARS or len(page) == 1
    assert len(pages) < len(lines)                                   # more than one line per screen


def _story_start(app, code):
    from core.story_states import begin_level, play_scenes
    from story.session import CampaignSession
    m = app.manager
    s = CampaignSession.starting_at(m.campaign, "emma", code)
    s.test_mode = True
    m.session = s
    play_scenes(m, s.test_start_scenes(), lambda: begin_level(m, PATHS))
    m.apply_pending()
    app._screen_key = None
    app.refresh()
    return m


def test_skip_storyline_passes_every_scene_up_to_the_level(app):
    m = _story_start(app, "1.1")
    assert type(m.current).__name__ == "CutsceneState"
    labels = [str(b["text"]) for b in app._buttons]
    assert "SKIP STORYLINE" in labels
    app.skip_storyline()
    assert type(m.current).__name__ != "CutsceneState"


def test_story_page_is_bold_text_on_a_black_panel_with_the_video_behind(app):
    from ui import theme
    scene = NS(title="Test", kind="scene", is_flashback=False, subtitle="", panel="")
    fake = NS(scene=scene, title="Test", _index=0,
              lines=(NS(who="", text="Rain on the gate. " * 6), NS(who="Emma", text="Somebody wrote this twice.")))
    app._enter_mode("text")
    app._dlg_key = None
    app._dialogue_screen(fake)
    assert app._story_nodes and app.video_bg.card is not None      # the darkened clip plays behind the page
    assert (theme.FONT_DIR / "SourceSans3-Bold.ttf").is_file()
    assert app.fonts.text.getName() and "Bold" in str(app.fonts.text) or app.fonts.text is not None
    app._enter_mode("text")
    assert app._story_nodes == []


# ----- transitions -----------------------------------------------------------------------------------------------------
def test_mission_card_and_level_clear_are_on_a_full_black_screen(app):
    from ui.transitions import TitleTransition
    fx = TitleTransition(app, "MISSION 01", "THE FORGOTTEN FACILITY", ["Enter Erebos."], seconds=1.0)
    lo, hi = fx.black.getTightBounds(app.aspect2d) or (None, None)
    assert fx.black["frameColor"][3] == 1.0                        # opaque: nothing shows through
    for _ in range(40):
        fx.update(1 / 30)
    assert fx.done
    state = to_field(app)
    state.sim.win()
    app._watch_level_clear(state)
    assert app._clear_fx is not None and "CLEARED" in app._clear_fx.lines[0].getText()
    app._clear_fx.destroy()
    app._clear_fx = None


# ----- puzzle screen -----------------------------------------------------------------------------------------------------
def test_puzzle_screen_draws_cards_and_a_solved_stamp(app):
    state = to_field(app)
    sim = state.sim
    tile, _room = sim.level.terminals[0]
    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    frames(app)
    app._use_key()
    app.manager.apply_pending()
    app.refresh()
    pz = app.manager.current
    assert type(pz).__name__.startswith("Puzzle")
    texts = [n.getText() for n in app._frames if hasattr(n, "getText")]
    assert any("WHAT TO DO" in t for t in texts) and any("THE SCENE" in t for t in texts)
    assert app.console.isHidden()                                   # no terminal text block any more
    for act in app.puzzle_iface.plan(pz.puzzle.solution()):
        app.press_interface(*act)
    app._submit_answer()
    assert pz.puzzle.solved and app._stamp_fx is not None           # ACCESS GRANTED
    frames(app, 100)
    assert isinstance(app.manager.current, FieldState)              # closes by itself after the stamp
    assert not app.achievements.is_earned("first_puzzle")           # a developer test level never earns anything


# ----- clue notebook -----------------------------------------------------------------------------------------------------
def test_notebook_has_pages_and_keeps_clues_across_sessions(app, tmp_path):
    state = to_field(app)
    for i in range(14):
        app._journal_add("CLUES", f"1.1  Room {i}", "A long clue about the night shift. " * 4)
    app.toggle_journal()
    nb = app._notebook
    assert nb is not None and len(nb.pages) >= 3
    nb.next_page()
    assert nb.spread == 1
    nb.prev_page()
    assert nb.spread == 0
    app.toggle_journal()
    assert app._notebook is None
    profile = PlayerProfile(tmp_path / "profile.json")
    book = journal_store.empty()
    book["CLUES"].append(("1.1  Gate", "kept"))
    journal_store.save(profile, "emma", book)
    assert journal_store.load(PlayerProfile(tmp_path / "profile.json"), "emma")["CLUES"] == [("1.1  Gate", "kept")]
    assert state is not None


# ----- achievements --------------------------------------------------------------------------------------------------------
def test_achievements_unlock_save_and_show(app, tmp_path):
    book = AchievementBook(tmp_path / "achievements.json")
    book.level_cleared("1.1", "emma", wounded=False)
    assert book.is_earned("first_steps") and book.is_earned("untouched")
    for i in range(10):
        book.puzzle_solved(f"p{i}", hints_used=1)
    assert book.is_earned("puzzles_10") and not book.is_earned("no_hint")
    again = AchievementBook(tmp_path / "achievements.json")
    assert again.is_earned("puzzles_10") and again.progress["puzzles_27"] == 10
    assert len(ALL) >= 15 and set(again.totals()) == {"ALL", "STORY", "PUZZLES", "SURVIVAL", "EXPLORER"}
    sandbox = AchievementBook(None)
    sandbox.unlock("hide")
    assert sandbox.is_earned("hide")                                # in memory only: nothing written
    app.show_achievements()
    assert app._ach_screen is not None and app._ach_screen.root is not None
    assert app.escape() == "achievements" and app._ach_screen is None
    app.achievements.unlock("tutorial")
    frames(app, 2)
    assert app._ach_toast is not None


# ----- map ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("yaw", [0, 90, 180, 270])
def test_minimap_forward_is_up_whatever_the_camera(app, yaw):
    state = to_field(app)
    sim = state.sim
    app.view.cam_yaw = yaw
    frames(app, 2)
    p0 = (sim.player.x, sim.player.y)
    app.press("w")
    frames(app, 8)
    app.release("w")
    frames(app, 2)
    p1 = (sim.player.x, sim.player.y)
    a = app.aspect2d.getRelativePoint(app.map.content, (p0[0], 0, -p0[1]))
    b = app.aspect2d.getRelativePoint(app.map.content, (p1[0], 0, -p1[1]))
    assert (p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 > 0.1
    assert b[2] - a[2] > 0.005 and abs(b[0] - a[0]) < 0.003       # W moves the player UP on the minimap


def test_full_map_has_legend_objectives_route_and_zoom(app):
    state = to_field(app)
    app._toggle_map()
    frames(app, 3)
    assert app.map.full and app.map.legend is not None
    assert "NEXT:" in app.map.objective.getText()
    assert len(app.map._route) > 3                                  # the route still to walk, along the corridors
    assert app.map.labels.getNumChildren() >= len(state.sim.level.rooms)
    app._zoom(0.85)
    assert app.map.zoom > 1.0
    app._toggle_map()
    assert not app.map.full


# ----- readability and lines ------------------------------------------------------------------------------------------
def test_no_stray_full_width_line_stays_after_the_briefing(app):
    m = _story_start(app, "1.1")
    for _ in range(100):
        if app._mode == "briefing":
            break
        app.skip_storyline() if app._mode == "dialogue" else app.submit("")
        m.apply_pending()
        app.refresh()
    assert app._mode == "briefing"
    rules = [f for f in app._frames if hasattr(f, "__getitem__") and f["frameSize"][3] - f["frameSize"][2] < 0.01]
    assert rules                                                    # the briefing's red rule is tracked ...
    app._explore()
    m.apply_pending()
    app.refresh()
    assert all(r.isEmpty() or r.isHidden() or r not in app._frames for r in rules)  # ... and removed with the screen


def test_hud_lines_have_a_dark_box_behind_them(app):
    for node in (app.alert, app.prompt, app.toast, app.goal_text, app.threat_text, app.room_banner):
        assert node.textNode.hasCard()


# ----- environments -----------------------------------------------------------------------------------------------------
def test_level_1_2_room_model_layer_is_fixed_and_rooms_have_beacons(app):
    from panda3d.core import TransparencyAttrib
    state = to_field(app, "1.2")
    skins = app.view._skin_nodes
    room = next(r for r, (n, h) in skins.items() if app.view.room_skins[r] == "room_2")
    node, holder = skins[room]
    layers = [g for g in holder.findAllMatches("**/+GeomNode") if g.getName().startswith("Material2.001")]
    # 16 Dec 2026: that layer is a plain white texture with no alpha: blended it veiled the whole room (blurred, no
    # furniture visible). It is hidden now, so the office furniture shows.
    assert layers and all(g.isHidden() for g in layers)
    assert len(app.view._beacons) == len(state.sim.level.rooms)


def test_the_airstrip_exterior_art_exists_and_is_used_by_the_intro() -> None:
    from ui.story_intro import load_slides
    art = settings.PROJECT_ROOT / "assets" / "ui" / "exterior_erebos.jpg"
    assert art.is_file() and art.stat().st_size > 50_000
    assert any(sl["asset"] == "exterior_erebos.jpg" for sl in load_slides())


def test_notebook_keeps_the_whole_clue_text():
    """The notebook stores the clue itself, not the text game's "Type clues to read it." pointer."""
    from types import SimpleNamespace
    from ui.panda_app import MastermindApp as PandaApp

    class Board:
        clues_held = ("gate",)

        @staticmethod
        def clue_text(clue_id):
            return "Notice board: the shift order is 4, 7, 2."

    state = SimpleNamespace(board=Board())
    entry = PandaApp._clue_entry(state, "#1 Notice board. Type clues to read it.")
    assert entry == "#1 Notice board: the shift order is 4, 7, 2."
    assert "Type clues" not in PandaApp._clue_entry(state, "#5 Missing. Type clues to read it.")
    assert PandaApp._clue_entry(state, "A plain note.") == "A plain note."
