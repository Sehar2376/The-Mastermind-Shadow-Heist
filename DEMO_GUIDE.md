# Mastermind: Shadow Heist — demo guide (Phase 4 final build)

Tested on Linux from a fresh extraction of the final ZIP, using offscreen rendering.
**Windows and a real on-screen GPU window have not been tested.**

## 1. Extract
Extract `Mastermind_Shadow_Heist_Phase4_FINAL.zip` anywhere. You get one folder, `Mastermind_Shadow_Heist/`, and
everything the game needs is inside it.

## 2. Install (once)
You need Python **3.12 or 3.13**. On Windows, tick "Add python.exe to PATH" when you install it.

- **Windows:** double-click **`RUN_GAME_3D.bat`**. The first time, it creates `.venv` and installs `requirements.txt`
  (pytest, Panda3D 1.10.x, panda3d-gltf and numpy). Then it starts the 3D window.
- **Linux / macOS:** `./run_game_3d.sh`, or by hand:
  ```
  cd Mastermind_Shadow_Heist
  python -m venv .venv
  . .venv/bin/activate            # Windows: .venv\Scripts\activate
  pip install -r requirements.txt
  python main.py --graphical
  ```
- **Text-only game (no Panda3D needed):** `python main.py`. Classic Mode: `python main.py --classic`.

## 3. Normal gameplay
The welcome screen opens first. Then go to the **Headquarters** menu and choose **1 New Game**, and pick Emma or Ryan.
The story pages play with their voices:
- **NEXT**, Enter or Space shows the next line;
- **SKIP PAGE** skips the rest of the page;
- **AUTO** advances by itself.

At a briefing, choose **EXPLORE THE LEVEL IN 3D**.

| In the 3D level | Key |
|---|---|
| Move | WASD |
| Run / sneak | Shift / Ctrl |
| Use or read | E |
| Map | M |
| Journal | J |
| Turn the camera | Q / Z |
| Pause menu | P or Esc |

## 4. Developer / Test Mode: M1, M2, M3 and any level
1. On HQ, choose **3 Level Select [TESTING / DEVELOPER]**.
2. Click **MISSION 1**, **MISSION 2** or **MISSION 3** (it highlights the first level), or click any **LEVEL x.y**.
   The selected level turns red and is marked `>`.
3. Optional: **PLAY AS** switches between Emma and Ryan. **MODE** switches between route planning and walking the map
   in 3D.
4. Click **START LEVEL x.y**. You can also type `m1`, `m2`, `m3`, `2.2` or a number in the box and press Enter.
5. **BACK** or Esc returns to HQ. Test levels never change the real save.

## 5. Puzzles: Complete and Back
At a terminal, press **E**. The puzzle opens with a control panel (keypad, wires, symbols, mixing station, gears,
order cards, cipher wheel or password terminal).

- **Complete:** use the panel (or type), then press **SUBMIT ANSWER** or Enter. If the answer is right, the puzzle
  closes by itself after a moment and shows **PUZZLE COMPLETE: …**. You are back in the level.
- **Back:** press **BACK TO GAME (Esc) - nothing lost**, or Esc, at any time. No attempt is used and it is not a
  failure. When you come back, the panel is as you left it.
- Only a wrong **submitted** answer uses an attempt.

## 6. Watch the Story (Auto-Play demo)
On HQ, click **WATCH THE STORY (AUTO-PLAY): EMMA** or **… RYAN**.
To watch only one level, click **AUTO-PLAY ONE LEVEL (CHOOSE)** (or **WATCH THE STORY → ONE LEVEL** on the main
menu). Pick the lead and a level from 1.1 to 3.3. The demo starts right at that level and stops when it is done.
Then choose **REPLAY LEVEL**, **OTHER LEVEL** or **RETURN TO MENU**. The same buttons are on screen while it plays.
- The infected are real: they see, hear and hunt the robot player. It escapes like a player would: it runs to a hiding
  spot it has found and hides (H), holds its breath (C), or outruns them. Once in the story it is wounded and uses the
  treatment (T). (Auto-Play has a little demo pacing so the story always moves on: see `docs/DEMO_UPDATE_REPORT.md`.)
- **PAUSE/RESUME** (F11) and **EXIT** (F12) are at the top.
- Exit returns to HQ.
- The demo never touches your save.

## 7. Back to the main menu and exit safely
- **From a level:** P or Esc opens the pause menu. **LEAVE THE LEVEL (B)** goes back to the briefing. Its **BACK**
  returns toward HQ.
- **From HQ:** choose **7 Exit**, or close the window.
- **Saving:** progress is saved automatically when a story level is finished. You see **PROGRESS SAVED**.
  **Continue** on HQ resumes at the next level.
- **Mid-level progress is not saved:** puzzles solved in an unfinished level are lost on exit.

## 8. Run the tests
- `python -m pytest -q`: the full suite.
- `python scripts/autoplay_check.py emma`: the whole Auto-Play campaign, offscreen.
- `python main.py --classic --demo --no-log`: Classic Mode smoke test.
