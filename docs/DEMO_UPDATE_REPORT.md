# Demo update: real zombie chases in "Watch the Story" (5 December 2026)

## What was asked

"Make the demo show everything properly. If a zombie meets the team, it must really go after them, and the demo must
show how the player escapes. Zombies must not walk through the people." Choices confirmed by the project owner:

| Question | Choice |
|---|---|
| Which demo | Auto-Play ("Watch the Story") in the game **and** a recorded MP4 video |
| How the robot escapes | A mix: run, hide in a found locker (H), hold breath (C) |
| Wound and treatment | Yes, once: a wound, the bleeding, then the treatment (T) |
| Zombies walking through people | Fix it in the real game and in the demo (visual only) |

## What changed

### 1. Auto-Play: the infected are real (`ui/autoplay.py`)

Before, Auto-Play made every infected blind and deaf (`shield`), so they patrolled straight through the team. That
protection is gone. The infected now see, hear and hunt the robot exactly as they hunt a player. The robot escapes the
way a player would:

1. **Hide:** if it has already found a hiding spot that is near, it runs there (Shift), steps onto the locker and hides
   (H). It stays hidden while an infected is hunting, investigating or searching close by, or can see the locker, then
   comes out (H).
2. **Hold breath:** otherwise, if C is ready, it holds its breath. Every hunter loses it at once.
3. **Outrun:** otherwise it runs to the reachable tile farthest from the hunters, then tries again.
4. **The one wound:** the first time it is hunted inside a room, it lets the infected reach it. The wound starts the
   bleeding, it runs away at once, and after 2 seconds of visible bleeding it uses the level's one treatment (T).

The camera of Auto-Play turns during a hunt so the infected stays in the picture (`ui/panda_app.py`,
`_autoplay_camera`).

**Demo pacing (Auto-Play only, never the real game).** A scripted robot cannot always out-think real infected, so the
Auto-Play run alone has these rules. They are applied to the Auto-Play run's own simulation objects only:

- after the robot gets away, the infected that hunted it go on with their rounds and leave it alone for 25 seconds;
- an attack wounds the robot but never ends the level (bleeding out still would);
- after the level's one treatment is used, an attack no longer wounds it;
- if the robot is boxed in and cannot shake the hunters off, they are let go (happened once in a full run).

The real game is unchanged: infected catch and wound the player as before (`tests/test_demo_update.py` checks this).

### 2. Nobody walks through anybody on screen (`ui/field_view.py`)

Visual only: the simulation (positions, collisions, AI, catching) is exactly as before, and every level's layout hash
is unchanged.

- A zombie is never **drawn** closer than 0.62 tiles to the player or a companion, and never inside a wall.
- A companion steps aside when a zombie comes within 0.95 tiles, then eases back onto the lead's trail.
- While the lead hides in a locker, the companions are hidden too (the team hides together).

### 3. A memory fix found while testing (`ui/field_view.py`)

The 3D view kept a list of every level's ceiling lamps and never emptied it, so each new level kept the old level's
lamps alive (and the per-frame lamp sort grew longer). The list is now emptied when a level is built, and the old
level's animated characters are cleaned up. In a test run of three levels the game used about 90 MB less. Memory
still grows a little with every level played in one session (it did before this update too); the cause of the rest
was not found in this update.

### 4. The demo video (`scripts/record_autoplay_demo.py`, new developer tool)

Plays Auto-Play offscreen with a fixed 30 fps clock and records the chosen levels (default 1.1, 2.2 and 3.1: one of
each infected line-up). The delivered video `mastermind_autoplay_demo_zombie_chases.mp4` (1280 x 720, 6 min) was made
with it: levels 1.1, 2.2 and 3.1 with 9 hunts (5 hides, 3 breath-holds, 1 outrun), one wound and its treatment, no
restart. A caption bar says what happens and which algorithm is behind it (A* chase, BFS search, BFS
path to the hiding spot, ...). The sound track is the game's own music and effects, mixed at the exact frames the game
played them.

## Files

| File | Change |
|---|---|
| `ui/autoplay.py` | changed: real infected, escape routine, demo pacing, one wound + treatment |
| `ui/field_view.py` | changed: zombies kept apart from people on screen, companions dodge and hide; old level's lamps and Actors released |
| `ui/panda_app.py` | changed: Auto-Play camera keeps the hunter in view |
| `scripts/autoplay_check.py` | changed: also reports hunts and escapes; fails on a restart |
| `scripts/record_autoplay_demo.py` | new: records the demo MP4 |
| `tests/test_demo_update.py` | new: 6 tests |
| `tests/test_phase4_gui.py` | changed: the full Auto-Play test also checks hunts, escapes, wound and treatment |
| `tests/test_zombie_update_protection.py` | changed: `ui/autoplay.py` listed as changed on purpose by this update |
| `tests/test_zombie_update_gui.py` | changed: the "darker but never black" picture test fixes the lamp flicker and keeps companions out of the measured spot (it failed now and then on OpenGL, also in the previous build) |
| `docs/DEMO_UPDATE_REPORT.md` | new: this report |
| `README.md`, `DEMO_GUIDE.md` | changed: Auto-Play description |

## Results (Linux)

| Check | Result |
|---|---|
| `python -m pytest -q` with Panda3D (software renderer) | **1,909 passed** |
| `MASTERMIND_RENDERER=gl python -m pytest -q` (Mesa OpenGL, shaders) | **1,908 passed, 1 failed** (see below) |
| `python -m pytest -q` without Panda3D | **1,735 passed, 15 skipped** |
| `scripts/autoplay_check.py emma` | **PASS**: 9 levels, 31 puzzles, 0 restarts, 28 hunts (23 hid, 3 held breath, 1 outran, 1 let go), wound shown and treated |
| `scripts/autoplay_check.py ryan` | **PASS**: 9 levels, 31 puzzles, 0 restarts, 28 hunts |
| Largest move in one frame (no teleporting) | 0.236 tiles (limit 0.3) |
| `--demo` and `--classic --demo` output | byte-identical to the original (test passes) |
| Every level's grid, doors and patrol routes | unchanged (layout hashes match) |

**The one OpenGL failure.** `test_darker_material_is_darker_but_never_black_under_two_lights` measures how dark an
infected looks in a rendered picture. It passes on its own, in its file, and together with every other picture-test
file tried (including the long Auto-Play tests). It fails only near the end of the complete OpenGL run, where the
measured spot comes out completely black in both pictures, which points to the offscreen renderer itself late in a very
long run rather than to the game. The same test also failed now and then in the previous build. It passes in the
complete software-renderer run.

All results above were repeated from a fresh extraction of the delivered ZIP. Not tested on Windows.
