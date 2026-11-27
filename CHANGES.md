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
- Sophia and Daniel do not trust the team at first: Sophia only says she is looking for missing people ('That is all you need to know'); Daniel suspects they work for the Director until Sophia vouches for them.

## Story revision v3 (23 Nov 2026)
- Memories are spread through Mission 1: Emma's call after 1.1 (a duty roster that says "not recorded"), Ryan's call after 1.2 (a cracked wall), the lay-by after 1.3 (the last granola bar). Mission 1 now ends on the suspicion: "he tells us who he is."
- Mission 2: Emma starts to ask the Professor at the bottom of the lift; the dropped wrench and Sophia's rescue knock the question out of her head. In 2.2 the Professor knows which drawer sticks, the question comes back, and he answers: he hid his name because the Director would kill him, he is the last man who saw the formula made, and he chose them because they wanted the truth. Then they sit in the quiet room.
- Ryan's "Define anything / eat / tie" jokes replaced with jokes anyone can follow. The team's food and spare batteries are lost in a stairwell at the end of Mission 2.
- Mission 3: Daniel and the team suspect each other; he shares only the invoice, then food and batteries (Ryan overacts his hunger). After Sophia's Unit 9 story (Emma comforts her; Hale's goodbye; she cries) Daniel tells the rest: Rourke's letters. In 3.2 Ryan gets Sophia moving with a joke about Hale and stairs.
- The taps are only a background sound until the vault ("something ticks twice under the static").
- Rourke's log: the sample is the carrier, not a cure; there is no cure yet. She names the consultant, Julian Mercer. Emma hesitates (Noah); Sophia and Daniel vote to burn; Emma agrees.
- The vault: Daniel turns over the badge from the shaft, DR. J. MERCER. The Professor wore a dead man's story. Voss explains his method gently and convincingly (emotion is where people break). He shows Noah live on a tablet; Emma gives him the sample.
- The Release: the fifth stage (the hollowed obey his tone), why he never came himself, grey gas, Holding Ring B opens. Daniel writes everything in his notebook; the duct is welded shut; the notebook falls. Then the "If we get out" conversation as a memory, a dream of the world they meant to save, and "It never happens."
- New tests: tests/test_story_v3.py. All story tests updated to the new structure; clue ledger updated (dead_consultant, not_a_cure, the_fifth_stage).

## Story V4 (27 Nov 2026, approved)
- Engine: route-only scenes and lines (`"lead"`), card frame label (`"label": "FLASHBACK"`), scene lists up to 16, clue ledger
  checked in both routes. Files: `story/campaign.py`, `story/session.py`, `story/ledger.py`, `ui/text_ui.py` (card frame label).
- Story: Phase 1 shared continuity fixes and Phase 2 route content in `data/story/campaign.json`. Details in `docs/STORY_REVISION.md`.
- Tests: new `tests/test_story_v4.py`; `tests/test_flashbacks.py` made route-aware (scene limit 16, finale and memory counts per route).
- Polish: Leah's speaker tag `[L.M]` (`ui/panels.py`). Status: Story V4 Phase 2 LOCKED; final run 1563 passed, 1 skipped.
