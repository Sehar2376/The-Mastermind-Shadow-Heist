# Integration changes
New: `world/` (grid, collision, camera, enemy AI, simulation, level generator), `core/field_states.py`, `core/training.py`,
`ui/panda_app.py`, `docs/*.md`, tests `test_world.py`, `test_enemy_ai.py`, `test_field_state.py`, `test_training.py`, `test_panda3d.py`.
Story model: scenes have kind, trigger, transitions, id; finale callbacks restored from the older ZIP.

# Merge of the audit round into the integrated project
Base: the integrated ZIP (field mode, training, hints, level select, save/continue, tech chart, briefings, Panda3D front end).
Merged in from the audit round: the continuity fixes (formula, corridor geometry, Emma's position, Memory Room photograph key, lore),
the normal-play / assist split (`puzzle_assist`, `--assist`, clue titles, `CLUE FILE`), the new tests `test_continuity_audit.py`, and
the two docs. Three-way merge with the callbacks ZIP as the common ancestor; 11 files had overlapping edits and were resolved by hand
(bootstrap, state_manager, main, puzzle_states, view, text_ui, README, campaign.json). Field mode no longer prints clue text in
normal play either. `docs/graphical_interaction_requirements.md` now describes the 3D field mode as it really is.

# Second merge (the_last_formula_story_audit.zip)
Merged the other Claude's story audit (`docs/STORY_AUDIT.md`, `tests/test_story_audit.py`, rewritten scenes and arrival notes, panda window changes)
into the merged project with a three-way merge (one conflict, in the finale's last line). The scene length limit is now 60 lines because the
finale scene combines both audits. The game name is **Mastermind: Shadow Heist** everywhere (the upload had used THE LAST FORMULA).
Decisions that differ from earlier instructions are listed in `docs/story_continuity_audit.md`.

## Story revision v2 (23 Nov 2026, approved)
- First meeting (lay-by): a real conversation while Ryan checks the drain; nobody states their loss.
- Ryan: jokes to lighten danger; Sophia snaps at him in 2.2; the Professor tells Emma and Sophia about Sector 6; new flashback "The Remembered" (Leah); Sophia hands him her torch.
- Sophia: saves the team on arrival (zombies follow the dropped wrench); says only "My team went in two years ago." Patch found in 2.1, Hale's badge handed over by Daniel in 3.1 ("The Camp"), then the Unit 9 memory.
- Daniel: arrives with suspense (footsteps, camera flash).
- Noah: "Is it raining?" asked once (care home) and answered only by Emma's last words; other repeats cut.
- "If we get out of here" scene: all four answer; each dream breaks on its own object in the finale (badge, wall, notebook, photograph).
- Reveal: Emma recognises the two soft taps she heard under the radio static (planted 3 times), then the uncut photo, then the voice; Sophia: "I never told you his name."
- Removed "Not everything you are told is true" (briefing, How to Play) and the README spoiler line. New first radio line.
- Tests updated to the new design: 1495 passing.
