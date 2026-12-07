# Third-person camera, one-level demo, portraits and ending sound

Four separate changes were made, one after another, and each was tested on its own. No story text, dialogue, level
layout, puzzle, control, game rule or character model was changed. The Eagle-Eye settings from the previous update
are unchanged (7 tiles, 47°); a test checks this.

## 1. Third-person camera (`ui/field_view.py`)

### What was wrong (found by measuring, not guessed)

| Measurement | Before | After |
|---|---|---|
| Spots tested (every 4th walkable tile of 1.1, 2.2 and 3.3, eight directions) where the camera came closer than 0.75 tiles to the player's centre (inside or on the body) | 287 of 2,008 (14%) | 16 of 6,176 on all nine levels; all of them are in two sealed one-tile airlocks |
| A full Auto-Play run of the story (24,119 third-person frames): frames with the camera closer than 0.85 tiles | 3,098 | 88 (all at 0.84–0.85) |
| Same run: closest the camera came | 0.18 tiles (inside the head) | 0.85 tiles |
| Same run: frames where the camera distance jumped by more than 0.25 tiles | 1,548 | 636 (mostly quick turns at corridor corners) |

The causes were in the camera's collision and positioning code, not in the zoom setting:

* **The arm only shrank.** When a wall was behind the player, the camera was pulled in along the same line until it
  sat on the player (0.2 tiles from the centre), because the only fallback tried ±35° and ±70°.
* **Going down instead of up.** When pulled in close, the camera was also lowered to about shoulder height, which put
  it inside the head.
* **Snap to the wall.** Any blocking snapped the camera at once, which caused the sudden jumps and zoom-ins.
* **Zoom.** The mouse wheel could zoom in to 0.9 tiles.

### What it does now (a spring arm on the level grid and room models)

* **Keeps clear of the body.** The camera keeps at least 0.85 tiles from the player's centre (`TP_BODY_GAP`). When
  close, it stays above head height, looking down over the shoulder.
* **Swings round walls.** If a wall is behind the player, the arm swings smoothly to the side that has room,
  preferring straight behind. It goes past 100° only in a dead-end corner. It cuts straight across rather than
  sweeping through the wall and the body.
* **Furniture.** If only a room model's furniture is in the way on every side, the camera may pass over that
  furniture. Walls and closed doors still stop it.
* **Never through a wall, without sudden jumps.** It pulls in quickly when a wall comes between camera and player,
  and lets out smoothly. It stops a little short of the wall instead of hitting it.
* **The whole body stays on screen.** When close (short corridors), the lens widens a little (75° to at most 95°),
  so head to feet stays in view. It goes back to 75° in open rooms.
* **Sealed airlocks.** The only spots with no room at all are two sealed one-tile airlocks. There the character is
  faded a little instead of showing the inside of the model.
* **Zoom minimum** is now 1.5 tiles (was 0.9).

**Tested:** outdoors (Facility Gate, Service Yard), rooms, the narrow corridors, backed against walls and in corners,
walking a whole level route with the camera turning to follow, and a full Auto-Play run of the story.
`tests/test_third_person_camera.py` has 8 tests.

## 2. Auto-Play: one level (`ui/autoplay.py`, `ui/panda_app.py`, `ui/menus.py`)

* **Full story.** Unchanged: the same buttons, the same robot and the same check (`scripts/autoplay_check.py`).
* **One level.** Open it from **WATCH THE STORY → ONE LEVEL** on the main menu, or **AUTO-PLAY ONE LEVEL (CHOOSE)**
  on HQ. Choose Emma or Ryan and any level from 1.1 to 3.3.
* **It starts at that level.** It uses the game's own level-test path: the story leading into the level, the real
  briefing, the real 3D level (the same map, infected, puzzles and companions), and the story after it. It never plays
  earlier levels.
* **Nothing is saved.** It runs on Auto-Play's own throw-away test session, so nothing is saved, advanced or marked
  completed.
* **Controls while it plays:** PAUSE (F11), REPLAY LEVEL, STOP: OTHER LEVEL, RETURN TO MENU (F12).
* **When it finishes:** "LEVEL x.y DEMO FINISHED", with REPLAY LEVEL, OTHER LEVEL and RETURN TO MENU. In the level
  chooser, BACK returns to the Watch-the-Story choice.

## 3. The female scientist and Noah: portraits and the Characters screen

The uploaded models were checked before choosing:

* **The lab-coat scientist model** (`modern-scientist-in-a-lab-coat`) is a man, so it was not used for her.
* **Other female models.** The unused ones are fantasy, stylised or already assigned (Emma, Sophia, Anna/Leah/Ines,
  the female guard).
* **Dr. Nadia Rourke (the female scientist):** a still portrait of `shen_mei_from_resident_evil_infinite_darkness.glb`
  (a woman in a dark suit). It was earlier set aside only as a Sophia candidate.
* **Noah:** a still portrait of `joyful_steps.glb` (a young man/teen in a plaid shirt), which was unassigned.
  `cartoon_asian_boy.glb` is still not used.

Only the two 512 × 512 pictures are added (`assets/ui/portraits/rourke.png`, `noah.png`), made with
`scripts/make_story_portraits.py` in the same light and framing as the other portraits. The models are not copied into
the game, because these characters do not move.

The same picture is used in every place:

* their dialogue lines;
* the "new character" card;
* the Characters screen.

Nobody is listed twice, every other entry is unchanged, and they stay locked until the story introduces them. Licences
were not checked: **not cleared for commercial use** (see `CREDITS.md`).

## 4. Ending: building-collapse sound (`ui/cinematics.py`, `scripts/make_collapse_audio.py`)

The ending cinematic, where the city's buildings collapse, now has collapse sounds. They are original sounds made from
scratch: no samples, so there is nothing to license.

| Sound | When it plays | What it sounds like |
|---|---|---|
| `collapse_rumble` | At the start, and again at 6 s | A deep structural rumble |
| `collapse_debris` | As buildings fall, at most once every 0.5 s | Concrete and rubble falling |
| `collapse_impact` | With the blasts, at most once every 0.8 s | A heavy impact |
| `collapse_final` | When the sky burns white | One last, long impact |

* **Level.** The sounds are mostly deep (over half their energy is below 200 Hz). Together they peak at 0.78 before
  the music. With the menu music at its normal level, the mix peaks at −1.4 dB, so nothing clips.
* **Visuals unchanged.** The sounds use their own random numbers, so the city falls exactly as before; a test checks
  this.
* **Preview.** `ending_collapse_sound_preview.mp3` (delivered separately) is that mix.

## Tests

* **New:** `tests/test_third_person_camera.py` (8 tests) and `tests/test_demo_portrait_sound_update.py` (9 tests).
* **Updated to the new decisions:** `tests/test_gui_campaign.py` and `tests/test_graphics.py`. Rourke and Noah now
  have portraits; Rourke's must still never be the male model.
* **Updated for the new camera:** two older tests expected the camera to sit on the player when a wall was right
  behind them. They now expect the camera to swing aside instead:
  * `tests/test_zombie_update_gui.py`: the "lamp far" spot moved from 4 tiles to 3 tiles, because at 4 tiles the
    player stood against a wall.
  * `tests/test_panda3d.py`: in the follow test, the walk ends in a corridor with a wall behind the player, so the
    camera follows from about 2.4 tiles to the side.

All results are from Linux. Windows was not tested.
