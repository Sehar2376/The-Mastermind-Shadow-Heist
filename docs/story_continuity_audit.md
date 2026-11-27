# Story continuity audit

Reviewed against the story document and the data in `data/story/`. Nothing below was changed silently: each item says what was found
and what was done.

## Fixed

| # | Issue | Fix |
|---|---|---|
| 1 | The ending could read as if the formula was burned. | The finale now says the team was walking to the incinerator, Voss stood between them and it, and "The incinerator door stays shut. The two panels stay dark. ... nobody has burned anything." |
| 2 | Sophia's lift doorway and Ryan's pressure door were unclear. | The corridor is now described once: lift and narrow doorway at the west end, the round vault door halfway along, the incinerator door at the east end. Sophia covers the lift from the west end, the wave of infected separates her from the others, and the vault is the nearest door that can still be closed. |
| 3 | Emma's final position was unexplained. | Daniel catches Emma by the coat as she runs east, hauls her back to the vault, Ryan shoves both in and seals the door from the corridor side, and Daniel puts Emma in the alcove behind the pedestal and stands in the doorway. |
| 4 | The Memory Room photograph: could the team recognise Voss? | They can read who he is from the back of the photograph (Whitlock's key "N.R., S.W., P.R., T.K., A.V.") and from where the cut-out figure stood in the Director's Office photograph. They have never seen the Professor, so nothing identifies him with Voss before the vault. |
| 5a | Hale's briefing said "three missing"; the barracks board lists sixteen staff and four researchers are missing. | The briefing now says twenty missing. |
| 5b | Daniel's flashback let Rourke write to him for a year, but she was in the lead-lined cells from March 2046. | Her messages now run for a few months in 2046 and come through the only cable still leaving the mountain (the ventilation monitor that Voss's invoices keep alive). Daniel waits three years, not two. The Level 3.2 line now says she wrote "for months". |
| 5c | Rourke's note said the incinerator is "behind this wall" (the vault wall); the finale puts it at the end of the corridor. | The note now says it is at the east end of the corridor. |

## Checked and consistent

Dr. Samuel Whitlock (one name everywhere); Thomas Ellery (71, retired teacher, first human success in 2040, named Lazarus by Voss,
the first Sleeper, left in the Memory Room by Whitlock); Lowfield (March 2044, nine thousand people, the Eleven Days); the four
researchers' names and locks; the lockdown in August 2045; Rourke's 311 days; the beacon in January 2048; the 2045 "mine collapse".

## Unresolved questions (all eight now decided)

All eight questions were decided in the final pre-documentation review. Nothing in this list is open.

1. **Support staff.** Decided: **sixteen**. Sixteen transferred staff plus four researchers equals the twenty in Hale's briefing. The older
   story document said twelve; that figure was outdated and is not canon.
2. **The uplink.** Decided: keep. Rourke's messages leave Erebos through the ventilation monitor. No room is added.
3. **Raman's badge in the Director's desk (Level 2.3).** Decided: keep it implied (Voss kept it). No extra lore is added.
4. **Whitlock's unsent message** (Level 2.2 terminal). Decided: it now reads "Priya - don't go back to cold storage for the sample. He is
   waiting by the door. Run." It is consistent with the chronology: the original sample was kept cold (the vault is a cold room), and the
   message names no one who had already taken it.
5. **"Waited four years."** Decided: the Level 3.3 vault line now reads "That note waited four years for someone to read it." The earlier claim
   that Whitlock died in March 2046 had no source in the game data and is removed.
6. **The incinerator's "two authorizations".** Decided: Rourke's log now says the incinerator "needs two of us, one at each authorization
   panel, to authorize it. The lockdown had cut its power." This matches the finale's "two panels, two hands".
7. **Halden-Marsh Foundation** (Daniel's invoice) and "the consortium that funded Erebos" (Voss) are two distinct bodies. No change.
8. **The story document** (the Artifact) was out of date (recruitment call at the start, no flashbacks, no callbacks). It is superseded by
   the final game documentation and is not to be used as a source.

Also decided: Noah's admission date is given as **March 2044** only (no day), and nothing says where or how he became ill.

## Second merge: story-audit decisions that differ from earlier instructions (please confirm)

The second upload (`the_last_formula_story_audit.zip`) rewrote parts of the story and was merged in. Three of its choices differ from what you asked
earlier. They were kept, because you sent that file to continue from, but they are your decision:

1. **First suspicion.** You asked for Emma's and Ryan's recruitment memories to play when they first begin to *suspect the Professor*. The upload
   changed the end of Mission 1: the two wonder why they said yes (gratitude, fear), not whether to distrust him, and the trigger is now `first-doubt`.
2. **Level 3.2 and 3.3.** You asked that after the recording the team begin to question whether the Professor's story was fabricated. The upload removed
   the lie to the Professor and the distrust talk (and two pointer sentences in the recording), so the vault reveal can surprise the player.
3. **The title.** The upload renamed the game THE LAST FORMULA. That was wrong and is corrected everywhere to **Mastermind: Shadow Heist**
   (settings, campaign data, screen header, window title, README, docs and tests).

Where my continuity fixes and the upload overlapped (the finale), both were kept: the corridor geometry, "nobody has burned anything", Emma's alcove,
and the upload's rewritten dialogue and callbacks.

## Story V4 (27 Nov 2026)
* Fixed: the original Sector 6 wall is concrete everywhere (V3 said steel in two places and concrete in the vault); Leah is a
  doctor; Ryan's eleven pages were filed before the wall went up (V3 said "after the review" in one place).
* Fixed: Ryan no longer joins to find out why the wall failed; Voss caused the outbreak, not the wall's failure.
* Corrected record: Voss's name is first spoken in Level 3.2 (Rourke, naming the Director); the Professor is revealed as
  Voss in Level 3.3.
* Checked: Ryan dies before Emma and Daniel (he seals the pressure door from the corridor side); his route shows this
  explicitly in a cut-back after "If We Get Out", and the door giving way is told once.
