"""Phase 2 fixes (8 Dec 2026): the Auto-Play story crash, and the other Phase 2 review items."""
from types import SimpleNamespace

import pytest

from ui.autoplay import AutoPlay


class _Voice:
    def __init__(self):
        self.playing = True

    def voice_playing(self):
        return self.playing


def _robot(app):
    robot = AutoPlay.__new__(AutoPlay)
    robot.app = app
    robot._dt = 1 / 30
    robot.pace = 1.0
    return robot


def test_auto_play_survives_the_scene_changing_while_a_line_is_read():
    """The reported crash: Auto-Play waited for the voice of line 16 of "If We Get Out"; meanwhile the story moved on to
    the one-line card A LITTLE EARLIER (a click on NEXT / Enter / SKIP), and line 16 was then looked up on the card:
    IndexError: tuple index out of range (ui/autoplay.py, _read_line)."""
    voice = _Voice()
    app = SimpleNamespace(audio=voice, _dlg_index=15, _voice_started=True)
    state = SimpleNamespace(lines=tuple(SimpleNamespace(text=f"line {i}") for i in range(16)))
    reader = _robot(app)._read_line(state)
    next(reader)
    next(reader)  # waiting for the voice
    state.lines = (SimpleNamespace(text="The corridor side of the pressure door."),)  # the card
    voice.playing = False
    for _ in range(200):  # must not raise; finishes on its own
        try:
            next(reader)
        except StopIteration:
            break
    else:
        raise AssertionError("the reader never finished")


def test_the_card_screen_resets_the_line_index():
    pytest.importorskip("panda3d")
    import inspect

    from ui.panda_app import MastermindApp
    source = inspect.getsource(MastermindApp._card_screen)
    assert "self._dlg_index = 0" in source


# ----- the Field Guide during a level: mouse and keyboard ------------------------------------------------------------


@pytest.fixture(scope="module")
def field_app():
    pytest.importorskip("panda3d")
    import settings
    from core.bootstrap import new_state_manager
    from core.extra_states import begin_field_level
    from core.field_states import FieldState
    from core.states import DataPaths
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    app = make_app(manager, headless=True, size=(640, 400))
    begin_field_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "1.1")
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    yield app
    app.destroy()


def test_mouse_look_is_off_while_the_field_guide_is_open(field_app):
    """The reported Field Guide mouse problem: during a level the guide opened (K) over a level that still had mouse
    look on, so the cursor stayed hidden and was pulled to the centre every frame: its buttons could not be clicked."""
    app = field_app
    state = app.manager.current
    assert app._look_allowed(state)
    app.show_controls_help()
    try:
        assert app._guide_open()
        assert not app._look_allowed(state)
    finally:
        app._guide.close()
    assert not app._guide_open() and app._look_allowed(state)


def test_the_field_guide_keyboard_and_mouse_controls(field_app):
    from direct.gui.DirectGui import DirectButton
    from ui import field_guide
    app = field_app
    app.show_controls_help()
    guide = app._guide
    app.press("arrow_right")
    app.release("arrow_right")
    assert guide.page == 1
    app._page_key(1)
    assert guide.page == 2
    app._page_key(-1)
    app.press("arrow_left")
    app.release("arrow_left")
    assert guide.page == 0
    guide.buttons["NEXT >"].commandFunc(None)  # what a mouse click on NEXT runs
    assert guide.page == 1
    guide.buttons["< BACK"].commandFunc(None)
    assert guide.page == 0
    app.escape()
    assert not app._guide_open()
    assert len(field_guide.PAGES) >= 3


def test_page_keys_zoom_again_when_nothing_is_open(field_app):
    app = field_app
    called = []
    original = app._zoom
    app._zoom = lambda factor: called.append(factor)
    try:
        app._page_key(1)
        app._page_key(-1)
    finally:
        app._zoom = original
    assert called == [1.18, 0.85]


# ----- the Logic and Technology chart, drawn -------------------------------------------------------------------------
def test_every_chart_link_joins_real_rows_and_every_row_is_on_a_card(field_app):
    from core.extra_states import TechChartState
    from ui import dev_screens
    app = field_app
    state = TechChartState(app.manager)
    rows = list(state.rows)
    links = dev_screens.chart_links(rows)
    assert len(links) == len(dev_screens.LINKS)  # every link found its rows
    names = {r["name"] for r in rows} | set(dev_screens.FEATURES)
    assert all(a in names and b in names for a, b in links)
    drawn = set()
    for key, _label in dev_screens.TABS[1:]:
        view = dev_screens.ChartView(app, state, -1.5, 0.6, 0.74, -0.86, key)
        drawn |= set(view.nodes)
        app._clear_buttons()
    assert drawn == {r["name"] for r in rows}  # all 26 rows, with their own words
    view = dev_screens.ChartView(app, state, -1.5, 0.6, 0.74, -0.86, "connections")
    assert view.link_count == len(links)
    app._clear_buttons()


def test_the_chart_file_is_unchanged():
    """The redesign only draws the chart: its words are the original V4 file's."""
    import hashlib
    from pathlib import Path
    data = Path(__file__).resolve().parents[1] / "data" / "tech_chart.json"
    assert hashlib.sha256(data.read_bytes()).hexdigest()[:12] == CHART_SHA


CHART_SHA = "094ca487766a"  # data/tech_chart.json of the original Story V4 game


def test_level_select_tiles_launch_their_level(field_app):
    from core.extra_states import LevelSelectState
    from core.states import DataPaths
    import settings
    from ui.dev_screens import LevelSelectView
    app = field_app
    state = LevelSelectState(app.manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE))
    view = LevelSelectView(app, state, -1.5, 0.6, 0.74, -0.86)
    assert [e.code for e in state.entries] == list(view.tiles)  # all nine, in story order
    first = view.tiles[state.entries[0].code]
    assert first["text"].startswith("> LEVEL")  # the lit one
    assert first["command"] == app._select_level
    app._clear_buttons()


# ----- the watermark boxes --------------------------------------------------------------------------------------------
def test_watermark_boxes_cover_only_the_marked_clips(field_app):
    from ui import video_backdrop
    assert set(video_backdrop.WATERMARKS) == {"street"}  # 13 Dec 2026: the other four clips were replaced (clean)
    root = field_app.aspect2d.attachNewNode("t")
    try:
        assert video_backdrop.watermark_box(field_app, root, "fire", 1.0) is None
        assert video_backdrop.watermark_box(field_app, root, "smoke", 1.0) is None  # clean clip now: no box
        box = video_backdrop.watermark_box(field_app, root, "street", 1.0)
        l, r, b, t = box["frameSize"]
        assert (l, r) == pytest.approx((-0.26, 0.26)) and (b, t) == pytest.approx((-0.21, 0.21))
    finally:
        root.removeNode()


def test_intro_slides_put_their_title_box_over_the_mark():
    pytest.importorskip("panda3d")
    import inspect
    from ui import story_intro
    assert "covers = kind == \"video\" and asset in WATERMARKS" in inspect.getsource(story_intro.IntroSlide)


def test_long_card_lines_wrap_inside_the_screen(field_app):
    from ui.transitions import TitleTransition
    line = ("The corridor side of the pressure door. Ryan Mitchell is still alive. On the other side, so are Emma "
            "and Daniel.")
    fx = TitleTransition(field_app, "FLASHBACK", "A LITTLE EARLIER", [line], seconds=None)
    try:
        node = fx.lines[0]
        assert node.textNode.getNumRows() >= 2
        assert node.textNode.getText().replace("\n", " ") == line  # every word kept
    finally:
        fx.destroy()


# ----- flashback clips (8 Dec 2026) ---------------------------------------------------------------------------------
def _all_scene_titles():
    from story.campaign import load_campaign
    titles = set()

    def scan(obj):
        for attr in dir(obj):
            if attr.startswith("_"):
                continue
            value = getattr(obj, attr, None)
            if isinstance(value, tuple) and value and hasattr(value[0], "is_flashback"):
                titles.update(s.title for s in value)
    campaign = load_campaign()
    for mission in campaign.missions:
        scan(mission)
        for level in mission.levels:
            scan(level)
    return titles


def test_every_scene_clip_names_a_real_scene_and_a_real_file():
    from pathlib import Path
    from ui import video_backdrop
    titles = _all_scene_titles()
    for title, clip in video_backdrop.SCENE_CLIPS.items():
        assert title in titles, title  # the exact Story V4 title
        assert clip in video_backdrop.CLIPS
    folder = Path(__file__).resolve().parents[1] / "assets" / "video"
    for name in video_backdrop.CLIPS.values():
        assert (folder / name).is_file(), name


def test_scene_clips_are_chosen_by_title():
    from ui.video_backdrop import clip_for
    assert clip_for(1, flashback=True, title="The Message") == "hospital"
    assert clip_for(1, flashback=True, title="The Wall") == "street"
    assert clip_for(3, title="LOG 311 - Dr. Rourke's Testimony") == "lab"
    assert clip_for(3, flashback=True, title="Load-Bearing") == "home"
    assert clip_for(3, flashback=True, title="Unit 9") == "ruins"  # not listed: as before
    assert clip_for(2) == "fire"


# ----- character outfits never turn white (11 Dec 2026) ---------------------------------------------------------------
CHARACTER_MODELS = ("emma", "ryan", "daniel", "professor", "anna", "sophia", "zombie1_10_own_clips", "zombie_draft",
                    "zombie_crawl", "crawling_zombie", "female_zombie_b", "undead_zombie", "zombie_male_1")


@pytest.mark.parametrize("model_id", CHARACTER_MODELS)
def test_character_outfits_keep_their_colours(field_app, model_id):
    """White clothing came from glTF materials left fully metallic (flat white glare) and would also come from a
    texture that fails to load. Every character and infected model, loaded the way the game loads it, must have no
    metallic material left and no empty texture."""
    from ui.assets import load_model
    from ui.field_view import AnimatedBody
    node, used = load_model(field_app.loader, model_id, "models/box")
    assert used, f"{model_id}: the model file did not load"
    body = AnimatedBody(node, 1.0, field_app.render)
    try:
        metal = [m.getName() for m in body.model.findAllMaterials() if m.hasMetallic() and m.getMetallic() > 0.01]
        assert not metal, f"{model_id}: still metallic (white glare): {metal}"
        empty = [t.getName() for t in body.model.findAllTextures() if t.getXSize() == 0]
        assert not empty, f"{model_id}: texture did not load: {empty}"
    finally:
        body.root.removeNode()
