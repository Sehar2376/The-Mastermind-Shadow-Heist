# Phase 2: required fixes and improvements (8 December 2026)

This work was done on a separate copy of the Phase 2 project. **No story text was changed** (see
`docs/STORY_COMPARISON_V4_vs_PHASE2.md`). The original text (CLI) game, all nine levels, the puzzle answers and the
automatic demos are unchanged.

## 1. Story protection

* All 22 story, level, puzzle and character files are byte-for-byte the Story V4 originals.
* All 97 scenes (1187 lines) are shown in full, in order.
* The full comparison is in `docs/STORY_COMPARISON_V4_vs_PHASE2.md`.
* A new test (`tests/test_story_v4_protected.py`) holds the V4 checksum of every story file, so a future change to the
  story text cannot slip through.
* No story correction was needed, so nothing was restored.

## 2. Video watermarks

Two clips (city smoke, ruins) have an "iStock by Getty Images" mark in the centre of the picture. It was measured on
the clips at 38 to 62 % across and 41 to 59 % down. The videos are not cropped or changed.

* **Story introduction:** on those two clips, the title box (the "THE QUIET LINES" style: black, red rule, amber
  kicker, white title) now sits over the mark and is almost opaque, so the mark does not show. The fire clip has no
  mark; its box stays near the top, as before.
* **Story pages:** a dark box of the same size covers the mark under the story panel.
* The licence warning still applies: these are preview copies and must be replaced with licensed files before a
  public release.

## 3. "A LITTLE EARLIER" (Ryan's route, end of Mission 3)

* This is an intentional flashback in the original V4 story, not a continuity error.
* After the door gives way, the story goes back a few minutes, to Ryan on the corridor side of the door. He dies there
  first, before Emma and Daniel.
* V4's own documents describe it this way. Details and quotes: `docs/STORY_COMPARISON_V4_vs_PHASE2.md`, section 5.
* What was broken was the card itself: its line was not wrapped and ran off the screen, so only half of it could be
  read. It now wraps, and every word is kept.
* Two optional story changes that would make the time jump clearer are listed there. **Neither was made: they need
  your approval.**

## 4. Logic and Technology Chart, and Level Select (Developer Mode)

Both screens were monospace console text. They are now drawn (`ui/dev_screens.py`).

* **Chart, CONNECTIONS tab:** a diagram in three columns: data structures, then the algorithms and logic that use
  them, then where each works in the game. They are joined by coloured curves, with a colour legend and a "built
  with" line.
  * There are 26 links. Each one is stated in the rows' own text, for example "Min-heap: priority queue for Dijkstra
    and A*".
* **Chart, category tabs** (data structures 9, algorithms 7, logic and game AI 6, technology 4): every row is a card
  with its name, cost and where it is used.
  * The words come from `data/tech_chart.json`, which is unchanged.
  * Change tabs by clicking them, or with the Left and Right arrow keys.
* **Level Select:** three mission columns of level tiles, linked in story order (amber arrows between missions).
  * A SELECTED card shows the chosen level.
  * START, PLAY AS and MODE work as before, and so does BACK.
  * Click a tile, or use the arrow keys: Up and Down move within a mission, Left and Right move between missions.
    Enter starts the level.
  * Every level still launches exactly that level; the tests cover all nine.
* The text game (CLI) shows both screens exactly as before.

## 5. The reported error (`IndexError: tuple index out of range`, `ui/autoplay.py` line 236)

* **Root cause:** one story screen object holds several scenes in a row. Auto-Play waited for a line's voice to end
  and then looked up that line again by its number. If the story moved on during the wait, the number belonged to the
  scene before. The story moves on when the player clicks NEXT, presses Enter or uses SKIP STORYLINE.
  * In your case it was line 16 of "If We Get Out", looked up on the one-line card "A LITTLE EARLIER".
  * Title cards also kept the old line number, because only story pages reset it.
* **Fix:**
  * The line is looked up safely: if the number does not fit the current scene, nothing is read.
  * A title card resets the line number.
  * The window's own automatic page turning uses the same safe lookup.
* **Tests:**
  * The exact traceback is reproduced in `tests/test_phase2b_fixes.py`. It failed before the fix and passes after.
  * An end-to-end run of Ryan's whole story in Auto-Play, with a simulated player pressing NEXT and Enter at random
    during the story, finishes without an error. Results are below.

## 6. Field Guide: mouse and keyboard

This item read "Control Field - Guard". I took it to mean the Field Guide (K), which is the controls guide.

* **Mouse:** with the Field Guide open during a level, the 3D view's mouse look stayed on. The cursor was hidden and
  pulled back to the centre of the window every frame, so the guide's buttons could not be clicked. Moving the mouse
  also turned the camera behind the guide.
  * Mouse look is now off while the Field Guide (or the achievements list) is open.
* **Keyboard:** the guide's pages can now be turned with the Left and Right arrows and with Page Up and Page Down.
  Escape and K close it, as before.
* **Also fixed:** since Phase 2, Page Up and Page Down only turned notebook pages and no longer zoomed. They now turn
  the guide's or notebook's page when one is open, and zoom otherwise, as before.
* **Guard Locker keypad:** I also checked the keypad control panel. All 17 of its controls are the only click regions
  on that screen, and none is covered by another frame.

## 7. Tutorial: once per new profile

* The animated tutorial now starts by itself only the first time a new player profile opens the game.
* It is remembered as soon as it starts, in `save/profile.json`. Before, it was remembered only when finished or
  skipped, so closing the window during it, or an error, made it start again on the next launch.
* To watch it again at any time, use **WATCH TUTORIAL** on the main menu.
* Tested with a real profile file in three cases: skip, close the window, and watch to the end. In each case the
  second launch goes straight to the main menu, and WATCH TUTORIAL still plays it.

## Smaller fixes found while checking

* Story pages: the small red "MASTERMIND: SHADOW HEIST" line at the top left now has a dark box behind it, so it reads
  over the video.
* Level Select heading: "LEVELSELECT" now reads "LEVEL SELECT".
* Level Select: the "Level x selected" pop-up was removed. It covered the Player and Developer mode switch, and the
  SELECTED card now shows the choice.

## Files

* **New:**
  * `ui/dev_screens.py`
  * `tests/test_phase2b_fixes.py`
  * `tests/test_phase2b_tutorial_once.py`
  * `tests/test_story_v4_protected.py`
  * `docs/STORY_COMPARISON_V4_vs_PHASE2.md`
  * this report
* **Changed:**
  * `ui/autoplay.py`
  * `ui/panda_app.py`
  * `ui/transitions.py`
  * `ui/video_backdrop.py`
  * `ui/story_intro.py`
* **Not changed:** the story files, `core/`, `story/`, `puzzles/`, `world/` and the text game (`ui/text_ui.py`).

## Test results (Linux, this copy). Windows was not tested.

Run one after another on the final code:

| Run | Result |
|---|---|
| Software renderer (`pytest`, whole suite) | 2018 passed |
| OpenGL renderer (`MASTERMIND_RENDERER=gl`, whole suite) | 2018 passed |
| Without Panda3D (whole suite) | 1759 passed, 33 skipped |
| `autoplay_check` Emma | PASS (0 restarts) |
| `autoplay_check` Ryan | PASS (0 restarts) |
| `--demo` and `--classic --demo` | the same output as before these fixes (11,047 and 470 lines, compared byte for byte) |
| Ryan's whole story in Auto-Play with random NEXT and Enter presses (the reported crash) | before the fix: `IndexError` at `ui/autoplay.py` line 236 (the same traceback as the screenshot); after: finished, 194 presses |

* **The one failure:** the first run without Panda3D had 1 failure in a new test, which imported the 3D window without
  checking that Panda3D is installed. That test was fixed to skip when Panda3D is missing (a test change only).
* **Re-runs after that change:** the whole no-Panda3D suite, plus the changed test files with both renderers (36 and 14
  passed).

**Videos:** the intro (63.8 s) and the tutorial (97.1 s) were recorded again with these fixes (`docs/mastermind_intro.mp4`,
`docs/mastermind_tutorial.mp4`). In the intro, the watermark is covered on the smoke and ruins slides.

## Addendum: flashback clips

Sehar supplied five clips for the flashbacks. Nine scenes now play their own clip behind the story text. The clip is
chosen by the scene's title in the V4 files (`SCENE_CLIPS` in `ui/video_backdrop.py`), so no story file changed.

| Scene | Clip |
|---|---|
| The Message (Emma at her brother's bedside in the care home) | hospital ward |
| The Kindest Voice (the same care home corridor and phone call) | hospital ward |
| The Wall (Sector 6 after midnight: the Professor recruits Ryan) | dark street |
| The Remembered (Sector 6, the first week of the quarantine) | dark street |
| LOG 311 - Dr. Rourke's Testimony (the doctor's recording) | laboratory |
| The Invoice and The Month I Waited (the newsroom at night) | dark office |
| Load-Bearing (Leah's flat) and If We Get Out (dinner plans for after) | warm home |

* All other scenes keep the clips they had.
* The three iStock clips carry a watermark. A dark box covers it, as for the other clips.
* Licence: see `CREDITS.md`. None of these clips is cleared for commercial use.
* Tests: every listed title exists in the V4 story, and every clip file exists (`tests/test_phase2b_fixes.py`).

Tests after the flashback clips (Linux; Windows not tested):

| Run | Result |
|---|---|
| Software renderer, whole suite | 2020 passed |
| Without Panda3D, whole suite | 1761 passed, 33 skipped |
| OpenGL renderer: the GUI, story-protection and classic-demo files | 68 passed |
