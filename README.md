
## Progressive Storytelling and Flashbacks

The story unfolds gradually instead of revealing everything at the beginning.

- The opening introduces Hollow Syndrome, Erebos, Emma, Ryan and the Professor.
- Emma's and Ryan's recruitment memories appear at the end of Mission 1, when they first doubt the Professor.
- Sophia's flashback appears when she joins in Mission 2.
- Daniel's flashback appears when he joins in Mission 3.
- Flashbacks use the `kind: flashback` format in `data/story/campaign.json`, with a subtitle, trigger and transitions.
- The `intro_then` and `outro_then` fields control scenes that appear after levels or missions.
- The text screen displays memories with a wavy frame. The graphical interface can use the same story fields.

The Professor's identity is revealed during the final part of the story.

## Closing Callbacks and Ending

The finale includes short callbacks for each character at the moment they die, in the `outro_then` sequence of Mission 3:

- Sophia: the weight of her lost team.
- Ryan: being used.
- Daniel: regret.
- Emma: betrayal.

Each callback replays lines the player has already heard. Then "The File" shows Voss reducing the four people to Subject 41-A through 41-D, followed by the ending screen.

## Story, Puzzle Flow, Hints and Level Selection

- **Progressive Story:** Character backgrounds are revealed gradually through flashbacks.
- **Puzzle Flow:** Enter a room, use `inspect`, then `start` to begin a puzzle. Submit an answer using `submit <answer>`. Use `hint` for help and `return` to leave. The older `solve` command remains available as a hidden alias.
- **Hints:** Three hint levels are available only when requested, one at a time. The third level requires confirmation. Hint costs are defined in `PUZZLE_HINT_COSTS`.
- **Gear Chamber:** Includes a picture, instructions, a free test rig (`turn <gear>`, `rewind`) and feedback after an incorrect answer.
- **Level Select [TESTING / DEVELOPER]:** Starts any level in a temporary session without changing the actual save.
- **Continue:** Saves story progress after each completed real level in `save/campaign.json`.

Technical documentation is available in `docs/LOGIC_AND_TECHNOLOGY.md` and through the main menu.

## Integrated Project: Run Instructions

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Run the game:

```bash
python main.py
```

Run the complete story demonstration:

```bash
python main.py --demo
```

Run the graphical version:

```bash
python main.py --graphical
```

Run the graphical version in headless mode:

```bash
python main.py --graphical --headless --frames 5 --field 2.3
```

Start field mode for a specific level:

```bash
python main.py --field 2.3
```

Start route-planning mode at a specific level:

```bash
python main.py --level 3.3
```

Run the test suite:

```bash
python -m pytest -q
```

### Main Menu Options

The main menu provides the following options:

- **Level Select [TESTING / DEVELOPER]:** Start any level in a temporary testing session.
- **Walk a Level on the Map [FIELD MODE, TESTING]:** Explore a level using field mode.
- **Field Training:** Practise field movement and interactions.
- **Logic and Technology Chart:** View the technical concepts and algorithms used in the project.

### Field Mode Controls

**Graphical mode:**

- WASD or arrow keys: Move.
- Shift: Run.
- Ctrl: Sneak.
- E: Interact.
- P: Pause.
- R: Restart.
- B: Go back.

**Text mode:**

- `w`, `a`, `s`, `d`: Move.
- `run d`: Run in a direction.
- `sneak a`: Sneak in a direction.
- `e`: Interact.
- `pause`: Pause.
- `restart`: Restart.
- `back`: Return.

For additional technical information, see:

- `docs/LOGIC_AND_TECHNOLOGY.md`
- `docs/COMPARISON_REPORT.md`
- `docs/IMPLEMENTATION_REPORT.md`
