# Mastermind: Shadow Heist — Phase 4 final report (29 November 2026)

Build: `Mastermind_Shadow_Heist_Phase4_FINAL.zip`, made from a fresh copy of the v3 development copy.
The original project, the original upload, the v3 copy and GitHub were not modified. There were no commits, pushes,
publications or deletions.

All testing ran on Linux (Python 3.13, Panda3D 1.10.16 with the software renderer, offscreen).
**Windows has NOT been tested. A real GPU / on-screen window has NOT been tested.** Do not treat the build as
Windows-verified until it has been run on Windows.

## 1. What Phase 4 delivers

| # | Item | Status |
|---|------|--------|
| 1 | Fresh copy + v3 baseline (protected-file checksums, level-layout hashes) | Done |
| 2 | Asset licence manifest + credits | Done (findings documented; **no asset is commercially cleared**) |
| 3 | Environment improvements | Done |
| 4 | 31 graphical puzzle interfaces (23 dedicated panels + 8 styled password terminals) | Done |
| 5 | Group progression: followers in 3D + group pictures on story pages | Done |
| 6 | Hollow Syndrome as 4 stage cards | Done |
| 7 | Auto-Play demo (Emma and Ryan), Pause / Resume / Exit | Done — read the limitation in section 4 |
| 8 | Final regression testing | Done (section 3) |
| 9 | ZIP + fresh-extraction test | Done (section 6) |
| 10 | Final round: buttons, typing, Escape, puzzle Complete/Back, pause menu, developer level select | Done (`PHASE4_NAVIGATION_INPUT_REPORT.md`, `PHASE4_DEVMODE_REPORT.md`) |
| 11 | 3D AI audit | Done, audit only, no AI changes (`PHASE4_3D_AI_AUDIT.md`) |
| 12 | Mid-level save (solved puzzles inside an unfinished level) | **NOT done**: changes the save format, needs approval (section 4) |

### 1.1 Environment (`ui/room_skin.py`, `ui/field_view.py`)
- **Doorways:** model wall triangles in door bands are cut away (numpy, per triangle). For example, 1.1 Guard Post
  removes 3,429 doorway triangles.
- **Walking lanes (Option A):** small model furniture pieces (< 1.3 tiles) on the lanes between entries, terminals,
  the exit and notes folders are hidden. Purely visual.
- **Camera cut-away:** each room model is split into floor and upper parts. The upper part is clipped by a plane
  that moves with the camera, so walls between the camera and the player are cut.
- **Even scale:** `underground_entrance` and `fairy_hostel` are scaled by the same factor in X and Y.
- **Server room:** untextured parts get the wall texture, and the floor gets the floor texture.
- **Unchanged:** grid, collisions, doors, AI and patrols. The v3 hash test proves this for all 9 levels.
- **New optional dependency:** `numpy`. Without it, the carving is skipped and the game still runs.

### 1.2 Puzzle interfaces (`ui/puzzle_ui.py`)
Each panel only builds the existing answer text. The answer is then submitted exactly like a typed answer.
Answers, clues, scoring, attempts, dependencies and progression are unchanged.

| Panel | Count | Puzzles | Answer format |
|-------|-------|---------|---------------|
| Keypad | 6 | p11_guard, p12_desk, p13_cabinet, p21_storage, p23_office, p32_cells | `472` |
| Wire board | 3 | p11_generator, p12_junction, p33_circuit | `red:a blue:b` |
| Symbol tiles | 3 | p12_symbols, p22_chambers, p23_wall | `moon star sun eye` |
| Mixing station | 2 | p13_lab, p33_chem | `alpha=1 beta=7 gamma=2` |
| Gear dials | 1 | p21_gears | `5 4 0` |
| Order cards | 7 | p22_vents, p23_recordings, p31_a, p31_b, p31_c, p32_docs, p33_memory | `v3 v1 v2` |
| Cipher wheel | 1 | p31_cipher | `shelf order` |
| Password terminal | 8 | p11_records, p13_archive, p21_barracks, p22_terminal, p23_computer, p31_index, p32_terminals, p33_password | typed |

- The password terminal shows typed characters in slots. It never shows letters as buttons, so it gives nothing away.
- The answer box, SUBMIT, HINT and CLUES buttons are unchanged. Typing still works for every puzzle.

### 1.3 Group
- **3D:** companions of the mission walk behind the lead along the lead's exact path, as visual-only models:
  - M1: Emma + Ryan;
  - M2: + Sophia;
  - M3: + Daniel.

  They are not part of the simulation, the AI, collisions or the save. A test proves that the simulation is identical
  with and without them.
- **Story pages:** a group picture of the mission team, with the lead first, appears behind present-day dialogue pages.
  It never appears on flashback, audio-log, narration, card or syndrome pages. The pictures
  (`assets/ui/group_*.png`) are own-work renders of the existing models.

### 1.4 Hollow Syndrome
The file panel and the story page show 4 stage cards (Fog, Flat, Drift, Hollowing). Every word on the cards comes from
`syndrome.json`, and a test checks the text exactly.

### 1.5 Auto-Play (`ui/autoplay.py`)
- **Start:** on the HQ screen of the 3D window, click **WATCH THE STORY (AUTO-PLAY): EMMA** or **... RYAN**.
- **What it plays:** every story page, line by line. It waits for each voice to end, or for reading time. It plays music
  and sound effects, and it plays all 9 levels and the ending.
- **How it moves:** it holds the movement keys along grid paths. It never teleports: the largest move in one frame is
  0.141 tiles. It walks through the doors, enters every room, and uses terminals with E. It solves all 31 puzzles by
  pressing the panel controls, then SUBMIT. It walks to the exit and uses it.
- **Pause / Resume:** button or F11. Pausing also freezes the level clock.
- **Exit:** button or F12. Exit returns to the real HQ.
- **Saves:** it runs on its own state manager with an in-memory save and profile. The real save and profile are never
  read or written. A test proves this with files on disk.

## 2. Protection (unchanged by Phase 4)
- **Byte-identical:**
  - all 32 music/SFX files;
  - all 728 files in the voice folder, including the unused `c26b12736d462ccb.ogg`;
  - `scripts/make_audio.py` and `ui/audio.py`.

  `tests/test_phase4_protection.py` checks all 762 checksums against the v3 baseline: **pass**.
- **Level layouts:** grid rows, doors, start, exit, terminals, rooms and patrol routes of all 9 levels hash identically
  to v3: **pass**.
- **Narrator 846:** not used, and still pending your review. The narrator lines use the existing recordings.
- **Voice polish:** not done (not approved).
- **Radio voice:** the Professor's radio-filtered voice in the two approved flashbacks is unchanged.
- **Assets:** no asset was replaced, and no code-made prop stand-in was added (neither was approved).

## 3. Test results (exact)

### 3.1 Test suites
| Suite | Collected | Passed | Skipped | Failed |
|-------|-----------|--------|---------|--------|
| With Panda3D (`venv_p3d`, Python 3.13) | 1767 | **1767** | 0 | 0 |
| Without Panda3D (`venv_nop`) | 1669 | **1665** | 9 | 0 |

- **Phase 4 tests added:** 132 in total.
  - `test_phase4_protection.py`: 2.
  - `test_phase4_puzzle_ui.py`: 66 (31 solve + 31 wrong-answer + 4 others).
  - `test_phase4_gui.py`: 13, including both full Auto-Play campaigns.
  - `test_phase4_navigation.py`: 51, including Back/Complete for all 31 puzzles, M1/M2/M3 and all 9 levels.
- **Why the no-Panda3D counts do not add up:** 5 test files skip at import (`test_graphics`, `test_gui_campaign`,
  `test_panda3d`, `test_phase4_gui`, `test_phase4_navigation`). Pytest reports them as skipped but does not collect
  their 102 tests (1767 − 1665). The other 4 skips are single tests that need Panda3D. **Uncollected:** 0 in the Panda3D
  run; 102 in the run without Panda3D, all in those 5 files.
- **Kinds of test:**
  - headless logic tests (both runs);
  - automated gameplay in the real Panda3D window, offscreen with the software renderer (Panda3D run, `tour_gui.py`,
    `autoplay_check.py`);
  - a launch of `main.py --graphical --headless` (runs without error until stopped after 20 s).

  No on-screen GPU or Windows tests were run.

### 3.2 All 31 puzzles
- **Each panel's solution:** for every puzzle, the panel's control presses build exactly `solution()`, and submitting it
  solves the puzzle (31/31).
- **Wrong answers:** a well-formed wrong panel answer costs exactly one attempt (31/31).
- **In the window:** a wrong answer is shown on screen (WRONG, attempts left).

### 3.3 Both campaigns (`scripts/tour_gui.py`, offscreen)
| | Emma (1280×720) | Ryan (1920×1080) |
|---|---|---|
| Levels cleared | 9/9 | 9/9 |
| Puzzles solved in the window | 31/31 | 31/31 |
| Lines shown / voiced | 717 / 699 | 750 / 726 |
| Missing voices | 0 | 0 |
| Subtitle mismatches | 0 | 0 |
| Speaker mismatches | 0 | 0 |
| Radio voice before the reveal / reveal in 3.3 | yes / yes | yes / yes |
| Map, journal | OK, OK | OK, OK |
| Automatic doors opened | 51 | 51 |
| Errors | none | none |
| **Result** | **PASS** | **PASS** |

- **Continue:** after 2 levels, Continue resumes at 2.1 from the save: PASS.
- **Chapter Select:** 1.1–1.3 can be replayed and 2.1 can be continued. The save is unchanged after a replay: PASS.

### 3.4 Auto-Play (`scripts/autoplay_check.py` and tests)
| | Emma | Ryan |
|---|---|---|
| Levels | 9/9 (1.1 → 3.3), story back to HQ | 9/9, story back to HQ |
| Puzzles solved with the panels | 31/31 | 31/31 |
| Largest move in one frame | 0.141 tiles (no teleport) | 0.141 tiles |
| Restarts | 0 | 0 |
| Real save / profile | untouched | untouched |

- **Pause:** the player and the clock stay frozen.
- **Resume:** movement continues.
- **Exit:** returns to the real HQ, and save/profile files on disk are byte-identical.

All three pass in `test_autoplay_pause_resume_exit_and_the_real_save_is_untouched`.

Waits were shortened (`pace=0.02`) for the test. Movement ran at normal game speed.

### 3.5 Real save and profile files
- In the build folder, `save/` did not exist before testing and does not exist after it. No test or demo wrote there.
- The tests use temporary or in-memory files. The Auto-Play test checks real files on disk before and after.

### 3.6 Classic Mode smoke test
- `python main.py --classic --demo --no-log`: exit 0, final score 100/100.
- `python main.py --demo --no-log` (text story): exit 0.

### 3.7 Audio
`scripts/check_audio_controls.py` with real OpenAL: PASS.
- Only one voice plays at a time.
- The narration and dialogue sliders change the output level.

### 3.8 Screenshots
`docs/phase4_screenshots/` contains:
- the HQ Auto-Play buttons;
- Auto-Play paused;
- the followers in 3D;
- a group story page;
- the syndrome cards;
- 9 puzzle panels;
- 4 environment views.

### 3.9 Fresh extraction
The ZIP was extracted into a new empty folder. Both suites and `scripts/autoplay_check.py` were run there.
The results are in section 6.

## 4. Known limitations and unfinished items (honest list)
1. **Auto-Play does not sneak past the infected by itself.** The infected stay visible and keep their normal patrol
   routes and animations, but in the Auto-Play run only they do not notice the demo player (`AutoPlay.shield`).
   - **Why:** a scripted robot cannot sneak reliably. Level 1.1 has a patrol that ends next to the exit, and the
     robot was caught again and again.
   - **Scope:** the real game is not affected.
   - **Remaining work:** a stealth planner that predicts patrols (time-based path planning), about 1–2 days.
2. **Windows: not tested. Real GPU / on-screen window: not tested.** Only Linux and the offscreen software renderer
   were used. In offscreen software rendering some characters show white or black when many textures are loaded. This
   is a known limit of the software renderer, not seen in real-GPU use, and it is unverified on a GPU.
3. **Puzzle screen text area:** with a control panel, the puzzle text area is shorter. Long puzzle texts are shortened
   at the end ("the rest is in the text game"), usually the clue file listing. The CLUES FOUND button still shows the
   clues in full. Newest messages (wrong answer, hint) are placed on top so they are never cut.
4. **Followers:**
   - they walk the lead's own path, so they can pass through an automatic door after it has closed (visual only);
   - they are not shown in the 2D map.
5. **Group pictures:** Emma's and Ryan's idle animation is a stiff A-pose, so the renders show that pose.
6. **Licences:**
   - **not usable commercially:** electrical_control_room (CC BY-NC), the Silent Hill rooms and textures, the
     resident_evil_safe, the Sophia/Daniel fan models and the Professor model;
   - **unresolved:** horror_stairway, the sci-fi storage author, and 12 props (including the safe and the keycard);
   - **details:** `docs/LICENCE_FINDINGS.md` and `assets/manifest.json`;
   - **status:** nothing is commercially cleared. No replacement was made (not approved).
7. **Narrator 846:** pending your review, not used.
8. **Voice polish:** not done (not approved).
9. **Mid-level save is not implemented.** The campaign is saved automatically at the end of each story level, and
   **PROGRESS SAVED** now appears on screen. Continue restores the start of the next level. Puzzles solved inside an
   unfinished level are not saved. This is the v3 design.
   - **Remaining work:** extend the save format, `FieldState` restore, a Save button with an overwrite confirmation,
     and tests. About half a day, after your approval.
10. **P key during Auto-Play:** P is the game's own pause key. During Auto-Play, use F11 or the button. P only freezes
   the level, not the robot.

## 5. Files changed or added in Phase 4
- **New:**
  - `ui/room_skin.py`, `ui/puzzle_ui.py`, `ui/autoplay.py`;
  - `tools/level_hash.py`, `scripts/autoplay_check.py`;
  - `tests/test_phase4_*.py`, `tests/data/protected_sha256.txt`, `tests/data/v3_level_hashes.json`;
  - `assets/ui/group_*.png`;
  - `docs/LICENCE_FINDINGS.md`, `docs/PHASE4_FINAL_REPORT.md`, `docs/PHASE4_NAVIGATION_INPUT_REPORT.md`,
    `docs/PHASE4_DEVMODE_REPORT.md`, `docs/PHASE4_3D_AI_AUDIT.md`, `docs/PHASE4_FILE_INVENTORY.md`,
    `DEMO_GUIDE.md`, `docs/phase4_screenshots/`;
  - `tests/test_phase4_navigation.py`.
- **Changed:**
  - `ui/panda_app.py` (Phase 4 features + navigation/input fixes), `ui/field_view.py`;
  - `assets/manifest.json` (licence fields);
  - `CREDITS.md`, `README.md` (launch section);
  - `requirements.txt`, `requirements-3d.txt` (numpy).
- **Not changed:**
  - all game logic (`core/`, `world/`, `puzzles/`, `story/`, `persistence/`, `mission/`);
  - story data;
  - all audio, `scripts/make_audio.py` and `ui/audio.py`.

## 6. Fresh-extraction test (final ZIP)
The final ZIP was extracted into a new empty folder (`/tmp/p4fresh`). The extracted tree is byte-identical to the build
folder (`diff -r`, caches excluded). The ZIP holds 1105 files and includes `.gitignore` and the `.gitkeep` files.

These checks were run from the extracted folder:

| Check | Result |
|-------|--------|
| Suite with Panda3D | 1767 collected, **1767 passed**, 0 skipped, 0 failed, 0 uncollected |
| Suite without Panda3D | 1669 collected, **1665 passed**, 9 skipped, 0 failed; 102 tests uncollected (5 Panda3D-only files skipped at import) |
| Protection (762 checksums) + grid/door/patrol hashes vs v3 | pass (part of both suites) |
| `scripts/autoplay_check.py emma` / `ryan` | PASS / PASS: 9 levels, 31 puzzles, max move 0.141 tiles/frame, back at real HQ, save/profile untouched |
| `python main.py --classic --demo --no-log` (Classic Mode) | exit 0 |
| `python main.py --demo --no-log` (text story) | exit 0 |
| `python main.py --graphical --headless` (3D launch) | ran without error until stopped after 20 s (exit 124 from `timeout`), no traceback |
| `save/` after all runs | does not exist (nothing written) |

Run from the build folder after the final code change: `tour_gui.py`, both campaigns, PASS. Emma: 31 puzzles, 717
lines, 0 missing voices. Ryan: 31 puzzles, 750 lines, 0 missing voices.

**Not run:** Windows, an on-screen GPU window, or a human play-through.

After this test, only this section of the report was written. The ZIP was rebuilt with it, and the new ZIP was extracted
and checked again: byte-identical tree, and the suite without Panda3D passed.
