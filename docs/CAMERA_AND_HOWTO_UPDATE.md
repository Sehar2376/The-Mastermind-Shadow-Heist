# Eagle-Eye camera and How-to-Play screen update

Two separate, visual-only changes. No story text, level layout, character model, puzzle, control or game rule was
changed. The default camera is still the third-person view; Eagle Eye is the view you get with **V** or by zooming
out of third person with the mouse wheel / **-**.

## 1. Eagle-Eye camera (`ui/field_view.py`)

### What was wrong

* **The walls and furniture disappeared.** The cutaway clip plane that is meant to remove only the walls between
  the camera and the player was facing the wrong way. It cut away the far walls, the tall furniture and the room
  decoration, and kept only bare floor. The rooms looked empty and you could not see where the walls and doors were.
* **Zooming out of third person gave a close-up.** The camera entered Eagle Eye at a distance of 5 tiles. Zooming in
  inside Eagle Eye could go down to 3.5 tiles before it switched back. Both views were too close to show a room.
* **The camera followed with no smoothing.** Every small step of the player moved the whole picture.

### What it does now

| Setting | Before | Now |
|---|---|---|
| Default distance from the player | 8.5 tiles (5.0 when entered by zooming out) | 7.0 tiles, both ways |
| Closest distance | 3.5 tiles | 5.5 tiles, so it can never zoom into the character |
| Farthest distance | 18 tiles | 10 tiles |
| Look-down angle | 63° | 47° (kept between 40° and 60°) |
| Follow | Exact, every frame | Smooth (it catches up in about a third of a second, about 0.3 tiles behind at walking pace). It snaps on a new level or a teleport |
| Cutaway | Cut the far walls and furniture | Cuts only what stands on the camera's side of the player (from half a tile in front of them). Walls beside and behind the player, furniture, doors and the floor stay |

The distance was chosen after a short look at common practice. Isometric action cameras are usually set at a pitch
of about 30–45° and a "boom" of roughly 10–15 m. The user asked for the camera to stay closer to the character than
a strategy-game view, so 7 tiles at 47° was chosen. At this setting the character is clearly visible at the centre,
with the room, walls, doors, furniture and nearby zombies around them (see the screenshots in the delivery
message). The values are the constants `EAGLE_DIST`, `EAGLE_MIN`, `EAGLE_MAX`, `EAGLE_PITCH`, `EAGLE_FOLLOW` near the
top of `ui/field_view.py`.

The fix to the cutaway also helps the first-person view, which uses the same plane. It no longer clips the walls in
front of the player.

### Tested in play (Linux, GL renderer, offscreen)

Screenshots were taken in a room and a narrow corridor of level 1.1, and in levels 2.2, 2.3, 3.1 and 3.3, from
four camera directions. A walk at walking pace was measured: the largest camera step per frame was 0.08 tiles, the
lag stayed under 0.3 tiles, and the camera stayed about 6.9 tiles from the player.

## 2. How to Play screen (`ui/howto_screen.py`, `ui/panda_app.py`)

This screen appears after **Have you played before? → First time playing** (and from the main menu's HOW TO PLAY).

* It uses the **same lines** the plain screen showed, word for word. A test checks that no word is lost or added.
  The only change is that each `*` bullet is drawn as a small red diamond.
* The title has depth: stacked shadow layers, a faint red glow and a light top edge. It zooms in gently when the
  screen opens, then floats very slightly (0.006 screen units).
* The intro sits in a card. The four level steps (BRIEFING, ROUTE, REVIEW, STORY) are numbered cards in a 2×2 grid.
  The tips are a list with red diamond markers. Each block fades in and settles in turn (about 0.55 s each, 0.07 s
  apart). Everything is still within about 1.3 seconds.
* The body text is 0.041 screen units, as large as the plain screen's text.
* The CONTINUE and BACK buttons, the command box and Enter work exactly as before. If a typed command prints any
  other message on this screen, the plain text view comes back, so nothing is ever hidden.

## Tests

`tests/test_camera_howto_update.py` (9 tests):

* Zooming out enters Eagle Eye at room distance and the zoom stays within limits.
* The character's feet, waist and head are on screen in levels 1.1, 2.2 and 3.3 from four directions.
* The follow is smooth and snaps on a teleport.
* The cutaway keeps the far and side walls and cuts only the camera side.
* The guide keeps every word.
* First time playing shows the guide with the same buttons, and it is removed on Continue.
* A typed message falls back to plain text.

Windows: not tested. All results are from Linux.
