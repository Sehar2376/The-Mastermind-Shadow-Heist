# Delivery B: Full 3D Upgrade (Change Report and Test Results)

**Date:** 4 December 2026
**Source:** the accepted Delivery A build (`mastermind_shadow_heist_delivery_A.zip`, sha256 `5b2cc6e6...742fdd`).
**Working copy:** a separate copy. Delivery A, the uploaded zombie-update ZIP and the earlier work folders were not
modified.
**Deliverable:** `mastermind_shadow_heist_zombie_update.zip`. Nothing was committed or pushed.

## 1. What was built

### 1.1 Third-person 3D exploration
- **Camera.** The default is an over-the-shoulder camera. It sits behind the player, slightly to the right, and follows
  smoothly with an exponential ease.
  - **Mouse look.** The pitch is clamped between looking a little up and looking down. Mouse look only runs while you
    walk a level. Pausing, puzzles, the journal, the map, pop-ups, settings and Auto-Play all release the cursor, and
    holding Alt frees it too.
  - **Movement** is relative to the view, the same mapping as before, so WASD stays consistent.
- **Wall collision.** The camera never enters a wall or a closed door. It ray-marches the grid with a safety margin. In
  narrow corridors the shoulder offset shrinks first; if that is not enough, the camera slides in front of the wall.
  This is tested at 8 angles from walkable tiles across all levels.
- **Overhead view.** The classic overhead camera is still available (**V**, or Settings → CAMERA). In that view the
  ceiling is hidden and the cut-away plane is used, as before.
- **Proportions.** Characters are drawn at real proportion to the rooms: about 1.1 tiles tall, where a tile is about
  1.6 m. The ceiling is 1.78 tiles and doors are 1.30. Infected, companions and clip offsets are scaled the same way.
- **Auto-Play.** It keeps driving grid directions. The camera swings behind the walking player.

### 1.2 Modelled facility (`ui/architecture.py`)

This is not taller grid walls. Real meshes are built around the grid, and the grid itself is unchanged (tested on all 9
levels).
- **Walls** go up to the ceiling, with a wainscot panel, baseboard, chair rail, cornice and pilasters. A few room walls
  have air vents with slats.
- **Ceilings** cover every walkable tile, with cross beams in corridors.
- **Corridor services:**
  - two pipes with brackets (some rusted);
  - a cable tray;
  - yellow floor edge stripes;
  - a recessed light fitting every 3 tiles, about a third of them emergency red.
- **Doors** have a frame (posts, a header with hazard stripes, a status lamp that is red when closed and green when open)
  and **two leaves that slide apart into the walls** with an eased motion.
- **Meshes** are merged into a few nodes with 32-bit indices, so large levels do not overflow (tested). Wall winding
  faces the walkable side (tested).
- **Room models.** The approved room models, terminals, props, notes folders, hiding lockers and the exit door stay as
  they were.

### 1.3 Lighting, shadows, fog, atmosphere
- **Shader pipeline** (`ui/render_pipeline.py`, panda3d-simplepbr, BSD-3). When the renderer runs GLSL, it provides:
  - per-pixel PBR lighting of the glTF materials;
  - shadow maps from the **flashlight** (F);
  - exponential fog;
  - filmic tone mapping.
- **Fallback.** Without GLSL or without the package, the fixed-function lighting is used. The game is unchanged apart
  from how it looks. Settings shows which mode is running, and `MASTERMIND_SHADERS=0` forces the fallback.
- **Light budget.** The ceiling lights form a pool. The 5 nearest lights are switched on, plus the flashlight, a soft fill
  lamp and the exit light. This keeps the shader within its 8-light limit and the frame cost flat.
- **Flicker.** About one fitting in five is a dying tube; the others hum softly.
- **Dust** drifts in the light around the player.
- **Overhead view** gets more fill light.

### 1.4 Characters and infected
- **Characters.** The approved models, faces, outfits and animations are unchanged, and the Delivery A material fix is
  kept.
- **Followers.** Companions that come too close to the shoulder camera fade out of view, so they never block it.
- **Infected.** The existing simulation drives patrol, investigate, chase, search and attack. This is unchanged and
  re-tested in 3D, including the hiding-spot "search, then patrol" behaviour.

### 1.5 Horror additions (`ui/horror_fx.py`; reference images used only as mood inspiration)

Every picture is generated in code, and all of it is presentation only.
- **WARNING banner.** A glitching red WARNING between red bars, with scan lines and "IT HAS SEEN YOU - RUN, HIDE (H) OR
  HOLD YOUR BREATH (C)". It shows when an infected starts to chase, with at most one every 10 seconds.
- **Heartbeat vignette.** Red screen edges pulse while you are hunted, faster and stronger when the hunter is closer.
  They stay red while you bleed.
- **Figures in the fog.**
  - Rarely, a dark silhouette with glowing red eyes stands 5 to 9 tiles ahead in a corridor.
  - It fades when you come within 4.5 tiles or after 4 seconds.
  - There are at most 4 per level, none in the first 20 seconds, and never near an infected or in a room.
  - It never moves, attacks, blocks or shows on the map (tested).
- **Hands on glass.** Smeared hands pressed against glass appear on the CAUGHT and YOU BLED OUT screens.
- **Switch off.** Settings → **SCARE EFFECTS ON/OFF** turns all of them off.

### 1.6 Opening and ending animations (`ui/cinematics.py`)

Both are rendered live from a procedural city. They are skippable and change no game state.
- **Opening** (about 16 s, when the 3D game starts):
  - a low flight down the main street of a ruined city under a blood-red sky;
  - burning windows, rising smoke columns, embers and fires that light the street;
  - dark figures in the fog;
  - the title and the story's own tagline.
- **Ending** (about 21 s, once, after THE END, before the main menu): the world falls.
  - Every building collapses in turn, sinking and toppling.
  - Explosion flashes with real lights; shockwave rings cross the ground; the camera shakes.
  - The sky burns white, then black.
  - The text is the story's own last words: "HUMANITY HAS FALLEN." / "THE END."
- **When they play.** Cinematics play in a real window only. Headless test runs call them directly.
  `MASTERMIND_SKIP_OPENING=1` skips the opening.

### 1.7 README and screenshots
- A new, spoiler-free `README.md` with:
  - overview, features, story, characters, missions;
  - gameplay, requirements, installation, launch, controls;
  - technologies, structure, tests, credits and licences;
  - troubleshooting and known limitations;
  - a screenshot gallery.
- The old README is kept as `docs/README_PREVIOUS.md`.
- **34 screenshots** in `docs/screenshots/`, all frames rendered by the game itself (`scripts/readme_screenshots.py`).
  They were rendered offscreen with real OpenGL and the full shader pipeline (Mesa llvmpipe), except the text-mode
  picture, which is the text game's real screen output drawn into an image. Every README image link was checked to
  exist and to open.

### 1.8 Update (5 Dec 2026): the window must not close
Reported: on the user's PC the 3D window closed when opening **Characters** and when a level started. This could not be
reproduced here. The same steps were clicked through the real game in an on-screen window (X11 + Mesa OpenGL with the
shader pipeline) and on both test renderers with no error, so the cause is most likely specific to that PC's Windows
graphics driver. Protection added (`ui/crash_guard.py`):
- **The game loop recovers from errors.** A Python error in a frame, button or key is written to `save/last_error.txt`
  and the log. The player gets a "SOMETHING WENT WRONG" message and returns to the main menu, and the save is untouched.
  Only five errors within 8 seconds stop the game.
- **Automatic graphics safe mode.** If a 3D session ends without closing normally (a driver crash leaves no Python
  error), the next start turns the shader pipeline off by itself and says so.
- **Manual safe mode.** Settings → **GRAPHICS: FULL / SAFE MODE** (applies at the next start), the new
  **`RUN_GAME_3D_SAFE.bat`**, or `MASTERMIND_SHADERS=0`.
- **Characters screen fallback.** If the 3D model view cannot be made, the portrait is shown instead.
- **Clean shutdown.** A destroyed window removes its frame task.
- New tests: `tests/test_crash_guard.py` (3). The full suites now have **1885 tests** with Panda3D (both renderers) and
  **1727 passed, 13 skipped** without Panda3D. Auto-Play passes for Emma and Ryan.

### 1.9 Update (5 Dec 2026, second report)

Reported: a "SOMETHING WENT WRONG" message, a big yellow ball, the camera stuck in one view, too dark, and small
text that is hard to read.
- **Error details on screen.** The error pop-up has **SHOW DETAILS**, which shows the error and the game code lines that
  led to it, so a screenshot is enough to find the cause.
- **Yellow ball.** Two possible causes, and both are handled:
  - The flashlight beam, a bright disc on near walls. The flashlight is now **off at the start**, dimmer and with a
    soft edge.
  - Panda3D's yellow placeholder ball, used when the 3D models do not load. The game now detects this, says why in a
    pop-up, and saves the reason to `save/last_error.txt`. The usual cause is panda3d-gltf missing from the Python
    that runs the game.
- **Three camera views with one zoom.**
  - **V** cycles third person → eagle eye (overhead) → first person.
  - The **mouse wheel**, **+ / -** or **Page Up / Page Down** zoom smoothly, from first person through third person up
    to the eagle-eye view.
  - The default third-person camera is farther back and higher, so the whole character shows.
- **Brightness.** **[ / ]** keys or Settings → BRIGHTNESS, 5 levels, remembered between sessions. The default is much
  brighter: more fill light and thinner fog.
- **Readable text.**
  - Larger HUD text, controls line, blood label and saved-game line.
  - Shadowed button text.
  - Opaque settings panel and pop-ups, and darker menu panels, so nothing shows through behind the text.
- New tests: camera cycle and first-person body hiding, wheel zoom across all views, brightness levels, error details,
  and model-problem reporting.
- Results: **1888 passed** with Panda3D (software renderer and real OpenGL), **1727 passed, 13 skipped** without
  Panda3D. Auto-Play passes for Emma and Ryan.

### 1.10 Fix (5 Dec 2026): Windows error found and fixed
- **Error found:** the screenshot of SHOW DETAILS showed `OSError: Could not load texture:
  C:/Users/Dell/Desktop/mastermind/assets/ui/portraits/emma.png` (also `silhouette_radio.png`).
- **Cause:** three picture loads in `ui/menus.py` handed Panda3D a Windows path. They were the Characters page, the
  new-character card in the story and the Chapters portrait, all added in Delivery A. Panda3D on Windows needs its own
  path form (`/c/Users/...`), made with `Filename.fromOsSpecific`. On Linux both forms work, which is why no test here
  failed. The rest of the game already used the right form.
- **Fix:**
  - All three now use `Filename.fromOsSpecific`.
  - A picture that still cannot be read falls back to a plain tile instead of stopping the screen.
  - A new test scans every loader call in `ui/` so a plain OS path cannot come back.
- **Effect:** this error stopped the Characters page and New Game. New Game failed at the first dialogue line, where
  the "new character" card for Emma loads her portrait.

## 2. Files

Compared with Delivery A (per-file sha256).

**Modified (8):**
- `ui/field_view.py`, `ui/panda_app.py`, `ui/menu_scene.py` (smoke drawn unlit under shaders)
- `requirements.txt`, `requirements-3d.txt` (panda3d-simplepbr)
- `README.md` (rewritten), `CREDITS.md` (Delivery B credits)
- Tests, two expectations updated for the new default camera:
  - `tests/test_panda3d.py`: the shoulder camera follows with a small offset; the overhead view is still checked for an
    exact follow.
  - `tests/test_zombie_update_gui.py`: the camera is turned toward the infected before its brightness is measured.

**Added:**
- `ui/architecture.py`, `ui/render_pipeline.py`, `ui/horror_fx.py`, `ui/cinematics.py`
- `scripts/readme_screenshots.py`, `tests/test_delivery_b.py`
- `docs/DELIVERY_B_REPORT.md`, `docs/README_PREVIOUS.md`, `docs/screenshots/` (34 JPEGs)

**Removed:** none.

**Protected content:** no file under `assets/` or `data/` changed. Story V4 text, audio, voice recordings, room models,
zombie-update files, levels, puzzles, clues, DSA code and scoring are untouched. `tests/test_phase4_protection.py` and
`tests/test_zombie_update_protection.py` pass, with 789 hashes checked.

## 3. Test results

| Check | Result |
|---|---|
| Full suite with Panda3D, software renderer (p3tinydisplay) | **1882 passed**, 0 failed |
| Full suite with Panda3D, **real OpenGL + shader pipeline** (`MASTERMIND_RENDERER=gl`, Mesa llvmpipe) | **1882 passed**, 0 failed |
| Full suite without Panda3D (text game, logic, saves) | **1727 passed**, 12 skipped (window-only tests) |
| New Delivery B tests (`tests/test_delivery_b.py`) | 29 passed, on both renderers |
| Delivery A tests (hiding, bleeding, assistant, mid-level save, collection, menus, pause) | All pass |
| Old version-1 save and new version-2 save (load, continue a half-played level) | Pass (Delivery A tests, re-run) |
| Auto-Play, Emma, all 9 levels in 3D | **PASS**: 0 restarts; real save and profile untouched |
| Auto-Play, Ryan, all 9 levels in 3D | **PASS**: same |
| GUI tour, lead 1 and lead 2 | PASS for both |
| Whole-story tests (both routes) | 6 passed |
| Classic text mode `--demo` and `--classic --demo` | exit 0 |
| Headless 3D launch (software renderer), and `--field 2.3` with OpenGL | No errors |
| README screenshots: 34 links, all files exist and open | Pass |
| Fresh extraction of the final ZIP, both suites | See the delivery message |

New tests cover:
- **Architecture:**
  - built on all 9 levels;
  - grid unchanged;
  - a ceiling on every walkable tile;
  - wall faces, trims and services present;
  - doors matching the grid;
  - wall winding;
  - 32-bit mesh indices.
- **Characters:** shorter than the doors and ceiling.
- **Doors:** the two leaves slide apart when the player walks through.
- **Camera:**
  - never in a wall or closed door (8 angles, sampled tiles);
  - overhead toggle;
  - mouse look with pitch clamp and view-relative movement;
  - look disabled when paused or with Alt;
  - Auto-Play grid keys.
- **Lights and flashlight:** nearest-light budget and the flashlight toggle.
- **Settings:** the shader fallback reason and the new buttons.
- **Horror effects:**
  - WARNING and vignette when hunted;
  - scare effects switch off;
  - figures in the fog are far, harmless, corridor-only and fading;
  - hands on glass on the caught screen.
- **Cinematics:**
  - the opening plays, skips and leaves the state unchanged;
  - the ending collapses buildings with explosions, then returns to the menu;
  - the ending plays exactly once after THE END.
- **Ryan's route** in third person.

## 4. Known limitations (not verified)
- **No Windows test and no real GPU test.** Everything ran on Linux. The shader pipeline, shadows and fog were verified
  on Mesa llvmpipe (CPU OpenGL) offscreen, and the suite also ran on the software renderer. Frame rate, shadow-map
  quality and driver behaviour on real GPUs and on Windows have not been measured.
- **Mouse look** (hidden cursor, pointer recentring) needs an on-screen window and was not exercised. Only its logic and
  the camera were tested.
- **Shader output varies.** llvmpipe output may differ slightly from a GPU, especially shadow edges and acne at steep
  flashlight angles. The shadow bias is a tuned value.
- **Room height.** Room models are kept unchanged, so some rooms are lower than the 1.78 ceiling, and backing walls fill
  the gap.
- **Infected in saves.** They are still not stored in a mid-level save (unchanged from Delivery A).
- **Opening frequency.** The opening cinematic plays at every 3D launch; it is skippable.
- **Licensing.** No third-party asset is commercially cleared (unchanged; see `docs/LICENCE_FINDINGS.md`).
