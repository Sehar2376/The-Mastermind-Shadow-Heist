"""Input actions: what the player asked the game to do.

An Action is a game-level meaning such as "confirm" or "back". Game logic
reacts to Actions only, never to raw keys or mouse clicks. The drawing layer
(ui/) translates keyboard, mouse or typed text into Actions. That keeps logic
free of any engine and lets tests send Actions directly.

Phase 5 adds the mission event queue (a priority queue) in a separate module.
"""

from __future__ import annotations

from enum import Enum, auto


class Action(Enum):
    """Discrete things the player can ask the game to do."""

    NAV_UP = auto()
    NAV_DOWN = auto()
    NAV_LEFT = auto()
    NAV_RIGHT = auto()
    SELECT = auto()  # toggle the highlighted item (a team member)
    CONFIRM = auto()  # accept and go forward
    BACK = auto()  # go back one screen
    CYCLE_ALGORITHM = auto()  # next route algorithm (BFS, Dijkstra, A*) on the review screen
    TOGGLE_COMPARE = auto()  # show or hide the algorithm comparison on the review screen
    UNDO_STEP = auto()  # take back the last step of the player's route
    FINISH_ROUTE = auto()  # submit the route the player has built
    ASK_HINT = auto()  # ask the assistant for the next room (counts as a hint)
    ASK_ROUTE = auto()  # ask the assistant for the whole remaining route (counts as a hint)
    INSPECT_PUZZLE = auto()  # take a closer look at the puzzle object in this room (opens nothing)
    OPEN_PUZZLE = auto()  # start the puzzle in the room the team stands in (opens the puzzle screen)
    PUZZLE_HINT = auto()  # ask for the next hint of the open puzzle (one level at a time, costs points)
    INTERACT = auto()  # FIELD MODE: use the terminal or exit the player stands next to
    PAUSE = auto()  # FIELD MODE: pause or resume
    FIELD_RESTART = auto()  # FIELD MODE: restart the level
    TEST_RESTART = auto()  # TESTING: restart the selected level
    TEST_LEVELS = auto()  # TESTING: back to the level selection screen
    RESET_PUZZLE = auto()  # end a puzzle lockout (the penalty has already been charged)
    QUIT_WINDOW = auto()  # the window's close button
