# Implementation report

Statuses: **IT** implemented and tested, **INT** implemented but not fully tested, **P** partially implemented, **NI** not implemented, **B** blocked.

| Requirement | Status | Notes |
|---|---|---|
| Compare both ZIPs | IT | `docs/COMPARISON_REPORT.md` |
| Game loop, states, menu, restart, return to menu, cleanup | IT | The state stack (older code) plus field mode, Panda3D frame loop; level exit clears the throw-away session |
| Player movement on a grid, stops at walls and outside the map, no tunnelling, no corner sticking | IT | `world/collision.py`, `tests/test_world.py` |
| Camera / world view | IT | `world/camera.py` (text), follow camera in Panda3D |
| Pause and resume, restart | IT | text, simulation and Panda3D actions |
| Interact with objects, enter rooms, inspect, trigger puzzles | IT | terminals open the real `PuzzleState`; rooms give clues |
| Enemy AI: patrol, investigate, chase, attack, search; sight, wall obstruction, hearing, many enemies, unreachable targets, oscillation | IT | `world/enemy.py`, `tests/test_enemy_ai.py` |
| DSA preserved and reused | IT | A*, BFS, Dijkstra, queue, circular list reused by the AI |
| Emma/Ryan first meeting, recruitment flashbacks, Sophia and Daniel, four finale callbacks | IT | `tests/test_flashbacks.py`, `tests/test_restructure.py` |
| Hollow Syndrome progression panel | IT | one data file, three screens |
| 1.1 briefing tabs | IT | `story/briefing.py` |
| Distinct UI styles | IT (text) | Panels and optional colour. Colour on a real terminal was **not** looked at |
| Puzzle interaction flow, `solve` hidden | IT | |
| Three-level hints, scoring | IT | Hints 1 and 2 never contain the answer (tested for all 31 puzzles) |
| Gear Chamber | IT / INT | Mechanics and answer unchanged, picture, rig, feedback tested. Whether it is "challenging but fair" needs a human playtest |
| Logic and Technology chart | IT | in-game screen and `docs/LOGIC_AND_TECHNOLOGY.md`; lists only implemented systems |
| Interactive tutorial | IT | Field Training (`core/training.py`) teaches walking, rooms, terminals, the puzzle screen, hints, submitting, the exit. It does not teach survival against the infected (none in the course) |
| Level selection, direct testing, isolation, restart, back | IT | route mode and field mode; save file byte-identical after testing |
| Test an individual puzzle (Gear Chamber) directly | **P** | Start level 2.1 in field or route mode from Level Select. There is no "open one puzzle by name" shortcut |
| Reset temporary test progress | **P** | `restart` resets the level; returning to the list drops the whole test session. No separate "reset test progress" command |
| Professor identity timing, ending text | IT | |
| Panda3D: window, 3D scene, models, camera, movement, collision, puzzles, menus | **INT** | All tested OFFSCREEN with the software renderer. A real on-screen window needs a display, which this environment does not have, so a visible window was **not** verified |
| Panda3D models and textures | **P** | Only Panda3D's built-in box and smiley, a font, and a texture made in code. The project has no artwork |
| Room transitions in 3D | **P** | Rooms are one connected map; entering a room triggers its clues and story lines. There are no doors or loading transitions |
| Campaign progression in the graphical game | **NI** | Field mode is a testing/practice mode. The campaign (scoring, route planning, save) is still the route-planning game |
| Sound, music, animation, real models | NI | |

## What is deliberately not claimed
* The window was not seen on a screen.
* The field levels are generated from each level's rooms and paths (the infected counts and patrols come from a fixed rule, not from story data).
* Many enemies do not avoid each other.
