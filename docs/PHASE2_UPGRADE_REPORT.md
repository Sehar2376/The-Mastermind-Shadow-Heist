# Phase 2: what the player sees (complete report)

Date: 7 December 2026. All results are from Linux. Windows was not tested. This report covers all of Phase 2. For the
tutorial, it replaces `docs/PHASE2_TUTORIAL_REPORT.md`, which describes the first version (that file is kept
unchanged).

## 0. Fixes asked for in the review

| Problem reported | Cause | Fix |
|---|---|---|
| Red lines across the screen, "double borders" | Phase 1 bug: a red rule from the mission briefing was never removed, so it stayed on every later screen (story, puzzle, 3D level). The main menu's status line also had two extra rules. | The rule is removed with the briefing screen. The extra menu rules are gone. A check found no full-width red line on any screen. A test covers it. |
| White text hard to read | The text font is a variable font whose default weight is 200 (extra light), and that is what the game drew. | Static weight-700 (bold) copies were made with fontTools (`assets/fonts/SourceSans3-Bold.ttf`, `-BoldItalic.ttf`, same OFL licence). All body text is now bold, and the table font uses its bold file too. |
| Text blending into the picture | No background behind HUD lines. | A dark box behind every HUD line: alerts, prompts, toasts, NEXT, room name, warnings and blood. Every story page, puzzle card, notebook page and title sits on a black panel. |
| The tutorial video started see-through and mixed with the screen behind | The HOW TO PLAY card was 80% opaque over the briefing. | Everything starts on a full black screen. Each part fades in from black, holds, and fades back to black before the next one. Chapter titles are on full black cards. The thin border rules are gone. |

## 1. Map and navigation

* **Directions agree.** The minimap now turns with the camera: up on the minimap is always the way the camera looks,
  so W moves the arrow up, A left, D right and S down. Before, the minimap always faced north, so W could move the
  arrow down or sideways, which looked reversed. A test checks this at camera angles 0, 90, 180 and 270. A small N
  on the minimap's rim shows north.
* **The full map (M)** faces north like a plan and has a compass. It shows:
  * every room as a panel: rooms already entered are lit and named, the others are dim;
  * the corridors and the doors (amber);
  * the checkpoints numbered 01, 02 ... in the order to visit, plus START and EXIT;
  * the route still to walk: a green line along the real corridors from the player through the next goals to the
    exit, with a light running along it;
  * terminals (red to solve, green solved), lockers found (H), notes, and the infected in found places (a diamond in
    its type's colour with a zombie symbol);
  * the player's arrow and a pale cone for where the camera looks.
* **Side panel:** a LEGEND with a sample of every symbol, and OBJECTIVES (the next goal, terminals solved,
  checkpoints left, exit state).
* **Zoom and animation:** the mouse wheel or + / - zooms the open map and follows the player. The map fades and
  scales in when it opens. The HUD is hidden while it is open.
* The MENU (Tab) button moved down so it no longer touches the minimap.

## 2. Cinematic storyline

* **Pages, not single lines:** a story screen now shows about two paragraphs. That is two narration paragraphs, or
  up to four short replies of a conversation (`ui/story_pages.py`). The voices still play line by line: the line
  being spoken is bright and the rest of the page is dimmed until its turn. NEXT (or Enter) turns the page. AUTO
  turns it after the last voice.
* **SKIP STORYLINE** passes every story scene in a row, up to the next briefing, level or menu. The notebook keeps
  what the scenes added.
* **Video backgrounds:** your three clips play behind the story pages, darkened, with the text on a black panel:
  * mission 1: the smoking city;
  * mission 2: the burning city;
  * mission 3, memories and the ending: the figure in the ruins.
  The clips were re-encoded small (about 4.5 MB in total, `assets/video/`).
* **Dialogue:** the speaker's portrait stands on the left with their name under it. Names are amber above each
  reply, and narration is in italics.
* **Mission cards and level clear:** a full black screen. The title grows in, a red rule sweeps out under it and the
  lines fade in. After every cleared 3D level, a LEVEL CLEARED transition shows puzzles solved and time; the story
  voice waits until it is over.

## 3. Puzzle interface

* The block of terminal text is replaced by designed cards:
  * a TERMINAL // ROOM line;
  * THE SCENE;
  * WHAT TO DO, with the panel's facts;
  * YOUR CLUES;
  * MESSAGE: red for a wrong answer, amber for a hint;
  * the attempts left.
  Everything is bold, on black boxes.
* The control panel, answer box and buttons work exactly as before.
* **Solved:** an ACCESS GRANTED stamp drops onto the screen with a light sweep and the puzzle's name. The puzzle then
  closes by itself after 2.6 seconds (was 1.6) so the stamp can be seen.
* **Fixed:** a wrong answer's message (WRONG, attempts left) now shows on the card. Before, it lived in a field the
  screen never drew.

## 4. Clue notebook (J)

* An open book with two pages (dark bold ink on light paper) and four bookmarks: CLUES, DOCUMENTS, PHOTOGRAPHS and
  NOTES.
* Each entry is numbered and has an amber mark, where it was found (level and room) and the words.
* A clue is kept in full, for example "#1 Notice board at the gate: night shift locker code is the shifts 4, 7 and 2."
  Before this fix, the notebook only kept the text game's pointer line ("#1 Notice board at the gate. Type clues to
  read it."). The text game still prints its own line unchanged.
* Pages are filled by measuring each entry, so nothing is cut off. Turn them with **NEXT PAGE / PREVIOUS PAGE** or
  Page Down / Page Up.
* **Kept as you progress:** one notebook per lead character, saved next to the profile in `save/journal.json`.
  Auto-Play, the tutorial and developer test levels never write into it.

## 5. Achievements

* **18 achievements in four categories:**
  * STORY: First Steps, the missions, the ending, both leads;
  * PUZZLES: Code Breaker, Puzzle Master 10, No Help Needed, Every Terminal 27;
  * SURVIVAL: Into the Shadows, Hold Your Breath, Field Medic, Untouched, Still Standing;
  * EXPLORER: Note Taker 10, Archivist 40, Every Corner 9 levels, Ready for Anything (the tutorial).
  Story ones that would give the plot away show as HIDDEN ACHIEVEMENT until earned.
* **Where to see them:** main menu, **ACHIEVEMENTS**, in Player Mode and in Developer Mode. Tabs ALL / STORY /
  PUZZLES / SURVIVAL / EXPLORER, progress bars for counted goals, totals per category, and pages.
* An **ACHIEVEMENT UNLOCKED** banner slides down when one is earned.
* **Saved** in `save/achievements.json`. Only the player's own game counts, not Auto-Play, the tutorial or
  developer test levels.

## 6. Environments and graphics

* **Level 1.2 room fixed:** the Main Corridor, plus Keypad Hall, Laboratory Hall, Staff Corridor, Vault Corridor
  and Symbol Wall, which use the same approved model `room_2`. One layer of that model is meant to be see-through
  but was drawn solid, so it showed as speckled noise. It is now drawn as a transparent layer, measured noise
  8.5 to 1.8. The model's untextured parts get the game's wall and floor textures, and the room is toned darker and
  warmer instead of washed-out white.
* **Emergency beacons:** a red lamp high on a wall of every room pulses slowly, each room a little out of step.
  Picture only: no light is added and no rule changes.
* **Airport exterior:** no airport scene exists in the story. As agreed, a simple exterior was built in code
  (`scripts/make_exterior_art.py`): a mountain airstrip at night with runway lights, a control tower, a hangar, the
  fence with floodlights and the red-lit gate under Calder Ridge. It is used where the story arrives at Erebos (the
  EREBOS slide of the story introduction). No story text or level layout changed.
* **Your previously supplied rooms:** the 17 approved room models were already in the levels (`data/room_models.json`);
  the mapping is unchanged.
* Level layouts, story, dialogue, puzzles and missions are unchanged.

## 7. The story introduction and the tutorial

* **New player flow:** title screen, then the **story introduction (1:04)**, then the **gameplay tutorial
  (1:37)**, then the main menu in Player Mode. The old question screen is not shown to players.
* **Story introduction** (`data/story_intro.json`, `ui/story_intro.py`): ten slides, each faded in from full black and
  back.
  * The Hollow Syndrome and the Quiet Lines (your videos), Erebos (the airstrip exterior), the Professor (only the
    voice on the radio: no spoiler).
  * Emma, Ryan, Sophia and Daniel with their portraits and roles.
  * Three missions and nine levels, then the title.
  * Narrated and subtitled. **SKIP STORY** (or Enter) goes on to the tutorial.
* **Tutorial** (`data/tutorial_script.json`): 10 chapters on the real level 1.1, each introduced by its title on a
  black card: how to play, briefing, move, look and camera, route and map, terminals and puzzles, the infected and
  wounds, hide and treat, hold your breath, menu and help. 14 narrated lines with subtitles. Key caps light up as
  they are used. **SKIP TUTORIAL** (Esc) and **REPLAY** at any time. The last card has REPLAY TUTORIAL and
  CONTINUE TO MAIN MENU, on a fully opaque black card.
* **Lengths:** asked for 1:00 and 1:30. The recordings are 63.8 s and 97.1 s, because every narrated line is held
  until it has been spoken in full.
* **Key panel:** the KEYS panel sits below the MENU button and no longer covers it.
* **Voice:** the story's narrator voice (Piper, `en-us-libritts-high`, speaker 846, CC BY 4.0), made with
  `tools/gen_tutorial_voice.py`. It is a generated voice, not a recorded actor.
* **Videos:** `scripts/record_tutorial.py` records both from the real game as `*_intro.mp4` and `*_tutorial.mp4`,
  with narration, effects and music.
* **The automatic text demos** (`--demo`, `--classic --demo`) still print exactly what the original game printed, as
  required earlier. Only they still pass through the old question screen, kept as `DemoFirstTimeState`.

## Test results (Linux, final code)

Run one after another on Linux, on the final code. Windows was not tested.

| Run | Result |
|---|---|
| Software renderer (`pytest`) | 1982 passed |
| OpenGL renderer (`MASTERMIND_RENDERER=gl`) | 1982 passed |
| Without Panda3D | 1735 passed, 21 skipped |
| `autoplay_check` Emma | PASS (0 restarts) |
| `autoplay_check` Ryan | PASS (0 restarts) |

The last tutorial card is fully opaque (`ui/tutorial.py`, alpha 0.86 to 1.0), and the notebook keeps whole clues
(new test). All runs above were made after both changes.

`--demo` and `--classic --demo` still print exactly what the original game printed
(`tests/test_classic_demo_preserved.py`).

## About /brag

`/brag` was requested for the videos. Its slim workflow and reference files are not in this installation, and its
renderer (Hyperframes) is for websites and is not available here. Both videos were made with the game's own recorder
instead, following its rules: a strong first seconds, every line held long enough to read, and only real game
footage.

## Licences to check before any public release

* Two of the three story clips carry a visible "iStock by Getty Images" watermark. They are unlicensed preview copies
  supplied by the project owner, and must be replaced by licensed files before any public release.
* The third clip's source is not recorded.
* None of the three is commercially cleared.

## Files

* **New:**
  * `ui/story_pages.py`, `ui/video_backdrop.py`, `ui/transitions.py`, `ui/notebook.py`, `ui/achievements_view.py`,
    `ui/story_intro.py`
  * `core/achievements.py`, `persistence/journal_store.py`
  * `data/story_intro.json`
  * `assets/video/*.mp4`, `assets/fonts/SourceSans3-Bold*.ttf`, `assets/ui/exterior_erebos.jpg`
  * `assets/audio/voice/intro_*.ogg`, `assets/audio/voice/tut2_*.ogg`
  * `scripts/make_exterior_art.py`
  * `tests/test_phase2_upgrade.py`
* **Rewritten:** `ui/map_view.py`.
* **Changed:**
  * `ui/panda_app.py` (story pages, cards, puzzle cards, notebook, achievements, map hooks, readability)
  * `ui/menus.py`, `ui/theme.py`, `ui/field_view.py`, `ui/tutorial.py`
  * `core/states.py`, `core/state_manager.py`
  * `data/tutorial_script.json`, `tools/gen_tutorial_voice.py`, `scripts/record_tutorial.py`
* **Tests updated:**
  * `tests/test_gui_campaign.py`: the page holds narration and a reply.
  * `tests/test_phase4_gui.py`: the group picture became the story video.
  * `tests/test_phase2_tutorial.py`: the intro, and the new lengths.
  * `tests/test_onboarding.py`: the text demo keeps its script.
