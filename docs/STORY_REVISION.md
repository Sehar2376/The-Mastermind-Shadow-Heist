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
