"""Delivery A in the Panda3D window (offscreen, software renderer): the cinematic intro and main menu, stage cards,
the character collection, character cards, the pause menu with save-and-return, the survival HUD, the hiding lockers,
the minimap hiding-spot markers, the survival-assistant setting and the white-clothing material fix."""
import json

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import CharacterCollectionState, ChapterSelectState, begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths, HeadquartersState, WelcomeState  # noqa: E402
from core.story_states import begin_level  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from story.session import CampaignSession  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("save")
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(folder / "campaign.json"))
    manager.paths = PATHS
    window = make_app(manager, headless=True, size=(640, 400))
    window.audio._settings_file = None
    window.save_path = folder / "campaign.json"
    yield window
    window.destroy()


def texts(app):
    out = []
    for b in app._buttons:
        try:
            out.append(b["text"])
        except KeyError:
            pass
    return out


def _all_text(app):
    return " ".join(app.page_text)


def go(app, state):
    app.manager.switch(state)
    app.manager.apply_pending()
    app._screen_key = None
    app.refresh()


def real_field(app, code="1.1"):
    """A REAL story level (not test mode), as after New Game."""
    manager = app.manager
    campaign = manager.campaign
    manager.field_campaign = True
    manager.session = CampaignSession(campaign, "emma") if code == "1.1" else CampaignSession.starting_at(campaign, "emma", code)
    manager.session.test_mode = False
    begin_level(manager, PATHS)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    return manager.current


# ----- intro and main menu ---------------------------------------------------------------------------------------------
def test_intro_has_a_small_continue_button_bottom_right_and_animated_background(app):
    go(app, WelcomeState(app.manager, PATHS))
    assert app._mode == "intro"
    assert texts(app) == ["CONTINUE  >"]
    button = app._buttons[0]
    assert button.getX() > 0.5 and button.getZ() < -0.7, "bottom right"
    assert app.menu_bg.root is not None and not app.menu_bg.root.isHidden()
    before = app.camera.getPos()
    app.update_frame(0.5)
    assert app.camera.getPos() != before, "the camera moves slowly"


def test_main_menu_is_one_left_column_with_the_story_buttons(app):
    go(app, HeadquartersState(app.manager, PATHS))
    assert app._mode == "menu"
    labels = texts(app)
    for word in ("NEW GAME", "CHARACTERS", "SETTINGS", "EXIT"):  # CHAPTERS appears once a level is finished
        assert word in labels, word
    assert labels.index("NEW GAME") < labels.index("CHARACTERS") < labels.index("EXIT")
    main = [b for b in app._buttons if b["text"] in ("NEW GAME", "CHARACTERS", "EXIT")]
    xs = [b.getX() for b in main]  # 19 Dec 2026 redesign: one column on the left, over the backdrop
    assert max(xs) - min(xs) < 0.01 and max(xs) < 0, "one left column"


def test_escape_closes_a_popup_first(app):
    go(app, HeadquartersState(app.manager, PATHS))
    app.popup("TEST", ["line"], [("OK", app.close_popup)])
    assert app.popup_title == "TEST"
    app.escape()
    assert app.popup_title == "" and isinstance(app.manager.current, HeadquartersState)


# ----- chapters --------------------------------------------------------------------------------------------------------
def test_stage_cards_show_completed_available_and_locked(app):
    from persistence.campaign_save import SavedProgress
    app.manager.profile.mark_completed("emma", "1.1")
    app.manager.campaign_save.write(SavedProgress("emma", "1.2", (("1.1", 90, "Mastermind", 6.0, 0),)))
    go(app, ChapterSelectState(app.manager, PATHS, "emma"))
    assert app._mode == "chapters"
    cards = app.stage_cards(app.manager.current)
    status = {c["code"]: c["status"] for c in cards}
    assert len(cards) == 9
    assert status["1.1"] == "completed" and status["1.2"] == "available" and status["3.3"] == "locked"
    assert all(c["command"] is None for c in cards if c["status"] == "locked")
    app._card_clicked(next(c for c in cards if c["status"] == "locked"))
    assert isinstance(app.manager.current, ChapterSelectState), "a locked card does nothing but explain"
    app.state_back()
    app.manager.apply_pending()
    assert not isinstance(app.manager.current, ChapterSelectState)


# ----- character collection --------------------------------------------------------------------------------------------
def test_collection_shows_locked_silhouettes_and_met_characters(app):
    app.manager.profile.reveal({"emma": 1, "ryan": 1, "professor": 1})
    go(app, CharacterCollectionState(app.manager))
    assert app._mode == "collection"
    state = app.manager.current
    names = {e.cid: e.name for e in state.entries}
    assert names["emma"] == "Emma Carter" and names["professor"] == "The Professor"
    assert names["noah"] == "Noah", "Level 1.1 was finished above: Noah was met in it"
    for cid in ("sophia", "daniel", "rourke", "hale"):
        assert names[cid] == "???", "no spoilers"
    app._select_character(0)
    app.update_frame(0.1)
    assert app.collection_body is not None, "a met character turns in 3D"
    app._select_character(5)
    app.update_frame(0.1)
    assert state.selected == 5
    app._select_character(0)
    assert "PLAYABLE LEAD" in _all_text(app) and "LEVELS LED" in _all_text(app) and "SKILL FILE" in _all_text(app)
    assert "ABILITIES" in _all_text(app) and "Analysis 9" in _all_text(app)
    app.press("arrow_right")
    app.release("arrow_right")
    assert state.selected == 1
    app.escape()
    app.manager.apply_pending()
    app.refresh()
    assert not isinstance(app.manager.current, CharacterCollectionState)
    assert app.collection_body is None


def test_a_new_character_card_shows_once(app):
    before = len(app.character_cards_shown)
    app.show_character_card("sophia")  # not met yet: no card, no spoiler
    assert app.character_cards_shown[before:] == []
    app.show_character_card("ryan")
    assert app.character_cards_shown[before:] == ["ryan"]
    app._hide_character_card()


# ----- the 3D level: survival HUD, lockers, minimap, materials --------------------------------------------------------
def test_level_has_hiding_lockers_and_the_minimap_marks_found_spots(app):
    state = real_field(app)
    view = app.view
    assert set(view.hiding_nodes) == set(state.sim.hiding_spots)
    spot = next(iter(state.sim.hiding_spots))
    node, mark = view.hiding_nodes[spot]
    assert mark.isHidden()
    state.sim.discovered_spots.append(spot)
    app.update_frame(0.05)
    assert not mark.isHidden()
    app.map.update(state, 0.0, app.aspect)


def test_the_assistant_hud_points_without_moving_the_player(app):
    state = real_field(app)
    sim = state.sim
    spot = next(iter(sim.hiding_spots))
    sim.discovered_spots = [spot]
    sim.enemies[0].state = sim.enemies[0].state.__class__.CHASE
    where = (sim.player.x, sim.player.y)
    app._survival_hud(state)
    assert app.survival_advice_now is not None and app.survival_advice_now["spot"] == spot
    assert not app.assist_arrow.isHidden() and "DANGER" in app.assist_text.getText()
    assert app.map.highlight == spot
    assert (sim.player.x, sim.player.y) == where


def test_settings_switch_the_assistant_off_and_on(app):
    real_field(app)
    app.toggle_settings()
    assert "SURVIVAL ASSISTANT: ON" in app.assistant_button["text"]
    app.assistant_button.commandFunc(None)
    assert FieldState.assistant_enabled is False
    app.assistant_button.commandFunc(None)
    assert FieldState.assistant_enabled is True
    app.toggle_settings()


def test_white_clothing_fix_no_character_material_is_metallic(app):
    real_field(app)
    from panda3d.core import MaterialAttrib
    bodies = [app.view.player] + [body for _cid, body in app.view.followers]
    checked = 0
    for body in bodies:
        if body is None or not hasattr(body, "model"):
            continue
        for geom_node in body.model.findAllMatches("**/+GeomNode"):
            for i in range(geom_node.node().getNumGeoms()):
                attrib = geom_node.node().getGeomState(i).getAttrib(MaterialAttrib)
                if attrib is None or attrib.getMaterial() is None:
                    continue
                material = attrib.getMaterial()
                assert material.getSpecular()[0] <= 0.1, "no white glare"
                assert max(material.getDiffuse()[0], material.getDiffuse()[1], material.getDiffuse()[2]) > 0.0, "never a black diffuse"
                checked += 1
    assert checked > 0


# ----- pause menu and saving -------------------------------------------------------------------------------------------
def test_pause_menu_has_resume_settings_and_main_menu(app):
    state = real_field(app)
    state.sim.pause()
    app.refresh()
    labels = texts(app)
    for label in ("RESUME (P / Esc)", "SETTINGS", "RESTART THIS LEVEL (R)", "LEAVE THE LEVEL (B)", "BACK TO MAIN MENU"):
        assert label in labels
    assert app.alert.getText() == "", "one PAUSED title only"


def test_back_to_main_menu_asks_first_then_saves_mid_level(app):
    state = real_field(app)
    state.sim.pause()
    app.refresh()
    app.back_to_main_menu_clicked()
    assert app.popup_title == "SAVE AND RETURN TO THE MAIN MENU?"
    assert isinstance(app.manager.current, FieldState), "nothing happens before the player confirms"
    app.close_popup()
    app.back_to_main_menu_clicked()
    app._save_and_return()
    assert app.last_save_result is True
    assert isinstance(app.manager.current, HeadquartersState)
    data = json.loads(app.save_path.read_text())
    assert data["version"] == 2 and data["level_state"]["level"] == "1.1"
    assert "LEVEL IN PROGRESS" in app._dashboard_line()


def test_a_test_level_is_not_saved(app):
    begin_field_level(app.manager, PATHS, "emma", "1.2")
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("")
        app.manager.apply_pending()
    app.refresh()
    before = app.save_path.read_text() if app.save_path.exists() else None
    app.back_to_main_menu_clicked()
    assert app.popup_title == "RETURN TO THE MAIN MENU?"
    app._return_without_saving()
    after = app.save_path.read_text() if app.save_path.exists() else None
    assert before == after
