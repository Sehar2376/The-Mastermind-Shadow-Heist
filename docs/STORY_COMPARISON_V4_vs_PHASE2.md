# Story comparison: original Story V4 against Phase 2

Date: 8 December 2026. Original: `Mastermind_Shadow_Heist_Story_V4_Final.zip` (the Story V4 game Sehar supplied).
Compared with: the Phase 2 game, including the fixes made on 8 December.

## Result

**The story was not changed.** Every dialogue line, event, character, relationship, mission and level is exactly as in
Story V4. No story correction is needed, so nothing was restored. No story text was changed for this round either.

## 1. Story data files: byte-for-byte identical

All 22 data files of the original game were compared byte by byte (SHA-256, first 12 characters shown).

| File | V4 | Phase 2 | Result |
|---|---|---|---|
| `data/characters.json` | bf2b7db19bfd | bf2b7db19bfd | identical |
| `data/missions/mission1.json` | b7f1af589f22 | b7f1af589f22 | identical |
| `data/missions/mission2.json` | 4fb1f5c6c3e0 | 4fb1f5c6c3e0 | identical |
| `data/missions/mission3.json` | 01a78c792dbb | 01a78c792dbb | identical |
| `data/story/briefings.json` | 8553f31e23ac | 8553f31e23ac | identical |
| `data/story/campaign.json` (all dialogue, scenes, flashbacks, both routes, endings) | 8be4e3a1ab69 | 8be4e3a1ab69 | identical |
| `data/story/characters.json` | 03f5f9adfb1f | 03f5f9adfb1f | identical |
| `data/story/clue_ledger.json` | ddd8ea1b359e | ddd8ea1b359e | identical |
| `data/story/level_1_1.json` to `level_3_3.json` (9 levels) | (9 hashes) | (same) | all identical |
| `data/story/puzzles.json` (puzzles and answers) | 2581f785ce57 | 2581f785ce57 | identical |
| `data/story/syndrome.json` | c93f4cffca6a | c93f4cffca6a | identical |
| `data/story/training_mission.json`, `training_puzzles.json` | 191b5f47a33b, 0ff427faebf1 | (same) | identical |
| `data/tech_chart.json` | 094ca487766a | 094ca487766a | identical |

A new test, `tests/test_story_v4_protected.py`, now holds the full V4 hash of each of these 22 files. Any future change
to the story text fails the test suite.

## 2. Story code: only system messages changed

The story engine files `story/*.py`, `mission/*.py` and `puzzles/*.py` are unchanged, except one added flag in
`story/session.py` (`replay`, used when a finished level is replayed from Chapter Select).

`core/*.py` and `world/*.py` changed for the 3D game. Every text a player sees there was checked. Only game messages
changed, never story:

* "LEVEL CLEAR (field mode)..." and "Puzzle solved (x of y)"
* the old "Have you played before?" question, which Phase 2 replaced with the tutorial. The automatic text demos still
  show it, byte for byte.

## 3. The way the story is shown

Phase 2 shows each scene as pages of about two paragraphs (`ui/story_pages.py`). Every scene was checked: 97 scenes and
1187 lines. Every line is shown exactly once, in the original order, with the same speaker. No line is shortened,
merged or skipped.

SKIP STORYLINE passes story scenes only when the player chooses to. The words do not change.

The Story V4 route tests still pass. `tests/test_story_v4.py` plays a whole Emma run and a whole Ryan run, and
`tests/test_flashbacks.py` checks the flashbacks for each route.

## 4. New text added in Phase 2 (not part of the story files)

* **Story introduction** (`data/story_intro.json`, 10 slides, about 1 minute). It only retells facts from Story V4,
  without spoilers:
  * the year 2049, Hollow Syndrome and memory loss: V4 opening and syndrome file;
  * forty-one million diagnosed, and cities fenced into Quiet Lines: V4 opening;
  * Erebos under Calder Ridge, officially lost in a 2045 mine collapse: V4 opening and briefing 1.1;
  * the Professor as a voice on an old radio: V4 character file;
  * Emma (neuroscientist, notices small things), Ryan (engineer, jokes most when things are worst), Sophia (former
    rescue officer, keeps her reasons to herself), and Daniel (journalist, followed the Erebos funding trail for four
    years): V4 character file;
  * "Who really wants to save humanity?": the V4 tagline.
* **Tutorial** (`data/tutorial_script.json`): instructions for the controls only, with no story content.

## 5. "A LITTLE EARLIER": why Ryan, Emma and Daniel are alive again

**What you see** (Ryan's route, the end of Mission 3):

1. *The Door Gives Way*: the door gives way, Daniel is the first one taken, and the notebook falls open at DINNER.
2. *If We Get Out*: a memory of the night before, the four of them planning dinner.
3. A FLASHBACK card, **A LITTLE EARLIER**: "The corridor side of the pressure door. Ryan Mitchell is still alive. On the
   other side, so are Emma and Daniel."
4. *The Corridor Side*: "A few minutes before the door gave way. Before the notebook fell." Ryan has tied the door
   shut from the corridor side.
5. *Load-Bearing*: Ryan's memory of Leah.
6. *Six Minutes*: Ryan dies in the corridor, holding the door. "He is the first of the three to die. Behind the glass,
   Emma and Daniel are still alive." Then: "What happens after that has already been told: it is the same moment the
   door gives way and the notebook falls."

**Explanation.** The story goes back in time on purpose. Scene 1 shows the end, when the door gives way. The card turns
the clock back a few minutes, to show what Ryan was doing on the other side of the door before that. That is why all
three are alive in the card. Ryan dies first; the door gives way after he does.

**Intentional, not a continuity error.** This is in the original V4 file (`campaign.json`, `missions[2].outro_then[9]`).
Two V4 documents describe it as designed:

* `docs/STORY_REVISION.md` (Routes table): Ryan's route has "after If We Get Out: card A LITTLE EARLIER, The Corridor
  Side, memory Load-Bearing (Leah), Six Minutes (Ryan dies first)".
* `docs/story_continuity_audit.md`: "Ryan dies before Emma and Daniel (he seals the pressure door from the corridor
  side); his route shows this explicitly in a cut-back after 'If We Get Out', and the door giving way is told once."

**Why it felt confusing, and what was fixed (presentation only).** The card's one line was not wrapped, so it ran off
the edge of the screen (your screenshot). Only part of the sentence could be read, including "Ryan Mitchell is still
alive", without the time jump around it. The card now wraps the line inside the screen, and every word is kept.

**The story was not changed.** If you would like the time jump to be clearer, here are two options. Both are story
changes, so neither will be made without your approval:

* (a) give the card a time label, for example "A FEW MINUTES BEFORE THE DOOR GAVE WAY";
* (b) move the card before *The Door Gives Way*.
