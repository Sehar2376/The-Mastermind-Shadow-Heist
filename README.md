# The Mastermind: Shadow Protocol

*Plan. Strategize. Escape.*

A single-player strategy and puzzle game. You play the Professor: choose a team of
specialists, plan a route through a building, solve puzzles and handle surprises.
It is a university project that shows data structures and algorithms (graphs, BFS,
DFS, Dijkstra, A*, stacks, queues, priority queues, hash maps, trees) and a
**rule-based** game AI.

> **The AI is rule-based. There is no machine learning anywhere in this project.**
> Route suggestions are classic search algorithms. The assistant, character
> behaviour and difficulty adjustment (Phase 6) are written as explicit rules
> with explanations the player can read.

**Status: Phase 4A of 7.** The game logic for missions, characters, team selection and
route planning is finished and tested, and can be played in a text screen. The 3D screens
(Panda3D) arrive in Phase 4B.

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
python main.py --ui text --demo     # a scripted tour of the whole flow (good for demonstrations)
python main.py --mission data/missions/mission3.json
```

| Option | Meaning |
|---|---|
| `--ui text` | Front end. `text` now; the Panda3D front end is added in Phase 4B. |
| `--demo` | Play a fixed list of commands and print every screen. |
| `--mission PATH` | Mission file (default `data/missions/mission1.json`). |
| `--roster PATH` | Character file (default `data/characters.json`). |
| `--seed N` | Random seed (default 1337). Same seed, same game. |
| `--log-level LEVEL` / `--no-log` / `--log-file PATH` | Logging control. |

## How a game goes (text commands)

Headquarters -> **Team selection** -> **Mission briefing** -> **Route planning** -> Plan confirmed.

| Command | Does |
|---|---|
| `up`, `down` (also `left`, `right`) | Move the highlight |
| `select` | Pick or drop a specialist |
| `ok` (or just Enter) | Accept and go forward |
| `back` | Go back one screen (your team choice is kept) |
| `algo` | Next route algorithm: BFS, Dijkstra, A* |
| `compare` | Show or hide the side-by-side comparison table |
| `help`, `quit` | List commands, leave the game |

## The three missions

| Mission | Team | Checkpoints | What it shows |
|---|---|---|---|
| 1. The Clockwork Archive | 2 | Prototype Lab, any order | BFS (fewest hops: 3 hops, 14 min) vs Dijkstra and A* (4 hops, 9 min) |
| 2. The Midnight Gala | 3 | Control Room then Ballroom, **fixed order** | A one-way zip-line; the team's observation skill can fall short |
| 3. The Final Protocol | 3 | Records, Shaft, Workshop, **any order** | The planner tries the orders and finds the fastest (27 min) |

## Route planning

A request names a start, a goal and required checkpoints (fixed or any order).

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
  "required_skills": {"logic": 6, "technology": 6},
  "locations": [{"id": "atrium", "name": "Atrium", "description": "...", "x": 0, "y": 0, "z": 0}],
  "connections": [{"from": "atrium", "to": "gallery", "minutes": 2},
                  {"from": "balcony", "to": "rooftop", "minutes": 6, "bidirectional": false}]
}
```

The loader checks everything (types, ranges, unknown or duplicate ids, self-loops, duplicate
connections, positions all-or-none) and proves the mission is **solvable**. Errors name the
file and the exact place, for example `mission1.json: connections[3].minutes: must be a number
greater than 0.` A bad file never crashes the game; the menu shows the message.

## Project structure

```
main.py                 entry point and options
settings.py             every tunable number and text
core/                   state manager, screens (states), actions, timestep, rng, logging, errors
mission/                models, loader, mission graph, characters, team rules, route planner
ds/                     our own data structures
ai/                     search algorithms (pathfinding)
ui/text_ui.py           text front end        ui/fallback_pygame/  parked 2D code (see its README)
data/                   characters.json, missions/
persistence/            SQLite save/load (Phase 7)
tests/                  pytest tests (logic only, no window needed)
scripts/check_panda3d.py  checks Panda3D on your computer
assets/ASSETS.md        licence ledger for any art or sound
```

Design rules: game logic never imports an engine (only `ui/` may import Panda3D), every
screen change goes through the state manager, every tunable number lives in `settings.py`.

## Tests

```bash
pytest          # 301 tests, under a second, no window
```

They cover each data structure (compared with Python's own `dict`, `heapq` and `deque` on
random operations), the search algorithms (random mazes against a reference), the data
loader (about 70 bad-file cases), team rules, route planning (hand-checked missions plus 40
random graphs checked against a brute-force optimum) and the whole screen flow.

## Demonstrating Phase 4A (about 5 minutes)

1. `python main.py --ui text --demo` and talk through each screen as it appears.
2. At route planning, point at the three results for Mission 1: **BFS 3 hops / 14 minutes,
   Dijkstra and A\* 4 hops / 9 minutes.** Fewest steps is not fastest.
3. Show the comparison table: A* examines fewer locations than Dijkstra for the same route.
4. Run `python main.py --mission data/missions/mission3.json` and show the planner choosing
   the fastest of the six checkpoint orders (27 minutes).
5. Play Mission 2 with Alex, Sarah and Daniel: the briefing shows `[MISSING] observation`.
6. Run a bad file (`--mission nothing.json`) to show the clear error, not a crash.
7. Open `ds/hash_map.py` or `mission/route_planner.py` and read the complexity in the docstring.
8. Run `pytest` and show the count.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 1-3 | Foundations, data structures, search algorithms | Done |
| **4A** | Mission graph, characters, team selection, route planning (logic and text screen) | **Done** |
| 4B | Panda3D shell: headquarters, team selection, 3D mission map with the route | Next |
| 5 | Puzzles, objectives, events (priority queue), undo (stack), decision tree | Planned |
| 6 | Rule-based assistant, character FSM, decision scoring, adaptive difficulty, results screen | Planned |
| 7 | SQLite save/load, audio, final testing and polish | Planned |

**Fallback plan** (if 3D runs late), in order: simple primitive shapes instead of models;
clicking between locations instead of free walking; a 2D screen from the parked pygame code;
this text screen.

## Assumptions and limits

* The Professor always leads; the player picks 2 or 3 specialists per mission.
* A skill counts as covered if the best person on the team (Professor included) reaches the level.
* Travel time is in minutes per connection. BFS ignores time on purpose; Dijkstra and A* use it.
* `RingBuffer` and `CircularLinkedList` are left over from Phase 3 and unused so far; they will
  be used in Phase 5/6 or removed.
* The old 2D "Shadow Heist" game is not part of this project. Keep your Phase 3 zip (or tag it
  in git: `git tag shadow-heist-phase3`) if you want it.
* Text screen only so far; there are no puzzles, events or saving yet.
