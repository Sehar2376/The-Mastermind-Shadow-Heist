# Mastermind: Shadow Heist

*Storyline: THE LAST FORMULA. "Who really wants to save humanity?"*

![Mastermind: Shadow Heist](docs/screenshots/current/01_startup_image.jpg)

**Mastermind: Shadow Heist** is a single-player horror story game in 3D. You lead a small crew through **Erebos**, a
sealed research institute under Calder Ridge, in the year 2049. You walk the facility in third person, solve puzzle
terminals, collect clues, and hide from the infected. The story runs over nine levels, told from the point of view of
**Emma Carter** or **Ryan Mitchell**.

This is a university project by Sehar, Laraib and Itrat. It also shows data structures and algorithms in practice
(graphs, BFS, DFS, Dijkstra, A*, stacks, queues, priority queues, hash maps, trees) and a **rule-based** game AI.
The project uses no machine learning. It is not for public release (see [Credits and licences](#credits-and-licences)).

---

## Contents

1. [What happens when you start the game](#what-happens-when-you-start-the-game)
2. [Features](#features)
3. [Story (no spoilers)](#story-no-spoilers)
4. [Characters](#characters)
5. [Missions and levels](#missions-and-levels)
6. [How to play](#how-to-play)
7. [Controls](#controls)
8. [Requirements](#requirements)
9. [Installation](#installation)
10. [Launching the game](#launching-the-game)
11. [Screenshots](#screenshots)
12. [Technologies](#technologies)
13. [Project structure](#project-structure)
14. [Tests](#tests)
15. [Credits and licences](#credits-and-licences)
16. [Troubleshooting](#troubleshooting)
17. [Known limitations](#known-limitations)

---

## What happens when you start the game

These steps happen every time the 3D game starts:

1. **Opening image.** The game's title image fades in and out.
2. **Trailer (80 seconds).** A cinematic trailer made from the real game:
   - the year 2049 and the Erebos institute;
   - the four main characters, each with a voice-over;
   - the voice on the radio and "the Director";
   - a puzzle;
   - the four types of infected;
   - the title.

   It contains no spoilers. Skip it with **SKIP TRAILER**, Enter, Space, Esc or a click.
3. **How to Play.** A short animated tutorial on the real game shows the controls. Skip it with **SKIP TUTORIAL** or
   Esc.
4. **Main menu.**

| | |
|---|---|
| ![Trailer: 2049](docs/screenshots/current/02_trailer_2049.jpg) Trailer: the year 2049 | ![Trailer: Emma](docs/screenshots/current/03_trailer_emma.jpg) Trailer: character introduction |
| ![Trailer: the radio voice](docs/screenshots/current/04_trailer_radio_voice.jpg) Trailer: the voice on the radio | ![Trailer: infected](docs/screenshots/current/05_trailer_infected.jpg) Trailer: the four infected types |

## Features

- **Third-person 3D exploration.**
  - The default camera sits behind and above your character, with mouse look and smooth zoom.
  - **V** switches between third person, the eagle-eye (overhead) view and first person.
  - The camera does not pass through walls or closed doors.
- **A modelled facility.**
  - Corridors and rooms have panelled walls, ceilings with beams and lights, pipes, vents, hazard stripes and sliding
    doors.
  - Sixteen room models furnish the rooms.
- **Real-time lighting on a GPU.**
  - Per-pixel lighting, plus a flashlight that casts shadows (**F**).
  - Flickering ceiling lights, fog, floating dust and filmic tone mapping.
  - Without shader support, the game still runs with simpler lighting.
- **Infected with a rule-based AI.** They patrol, hear you, chase you, search for you and attack. There are four
  types:
  - **Normal:** follows noise.
  - **Fast:** closes the distance quickly.
  - **Strong:** hears more.
  - **Screamer:** calls the others.
- **Fair warning.** When an infected is near, the game warns you in several ways:
  - a red arrow at the edge of the screen;
  - a line naming its type, direction and distance;
  - a growl;
  - a red ring under it;
  - a zombie symbol on the minimap.
- **Survival.** You can hold your breath (**C**), hide in lockers you have found (**H**) and treat a bleeding wound
  (**T**). An optional survival assistant points to the nearest locker you have found.
- **Horror effects.**
  - A glitching **WARNING** appears when an infected sees you.
  - The screen edges pulse like a heartbeat while you are hunted.
  - Figures sometimes stand in the fog.
  - All of these can be turned off in Settings.
- **Puzzles and clues.**
  - Eighteen interactive puzzle terminals: keypads, wire panels, symbol walls and more.
  - A clue notebook (**J**).
  - A tactical map (**M**) with a legend, objectives and numbered checkpoints.
  - Hints only when you ask for one. Each hint is counted and costs points.
- **Story screens.** Narration and dialogue pages with character portraits, with moving video backgrounds behind them.
- **Character collection.** A character stays a silhouette until the story introduces them. Each one you meet has a 3D
  model, a profile and skill values.
- **Two routes, nine levels.** The same story as Emma or Ryan, each with their own observations.
- **Achievements** (18), a **Field Guide** (**K**) and an in-game menu (**Tab**).
- **Saving.**
  - Progress is saved after every level.
  - A level can also be saved halfway through, after a confirmation that lists what is kept.
- **Voice-over, music and sound** made for the project, with four volume sliders.
- **Classic text mode.** The whole game also runs in a terminal, with no extra packages.

## Story (no spoilers)

Year 2049. A sickness of the mind has taken millions of people. A calm voice on an old radio offers a way into
**Erebos**, a sealed research institute under Calder Ridge. Inside is a formula that could save everyone.

You play **Emma**, a researcher, or **Ryan**, an engineer. Both routes tell the same events through different eyes:
Emma notices medical details, and Ryan notices structures. The crew grows as you go deeper. Nobody knows who is really
speaking on the radio, or who "the Director" is.

## Characters

Only what the game shows at the start. The Character Collection reveals the others as the story introduces them.

| Character | Role | Notes |
|---|---|---|
| **Emma Carter** | The Researcher | Playable lead. Neuroscientist. Notices what others miss. |
| **Ryan Mitchell** | The Engineer | Playable lead. Structural engineer. Practical and sarcastic. |
| **Sophia Reed** | The Security Specialist | Former rescue officer. Joins the crew in Mission 2. |
| **Daniel Hayes** | The Investigator | Investigative journalist. Joins the crew in Mission 3. |
| **The voice on the radio** | Unknown | Guides you level by level. He never shows his face. |

## Missions and levels

| Mission | Crew | Levels |
|---|---|---|
| 1. The Forgotten Facility (easy) | Emma + Ryan | 1.1 The Entrance, 1.2 The Security Room, 1.3 The First Discovery |
| 2. The Hidden Identity (medium) | + Sophia | 2.1 The Underground Entrance, 2.2 The Containment Zone, 2.3 The Missing Research Team |
| 3. The Truth Behind Erebos (hard) | + Daniel | 3.1 The Forgotten Archives, 3.2 The Truth Beneath, 3.3 The Final Vault |

Finished levels unlock in **Chapters**, where you can replay them. Replays never change your saved story.

## How to play

1. **Read the briefing.** Each level starts with the situation, the team and the route.
2. **Explore.** Follow the **NEXT** pointer at the top of the screen.
   - The minimap shows the rooms you have found, terminals (red: to solve; green: solved), the exit, notes and any
     infected you can see.
   - **M** opens the full tactical map.
3. **Solve.** Walk up to a terminal and press **E**. Clues come from notes (**E** near a folder), the notebook (**J**)
   and the story.
4. **Survive.** The infected react to noise. Running (**Shift**) is loud, and sneaking (**Ctrl**) is quiet. When you
   are seen:
   - **C:** hold your breath. The infected lose you while you stay in the room.
   - **H:** hide in a locker you have found. A hunter right behind you will see you get in.
   - **T:** treat a bleeding wound. You get one treatment per level, and solving a puzzle earns more.
5. **Escape.** When every terminal is solved, the exit unlocks. Your score depends on your time and the hints you used.

## Controls

**In a 3D level**

| Key | Action |
|---|---|
| W A S D / arrow keys | Move (relative to the camera) |
| Mouse | Look around |
| Hold Alt | Free the mouse cursor (to click on-screen buttons) |
| Shift / Ctrl | Run (loud) / sneak (quiet) |
| E | Use a terminal, read a note, use the exit |
| F | Flashlight on/off |
| V | Camera: third person, eagle eye (overhead), first person |
| Mouse wheel | Zoom |
| Q / Z | Turn the camera (eagle-eye view) |
| [ / ] | Darker / brighter (also in Settings) |
| C | Hold your breath |
| H | Hide in (or leave) a hiding locker |
| T | Treat a bleeding wound |
| M | Tactical map |
| J | Clue notebook (Page Up / Page Down turn pages) |
| K | Field Guide (controls and survival tips) |
| Tab | In-game menu |
| P or Esc | Pause menu |
| R / B | Restart the level / leave the level (on the pause or caught screen) |

C, H and T also work while Shift or Ctrl is held, so you can hide or hold your breath while running or sneaking.

**Menus and story:** use the mouse, or the arrow keys and Enter. Esc goes back and closes the top pop-up first.
Enter or Space shows the next story line.

**Sound:**

| Key | Action |
|---|---|
| F1 / F2 | Music down / up |
| F3 / F4 | Effects down / up |
| F6 / F7 | Dialogue down / up |
| F8 / F9 | Narration down / up |
| F5 | Mute |
| F10 | Settings panel |

**Developer Mode (Auto-Play):** F11 pauses, F12 stops.

**Text mode:** type an option number or a command such as `help`, `hint`, `map`, `clues`, `hold`, `hide`, `treat`,
`pause` or `back`. `help` lists the words you can use on each screen.

## Requirements

| | Minimum |
|---|---|
| Operating system | 64-bit Windows 10/11, Linux or macOS |
| Python | **3.12 or 3.13** (3.11 runs the text mode only) |
| 3D packages | `panda3d` 1.10.16, `panda3d-gltf`, `numpy`; `panda3d-simplepbr` for shadows and fog (recommended) |
| Graphics | Any GPU with OpenGL 2.1 / GLSL 1.20 for full lighting. Older hardware uses simpler lighting |
| Video playback | The trailer and story backgrounds play through Panda3D's built-in video support |
| Disk | About 400 MB |
| Text mode | Python only (standard library) |

## Installation

1. **Extract** the project ZIP and open the `Mastermind_Shadow_Heist` folder (the one with `main.py` in it).
2. **Install Python 3.12 or 3.13** from https://www.python.org/downloads/. On Windows, tick **"Add python.exe to PATH"**.
3. **Create a virtual environment and install the packages.**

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
   `requirements.txt` installs the 3D packages and pytest. `requirements-3d.txt` lists only the 3D packages.
4. **Windows shortcut.** Double-click `RUN_GAME_3D.bat` for the 3D game, or `RUN_GAME.bat` for the text game. The first
   run creates `.venv` and installs everything, so it needs an internet connection.

## Launching the game

| What | How |
|---|---|
| **3D game** (recommended) | `python main.py --graphical`, or `RUN_GAME_3D.bat` (Windows), or `./run_game_3d.sh` (Linux/macOS) |
| 3D game, graphics safe mode | `RUN_GAME_3D_SAFE.bat` (simpler lighting, same game) |
| Text game (story) | `python main.py` |
| Classic mode (the original single mission) | `python main.py --classic` |
| The whole story playing itself (text) | `python main.py --demo` |
| Start in a level (testing) | `python main.py --graphical --field 2.3` |
| Watch the tutorial again | Main menu: **WATCH TUTORIAL** |
| Developer Mode | The game opens in **Player Mode**. **SWITCH TO DEVELOPER** (top-right) shows Auto-Play (**WATCH THE STORY**), every level, all characters and the developer tools |

## Screenshots

All of these are real frames rendered by the current build of the game (13 Dec 2026), not mock-ups. They were captured
offscreen with OpenGL and the full shader pipeline. The trailer frames come from the trailer file the game plays at
startup.

### Title and menus

| | |
|---|---|
| ![Title screen](docs/screenshots/current/07_title_screen.jpg) Title screen | ![Main menu](docs/screenshots/current/08_main_menu.jpg) Main menu |
| ![Level select](docs/screenshots/current/09_level_select.jpg) Level select | ![Chapters](docs/screenshots/current/10_chapters.jpg) Chapters |
| ![Characters](docs/screenshots/current/11_characters.jpg) Character Collection | ![Locked character](docs/screenshots/current/12_character_locked.jpg) A character not met yet |
| ![Settings](docs/screenshots/current/33_settings.jpg) Settings | ![Achievements](docs/screenshots/current/34_achievements.jpg) Achievements |

### Story

| | |
|---|---|
| ![Briefing](docs/screenshots/current/13_mission_briefing.jpg) Mission briefing | ![Dialogue](docs/screenshots/current/14_story_dialogue.jpg) Story dialogue |
| ![New character](docs/screenshots/current/15_new_character.jpg) A new character is introduced | ![Trailer title](docs/screenshots/current/06_trailer_title.jpg) Title card |

### Exploration

| | |
|---|---|
| ![Corridor](docs/screenshots/current/16_third_person_corridor.jpg) Third person in a corridor | ![Room](docs/screenshots/current/17_third_person_room.jpg) Third person in a room |
| ![Ryan](docs/screenshots/current/18_ryan_route.jpg) Ryan's route, with Emma following | ![Experiment Cells](docs/screenshots/current/19_room_experiment_cells.jpg) Experiment Cells |
| ![Control Room](docs/screenshots/current/20_room_control.jpg) Control Room | ![Overhead](docs/screenshots/current/21_overhead_view.jpg) Eagle-eye (overhead) view |
| ![First person](docs/screenshots/current/22_first_person_view.jpg) First-person view | ![Tactical map](docs/screenshots/current/23_tactical_map.jpg) Tactical map |

### Puzzles and clues

| | |
|---|---|
| ![Puzzle](docs/screenshots/current/24_puzzle_terminal.jpg) A puzzle terminal | ![Access granted](docs/screenshots/current/25_access_granted.jpg) ACCESS GRANTED |
| ![Notebook](docs/screenshots/current/26_clue_notebook.jpg) Clue notebook | ![Field Guide](docs/screenshots/current/27_field_guide.jpg) Field Guide (K) |

### Survival

| | |
|---|---|
| ![Warning](docs/screenshots/current/28_infected_warning.jpg) An infected has seen you | ![Bleeding](docs/screenshots/current/29_bleeding.jpg) Bleeding: blood bar and treatments |
| ![Caught](docs/screenshots/current/30_caught.jpg) Caught | ![Pause](docs/screenshots/current/31_pause_menu.jpg) Pause menu |
| ![Save](docs/screenshots/current/32_save_confirm.jpg) Saving mid-level | ![Text mode](docs/screenshots/current/35_text_mode.jpg) Classic text mode |

## Technologies

| Part | Technology |
|---|---|
| Language | Python 3.12 / 3.13 |
| 3D engine | Panda3D 1.10.16 (BSD) |
| Models | glTF 2.0 (.glb) loaded with panda3d-gltf (BSD) |
| Lighting, shadows, fog | panda3d-simplepbr (BSD-3-Clause) GLSL pipeline, with a fixed-function fallback |
| Architecture and effects | Generated in code (`ui/architecture.py`, `ui/horror_fx.py`) |
| Video | Panda3D MovieTexture (startup trailer, story backgrounds) |
| Room model carving | numpy |
| Game logic and AI | Plain Python: grid simulation, rule-based infected (patrol, investigate, chase, search, attack), BFS/A* pathfinding, Dijkstra route advice |
| Data | JSON (story, missions, puzzles, characters, saves) |
| Tests | pytest |

## Project structure

```
main.py                 entry point (text game, --graphical, --classic, --demo, --field)
core/                   game states, field mode, story flow, saving, achievements
world/                  grid simulation, infected AI, hiding and bleeding rules
story/                  campaign, sessions, character collection
mission/, puzzles/, ai/ missions, puzzle logic, hint assistant
ds/                     data structures used by the game
persistence/            profile and save files
ui/                     text UI and the Panda3D window:
    panda_app.py        window, startup sequence (image, trailer, tutorial), HUD, input
    field_view.py       the 3D level: camera, lights, rooms, characters, infected
    architecture.py     modelled walls, ceilings, corridors, pipes, doors
    render_pipeline.py  shader pipeline and fallback
    tutorial.py         the animated How to Play tutorial
    video_backdrop.py   video backgrounds behind the story screens
    horror_fx.py        WARNING banner, heartbeat vignette, figures in the fog, dust
    menus.py            menus and pop-ups
assets/                 models, rooms, props, audio, fonts, UI art, video (assets/video/trailer.mp4)
data/                   story, missions, puzzles, room mapping
docs/                   reports and screenshots (docs/screenshots/current/ for this README)
scripts/, tools/        Auto-Play checks, screenshot capture, asset tools
tests/                  pytest suite
CHANGES.md              what changed in each update
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q                              # whole suite (offscreen, software renderer)
MASTERMIND_RENDERER=gl python -m pytest -q       # the same with real OpenGL and shaders (needs EGL)
python scripts/autoplay_check.py emma            # the whole story walked in 3D, Emma's route
python scripts/autoplay_check.py ryan            # ... Ryan's route
```

Results for this build (13 Dec 2026, Linux):

| Run | Result |
|---|---|
| With Panda3D (software renderer) | 2051 passed |
| Without Panda3D (text game only) | 1763 passed, 53 skipped |
| OpenGL with shaders (startup, room colours, outfits, keys) | 42 passed |

## Credits and licences

- **Team:** Sehar, Laraib and Itrat (university project, not for public release).
- **Code, level architecture, effects, UI art, puzzle props, portraits:** own work.
- **Music and sound effects:** original, synthesised for the project. The trailer's horror score is synthesised as well.
- **Voice-over:** generated offline with Piper and the `en-us-libritts-high` voice, trained on LibriTTS
  (Zen et al., 2019), CC BY 4.0.
- **Video backgrounds and trailer footage:** the trailer uses frames recorded from the game itself. The story
  background clips and the trailer's city and ward shots come from video files supplied by the project owner. Their
  licence terms have not been confirmed.
- **Fonts:** Anton, Anonymous Pro, Source Sans 3 (SIL Open Font License 1.1; licence texts in `assets/fonts/`).
- **Software:** Panda3D, panda3d-gltf, panda3d-simplepbr (BSD licences), numpy (BSD), pytest (MIT).
- **3D models:** third-party models from Sketchfab and other sources. Each is credited in `CREDITS.md`,
  `assets/manifest.json` and `docs/LICENCE_FINDINGS.md`.

> **Licence warning.** No third-party asset is cleared for commercial use. Some are non-commercial only (CC BY-NC).
> Some are fan models of commercial characters. Some have no verified source. One story background clip
> (`flashback_street.mp4`) is still a watermarked stock preview, and a box covers the watermark in the game. The game is
> for study and demonstration only. Check `docs/LICENCE_FINDINGS.md` before any public release.

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip` cannot install Panda3D | Use Python 3.12 or 3.13 (Panda3D may not install on 3.14). Update pip: `python -m pip install -U pip`. |
| **The 3D window closes by itself or goes black** | Start with **`RUN_GAME_3D_SAFE.bat`** (graphics safe mode). After an unexpected close, the next start switches to safe mode by itself. Error details are saved in **`save/last_error.txt`**; send that file to the developers. |
| **The character is a big yellow ball** | The 3D models did not load. Usually `panda3d-gltf` is missing from the Python that runs the game. Start with `RUN_GAME_3D.bat`, or run `pip install -r requirements.txt` in that same Python. |
| The trailer shows a black screen | Video playback is not available on this system. Press **SKIP TRAILER** or Esc and the game goes on normally. |
| **Too dark** | Press **]** (brighter), or use Settings -> BRIGHTNESS. |
| **"SOMETHING WENT WRONG"** | Press **SHOW DETAILS** and send a screenshot (or `save/last_error.txt`) to the developers. You are back at the main menu, and your save is safe. |
| Flat look, no shadows or fog | Your driver has no GLSL support, or `panda3d-simplepbr` is missing. Run `pip install panda3d-simplepbr` and update the graphics driver. |
| The game is slow | Turn off scare effects in Settings, close other programs and update the graphics driver. As a last resort, set `MASTERMIND_SHADERS=0` (simpler lighting). |
| The mouse cursor is hidden | It is hidden only while you walk a level. Hold Alt, or press P or Esc to pause. |
| No sound | Check F5 (mute) and the sliders (F10). |
| A save does not load | A broken save is ignored and the game starts normally. Saves are in `save/`. Deleting `save/campaign.json` starts a new story. |

## Known limitations

- **Not tested on Windows or on a real GPU.** All tests ran on Linux. The 3D game, the shader pipeline and every
  screenshot ran offscreen with Mesa llvmpipe, a CPU-based OpenGL renderer. Frame rate and driver behaviour on real
  hardware have not been measured.
- **Trailer sound.** The trailer's sound levels were measured, but the mix has not been listened to on real speakers.
- **Main Corridor and the other `room_2` halls** (levels 1.1 to 3.3) still look light grey with white furniture under
  the shader pipeline. The other rooms were darkened on 13 Dec 2026; these halls need one more fix.
- **Mouse look** needs a real window, so the offscreen tests could not cover it. The camera logic behind it is tested.
- Infected positions are not kept in a mid-level save. When the level is continued, they start their patrols again.
- The figures in the fog are decoration only. They never attack, block your way or appear on the map.
- Earlier screenshots and reports are kept in `docs/` (older screenshots in `docs/screenshots/`).
