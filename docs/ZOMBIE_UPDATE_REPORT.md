# Zombie update: stealth, breathing, minimap, four infected types (30 Nov 2026)

- **Base:** a fresh copy of `Mastermind_Shadow_Heist_Phase4_FINAL.zip` (29 Nov 2026,
  sha256 `91c04a7e…7215989`). The Phase 4 folder was not modified.
- **Git:** no commits and no pushes.
- **Testing:** all testing was done on Linux, in the Panda3D window rendered **offscreen** with the software renderer.
- **Not tested:** Windows, a real GPU window, and a human play-through.

## 1. What was added

### Stealth: hold your breath
- **Start:** **C** in the 3D level, or `hold` in the text game. One press is enough.
- **While it is on**, no infected can sense you in any way:
  - no sight (cone, range or line of sight);
  - no close-range sense (1.2 tiles);
  - no breathing;
  - no footsteps or other noise: your moves make no noise, and noise you had already made is dropped.
- **Infected who were after you** (chasing, attacking, investigating or searching) drop you at once and go back to their
  normal patrol.
  - Their target, last known position and search points are cleared, so nothing points at where you are hiding.
  - Each drop is written in the AI log as "lost the player: holding breath".
- **Started inside a room:** protection lasts until you actually **leave that room**, however long that takes, even past
  30 s.
  - "Leaving" is checked every simulation step with the game's own room tracking (`FieldSimulation.room_at`, the room
    rectangles). It is not based on tile-to-tile movement.
  - Corridors and other rooms count as outside.
- **Started in a corridor:** protection lasts **30 s**, or ends earlier as soon as you enter a room.
- **When protection ends:** normal detection simply starts working again. Nothing is revealed: the infected learn
  nothing about where you are. They find you again only by seeing you, sensing you within 1.2 tiles, hearing your
  breathing (2.5 tiles) or hearing your steps.
- **Cooldown:** 60 s after protection ends. You can use it any number of times. Pressing C while it is not ready says
  how many seconds are left.
- **On screen:**
  - the status line reads STEALTH READY (press C), then STEALTH ON with the countdown and "until you leave <room>"
    (or "s left in the corridor"), then STEALTH COOLDOWN with seconds left;
  - a blue banner reads HOLDING BREATH - THE INFECTED CANNOT SENSE YOU;
  - a notice says when protection starts or is refused;
  - when protection ends, you hear a breath and a notice says YOU BREATHE AGAIN.
- **Sound:** while protected, the breathing sound and your footsteps are silent. No new audio files were added.
- **Restarting a level** clears both stealth and the cooldown.

### Breathing detection (new, normal play)
- An infected within **2.5 tiles** (straight-line distance, walls do **not** block it) hears you breathing and goes to
  look. It enters INVESTIGATE, "heard breathing".
- Stealth turns this off completely.
- All the other senses work as before.

### Four infected types (`settings.ZOMBIE_TYPES`), on the existing patrol slots
| Type | Your model | Gameplay | Animation |
|---|---|---|---|
| Normal | `zombie_draft` | as before (speeds 1.6 / 2.4 / 2.0 / 3.6, sight 7 tiles) | idle, walk, run, attack |
| Fast | `zombie_crawl` | 25 % faster in every state, sight 5 tiles (2.5 when you sneak) | crawl for walking and idle, crawl_fast for chasing and attacking (lifted to floor level) |
| Strong | `crawling_zombie` | 15 % slower, searches 14 s instead of 8, hears 1.5× as far | Walk, Idle, Attack |
| Screamer | `female_zombie_b` | never moves; slowly looks around (40°/s); when it sees you or hears you breathing it **screams** (loudness 16, at most every 8 s), which sends nearby infected to investigate where it stands; it never catches you | none (the model has no skeleton); the body shakes while screaming |

- **Per mission:**
  - M1: Normal.
  - M2: Normal + Fast.
  - M3: Normal + Strong + Screamer.
- The number of infected and their patrol routes are unchanged. Each type goes on an existing slot by slot order. The
  Screamer stands at its slot's first waypoint.
- `zombie1_10_own_clips` is not used: its texture `Zombie.png` is still missing.

### Darker infected
- Every infected model gets a red-grey colour scale `(0.60, 0.44, 0.44)`. Textures, details and animations are not
  touched.
- **Found during the work:** `zombie_draft`'s textures carry soft alpha. The normal infected was being drawn
  **semi-transparent**, which is why it looked pale and washed out. The infected are now drawn opaque.
- A test renders each infected with and without the tint, both near the player's lamp and away from it. With the tint
  it is darker, and still clearly above black in both.

### Minimap
- Every infected inside a **found room**, or on a corridor tile you have **already seen**, shows as a live **diamond**:
  - dark outline;
  - one colour per type: red for normal, orange for fast, purple for strong, yellow for screamer;
  - it **pulses** while the infected is chasing or attacking, or the Screamer is screaming.
- Infected in places you have not explored are not shown (fog of war). This replaces the old rule of "only when in
  sight, within 9 tiles".
- The full map legend lists the four colours.

### Text game
- `hold` (also `breath`, `hide`) uses the same rules.
- The field screen shows the stealth status line and the infected types, for example
  `Infected: 3 (normal, strong, screamer)`.
- `help` lists `hold`.

## 2. Files

**Modified** (all on your approved list):
- `world/enemy.py`
- `world/simulation.py`
- `core/field_states.py`
- `settings.py`
- `ui/text_ui.py`
- `ui/field_view.py`
- `ui/map_view.py`
- `ui/panda_app.py`
- `tests/test_enemy_ai.py`: one existing test was adjusted. See below.

**Added:**
- `tests/test_zombie_update.py` (21 tests);
- `tests/test_zombie_update_gui.py` (11);
- `tests/test_zombie_update_protection.py` (2);
- `tests/data/zombie_update_baseline.json` (hashes recorded **before** any change);
- this report;
- `docs/zombie_update_screenshots/` (13 images).

**Not modified:**
- `world/levelgen.py`, `world/grid.py`, `core/events.py`;
- all story and level data (`data/`);
- all audio, `scripts/make_audio.py`, `ui/audio.py` and `ui/autoplay.py`;
- saves;
- README, DEMO_GUIDE, CREDITS. They were not on the approved list, so the C key is documented in the game's own
  controls line and help, and here.

**The changed existing test:** `test_enemy_ai.py::test_a_noise_behind_a_wall_is_quieter_than_the_same_noise_in_the_room`
put the player 2.2 tiles from the infected, through a wall. With the new breathing sense (2.5 tiles, through walls),
the infected now correctly hears the player breathing, and that masked what the test measures. The player was moved
back to the start, out of breathing range. The noise and its position are unchanged, and the test still checks that
the wall muffles the noise.

## 3. Protection: before and after
- The baseline was recorded from the untouched copy before the first edit: `tests/data/zombie_update_baseline.json`.
  It holds 789 files:
  - all 760 files in `assets/audio`;
  - the 23 data files;
  - `scripts/make_audio.py`, `ui/audio.py`, `ui/autoplay.py`, `world/levelgen.py`, `world/grid.py` and
    `core/events.py`.

  It also holds the grid, door, start, exit, terminal, room and patrol hashes for all 9 levels, which were identical to
  the v3 baseline.
- **After:** `test_zombie_update_protection.py` passes. All 789 files are byte-identical, and all 9 level hashes are
  identical. The older Phase 4 check (762 audio and code checksums) also passes.
- **Unexpected changes:** none.

## 4. Test results
| Suite | Collected | Passed | Failed | Skipped | Not collected |
|---|---|---|---|---|---|
| With Panda3D | 1801 | **1801** | 0 | 0 | 0 |
| Without Panda3D | 1692 | **1688** | 0 | 10 | 109 |

In the run without Panda3D, the 10 skips are 6 Panda3D-only files that skip at import plus 4 single tests that need
Panda3D. The 109 tests in those 6 files are not collected.

| Requirement | Test(s) | Result |
|---|---|---|
| Stealth during an active chase → target lost at once, back to patrol | `test_holding_breath_during_a_chase_drops_the_target...`; window: C key test; screenshots 01, 02 | pass |
| Complete suppression (sight, close range, breathing, noise), never caught | `test_while_hidden_no_sense_works...` (8 s next to it, running) | pass |
| No searching or tracking of the hidden position | `test_the_infected_do_not_search_or_track...` | pass |
| Room protection beyond 30 s while still inside; ends on leaving | `test_room_protection_lasts_beyond_30_seconds...` (over 40 s inside, walking around) | pass |
| Escape from the original room | `test_escaping_the_room_within_30_seconds...`; screenshots 03a, 03 | pass |
| Corridor: 30 s, ends early on entering a room | two corridor tests | pass |
| Detection restored only under normal conditions | `test_ending_stealth_reveals_nothing...` | pass |
| 60 s cooldown, refused while cooling down, repeated use | `test_sixty_second_cooldown...`; window cooldown display; screenshot 04 | pass |
| Breathing within 2.5 tiles through a wall; not at 3 tiles; not while holding breath | two breathing tests | pass |
| Fast +25 % / sight 5; Strong −15 % / search 14 s / hearing 1.5× | four type tests | pass |
| Screamer: never moves, screams, alerts nearby infected, never catches; cannot scream at a hidden player | two Screamer tests; window Screamer test; screenshot 07 | pass |
| Types per mission on unchanged patrol slots (also after restart) | `test_each_mission_gets_its_types...` (all 9 levels) | pass |
| Each type loads its own supplied model, darkened and opaque, with animation playing | window test for levels 1.2, 2.2 and 3.3; screenshots 09 | pass |
| Darker under two lights, never black | window render test; screenshot 08 | pass |
| Minimap: fog of war, live positions, room change, three at once, type colours, chase pulse | two window minimap tests; screenshots 05, 06 | pass |
| Breathing and footstep sounds silent while hidden | window sound test | pass |
| C ignored outside the level or while typing | window test | pass |
| Text-game `hold`, status, help | `test_the_text_game_hold_command_and_status` | pass |
| Existing gameplay | full suite; both campaigns (`tour_gui.py`); Auto-Play for both leads (`autoplay_check.py`) | pass |

**Campaigns after the update** (`tour_gui.py`, offscreen):

| | Levels | Puzzles | Lines shown | Missing voices | Subtitle mismatches | Errors |
|---|---|---|---|---|---|---|
| Emma | 9/9 | 31 | 717 | 0 | 0 | none |
| Ryan | 9/9 | 31 | 750 | 0 | 0 | none |

The automatic doors opened 46 times in each run, against 51 before the update. Door logic is unchanged; the infected
now move at different speeds, and the Screamer stands still, so they pass through doors less often.

**Auto-Play after the update:** PASS for both leads (9 levels, 31 puzzles, 0 restarts, largest move 0.141 tiles per
frame). Its own code is unchanged. Its demo protection already blinds and deafens the infected, and the new breathing
sense can only make them investigate, never catch.

## 5. Known limitations
1. **Rendering not checked on real hardware.** Screenshots and the darkness test come from the offscreen software
   renderer. Under it, when many textures are loaded, a model can show white or black, or be skipped. Colours on a real
   GPU are not verified.
2. **The Screamer has no animation.** Its model has no skeleton, so it stands still by design and shakes while it
   screams. The crawlers' "fast" and "strong" looks rely on their own crawl clips.
3. **Fast crawler height:** the crawl clips sink below the model's origin. They are lifted by a fixed amount per clip
   (0.40 and 0.64 tiles), so in some frames a hand or knee can dip slightly into the floor or float slightly above it.
4. **No health or combat.** "Durability" does not exist, so the types differ only in speed, senses and timers.
5. **Licences:** the zombie models still have no licence information in the manifest, and they were not part of the
   earlier licence audit. Check them before any commercial use.
6. **Harder normal play:** breathing makes the game somewhat harder. Walking past an infected behind a thin wall within
   2.5 tiles now makes it investigate.
7. **No GIF/video recording**, only screenshots.

## 6. Fresh-extraction test
`mastermind_shadow_heist_zombie_update.zip` was extracted into a new empty folder (`/tmp/z5fresh`). The extracted tree
is byte-identical to the build folder (`diff -r`, caches excluded). The ZIP holds 1123 files.

These checks were run from the extracted folder:

| Check | Result |
|---|---|
| Suite with Panda3D | 1801 collected, **1801 passed**, 0 failed, 0 skipped |
| Suite without Panda3D | 1692 collected, **1688 passed**, 0 failed, 10 skipped, 109 not collected |
| Protection (789 baseline files + 9 level hashes; Phase 4's 762 checksums) | pass (part of both suites) |
| `scripts/autoplay_check.py emma` / `ryan` | PASS / PASS (9 levels, 31 puzzles, 0 restarts, largest move 0.141 tiles per frame) |
| The four infected models load from the extracted folder | all 4 OK |
| `python main.py --classic --demo --no-log` | exit 0 |
| `python main.py --graphical --headless` (3D launch) | ran 20 s without error until stopped (`timeout` exit 124), no traceback |
| `save/` after all runs | does not exist (nothing written) |

`tour_gui.py`, both campaigns, was run from the build folder: PASS. The only change after this test is this section,
and the ZIP was rebuilt with it.
