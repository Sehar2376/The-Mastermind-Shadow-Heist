# Logic And Technology Chart

Technical notes for the project demonstration. This is NOT part of the story. Complexity: V rooms, E paths, n items.

Generated from `data/tech_chart.json`, the file the in-game *Logic and Technology Chart* reads. It is **not** part of the story. Only systems that exist in the code are listed.


## Data Structure

| Item | Used for | Cost |
|---|---|---|
| Stack (own, ds/stack.py) | The state manager's screen stack (menu, route, puzzle on top). | push/pop O(1) |
| Queue (own, ds/queue.py) | State changes queued by screens; applied after each handler. | enqueue/dequeue O(1) |
| Hash map (own, ds/hash_map.py) | Lookups by id: rooms, clues, characters. | get/put O(1) average |
| Min-heap (own, ds/min_heap.py) | Priority queue for Dijkstra and A*. | push/pop O(log n) |
| Circular list (own, ds/circular_list.py) | Looping sequences. | next O(1) |
| Ring buffer (own, ds/ring_buffer.py) | Fixed-size history. | enqueue/dequeue O(1) |
| Graph (own, ds/graph.py) | The building: rooms are nodes, paths are edges (some one-way, some blocked). | O(V + E) space |
| Event queue of noises | Field mode: the player's noise events wait in a queue until the simulation spreads them. | enqueue/dequeue O(1) |
| Circular list patrol route | Field mode: each infected walks a looping route of waypoints with next-pointers. | next O(1) |

## Algorithm

| Item | Used for | Cost |
|---|---|---|
| BFS | Route with the fewest rooms; compared on the review screen. | O(V + E) |
| Dijkstra | Fastest route in minutes. | O((V + E) log V) |
| A* | Fastest route, checking fewer rooms; the assistant's advice. | O((V + E) log V) worst |
| Bresenham line (world/grid.py) | Field mode: line of sight between an infected and the player; a wall or closed door on the line blocks sight. | O(length) |
| A* on the tile grid (GridGraph) | Field mode: infected walk and chase around walls; re-planned every 0.4 s, with a shared budget per step. Octile heuristic, no corner cutting. | O((V + E) log V) worst |
| BFS search area | Field mode: after losing you, an infected checks tiles within 4 steps of your last known position. | O(V + E) |
| Dijkstra sound map (SoundGraph) | Field mode: a noise spreads around corners and is muffled by walls and doors; an infected hears it if enough loudness reaches its tile. | O((V + E) log V), limited by loudness |

## Logic

| Item | Used for | Cost |
|---|---|---|
| Clue chain (dependency graph) | A puzzle needs clues and gives clues; the planner turns this into order rules. | O(P) per check |
| Finite story state (campaign session) | Which scene or level comes next; flashbacks are ordinary scenes placed in the flow. | O(1) per step |
| Modular arithmetic | Gear Chamber: dials wrap round; the click counts form a small linear system. | O(gears) |
| Fixed time step with axis-separated collision | Field mode: small sub-steps, X then Y, so bodies slide along walls and never tunnel through them. | O(distance / substep) |

## Game Ai

| Item | Used for | Cost |
|---|---|---|
| Rule-based hint system | Route hints come from A*; puzzle hints are three authored levels. No machine learning. | O(1) per puzzle hint |
| Finite-state machine (world/enemy.py) | Infected states: Patrol, Investigate, Chase, Attack, Search; every transition is logged with its reason. | O(1) per decision |

## Technology

| Item | Used for | Cost |
|---|---|---|
| Python 3.12, standard library | All game logic. No third-party packages needed. | - |
| JSON data files | Story, levels, puzzles, hints, briefings: writers change text without touching code. | - |
| pytest | Automatic tests for logic, story order and the screens. | - |
| Panda3D (ui/panda_app.py) | The 3D window for field mode; menus, story and puzzles show in its console panel. Verified offscreen only in the tests. | - |
