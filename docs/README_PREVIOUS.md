# Mastermind: Shadow Heist

*Storyline: THE LAST FORMULA*

*Plan. Strategize. Escape.*

A single-player strategy and puzzle game set in the story of the same name. In the story you play Emma or Ryan
(the classic mode, `--classic`, lets you play the Professor and pick a team). You plan a route through a building, solve puzzles and handle surprises.
It is a university project that shows data structures and algorithms (graphs, BFS,
DFS, Dijkstra, A*, stacks, queues, priority queues, hash maps, trees) and a
**rule-based** game AI.

> **The AI is rule-based. There is no machine learning anywhere in this project.**
> The assistant's advice comes from classic search algorithms. Character behaviour and
> difficulty adjustment (Phase 6) are written as explicit rules with explanations the
> player can read.

> **The assistant never acts on its own.** The player plans their own route. Hints
> appear only when the player asks for them, **every hint is counted, and every hint
> costs points.** After the route is submitted it is compared with the assistant's best
> route.

**Status: Phase 4B, step 1 of 7 phases (plus a gameplay-UX pass on the text screen).** The game logic for missions, characters, team
selection, the player-built route, on-request hints and scoring is finished and tested, and
can be played in a text screen. The Panda3D screens are the next step of Phase 4B.

## Phase 4 final build (29 Nov 2026): how to launch

* **3D window (Panda3D):** `pip install -r requirements-3d.txt`, then `python main.py --graphical`
  (Windows: double-click `RUN_GAME_3D.bat`; Linux/macOS: `./run_game_3d.sh`).
* **Watch the Story (Auto-Play):** in the 3D window, on the Headquarters screen, click
  **WATCH THE STORY (AUTO-PLAY): EMMA** or **... RYAN**. Pause/Resume: the button or **F11**. Exit: the button or **F12**.
  Auto-Play uses an in-memory save and profile: your real `save/` files are never read or written.
* **Text game / Classic Mode:** `python main.py` (story) or `python main.py --classic`.
* **Tests:** `pip install -r requirements-dev.txt`, then `python -m pytest -q`.
* **Step-by-step demo guide** (install, normal play, Developer/Test Mode M1/M2/M3, puzzle Complete/Back, exit): `DEMO_GUIDE.md`.
* What changed in Phase 4, the exact test results and the known limitations: `docs/PHASE4_FINAL_REPORT.md`.
  Separate reports: `docs/PHASE4_NAVIGATION_INPUT_REPORT.md`, `docs/PHASE4_DEVMODE_REPORT.md`, `docs/PHASE4_3D_AI_AUDIT.md`,
  `docs/PHASE4_FILE_INVENTORY.md`.
  Licence findings: `docs/LICENCE_FINDINGS.md`. **Windows and real-GPU testing have NOT been done** (see the report).

## Windows quick start (Story V4 final package)

**What you get.** The game is played in a **text window** (the terminal). That is the complete, tested way to play: the
story (Emma's or Ryan's route), missions, route planning, puzzles, hints, saving and Continue. An **optional, experimental
Panda3D window** also exists (`python main.py --graphical`: a 3D field mode, with menus, story and puzzles still in the
console). It needs the `panda3d` package, it is not the finished graphical version, and it has not been tested on Windows.

1. **Extract the ZIP.** Right-click `Mastermind_Shadow_Heist_Story_V4_Final.zip`, choose *Extract All...*, and open the
   extracted `Mastermind_Shadow_Heist` folder (the one that contains `main.py` and `RUN_GAME.bat`).
2. **Install Python** if you do not have it: Python **3.12 or 3.13** from https://www.python.org/downloads/ (3.11 also
   runs the text game). In the installer, tick **"Add python.exe to PATH"**.
3. **Double-click `RUN_GAME.bat`.** The first time it creates a virtual environment in `.venv` and installs
   `requirements.txt` (pytest and Panda3D; this needs internet). Then it starts the game. Later runs start faster.
   Extra options are passed on, for example `RUN_GAME.bat --demo` or `RUN_GAME.bat --classic`.
4. **Start it by hand** (Command Prompt, inside the project folder):
   ```bat
   py -3.13 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python main.py
   ```
   `python main.py` starts the story. Other ways to start: `python main.py --demo --no-log` (the whole story plays
   itself, Emma's route), `python main.py --classic` (the original single-mission game), `python main.py --graphical`
   (the optional Panda3D window). If `py -3.13` is not found, use `py -3.12` or `python`.
5. **Run the tests:** `python -m pytest -q` (after step 4). `tests/test_panda3d.py` is skipped when Panda3D is not installed.
6. **Optional Panda3D:** only `--graphical` needs it. `python scripts/check_panda3d.py` reports whether it works on your
   computer. Panda3D supports Python 3.12 and 3.13; on 3.14 it may not install.
7. **If something fails:**
   * *"Python was not found"*: install Python (step 2) with "Add python.exe to PATH", then run `RUN_GAME.bat` again.
   * *Installing requirements.txt failed*: the launcher says so and waits. The text game needs no extra packages, so press
     a key to play anyway. To fix it, check the internet connection, or use Python 3.12 or 3.13 (usually Panda3D is the cause).
   * *A broken `.venv`*: delete the `.venv` folder and run `RUN_GAME.bat` again.
   * *The game stops with an error*: the window stays open with the message; the exit code is shown.
   * Saved progress lives in the `save` folder (created on first save). Delete it to start completely fresh.

## Setup

Use **Python 3.12 or 3.13** in a virtual environment. Phase 4A uses only the Python
standard library, so any recent Python runs it. Panda3D (Phase 4B) officially announced
support for 3.12 and 3.13; 3.14 may work but is not confirmed, so check first with
`python scripts/check_panda3d.py` before relying on it.

```bash
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate
pip install -r requirements-dev.txt      # pytest (the game itself needs nothing)
```

For the 3D front end (from Phase 4B): `pip install -r requirements-3d.txt`.

## Run

```bash
python main.py --ui text            # play in the terminal
python main.py --ui text --demo     # plays a whole mission automatically (good for demonstrations)
python main.py --mission data/missions/mission3.json
```

| Option | Meaning |
|---|---|
| `--ui text` | Front end. `text` now; the Panda3D front end is added in Phase 4B. |
| `--demo` | Play a whole mission automatically (any mission) and print every screen. A script plays it: it already knows the best route and asks for no hints, so it is not a measure of how hard the game is. |
| `--mission PATH` | Mission file (default `data/missions/mission1.json`). |
| `--roster PATH` | Character file (default `data/characters.json`). |
| `--seed N` | Random seed (default 1337). Same seed, same game. |
| `--log-level LEVEL` / `--no-log` / `--log-file PATH` | Logging control. |

## The story

```bash
python main.py                 # the story (default)
python main.py --classic       # the original single-mission game
python main.py --demo          # the whole story plays itself, start to THE END
```

Year 2049. Hollow Syndrome (Fog, Flat, Drift, Hollowing) has taken forty-one million minds. A kind, patient voice on an old
radio, who calls himself only "the Professor", offers Emma Carter and Ryan Mitchell a way into Erebos, a sealed research
institute under Calder Ridge. He guides them level by level. The story follows the MASTERMIND SHADOW HEIST Official Story Document; its text lives in `data/story/`.

You play **Emma** (the researcher) or **Ryan** (the engineer). Nobody on the team knows who the Professor is.
The crew grows as the story goes on. The Professor never appears in person before the final confrontation. He speaks by radio.
Dr. Alexander Voss is first named by Dr. Rourke in Level 3.2, and the Professor's identity is revealed in Level 3.3.

Story V4: the two choices are two routes through the same story. Each route has a few observations of its own (Emma notices
medical details, Ryan notices structures), and the last emotional moment belongs to the character you play: Emma and Noah,
or Ryan and his sister Leah. The events, clues and deaths are the same. See `docs/STORY_REVISION.md`.

| Mission | Crew | Levels (each is a map you plan a route through) |
|---|---|---|
| 1. The Forgotten Facility (Easy) | Emma + Ryan | 1.1 The Entrance, 1.2 The Security Room, 1.3 The First Discovery |
| 2. The Hidden Identity (Medium) | + Sophia | 2.1 The Underground Entrance, 2.2 The Containment Zone, 2.3 The Missing Research Team |
| 3. The Truth Behind Erebos (Hard) | + Daniel | 3.1 The Forgotten Archives, 3.2 The Truth Beneath, 3.3 The Final Vault |

Between levels there are cutscenes (press Enter to turn the page). Notes and radio calls appear the first time you
enter a room. The recording of Dr. Rourke (LOG 311) plays after Level 3.2. After 3.3 the man behind the radio walks in, and the story ends.

How a level works is the same as the classic game: visit every CHECKPOINT (some levels need them in order), reach the
GOAL, submit, and compare your route with BFS, Dijkstra and A*. Each level's checkpoints are the story's objectives
(find the security card, restore the power, decode the message ...).

**Editing the story:** all text lives in `data/story/campaign.json` (cutscenes, results) and `data/story/level_*.json`
(maps, and the notes and radio lines under `on_arrive`). `{lead}` in text becomes the name of the character you chose.
The loader checks every file, including that each level can be done by that mission's crew.

**Puzzles (Stage 2, logic done):** the `puzzles/` package has the base class (3 attempts, lockout, free retry on a typo),
eight puzzle types (keypad, password, wires, symbols, chemicals, ordering, cipher, gears), the clue chain
(`puzzles/chain.py`: a room's puzzle needs clues and gives clues) and a loader. All 31 puzzles of the nine levels are in
`data/story/puzzles.json`. Tests check that every level can be finished and that the needed clues contain each answer.

**Planner rules (Stage 2b):** the route planner now understands ORDER RULES (`RouteRequest.before`). If room B's puzzle
needs a clue from room A, then A must come before B, and a room only counts when it is reached AFTER its clue rooms.
Free-clue side rooms (Service Yard, Service Ladder, Observation Gallery) become required stops. The rules are built
from `data/story/puzzles.json` (`puzzles/rules.py`, `story/rules.py`) and shown on the briefing as `RULE` lines.
Fixed-order levels (1.2, 1.3, 2.2, 3.3) need no rules.

**Puzzle screen (Stage 3):** in a story level, a room with a puzzle shows `PUZZLE` and the command `solve` opens the
puzzle screen (`core/puzzle_states.py`, drawn by `ui/text_ui.py`). It shows the scene, the instructions, the clues that
matter, and the attempts left. Type the answer and press Enter. Three wrong answers lock the puzzle and add 3 minutes;
`reset` gives the attempts back; `clues` lists every clue; `back` leaves (progress is kept). A puzzle is locked until its
clues are found. In the real game a level cannot be finished until every puzzle is solved
(`puzzles_required`, switched on by `main.py`), and the goal room stays sealed until then. What happens in the story when
a puzzle is solved (radio calls, discoveries) is the puzzle's `story` list in `data/story/puzzles.json`, and what the building does
when a puzzle locks out is its `lockout` list; a room's
`on_arrive` lines only describe what the crew sees on entering, never the result of its puzzle.

**Not built yet (planned next):** zombie encounters when
a puzzle goes wrong, an inventory of cards and documents, checkpoints after dying, and the 3D environment.

## How to play the classic game (quick start)

```bash
python main.py --ui text          # Mission 1 (the easiest, a good first game)
```

You are the Professor. Plan the route for your crew through a building:

1. **TEAM**: pick your specialists. The screen shows only the skills this mission needs.
2. **BRIEFING**: read the objective. Places are labelled **START**, **CHECKPOINT** and **GOAL**.
3. **ROUTE**: travel room by room. Visit every CHECKPOINT, then reach the GOAL.
4. **REVIEW**: submit your route, see your score and compare it with the best route.

### What you see when you start

1. **Welcome screen** with the title. Press Enter.
2. **"Have you played before?"** (asked once, ever). Choose `1` for a short guide, or `2` to skip it.
3. **Main menu**: New Game, How to Play, Exit.
4. Then the four steps above. Each screen ends with **one short footer line** (for example
   `Type a number to travel  |  undo  hint  map  |  help  |  quit`), not a long list of controls.

Things you are told **once** and then never again: the welcome question, a short `TIP:` the first time each
screen appears, and the map the first time route planning opens. They are remembered in
`save/profile.json`, so a returning player is never told the same thing twice.

Bring anything back on request:

| Type | You get |
|---|---|
| `help` (or `?`) | The full list of commands for the screen you are on, and its tip |
| `how` | The how-to-play guide, without leaving the screen |
| `map` | The map, with the team's current position (route planning) |
| `info` | The mission objectives and your team (route planning) |
| `reset` | (main menu only) Forget the welcome and tips so the next start is a first run again. Useful for a demonstration |

The terminal is cleared between screens when the game runs in a real terminal, so only the current screen is
visible. It is not cleared in `--demo` or when output is piped to a file. `python main.py --demo` starts at the
welcome screen and remembers nothing. `--profile PATH` chooses a different profile file.

### Planning your route

* The screen shows **PROGRESS** (a checklist of START, CHECKPOINT(s) and GOAL), **YOUR ROUTE SO FAR**,
  **YOU ARE IN** your current room, and **WHERE TO NEXT?** with the minutes each move costs.
* To travel, **type the number** of a room (for example `2`), or `go 2`, or `go corridor`. You can also
  move the arrow with `up` / `down` and type `ok` (`go` alone does the same).
* When you enter a checkpoint the game announces it (`CHECKPOINT REACHED: ... (1 of 2 done)`).
  If the mission needs the checkpoints **in order**, entering one too early is flagged as "does not count yet".
* **When you reach the GOAL with every checkpoint done, the route is complete.** Walking stops, the
  options disappear and the main action becomes `finish` (or just press Enter). `undo` still works if you
  change your mind. Passing through the goal early, before the checkpoints, is allowed and is only warned about.
* **The map is a picture of the building**, drawn from the rooms' real x, y, z positions and shown once at the
  start of route planning. Type `map` any time to see it again with your current position. Type `info` to see
  the objectives and your team.

```
  MAP  (numbers are minutes of travel; the marker shows where the team is)
   >> YOU <<
    Service--3--Loading Bay--3--Control--3--Server Nook        |
     Gate            |           Room            |             |
    [START]          |       [CHECKPOINT]        |             |
                     |3            |3            |3            |
```

  * `>> YOU <<` is the room the team is in. `(visited)` marks rooms you passed. `[START]`, `[CHECKPOINT]` and
    `[GOAL]` label the important rooms. Numbers on a path are its travel minutes.
  * Rooms on an upper floor are labelled `(upper floor)` and sit in their own column.
  * A path that ends in an arrow (`>`, `v`, ...) is one-way. One-way paths and any path that could not be drawn
    clearly are also written out under the map, for example `Balcony -> Rooftop, 6 min (one-way)`.
  * If a mission has no room positions, or the screen is too narrow, the game prints a plain list instead.
  * The drawing code is `ui/ascii_map.py`. It only reads the mission; it changes nothing.

### Commands

| Command | Does | Screen |
|---|---|---|
| `1`, `2`, ... | Choose that option, pick that specialist, or **travel to that room** | menus, team, route |
| `up`, `down` | Move the arrow `>` | menus, team, route |
| `ok` (or Enter) | Confirm. On the route screen: travel to the room at the arrow; **submit when the route is complete** | all |
| `go`, `walk`, `travel`, `move`, `visit` | Travel: `go 2`, `go lab`. Alone it uses the arrow. Elsewhere it means `ok` | route |
| `select` (`select 2`, `select nina`) | Pick or drop a specialist | team |
| `undo` | Take back your last step (always free) | route |
| `hint` | Ask for the next room. **Costs 5 points** | route |
| `route` | Ask for the whole remaining route. **Costs 25 points** | route |
| `finish` (also `submit`, `done`) | Submit your route (only when it is valid) | route |
| `map`, `info` | Show the map / the mission objectives (free, moves nothing) | route |
| `algo`, `compare` | Show another algorithm's route / show or hide the BFS-Dijkstra-A* table | review |
| `back` | Go back one screen. On the route screen it takes back a step | most |
| `help` (or `?`), `quit` | Show this screen's controls, leave the game | all |

A typo gets a suggestion (`hnt` -> "Did you mean 'hint'?"). A command that exists but is not used on the
current screen is explained instead of being silently ignored. The review is final: after you submit,
`back` does nothing, so nobody can look at the best route and then quietly fix their own.

### The score

The review shows the score as simple arithmetic:

```
Start               100
Time penalty        -20   5 min slower than the best route x 4 points
Hint penalty         -5   1 next-room x 5
                    -----
FINAL SCORE          75 / 100   Professional
```

* **Start** at 100. **Time penalty**: 4 points for every minute slower than the best route.
* **Hint penalty**: 5 per `hint` (next room), 25 per `route` (the whole plan). Never below 0. If the
  penalties add up to more than 100, the screen says "Total would be -70 (the lowest possible score is 0)"
  and names the biggest cause (extra travel time or hints).
* Ratings: 90+ Mastermind **(only with no hints)**, 70+ Professional, 40+ Amateur, below that Rookie.
* **Hints on a finished route are free.** Once your route is complete there is nothing to ask, so the
  assistant says so and charges nothing (the hint count does not change). Every hint that gives real advice,
  including "no route from here" in a dead end, is still counted and charged.
* The hint count belongs to the whole game, so backing out of a screen and returning does not reset it.
* The numbers live in `settings.py`.

### The review: BFS, Dijkstra and A*

After you submit, the review shows the best route with a one-line explanation of the algorithm. Type
`compare` for the table (steps, minutes, rooms checked) and a plain-language summary:

* **BFS** counts *rooms*, not minutes: fewest rooms, not always the fastest.
* **Dijkstra** adds up *minutes* and tries the cheapest room first: the fastest route.
* **A\*** is Dijkstra plus a straight-line guess: the same fastest route, but it checks fewer rooms.

The assistant is always player-controlled: it never chooses a route, moves the team or submits for you.

## The three missions

| Mission | Team | Checkpoints | What it shows |
|---|---|---|---|
| 1. The Clockwork Archive (Easy) | 2 | Prototype Lab, any order | BFS (fewest hops: 3 hops, 14 min) vs Dijkstra and A* (4 hops, 9 min) |
| 2. The Midnight Gala (Medium) | 3 | Control Room then Ballroom, **fixed order** | A one-way zip-line; the team's observation skill can fall short |
| 3. The Final Protocol (Hard) | 3 | Records, Shaft, Workshop, **any order** | The planner tries the orders and finds the fastest (27 min) |

## Route planning (the assistant's side)

The player builds their own route (`mission/route_builder.py`; "undo" is a pop on our own
`Stack`). The code below is what the assistant and the review use. A request names a start,
a goal and required checkpoints (fixed or any order).

* **Fixed order:** shortest path leg by leg: start, checkpoint 1, checkpoint 2, ..., goal.
* **Any order:** a small "travelling salesman" problem. One search from the start and from each
  checkpoint builds a table of distances. Then **backtracking with pruning** tries the orders
  and drops a partial order as soon as it cannot beat the best complete one. At most
  6 checkpoints are allowed (6! = 720 orders in the worst case).
* A route may pass through a checkpoint on the way (that counts) and may revisit a location.
* `verify_route` double-checks any route: right start and goal, every step on an open path,
  every checkpoint visited (in order, if fixed). Tests use it on every plan.
* If a path is blocked (`close_connection`), plans and re-plans route around it, or report
  clearly that no route exists. (Phase 5 events use this.)

## Data structures and algorithms

Everything is written from scratch in `ds/` and `ai/` (the only borrowed tool is Python's
`list`). Each module's docstring gives the time and space cost.

| Structure | File | Used for | Key costs |
|---|---|---|---|
| Graph (adjacency list, open/close edges) | `ds/graph.py` | The mission map | add_edge O(deg), neighbors O(deg), space O(V+E) |
| HashMap (separate chaining, FNV-1a hash, resizing) | `ds/hash_map.py` | Skills, requirements, positions, the graph's adjacency table | put/get/remove O(1) average, resize amortised O(1) |
| Stack (linked list) | `ds/stack.py` | Screen stack, DFS (undo in Phase 5) | push/pop O(1) |
| Queue (growable circular array) | `ds/queue.py` | BFS, pending screen changes | enqueue O(1) amortised |
| MinHeap (priority queue) | `ds/min_heap.py` | Dijkstra and A* (events in Phase 5) | push/pop O(log n) |
| Tree | Phase 5 | Branching story choices | |
| RingBuffer, CircularLinkedList | `ds/` | Kept from Phase 3, not used yet (see Assumptions) | O(1) |

| Algorithm | File | Used for | Cost |
|---|---|---|---|
| BFS | `ai/pathfinding.py` | Fewest-hops route, distances | O(V+E) |
| DFS (explicit stack) | `ai/pathfinding.py` | Reachability checks | O(V+E) |
| Dijkstra | `ai/pathfinding.py` | Least-time route, distance tables | O((V+E) log V) |
| A* | `ai/pathfinding.py` | Least-time route, fewer locations examined | O((V+E) log V) worst case |
| Backtracking with pruning | `mission/route_planner.py` | Best order for checkpoints | O(k!) worst case, k at most 6 |

**A\* on the mission map.** Locations have 3D positions. The heuristic is
`r * straight_line_distance`, where `r` is the smallest minutes-per-unit over all connections.
This never over-estimates, so A* is correct, and a test checks it on every mission.
Without positions the heuristic is 0 and A* behaves exactly like Dijkstra.

## Data files

`data/characters.json` holds the Professor and four specialists, each with four skills
(`logic`, `technology`, `analysis`, `observation`, scored 1 to 10).

A mission file (`data/missions/*.json`):

```json
{
  "id": "mission1", "title": "The Clockwork Archive", "briefing": "...",
  "team_size": 2, "start": "atrium", "goal": "vault",
  "checkpoints": ["lab"], "checkpoint_order": "any",
  "difficulty": "Easy",
  "required_skills": {"logic": 6, "technology": 6},
  "locations": [{"id": "atrium", "name": "Atrium", "description": "...", "x": 0, "y": 0, "z": 0}],
  "connections": [{"from": "atrium", "to": "gallery", "minutes": 2},
                  {"from": "balcony", "to": "rooftop", "minutes": 6, "bidirectional": false}]
}
```

`difficulty` is optional (`Easy`, `Medium` or `Hard`; shown as `Normal` if missing). The loader checks everything (types, ranges, unknown or duplicate ids, self-loops, duplicate
connections, positions all-or-none) and proves the mission is **solvable**. Errors name the
file and the exact place, for example `mission1.json: connections[3].minutes: must be a number
greater than 0.` A bad file never crashes the game; the menu shows the message.

## Project structure

```
main.py                 entry point and options
settings.py             every tunable number and text
core/                   state manager, screens (states), actions, timestep, rng, logging, errors
mission/                models, loader, mission graph, characters, team rules, route planner,
                        route_builder (the player's route), scoring
ds/                     our own data structures
ai/                     search algorithms (pathfinding), the route assistant (hints on request)
ui/text_ui.py, demo.py  text front end and the automatic demo player        ui/fallback_pygame/  parked 2D code (see its README)
data/                   characters.json, missions/
persistence/            JSON save/load (Phase 7)
tests/                  pytest tests (logic only, no window needed)
scripts/check_panda3d.py  checks Panda3D on your computer
assets/ASSETS.md        licence ledger for any art or sound
```

Design rules: game logic never imports an engine (only `ui/` may import Panda3D), every
screen change goes through the state manager, every tunable number lives in `settings.py`.

## Tests

```bash
pytest          # 674 tests, a few seconds, no window
```

They cover each data structure (compared with Python's own `dict`, `heapq` and `deque` on
random operations), the search algorithms (random mazes against a reference), the data
loader (about 70 bad-file cases), team rules, route planning (hand-checked missions plus 40
random graphs checked against a brute-force optimum), the player-built route (random walks
checked against the rules), the hint counter, the score, and the whole screen flow including
the rule that the assistant stays silent unless asked. `tests/test_gameplay_ux.py` covers what a first-time
player types and sees: `go` and number commands, the goal lock, free hints on a finished route, the score
explanation, per-screen controls, typo help, odd input, and plain-ASCII output on every screen.
`tests/test_story.py` covers the campaign file and its error cases, the session (who you play, what scenes follow
each level), the cutscene screens, and complete playthroughs of all nine levels for both characters.
`tests/test_onboarding.py` covers the welcome, the one-time question and tips, the short footer, the map that
opens once, and a profile file that can be missing, corrupt or read-only without ever stopping the game.
`tests/test_ascii_map.py` checks the map: every room and tag is present, one `YOU` marker, every path is drawn
or listed, nothing exceeds the screen width, and 60 random layouts never crash it or lose a path.

## Demonstrating this phase (about 5 minutes)

1. `python main.py --ui text --demo` and talk through each screen. Say clearly that a script plays
   it and already knows the best route (the demo prints this too). Point out that the route
   planning screen shows the map and the rules but **no advice**.
2. Then show the hint cost live: play Mission 1 yourself, type `hint`, and show `Hints used: 1 (-5 points so far)`.
   Finish with the best route: 95 / 100 and "Professional" (never "Mastermind" after a hint).
   Type `route` instead and show the 25-point price (75 / 100). Show that `hint` on a finished route is free.
3. At the review, show the comparison table: your route against BFS (3 hops / 14 min),
   Dijkstra and A* (4 hops / 9 min). Fewest steps is not fastest, and A* examines fewer
   locations than Dijkstra for the same route.
4. Play Mission 1 yourself with no hints, taking the slow 10-minute door
   (Corridor, Lab, Vault): 14 minutes, score 80, "Professional".
5. Run `python main.py --demo --mission data/missions/mission3.json` and show the planner's
   best of the six checkpoint orders (27 minutes). Mission 2 shows fixed order and a one-way path.
6. Run a bad file (`--mission nothing.json`) to show the clear error, not a crash.
7. Open `ai/assistant.py` and show that every request goes through the `HintLog`.
8. Run `pytest` and show the count.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 1-3 | Foundations, data structures, search algorithms | Done |
| **4A** | Mission graph, characters, team selection, route planning (logic and text screen) | **Done** |
| **4B-1** | Player-built route, assistant only on request, hint counting, score, review (logic and text screen) | **Done** |
| 4B-2 | Panda3D shell: headquarters, team selection, 3D mission map where the player picks rooms | Next |
| 5 | Puzzles, objectives, events (priority queue), undo (stack), decision tree | Planned |
| 6 | Rule-based assistant, character FSM, decision scoring, adaptive difficulty, results screen | Planned |
| 7 | JSON save/load, audio, final testing and polish | Planned |

**Fallback plan** (if 3D runs late), in order: simple primitive shapes instead of models;
clicking between locations instead of free walking; a 2D screen from the parked pygame code;
this text screen.

## Assumptions and limits

* The Professor always leads; the player picks 2 or 3 specialists per mission.
* A skill counts as covered if the best person on the team (Professor included) reaches the level.
* Travel time is in minutes per connection. BFS ignores time on purpose; Dijkstra and A* use it.
* `RingBuffer` and `CircularLinkedList` are left over from Phase 3 and unused so far; they will
  be used in Phase 5/6 or removed.
* The old 2D stealth prototype (Phases 1-3) is not part of this project. Keep your Phase 3 zip (or tag it
  in git: `git tag shadow-heist-phase3`) if you want it.
* Text screen only so far; there are no puzzles, events or saving yet.
* The text screen uses plain ASCII only, so it displays correctly in any Windows console.


## Story restructure, puzzle flow, hints and level select

* **Progressive story**: the opening only introduces Hollow Syndrome, Erebos, Emma, Ryan and the Professor. Recruitment
  flashbacks (Emma, Ryan, their first meeting) play when they first doubt him (end of Mission 1). Sophia's and Daniel's
  flashbacks play when they join (Missions 2 and 3). The Professor's identity is only revealed in Level 3.3.
* **Puzzle flow**: enter a room, `inspect`, `start`, type the answer (or `submit <answer>`), `hint`, `return`.
  `solve` still works as a hidden old alias but is never shown.
* **Hints**: three levels, only on request, one at a time; level 3 asks for confirmation first. Costs: see `PUZZLE_HINT_COSTS`.
* **Gear Chamber**: picture, rules, a free test rig (`turn <gear>`, `rewind`) and feedback after a wrong answer.
* **Level Select [TESTING / DEVELOPER]**: main menu. Starts any level in a throw-away session; the real save is never touched.
* **Continue**: the story saves after each real level to `save/campaign.json`.
* Tech notes for the project demonstration: `docs/LOGIC_AND_TECHNOLOGY.md` (also in the main menu).


## Integrated project: run instructions

```
pip install -r requirements.txt        # pytest, and (optional) panda3d for the 3D window
python main.py                         # the text game (route planning + story). Menu: Continue, Level Select, Field Training ...
python main.py --demo                  # the complete story demo (plays itself)
python main.py --graphical             # the Panda3D window (3D field mode; menus, story and puzzles show in its console)
python main.py --graphical --headless --frames 5 --field 2.3     # no window, offscreen, for checks
python main.py --field 2.3             # TESTING: walk level 2.3 on the map, as text
python main.py --level 3.3             # TESTING: route-planning start at level 3.3
python -m pytest -q                    # the full test suite
```
In the menu: `Level Select [TESTING / DEVELOPER]` (type a level such as 2.3, or `field` to switch between route and field mode),
`Walk a Level on the Map [FIELD MODE, TESTING]`, `Field Training`, `Logic and Technology Chart`.
Field mode keys (window): WASD/arrows move, Shift run, Ctrl sneak, E use, P pause, R restart, B back. Text: `w a s d`, `run d`, `sneak a`, `e`, `pause`, `restart`, `back`.
See `docs/COMPARISON_REPORT.md` and `docs/IMPLEMENTATION_REPORT.md`.

**Progressive storytelling and flashbacks.** The story is no longer explained at the start. The opening gives only the
Hollow Syndrome, the danger, Erebos, the mission and the two names. The characters' reasons arrive as MEMORIES, played as
flashback scenes (`"kind": "flashback"` in `data/story/campaign.json`, with a `subtitle`, a `trigger` and a way in and out):

* Emma's and Ryan's recruitment memories play at the end of Mission 1, when they first doubt the Professor.
* Sophia's memory plays when she meets them in Mission 2, and Daniel's when they meet him in Mission 3.
* A level's or mission's `intro_then` / `outro_then` list holds the scenes that follow it (a memory, then the return to
  the present), so a memory never interrupts a level that is being played. The text screen draws a memory with a wavy frame;
  a Panda3D screen can read the same fields.

**Closing callbacks.** The four introductory memories stay where they are. In the last scenes the finale is split so each
character gets one short callback at the moment they die (`outro_then` of Mission 3): Sophia (the weight of her lost team),
Ryan (used), Daniel (regret) and Emma (betrayed). A callback only replays lines the player already heard. Then "The File"
shows Voss reducing the four people to Subject 41-A to 41-D, and the ending screen follows.

**Normal play and assist (practice) mode.** In normal play a clue is announced by its title only ("CLUE FOUND: #1 Notice board at
the gate. Type clues to read it.") and a puzzle screen does not list the clues; the player reads the clue file with `clues`
and works out what matters. Run `python main.py --assist` for practice mode, which shows the clue text when found and on the
puzzle screen. The automatic demo (`--demo`) always runs in assist mode and may use `Puzzle.solution()`; the normal screens
never print a solution.

**Documents.** `docs/story_continuity_audit.md` lists the continuity fixes and the open questions. `docs/graphical_interaction_requirements.md`
records what a future graphical version must do (inspect photographs, interact with objects, open a dedicated puzzle interface).
It is a requirement only: no graphical or 3D gameplay exists yet.

## 3D window, graphics and sound (graphics phases G0-G4, 28 Nov 2026)

Run the red-and-black 3D window:

    pip install -r requirements.txt          # panda3d + panda3d-gltf
    python main.py --graphical               # Windows: RUN_GAME_3D.bat   Linux/macOS: ./run_game_3d.sh
    python main.py --graphical --field 1.1   # testing: start straight in Level 1.1 (3D)

Controls in the 3D level: WASD/arrows move (relative to the camera), Shift run, Ctrl sneak, E use, P pause,
R restart, B back, Q/Z turn the camera, mouse wheel zoom. Everywhere: F1/F2 music volume, F3/F4 effects volume,
F5 mute. Menus: click the red buttons or type commands in the box (the same commands as the text game).

What the window shows: themed menus/story/puzzle screens with character portraits, Level 1.1 in 3D with the approved
Emma model (Ryan's model on Ryan's route) and her idle/walk/run clips, an animated zombie, puzzle-prop terminals,
the exit door and textured grid walls (the level's own walls, unchanged layout). Music changes per screen (menu,
story, flashback, puzzle, investigation, laboratory, horror, zombie chase) with cross-fades; footsteps, zombie
growls/attacks, breathing, puzzle and UI sounds are effects. All audio and UI art is original and generated by
scripts/make_audio.py and scripts/make_ui_art.py. Volumes are saved in save/audio.json.
The text game (python main.py) is unchanged.

## 3D story campaign (final round, 29 Nov 2026)

Two ways to play:

* **3D story campaign** (main game): `RUN_GAME_3D.bat` (Windows) or `./run_game_3d.sh` / `python main.py --graphical`.
  New Game -> choose Emma or Ryan -> the story plays with voices, portraits and subtitles -> each level's briefing ->
  **EXPLORE THE LEVEL IN 3D** (or **CLASSIC ROUTE PLANNER**) -> walk the level, read notes, solve the terminals, reach the exit.
  Progress is saved after every level; **Continue** resumes it; **Chapter Select** replays levels you have finished
  (a replay never changes the save). **Level Select [TESTING]** stays a separate developer tool.
* **Classic Mode** (the original text game, unchanged): `RUN_GAME.bat` or `python main.py`.

Controls in 3D: WASD move, Shift run, Ctrl sneak, E use / read notes, M or Tab map, J journal, Q/Z turn camera,
mouse wheel zoom, P pause, R restart level, B back, F10 sound panel (four sliders: music, effects, dialogue, narration).
Story scenes: Enter / Space / click / NEXT for the next line, SKIP PAGE, AUTO on/off (move on when the voice ends).

What is new: approved room models on the mapped rooms (`data/room_models.json`), automatic doors (they block movement
and sight while closed), a minimap and full map, DISCOVERY panels and a journal (clues, documents, photographs, notes),
narration in a centred scene panel and dialogue in a lower panel with portrait and name, voice-over for every line
(characters speak their own lines, a narrator reads descriptions and flashback narration; Leah, Hale, Ines and Noah are
subtitles only), and the Professor shown and heard only as a radio voice until Level 3.3.
