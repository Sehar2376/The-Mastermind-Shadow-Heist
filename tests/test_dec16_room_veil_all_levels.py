"""16 Dec 2026: the white veil layer of room_2 is hidden in EVERY room that uses that model, on every level (not only
the Main Corridor): Keypad Hall, Main Corridor, Symbol Wall, Laboratory Hall, Staff Corridor, Vault Corridor."""
from __future__ import annotations

import json

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
SEEN: dict[str, list[str]] = {}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from ui.panda_app import make_app
    folder = tmp_path_factory.mktemp("veil")
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(folder / "profile.json"),
                                campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(folder / "campaign.json"))
    application = make_app(manager, headless=True, size=(640, 360))
    application.audio._settings_file = None
    yield application
    application.destroy()


def to_field(app, code):
    m = app.manager
    begin_field_level(m, PATHS, "emma", code)
    m.apply_pending()
    for _ in range(200):
        if isinstance(m.current, FieldState) and m.current.level_code == code:
            break
        if app._mode == "dialogue":
            app.skip_storyline()
        elif app._mode == "briefing":
            app._explore()
        else:
            app.submit("")
        m.apply_pending()
        app.refresh()
    app.update_frame(1 / 30)
    return m.current


@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_room_2_veil_hidden_on_every_level(app, code):
    state = to_field(app, code)
    assert state.level_code == code
    view = app.view
    for room, (node, holder) in view._skin_nodes.items():
        if view.room_skins.get(room) != "room_2":
            continue
        layers = [g for g in holder.findAllMatches("**/+GeomNode") if g.getName().startswith("Material2.001")]
        assert layers and all(g.isHidden() for g in layers), (code, room)
        SEEN.setdefault(state.mission.name_of(room) or room, []).append(code)


def test_every_room_mapped_to_room_2_was_checked():
    mapped = {r for r, mid in json.loads((settings.PROJECT_ROOT / "data/room_models.json").read_text())["rooms"].items()
              if mid == "room_2"}
    print("ROOM_2 ROOMS CHECKED:", {k: sorted(set(v)) for k, v in sorted(SEEN.items())})
    assert mapped <= set(SEEN), sorted(mapped - set(SEEN))
