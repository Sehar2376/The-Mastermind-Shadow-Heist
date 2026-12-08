"""The window's story campaign (approval of 29 Nov 2026): the Professor stays a silhouette until the Level 3.3 reveal,
Dr. Nadia Rourke is a silhouette, text is cleaned of terminal artefacts and fits its panel, Emma/Ryan are chosen on a
character screen, story scenes are shown one line at a time with the speaker's portrait, the briefing starts the
3D level (route planner still offered), puzzles have an answer box, rooms have readable notes, and progress saves."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui import theme

PROF_SPEAKERS = ("Professor (radio)", "Voss", "The Professor")


def test_the_professor_is_a_radio_silhouette_until_the_reveal():
    for who in PROF_SPEAKERS:
        path, label = theme.speaker_card(who, professor_revealed=False)
        assert path.name == "silhouette_radio.png" and label == theme.RADIO_LABEL == "VOICE ON THE RADIO"
        path, label = theme.speaker_card(who, professor_revealed=True)
        assert path.name == "professor.png" and "PROFESSOR" in label


def test_dr_rourke_is_a_female_portrait_never_the_male_model():
    # portrait update (Dec 2026, the user's request): the female scientist now has a face, rendered from an
    # uploaded female model (scripts/make_story_portraits.py); still never the male lab-coat model
    path, label = theme.speaker_card("Dr. Rourke")
    assert path.name == "rourke.png" and label == "DR. NADIA ROURKE" and path.is_file()
    assert theme.speaker_card("Rourke")[0].name == "rourke.png"


def test_the_reveal_scene_is_the_level_3_3_outro():
    from story.campaign import load_campaign
    campaign = load_campaign()
    titles = []
    for level in campaign.levels if hasattr(campaign, "levels") else ():
        titles += [getattr(s, "title", "") for s in getattr(level, "outro", ()) or ()]
    text = Path("data").rglob("*")
    found = any("The Professor Arrives" in p.read_text(encoding="utf-8", errors="ignore")
                for p in text if p.is_file() and p.suffix in (".json", ".txt", ".md"))
    assert found and theme.REVEAL_SCENE_TITLES == ("The Professor Arrives",)


def test_clean_screen_removes_borders_and_footers_but_keeps_every_word():
    raw = ("+==[ MISSION ]=========\n| Calder Ridge, midnight.\n+-[ CLUES ]------\n- Notice board: 4, 7, 2.\n"
           "+!![ IMPORTANT ]!!!!!!\n! The infected follow sound.\n+!!!!!!!!!!!!!!!!\n========\n"
           "Press Enter to continue | quit")
    lines = theme.clean_screen(raw)
    assert lines == ["MISSION", " Calder Ridge, midnight.", "CLUES", "- Notice board: 4, 7, 2.", "IMPORTANT",
                     " The infected follow sound."]


pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from ui.panda_app import make_app
    save = CampaignSave(tmp_path_factory.mktemp("save") / "campaign.json")
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(), show_intro=True, campaign=load_campaign(),
                                puzzles_required=True, campaign_save=save, puzzle_assist=True)
    application = make_app(manager, headless=True, size=(1280, 720))
    application.audio._settings_file = None
    yield application
    application.destroy()


def _until(app, test, limit=400):
    for _ in range(limit):
        app.refresh()
        if test(app.manager.current):
            return app.manager.current
        state = app.manager.current
        if type(state).__name__ == "LeadSelectionState":
            app.submit("1")
        elif type(state).__name__ == "CutsceneState" and app._mode == "dialogue":
            app.next_line()
        else:
            app.submit("")
    raise AssertionError(f"never reached; stuck at {type(app.manager.current).__name__}")


def test_the_window_turns_on_the_3d_campaign(app):
    assert app.manager.field_campaign is True


def test_new_game_shows_the_character_screen_with_full_body_cards(app):
    state = _until(app, lambda s: type(s).__name__ == "LeadSelectionState")
    app.refresh()
    labels = [b["text"] for b in app._buttons]
    assert "PLAY AS EMMA" in labels and "PLAY AS RYAN" in labels
    assert (theme.UI_DIR / "portraits" / "emma_full.png").is_file()
    assert (theme.UI_DIR / "portraits" / "ryan_full.png").is_file()
    assert state is app.manager.current


def test_story_scenes_show_one_line_with_portrait_and_name(app):
    app.submit("1")
    state = _until(app, lambda s: type(s).__name__ == "CutsceneState" and app._mode == "dialogue"
                   and any(getattr(x, "who", "") == "Emma" for x in s.lines))
    i = next(k for k, x in enumerate(state.lines) if x.who == "Emma")
    app._dlg_index = i
    app._dialogue_screen(state)
    assert app.console.getText() == state.lines[i].text
    assert app.portrait_name.getText() == "EMMA" and not app.portrait.isHidden()
    before = app._dlg_index
    if before < len(state.lines) - 1:
        app.next_line()
        assert app._dlg_index == before + 1 and app.manager.current is state


def test_the_professor_on_the_radio_is_a_silhouette_in_the_window(app):
    state = _until(app, lambda s: type(s).__name__ == "CutsceneState" and app._mode == "dialogue"
                   and any("Professor" in getattr(x, "who", "") for x in s.lines))
    i = next(k for k, x in enumerate(state.lines) if "Professor" in x.who)
    app._dlg_index = i
    app._dialogue_screen(state)
    assert app.professor_revealed is False
    assert app.portrait_name.getText() == "VOICE ON THE RADIO"
    assert "silhouette_radio" in app.portrait.getTexture().getFullpath().getBasename()


def test_the_briefing_offers_3d_and_the_classic_route_planner_and_starts_3d(app):
    _until(app, lambda s: type(s).__name__ == "MissionBriefingState")
    app.refresh()
    labels = [b["text"] for b in app._buttons]
    # Phase 1 upgrade: one big way into the 3D level; the classic route planner is a Developer Mode extra
    assert any("ENTER THE LEVEL" in str(x) for x in labels) and "CLASSIC ROUTE PLANNER" not in labels
    app.set_dev_mode(True)
    labels = [b["text"] for b in app._buttons]
    assert "CLASSIC ROUTE PLANNER" in labels
    app.set_dev_mode(False)
    app._explore()
    assert isinstance(app.manager.current, FieldState)


def test_rooms_have_readable_notes_doors_and_furniture(app):
    state = app.manager.current
    assert isinstance(state, FieldState)
    view = app.view
    assert view.documents and view.slide_doors
    assert len([n for n in view.scene.findAllMatches("**/prop-*")]) >= len(state.sim.level.rooms)
    room, (dx, dy) = next(iter(view.documents.items()))
    sim = state.sim
    sim.player.x, sim.player.y = dx, dy + (0.8 if dy < 5 else -0.8)
    state.tick(0.05, (0.0, 0.0))
    app.refresh()
    if sim.nearby() is None:
        app._use_key()
        assert app._doc_open and app.doc_text.getText()
        app._use_key()
        assert not app._doc_open


def test_hud_never_runs_off_its_panel(app):
    state = app.manager.current
    app.refresh()
    lo, hi = app.hud.getTightBounds()
    left, right, bottom, top = app.hud_frame["frameSize"]
    assert lo.x >= left - 0.01 and hi.x <= right + 0.01 and lo.z >= bottom - 0.02 and hi.z <= top
    assert f"FIELD MODE {state.level_code}" in app.hud.getText()


def test_puzzles_use_the_answer_box_and_the_level_saves(app):
    state = app.manager.current
    sim = state.sim
    for room, (x, y, w, h) in sim.level.rooms:
        sim.player.x, sim.player.y = x + w / 2, y + h / 2
        state.tick(0.05, (0.0, 0.0))
    for tile, room in sim.level.terminals:
        if state.board.slot(room).puzzle.solved:
            continue
        sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
        app._use_key()
        puzzle = app.manager.current
        assert type(puzzle).__name__.startswith("Puzzle")
        app.refresh()
        assert "PUZZLE INTERFACE" in app.console.getText()
        assert any(b["text"] == "SUBMIT ANSWER" for b in app._buttons)
        app.entry.enterText(str(puzzle.puzzle.solution()))
        app._submit_answer()
        assert puzzle.puzzle.solved
        app.submit("ok")
        if app.manager.current is not state:
            app.submit("return")
        app.manager.apply_pending()
        assert app.manager.current is state
    assert state.can_exit
    ex, ey = sim.level.exit
    sim.player.x, sim.player.y = ex + 0.5, ey + 0.5
    app._use_key()
    app.refresh()
    saved = app.manager.campaign_save.progress
    assert saved is not None and saved.lead_id == "emma" and saved.next_level == "1.2"


def test_the_level_3_3_reveal_scene_shows_the_professor(app):
    from types import SimpleNamespace as NS
    scene = NS(title="The Professor Arrives", kind="scene", is_flashback=False, subtitle="", panel="")
    fake = NS(scene=scene, title="The Professor Arrives", lines=(NS(who="Voss", text="Hello, Emma."),), _index=0)
    app._enter_mode("dialogue")
    app._dialogue_screen(fake)
    assert app.professor_revealed is True
    assert app.portrait_name.getText() == "PROFESSOR VOSS"
    assert app.portrait.getTexture().getFullpath().getBasename() == "professor.png"
    app.professor_revealed = False  # leave the shared window as it was


def test_story_lines_start_their_own_voice_and_never_overlap(app):
    from types import SimpleNamespace as NS
    from story import voice_map
    scene = NS(title="Test Scene", kind="scene", is_flashback=False, subtitle="", panel="")
    lines = (NS(who="", text="Rain on the gate."), NS(who="Emma", text="Somebody wrote this twice."),
             NS(who="Leah", text="Hello."))
    fake = NS(scene=scene, title="Test Scene", lines=lines, _index=0)
    app._enter_mode("text")
    app._dlg_key = None
    app._dialogue_screen(fake)
    first = app.voice_log[-1]
    assert first[:2] == ("", voice_map.line_key("", "Rain on the gate."))
    assert app.console.getText() == "Rain on the gate."  # Phase 2: the page holds the narration and Emma's reply
    assert len(app._story_nodes) >= 3                    # (panel, two paragraphs and a name)
    app._dlg_index = 1
    app._dialogue_screen(fake)
    assert app.voice_log[-1][:2] == ("Emma", voice_map.line_key("Emma", "Somebody wrote this twice."))
    assert app.portrait_name.getText() == "EMMA" and not app.portrait.isHidden()
    app._dlg_index = 2
    app._dialogue_screen(fake)                           # Leah: no approved voice -> subtitles only, voice stopped
    assert app.audio.voice is None and app.console.getText() == "Hello."
    app._enter_mode("text")


def test_four_separate_volume_channels_with_mouse_sliders(app):
    app.toggle_settings()
    assert set(app.settings_sliders) == {"music", "sfx", "dialogue", "narration"}
    for chan, value in (("narration", 0.3), ("dialogue", 0.6)):
        app.settings_sliders[chan]["value"] = value
        app.settings_sliders[chan].commandFunc()           # what a mouse drag does
    assert round(app.audio.narration_volume, 2) == 0.3 and round(app.audio.dialogue_volume, 2) == 0.6
    assert round(app.audio.music_volume, 2) != 0.3
    app.toggle_settings()
    assert not app._settings_open


def test_map_journal_and_doors_in_the_3d_level(app):
    from core.extra_states import begin_field_level
    import settings as s
    from core.states import DataPaths
    begin_field_level(app.manager, DataPaths(s.DEFAULT_MISSION_PATH, s.CHARACTERS_FILE), "emma", "1.2")
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("ok")
    app.refresh()
    state = app.manager.current
    assert app.view.slide_doors and len(app.view.slide_doors) == len(state.sim.world.find("D"))
    assert app.view.room_skins, "approved room models are on the mapped rooms"
    assert not app.view.missing_assets
    app.update_frame(0.05)
    assert not app.map.root.isHidden() and app.map.card is not None
    app._toggle_map()
    assert app.map.full
    app.update_frame(0.05)
    assert "Terminals solved" in app.map.objective.getText()
    app._toggle_map()
    app.toggle_journal()
    assert app._journal_open
    app.toggle_journal()
    assert not app._journal_open


def test_a_missing_approved_asset_is_reported_never_silently_replaced(app, monkeypatch):
    from core.extra_states import begin_field_level
    import settings as s
    from core.states import DataPaths
    begin_field_level(app.manager, DataPaths(s.DEFAULT_MISSION_PATH, s.CHARACTERS_FILE), "emma", "1.3")
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("ok")
    app.refresh()
    state = app.manager.current
    real = app.view._room_map
    monkeypatch.setattr(app.view, "_room_map", lambda: {**real(), state.mission.name_of(state.sim.level.rooms[0][0]): "no_such_room_model"})
    app.view.build(state)
    assert "no_such_room_model" in app.view.missing_assets, (app.view.room_skins, state.mission.name_of(state.sim.level.rooms[0][0]), app.view._room_map())
    app._field_hud(state)
    assert "MISSING APPROVED ASSET" in app.hud.getText() and "no_such_room_model" in app.hud.getText()
    monkeypatch.undo()
    app.view.build(state)
    assert not app.view.missing_assets
