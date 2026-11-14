# Comparison report: older ZIP vs latest ZIP

**Older ZIP** = `mastermind_the_shadow_heist_callbacks.zip` (initial tests: 1169 passed).
**Latest ZIP** = `mastermind_story_ui_update.zip` (initial tests: 1204 passed).
Both are branches of the same text-engine project: the older one carries the story canon (flashbacks and the four finale callbacks),
the latest one carries the UI, hints, Gear Chamber, level select and tech chart. Neither contained the other.

| Area | Older ZIP | Latest ZIP | Integrated |
|---|---|---|---|
| Story: four recruitment/introduction flashbacks (Emma, Ryan, Sophia, Daniel) with trigger, way in, way out | Yes (richer canon: Hale, the invoice, the old mine survey) | Yes, but thinner text and no transition data | Older canon kept; scene model has trigger and transitions |
| Four separate finale callbacks (Hale, Leah, Rourke, Noah) | Yes | **Missing** (one narrated block) | Restored |
| Emma and Ryan first-meeting flashback | No | Yes | Kept, rewritten to match the older canon |
| Limited opening, motivations hidden until their memory | Yes | Yes | Latest opening + Hollow Syndrome panel |
| Hollow Syndrome four-stage panel | No | Yes | Kept |
| Distinct UI looks (panels), Level 1.1 tabbed briefing | No | Yes | Kept |
| Puzzle flow (inspect / start / submit / return), `solve` hidden | No | Yes | Kept |
| Three-level on-request hints with score cost | No | Yes | Kept (applied to the older puzzle data) |
| Gear Chamber picture, test rig, feedback | No | Yes | Kept |
| Logic and Technology chart | No | Yes | Kept; now also lists the field-mode algorithms |
| Level Select, direct testing, campaign save, Continue | No | Yes | Kept; level select can also start FIELD MODE |
| Identity-safe recording and 3.3 intro | No (recording points at "who sent you") | Yes | Kept: only the two most pointed sentences were removed; "Ask yourself who sent you" stays because Daniel's callback quotes it |
| Pygame foundation | **Parked, dead** (`ui/fallback_pygame/*.parked`: they import modules that no longer exist) | Same parked files | Left parked as reference. Not restored: nothing imports them and they cannot run |
| Panda3D | `scripts/check_panda3d.py` only; no window code | Same | **New:** `ui/panda_app.py` |
| Grid world, player movement, collision, camera | **None in either** (the game was route planning in text) | None | **New:** `world/` |
| Enemy AI (patrol, investigate, chase, attack, search), line of sight, sound | None (infected existed only in story text) | None | **New:** `world/enemy.py`, `world/simulation.py` |
| DSA: stack, queue, hash map, min-heap, circular list, ring buffer, graph, BFS, DFS, Dijkstra, A* | Implemented and tested (route planning) | Same | Same, and now reused by the field AI |
| Interactive tutorial | No (the "Skill Check" is team skill coverage) | No | **New:** Field Training |

## Regressions found
* Latest ZIP lost the four separate finale callbacks and the richer flashbacks (it was built from the base, not from the older branch). Restored.
* Neither ZIP has real-time movement, collision or enemy AI. That was never lost: it was never built. It is new work.
