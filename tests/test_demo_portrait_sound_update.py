"""Level-demo, portrait and ending-sound update (each one separate from the others and from the story):

* Auto-Play ONE LEVEL: start the demo straight at any level 1.1 .. 3.3 with the real level, replay it, stop, choose
  another level, return; the full-story demo is unchanged.
* The female scientist (Dr. Nadia Rourke) and Noah: static portraits, the same in the story and the Characters screen.
* The ending cinematic: the building collapse is heard, at balanced levels, and the visuals are exactly as before.
"""
import wave
from pathlib import Path

import pytest

import settings
from story import collection
from ui import theme

SFX = Path("assets/audio/sfx")
COLLAPSE = ("collapse_rumble", "collapse_debris", "collapse_impact", "collapse_final")


# ----- portraits (no engine needed) ------------------------------------------------------------------------------
def test_rourke_and_noah_have_portraits_in_their_scenes():
    for speaker, name, label in (("Dr. Rourke", "rourke.png", "DR. NADIA ROURKE"), ("Rourke", "rourke.png", None),
                                 ("Noah", "noah.png", "NOAH")):
        path, shown = theme.speaker_card(speaker)
        assert path.name == name and path.is_file()
        if label:
            assert shown == label
    Image = pytest.importorskip("PIL.Image")
    for name in ("rourke", "noah"):
        img = Image.open(theme.UI_DIR / "portraits" / f"{name}.png")
        assert img.size == (512, 512) and img.mode == "RGB"   # the same format as every other portrait


def test_the_characters_screen_uses_the_same_pictures_without_duplicates():
    from story.campaign import load_campaign
    campaign = load_campaign()
    everyone = {cid: 2 for cid in collection.ORDER}
    entries = collection.entries(campaign, everyone)
    ids = [e.cid for e in entries]
    assert len(ids) == len(set(ids))                                     # one entry each, nobody twice
    e = {x.cid: x for x in entries}
    assert e["rourke"].portrait == "rourke" and e["noah"].portrait == "noah"
    assert e["rourke"].name == "Dr. Nadia Rourke" and e["noah"].name == "Noah"   # names and identities unchanged
    for cid in ("emma", "ryan", "sophia", "daniel", "professor"):
        assert e[cid].portrait == cid                                        # existing entries unchanged
    early = {x.cid: x for x in collection.entries(campaign, {"emma": 1})}
    assert early["rourke"].locked and early["noah"].locked                  # still no spoilers before their scenes


# ----- ending sounds (files) --------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", COLLAPSE)
def test_the_collapse_sounds_are_balanced_and_mostly_low(name):
    np = pytest.importorskip("numpy")
    with wave.open(str(SFX / f"{name}.wav")) as w:
        assert (w.getnchannels(), w.getframerate(), w.getsampwidth()) == (1, 44100, 2)
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768.0
    assert 0.5 < np.abs(x).max() <= 0.9                                      # never clipping
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / 44100)
    assert spectrum[freqs < 200].sum() / spectrum.sum() > 0.5               # heavy: mostly deep, not a hiss


# ----- engine parts -------------------------------------------------------------------------------------------------
pytest.importorskip("panda3d")

from core.bootstrap import new_state_manager  # noqa: E402
from core.states import DataPaths, HeadquartersState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 360))
    window.audio._settings_file = None
    yield window
    window.destroy()


def test_the_ending_collapse_is_heard_and_the_pictures_are_unchanged(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.play_cinematic("ending")
    cine = app.cinematic
    for _ in range(int(14 / 0.1)):
        app.update_frame(0.1)
    names = [n for _, n in cine.sounds]
    assert names.count("collapse_rumble") == 2 and names.count("collapse_final") == 1
    assert names.count("collapse_debris") >= 5 and 5 <= names.count("collapse_impact") <= cine.explosions
    for name, gap in (("collapse_debris", 0.45), ("collapse_impact", 0.75)):  # spaced: not a wall of noise
        times = [t for t, n in cine.sounds if n == name]
        assert all(b - a >= gap for a, b in zip(times, times[1:]))
    assert all(n in app.audio.played for n in COLLAPSE)
    seen = (cine.collapsed, cine.explosions)
    app.skip_cinematic()
    # the same ending without any sound: the city falls exactly the same way (sound has its own random numbers)
    app.play_cinematic("ending")
    quiet = app.cinematic
    quiet._sound = lambda *a, **k: None
    for _ in range(int(14 / 0.1)):
        app.update_frame(0.1)
    assert (quiet.collapsed, quiet.explosions) == seen
    app.skip_cinematic()


def run_until(app, test, frames=60000):
    for _ in range(frames):
        if test():
            return True
        app.update_frame(1 / 30)
    return test()


def test_level_demo_starts_at_the_chosen_level_and_offers_replay_other_and_return(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.refresh()
    real = app.manager
    app.level_demo_picker("ryan")
    assert app.popup_title == "AUTO-PLAY: CHOOSE A LEVEL"
    app._start_level_demo("1.2")
    ap = app.autoplay
    assert ap is not None and ap.level == "1.2" and ap.lead == "ryan" and app.manager is not real
    ap.pace = 0.02
    assert run_until(app, lambda: type(app.manager.current).__name__ == "FieldState", 20000)
    assert app.manager.current.level_code == "1.2"                      # straight to the chosen level
    labels = [n["text"] for n in app._autoplay_nodes if hasattr(n, "__getitem__")]
    assert any("REPLAY" in str(x) for x in labels) and any("OTHER LEVEL" in str(x) for x in labels) \
        and any("RETURN" in str(x) for x in labels)
    assert run_until(app, lambda: ap.finished)
    assert ap.levels_cleared == ["1.2"] and ap.restarts == 0              # only that level, played to the end
    assert app.autoplay is ap                                            # it waits: replay / other / return
    labels = [n["text"] for n in app._autoplay_nodes if hasattr(n, "__getitem__")]
    assert any("FINISHED" in str(x) for x in labels)
    app.replay_level_demo()
    again = app.autoplay
    assert again is not ap and again.level == "1.2" and again.lead == "ryan"
    for _ in range(60):
        app.update_frame(1 / 30)
    app.other_level_demo()                                               # stop: choose another level
    assert app.autoplay is None and app.popup_title == "AUTO-PLAY: CHOOSE A LEVEL"
    app.close_popup()
    assert app.manager is real and isinstance(real.current, HeadquartersState)  # the real game, untouched


def test_the_full_story_demo_is_still_there_and_unchanged(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.refresh()
    app.start_autoplay("emma")
    ap = app.autoplay
    assert ap.level is None
    labels = [str(n["text"]) for n in app._autoplay_nodes if hasattr(n, "__getitem__")]
    assert labels == ["AUTO-PLAY: EMMA", "PAUSE (F11)", "EXIT (F12)"]   # the same two controls as before
    app.stop_autoplay()
    assert app.autoplay is None
