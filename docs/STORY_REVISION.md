# Story revision: Mastermind: Shadow Heist (storyline: THE LAST FORMULA)

Approved plan, implemented. Game title: **Mastermind: Shadow Heist**. The storyline title **THE LAST FORMULA** is shown under it on the title screen (`settings.SUBTITLE`).

## What changed
**Continuity (approved)**
* Rourke's 311 days: she counted from the day the doors closed, lived in the old ventilation control room where one cable still ran out of the mountain (that is how she wrote to Daniel), and moved into the lead-lined block eleven days before the recording. The 311 tally marks stay, now "in an older, softer pencil: a count carried over". The march311 password is untouched.
* Noah's papers (Emma's memory): *Admitted March 2044. Transferred from Lowfield Community Hospital.* Reason for transfer and onset: *not recorded.* Nothing in the story says how or where he became ill (tested).
* Whitlock's unsent message: unchanged, still a planted clue.

**Suspicion only from evidence.** No line or narration warns about the Professor. New evidence: the Halden-Marsh Foundation plaque under the names on Ryan's wall (M1) and the same foundation paying for Erebos's air (3.1); the Director credential; the Whitlock contradiction; no consultant in the recording; the clock. Characters misread them (Emma: "he's sentimental"), as intended.

**The Professor stays helpful.** New in 1.2: he stops Ryan opening a door with something leaning on it, citing page six of the schematics. Nobody questions him before 2.2, and his answer holds.

**Ordinary, human scenes (all short, none about the mystery)**
| Scene | Where | What it gives |
|---|---|---|
| Going Down | M1, in the lift | Emma and Ryan: counting floors, three sandwiches, gloves that are far too big |
| A Knot | end of 2.1 | Sophia teaches Ryan the bowline ("the rabbit doesn't get a vote") |
| The Quiet Room | end of 2.2 | Ryan sits with Emma without comforting her; Emma explains what Noah's "Is it raining?" always meant; the structural dog |
| Late Shift | end of 3.1 | Daniel and Sophia on a ladder: crackers, guilt, "carrying it up stairs" |
| chocolate | start of 3.3 intro | Ryan gives Daniel half of his last square; Emma: "Lowfield. March 2044." |
| The Way Down | 3.3 intro, in the lift | Emma and Ryan on "after": sleep, the sea, "I'll carry the snacks" |

**Payoff for the knot:** in the finale Ryan ties the vault wheel to its frame with Sophia's bowline: "the only knot he has ever got right the first time."

**One larger revelation (the vault).** The clues the player collected were all read correctly but misunderstood:
* Drift is not a stage on the way to Hollowing; it is the stable state, waiting. The Quiet Lines are Voss's work "kept fed and warm and safe" by people who thought they were holding a plague.
* "Hollow Syndrome" is named after the one in three he failed; the other two "trouble nobody" and "ask whether it is raining".
* The Halden-Marsh paint on Ryan's wall was Voss's: "I never missed a name."
* Emma's footnote ("too tidy for a disease") was right: written, not burned. It is part of why he wanted her.
* Noah: Voss "never met your brother" and cannot say whether it was "my hand or the wind". The mystery stays open.
* Ending: Noah's window now carries a name written twice and wiped half away (an echo of the gate in Mission 1); "He used to ask whether he was safe. Now he asks what you need."

## Clue ledger
`data/story/clue_ledger.json` (19 clues) with `story/ledger.py`; readable table in `docs/CLUE_LEDGER.md`. `tests/test_clue_ledger.py` checks every phrase exists, every plant precedes its payoff, and that Noah's question is the only one left open on purpose.

## Files
* Story data: `data/story/campaign.json`, `level_1_2.json`, `level_3_1.json`, `level_3_2.json`, `clue_ledger.json` (new).
* Code: `story/ledger.py` (new); `settings.py`, `core/states.py`, `ui/text_ui.py` (subtitle on the title screen only).
* Tests: `tests/test_clue_ledger.py` and `tests/test_story_revision.py` (new, 46 tests); four existing tests updated because their expected scene lists or scene ids changed (`test_flashbacks.py`, `test_story.py`, `test_level_select.py`, `test_story_audit.py`). None deleted.
* Docs: this file, `docs/CLUE_LEDGER.md`, `README.md`.

## Testing
1492 passed, 0 failed (1446 before, 46 new). Story demo runs to the end with every new scene on screen; no line over the width limit; headless graphical launch exits cleanly.

## Remaining
* The new text has had no human read-through.
* The Halden-Marsh clue makes a careful player suspect the Director's money earlier; it does not point at the Professor.
* Not changed: JSON schemas, ids, saves, puzzles and answers, mission order, the final Noah scene's central beats.

## Story V4 (27 Nov 2026): Phase 1 and Phase 2 complete and LOCKED
Spec: `Shadow_Heist_Story_V4_Final_Specification_v3` (project docs). Two routes, one story: the player chooses Emma or Ryan,
both live through the same events, clues and deaths.

**Engine.** A scene or a single line may carry `"lead": "emma"` or `"lead": "ryan"`; without it, every route sees it
(`story/campaign.py`, `story/session.py`). A title card may carry `"label": "FLASHBACK"` (default frame: MISSION).
Scene lists hold up to 16 scenes. Every clue must sit in shared text (checked per route by `story/ledger.py`).

**Shared fixes (Phase 1).** Leah is a doctor. The original Sector 6 wall is concrete; the exact one-third cut is kept for
Voss's reveal in 3.3. Ryan's eleven pages were a warning filed before the wall went up. The Professor recruits Ryan for his
skill ("I am not calling about your wall"); Ryan says yes to be useful and help people. Public blame: graffiti under the
memorial plaque (ASK THE ENGINEER) and the one front page Daniel remembers (SECTOR 6 WALL FAILS AFTER SIX DAYS. ENGINEER
NAMED.). Sophia rescues Daniel quietly in the archive (a pipe, no shots); he thanks her and still does not trust them.

**Routes (Phase 2).**
| | Emma's route | Ryan's route |
|---|---|---|
| Scenes | V3 scene list, unchanged | V3 + 4 finale scenes |
| Own lines | 6 observations (1.1, 1.2, M2 arrival, 2.2 quiet room, M3 arrival, 3.3 lift) | 6 observations (1.1, 1.3, 2.1, 2.2, M3 arrival, 3.3 lift) |
| Finale | V3: ends on Emma and Noah; "All four are dead" after the door gives way | after "If We Get Out": card A LITTLE EARLIER, The Corridor Side, memory Load-Bearing (Leah), Six Minutes (Ryan dies first); "All four are dead" there |
| Ending | V3 words (line 10 split before "Cut to black.") | + three lines at the Sector 6 wall before "Cut to black." |

**Voss timeline (corrected).** Level 3.2: Dr. Rourke names Dr. Alexander Voss as the Director. Level 3.3: the Professor is
revealed to be Alexander Voss. No line by the Professor names Voss, and nobody speaks as Voss before the vault.

Tests: `tests/test_story_v4.py` (engine, continuity, routes, both endings, a whole Emma run and a whole Ryan run through the
text screens). `tests/test_flashbacks.py` checks the finale and memory counts per route.

**Final polish (after the Phase 2 review).** Leah's speaker tag is `[L.M]` (was `[L]`), like the other two-letter tags
(`ui/panels.py`, tested in `tests/test_story_v4.py`). No story text changed.

**Status: Story V4 Phase 2 LOCKED (27 Nov 2026).** Story text, routes, clues and endings are frozen; later changes need approval.

Final test run (27 Nov 2026, Linux, Python 3.13, Panda3D not installed): `pytest -q` 1563 passed, 1 skipped
(`test_panda3d`, no `panda3d` module), 0 failed; `python main.py --demo --no-log` and `python main.py --classic --demo
--no-log` exit 0. **Not tested:** the Panda3D window, and Windows with Python 3.14t. `--demo` plays Emma's route; Ryan's
route is covered by the scripted whole-campaign run in `tests/test_story_v4.py`. The new text has had one reviewer's read,
no player read-through yet. Review patches (not a delivery package): `story_v4_phase1.patch`, `story_v4_phase2.patch`,
`story_v4_phase1_and_2.patch`.
