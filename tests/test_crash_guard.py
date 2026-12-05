"""The 3D window survives errors (ui/crash_guard.py): an error in a button or a frame is recorded and the player is
taken back to the main menu instead of the window closing; a crashed session starts the next one in graphics safe mode."""
import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import CharacterCollectionState  # noqa: E402
from core.states import DataPaths, HeadquartersState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui import crash_guard  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture()
def guard_files(tmp_path, monkeypatch):
    monkeypatch.setattr(crash_guard, "ERROR_FILE", tmp_path / "last_error.txt")
    monkeypatch.setattr(crash_guard, "RUNNING_FLAG", tmp_path / "running.flag")
    monkeypatch.setattr(crash_guard, "GRAPHICS_FILE", tmp_path / "graphics.json")
    monkeypatch.delenv("MASTERMIND_SHADERS", raising=False)
    return tmp_path


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), campaign_save=CampaignSave())
    manager.paths = PATHS
    window = make_app(manager, headless=True, size=(640, 400))
    window.audio._settings_file = None
    yield window
    window.destroy()


def test_an_error_in_a_screen_goes_back_to_the_menu_instead_of_closing(app, guard_files):
    app.manager.switch(CharacterCollectionState(app.manager))
    app.manager.apply_pending()
    app.refresh()
    calls = []

    def broken(task):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("simulated failure")
        return task.done

    app.taskMgr.doMethodLater(0, broken, "broken-task")
    crash_guard.run_safely(app, steps=5)
    assert calls[0] == 1
    assert isinstance(app.manager.current, HeadquartersState)
    assert app.popup_title == "SOMETHING WENT WRONG"
    text = crash_guard.ERROR_FILE.read_text(encoding="utf-8")
    assert "simulated failure" in text and "Traceback" in text
    crash_guard.show_details(app)
    assert app.popup_title == "ERROR DETAILS"
    assert "simulated failure" in " ".join(crash_guard.error_summary())
    app.close_popup()
    assert not crash_guard.RUNNING_FLAG.exists(), "the loop ended normally: no crash flag left"


def test_a_crashed_session_starts_the_next_in_safe_mode(guard_files, monkeypatch):
    allowed, note = crash_guard.graphics_mode_at_start(headless=False)
    assert allowed and note == "" and crash_guard.RUNNING_FLAG.exists()
    # the window closed without the loop ending (a driver crash): the flag is still there
    allowed, note = crash_guard.graphics_mode_at_start(headless=False)
    import os
    assert not allowed and "SAFE MODE" in note and os.environ.get("MASTERMIND_SHADERS") == "0"
    crash_guard.session_closed_cleanly()
    monkeypatch.delenv("MASTERMIND_SHADERS", raising=False)
    allowed, _ = crash_guard.graphics_mode_at_start(headless=False)
    assert allowed


def test_safe_mode_can_be_chosen_in_settings(app, guard_files, monkeypatch):
    app.toggle_settings()
    assert "FULL" in app.graphics_button["text"]
    app.graphics_button.commandFunc(None)
    assert crash_guard.safe_mode_saved()
    assert "SAFE MODE" in app.graphics_button["text"]
    app.graphics_button.commandFunc(None)
    assert not crash_guard.safe_mode_saved()
    app.toggle_settings()
    crash_guard.set_safe_mode(True)
    allowed, note = crash_guard.graphics_mode_at_start(headless=False)
    assert not allowed and "chosen in Settings" in note
    crash_guard.session_closed_cleanly()
    monkeypatch.delenv("MASTERMIND_SHADERS", raising=False)


def test_models_that_do_not_load_are_reported_once(app, guard_files, monkeypatch):
    from ui import assets
    monkeypatch.setattr(assets, "LOAD_PROBLEMS", ["asset 'player' could not be loaded (no loader for .glb); using placeholder"])
    app._models_reported = False
    monkeypatch.setattr(app.view, "player_is_model", True)
    app._report_model_problems()
    assert app.popup_title == "", "the player model loaded: nothing to report"
    monkeypatch.setattr(app.view, "player_is_model", False)
    app._report_model_problems()
    assert app.popup_title == "3D MODELS DID NOT LOAD"
    assert "could not be loaded" in crash_guard.ERROR_FILE.read_text(encoding="utf-8")
    app.close_popup()
    app._report_model_problems()
    assert app.popup_title == "", "only once per session"


def test_files_are_always_given_to_panda_in_its_own_path_form():
    """Windows bug (5 Dec 2026): loadTexture("C:/Users/.../emma.png") fails on Windows; Panda3D needs
    Filename.fromOsSpecific (it becomes /c/Users/...). No loader call may pass a plain OS path."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "ui"
    bad = []
    for path in root.glob("*.py"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"load(Texture|Model|Font|Sfx|Music)\(", line) and "as_posix" in line:
                bad.append(f"{path.name}:{n}")
    assert bad == []


def test_panda_path_converts_windows_paths():
    from ui.menus import _panda_path
    from panda3d.core import Filename
    assert isinstance(_panda_path("assets/ui/portraits/emma.png"), Filename)
