# Phase 2, part 1: the animated first-time tutorial

Date: 7 December 2026. All results are from Linux. Windows was not tested.

## What changed for the player

* **The old question screen is gone.** "Have you played before?" with "First time - show me how it works" and "I have
  played before" no longer exists (`FirstTimeState` and its texts were removed from the player's path).
* **A new player in the 3D game** goes from the title screen straight into the animated tutorial. When it ends, or
  when it is skipped, the player is on the main menu in Player Mode. The Developer Mode switch is in the top-right
  corner, as before. The tutorial is shown once; the profile remembers it.
* **A returning player** goes from the title screen straight to the main menu.
* **One exception, on purpose:** the two automatic text demos (`python main.py --demo` and `--classic --demo`) must
  print exactly what the original game printed (an earlier requirement, checked byte for byte by
  `tests/test_classic_demo_preserved.py`). Only these scripted demos still pass through the old question screen,
  kept as `DemoFirstTimeState`. A player never sees it.
* **The text game** cannot show animation, so a new player there sees the HOW TO PLAY guide, then the main menu.
* **Watch it again:** main menu, **WATCH TUTORIAL** (Player Mode and Developer Mode).
* **Skip:** **Esc** or **SKIP TUTORIAL** at any time.
* **Replay:** **REPLAY** at any time, or **REPLAY TUTORIAL** on the last card.
* **Continue:** **CONTINUE TO MAIN MENU** (or Enter) on the last card.

## How it works

The tutorial is not a pre-recorded film. It is the real game, played by a scripted player:

* It runs on the real level 1.1, on a throw-away sandbox (its own state manager, profile and save, the same way
  Auto-Play does). The real save and profile are not touched. Nothing is saved.
* Everything on screen is the game itself: the briefing, the movement, the doors, the camera views, the map, the
  terminal and its puzzle panel, the journal, a real infected that hears the player, the wound, the locker, the
  treatment, holding the breath, the menu and the Field Guide.
* For the demonstration only, the sandbox cannot end in a game over (being caught is switched off and the blood
  cannot fall below 35%). The infected also stands still for a moment after the bite, so the player can reach the
  locker. The real game is not changed.

## What it teaches (13 steps, about 3 minutes)

| Step | What is shown | Keys lit on the key panel |
|---|---|---|
| 1 Welcome | "HOW TO PLAY" card over the real briefing; how to skip and watch again | Esc |
| 2 The briefing | the route panel is framed: start, checkpoints in order, goal; Enter goes into the level | Enter |
| 3 Move | walking forward, back, left and right; running (loud); sneaking (silent) | W A S D, Shift, Ctrl |
| 4 Look and camera | the camera turns as with the mouse; Q and Z turns; the three views (V); zoom | Mouse, Q, Z, V, Wheel |
| 5 Follow the route | the NEXT arrow is framed; the player walks through the doors to checkpoint 1 | W A S D |
| 6 The map | the full map opens and closes (M); the minimap is framed | M |
| 7 Terminals and puzzles | E at the terminal; the puzzle panel is solved; the journal opens (J); the medical kit | E, J |
| 8 The infected hear you | the player runs; a real infected hears it and comes | Shift, Ctrl |
| 9 Wounds | the infected reaches the player: a wound, bleeding; the blood bar is framed | - |
| 10 Hide | the player runs to a locker and hides (H), treats the wound inside (T), comes out (H) | H, T |
| 11 Hold your breath | an infected hunts the player; C: it loses the player | C |
| 12 Menu and help | the Tab menu opens; the Field Guide opens (K); P pauses | Tab, K, P |
| 13 You are ready | the goal of every level; the last card | - |

## Voice-over and subtitles

* **26 spoken lines, about 140 seconds.** They are in `assets/audio/voice/tut_01.ogg` to `tut_26.ogg`.
* **Voice:** the same voice as the story's narrator: Piper, model `en-us-libritts-high`, LibriTTS speaker 846. The
  lines were made offline with `tools/gen_tutorial_voice.py`. The dataset licence is CC BY 4.0 (see `CREDITS.md`). It
  is a generated voice, not a recorded actor.
* **Subtitles:** each line is shown as a subtitle. Long lines are cut into short parts, and each part is shown while it
  is spoken. The parts are timed from the length of the voice file.
* **Script:** every line, chapter and key is in `data/tutorial_script.json`. To change a line, edit the text and run
  the generator again with `--force`. It also updates the line lengths.

## The look

The tutorial uses the game's dark red and black style:

* thin red rules at the top and bottom of the screen;
* the subtitle band and the step counter, with 13 progress marks;
* a large chapter title that fades in and out at the start of each step;
* the key panel on the right, with key caps that light up when the scripted player presses them;
* a pulsing red box around the part of the screen being explained (YOUR ROUTE, YOUR NEXT GOAL, MINIMAP, BLOOD);
* the "YOU ARE READY" card at the end.

The key panel is hidden on the puzzle screen, so the puzzle's own buttons are not covered.

## Files

* **New:**
  * `ui/tutorial.py` (the director `TutorialPlay` and the overlay `TutorialOverlay`)
  * `data/tutorial_script.json`
  * `assets/audio/voice/tut_*.ogg`
  * `tools/gen_tutorial_voice.py`
  * `scripts/record_tutorial.py` (records the tutorial as an MP4 with its sound)
  * `tests/test_phase2_tutorial.py`
* **Changed:**
  * `core/states.py` (`WelcomeState`, new `TutorialState`; `FirstTimeState` replaced by `DemoFirstTimeState`, used
    only by the automatic text demos)
  * `core/state_manager.py` (`StateId.TUTORIAL` replaces `FIRST_TIME`)
  * `settings.py`
  * `ui/panda_app.py` (start, skip, replay and watch; Esc and Enter; the camera)
  * `ui/menus.py` (WATCH TUTORIAL)
  * `ui/text_ui.py`
  * `ui/demo.py`
* **Tests updated for the removed question:**
  * `tests/test_onboarding.py`
  * `tests/test_story.py`
  * `tests/test_camera_howto_update.py`

## Video

`scripts/record_tutorial.py` records the tutorial exactly as a new player sees it. The sound track is the narrator,
the game's effects, and the music lowered under the voice:

```
MASTERMIND_RENDERER=gl python scripts/record_tutorial.py tutorial.mp4
```

## Test results (Linux, run one after another on the final code)

| Run | Result |
|---|---|
| Software renderer | 1,963 passed |
| GL renderer | 1,963 passed |
| Without Panda3D | 1,735 passed, 20 skipped |
| Auto-Play, Emma | PASS (21 hunts, 0 restarts) |
| Auto-Play, Ryan | PASS (21 hunts, 0 restarts) |

* `tests/test_phase2_tutorial.py` (7 tests) plays the whole tutorial and checks the following:
  * all 13 steps and all 26 lines, each with a subtitle;
  * 15 demonstrations: walk, run, sneak, look, camera, route, map, puzzle, journal, noise, wound, hide, treat, breath
    and menu;
  * 17 keys lit while they were used;
  * the last card, Skip, Replay and WATCH TUTORIAL;
  * the real save is untouched.
* The two automatic demos are still byte for byte the same as the original
  (`tests/test_classic_demo_preserved.py`).
* The tutorial video was recorded with `scripts/record_tutorial.py`: 175 seconds, 26 spoken lines and 132 sound
  effects, in the offscreen GL renderer.
