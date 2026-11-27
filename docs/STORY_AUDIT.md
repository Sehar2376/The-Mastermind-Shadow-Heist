# Mastermind: Shadow Heist - story audit and improvements

Project note: the code package and folder are still called `mastermind` (renaming would touch every import). Everything the player sees says Mastermind: Shadow Heist.

## 1. Story audit
**Strong, kept:** the Hollow Syndrome premise; the four callbacks in the finale; the vault password built from words the player typed in three missions (hollow, lazarus, remember); Rourke's testimony; Ellery and "Is it raining?"; Whitlock's unsent "Run"; Hale's call sign; the cut-out photograph; the ending text.
**Needed work:**
* The author kept winking at the reader about the Professor: "Nobody has told him there is a lift", "He answers fast when we mention the Director", "It sounds protective... steering her away", "I never said his name", "oddly specific", "Please don't read too much into one timestamp", "That's convenient / For who?", Sophia "watching the radio", mission result cards ("steers them away", "Sophia is not sure").
* In 3.3 the team lied to the Professor and discussed distrusting him, so the reveal could not surprise anyone.
* The recording pointed at him ("someone sent you, ask yourself who", "Clever ones. Grieving ones.").
* The safety line "your lives are more important" appeared three times; "Please be careful. I don't want to lose either of you" was generic.
* A contradiction: the Professor said Unit 9 "was not the first he tried"; Voss says it was the one rescue team. A timeline slip risk ("nine years" for a man who left in 2043).
* Voss's motive was stated only at the very end; the researchers were mostly puzzle labels.

## 2. Changes implemented
* All winks and nudges above removed or turned into natural lines (list: `tests/test_story_audit.py::NUDGES`, 20 phrases, all tested absent).
* M1 outro rewritten: Emma and Ryan wonder out loud why they said yes (gratitude and fear of the mountain, not distrust). Flashback trigger renamed `first-doubt`. "The Lift Doors" now ends on Ryan and Emma's "Carter." / "Mitchell."
* Sophia says Hale's name herself; the Professor's condolence is natural. 2.2: the Professor's story now ends on Sophia's own proof ("Whitlock's message. Run. That is the same word.").
* 3.1: Professor welcomes Daniel by name of his series (specific, warm, fair). 3.2: radio dying is just the radio dying.
* 3.3 intro rewritten: the team tells the Professor the truth, he thanks them for saying "Alexander", and the only tension is Emma's: burn it, or look for a path back for Noah.
* Recording: the two pointer sentences cut; the physical description, the kindness, the two fingers and the "little phrase" stay (they pay off in the vault).
* Voss: worldview seeded early (1.3: "a mother who knows her son again for one afternoon"; 2.2: "Nobody in there is frightened"; 3.1: "He called it mercy") and explained late using only a fact the recording already gave (his mother): "People call forgetting the tragedy. It was the fear." New finale lines also use Daniel ("Nadia answered your letters") and "You listened to the wrong voice".
* Dialogue: the safety line now appears once; "Take your time" is planted exactly twice before the vault plus the flashbacks, then pays off ("Please. Take your time.").
* Title: Mastermind: Shadow Heist in settings, campaign data, UI header, window title, docs. (The upload had renamed the game THE LAST FORMULA; that was wrong and is corrected.)

## 3. Character improvements
* **Emma:** her doubt is about her own motives (Noah), not about the Professor; she keeps "I know what she said" as her turning point.
* **Ryan:** jokes stop only at the wheel; "Carter." / "Mitchell." closes the lift scene; the child's drawing now has a signed M and a rainbow in 1.1.
* **Sophia:** memory (M2) → Hale's call sign (2.1) → beacon reaction: she reads the log twice and checks her flashlight twice (2.3) → Unit 9 patch at a welded door (3.3, she says nothing) → "Ten Minutes" and "Holding the Door". Nothing states Marcus's fate before the finale.
* **Daniel:** "That's her. That's the first time I've seen her face." (3.1); the recorder now says "Remember his voice. It is gentle."
* **Voss:** see section 2; he stays tender, patient and sincere, never a cackling villain.
* **Noah:** unchanged scenes; the finale's "that morning" became "that evening" to match Emma's memory.
* **Researchers** (3.1 biographies, one voice each): Rourke (threes, her husband's habit, cold tea), Whitlock (measured choice; "a world without it is not a world"), Raman (passwords a friend could guess; PRIYA'S RULE card in 3.3), Kessler (the drawing in every panel; Mia).

## 4. Betrayal and mystery
The player now hears a warm, practical, useful voice, with reasons for everything it asks. Fair clues remain and only mean something afterwards: his phrase "Take your time", the knowledge of the building, Whitlock's "Run", the kindness in Rourke's description, the two fingers, the credential used "this month", the Director's reply "Let us speak first", A.V. signatures. The recording describes Voss but never the Professor. The reveal location and order are unchanged.

## 5. Evidence connections (all tested)
| From | Through | To |
|---|---|---|
| 1.1 clock stopped at 9:40, calendar August 2045 | | 3.2 docs: reply time-stamped 21:40, the night the lockdown began |
| 1.3 badge "R. Ames, Technician", scratching in the freezer | 2.1 barracks: sixteen names TRANSFERRED, one is R. AMES | 3.2 transfer order, A.V., "Reassigned to Holding Ring B" (and the finale's holding ring) |
| 1.1 drawing "Daddy's mountain", rainbow, signed M | | 3.3 circuit panel: signed Mia, age 6; Ryan remembers |
| 1.1 Hollow, 1.3 lazarus | 2.2 re + member | 3.3 vault password |
| 1.3 "Subject Ellery: highly cooperative" | 2.2 Sleepers: "Do you need anything?" | 3.3 Thomas Ellery, "Is it still raining?" |
| 2.3 photograph with a figure cut out | | 3.3 the uncut copy: Voss's face |
| 2.1 "ash" is Hale's call sign | 2.3 beacon from inside | 3.3 Unit 9 patch; finale "Ash" |
| 2.2 Whitlock: "Run." | | finale: "You used his last message" |
None of this new evidence is needed to solve any puzzle, so nothing becomes impossible if it is missed. It lives in arrival notes and puzzle stories that appear automatically.

## 6. Ending
Order kept: Voss, the release, Sophia's door, the four callbacks (Hale, Leah, Rourke, Noah), Emma's last moment, the file, the ending text. Improved: the recorder's last line is now something the recording actually says; "evening" now matches the memory; Voss's motive lands before the emitter, not after. No new exposition after the climax; "Is it raining?" and the file's single unread word are untouched.

## 7. Dialogue
Removed: the repeated safety line (3x → 1x); "I don't want to lose either of you"; the "ask better questions" resolution; the two characters announcing suspicion; Sophia's "Both fit"; the lie to the Professor; the repeated plot-explaining journalist warning. A test fails if any spoken line of 25+ characters repeats, except five deliberate callback echoes.

## 8. Files modified
* `data/story/campaign.json`: title, result cards, M1 outro, M2 corridor and story scenes, M3 stacks scene, recording, 3.3 intro, finale, recorder, callbacks.
* `data/story/puzzles.json`: stories for p12_desk, p13_cabinet, p23_recordings, p31_index, p33_password.
* `data/story/level_1_1.json`, `level_1_2.json`, `level_1_3.json`, `level_2_1.json`, `level_2_2.json`, `level_3_2.json`, `level_3_3.json`: arrival notes.
* `settings.py`, `main.py`, `ui/panda_app.py`, `ds/hash_map.py`: title.
* `tests/test_story.py`, `tests/test_flashbacks.py`, `tests/test_restructure.py`: assertions that encoded the old nudges or the old title were rewritten to the new design (none deleted); `tests/test_story_audit.py` is new (42 tests).
* `README.md`, `CHANGES.md`, `docs/*.md`: title; this file.

## 9. Testing
1379 passed, 0 failed (1337 before this work + 42 new). The full story demo runs to the end; no screen line exceeds the width. Puzzle ids, answers and level codes are unchanged (tested), so saves stay compatible.

## 10. Remaining issues
* The new text has had no human read-through; voice and tone need your eye.
* Environmental storytelling was extended only where it served the plot (clock, Ames, drawing, patch, Priya's rule); I did not add other props.
* The welcome logline ("One scientist says he is close to a cure") and tagline ("Who really wants to save humanity?") are unchanged; a sharp player may read them as a hint.
* Conflict documented, not changed: the Professor's persona says he left in 2043 and returned in 2045; Voss never contradicts it. Hale's rescue team is described only as brave and in a hurry.
* Rating tier "Mastermind" in scoring and the folder name `mastermind` are unchanged on purpose.

* Story V4 (27 Nov 2026): Emma/Ryan routes and the Sector 6 continuity fixes are described in `docs/STORY_REVISION.md`.
