"""8 Dec 2026: the animated tutorial starts by itself once per player profile (WATCH TUTORIAL replays it)."""
import pytest


# ----- the first-time tutorial: once per profile ---------------------------------------------------------------------
def _launch(profile_file, save_file):
    from core.bootstrap import new_state_manager
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app
    manager = new_state_manager(profile=PlayerProfile(profile_file), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(save_file), show_intro=True)
    app = make_app(manager, headless=True, size=(640, 400))
    app.submit("")  # the title screen: Enter
    manager.apply_pending()
    app.refresh()
    for _ in range(3):
        app.update_frame(1 / 30)
    return app


@pytest.mark.parametrize("how", ["skip", "close the window", "watch to the end"])
def test_the_tutorial_starts_by_itself_only_on_a_new_profiles_first_launch(tmp_path, how):
    pytest.importorskip("panda3d")
    profile, save = tmp_path / "profile.json", tmp_path / "save.json"
    app = _launch(profile, save)
    assert getattr(app.autoplay, "is_tutorial", False), "a new profile sees the tutorial"
    if how == "skip":
        app.skip_tutorial()
    elif how == "watch to the end":
        app.autoplay.ended = True
        app.skip_tutorial()  # CONTINUE TO MAIN MENU
    app.destroy()  # "close the window": nothing else happens
    second = _launch(profile, save)
    try:
        assert not getattr(second.autoplay, "is_tutorial", False), "it never starts by itself again"
        assert type(second.manager.current).__name__ == "HeadquartersState"
        second.watch_tutorial()  # the main menu: WATCH TUTORIAL replays it at any time
        assert getattr(second.autoplay, "is_tutorial", False)
        second.skip_tutorial()
    finally:
        second.destroy()
