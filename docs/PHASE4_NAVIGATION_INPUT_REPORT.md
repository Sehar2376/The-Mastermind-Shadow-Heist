# Navigation and input report (Phase 4 final, 29 Nov 2026)

All fixes are in the window front end (`ui/panda_app.py`). Game logic, story, missions, grid, doors and patrols are
unchanged. The v3 hash tests still pass.

## Problems found in the 3D window (v3) and what was done

| # | Problem found | Fix |
|---|---|---|
| 1 | Text screens (Level Select, briefings, route planner, menus) said "type m1 to start it", "type lead", "Type finish …", but **the window had no typing box on those screens**. Only the puzzle screen had one. | Every text screen now shows a focused box: **TYPE A COMMAND, THEN PRESS ENTER**. Enter sends the line to the same command handler the terminal game uses. Accepted commands act at once. A rejected command shows the handler's message on the screen, and the screen stays where it is. |
| 2 | Shortcut keys could fire while typing. | P, R and B are ignored while the box has focus on a text screen; they only act in the 3D level. M (map), J (journal) and E (use) already did nothing outside the level. The tests send p, b, r, m, j and e while typing and check that nothing happens. |
| 3 | Level Select had only CONTINUE / BACK / LEAD buttons, so there was no way to pick M2, M3 or a level by mouse. | New buttons: **MISSION 1/2/3**, **LEVEL 1.1 … 3.3** (the selected one is highlighted red and marked `>`), **START LEVEL x.y (Mn)**, **PLAY AS** (switches the lead), **MODE** (route planning or walk the map in 3D) and **BACK**. See `PHASE4_DEVMODE_REPORT.md`. |
| 4 | Escape only paused the 3D level. It did nothing on puzzles, panels or menus. | **Escape closes the topmost thing only**, in this order: sound panel → journal → full map → open document → puzzle (Back; a solved puzzle completes) → pause in the level. On Syndrome, Tech Chart and Level Select it goes back. It never presses anything behind the closed layer. |
| 5 | Puzzle exit: the label "LEAVE (PROGRESS KEPT)"; a solved puzzle stayed open until CONTINUE was pressed. | **BACK TO GAME (Esc) - nothing lost** on unfinished puzzles. It uses no attempt, does not count as failure, and the panel is restored as it was when the puzzle is reopened. A **solved puzzle closes by itself** after 1.6 s, returns to the level and shows **PUZZLE COMPLETE: <title>**. **COMPLETE - BACK TO GAME** closes it at once. An unfinished puzzle never closes by itself. |
| 6 | Pause and Caught showed only "PRESS P / PRESS R" text. | **Pause menu buttons**: RESUME (P / Esc), RESTART THIS LEVEL (R) and LEAVE THE LEVEL (B), on a dark backing so they stand apart from the scene. **Caught**: TRY AGAIN (R) and LEAVE THE LEVEL (B). The HUD has a **PAUSE / MENU (P)** button next to MAP, JOURNAL and SOUND. |
| 7 | 3D-level messages told the player to type things ("Type clues to read it.", "Type pause again to resume." …), but the 3D level has no typing box. | In the window these are shown as the real keys and buttons, for example "Press J (journal) to read it." The terminal game keeps its own wording. |
| 8 | Saving was silent. | **PROGRESS SAVED - next: level x.y** appears whenever the campaign save is written (at the end of each story level). |

## Controls that already existed and were checked

These all close or continue as expected:
- Journal: CLOSE (J).
- Map: M / Tab.
- Document: E (CLOSE).
- Sound panel: CLOSE / F10.
- Dialogue: NEXT, SKIP PAGE, AUTO.
- Syndrome and Tech Chart: CONTINUE / BACK.
- HQ: Exit.

## Tests

Offscreen Panda3D window, Linux. These are automated gameplay tests on the real game screens, not a GPU on-screen run.

`tests/test_phase4_navigation.py`, 51 tests:
- the typing box exists, has focus and shortcuts are blocked;
- typed M1, M2 and M3 each start that mission (3);
- a nonsense command gives feedback;
- the mission buttons (3);
- all 9 level buttons, each after first changing the selection (9);
- field-mode launch of 3 different levels in a row, then Back;
- the Escape order, plus the pause menu buttons;
- **all 31 puzzles**: an unfinished puzzle stays open for 3 s; Esc leaves it with no attempt used and not solved;
  reopening restores the panel; completing it auto-closes, shows PUZZLE COMPLETE and counts in the level;
- the infected seeing, chasing and catching in the window, and the TRY AGAIN button.

## Not done (needs your approval or more time)
- **Mid-level save is not implemented.** The save stores the lead, the next level and the results of finished levels.
  It is written automatically at the end of each level. Continue restores exactly that: the start of the next level.
  Puzzles solved in an unfinished level are not saved. This is the existing v3 design.
  - **Remaining work:** extend `SavedProgress`, `FieldState` and the board with solved-puzzle state; add a Save button
    and an overwrite confirmation; add tests. About half a day.
  - **Why not now:** it changes the save format and progression code, which needs your approval.
- **Windows and a real GPU window: not tested.** Keyboard focus behaviour with a real window manager is unverified.
