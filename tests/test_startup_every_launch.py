"""12 Dec 2026: on EVERY launch of the 3D game the start is the same and in this order: the game's opening image, the
story trailer, then the How-to-Play tutorial (its gameplay part: the trailer tells the story), then the main menu. Checked on two launches with the same saved profile,
so a finished or skipped tutorial never stops it from showing next time."""
import pytest


def _launch(profile_file, save_file, monkeypatch):
    from core.bootstrap import new_state_manager
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app
    monkeypatch.delenv("MASTERMIND_SKIP_OPENING", raising=False)
    manager = new_state_manager(profile=PlayerProfile(profile_file), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(save_file), show_intro=True)
    return make_app(manager, headless=True, size=(640, 400), cinematics=True)  # cinematics as in a real window


def _run_start(app):
    seen = []
    assert app._startup is not None, "first thing on screen: the opening image"
    seen.append("opening image")
    for _ in range(int(app.STARTUP_SECONDS * 30) + 60):  # the image stays its full time, then leaves by itself
        app.update_frame(1 / 30)
        if getattr(app, "_trailer", None) is not None:
            break
    assert app._startup is None and app._trailer is not None, "then the story trailer"
    assert app.cinematic is None, "the opening flight no longer plays at launch"
    seen.append("trailer")
    app.skip_trailer()  # SKIP TRAILER
    for _ in range(120):
        app.update_frame(1 / 30)
        if getattr(app.autoplay, "is_tutorial", False):
            break
    assert getattr(app.autoplay, "is_tutorial", False), "then the How-to-Play tutorial"
    assert app.autoplay.phase == "tutorial", "straight to the gameplay part: the trailer already told the story"
    seen.append("tutorial")
    return seen


def test_opening_and_tutorial_show_on_every_launch(tmp_path, monkeypatch):
    pytest.importorskip("panda3d")
    profile, save = tmp_path / "profile.json", tmp_path / "save.json"
    for launch in (1, 2):
        app = _launch(profile, save, monkeypatch)
        try:
            assert _run_start(app) == ["opening image", "trailer", "tutorial"], f"launch {launch}"
            if launch == 1:
                app.skip_tutorial()  # a skip
            else:
                app.autoplay.ended = True
                app.skip_tutorial()  # watched to the end
            assert type(app.manager.current).__name__ == "HeadquartersState", "then the main menu"
        finally:
            app.destroy()
