# Developer / Test Mode report (Phase 4 final, 29 Nov 2026)

**Where:** HQ → **3. Level Select [TESTING / DEVELOPER]** (`core/extra_states.LevelSelectState`). The window buttons
are in `ui/panda_app.py` (`_level_select_buttons`).

**What it lists:** all 3 missions and all 9 levels, from `data/story/campaign.json`:

| Mission | Levels |
|---|---|
| M1 The Forgotten Facility | 1.1 The Entrance, 1.2 The Security Room, 1.3 The First Discovery |
| M2 The Hidden Identity | 2.1 The Underground Entrance, 2.2 The Containment Zone, 2.3 The Missing Research Team |
| M3 The Truth Behind Erebos | 3.1 The Forgotten Archives, 3.2 The Truth Beneath, 3.3 The Final Vault |

## How to use it
- **By mouse:**
  - Click **MISSION 2**: it highlights M2 and its first level (2.1).
  - Or click any **LEVEL x.y**: the selected level turns red and is marked `>`, and the text list also marks it.
  - A notice confirms the choice: "Level 2.2 selected. Press START to launch it."
  - **START LEVEL x.y (Mn)** launches exactly that level.
- **By typing**, in the box **TYPE A COMMAND, THEN PRESS ENTER**:
  - `m1`, `m2` or `m3`: start that mission at its first level.
  - `2.3`: start that level.
  - `5`: start the 5th level in the list.
  - `lead`: switch the lead.
  - `up` / `down`: move the selection.
  - `ok`: start the selected level.
  - `back`: return to HQ.
- **Other controls:**
  - **PLAY AS:** Emma Carter or Ryan Mitchell.
  - **MODE:** ROUTE PLANNING (the normal level game) or WALK THE MAP (3D).
  - **BACK** or **Esc**: return to HQ.
- **Saves:** a level started here is a test copy, and the real campaign save is not changed.

## Fix made
In v3 the window showed "type m1 to start it", but there was no box to type in, and no buttons for missions or levels.
M2, M3 and specific levels could not be chosen with the mouse. The typing box and the buttons above fix this.

**What was already correct:** the logic itself (`LevelSelectState`, `begin_test_level`, `begin_field_level`). Typed
`m2` did start M2 at 2.1; it was just impossible to type in the window. No game logic was changed.

## Verification

Offscreen window, `tests/test_phase4_navigation.py`. For each launch, the test follows the story pages until the level
runs. It then checks the **loaded level** (`FieldState.level_code`, or the session's level for route planning) against
the selection.

| Test | Result |
|---|---|
| Typed `M1`, `M2`, `M3` → loaded 1.1 / 2.1 / 3.1, and session mission = 1 / 2 / 3 | 3/3 pass |
| Buttons MISSION 1/2/3 → highlighted first level, START label names it, loaded = selected | 3/3 pass |
| Each of the 9 levels: change the selection first, then select → highlighted, loaded = selected | 9/9 pass |
| WALK THE MAP mode: launch 3.3, then 2.1, then 1.1 in a row → each 3D level loaded = selected | pass |
| Back / Esc from Level Select → HQ | pass |
| Nonsense command → message, stays on Level Select | pass |

**Not silently redirected:** M2 and M3 load 2.1 and 3.1. No test showed a fall back to M1 or level 1.1.
