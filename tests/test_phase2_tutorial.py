"""Phase 2: the animated first-time tutorial replaces the "Have you played before?" screen.

Covers the script (every line spoken and subtitled, every required control explained), the subtitle timing, the
new-player flow (title screen -> tutorial -> main menu in Player Mode), Skip / Replay / WATCH TUTORIAL, the sandbox
(the real save and profile are not touched) and the demonstrations themselves (each mechanic is really played).
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("MASTERMIND_RENDERER", "software")
pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.state_manager import StateId  # noqa: E402
from core.states import DataPaths, TutorialState, WelcomeState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.tutorial import KEY_NAMES, SCRIPT_FILE, load_script, part_at, subtitle_parts  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
VOICE = settings.PROJECT_ROOT / "assets" / "audio" / "voice"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from ui.panda_app import make_app
    folder = tmp_path_factory.mktemp("tut")
    save = CampaignSave(folder / "campaign.json")
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(folder / "profile.json"), show_intro=True,
                                campaign=load_campaign(), puzzles_required=True, campaign_save=save)
    application = make_app(manager, headless=True, size=(960, 540))
    application.audio._settings_file = None
    yield application
    application.destroy()


def run(app, frames: int = 30 * 400) -> None:
    for _ in range(frames):
        app.update_frame(1 / 30)
        if app.autoplay is None or app.autoplay.finished:
            return


# ----- the script ----------------------------------------------------------------------------------------------------
def test_every_line_is_spoken_by_the_narrator_and_timed() -> None:
    from ui.story_intro import load_slides
    script = load_script()
    lines = [ln for ch in script["chapters"] for ln in ch["lines"]] + load_slides()
    assert len(lines) >= 20
    for ln in lines:
        assert (VOICE / f"{ln['key']}.ogg").is_file(), ln["key"]
        assert ln["seconds"] > 1.0 and ln["text"].strip()


def test_the_script_explains_every_important_control() -> None:
    script = load_script()
    keys = {k for ch in script["chapters"] for k in ch["keys"]}
    for k in ("W", "A", "S", "D", "Shift", "Ctrl", "Mouse", "Q", "Z", "V", "Wheel", "M", "E", "J", "H", "T", "C",
              "Tab", "K", "P", "Enter", "Esc"):
        assert k in keys and k in KEY_NAMES, k
    words = " ".join(ln["text"].lower() for ch in script["chapters"] for ln in ch["lines"])
    for topic in ("move", "mouse", "map", "terminal", "puzzle", "clue", "hide", "breath", "medical kit", "bleed",
                  "checkpoint", "goal", "exit", "sound", "menu"):
        assert topic in words, topic
    assert SCRIPT_FILE.is_file()


def test_the_story_intro_is_about_a_minute_and_gives_nothing_away() -> None:
    from ui.story_intro import FADE_OUT, load_slides
    slides = load_slides()
    total = sum(sl["seconds"] + 0.15 + FADE_OUT for sl in slides)
    assert 50 <= total <= 70                                       # about one minute
    words = " ".join(sl["text"] + " " + sl["title"] for sl in slides).lower()
    for spoiler in ("voss", "rourke", "vault zero", "alexander"):
        assert spoiler not in words                                # the Professor stays a voice on the radio
    for who in ("emma", "ryan", "sophia", "daniel", "professor"):
        assert who in words                                        # every main character is introduced


def test_the_gameplay_tutorial_is_about_ninety_seconds() -> None:
    from ui.tutorial import TITLE_CARD
    script = load_script()
    speech = sum(ln["seconds"] + 0.35 for ch in script["chapters"] for ln in ch["lines"])
    assert 75 <= speech + TITLE_CARD * len(script["chapters"]) <= 95


def test_subtitles_are_cut_into_short_parts_that_follow_the_voice() -> None:
    text = load_script()["chapters"][0]["lines"][0]["text"]
    parts = subtitle_parts(text)
    assert len(parts) >= 2 and all(len(p) <= 64 for p in parts) and " ".join(parts) == " ".join(text.split())
    assert part_at(text, 0.0, 8.0) == (0, parts[0])
    assert part_at(text, 7.99, 8.0)[1] == parts[-1]
    seen = [part_at(text, t / 10, 8.0)[0] for t in range(80)]
    assert seen == sorted(seen)                                    # parts come in order, never back


# ----- the new-player flow ---------------------------------------------------------------------------------------------
def test_a_new_player_goes_from_the_title_screen_to_the_tutorial_not_the_old_question(app):
    m = app.manager
    m.switch(WelcomeState(m, PATHS))
    m.apply_pending()
    assert not m.profile.intro_seen and m.cinematic_tutorial
    m.handle_action(Action.CONFIRM)
    m.apply_pending()
    assert m.current.state_id is StateId.TUTORIAL
    app.update_frame(1 / 30)                                       # the window starts the tutorial by itself
    tp = app.autoplay
    assert getattr(tp, "is_tutorial", False) and app._tutorial_overlay is not None
    assert app.manager is not m and getattr(app.manager, "tutorial_sandbox", False)  # a throw-away sandbox
    for _ in range(60):
        app.update_frame(1 / 30)
    assert tp.phase == "intro" and tp.slide_index == 0 and tp.subtitle   # the story comes first, on black
    assert "intro_01" in app.audio.voices_played                  # the narrator speaks
    app._advance_key()                                             # Enter (or SKIP STORY): on to the tutorial
    for _ in range(10):
        app.update_frame(1 / 30)
    assert tp.phase == "tutorial" and "STORY INTRO SKIPPED" in tp.log
    assert app.escape() == "tutorial"                              # Escape: skip at any time
    assert app.autoplay is None and app.manager is m
    assert type(m.current).__name__ == "HeadquartersState" and m.profile.intro_seen
    assert app._mode == "menu" and not app.dev_mode                # the main menu, in Player Mode
    m.switch(WelcomeState(m, PATHS))
    m.apply_pending()
    m.handle_action(Action.CONFIRM)                                # a returning player: straight to the menu
    m.apply_pending()
    assert type(m.current).__name__ == "HeadquartersState"


def test_the_whole_tutorial_really_plays_every_mechanic_then_ends_on_the_main_menu(app):
    m = app.manager
    real_save = m.campaign_save.progress
    from core.states import HeadquartersState
    m.switch(HeadquartersState(m, PATHS))
    m.apply_pending()
    app._screen_key = None
    app.refresh()
    labels = [str(b["text"]) for b in app._buttons]
    assert "WATCH TUTORIAL" in labels                              # watch it again from the main menu
    app.watch_tutorial()
    tp = app.autoplay
    tp.pace = 0.05                                                 # short waits (movement and the infected are real)
    lit, subtitles, modes = set(), set(), set()
    for _ in range(30 * 300):
        app.update_frame(1 / 30)
        if tp.finished:
            break
        lit |= {k for k in KEY_NAMES if tp.lit(k)}
        if tp.subtitle:
            subtitles.add(tp.line_key)
        modes.add(app._mode)
    assert tp.finished and tp.ended
    script = load_script()
    assert tp.chapters_shown == [ch["id"] for ch in script["chapters"]]
    from ui.story_intro import load_slides
    assert tp.spoken == [sl["key"] for sl in load_slides()] + [ln["key"] for ch in script["chapters"] for ln in ch["lines"]]
    assert subtitles == set(tp.spoken)                             # every spoken line had a subtitle
    for shown in ("walk", "run", "sneak", "look", "camera", "route", "map", "puzzle", "journal", "noise", "wound",
                  "hide", "treat", "breath", "menu"):
        assert shown in tp.shown, shown                            # each mechanic was played, not only described
    for key in ("W", "A", "S", "D", "Shift", "Ctrl", "Q", "Z", "V", "M", "E", "J", "H", "T", "C", "Tab", "K"):
        assert key in lit, key                                     # its key lit up while it was used
    assert {"briefing", "field"} <= modes and any(mo.startswith("puzzle") or mo == "puzzle" for mo in modes)
    assert tp.puzzles_solved == 1 and tp.restarts == 0
    for _ in range(5):
        app.update_frame(1 / 30)
    assert app._tutorial_overlay._end_shown                        # YOU ARE READY: REPLAY TUTORIAL / CONTINUE
    app._advance_key()                                             # Enter: on to the main menu
    assert app.autoplay is None and type(app.manager.current).__name__ == "HeadquartersState"
    assert app.manager.campaign_save.progress == real_save         # nothing was saved by the tutorial
    assert app.manager.profile.completed_levels("emma") == ()  or not app.manager.profile.completed_levels("emma")


def test_replay_starts_again_from_the_beginning(app):
    app.watch_tutorial()
    first = app.autoplay
    for _ in range(200):
        app.update_frame(1 / 30)
    app.replay_tutorial()
    again = app.autoplay
    assert again is not first and getattr(again, "is_tutorial", False)
    app.update_frame(1 / 30)
    assert again.chapter_index <= 0
    app.skip_tutorial()
    assert app.autoplay is None and type(app.manager.current).__name__ == "HeadquartersState"


def test_the_text_game_finishes_the_tutorial_state_with_enter() -> None:
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign())
    manager.switch(TutorialState(manager, PATHS))
    manager.apply_pending()
    manager.handle_action(Action.CONFIRM)
    manager.apply_pending()
    assert manager.current.state_id is StateId.HEADQUARTERS and manager.profile.intro_seen
