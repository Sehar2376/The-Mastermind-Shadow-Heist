# 3D AI audit: the infected in field mode (Phase 4, 29 Nov 2026)

This audit reads the source and runs the tests. It changes nothing: no AI was redesigned, no coordination was added
and no adaptive difficulty was added.

**Source files:**
- `world/enemy.py`: enemy FSM, perception and movement.
- `world/simulation.py`: noise and hearing, player, doors, catching.
- `world/grid.py`: grid, Bresenham line of sight, `GridGraph`.
- `ai/pathfinding.py`: BFS, DFS, Dijkstra and A*.
- `world/collision.py`: circle-against-grid collision.
- `world/levelgen.py`: patrol routes and enemy count per mission.
- `ds/circular_list.py`: patrol route.
- `ds/queue.py`: noise queue.

**Evidence:**
- `tests/test_enemy_ai.py` has 17 tests. They are headless logic tests on the real simulation code.
- `tests/test_phase4_navigation.py::test_in_the_window_an_infected_patrols_sees_chases_and_catches...` runs in the
  Panda3D window (offscreen, software renderer). It shows that a patrol walks, that a player in front of the infected
  is seen, chased and caught, and that the caught screen buttons work.
- Not tested on a real GPU or on Windows.

| Behaviour | Status | Where / algorithm | Evidence |
|---|---|---|---|
| Patrol | **Fully implemented and tested** | `Enemy._patrol`: looping waypoint route in a circular linked list; unreachable waypoints are skipped | `test_an_enemy_patrols_a_looping_route_forever`, `test_a_waypoint_that_cannot_be_reached...`; window test |
| Detection (FOV + range + line of sight) | **Fully implemented and tested** | `Enemy.sees`: range 7 tiles (3.5 when sneaking), 110° view cone, close sense 1.2 tiles, line of sight by Bresenham (`GridWorld.line_of_sight`); closed doors block sight | `test_an_enemy_sees...`, `test_no_sight_beyond_range_behind_the_back_or_through_a_wall`, `test_sneaking_halves...`; window test |
| Hearing | **Fully implemented and tested** | `FieldSimulation._drain_noise`: player noise by movement mode is queued and spread around corners with Dijkstra (`dijkstra_costs` on `SoundGraph`); `Enemy.hear` → INVESTIGATE | `test_a_loud_noise_sends_an_enemy_to_investigate...`, `test_a_noise_behind_a_wall_is_quieter...`, `test_an_enemy_busy_chasing_ignores_new_noise` |
| Investigating | **Fully implemented and tested** | INVESTIGATE state, 10 s limit | the hearing tests above |
| Chasing | **Fully implemented and tested** | `Enemy._chase`: straight at the player when close, else an A* path (`astar_path`) re-planned every 0.4 s or when the player changes tile; 3.6 tiles/s | `test_seeing_the_player_starts_a_chase...`, `test_a_chase_goes_round_walls_with_a_star`; window test |
| Attack / catch | **Fully implemented and tested** | ATTACK: 0.5 s in contact within 0.9 tiles → `catch_player` → CAUGHT | `test_seeing_the_player_starts_a_chase_and_contact_catches_them`; window test (caught + TRY AGAIN) |
| Searching | **Fully implemented and tested** | `_begin_search` / `_search`: go to the last known place, then check nearby tiles from a BFS area (`bfs_distances`), 8 s | `test_losing_the_player_turns_a_chase_into_a_search_and_then_a_patrol` |
| Returning to patrol | **Fully implemented and tested** | SEARCH → PATROL when the timer ends | same test |
| Obstacle navigation | **Fully implemented and tested** | A* on the grid graph (walls and closed doors are not passable); failure → nearest reachable tile; stuck detection after 1.5 s | `test_a_chase_goes_round_walls_with_a_star`, `test_an_unreachable_player_never_hangs_the_enemy` |
| Collision | **Fully implemented and tested** | `collision.move`: circle (radius 0.3) against wall tiles, axis-separated sliding; used by the player and the infected | world and collision tests; the walking tests in both campaigns |
| Multiple-enemy coordination | **Not implemented** (on purpose) | Each enemy decides alone. They only share an A* budget per step (3 calls) so many enemies cannot freeze the game. There is no flanking, calling for help or sharing of player positions | `test_two_enemies_both_notice_and_share_the_path_budget` (the budget only) |
| Difficulty behaviour | **Partially implemented: count only, not adaptive** | Enemy count = mission number: 1 in M1, 2 in M2, 3 in M3 (`levelgen.build_level`, `enemy_count`). Speeds, ranges and timers are fixed constants in `settings.py`. The FSM does not adapt to the player. `ai/__init__.py` says adaptive difficulty is planned for Phase 6 | patrol count per level (`tools/level_hash.py` data) |
| Determinism | **Fully implemented and tested** | Seeded random source | `test_the_same_seed_gives_the_same_decisions` |
| Pause | **Fully implemented and tested** | `FieldSimulation.pause` stops the infected and the clock | `test_enemies_freeze_while_paused`; window pause tests |
| Reasons log | **Fully implemented and tested** | `Enemy._go` records time, state and reason | `test_the_decision_log_records_time_states_and_the_reason` |

**Algorithms used (with evidence):**
- **FSM:** `EnemyState`, with states PATROL, INVESTIGATE, CHASE, ATTACK and SEARCH.
- **A\*:** chase and obstacle paths.
- **BFS:** the search area (`bfs_distances`). The route assistant also uses BFS, but that is outside the 3D AI.
- **Dijkstra:** how sound spreads.
- **Bresenham:** line of sight.
- **DFS:** in `ai/pathfinding.dfs_reachable`, used only by `FieldSimulation.path_exists`, which the level-layout tests
  call to check reachability. It is **not** used by the infected.

**Scripted only:** nothing in the infected AI is scripted.
- Patrol routes come from data: two waypoints per patrol, built by `levelgen`. They are protected and unchanged, and
  their hashes match v3.
- Auto-Play is the one exception, a demo feature: it switches off the infected's sight and hearing for its own run only.
  See `PHASE4_FINAL_REPORT.md`.

**Patrol hashes:** all 9 levels hash identically to v3 before and after Phase 4 (`tests/test_phase4_protection.py`).
