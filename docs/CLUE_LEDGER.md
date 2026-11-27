# Clue ledger

Generated from `data/story/clue_ledger.json`. `tests/test_clue_ledger.py` fails if any phrase below is missing from the story or if a clue is planted after its payoff.

| Clue | First read as | Planted in | Pays off in | What it really means |
|---|---|---|---|---|
| The Professor's phrase, 'Take your time' | an old man's kindness | `scene:fb_emma_recruit`<br>`puzzle:p12_desk` | `scene:l33_final_vault` | Voss's tic, which Rourke described as 'a kindness like a key in a lock' |
| A Director-level credential in use 'this month' | the Director hunting the Professor | `arrive:1.2:control`<br>`puzzle:p23_recordings` | `scene:l33_final_vault` | the Professor and the Director are the same man |
| Whitlock's message was unsent, yet the Professor calls it 'the last thing Samuel ever gave me' | an old man's grief | `arrive:2.2:terminal`<br>`scene:l22_professor_story` | `scene:l33_final_vault` | he read it on Whitlock's terminal; he was never given it |
| The recording names the whole team and no consultant | Rourke did not know everyone | `scene:l22_professor_story` | `scene:rec_log_311` | there was no consultant: the 'hunted consultant' is Voss's cover story |
| The Halden-Marsh Foundation: it paints the names on Ryan's wall and pays for the air in Erebos | a cold front company for the Director | `scene:fb_ryan_recruit`<br>`scene:fb_daniel`<br>`arrive:3.1:entry` | `scene:l33_final_vault` | it is Voss's grief and his money at once: 'the paint was mine' |
| Drift: patients who 'obey the nearest confident voice'; Sleepers who ask 'Do you need anything?' | a tragic stage on the way to Hollowing | `syndrome`<br>`arrive:2.2:chambers`<br>`scene:rec_log_311` | `scene:l33_final_vault` | Drift is Voss's stable state, kept safe in the Quiet Lines, waiting for a voice |
| Emma's footnote: the scans are 'too tidy for a disease'; 'It is not a disease. It is an instruction set.' | a scientist's obsession | `scene:fb_emma_recruit`<br>`arrive:2.2:chambers` | `scene:l33_final_vault` | she read the work correctly: written, not burned |
| Noah's papers: transferred from Lowfield, March 2044, onset 'not recorded' | paperwork | `scene:fb_emma_recruit`<br>`scene:rec_log_311`<br>`scene:l33_after_testimony` | `scene:l33_final_vault` (left open on purpose) | a question Emma now cannot stop asking; the story does NOT say how Noah became ill |
| 'Is it raining?': the question Noah asks every evening | a symptom | `scene:fb_emma_recruit`<br>`scene:l22_quiet_room` | `ending` | it was never about rain: it asks whether he is safe. The Sleepers ask what you need instead. |
| Rourke's 311 days and her tally marks | she was imprisoned in the cells | `scene:fb_daniel`<br>`arrive:3.2:cells` | `scene:rec_log_311` | she counted from the day the doors closed and lived in the ventilation room, where one cable still ran out to a reporter |
| Rourke's messages are shifted by three | a reporter's private code | `scene:fb_daniel` | `clue:3.1:c_entry` | her husband's habit of threes, and the cipher on the archive plaque |
| Twenty missing from Erebos; sixteen names TRANSFERRED | an inflated press number | `scene:fb_sophia`<br>`arrive:2.1:barracks` | `arrive:3.2:docs` | four researchers and sixteen support staff, the first subjects |
| R. Ames, Technician: a badge in the freezer, a name on the barracks board, a transfer order | a nameless victim | `arrive:1.3:cold`<br>`arrive:2.1:barracks` | `arrive:3.2:docs` | one of the sixteen reassigned to Holding Ring B by A.V. |
| A clock stopped at 9:40 in August 2045 | set dressing | `scene:l11_inside` | `arrive:3.2:docs` | the minute of the lockdown: the file is time-stamped 21:40 |
| A child's drawing, signed with a wobbly M | a guard's family photo | `arrive:1.1:guard_post` | `puzzle:p33_circuit` | Mia Kessler's rainbow house: the colours of the vault's wiring |
| Hollow, Lazarus, Remember: three passwords from three missions | unrelated puzzle answers | `clue:1.1:c_card`<br>`clue:1.3:c_doc`<br>`clue:2.2:c_log` | `clue:3.3:c_memory` | the vault password was walked through by the player |
| Ash, Captain Hale's call sign | a barracks password | `clue:2.1:c_ladder`<br>`arrive:3.3:vault_hall` | `scene:cb_sophia_hale` | Hale's last word to Sophia; the patch at the welded door; her last line |
| Sophia teaches Ryan the bowline | a funny moment | `scene:l21_knot` | `scene:m3_the_wheel` | the knot that holds the vault door shut against the infected |
| A photograph with a figure cut out | a defaced staff photo | `arrive:2.3:office` | `puzzle:p33_memory` | the uncut copy shows Voss's face |

**Story V4 routes.** Every plant and payoff above is in text both routes see. `story/ledger.py` reports a clue that sits
in a scene or line only one route sees, and checks plant-before-payoff in Emma's and in Ryan's route. No ledger entry changed.
