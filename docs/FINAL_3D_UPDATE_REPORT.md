# Final 3D Gameplay Improvements: Change Report and Test Results

**Date:** 5 December 2026
**Source:** the latest delivered `mastermind_shadow_heist_zombie_update.zip` (the build with the Windows portrait fix),
copied to a separate working folder. No earlier delivery was changed. Nothing was committed or pushed.

## 1. Classic demo preserved
- **Inspection.** `--classic --demo` already printed exactly the original game's output. `--demo` differed by one line:
  the "Characters" menu entry added in Delivery A, so the demo's final menu showed "8. Characters / 9. Exit" instead of
  the original "7. Exit / 8. Exit" numbering.
- **Fix.** The automatic `--demo` keeps its original menu (no Characters entry, only while the demo runs). The real text
  game and the 3D game still have Characters. One line in `main.py` (`manager.demo_mode`) and one check in
  `core/states.py`.
- **Proof.** The screen output (stdout) of both commands is byte-for-byte identical to the **original project** (the
  untouched first version):

  | Command | SHA-256 of the output |
  |---|---|
  | `--demo` | `ebb22a6aa6a0bb650044131c22d120fed9663cf135e6bd0c9023740f870f5730` |
  | `--classic --demo` | `1a4e45ead179e05e9087d0da75ccfd461e8b92c4191dcf6b3694ca656c541fd9` |

  `tests/test_classic_demo_preserved.py` runs both commands and checks these exact hashes, so any future change that
  alters a demo fails the tests.

## 2. Zombie visibility and warnings

This is presentation only, plus the one requested speed change. The AI's behaviour (patrol, investigate, chase,
search, attack, the screamer's scream) is untouched.
- **Zombie symbol on the minimap.** Each visible infected keeps its type-coloured diamond (red Normal, orange Fast,
  purple Strong, yellow Screamer) and now also shows a small zombie head on top. It is shown only inside rooms already
  found or on tiles already seen, as before (fog of war).
- **Early warning** (`FieldState.threats()`). An infected the player can know about within 8 tiles (about 13 m)
  triggers the warning. "Know about" means it is inside a room already found, or in plain line of sight. The warning
  shows:
  - a red chevron at the screen edge pointing at it, turning with the camera;
  - a line such as `! FAST INFECTED IS COMING CLOSER - AHEAD-LEFT, 9 m`, or `NEARBY`, or `IS HUNTING YOU`, with
    `(+N more)`;
  - a pulsing red ring on the floor under it;
  - a yellow pulsing ring around its symbol on the minimap;
  - a soft growl the first time it comes in range (at most every 3 s, once per infected per 12 s).
- **No x-ray.** Infected in rooms not found yet and out of sight are never listed, ringed or shown (tested).
- **Speed.** Every infected moves 10% slower (`ENEMY_SPEED_SCALE = 0.90`, the same for all states and all types).
  The type differences stay: Fast > Normal > Strong, and the Screamer is stationary. A hunting Normal infected is still
  faster than walking. A Fast one is still slower than running, so escape stays possible but not free.
- The Delivery B WARNING banner and the heartbeat vignette are unchanged.

## 3. Camera
- **Default view.** The camera now sits behind and above the character (up to 1.60, just under the ceiling beams), at
  distance 3.0 and pitch 28°. It is mostly centred (a small shoulder offset). It looks at the floor ahead of the
  player, so the whole character and the floor ahead are in view (tested by projection).
- **In tight rooms:**
  - If a wall pulls the camera in, it tilts just enough to keep the feet in view, but never so much that the head
    leaves the view.
  - Backed against a wall, it tries a diagonal position behind the player.
  - Close in, it comes down toward shoulder height instead of looking straight down at the head.
- **Collision.**
  - The level grid, as before: walls and closed doors.
  - New: room-model furniture and inner walls at camera height, measured lazily (half a tile at a time, only where the
    camera goes, then remembered).
  - Inside low room models with roof parts, the camera stays under them.
- **Kept:**
  - V cycles third person → eagle eye → first person.
  - Mouse look, wheel / `+` `-` zoom across all three views, brightness, and smooth movement are unchanged.

## 4. Unchanged content

These are untouched: story, dialogue, characters, models, assets, missions, the 9 levels, puzzles, clues, maps, doors,
room layouts, patrol routes, audio, voices, music, sound effects, save/load, DSA code and scoring. **No file under
`assets/` or `data/` changed.** The protected-file tests pass (789 hashes).

## 5. Files changed (compared with the previous delivered ZIP)

**Modified code (11):**
- `main.py`
- `settings.py`
- `core/states.py`, `core/field_states.py`
- `world/enemy.py`
- `ui/field_view.py`, `ui/map_view.py`, `ui/menus.py`, `ui/panda_app.py`
- `scripts/readme_screenshots.py`
- `tests/test_panda3d.py` and `tests/test_zombie_update_gui.py` (camera-mode expectations)

**Modified documentation:**
- `README.md`
- `docs/screenshots/*.jpg` (all 33 re-captured with the new camera and warnings)

**Added:**
- `tests/test_classic_demo_preserved.py`, `tests/test_final_3d_update.py`, `tests/test_final_3d_update_gui.py`
- `docs/screenshots/28b_first_person_view.jpg`, `docs/screenshots/33_zombie_early_warning.jpg`
- `docs/FINAL_3D_UPDATE_REPORT.md`

**Removed:** none.

## 6. Test results (all on Linux)

| Check | Result (Linux) |
|---|---|
| `python main.py --demo` | exit 0, output identical to the original game |
| `python main.py --classic --demo` | exit 0, output identical to the original game |
| Full suite with Panda3D, software renderer | **1903 passed** |
| Full suite with Panda3D, OpenGL + shaders (Mesa llvmpipe) | **1903 passed** |
| Full suite without Panda3D | **1735 passed**, 14 skipped (window tests) |
| Auto-Play, all 9 levels, Emma | **PASS**, 0 restarts |
| Auto-Play, all 9 levels, Ryan | **PASS**, 0 restarts |
| GUI tour, lead 1 and lead 2 | PASS |
| Real on-screen window (Xvfb + Mesa OpenGL): opening → intro → menu → Characters (←/→) → Chapters → New Game confirmation → Continue → level, WASD, zoom, all 3 camera views, 200 frames | No errors (crash-guard log empty) |
| README: 35 screenshots, every link exists and opens | Pass |
| Fresh extraction of the final ZIP, both suites | See the delivery message |

**Windows:** this build has **not** been run on Windows or on real GPU hardware. Only the Linux results above were
measured. The earlier Windows texture-path fix (Filename.fromOsSpecific) is kept, and a test guards it.
