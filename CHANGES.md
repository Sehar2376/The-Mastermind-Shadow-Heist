# Integration changes
New: `world/` (grid, collision, camera, enemy AI, simulation, level generator), `core/field_states.py`, `core/training.py`,
`ui/panda_app.py`, `docs/*.md`, tests `test_world.py`, `test_enemy_ai.py`, `test_field_state.py`, `test_training.py`, `test_panda3d.py`.
Story model: scenes have kind, trigger, transitions, id; finale callbacks restored from the older ZIP.

# Merge of the audit round into the integrated project
Base: the integrated ZIP (field mode, training, hints, level select, save/continue, tech chart, briefings, Panda3D front end).
Merged in from the audit round: the continuity fixes (formula, corridor geometry, Emma's position, Memory Room photograph key, lore),
the normal-play / assist split (`puzzle_assist`, `--assist`, clue titles, `CLUE FILE`), the new tests `test_continuity_audit.py`, and
the two docs. Three-way merge with the callbacks ZIP as the common ancestor; 11 files had overlapping edits and were resolved by hand
(bootstrap, state_manager, main, puzzle_states, view, text_ui, README, campaign.json). Field mode no longer prints clue text in
normal play either. `docs/graphical_interaction_requirements.md` now describes the 3D field mode as it really is.

# Second merge (the_last_formula_story_audit.zip)
Merged the other Claude's story audit (`docs/STORY_AUDIT.md`, `tests/test_story_audit.py`, rewritten scenes and arrival notes, panda window changes)
into the merged project with a three-way merge (one conflict, in the finale's last line). The scene length limit is now 60 lines because the
finale scene combines both audits. The game name is **Mastermind: Shadow Heist** everywhere (the upload had used THE LAST FORMULA).
Decisions that differ from earlier instructions are listed in `docs/story_continuity_audit.md`.

## Story revision v2 (23 Nov 2026, approved)
- First meeting (lay-by): a real conversation while Ryan checks the drain; nobody states their loss.
- Ryan: jokes to lighten danger; Sophia snaps at him in 2.2; the Professor tells Emma and Sophia about Sector 6; new flashback "The Remembered" (Leah); Sophia hands him her torch.
- Sophia: saves the team on arrival (zombies follow the dropped wrench); says only "My team went in two years ago." Patch found in 2.1, Hale's badge handed over by Daniel in 3.1 ("The Camp"), then the Unit 9 memory.
- Daniel: arrives with suspense (footsteps, camera flash).
- Noah: "Is it raining?" asked once (care home) and answered only by Emma's last words; other repeats cut.
- "If we get out of here" scene: all four answer; each dream breaks on its own object in the finale (badge, wall, notebook, photograph).
- Reveal: Emma recognises the two soft taps she heard under the radio static (planted 3 times), then the uncut photo, then the voice; Sophia: "I never told you his name."
- Removed "Not everything you are told is true" (briefing, How to Play) and the README spoiler line. New first radio line.
- Tests updated to the new design: 1495 passing.
- Sophia and Daniel do not trust the team at first: Sophia only says she is looking for missing people ('That is all you need to know'); Daniel suspects they work for the Director until Sophia vouches for them.

## Story revision v3 (23 Nov 2026)
- Memories are spread through Mission 1: Emma's call after 1.1 (a duty roster that says "not recorded"), Ryan's call after 1.2 (a cracked wall), the lay-by after 1.3 (the last granola bar). Mission 1 now ends on the suspicion: "he tells us who he is."
- Mission 2: Emma starts to ask the Professor at the bottom of the lift; the dropped wrench and Sophia's rescue knock the question out of her head. In 2.2 the Professor knows which drawer sticks, the question comes back, and he answers: he hid his name because the Director would kill him, he is the last man who saw the formula made, and he chose them because they wanted the truth. Then they sit in the quiet room.
- Ryan's "Define anything / eat / tie" jokes replaced with jokes anyone can follow. The team's food and spare batteries are lost in a stairwell at the end of Mission 2.
- Mission 3: Daniel and the team suspect each other; he shares only the invoice, then food and batteries (Ryan overacts his hunger). After Sophia's Unit 9 story (Emma comforts her; Hale's goodbye; she cries) Daniel tells the rest: Rourke's letters. In 3.2 Ryan gets Sophia moving with a joke about Hale and stairs.
- The taps are only a background sound until the vault ("something ticks twice under the static").
- Rourke's log: the sample is the carrier, not a cure; there is no cure yet. She names the consultant, Julian Mercer. Emma hesitates (Noah); Sophia and Daniel vote to burn; Emma agrees.
- The vault: Daniel turns over the badge from the shaft, DR. J. MERCER. The Professor wore a dead man's story. Voss explains his method gently and convincingly (emotion is where people break). He shows Noah live on a tablet; Emma gives him the sample.
- The Release: the fifth stage (the hollowed obey his tone), why he never came himself, grey gas, Holding Ring B opens. Daniel writes everything in his notebook; the duct is welded shut; the notebook falls. Then the "If we get out" conversation as a memory, a dream of the world they meant to save, and "It never happens."
- New tests: tests/test_story_v3.py. All story tests updated to the new structure; clue ledger updated (dead_consultant, not_a_cure, the_fifth_stage).

## Story V4 (27 Nov 2026, approved)
- Engine: route-only scenes and lines (`"lead"`), card frame label (`"label": "FLASHBACK"`), scene lists up to 16, clue ledger
  checked in both routes. Files: `story/campaign.py`, `story/session.py`, `story/ledger.py`, `ui/text_ui.py` (card frame label).
- Story: Phase 1 shared continuity fixes and Phase 2 route content in `data/story/campaign.json`. Details in `docs/STORY_REVISION.md`.
- Tests: new `tests/test_story_v4.py`; `tests/test_flashbacks.py` made route-aware (scene limit 16, finale and memory counts per route).
- Polish: Leah's speaker tag `[L.M]` (`ui/panels.py`). Status: Story V4 Phase 2 LOCKED; final run 1563 passed, 1 skipped.

## Graphics phases G0-G4 + audio (28 Nov 2026)

- G0: approved models copied into assets/ (finalized GLBs), manifest updated (Sophia = Ada Wong, approved 28 Nov 23:03);
  asset loader uses OS-safe Panda paths; panda3d-gltf added to requirements.txt.
- G1: red-and-black theme (ui/theme.py): OFL fonts Anton + Anonymous Pro, generated backgrounds, themed text panel,
  clickable menu buttons, character portraits for speakers and the lead selection, fade transitions, HUD.
- G2: Level 1.1 (and every field level) in 3D (ui/field_view.py): approved Emma model with idle/walk/run, camera-relative
  movement, Q/Z camera turn, zoom; grid walls kept (textured); collision/interaction unchanged (world/, core/).
- G3: puzzle-prop terminals, exit door model, metal door for D tiles, lighting, player lamp, fog, glow markers.
- G4: animated zombies driven by the existing enemy AI states (idle/walk/run/attack); Ryan route uses Ryan's model.
- Audio: ui/audio.py (music cues with cross-fades, effects, volumes, mute), 8 music loops + 24 effects generated by
  scripts/make_audio.py; the window picks music per screen and plays footsteps, zombie, puzzle, UI and transition sounds.
- Tools: scripts/capture.py (screenshots), scripts/record_demo.py (video with the game's own audio),
  scripts/make_portraits.py, scripts/make_ui_art.py, scripts/make_audio.py.
- Tests: tests/test_audio.py, tests/test_graphics.py; asset tests updated for models now in the project.

## Approved round of 29 Nov 2026 (3D campaign, reveal, readability, dialogue presentation)
- Professor: shown as a dark silhouette labelled "VOICE ON THE RADIO" in every scene until "The Professor Arrives" (Level 3.3
  outro); only then the portrait and the name PROFESSOR VOSS. A new game resets this. (`ui/theme.py speaker_card`, `ui/panda_app.py`)
- Dr. Nadia Rourke: temporary female silhouette labelled DR. NADIA ROURKE. The male detective portrait was removed; the male model is not used.
- Noah: no portrait, no model. Anna is never used for Noah.
- New Game in the window plays every level in 3D (`manager.field_campaign`). The briefing has EXPLORE THE LEVEL IN 3D and
  CLASSIC ROUTE PLANNER. Level score uses the elapsed time; progress is saved after each level; Continue resumes there.
- Text: Source Sans 3 (OFL) for prose, Anonymous Pro only for tables/maps; larger type; near-white text; ASCII borders and keyboard
  footers removed in the window (`theme.clean_screen`); text shrinks to fit or is cut with a note, never runs off a panel; HUD box grows with its text.
- Character screen with full-body Emma/Ryan renders, role and bio. Emma/Ryan arms fixed in the retarget (idle pose matches the source clip).
- Story scenes: one line at a time, speaker portrait + name plate + line underneath, fade on speaker change, narration in italics, NEXT/Enter/Space/click.
- Puzzles: panel with an answer box and SUBMIT / ASK FOR A HINT / RESET / CLUES FOUND / LEAVE buttons (same commands as typing).
- Rooms (generated grid rooms only, no room models assigned): furniture by room kind from approved props, the puzzle's own
  prop at each terminal (Puzzle Props list), a ceiling lamp per room, a notes folder per room (E to read the room's notes and clues),
  sliding door panels at every room entrance (visual only; they never block the simulation).
- Tests: `tests/test_field_campaign.py`, `tests/test_gui_campaign.py`. Tools: `scripts/tour_gui.py` (plays the campaign through the window), `scripts/record_demo.py` (new flow).

## Final implementation round (29 Nov 2026, specification "FINAL PROMPT")
- Voice-over: 726 recordings: the 723 lines planned plus the 2 narrator lines that frame the LOG 311 audio log; the opening line that names the player has an Emma and a Ryan version, Piper
  en-us-libritts-high (LibriTTS, CC BY 4.0). Approved speakers: Emma 372, Ryan 204, Sophia 0, Daniel 540, Dr. Rourke 864,
  Professor 498 (radio filter while named "Professor", clean as "Voss" after the Level 3.3 reveal); narrator 846 (chosen by
  Claude). Rules in `story/voice_map.py`; files in `assets/audio/voice/` with `voices.json`; tools `tools/gen_voice.py`,
  `tools/voice_lines.py`, `tools/check_voice.py` (developer only).
- Audio: four volumes (music, effects, dialogue, narration) with a mouse panel (F10 / SOUND) and keys F1-F9; one voice at a
  time; music dips under voices; auto-advance after a voice.
- Presentation: narration panel, lower dialogue panel with portrait/name, AUDIO LOG for LOG 311, paper documents, title cards,
  DISCOVERY panels, journal (J) with clues/documents/photographs/notes.
- 3D: approved room models on 56 rooms (`data/room_models.json`, fitted by `tools/fit_room.py`); automatic doors in the
  simulation (`world/grid.py`, `world/simulation.py`, `world/levelgen.py`); minimap + full map (`ui/map_view.py`); missing
  approved assets are listed on the HUD (never silently replaced).
- Campaign: Chapter Select (unlocked / replayable levels per character, stored in the profile; replay never writes the save);
  developer Level Select unchanged and separate.
- Tests: `tests/test_final_round.py`, more in `tests/test_gui_campaign.py`; acceptance driver `scripts/tour_gui.py`.

# Phase 1 upgrade: modes, menus, Field Guide, briefings, survival
The game opens in Player Mode; Developer Mode is switched in the top-right corner. Settings are one page with five
groups; the in-game MENU (Tab) replaces the four field buttons. New Field Guide tutorial (`ui/field_guide.py`), new
mission briefing with rendered art (`scripts/make_briefing_art.py`), NEXT goal pointer and room banner. The infected
now find the player mainly by sound; lockers in every room except the start; a treatment for each solved puzzle. The
third-person camera also checks the room models' own walls. Details: `docs/PHASE1_UPGRADE_REPORT.md`.

# Phase 2 (part 1): the animated first-time tutorial
The "Have you played before?" screen is gone. In the 3D game a new player now sees an animated, narrated tutorial
played on the real level 1.1 (a throw-away sandbox: nothing is saved), with subtitles, key caps that light up and
highlighted HUD parts; Esc skips it, REPLAY restarts it, and the main menu has WATCH TUTORIAL. In the text game a new
player sees the HOW TO PLAY guide, then the main menu. New: `ui/tutorial.py`, `data/tutorial_script.json`,
`assets/audio/voice/tut_*.ogg`, `tools/gen_tutorial_voice.py`, `scripts/record_tutorial.py`,
`tests/test_phase2_tutorial.py`. Details: `docs/PHASE2_TUTORIAL_REPORT.md`.

# Phase 2 (complete): what the player sees
Fixes from the review: the stray full-width red line (a briefing rule never removed), bold text everywhere (the font's
default weight was extra light), dark boxes behind HUD text, and the tutorial now built from full black screens. New:
story pages of about two paragraphs with SKIP STORYLINE and the owner's video clips behind them; mission cards and a
LEVEL CLEARED transition on black; graphical puzzle cards with an ACCESS GRANTED stamp; the clue notebook (book
pages, kept per lead); 18 achievements (saved, menu screen, unlock banner); the redesigned map (minimap turns with
the camera so W is always up; full tactical map with legend, objectives, numbered checkpoints, route and zoom);
level 1.2's speckled room fixed; emergency beacons; a code-built airstrip exterior for the Erebos slide; a one-minute
story introduction before a 1:30 tutorial. Details: `docs/PHASE2_UPGRADE_REPORT.md`.

# Phase 2: required fixes (8 Dec 2026)
No story text changed: the 22 story files are the Story V4 originals, and `tests/test_story_v4_protected.py` checks
them (`docs/STORY_COMPARISON_V4_vs_PHASE2.md`).
- Fixed: the Auto-Play crash `IndexError: tuple index out of range` (`ui/autoplay.py`). It happened when the story moved
  on (a click on NEXT, Enter or SKIP STORYLINE) while a line was being spoken. Title cards now reset the line number.
- Fixed: the FLASHBACK card "A LITTLE EARLIER" ran off the screen. Card lines now wrap (`ui/transitions.py`).
- Watermarks: the title box of the story introduction sits over the clips' watermark, and story pages get a dark box
  there (`ui/video_backdrop.py`, `ui/story_intro.py`). The videos are not cropped.
- Logic and Technology Chart and Level Select are now drawn (`ui/dev_screens.py`): a CONNECTIONS diagram, category
  cards, and mission columns of level tiles. The text game shows them as before.
- Field Guide: the mouse works (mouse look is off while it is open). The arrow keys and Page Up / Page Down turn its
  pages. Page Up / Page Down zoom again when nothing is open.
- Tutorial: it starts by itself only on a new profile's first launch, and is remembered as soon as it starts. WATCH
  TUTORIAL on the main menu replays it.
- Smaller: a box behind the top-left title line on story pages; the heading "LEVEL SELECT".
Report: `docs/PHASE2_FIXES_REPORT.md`.
- Flashback clips: nine story scenes play their own background clip (`SCENE_CLIPS` in `ui/video_backdrop.py`, chosen by
  the scene's V4 title; the story files are unchanged). The Message and The Kindest Voice: a hospital ward. The Wall
  (Ryan recruited) and The Remembered: a dark street. LOG 311 (Dr. Rourke's recording): a laboratory. The Invoice and
  The Month I Waited: a dark office. Load-Bearing and If We Get Out: a warm home. Other scenes keep their clips.

## Final game updates (11 Dec 2026)
- Startup: every launch in the 3D window shows the game's opening image (assets/ui/startup_image.jpg, about 5 s; Enter,
  Space or a click go on after 2 s), then the opening flight, then the How-to-Play tutorial. SKIP TUTORIAL (Esc) goes
  to the main menu. A skip is never remembered: the tutorial plays again on the next launch. (`ui/panda_app.py`,
  `core/states.py`; headless tests and `MASTERMIND_SKIP_OPENING=1` keep the old start.)
- Hints: every hint first asks (TAKE HINT n OF 3? with OK / CANCEL in the window, `ok` / `cancel` in the text game).
  OK pays HINT POINTS and shows the hint in its own window (GOT IT); Cancel costs nothing. Points: 100 at the start,
  hints cost 10, 20, 30 ... (each one more than the last), shown on the puzzle screen and in the level HUD, refilled only
  when a level is completed (a restart does not refill). The level score keeps its old small hint penalty.
  Bug fixed: the hint text went into the MESSAGE card, which had no room under the control panel, so it never showed.
  (`core/hint_points.py` new, `core/puzzle_states.py`, `core/story_states.py`, `ui/text_ui.py`, `ui/panda_app.py`)
- Clues: CLUES FOUND now opens a window listing every clue found (it showed nothing before, same cause as the hints).
  Wrong-answer / correct messages that had no room on the left now show in the right-hand column.
- Zombie attacks: never instant death. A bite costs 15 blood and starts the bleeding; the infected then staggers
  2.5 s (the chance to run, hide or treat). Bleeding shows a countdown in the HUD, gets faster with more wounds and
  running, and slowly slows the player (down to 70% speed). The player collapses only at 0 blood. AI, sight, hearing
  and detection rules unchanged. (`world/enemy.py`, `world/simulation.py`, `core/field_states.py`, `ui/field_view.py`)
- Rooms: furniture and room models no longer look washed out and white: colour textures stay sRGB under the shader
  pipeline (they were converted to plain RGB, which only the software renderer needs). Mipmaps + anisotropic filtering
  keep textures sharp. Every level is uploaded to the graphics card while it starts and ceiling lights fade in instead
  of popping on, so rooms (Missions 2 and 3) no longer seem to appear piece by piece. (`ui/field_view.py`,
  `ui/render_pipeline.py`)
- Tests updated for the new rules: test_enemy_ai.py, test_field_state.py, test_restructure.py (+4 new tests).
- Not changed: story, characters, missions, puzzles, scenes. New cinematic scenes wait for approval.

# 12 Dec 2026: C/H/T keys, startup trailer
- C (hold breath), H (hide) and T (treat a wound) now also work while Ctrl, Shift or Alt is held (Panda3D sends
  "control-c" / "shift-h" / "shift-t" then). Same actions, rules and messages. (`ui/panda_app.py`,
  `tests/test_c_h_keys.py`)
- Launch order: the game's opening image, then the story TRAILER (`assets/video/trailer.mp4`, 80 s, with sound;
  SKIP TRAILER / Enter / Space / Escape / a click go on), then the How-to-Play tutorial (its gameplay part, because
  the trailer tells the story), then the main menu. The opening flight no longer plays at launch (it is still in
  the game). WATCH TUTORIAL on the main menu is unchanged. (`ui/panda_app.py`, `tests/test_startup_every_launch.py`)
- The trailer: the story-introduction slides (narration, characters) with short peeks of real gameplay: the team
  walking (camera behind the player), the facility, a puzzle opening, the infected. No spoilers: the Professor is a
  voice on the radio only; no deaths, no ending.
- New checks: room textures keep their colours with and without shaders (`tests/test_room_colours.py`); outfit
  checks for 13 character and infected models (`tests/test_phase2b_fixes.py`).
- Not changed: story, levels, puzzles, zombie AI, models, outfits, the rules screens.

# 13 Dec 2026: rooms no longer pale/white, trailer option A (revised), clean background clips
- Pale, almost white rooms (shader pipeline, i.e. on a real GPU): the pipeline reads vertex colours and our own
  `tex_wall.png` / `tex_floor.png` as linear light, so the plaster colour 0.46 showed as about 0.71. Now
  `ui/architecture.py` stores the lit architecture colours as linear light when the shader pipeline is on
  (`LINEAR_COLOURS`, set in `ui/render_pipeline.py`), and `ui/field_view._tex` marks those two images as sRGB.
  The white lab / operating-room models and `room_2` get a darker tone (`ROOM_TINT`, converted for the shader
  pipeline). Without shaders nothing changes except the slightly darker `room_2` tone. Measured on all 59 rooms
  (third-person and overhead): brightest room 124 -> 86 (0-255 average). Model files are not changed.
- Startup trailer (`assets/video/trailer.mp4`) replaced by option A, revised: no Director name or file card (the
  Director is only mentioned by the radio voice's own line), all four infected types filmed in clear corridors with
  labels, the lab shot without the cabinet in the way, a new horror score (drones, strings, heartbeat, braams; no
  game music loops), title background from Sehar's abandoned-ward clip (the old one had a stock watermark). 80 s.
- Background clips: `story_city_smoke`, `story_ruins`, `flashback_lab`, `flashback_office` carried an "iStock by
  Getty Images" watermark; they are replaced by clips from Sehar's uploads of 13 Dec (no watermark), so their cover
  boxes are gone (`ui/video_backdrop.WATERMARKS` now lists only `street`, which still needs a clean clip).
- New checks in `tests/test_room_colours.py`; `tests/test_phase2b_fixes.py` updated for the watermark list.
- Not changed: story, dialogue, levels, puzzles, zombie AI, controls, models, outfits, rules screens, startup order.

# 13 Dec 2026 (evening): code size audit and clean-up
- Audit of all code (about 25,500 lines of game code, 16,300 lines of tests): dead code (vulture), copied blocks
  (pylint duplicate-code), long functions and long if/elif chains. No feature was written at many times the size it
  needs; the large files (`ui/panda_app.py`, `ui/field_view.py`, `ui/text_ui.py`, `ui/menus.py`) are large because
  they hold many screens, not because of padding.
- Removed 11 functions/classes that nothing calls (about 100 lines): `menus._intro_continue`,
  `menus._centred_options_screen`, `panda_app._group_background`, `panels.wrapped_rail`, `field_view._near_floor`,
  `states.room_tags`, `achievements.take_new`, `errors.DisplayError`, `text_ui.run_script`, `room_skin.available`.
  (`ui/audio.py` has two unused helpers too, but it is a protected file and stays byte-identical.)
- One copy of the 4-way shortest path: `ui/autoplay.grid_path` is now the same function as
  `core/field_states._walk_path` (the code was identical).
- `field_view._tex` lost a parameter it never used; `63 - y if False else y` in `menus.py` is now `y`.
- Same behaviour: all suites pass; `--demo` and `--classic --demo` print exactly the same as before (timestamps aside).

# 16 Dec 2026: Daniel's arms, walk / run, the infected's animation, furniture, raised floors, anti-aliasing
- **Daniel's arms (model fix, `assets/models/characters/daniel.glb`).** The supplied file had a skeleton that did not
  fit its mesh (arm bones horizontal at chest height while the mesh shoulders are 17 cm higher; neck and head 20 cm
  low) and skin weights that tied jacket and holster pieces to the arm and thumb bones. At rest nothing showed; in
  every clip the upper arms tore off. Re-rigged in Blender (`tools/rig/rerig_daniel.py`): bones moved onto the mesh,
  new weights (bone heat on a closed voxel shell of the body, copied to every clothing layer; head and hair keep their
  original weights), idle and walk re-baked with the same motion. Mesh, materials and textures unchanged.
- **Run clips.** Daniel and Sophia had only idle and walk (the game sped up the walk). Ryan's run was transferred to
  both (`tools/rig/rerig_daniel.py`, `tools/rig/sophia_run.py`; Sophia through a bone-name map, arm swing softened so
  her hands stay out of her dress). Their own idle and walk are kept.
- **The Screamer (`assets/models/zombies/female_zombie_b.glb`)** was a static mesh (no skeleton): it slid around as a
  statue. Rigged with the Normal infected's skeleton and given its clips (idle, walk, run, attack, scream, death)
  (`tools/rig/rig_screamer.py`); the skirt follows the hips so it does not tear.
- **No sliding feet.** Every clip's real ground speed is measured (`tools/measure_clip_speeds.py` ->
  `data/clip_speeds.json`). Player, companions and infected now play the walk / run / crawl clip closest to how fast
  they really move, at  speed / clip speed  (`AnimatedBody.move`). The game's movement speeds and the AI are not
  changed: the player's "walk" (3 tiles/s) is in fact a jog, so it shows the run clip at about 1.2x; sneaking shows
  the walk.
- **Furniture.** Room models were cleared triangle by triangle on the walking lanes, which left furniture sliced in
  half and pieces floating in or over other pieces. Now whole pieces are removed (`room_skin.clear_pieces`) wherever
  someone walks (lanes and the infected's patrol routes) and where the game puts its own props (terminals, hiding
  lockers, notes folder, exit, start). Rooms are a little emptier, but nothing is sliced or stands in something else.
  The grid, collisions, AI and puzzles are not changed, so a player who walks off the lanes on purpose can still
  pass through furniture that is left.
- **Raised floors.** Some room models stand on a thick base (Old Barracks: 0.9 tiles, about chest high; operating
  room 0.55; storage 0.25; lab 0.2): everyone looked sunk into the floor. The model's own floor level is found
  (`room_skin.floor_height`) and the model is lowered onto the game's floor.
- **Graphics.** 4x anti-aliasing in the shader pipeline (before: `msaa_samples=0`, every edge jagged with shaders on);
  if a driver cannot make that buffer the pipeline starts without it (`MASTERMIND_MSAA=0` turns it off). Normal maps
  were tried and showed no visible gain: left off (`MASTERMIND_NORMAL_MAPS=1` to try).
- Tests: `tests/test_dec16_animation_rooms.py`; `tests/test_zombie_update_gui.py` now expects the Screamer to animate.
- **Blurred rooms, furniture not visible (Main Corridor, Symbol Wall, Keypad Hall and the other `room_2` halls).**
  The model is a detailed abandoned office (cubicles, desks, files, monitors, posters, tiled floor), but one layer of
  it ("Material2.001", 46,000 vertices across the whole room) is a plain white 32x32 texture with no alpha of its
  own. Since Phase 2 it was drawn blended, which laid a pale white veil over the entire room: everything looked
  blurred and no furniture could be told apart; the darker tint added on 13 Dec only turned the veil brown. The layer
  is now hidden (`VEIL_PARTS`) and room_2's tint is light again (0.80, 0.74, 0.72). No other room model has such a
  layer (all 16 checked). Tests updated: `tests/test_phase2_upgrade.py`, `tests/test_room_colours.py`.
