"""Audio system: files exist and loop cleanly, the manager fades and keeps volumes, every screen has a cue,
and the Panda3D window drives the manager (music per screen, footsteps, zombie sounds)."""

from __future__ import annotations

import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from ui.audio import MUSIC_CUES, VARIANTS, AudioManager, cue_for_state

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "assets" / "audio"
SFX = ["ui_click", "ui_hover", "ui_back", "ui_notify", "puzzle_interact", "puzzle_success", "puzzle_error", "alarm",
       "terminal_beep", "breathing", "heartbeat", "zombie_attack", "zombie_step", "transition_whoosh", "transition_impact",
       "transition_riser", "door_open"]


def test_every_music_cue_and_effect_file_exists():
    for cue in MUSIC_CUES:
        assert (AUDIO / "music" / f"{cue}.ogg").stat().st_size > 50_000, cue
    for name in SFX + [f"{n}_{i}" for n, k in VARIANTS.items() for i in range(1, k + 1)]:
        path = AUDIO / "sfx" / f"{name}.wav"
        with wave.open(str(path)) as w:
            assert w.getframerate() == 44100 and w.getnframes() > 1000, name


class FakeSound:
    def __init__(self):
        self.volume, self.playing, self.loop, self.rate = 0.0, False, False, 1.0

    def setLoop(self, flag): self.loop = flag  # noqa: E704
    def setVolume(self, v): self.volume = v  # noqa: E704
    def setPlayRate(self, r): self.rate = r  # noqa: E704
    def play(self): self.playing = True  # noqa: E704
    def stop(self): self.playing = False  # noqa: E704


class FakeLoader:
    def __init__(self):
        self.loaded = {}

    def loadMusic(self, path):
        return self.loaded.setdefault(str(path), FakeSound())

    loadSfx = loadMusic


def test_music_cross_fades_and_volumes_are_kept(tmp_path):
    pytest.importorskip("panda3d")
    settings_file = tmp_path / "audio.json"
    audio = AudioManager(FakeLoader(), settings_file)
    audio.play_music("menu", fade=1.0)
    menu = audio._music["menu"]
    assert menu.loop and menu.playing and menu.volume == 0.0
    for _ in range(10):
        audio.update(0.1)
    assert audio.level("menu") == pytest.approx(1.0) and menu.volume == pytest.approx(audio.music_volume)
    audio.play_music("story", fade=0.5)
    for _ in range(3):
        audio.update(0.1)
    assert 0 < audio.level("menu") < 1 and 0 < audio.level("story") < 1  # both audible mid cross-fade
    for _ in range(10):
        audio.update(0.1)
    assert not menu.playing and audio.level("story") == pytest.approx(1.0)
    audio.change_volume("music", -0.3)
    assert audio._music["story"].volume == pytest.approx(0.4)
    audio.toggle_mute()
    assert audio._music["story"].volume == 0.0
    again = AudioManager(FakeLoader(), settings_file)
    assert again.muted and again.music_volume == pytest.approx(0.4)


def test_effects_pick_variants_and_respect_volume(tmp_path):
    pytest.importorskip("panda3d")
    audio = AudioManager(FakeLoader(), tmp_path / "a.json")
    audio.sfx("footstep", 0.5)
    assert audio.played[-1].startswith("footstep_")
    sound = audio._sfx[audio.played[-1]]
    assert sound.playing and sound.volume == pytest.approx(audio.sfx_volume * 0.5)
    audio.sfx("no_such_sound")  # missing file: silent, no error


def test_every_screen_type_gets_a_cue():
    field = type("FieldState", (), {})()
    assert cue_for_state(field) == "investigation"
    assert cue_for_state(field, has_enemies=True) == "horror"
    assert cue_for_state(field, enemies_hunting=True, has_enemies=True) == "zombie_chase"
    assert cue_for_state(field, in_lab=True) == "laboratory"
    cut = type("CutsceneState", (), {})()
    cut.scene = SimpleNamespace(is_flashback=True)
    assert cue_for_state(cut) == "flashback"
    cut.scene = SimpleNamespace(is_flashback=False)
    assert cue_for_state(cut) == "story"
    assert cue_for_state(type("PuzzleState", (), {})()) == "puzzle"
    assert cue_for_state(type("WelcomeState", (), {})()) == "menu"
    assert set(MUSIC_CUES) >= {"menu", "story", "investigation", "laboratory", "puzzle", "horror", "flashback", "zombie_chase"}


def test_the_window_plays_music_per_screen_and_field_sounds():
    pytest.importorskip("panda3d")
    import settings
    from core.bootstrap import new_state_manager
    from core.extra_states import begin_field_level
    from core.field_states import FieldState
    from core.states import DataPaths
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app

    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True)
    app = make_app(manager, headless=True, size=(320, 200))
    try:
        app.audio._settings_file = None
        app.refresh()
        assert app.audio.cue in ("menu", "story")
        begin_field_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "1.1")
        manager.apply_pending()
        while not isinstance(manager.current, FieldState):
            app.submit("ok")
        assert app.audio.cue in ("horror", "investigation")
        app.press("d")
        for _ in range(40):
            app.update_frame(0.05)
        app.release("d")
        assert any(name.startswith("footstep_") for name in app.audio.played)
        state = manager.current
        enemy = state.sim.enemies[0]
        state.sim.player.x, state.sim.player.y = enemy.x - 1.5, enemy.y
        for _ in range(30):
            app.update_frame(0.05)
        assert app.audio.cue == "zombie_chase" or any(n.startswith("zombie_") for n in app.audio.played)
    finally:
        app.destroy()
