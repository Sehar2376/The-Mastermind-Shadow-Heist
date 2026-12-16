# Mastermind: Shadow Heist

*Storyline: THE LAST FORMULA. "Who really wants to save humanity?"*

![The opening cinematic](docs/screenshots/01_opening_cinematic_2.jpg)

**Mastermind: Shadow Heist** is a single-player story game that mixes third-person 3D horror exploration with puzzles. You walk
a sealed research facility in 3D, solve puzzle terminals, collect clues, avoid the infected and follow a nine-level story
told from one of two points of view: **Emma Carter** or **Ryan Mitchell**.

It is a university project by Sehar, Laraib and Itrat that also shows data structures and algorithms in practice
(graphs, BFS, DFS, Dijkstra, A*, stacks, queues, priority queues, hash maps, trees) and a **rule-based** game AI.
There is no machine learning anywhere in the project. It is not for public release (see [Credits and licences](#credits-and-licences)).

---

## Contents

1. [Features](#features)
2. [Story (no spoilers)](#story-no-spoilers)
3. [Characters](#characters)
4. [Missions and levels](#missions-and-levels)
5. [Gameplay](#gameplay)
6. [Requirements](#requirements)
7. [Installation](#installation)
8. [Launching the game](#launching-the-game)
9. [Controls](#controls)
10. [Screenshot gallery](#screenshot-gallery)
11. [Technologies](#technologies)
12. [Project structure](#project-structure)
13. [Tests](#tests)
14. [Credits and licences](#credits-and-licences)
15. [Troubleshooting](#troubleshooting)
16. [Known limitations](#known-limitations)

---

## Features

- **Third-person 3D exploration.** The default camera is an elevated view behind and above the character: you see the
  whole character and the floor ahead. Mouse look and smooth zoom. The camera never passes through a wall, a closed
  door or room furniture. **V** switches to eagle eye (overhead) or first person.
- **A modelled facility.** Every corridor and room has walls with panels, baseboards, rails and pilasters, plus ceilings
  with beams and light fittings, pipes, cable trays, vents, floor hazard stripes, and door frames whose two door leaves
  slide open. Sixteen approved room models furnish the rooms.
- **Real-time lighting.** With a GPU, the scene uses per-pixel PBR lighting, a flashlight that casts shadows (**F**),
  flickering ceiling tubes, exponential fog, floating dust and filmic tone mapping. Without shader support the game keeps
  working with simpler fixed-function lighting.
- **Fair warning.** An infected you can know about, in a room you have already found or in plain sight within about
  13 m, is announced early. A red arrow at the screen edge points at it, a line names its type, direction and distance,
  a soft growl plays, a red ring pulses under it, and it shows as a zombie symbol on the minimap. Infected in rooms you
  have not found stay hidden.
- **Horror.** The infected patrol, hear you, chase you, search for you and attack. A glitching **WARNING** appears when you
  are seen, and the screen edges pulse like a heartbeat while you are hunted. Figures sometimes stand far off in the fog.
  When you are caught, hands press against the glass. You can turn the scare effects off in Settings.
- **Survival.** There are hiding lockers to find, breath holding, bleeding with one treatment per level, and an optional
  survival assistant that points to the nearest hiding spot you have already found. It never moves or controls you.
- **Cinematics.** The game opens with a flight through a burning, ruined city. The ending shows the world falling:
  buildings collapse, explosions roll across the city and a shockwave passes. Both are rendered live in the engine and can
  be skipped.
- **Cinematic menus.** A title screen over an animated 3D background, a centred main menu, chapter cards (completed,
  available or locked), a pause menu, and saving in the middle of a level with a confirmation that says exactly what is
  kept.
- **Character collection.** Characters stay silhouettes until the story introduces them. Each one met has a 3D model,
  a profile, real skill values and "met so far" facts. A short card appears when a new character first speaks.
- **Two routes, nine levels.** The same story as Emma or Ryan, each with their own observations.
- **Puzzles and clues.** Eighteen interactive puzzle terminals (keypads, wire panels, symbol walls and more), on-request
  hints that are counted and cost points, a journal of clues and a minimap with fog of war.
- **Voice-over, music and sound** made for the project, with four volume sliders.
- **Classic text mode.** The complete game also runs in a terminal, with no extra packages.

## Story (no spoilers)

Year 2049. A sickness of the mind has taken millions of people. A calm, patient voice on an old radio, someone who calls
himself only "the Professor", offers two strangers a way into **Erebos**, a sealed research institute under Calder Ridge,
to recover a formula that could save everyone.

You play **Emma**, a researcher, or **Ryan**, an engineer. The two routes tell the same events through different eyes:
Emma notices medical details, Ryan notices structures, and the last emotional moment belongs to the one you chose.
The crew grows as you go deeper. Nobody knows who the Professor really is.

## Characters

Only what the game shows at the start. The others are revealed in the Character Collection as the story introduces them.

| Character | Role | Notes |
|---|---|---|
| **Emma Carter** | The Researcher | Playable lead. She notices small things. |
| **Ryan Mitchell** | The Engineer | Playable lead. Practical, clever, sarcastic. |
| **The Professor** | Voice on the radio | He guides you level by level and never shows his face. |
| **Sophia Reed** | The Security Specialist | Joins the crew in Mission 2. |
| **Daniel Hayes** | The Investigator | Joins the crew in Mission 3. |

## Missions and levels

| Mission | Crew | Levels |
|---|---|---|
| 1. The Forgotten Facility (easy) | Emma + Ryan | 1.1 The Entrance, 1.2 The Security Room, 1.3 The First Discovery |
| 2. The Hidden Identity (medium) | + Sophia | 2.1 The Underground Entrance, 2.2 The Containment Zone, 2.3 The Missing Research Team |
| 3. The Truth Behind Erebos (hard) | + Daniel | 3.1 The Forgotten Archives, 3.2 The Truth Beneath, 3.3 The Final Vault |

Finished levels unlock in **Chapters**, where you can replay them. Replays never change your saved story.

## Gameplay

1. **Explore.** Walk the level in third person. The minimap shows the rooms you have found, the terminals (red: still to
   solve; green: solved), the exit, notes and any infected you can see.
2. **Solve.** Walk up to a terminal and press **E** to open its puzzle. Clues come from notes (**E** near a folder),
   the journal (**J**) and the story. Hints are given only when you ask for them. Every hint is counted and costs
   points.
3. **Survive.** The infected patrol and react to noise. Running is loud; sneaking (**Ctrl**) is quiet. When you are seen:
   - **Hold your breath (C).** The infected lose you while you stay in the room.
   - **Hide (H)** in a locker you have found. A hunter close behind you will see you get in.
   - **Treat (T)** a bleeding wound. You get one treatment per level, and hiding never refills it.
   - The optional **survival assistant** points to the nearest locker you have already found.
4. **Escape.** When every terminal is solved, reach the exit. The level is scored by time and hints, and the story goes on.
5. **Save.** Progress is saved after every level. In the pause menu, **BACK TO MAIN MENU** can also save a level half-way
   through, after a confirmation that lists what is kept. **CONTINUE** brings you back to that point.

## Requirements

| | Minimum |
|---|---|
| Operating system | Windows 10/11, Linux or macOS (64-bit) |
| Python | **3.12 or 3.13** (3.11 runs the text mode only) |
| 3D window | `panda3d` 1.10.16, `panda3d-gltf`, `numpy`. Optional but recommended: `panda3d-simplepbr` for shadows and fog |
| Graphics | Any OpenGL 2.1 / GLSL 1.20 GPU for the full lighting. Older hardware falls back to simpler lighting |
| Disk | About 350 MB |
| Text mode | Python only (standard library) |

## Installation

1. **Extract** `mastermind_shadow_heist_zombie_update.zip` and open the `Mastermind_Shadow_Heist` folder (the one that
   contains `main.py`).
2. **Install Python 3.12 or 3.13** from https://www.python.org/downloads/. On Windows, tick **"Add python.exe to PATH"**.
3. **Create a virtual environment and install the packages:**

   Windows (Command Prompt):
   ```bat
   py -3.13 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   macOS / Linux:
   ```bash
   python3.13 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   `requirements.txt` installs the 3D window (Panda3D, glTF loading, the shader pipeline) and pytest.
   `requirements-3d.txt` lists the 3D packages alone.
4. **Windows shortcut:** double-click `RUN_GAME_3D.bat` for the 3D game or `RUN_GAME.bat` for the text game. The first run
   creates `.venv` and installs everything (this needs an internet connection).

## Launching the game

| What | Command |
|---|---|
| **3D game** (recommended) | `python main.py --graphical` (or `RUN_GAME_3D.bat`, `./run_game_3d.sh`) |
| Text game (story) | `python main.py` |
| Classic mode (the original single mission, choose your team) | `python main.py --classic` |
| Watch the whole story play itself (text) | `python main.py --demo` |
| Start straight in a level (testing) | `python main.py --graphical --field 2.3` |
| Watch the Story (3D Auto-Play, Developer Mode) | Main menu: **WATCH THE STORY**, then choose Emma or Ryan (F11 pause, F12 stop). Real infected hunt the robot player; it hides, holds its breath or outruns them |
| Story intro and tutorial | A new player sees a 1-minute story introduction, then a 1:30 animated tutorial on the real game (narrated, subtitled), then the main menu. **SKIP STORY** / Enter, **SKIP TUTORIAL** / Esc, **REPLAY**; again any time: main menu, **WATCH TUTORIAL**. See `docs/PHASE2_UPGRADE_REPORT.md` |
| Achievements and notebook | Main menu **ACHIEVEMENTS** (18, saved in `save/achievements.json`); in a level **J** opens the clue notebook (pages, kept per lead in `save/journal.json`) |
| Developer Mode | The game opens in **Player Mode**. Use **SWITCH TO DEVELOPER** (top-right corner) to show Auto-Play, every level, all characters and the developer tools. **SWITCH TO PLAYER** goes back. See `docs/PHASE1_UPGRADE_REPORT.md` |
| Auto-Play one level (Developer Mode) | **WATCH THE STORY → ONE LEVEL** (or HQ: **AUTO-PLAY ONE LEVEL (CHOOSE)**): pick Emma or Ryan and any level 1.1 to 3.3. The demo starts at that level. Buttons: REPLAY LEVEL, STOP: OTHER LEVEL, RETURN TO MENU. See `docs/CAMERA_DEMO_PORTRAIT_SOUND_UPDATE.md` |

The opening cinematic plays each time the 3D game starts. Skip it with Enter, Space, Esc or a click. To skip it
always, set `MASTERMIND_SKIP_OPENING=1`. The ending cinematic plays once after THE END.

## Controls

**3D level**

| Key | Action |
|---|---|
| W A S D / arrow keys | Move (relative to the camera) |
| Mouse | Look around (third-person camera) |
| Hold Alt | Free the mouse cursor (to click the on-screen buttons) |
| Shift / Ctrl | Run (loud) / sneak (quiet) |
| E | Use a terminal, read notes, use the exit |
| F | Flashlight on/off (off at the start) |
| V | Camera view: third person -> eagle eye (overhead) -> first person |
| Mouse wheel, + / - (or Page Up / Page Down) | Zoom: in from third person into first person, out into the eagle-eye view |
| [ / ] | Darker / brighter (also in Settings; remembered) |
| Q / Z | Turn the camera (eagle-eye view) |
| C | Hold your breath |
| H | Hide in (or leave) a hiding locker |
| T | Treat a bleeding wound (once per level) |
| M or Tab | Full map |
| J | Journal (clues) |
| P or Esc | Pause menu (Resume, Settings, Restart, Leave, Back to main menu) |
| R / B | Restart the level / leave the level (pause or caught screen) |

**Menus and story:** mouse or arrow keys and Enter; Esc goes back (it closes the topmost pop-up first).
In the Character Collection, use ←/→ or A/D. Enter or Space shows the next story line.

**Sound:** F1/F2 music, F3/F4 effects, F6/F7 dialogue, F8/F9 narration, F5 mute, F10 settings panel.

**Settings panel:** volume sliders, mute, auto-advance, SURVIVAL ASSISTANT on/off, BRIGHTNESS, CAMERA (third person,
eagle eye or first person), SCARE EFFECTS on/off, and GRAPHICS (full or safe mode).

**Text mode:** type the number of an option, or commands such as `help`, `hint`, `map`, `clues`, `hold`, `hide`, `treat`,
`assistant`, `pause` or `back`. `help` lists the words available on every screen.

## Screenshot gallery

These are real frames rendered by the game, not mock-ups. They were captured offscreen with OpenGL and the full shader
pipeline (Mesa llvmpipe; see [Known limitations](#known-limitations)) by `scripts/readme_screenshots.py`.

### Opening, title and menus

| | |
|---|---|
| ![Opening cinematic: ruined city](docs/screenshots/01_opening_cinematic_1.jpg) Opening cinematic | ![Opening cinematic: title](docs/screenshots/01_opening_cinematic_2.jpg) Opening cinematic: title |
| ![Cinematic intro](docs/screenshots/02_intro_title.jpg) Title screen over the animated 3D background | ![Main menu](docs/screenshots/03_main_menu.jpg) Main menu |
| ![Settings](docs/screenshots/09_settings.jpg) Settings | ![How to play](docs/screenshots/10_how_to_play.jpg) How to Play |

### Chapters and characters (both routes)

| | |
|---|---|
| ![Chapters, Emma](docs/screenshots/05_chapters_emma.jpg) Chapters: Emma's route | ![Chapters, Ryan](docs/screenshots/06_chapters_ryan.jpg) Chapters: Ryan's route |
| ![Characters, Emma](docs/screenshots/07_characters_emma.jpg) Character Collection: Emma | ![Characters, Ryan](docs/screenshots/07b_characters_ryan.jpg) Character Collection: Ryan |
| ![Locked character](docs/screenshots/08_characters_locked.jpg) A character not met yet (no spoilers) | ![New character card](docs/screenshots/13_new_character_card.jpg) Character introduction card |

### Story

| | |
|---|---|
| ![Dialogue, Emma](docs/screenshots/11_dialogue_emma.jpg) Dialogue on Emma's route | ![Dialogue, Ryan](docs/screenshots/11_dialogue_ryan.jpg) Dialogue on Ryan's route |
| ![Mission complete](docs/screenshots/25_level_complete.jpg) Mission completed | ![Ending: the city falls](docs/screenshots/29_ending_cinematic_1.jpg) Ending cinematic: the city falls |
| ![Ending: the shockwave](docs/screenshots/29_ending_cinematic_2.jpg) Ending: the sky burns white | ![Ending: last words](docs/screenshots/29_ending_cinematic_3.jpg) Ending: the story's last words |

### Exploration

| | |
|---|---|
| ![Corridor, Emma](docs/screenshots/14_gameplay_emma_corridor.jpg) A corridor in third person (Emma) | ![Ryan](docs/screenshots/14b_gameplay_ryan.jpg) Ryan's route, with Emma following |
| ![Room](docs/screenshots/15_gameplay_emma_room.jpg) The default elevated third-person camera | ![Overhead view](docs/screenshots/28_overhead_view.jpg) Eagle-eye (overhead) view |
| ![Map](docs/screenshots/16_full_map.jpg) Full map and minimap legend | ![Puzzle](docs/screenshots/17_puzzle.jpg) A puzzle terminal |
| ![First person](docs/screenshots/28b_first_person_view.jpg) First-person view (V or zoom in) | ![Early warning](docs/screenshots/33_zombie_early_warning.jpg) Early warning: arrow, distance, zombie symbol on the minimap |

### Phase 1 upgrade: modes, menus, Field Guide, briefings

| | |
|---|---|
| ![Player Mode menu](docs/screenshots/40_menu_player_mode.jpg) Main menu in Player Mode (the default) | ![Developer Mode menu](docs/screenshots/41_menu_developer_mode.jpg) Developer Mode: Auto-Play and tools |
| ![Settings](docs/screenshots/42_settings_redesign.jpg) Settings: one page, five groups | ![Briefing](docs/screenshots/43_mission_briefing.jpg) Mission briefing: situation, team, route |
| ![Field Guide](docs/screenshots/44_field_guide.jpg) Field Guide (K, any time) | ![NEXT pointer](docs/screenshots/45_next_goal_pointer.jpg) NEXT pointer and the MENU (Tab) button |
| ![In-game menu](docs/screenshots/46_game_menu.jpg) In-game menu (Tab) | ![Characters](docs/screenshots/47_characters_readable.jpg) Characters: larger, easier-to-read text |

### Phase 2: story, map, puzzles, notebook, achievements, intro and tutorial

| | |
|---|---|
| ![Main menu](docs/screenshots/52_main_menu.jpg) Main menu: WATCH TUTORIAL and ACHIEVEMENTS | ![Story page](docs/screenshots/53_story_page_narration.jpg) A story page: two paragraphs on black, your video behind |
| ![Dialogue page](docs/screenshots/54_story_page_dialogue.jpg) Dialogue: portrait, names, the spoken line bright | ![Mission card](docs/screenshots/55_mission_card.jpg) Mission card on a full black screen |
| ![Minimap](docs/screenshots/56_field_minimap.jpg) The minimap turns with the camera (forward is up) | ![Tactical map](docs/screenshots/57_tactical_map.jpg) Tactical map: legend, objectives, route, numbered checkpoints |
| ![Clue notebook](docs/screenshots/58_clue_notebook.jpg) The clue notebook, with pages | ![Puzzle](docs/screenshots/59_puzzle_screen.jpg) Puzzle screen: cards instead of terminal text |
| ![Solved](docs/screenshots/60_puzzle_solved_stamp.jpg) ACCESS GRANTED | ![Level cleared](docs/screenshots/61_level_cleared.jpg) LEVEL CLEARED transition |
| ![Achievements](docs/screenshots/62_achievements.jpg) Achievements | ![Level 1.2](docs/screenshots/63_level_1_2_fixed.jpg) Level 1.2 room: the speckle is gone |

### Phase 2 fixes (8 Dec 2026): drawn developer screens, watermark boxes, the wrapped flashback card

| | |
|---|---|
| ![Chart](docs/screenshots/64_logic_chart_connections.jpg) Logic chart: CONNECTIONS | ![Cards](docs/screenshots/65_logic_chart_cards.jpg) Logic chart: category cards |
| ![Level Select](docs/screenshots/66_level_select.jpg) Level Select: mission columns | ![Card](docs/screenshots/67_card_a_little_earlier.jpg) FLASHBACK card, wrapped |
| ![Intro](docs/screenshots/68_intro_watermark_box.jpg) Intro: title box over the watermark | ![Story page](docs/screenshots/69_story_page_box.jpg) Story page |

Report: `docs/PHASE2_FIXES_REPORT.md`. Story comparison with V4: `docs/STORY_COMPARISON_V4_vs_PHASE2.md`.
| ![Intro](docs/screenshots/48_tutorial_intro.jpg) Story introduction (1 minute) | ![Tutorial](docs/screenshots/49_tutorial_move.jpg) Tutorial: keys light up as they are used |
| ![Tutorial card](docs/screenshots/50_tutorial_wound.jpg) Tutorial: a real infected, a real wound | ![Ready](docs/screenshots/51_tutorial_ready.jpg) The last card: REPLAY TUTORIAL or CONTINUE |

### Survival and horror

| | |
|---|---|
| ![Zombie encounter](docs/screenshots/22_zombie_encounter_warning.jpg) An infected sees you: WARNING | ![Survival assistant](docs/screenshots/23_survival_assistant.jpg) Survival assistant pointing to a found locker |
| ![Hiding spot](docs/screenshots/21_hiding_spot.jpg) A hiding locker (found: green mark) | ![Bleeding HUD](docs/screenshots/24_bleeding_hud.jpg) Bleeding: blood bar, one treatment left |
| ![Figure in the fog](docs/screenshots/31_figure_in_the_fog.jpg) Something stands in the fog | ![Pause menu](docs/screenshots/19_pause_menu.jpg) Pause menu |
| ![Save confirmation](docs/screenshots/20_save_confirm.jpg) Mid-level save: what will be kept | ![Caught](docs/screenshots/26_game_over_caught.jpg) Game over: caught |
| ![Bled out](docs/screenshots/27_game_over_bled_out.jpg) Game over: you bled out | ![Text mode](docs/screenshots/32_text_mode.jpg) Classic text mode (real output) |

## Technologies

| Part | Technology |
|---|---|
| Language | Python 3.12 / 3.13 |
| 3D engine | Panda3D 1.10.16 (BSD) |
| Models | glTF 2.0 (.glb) with panda3d-gltf (BSD) |
| Lighting, shadows, fog | panda3d-simplepbr (BSD-3-Clause) GLSL pipeline, with a fixed-function fallback |
| Architecture, cinematics, effects | Generated in code (`ui/architecture.py`, `ui/cinematics.py`, `ui/horror_fx.py`) |
| Room model carving | numpy |
| Game logic and AI | Plain Python: grid simulation, rule-based infected (patrol, investigate, chase, search, attack), BFS/A* pathfinding, Dijkstra route advice |
| Data | JSON (story, missions, puzzles, characters, saves) |
| Tests | pytest (1 903 tests with Panda3D) |

## Project structure

```
main.py                 entry point (text game, --graphical, --classic, --demo, --field)
core/                   states, field mode, story flow, saving
world/                  grid simulation, infected AI, hiding and bleeding rules
story/                  campaign, sessions, character collection
mission/, puzzles/, ai/ missions, puzzle logic, hint assistant
ds/                     data structures used by the game
persistence/            profile and save files (save version 2, version 1 still loads)
ui/                     text UI and the Panda3D window:
    panda_app.py        the window, HUD, menus wiring, input
    field_view.py       the 3D level: camera, lights, characters, infected
    architecture.py     modelled walls, ceilings, corridors, pipes, doors
    render_pipeline.py  shader pipeline and fallback
    horror_fx.py        WARNING banner, heartbeat vignette, figures in the fog, dust
    cinematics.py       opening and ending cinematics
    menus.py, menu_scene.py   cinematic menus and their 3D backdrop
assets/                 approved models, rooms, props, audio, fonts, UI art
data/                   story, missions, puzzles, room mapping
docs/                   reports, screenshots (docs/screenshots/)
scripts/, tools/        Auto-Play checks, screenshot capture, asset tools
tests/                  pytest suite
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q                                  # whole suite (offscreen, software renderer)
MASTERMIND_RENDERER=gl python -m pytest -q           # the same with real OpenGL and shaders (needs EGL)
python scripts/autoplay_check.py emma                # the whole story walked in 3D, Emma's route
python scripts/autoplay_check.py ryan                # ... Ryan's route
MASTERMIND_RENDERER=gl python scripts/record_autoplay_demo.py demo.mp4   # record the Auto-Play demo video (needs ffmpeg)
```

Results for this build are in `docs/DEMO_UPDATE_REPORT.md` (earlier: `docs/FINAL_3D_UPDATE_REPORT.md`, `docs/DELIVERY_B_REPORT.md`).

## Credits and licences

- **Team:** Sehar, Laraib and Itrat (university project, not for public release).
- **Code, level architecture, cinematics, effects, UI art, puzzle props, portraits:** own work.
- **Music and sound effects:** original, synthesised for the project (`scripts/make_audio.py`).
- **Voice-over:** generated offline with Piper and the `en-us-libritts-high` voice, trained on LibriTTS
  (Zen et al., 2019), CC BY 4.0.
- **Fonts:** Anton, Anonymous Pro, Source Sans 3 (SIL Open Font License 1.1; licence texts in `assets/fonts/`).
- **Software:** Panda3D, panda3d-gltf, panda3d-simplepbr (BSD licences), numpy (BSD), pytest (MIT).
- **3D models:** approved third-party models from Sketchfab and other sources. They are credited individually in
  `CREDITS.md`, `assets/manifest.json` and `docs/LICENCE_FINDINGS.md`.

> **Licence warning.** No third-party asset is cleared for commercial use. Some are non-commercial only (CC BY-NC), some
> are fan models of commercial characters, and some have no verified source. The game is for study and demonstration only.
> Check `docs/LICENCE_FINDINGS.md` before any public release.

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip` cannot install Panda3D | Use Python 3.12 or 3.13 (Panda3D may not install on 3.14). Update pip: `python -m pip install -U pip`. |
| **The 3D window closes by itself, or goes black** (for example when opening Characters or starting a level) | Start with **`RUN_GAME_3D_SAFE.bat`** (graphics safe mode: simpler lighting, same game). After an unexpected close the next start switches to safe mode by itself. A game error no longer closes the window: you go back to the main menu, and the details are saved in **`save/last_error.txt`**. Please send that file (or the text in the black console window) to the developers. |
| **The character is a big yellow ball** | That ball is Panda3D's placeholder: the 3D models did not load. The game now says why in a pop-up (and in `save/last_error.txt`). Usually `panda3d-gltf` is missing from the Python that runs the game: start with `RUN_GAME_3D.bat` (it installs it), or run `pip install -r requirements.txt` in the same Python. |
| **Too dark** | Press **]** (brighter) or Settings -> BRIGHTNESS. |
| **"SOMETHING WENT WRONG"** | Press **SHOW DETAILS** and send a screenshot of it (or `save/last_error.txt`) to the developers. You are back at the main menu and the save is safe. |
| The 3D window opens but looks flat, without shadows or fog | Your driver has no GLSL support, or `panda3d-simplepbr` is missing. Settings shows the graphics mode. Run `pip install panda3d-simplepbr` and update the graphics driver. |
| The game is slow | Turn off scare effects in Settings, close other programs, update the graphics driver. As a last resort, set `MASTERMIND_SHADERS=0` (simpler lighting). |
| The mouse cursor is hidden | It is hidden only while you walk a level (mouse look). Hold Alt, or press P or Esc to pause. |
| The camera feels too close in corridors | Corridors are narrow, so the camera moves in front of walls. Use the mouse wheel, or V for the overhead view. |
| Models show as boxes | `panda3d-gltf` is missing: `pip install -r requirements.txt`. |
| No sound | Check F5 (mute) and the sliders (F10). Headless or test runs use a silent audio device. |
| A save does not load | A broken save is ignored and the game starts normally. Saves are in `save/`; deleting `save/campaign.json` starts a new story. |
| Skip the opening every time | Set the environment variable `MASTERMIND_SKIP_OPENING=1`. |

## Known limitations

- **Not tested on Windows or on real GPU hardware.** All testing ran on Linux. The 3D game, the shader pipeline and every
  screenshot ran offscreen with Mesa llvmpipe (a CPU OpenGL renderer), and the test suite also ran on the Panda3D
  software renderer. Frame rate, shadow quality and driver behaviour on a real GPU have not been measured.
- **Mouse look** (pointer capture and recentring) needs a real window, so it could not be exercised in the offscreen tests.
  The camera logic behind it is tested.
- The facility's architecture is built in code around the level grid. The approved room models are kept as they are, so
  some rooms are lower than the corridors, and a band of corridor wall fills the gap.
- Infected positions are not kept in a mid-level save: they start their patrols again when the level is continued.
- The figures in the fog are decoration only. They never attack, block or appear on the map.
- Older reports and the previous long README are in `docs/` (`docs/README_PREVIOUS.md`).
