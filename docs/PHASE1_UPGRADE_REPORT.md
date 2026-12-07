# Phase 1 upgrade: modes, menus, Field Guide, briefings, survival

This is the first of three phases of the "Complete UI, Gameplay & Presentation Upgrade":

* **Phase 1 (this one):** Player and Developer Mode, settings, the in-game menu, Characters readability, the
  first-time Field Guide, mission briefings and navigation, and the infected, survival and Mission 3 changes.
* **Phase 2:** the map redesign, story screens, puzzle UI, the clue notebook, achievements and environments.
* **Phase 3:** the pitch video and the final report.

No story text, dialogue, character identity, puzzle, level layout or approved asset was changed. The full-story
Auto-Play and the classic game still work.

## 1. Player Mode and Developer Mode

The game always **starts in Player Mode**. A small switch in the **top-right corner** of the menu screens shows the
mode and changes it:

* **PLAYER MODE / SWITCH TO DEVELOPER.** Switching to Developer Mode first asks for confirmation, because Developer
  Mode shows spoilers.
* **DEVELOPER MODE / SWITCH TO PLAYER.** Switching back happens at once.

| | Player Mode | Developer Mode |
|---|---|---|
| Main menu | Continue, New Game, Chapters, Characters, Field Training, How to Play, Settings, Exit | All of those, plus WATCH THE STORY (full Auto-Play or one level) and DEVELOPER TOOLS (Level Select [Test], Walk a Level [Test], Tech Chart) |
| Characters | Only characters the story has introduced | Every character, fully revealed |
| Chapters | Only the levels you have reached | Every level, marked DEVELOPER - PLAY, played like a replay (the save is not changed) |
| Briefing | One button into the level | Also the classic route planner |

The Chapters screen keeps its design. The status line on the main menu (saved game, next level) now sits on a dark
band with red edges and a slow, faint red glow, so it reads clearly over the moving background.

## 2. Settings, in-game menu, Characters

* **Settings** is one page in five labelled groups. Every control is a working button or slider with a one-line
  explanation under it:
  * SOUND: music, sound effects, mute.
  * VOICE: dialogue, narration, auto-advance.
  * DISPLAY: brightness, camera view.
  * SURVIVAL MODE: the survival assistant, scare effects.
  * ADVANCED: the graphics mode.
* **In-game MENU.** One MENU button (or Tab) in a level opens: MAP (M), JOURNAL / CLUES (J), SOUND & SETTINGS,
  CAMERA VIEW (V), CONTROLS (K) and PAUSE (P). It replaces the four small buttons that were there. Opening settings
  from a level no longer shows the pause menu on top of them.
* **Characters.** The spotlight behind the model is brighter. The names, the fact rows (first met, scenes, lines),
  the abilities, the skill file, the biography and "seen in levels" are larger and bold where they are labels. This is
  the same for every character; no names or story details were changed.

## 3. The Field Guide (first-time tutorial)

Before a player's first level, a five-page illustrated **Field Guide** opens once. It can be opened again at any time
with **K**, MENU → CONTROLS, or from the briefing. The level waits while it is open.

| Page | What it explains | Animation |
|---|---|---|
| 1 Move and look | WASD / arrows, Shift run (loud), Ctrl sneak (silent), mouse look, Q/Z turn, wheel or + / - zoom, V camera views | WASD key caps light up in turn and a dot walks the matching way |
| 2 Use things | E use/read, F flashlight, M map, J journal, Tab menu, P pause, K guide, F10 settings | - |
| 3 The infected hear you | Standing still or sneaking makes no sound; walking is heard about 2 tiles away; running about 8 tiles; they see you only about 1.5 tiles away | Noise rings grow from the player and an infected walks towards the running one |
| 4 Stay alive | C hold your breath (the exact room/corridor rule), H hide in a locker, T treat a wound (start with 1; +1 for each puzzle, up to 3) | The player walks into a locker; the door closes; an infected walks past |
| 5 Your goal | The objective line, terminals and puzzles, the exit, restarting, and a legend of every colour on the map | The "you" marker pulses |

## 4. Mission briefings and navigation

* **The briefing is now a picture page.** It shows:
  * a picture of the real level with its infected (rendered by the game with `scripts/make_briefing_art.py`);
  * the mission and level, centred in bold, with progress pips ("LEVEL 5 OF 9 | MISSION 2 OF 3 | DIFFICULTY");
  * the situation;
  * the route (START → checkpoints in order → GOAL);
  * what clears the level;
  * your team.

  One big **ENTER THE LEVEL (Enter)** button goes straight into the 3D level. The text-game command box and the
  duplicate buttons are no longer on this screen.
* **NEXT pointer.** At the top of the level screen: "NEXT: <place> (checkpoint 2) 16 m", with a green arrow turned
  towards it. It points to the next checkpoint, then the nearest unsolved terminal, then the exit.
* **Room banner.** On entering a room its name appears in large letters for a moment, with CHECKPOINT n, TERMINAL HERE
  (E) or EXIT HERE.

## 5. Infected, survival, Mission 3

* **Sound first.** The infected find you mainly by noise:
  * Running is heard far away (about 8 tiles), walking only close by (about 2 tiles).
  * Sneaking, standing still and hiding make no noise.
  * They notice you by sight only within 1.5 tiles (`ENEMY_DETECT_SIGHT`). One already chasing you keeps you in view
    up to 4 tiles (`ENEMY_CHASE_SIGHT`).
  * Your footsteps keep a chasing infected on your trail; going quiet loses it.
  * Breathing is heard within 1.5 tiles (was 2.5).
* **Lockers in every room** except the start room. There, holding your breath already protects you until you leave
  the room; that C rule is unchanged.
* **Treatment.** You start each level with 1 treatment. Every solved puzzle gives one more, once per puzzle, up to 3.
  T uses one when you are bleeding. The level screen shows how many you have.
* **Mission 3 balance.**

  | Setting | Before | Now |
  |---|---|---|
  | Screamer's scream (loudness) | 16 | 12 |
  | Time between screams | every 8 s | every 12 s |
  | Strong infected hearing | 1.5× | 1.25× |
  | Strong infected search time | 14 s | 10 s |

  The types and patrol routes are the same.
* **Terminals and puzzle progress** were checked by solving every level with Auto-Play (see the tests below).

## 6. Third-person camera and room models

* **Problem found while testing:** at the start of level 2.2 the camera showed only a flat wall. The camera's
  wall check used the level grid. A room model can have its own wall inside a grid room, so the camera ended up
  behind that model wall.
* **Fix (`ui/field_view.py`):** each camera direction is now also checked with a ray against the room model's own
  walls (`_model_ray`, `_model_limit`). The camera chooses the side that keeps it clear of the player. Results are
  cached, and only the best directions are checked, so each camera update takes about 4 ms.
* **Measured on all nine levels (6,176 positions):** the camera is closer than 0.75 to the player at 16
  positions. All 16 are inside the sealed airlocks, which is the same as before this change.

## Known issue (for Phase 2)

* In level 1.2, the "Main Corridor" room looks noisy and washed out in third person in the offscreen GL renderer.
  The camera from before Phase 1 shows the same thing, so Phase 1 did not cause it. It is planned for the Phase 2
  environment work.

## Tests

* **New:** `tests/test_phase1_upgrade.py` covers sound first, lockers in all nine levels, treatment, the NEXT
  pointer, the two modes, the settings page, the in-game menu, the Field Guide and the briefing.
* **Older perception tests** (sight cone, line of sight, the earlier ranges and types) still test those mechanics.
  They now run with the earlier ranges through the `classic_senses` fixture in `tests/conftest.py`.
* **Updated for the new briefing:** `tests/test_gui_campaign.py`.
* **Developer note:** the window remembers that the Field Guide was seen in `save/graphics.json`.

All results are from Linux. Windows was not tested.
