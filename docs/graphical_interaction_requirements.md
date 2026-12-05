# Future graphical interaction requirements

**Status today (honest):** the game has a text front end and a BASIC Panda3D field mode (`--graphical`, `world/`, `ui/panda_app.py`).
In the field mode the player walks a connected map built from simple Panda3D built-in shapes and generated textures (there is no
artwork), enters rooms (which give clues and story lines) and uses terminals, which open the real puzzle screen. It was tested
OFFSCREEN with the software renderer only; a visible window was not verified. These are still NOT built: inspecting photographs,
interacting with objects other than terminals, doors and room transitions, and dedicated graphical puzzle interfaces. Those are the
requirements below.

## What the graphical version must let the player do

1. **Inspect photographs.** Photographs are objects the player can pick up, turn over and zoom into. Examples that already exist
   in the story: the group photograph in the Director's Office (one figure cut out, Level 2.3), and the three photographs in the
   Memory Room (Level 3.3), whose back carries Whitlock's handwritten key "N.R., S.W., P.R., T.K., A.V.". Reading the back of a
   photograph must be an action the player chooses, not text shown automatically.
2. **Interact with objects in the rooms.** Every puzzle has a physical object: the guard locker, the generator panel, the records
   closet reader, the junction box, the code desk, the symbol wall, the mixing station, the cabinet, the gear crank, the valve bank,
   the terminals, the director's desk, the records wall, the audio player, the bookshelves, the vault console. The player walks to it,
   gets a prompt, and uses it.
3. **Open a dedicated puzzle interface.** Using a puzzle object opens a focused screen for that puzzle (a keypad, a wire board, a
   symbol panel, a mixing station, a gear view, a sort table, a console), drawn from the same data the text screen uses.

## What must not change

* The puzzle logic (`puzzles/`), the answers, the clue chain, the scoring and the route planner stay as they are. A graphical screen
  is another way to show a `PuzzleView` and to send `submit_answer(text)`, `BACK` and `RESET_PUZZLE`.
* Story scenes, memories and callbacks keep coming from `data/story/campaign.json`. A scene's `kind`, `subtitle`, `trigger`,
  `transition_in` and `transition_out` tell a graphical front end how to stage a flashback.
* Direct puzzle solutions (`Puzzle.solution()`) stay available to the automated demo and the tests only. Normal play never prints them.

## Clues in a graphical game

* In normal play a found clue is announced by its title and filed in the clue file (the `clues` command today; a journal or inventory
  screen later). Its text is read on request, and the player decides which clue matters.
* Practice mode (`--assist`, and the demo) shows the clue text when found and on the puzzle screen.

## Data the graphical version will still need

* An object id and a model for every puzzle, photograph and clue.
* Camera and interaction points per room, and per-room layout (for example the Level 9 corridor: lift at the west end, vault door
  halfway along it, incinerator door at the east end).
* Animation and sound cues for puzzle success and lockout (the `story` and `lockout` lines already say what happens).
