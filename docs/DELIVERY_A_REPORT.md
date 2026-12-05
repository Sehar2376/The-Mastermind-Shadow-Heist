# Delivery A: Cinematic UI, Characters, Survival, Mid-Level Saving

Date: 4 December 2026
Source of truth: the uploaded `mastermind_shadow_heist_zombie_update.zip` (sha256 `42d9bc39...26bc6e`). GitHub `main` was not used.
Scope: Delivery A only. The 3D upgrade (Delivery B) has not been started.

## 1. What changed for the player

### Cinematic interface
- **Intro.** A centred title over a live, animated 3D background replaces the console-style layout. The background is the old office room with a slow orbiting camera, drifting smoke, a flickering lamp, a red spotlight, fog and a vignette. A small **CONTINUE >** button sits at the bottom right; Enter also continues.
- **Main menu.** Centred buttons on a see-through dark red/black panel, over the same animated background. The buttons are CONTINUE, NEW GAME, CHAPTERS, CHARACTERS, WATCH THE STORY, FIELD TRAINING, HOW TO PLAY, SETTINGS and EXIT. Developer tools sit in a small separate row.
  - NEW GAME over an existing save asks for confirmation first.
  - A line shows the saved game, including "LEVEL IN PROGRESS".
- **Chapters.** Stage cards for all 9 levels, grouped by mission:
  - completed: green edge, "COMPLETED - REPLAY";
  - available: red edge, "AVAILABLE - CONTINUE";
  - locked: grey, with a padlock and no title shown.

  Above the cards is a lead dashboard: portrait, name, "X OF 9 LEVELS COMPLETED" bar and points. Clicking a locked card only explains that it is locked.
- **Pop-ups.** Centred, dimmed and blocking. Esc closes a pop-up first.

### Pause menu
- The pause menu is now a centred panel with RESUME (P / Esc), SETTINGS, RESTART THIS LEVEL (R), LEAVE THE LEVEL (B) and BACK TO MAIN MENU. Only one "PAUSED" title appears.
- When the player is caught, the panel shows "CAUGHT" or "YOU BLED OUT", with TRY AGAIN and LEAVE THE LEVEL.

### Mid-level saving
- In the real story, **BACK TO MAIN MENU** always opens a confirmation that lists exactly what will be saved:
  - level, puzzles solved and attempts, rooms found, clues and hints, time, hiding spots found, blood and treatment.
- SAVE AND RETURN then saves; CANCEL does nothing.
- On the main menu, CONTINUE resumes at that point.
- Test levels, Chapter replays and Field Training are never saved; their pop-up says so.
- The infected are **not** saved. They restart their patrols when the level is continued.
- **Compatibility:**
  - The save file version is now 2, with one optional key, `level_state`.
  - Version 1 files load unchanged (tested).
  - A broken `level_state`, or one for another level, is ignored and the level starts normally (tested).
  - Finishing the level removes the half-played state.

### Character collection (new CHARACTERS screen)
- The collection holds 10 entries in story order: Emma, Ryan, the Professor, Noah, Sophia, Leah, Daniel, Ines, Hale and Rourke.
- **Before a character is met:** a "???" padlock row and a black silhouette, with no name, role, model or bio.
- **After a character is met:**
  - name, role and bio from the story data, plus where they were first met;
  - for Emma, Ryan, Sophia and Daniel, the approved 3D model turns slowly beside the text.
- **No spoilers:**
  - Until Level 3.3, the Professor is shown only as "The Professor - Voice on the radio". The name Voss and his model are not shown.
  - Rourke becomes "Dr. Nadia Rourke" only after the log where she names herself.
  - Characters seen only in memories get their name and "Appears in a memory". No invented bios.
- **New-character card.** The first time a character speaks, a small top-right card appears for about 5 seconds: "NEW CHARACTER" or "REVEALED", with portrait, name and role.
- Older profiles and saves are filled in from completed levels, so characters already met do not show as "new" again.
- Test-mode sessions never change the collection.
- The text game has the same screen.

### Character page, revised after the first review (4 Dec)
The page now fills the screen in a character-select layout.
- **Left:**
  - name, role and a badge (PLAYABLE LEAD, TEAM MEMBER, RADIO CONTACT or FROM THE MEMORIES);
  - a progress bar: LEVELS LED for Emma and Ryan, STORY LEVELS WITH THEM for everyone else;
  - three fact rows: FIRST MET, SCENES SO FAR and LINES HEARD;
  - ABILITIES: three tiles with strength pips.
- **Centre:** the 3D model on a glowing pedestal ring under a soft spotlight.
- **Right:**
  - an emblem with the character's initial;
  - a SKILL FILE with four bars out of 10 (logic, technology, analysis, observation);
  - the biography and SEEN IN LEVELS.
- **Bottom:** a row of character tiles. Click a tile, or use the left and right arrow keys or A and D, to switch.

Every number comes from real data:
- skills from `characters.json`;
- scenes, lines and levels counted from the story up to the levels the player has reached (never later);
- levels led from the profile.

Characters with no data (memory characters, Rourke) show "No skill file" and "Unknown" abilities. Nothing is invented. Locked characters show the same layout with every field locked. The text game's page also shows the skills and the "so far" facts.

### Character visuals: white clothing
- **Cause:** glTF materials leave `metallicFactor` at its default of 1.0 when a metal/rough texture is present. Panda's fixed-function lighting then draws them with a black diffuse and a white, unfocused specular, which shows as a white glare.
  - This affected Emma's and Ryan's outfits, Sophia, and the Anna-based models.
- **Fix:** `fix_pbr_materials`, applied at load time, keeps each base colour and sets a low, focused specular.
- **The model files are not changed.** Faces, outfits, identities and textures are untouched.
- After the fix, no character material is metallic or has a black diffuse (tested).

### Survival
- **Hiding spots:** up to 3 per level, one per room, each shown as a steel locker against a wall.
  - They are never placed in the start or exit room, on a terminal, beside a door, or on a patrol path.
  - Placement is deterministic: the same level always has the same spots.
  - The player finds a spot by seeing it within 3.5 tiles. Found spots get a green floor mark and a green square on the minimap.
  - **H** hides and un-hides (`hide` / `unhide` in the text game). While hidden, the player cannot move and is not drawn.
  - Hiding fails if a hunting infected is within 1.5 tiles. Otherwise hunters lose the player, search, then return to their patrols.
- **Bleeding:**
  - Each new attack wounds the player and starts bleeding at 1.6 blood per second, or 1.5× that while running.
  - At 0 blood the level ends as "YOU BLED OUT".
  - There is **one** treatment per level: **T** (`treat` / `bandage`). It is not used up when the player is not bleeding.
  - Hiding and the assistant never refill it. Restarting the level resets blood and treatment.
  - The HUD shows a blood bar.
- **Survival assistant (optional; on by default; SETTINGS → SURVIVAL ASSISTANT ON/OFF; `assistant` in the text game):**
  - It appears only when there is danger.
  - It shows a yellow arrow and text pointing to the nearest **already found** hiding spot by walking distance, and a pulsing ring on that spot on the minimap.
  - If no spot has been found yet, it suggests holding breath or breaking line of sight.
  - It never moves, teleports or controls the player, and it never reveals unfound spots (tested).

### Unchanged
- Story V4 text, both lead routes, all 9 levels, puzzles, clues, the DSA code and scoring.
- Auto-Play: both leads pass the full run.
- All audio and voice recordings, room models, zombie-update content and all asset files. **No file under `assets/` or `data/` changed.**

## 2. Files changed

Compared against a sha256 baseline of all 1123 files of the uploaded ZIP.

**Modified (15):**
- `core/`: `bootstrap.py`, `extra_states.py`, `field_states.py`, `state_manager.py`, `states.py`, `story_states.py`
- `persistence/`: `campaign_save.py`, `profile.py`
- `settings.py`
- `ui/`: `field_view.py`, `map_view.py`, `panda_app.py`, `text_ui.py`
- `world/`: `enemy.py`, `simulation.py`

**Added (6):**
- `story/collection.py`
- `ui/menu_scene.py`, `ui/menus.py`
- `tests/test_delivery_a.py`, `tests/test_delivery_a_gui.py`
- `docs/DELIVERY_A_REPORT.md`

**Removed:** none.

**Protected files:** the audio, the level data, `levelgen.py`, `grid.py`, `autoplay.py`, `make_audio.py`, `audio.py` and `core/events.py` all match their recorded hashes. `tests/test_phase4_protection.py` and `tests/test_zombie_update_protection.py` pass.

## 3. Test results

All runs were in a Linux sandbox using the Panda3D software renderer, offscreen.

| Check | Result |
|---|---|
| Full suite with Panda3D | **1853 passed**, 0 failed |
| Full suite without Panda3D | **1727 passed**, 11 skipped (window tests) |
| New Delivery A logic tests (`test_delivery_a.py`) | 39 passed |
| New Delivery A window tests (`test_delivery_a_gui.py`) | 13 passed |
| Auto-Play check, Emma (all 9 levels) | PASS: 0 restarts; real save and profile untouched |
| Auto-Play check, Ryan (all 9 levels) | PASS: same |
| GUI tour, lead 1 and lead 2 | PASS for both |
| Classic text mode `--demo` | exit 0 |
| Headless 3D launch (`--graphical --headless --frames 120`) and field launch `--field 2.3` | exit 0, no errors |
| Fresh extraction of the delivered ZIP | see section 5 |

The new tests cover:
- **Hiding:** spots on all 9 levels, discovery by sight, hiding success, the "too close" case, hunters searching then patrolling, and no movement while hidden.
- **Bleeding:** drain, faster drain while running, bleed-out, the single treatment, no refill, and a reset on restart.
- **Assistant:** points only to found spots, never moves the player, and stays silent when off, safe or hidden.
- **Mid-level save:** round trip of position, attempts, rooms, time, penalty, spots and blood; a version 1 save loads; a broken state is ignored; test mode is never saved; the half-played state is replaced at the end of the level.
- **Collection:** locked state, no Professor spoiler, reveal stages, profile persistence, cutscene reveals in order, and test mode not counted.
- **Window:**
  - intro CONTINUE position and animated background;
  - centred main menu and Esc closing pop-ups;
  - stage-card statuses, collection silhouettes, 3D model and no spoilers;
  - character card shown only for met characters;
  - lockers and minimap marks;
  - assistant HUD and settings toggle;
  - material fix;
  - pause menu buttons, single title, save confirmation, a test level not saved.

## 4. Known limitations
- **Design.** The visual design is *inspired by* the reference images (centred menus, see-through dark panels, smoke, lighting, character page layout). It does not copy them. Please review the screenshots before Delivery B.
- **Not tested on Windows or with a real GPU.** The sandbox software renderer cannot show fog, specular highlights or smoke blending as a GPU would. In particular, the lighting result of the material fix needs checking on your PC.
- **Infected are not saved** in a mid-level save; they restart their patrols.
- **Text game `hide`.** In the text game, `hide` now means "hide in a hiding spot". Holding your breath is `hold` (or `breath`). Before this delivery, `hide` was another word for `hold`.
- **Assistant setting is not stored.** The on/off choice lasts for the session and resets to ON on the next launch.
- The pause panel can overlap the "DISCOVERY" note box when a note is open.
- No asset has been checked for commercial licensing as part of this work. See the existing `docs/LICENCE_FINDINGS.md`.

## 5. Packaging
- Delivery A is packaged separately as `mastermind_shadow_heist_delivery_A.zip`. The uploaded `mastermind_shadow_heist_zombie_update.zip` is not overwritten.
- The final ZIP will be named `mastermind_shadow_heist_zombie_update.zip` after Delivery B.
- Nothing has been committed or pushed.
