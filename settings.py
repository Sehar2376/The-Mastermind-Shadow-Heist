"""Central configuration for Mastermind: Shadow Heist.

Every tunable number or string lives here so that no "magic numbers" are
scattered through the code. This module must stay free of engine imports
(no pygame, no Panda3D) so that game logic and tests can use it without a
window.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

# --- Game ---------------------------------------------------------------------
TITLE: Final[str] = "Mastermind: Shadow Heist"
SUBTITLE: Final[str] = "THE LAST FORMULA"  # the storyline title, shown under the game title
TAGLINE: Final[str] = "Plan. Strategize. Escape."

# --- Timing (fixed timestep, used by the 3D loop from Phase 4B) ------------------
TARGET_FPS: Final[int] = 60  # render frame cap
FIXED_UPDATE_HZ: Final[int] = 60  # game logic updates per second
FIXED_DT: Final[float] = 1.0 / FIXED_UPDATE_HZ  # seconds per logic update
MAX_FRAME_TIME: Final[float] = 0.25  # clamp long frames (window drag, breakpoint)
MAX_UPDATES_PER_FRAME: Final[int] = 5  # stops the "spiral of death"

# --- Randomness -------------------------------------------------------------------
DEFAULT_SEED: Final[int] = 1337  # same seed -> same game, which helps testing

# --- Logging ------------------------------------------------------------------------
LOG_ENABLED: Final[bool] = True  # False: only errors are shown
LOG_LEVEL: Final[str] = "INFO"  # DEBUG, INFO, WARNING, ERROR
LOG_FILE: Final[str | None] = None  # e.g. "mastermind.log" to also log to a file
LOG_FORMAT: Final[str] = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"

# --- Paths ------------------------------------------------------------------------------
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent
DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
MISSIONS_DIR: Final[Path] = DATA_DIR / "missions"
CHARACTERS_FILE: Final[Path] = DATA_DIR / "characters.json"
DEFAULT_MISSION_PATH: Final[Path] = MISSIONS_DIR / "mission1.json"
STORY_DIR: Final[Path] = DATA_DIR / "story"
CAMPAIGN_FILE: Final[Path] = STORY_DIR / "campaign.json"
PUZZLE_FILE: Final[Path] = STORY_DIR / "puzzles.json"
PROFILE_FILE: Final[Path] = PROJECT_ROOT / "save" / "profile.json"  # "played before" + seen tips (not the game save)
SAVE_FILE: Final[Path] = PROJECT_ROOT / "save" / "campaign.json"  # story progress: the lead and the next level
SYNDROME_FILE: Final[Path] = STORY_DIR / "syndrome.json"  # the stages of Hollow Syndrome (one source for every screen)
BRIEFINGS_FILE: Final[Path] = STORY_DIR / "briefings.json"  # level briefing tabs
TECH_CHART_FILE: Final[Path] = DATA_DIR / "tech_chart.json"  # the Logic and Technology chart (project demonstration)

# --- Data structures ------------------------------------------------------------------------
QUEUE_INITIAL_CAPACITY: Final[int] = 16  # starting size of our circular-array Queue
QUEUE_GROWTH_FACTOR: Final[int] = 2  # the Queue doubles when it fills up
HASHMAP_INITIAL_BUCKETS: Final[int] = 8
HASHMAP_MAX_LOAD_FACTOR: Final[float] = 0.75  # entries per bucket before the map grows
HASHMAP_GROWTH_FACTOR: Final[int] = 2

# --- Characters and skills --------------------------------------------------------------------
SKILL_NAMES: Final[tuple[str, ...]] = ("logic", "technology", "analysis", "observation")
SKILL_MIN: Final[int] = 1
SKILL_MAX: Final[int] = 10
SKILL_REQUIREMENT_MET_AT: Final[int] = 0  # a requirement is met when team skill >= requirement + this

# --- Teams ---------------------------------------------------------------------------------------
TEAM_SIZE_MIN: Final[int] = 2  # specialists chosen per mission (the Professor always leads)
TEAM_SIZE_MAX: Final[int] = 3

# --- Mission files ---------------------------------------------------------------------------------
MISSION_MAX_LOCATIONS: Final[int] = 60
MISSION_MAX_CHECKPOINTS: Final[int] = 6  # any-order planning tries every order: 6! = 720 at most
CHECKPOINT_ORDER_ANY: Final[str] = "any"
CHECKPOINT_ORDER_FIXED: Final[str] = "fixed"
MISSION_MAX_TEXT_LENGTH: Final[int] = 600  # briefing and descriptions
MISSION_DIFFICULTIES: Final[tuple[str, ...]] = ("Easy", "Medium", "Hard")  # allowed "difficulty" values
MISSION_DEFAULT_DIFFICULTY: Final[str] = "Normal"  # shown when a mission file has no "difficulty"

# --- Route planning ------------------------------------------------------------------------------------
ROUTE_MAX_EXPANSIONS: Final[int | None] = None  # cap per search; None = no cap (maps are small)

# --- Player-planned route, hints and score (Phase 4B) -----------------------------------------------
PLAYER_ROUTE_MAX_STEPS: Final[int] = 60  # stops endless wandering; undo is always available
SCORE_MAX: Final[int] = 100
SCORE_PER_EXTRA_MINUTE: Final[int] = 4  # points lost for each minute slower than the best route
SCORE_PER_NEXT_ROOM_HINT: Final[int] = 5  # points lost for each "next room" hint
SCORE_PER_ROUTE_HINT: Final[int] = 25  # points lost for each "whole route" hint (it hands over the plan)
SCORE_TOP_RATING_MAX_HINTS: Final[int] = 0  # the top rating needs this few hints or fewer
SCORE_RATINGS: Final[tuple[tuple[int, str], ...]] = (  # (minimum points, title), best first
    (90, "Mastermind"), (70, "Professional"), (40, "Amateur"), (0, "Rookie"))

# --- Field mode: the grid world, the player and the infected (world/) --------------------------------------------
FIELD_STEP: Final[float] = 1.0 / 30.0  # fixed simulation step in seconds (the game loop feeds whole steps)
FIELD_PLAYER_RADIUS: Final[float] = 0.3  # tiles
FIELD_MAX_SUBSTEP: Final[float] = 0.2  # tiles: no single collision step is longer, so nothing tunnels through a wall
FIELD_SPEEDS: Final[dict[str, float]] = {"sneak": 1.5, "walk": 3.0, "run": 5.0}  # tiles per second
FIELD_NOISE: Final[dict[str, float]] = {"sneak": 0.0, "walk": 4.0, "run": 10.0}  # loudness at the source (sound map cost units)
FIELD_NOISE_INTERVAL: Final[float] = 0.5  # seconds between two noise events from a moving player
FIELD_HEARING_THRESHOLD: Final[float] = 2.0  # an infected hears a noise if its loudness on that tile is at least this
FIELD_INTERACT_REACH: Final[float] = 1.3  # tiles: how close the player must be to use a terminal or the exit
ENEMY_RADIUS: Final[float] = 0.3
ENEMY_SPEEDS: Final[dict[str, float]] = {"patrol": 1.6, "investigate": 2.4, "search": 2.0, "chase": 3.6, "attack": 0.0}
# Final 3D update (5 Dec 2026): every infected moves 10% slower (all states, all types alike, so Normal / Fast /
# Strong keep their differences) to give the player a fair moment to react. Fast still chases at about 4 tiles/s.
ENEMY_SPEED_SCALE: Final[float] = 0.90
# Early warning: an infected the player could know about (inside a room they have found, or in plain sight) within
# this many tiles is announced (on-screen arrow + distance, a soft sound, a ring on the minimap) before it is on them.
THREAT_WARNING_RANGE: Final[float] = 8.0
ENEMY_SIGHT_RANGE: Final[float] = 7.0  # tiles (halved when the player sneaks)
# Phase 1 upgrade (7 Dec 2026), SOUND FIRST: the infected find you mainly by the noise you make (walking a little,
# running a lot; sneaking, standing still and hiding make none). Sight only works very close: it notices you by sight
# within ENEMY_DETECT_SIGHT tiles; an infected already chasing you keeps you in view up to ENEMY_CHASE_SIGHT tiles.
ENEMY_DETECT_SIGHT: Final[float] = 1.5
ENEMY_CHASE_SIGHT: Final[float] = 4.0
ENEMY_FOV_DEGREES: Final[float] = 110.0
ENEMY_CLOSE_SENSE: Final[float] = 1.2  # tiles: an infected this close notices you even behind its back
ENEMY_ATTACK_RANGE: Final[float] = 0.9
ENEMY_ATTACK_TIME: Final[float] = 0.5  # seconds in contact before the player is caught
ENEMY_LOSE_SIGHT_TIME: Final[float] = 3.0  # seconds without seeing you before a chase becomes a search
ENEMY_SEARCH_TIME: Final[float] = 8.0
ENEMY_REPLAN_INTERVAL: Final[float] = 0.4
ENEMY_PATH_BUDGET_PER_STEP: Final[int] = 3  # A* calls allowed per simulation step for all enemies together
ENEMY_PATH_MAX_EXPANSIONS: Final[int] = 4000
ENEMY_STUCK_TIME: Final[float] = 1.5

# --- Zombie update (30 Nov 2026): breathing, stealth (C / hold) and four infected types ----------------------------
ENEMY_BREATH_RANGE: Final[float] = 1.5  # tiles: an infected this close hears the player breathing, even through walls
# (Phase 1 upgrade, sound first: was 2.5; standing still and quiet is now safe unless an infected is right next to you)
STEALTH_KEY: Final[str] = "c"  # the 3D window key; the text game uses the command `hold`
STEALTH_CORRIDOR_SECONDS: Final[float] = 30.0  # protection started in a corridor lasts this long (or until a room)
STEALTH_ROOM_NOTICE_SECONDS: Final[float] = 30.0  # shown countdown in a room (protection lasts until you leave it)
STEALTH_COOLDOWN_SECONDS: Final[float] = 60.0  # after protection ends, before it can be used again
SCREAMER_LOUDNESS: Final[float] = 12.0  # the Screamer's scream (sound-map units): alerts infected nearby
SCREAMER_COOLDOWN: Final[float] = 12.0  # seconds between two screams
# (Phase 1 upgrade, Mission 3 balance: the scream was 16.0 every 8 s; the Strong infected heard 1.5x and searched 14 s)
SCREAMER_TURN_DEGREES_PER_SECOND: Final[float] = 40.0  # a Screamer stands still and slowly looks around
# Per type: speed factor, sight range (tiles, halved when sneaking), search time (s), hearing factor, stationary.
ZOMBIE_TYPES: Final[dict[str, dict[str, float]]] = {
    "normal": {"speed": 1.0, "sight": 7.0, "search": 8.0, "hearing": 1.0, "stationary": 0.0},
    "fast": {"speed": 1.25, "sight": 5.0, "search": 8.0, "hearing": 1.0, "stationary": 0.0},
    "strong": {"speed": 0.85, "sight": 7.0, "search": 10.0, "hearing": 1.25, "stationary": 0.0},
    "screamer": {"speed": 0.0, "sight": 7.0, "search": 8.0, "hearing": 1.0, "stationary": 1.0},
}
# --- Delivery A (4 Dec 2026): hiding spots, the survival assistant, bleeding ------------------------------------------
# Phase 1 upgrade: a hiding locker in EVERY room except the start room (where holding your breath already protects
# you until you leave it). Was: at most 3 per level, never in the start or exit room.
HIDING_SPOTS_PER_LEVEL: Final[int] = 99
HIDING_DISCOVER_RANGE: Final[float] = 3.5  # tiles, with line of sight: the spot is noticed and stays on the map
HIDING_TOO_CLOSE: Final[float] = 1.5  # an infected this close that is chasing you sees you get in: hiding fails
HIDE_KEY: Final[str] = "h"  # the 3D window; the text game uses `hide` (and `hide` again to come out)
TREAT_KEY: Final[str] = "t"  # the 3D window; the text game uses `treat`
BLOOD_MAX: Final[float] = 100.0
BLEED_PER_SECOND: Final[float] = 1.6  # about a minute from full to collapse
BLEED_RUN_FACTOR: Final[float] = 1.5  # running makes it worse
# Final update (11 Dec 2026): a zombie attack is NEVER instant death. A bite takes a chunk of blood and starts (or
# worsens) the bleeding; the infected then staggers back for a moment, which is the player's chance to run, hide or
# treat the wound. The player collapses only when the blood reaches 0. Bleeding also slows the player down little by
# little (the lower the blood, the slower). AI, sight, hearing and detection rules are unchanged.
BITE_DAMAGE: Final[float] = 15.0  # blood lost at once per bite
BITE_RECOVER_SECONDS: Final[float] = 2.5  # the infected staggers this long after a bite (it does not move or bite)
BLEED_PER_EXTRA_WOUND: Final[float] = 0.25  # each wound after the first makes the bleeding 25% faster
BLEED_SLOWEST_SPEED: Final[float] = 0.70  # with almost no blood left the player moves at 70% speed
TREATMENTS_PER_LEVEL: Final[int] = 1  # treatments you start a level attempt with (a restart starts afresh)
# Phase 1 upgrade: every puzzle you solve gives one more treatment (a medical kit in the terminal room), up to this many
TREATMENTS_PER_PUZZLE: Final[int] = 1
TREATMENTS_MAX: Final[int] = 3
ASSISTANT_DANGER_RANGE: Final[float] = 5.0  # tiles: an infected this close that could see you soon counts as danger
# The types per patrol slot, by how many infected a level has (= the mission number: 1, 2, 3). Routes are unchanged.
ZOMBIE_TYPES_BY_COUNT: Final[dict[int, tuple[str, ...]]] = {
    1: ("normal",), 2: ("normal", "fast"), 3: ("normal", "strong", "screamer")}

# --- Puzzle hints (three levels, on request only) -------------------------------------------------------------
PUZZLE_HINT_LEVELS: Final[int] = 3
PUZZLE_HINT_COSTS: Final[tuple[int, int, int]] = (2, 5, 10)  # score points: gentle direction, stronger guidance, near-solution
# Final update (11 Dec 2026): HINT POINTS (core/hint_points.py). Every hint asks for confirmation first (OK / Cancel) and
# is paid from these points; each hint costs more than the last; the points come back only when a level is completed.
HINT_POINTS_START: Final[int] = 100
HINT_POINTS_STEP: Final[int] = 10  # 1st hint 10, 2nd 20, 3rd 30, 4th 40 ...

# --- Text screen (the 4A demo UI, also the planned last-resort fallback) -----------------------------------
TEXT_UI_WIDTH: Final[int] = 74
TITLE_STORY_HEADER: Final[str] = "MASTERMIND: SHADOW HEIST"  # top line of every cutscene record
TEXT_UI_TYPING_DELAY: Final[float] = 0.012  # seconds per character when a cutscene is typed out on a real terminal
TEXT_UI_PROMPT: Final[str] = "> "
TEXT_UI_MAX_COMMAND_SUGGESTIONS: Final[int] = 2  # "Did you mean ...?" offers at most this many

# --- UI text ---------------------------------------------------------------------------------------------------
TEXT_MENU_NEW_GAME: Final[str] = "New Game"
TEXT_MENU_CONTINUE: Final[str] = "Continue"
TEXT_MENU_CHAPTERS: Final[str] = "Chapter Select (unlocked levels)"
TEXT_MENU_LEVEL_SELECT: Final[str] = "Level Select [TESTING / DEVELOPER]"
TEXT_MENU_FIELD: Final[str] = "Walk a Level on the Map [FIELD MODE, TESTING]"
TEXT_MENU_TRAINING: Final[str] = "Field Training (short practice course)"
TEXT_MENU_TECH_CHART: Final[str] = "Logic and Technology Chart"
TEXT_MENU_CHARACTERS: Final[str] = "Characters"  # Delivery A: the character collection
TEXT_MENU_INSTRUCTIONS: Final[str] = "How to Play"
TEXT_MENU_EXIT: Final[str] = "Exit"
TEXT_WELCOME_LINES: Final[tuple[str, ...]] = (
    "You are the Professor.",
    "Your crew is waiting for a plan.",
    "Choose your team. Plan the route. Do not waste a minute.",
)
TEXT_STORY_WELCOME_LINES: Final[tuple[str, ...]] = (
    "A deadly disease is spreading across the world.",
    "One scientist says he is close to a cure.",
    "He needs a small team brave enough to go where no one came back from.",
)
TEXT_WELCOME_PROMPT: Final[str] = "Press Enter to begin."
TEXT_MENU_TUTORIAL: Final[str] = "Watch the tutorial"  # Phase 2: the animated tutorial (3D window only)
TEXT_LOAD_FAILED: Final[str] = "Could not load the game data"
TEXT_INSTRUCTIONS: Final[tuple[str, ...]] = (
    "  You are the Professor. Plan the route for your crew through a building.",
    "",
    "  1. TEAM      Pick your specialists. They must cover the skills the mission needs.",
    "  2. BRIEFING  Read the objective: a START, CHECKPOINT room(s) and a GOAL.",
    "  3. ROUTE     Travel room by room. Visit every CHECKPOINT, then reach the GOAL.",
    "  4. REVIEW    Submit your route and see your score next to the best route.",
    "",
    "  Good to know:",
    "   * Type a number to choose. Type 'help' on any screen to see its commands.",
    "   * 'undo' takes back a step for free. Every hint costs points.",
    "   * The assistant helps only when you ask. You always make the final choice.",
    "   * When you reach the GOAL with every checkpoint done, you submit the route.",
)

# One-time tips: shown the FIRST time a screen appears, then never again ('help' shows them again).
TEXT_TIPS: Final[dict[str, str]] = {
    "team": "Type a number to pick a specialist, and the same number again to drop them. "
            "Then type ok. Every skill in the skill check should say OK.",
    "briefing": "This is your mission. Read the objective, then type ok to start planning.",
    "route": "Type the number of a room to travel there. undo takes a step back for free. "
             "hint asks the assistant for the next room and costs points.",
    "route_map": "The map shows the building and where the team is. Type map to see it again.",
    "review": "This is your result. Type compare to see how BFS, Dijkstra and A* did on this map.",
    "puzzle": "Read the clues, then type your answer and press Enter. Stuck? Type hint: it gives help one level at a time. Three wrong answers lock the puzzle. "
              "Type clues to read every clue you have, or back to leave.",
}

TEXT_STORY_INSTRUCTIONS: Final[tuple[str, ...]] = (
    "  You play Emma or Ryan, sent into a sealed facility to find a formula.",
    "  The story has 3 missions of 3 levels each. Your crew grows as you go.",
    "",
    "  For every level:",
    "   1. BRIEFING  Read the objective: START, CHECKPOINT room(s), GOAL.",
    "   2. ROUTE     Travel room by room. Visit every CHECKPOINT, then",
    "                reach the GOAL.",
    "   3. REVIEW    Submit your route. See your score and the best route.",
    "   4. STORY     Watch what happens next, then start the next level.",
    "",
    "  Good to know:",
    "   * Type a number to choose. Type 'help' to see the commands.",
    "   * 'undo' takes back a step for free. Every hint costs points.",
    "   * Notes and radio calls appear the first time you enter a room.",
    "   * Some rooms hold an interactive PUZZLE. Type 'inspect' to look at it,",
    "     'start' to work on it, then type your answer. Three wrong answers",
    "     lock it (and cost minutes). 'hint' inside a puzzle gives 3 levels of",
    "     help, one at a time, only when you ask (each costs points).",
    "   * 'syndrome' shows the Hollow Syndrome file.",
    "   * Solve every puzzle, then reach the GOAL. 'clues' lists your clues.",
)

# --- Puzzles ---
PUZZLE_MAX_ATTEMPTS: Final[int] = 3  # wrong answers allowed before the puzzle locks out
PUZZLE_DEFAULT_MINUTES: Final[int] = 2  # game minutes a puzzle costs the crew
PUZZLE_LOCKOUT_PENALTY_MINUTES: Final[int] = 3  # extra game minutes after a lockout
PUZZLE_MAX_TEXT: Final[int] = 200  # longest title or hint in a puzzle definition
