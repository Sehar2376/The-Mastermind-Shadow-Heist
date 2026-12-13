"""11-12 Dec 2026: C (hold breath), H (hide) and T (treat a wound) work in a level, also with Ctrl, Shift or Alt held."""
import pytest


# ----- C (hold breath) and H (hide) in a level, also while sneaking or running (11 Dec 2026) -------------------------
@pytest.mark.parametrize("prefix", ["", "control-", "shift-", "alt-", "shift-control-"])
def test_c_h_and_t_work_with_and_without_ctrl_or_shift_held(prefix):
    """The reported bug: with Ctrl (sneak) or Shift (run) held, Panda3D sends 'control-c' / 'shift-h', which had no
    handler, so C and H did nothing. The real key events are sent here, in a real level."""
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
    try:
        begin_field_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "1.1")
        manager.apply_pending()
        while not isinstance(manager.current, FieldState):
            app.submit("")
            manager.apply_pending()
        app.refresh()
        sim = manager.current.sim
        assert not sim.stealth_active
        app.messenger.send(prefix + settings.STEALTH_KEY)
        assert sim.stealth_active, "C: holding the breath"
        spot = next(iter(sim.hiding_spots))
        sim.player.x, sim.player.y = spot[0] + 0.5, spot[1] + 0.5
        app.messenger.send(prefix + settings.HIDE_KEY)
        assert sim.in_hiding == spot, "H: into the locker"
        app.messenger.send(prefix + settings.HIDE_KEY)
        assert sim.in_hiding is None, "H again: out"
        # T (12 Dec 2026): treat a wound. Not bleeding: nothing is used up (the existing rule)
        before = sim.treatments_left
        app.messenger.send(prefix + settings.TREAT_KEY)
        assert sim.treatments_left == before and manager.current.messages[-1] == "You are not bleeding."
        sim.bleeding = True  # a wound
        app.messenger.send(prefix + settings.TREAT_KEY)
        assert not sim.bleeding and sim.treatments_left == before - 1, "T: the bleeding stops, one treatment used"
        assert manager.current.messages[-1].startswith("You bind the wound.")
    finally:
        app.destroy()
