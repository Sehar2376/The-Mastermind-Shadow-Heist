"""FIELD MODE: the player really moves on a grid map, infected patrol it, and terminals open the real puzzles.

The level map is built from the campaign level's own rooms and paths (world/levelgen.py), the puzzles are the level's own
PuzzleBoard (clues, three-level hints and scoring penalties included), and the rules to clear the level match route
mode: visit every checkpoint room, solve every puzzle, then use the exit.

FIELD MODE is a TESTING / developer start (from Level Select): finishing a level here never touches the campaign
progress or the save file. The route-planning game stays the main campaign.

This state holds no drawing code. A front end (the text screen or Panda3D) reads `sim`, `messages` and the helpers
below, and sends: `move`, `wait`, `interact`, and the Actions PAUSE, FIELD_RESTART, INTERACT and BACK.
Pure logic: no engine, no screen.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import settings
from ai.assistant import HintLog
from core.events import Action
from core.puzzle_states import PuzzleState
from core.state_manager import State, StateId, StateManager
from mission.models import Mission
from puzzles.chain import PuzzleBoard
from world.camera import Camera
from world.levelgen import build_level
from world.simulation import FieldSimulation, SimState

DIRECTIONS = {"w": (0.0, -1.0), "s": (0.0, 1.0), "a": (-1.0, 0.0), "d": (1.0, 0.0),
              "north": (0.0, -1.0), "south": (0.0, 1.0), "west": (-1.0, 0.0), "east": (1.0, 0.0)}
STEP_SECONDS = 0.4  # one typed step in the text screen moves the player for this long


class FieldState(State):
    """Play one campaign level on the grid."""

    state_id = StateId.FIELD

    def __init__(self, manager: StateManager, mission: Mission, board_factory: Callable[[], PuzzleBoard], level_code: str,
                 enemy_count: int, on_leave: Callable[[], None], seed: int = 1,
                 on_complete: Callable[[FieldState], None] | None = None) -> None:
        super().__init__(manager)
        # on_complete: the STORY campaign's next step (score + continue_story) when the exit is used with everything
        # done. None = testing field mode (the level just reports LEVEL CLEAR).
        self._on_complete = on_complete
        self.elapsed = 0.0  # real seconds played in this attempt (the 3D campaign scores with it)
        self.room_notes: dict[str, list[str]] = {}  # room id -> what was read there (story, clues): inspectable documents
        self.mission, self.level_code, self._board_factory = mission, level_code, board_factory
        self._enemy_count, self._on_leave, self._seed = enemy_count, on_leave, seed
        self.camera = Camera(60, 15)
        self.coach = None  # a TrainingCoach in the practice course, else None
        self.messages: list[str] = []
        self.clue_lines: list[str] = []
        self.sim: FieldSimulation
        self.board: PuzzleBoard
        self.hints = HintLog()
        self.visited: set[str] = set()
        self.current_room: str | None = None
        self._start_fresh()

    def _start_fresh(self) -> None:
        self.board = self._board_factory()
        self.hints = HintLog()
        level = build_level(self.mission, self.board.rooms, self._enemy_count)
        self.sim = FieldSimulation(level, self._seed)
        # zombie update: each existing patrol slot gets its infected type (M1 normal; M2 + fast; M3 + strong, screamer)
        self.sim.apply_enemy_kinds(settings.ZOMBIE_TYPES_BY_COUNT.get(len(level.patrols), ()))
        self.visited = set()
        self.current_room = None
        self.elapsed = 0.0
        self.room_notes = {}
        self.messages = [f"{self.mission.title}: {self.mission.objective_text()}"]
        self.clue_lines = []
        self._enter_room_if_new()

    # ----- progress ---------------------------------------------------------------------------------------
    @property
    def solved(self) -> int:
        return self.board.solved_count

    @property
    def total_puzzles(self) -> int:
        return self.board.total

    def remaining_checkpoints(self) -> list[str]:
        return [c for c in self.mission.checkpoints if c not in self.visited]

    def next_goal(self) -> dict | None:
        """Phase 1 upgrade: where to go next, for the on-screen pointer. In this order: the next checkpoint room still
        to visit (its terminal if it has one), else the nearest unsolved terminal, else the exit. Returns
        {"label", "tile", "kind"} or None."""
        sim = self.sim
        rooms = dict(sim.level.rooms)
        terminals = {room: tile for tile, room in sim.level.terminals}
        remaining = self.remaining_checkpoints()
        if remaining:
            room = remaining[0]
            order = list(self.mission.checkpoints).index(room) + 1
            tile = terminals.get(room)
            if tile is None and room in rooms:
                x, y, w, h = rooms[room]
                tile = (x + w // 2, y + h // 2)
            if tile is not None:
                return {"label": f"{self.mission.name_of(room)}  (checkpoint {order})", "tile": tuple(tile),
                        "kind": "checkpoint"}
        unsolved = []
        for room, tile in terminals.items():
            slot = self.board.slot(room) if self.board is not None else None
            if slot is not None and not slot.puzzle.solved:
                unsolved.append((math.hypot(tile[0] + 0.5 - sim.player.x, tile[1] + 0.5 - sim.player.y), room, tile))
        if unsolved:
            _d, room, tile = min(unsolved)
            return {"label": f"{self.mission.name_of(room)}  (terminal: solve its puzzle)", "tile": tuple(tile),
                    "kind": "terminal"}
        if sim.level.exit is not None:
            return {"label": "THE EXIT  (press E there)" if self.can_exit else "THE EXIT", "tile": tuple(sim.level.exit),
                    "kind": "exit"}
        return None

    @property
    def can_exit(self) -> bool:
        return self.solved == self.total_puzzles and not self.remaining_checkpoints()

    # ----- acting -----------------------------------------------------------------------------------------
    def move(self, direction: tuple[float, float], seconds: float = STEP_SECONDS, mode: str | None = None) -> None:
        """Walk (or run, or sneak) in a direction for a while. Does nothing while paused, caught or finished."""
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        self.messages, self.clue_lines = [], []
        self.sim.advance(seconds, direction, mode)
        self._enter_room_if_new()
        self._report_danger()

    def tick(self, seconds: float, direction: tuple[float, float], mode: str = "walk") -> None:
        """A real-time frame (the graphical front end): advance the world and keep the last few messages."""
        if self.sim.state is not SimState.RUNNING:
            return
        before = self.current_room
        self.elapsed += seconds
        self.sim.advance(seconds, direction, mode)
        self._enter_room_if_new()
        if self.current_room != before:
            self.messages = self.messages[-4:]
        self._report_danger()
        self.messages = self.messages[-4:]

    def hold_breath(self) -> bool:
        """Stealth: C in the window, `hold` in the text game. Says why when it cannot start."""
        started, message = self.sim.hold_breath()
        self._say(message)
        return started

    def stealth_status(self) -> str:
        """One line for the screen: active (room / corridor countdown), cooling down, or ready."""
        sim = self.sim
        if sim.stealth_active:
            if sim.stealth_room is not None:
                left = settings.STEALTH_ROOM_NOTICE_SECONDS - sim.stealth_time
                timer = f"{math.ceil(left)} s" if left > 0 else "past 30 s"
                return (f"STEALTH ON ({timer}): holding breath until you leave "
                        f"{self.mission.name_of(sim.stealth_room)}")
            left = max(0.0, settings.STEALTH_CORRIDOR_SECONDS - sim.stealth_time)
            return f"STEALTH ON: {math.ceil(left)} s left in the corridor (ends when you enter a room)"
        if sim.stealth_cooldown > 0:
            return f"STEALTH COOLDOWN: {math.ceil(sim.stealth_cooldown)} s"
        return "STEALTH READY"

    # ----- Delivery A: hiding, bleeding, the survival assistant --------------------------------------------------
    assistant_enabled = True  # the optional survival assistant (a front end may switch it off)

    def hide(self) -> bool:
        """Get into the hiding spot you stand at, or come out (H in the window, `hide` in the text game)."""
        changed, message = self.sim.hide()
        self._say(message)
        return changed

    def treat(self) -> bool:
        """The level's one bleeding treatment (T in the window, `treat` in the text game)."""
        used, message = self.sim.treat()
        self._say(message)
        return used

    def survival_status(self) -> str:
        sim = self.sim
        parts = [f"BLOOD {int(math.ceil(sim.blood))}%"]
        if sim.bleeding:
            left = sim.bleed_seconds_left() if hasattr(sim, "bleed_seconds_left") else float("inf")
            clock = f" {int(left)}s" if left != float("inf") else ""
            parts.append(f"BLEEDING{clock}" + (f" - T to treat ({sim.treatments_left} left)" if sim.treatments_left
                                               else " - no treatment left"))
        elif sim.treatments_left:
            parts.append(f"treatments: {sim.treatments_left}")
        else:
            parts.append("no treatment (solve a puzzle)")
        if sim.in_hiding is not None:
            parts.append("HIDDEN (H to come out)")
        return "   ".join(parts)

    def danger(self) -> list:
        """Infected that are a real danger right now: hunting the player, investigating close by, or about to see them."""
        sim = self.sim
        px, py = sim.player.x, sim.player.y
        out = []
        for e in sim.enemies:
            d = math.hypot(e.x - px, e.y - py)
            if e.state.name in ("CHASE", "ATTACK"):
                out.append(e)
            elif e.state.name in ("INVESTIGATE", "SEARCH") and d < settings.ASSISTANT_DANGER_RANGE:
                out.append(e)
            elif d < settings.ASSISTANT_DANGER_RANGE and not getattr(e, "stationary", False):
                fx, fy = e.facing
                if d > 0 and (fx * (px - e.x) + fy * (py - e.y)) / d > 0.2 and \
                        sim.world.line_of_sight(e.tile, sim.player.tile):
                    out.append(e)
        return out

    def threats(self) -> list[dict]:
        """Final 3D update: infected the player can KNOW about, nearest first, for the early warning.

        Known = inside a room the player has already found, or in plain line of sight. Infected in rooms not found yet
        are never listed (no x-ray). Each: {'id', 'kind', 'distance', 'dx', 'dy' (grid offset from the player),
        'state', 'approaching' (it moves toward the player or hunts them), 'room'}."""
        sim = self.sim
        if sim.state is not SimState.RUNNING:
            return []
        px, py = sim.player.x, sim.player.y
        here = sim.player.tile
        rects = {name: rect for name, rect in sim.level.rooms}
        last = getattr(self, "_threat_last", {})
        now: dict[str, float] = {}
        out = []
        for e in sim.enemies:
            d = math.hypot(e.x - px, e.y - py)
            if d > settings.THREAT_WARNING_RANGE:
                continue
            tile = (int(e.x), int(e.y))
            room = next((r for r, (x, y, w, h) in rects.items() if x <= tile[0] < x + w and y <= tile[1] < y + h), None)
            known = (room is not None and room in self.visited) or sim.world.line_of_sight(here, tile)
            if not known:
                continue
            now[e.enemy_id] = d
            closing = e.enemy_id in last and d < last[e.enemy_id] - 1e-3
            out.append({"id": e.enemy_id, "kind": getattr(e, "kind", "normal"), "distance": d, "dx": e.x - px,
                        "dy": e.y - py, "state": e.state.name, "room": room,
                        "approaching": closing or e.state.name in ("CHASE", "ATTACK", "INVESTIGATE")})
        self._threat_last = now
        out.sort(key=lambda t: t["distance"])
        return out

    def survival_advice(self) -> dict | None:
        """The optional survival assistant: None when there is no danger (or it is off, or you are hidden).

        Otherwise {'text', 'spot', 'step', 'distance', 'danger'}: the nearest hiding spot you have ALREADY found (by
        walking distance) and the first step towards it (dx, dy). It only points; it never moves or controls the player,
        and it never reveals spots you have not found."""
        sim = self.sim
        if not self.assistant_enabled or sim.state is not SimState.RUNNING or sim.in_hiding is not None:
            return None
        threats = self.danger()
        if not threats:
            return None
        here = sim.player.tile
        best = None
        for spot in sim.discovered_spots:
            path = _walk_path(sim.world, here, spot)
            if path and (best is None or len(path) < len(best[1])):
                best = (spot, path)
        if best is None:
            tip = "hold your breath (C)" if sim.stealth_cooldown <= 0 and not sim.stealth_active else \
                "break its line of sight"
            return {"text": f"DANGER: no hiding spot found yet. Keep moving and {tip}.", "spot": None, "step": None,
                    "distance": None, "danger": len(threats)}
        spot, path = best
        step = (path[1][0] - here[0], path[1][1] - here[1]) if len(path) > 1 else (0, 0)
        words = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north", (0, 0): "here"}
        name = self.mission.name_of(sim.hiding_spots[spot])
        dist = len(path) - 1
        text = (f"DANGER: hiding spot in {name}, {dist} steps - go {words.get(step, 'on')}" if dist else
                f"DANGER: you are at the hiding spot in {name} - press H to hide")
        return {"text": text, "spot": spot, "step": step, "distance": dist, "danger": len(threats)}

    # ----- Delivery A: mid-level save ----------------------------------------------------------------------------
    def snapshot(self) -> dict:
        """Everything needed to continue THIS level later exactly where it was left (see apply_snapshot). The infected
        are not saved: they start their patrols again when the level is continued."""
        sim, board = self.sim, self.board
        puzzles = {room: {"attempts_used": board.slot(room).puzzle._attempts_used,
                          "status": board.slot(room).puzzle.status.name} for room in board.rooms}
        hints = [{"number": h.number, "kind": h.kind.name, "text": h.text, "next": h.next_location, "charged": h.charged}
                 for h in self.hints.hints]
        return {"level": self.level_code, "version": 1,
                "player": [round(sim.player.x, 3), round(sim.player.y, 3)], "facing": list(sim.player.facing),
                "visited": sorted(self.visited), "current_room": self.current_room, "elapsed": round(self.elapsed, 2),
                "room_notes": self.room_notes, "clues_held": list(board._held), "board_visited": sorted(board._visited),
                "hint_levels": dict(board._hint_levels), "penalty_minutes": board.penalty_minutes,
                "puzzles": puzzles, "hints": hints,
                "stealth_cooldown": round(sim.stealth_cooldown, 2),
                "discovered_spots": [list(t) for t in sim.discovered_spots],
                "blood": round(sim.blood, 2), "bleeding": sim.bleeding, "treatments_left": sim.treatments_left,
                "wounds": sim.wounds}

    def apply_snapshot(self, snap: dict) -> None:
        """Continue the level from a snapshot made by `snapshot` (same level). Unknown or broken parts are skipped."""
        from ai.assistant import Hint, HintKind
        from puzzles.base import PuzzleStatus
        if snap.get("level") != self.level_code:
            raise ValueError("the saved level does not match")
        sim, board = self.sim, self.board
        x, y = snap["player"]
        if sim.world.walkable(int(x), int(y)):
            sim.player.x, sim.player.y = float(x), float(y)
        if snap.get("facing"):
            sim.player.facing = tuple(snap["facing"])
        self.visited = set(snap.get("visited", []))
        self.current_room = snap.get("current_room")
        self.elapsed = float(snap.get("elapsed", 0.0))
        self.room_notes = {k: list(v) for k, v in snap.get("room_notes", {}).items()}
        board._held = [c for c in snap.get("clues_held", []) if c in board._clue_text]
        board._visited = set(snap.get("board_visited", []))
        board._hint_levels = {k: int(v) for k, v in snap.get("hint_levels", {}).items()}
        board.penalty_minutes = int(snap.get("penalty_minutes", 0))
        for room, info in snap.get("puzzles", {}).items():
            slot = board.slot(room)
            if slot is None:
                continue
            slot.puzzle._attempts_used = int(info.get("attempts_used", 0))
            slot.puzzle._status = PuzzleStatus[info.get("status", "UNSOLVED")]
        self.hints = HintLog()
        for h in snap.get("hints", []):
            self.hints.record(Hint(int(h["number"]), HintKind[h["kind"]], h["text"], h.get("next"), None,
                                   bool(h.get("charged", True))))
        sim.stealth_cooldown = float(snap.get("stealth_cooldown", 0.0))
        sim.discovered_spots = [tuple(t) for t in snap.get("discovered_spots", []) if tuple(t) in sim.hiding_spots]
        sim.blood = float(snap.get("blood", settings.BLOOD_MAX))
        sim.bleeding = bool(snap.get("bleeding", False))
        sim.treatments_left = int(snap.get("treatments_left", settings.TREATMENTS_PER_LEVEL))
        sim.wounds = int(snap.get("wounds", 0))
        self.messages = [f"Continuing {self.mission.title} where you left it: {self.solved} of {self.total_puzzles} "
                         f"puzzles solved, {len(self.visited)} rooms found."]
        self.clue_lines = []

    def save_summary(self) -> list[str]:
        """What a mid-level save keeps, in plain words (shown before the player confirms)."""
        return [f"Level {self.level_code}: {self.mission.title}",
                f"Puzzles solved: {self.solved} of {self.total_puzzles}, with their attempts and hints",
                f"Rooms found: {len(self.visited)}, clues: {len(self.board.clues_held)}, time: {int(self.elapsed // 60)} min",
                f"Your position, blood {int(math.ceil(self.sim.blood))}%, treatment "
                f"{self.sim.treatments_left if self.sim.treatments_left else 'none'}, hiding spots found: {len(self.sim.discovered_spots)}",
                "Not kept: where the infected are (they start their rounds again)"]

    def wait(self, seconds: float = 0.5) -> None:
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        self.messages, self.clue_lines = [], []
        self.sim.advance(seconds)
        self._report_danger()

    def interact(self) -> None:
        """Use what is next to the player: a terminal opens its puzzle, the exit ends the level if everything is done."""
        if self.sim.state is not SimState.RUNNING:
            self._say(self._stopped_reason())
            return
        found = self.sim.nearby()
        self.messages, self.clue_lines = [], []
        if found is None:
            self._say("There is nothing here to use. Walk up to a terminal (T) or the exit (X).")
        elif found[0] == "terminal":
            room = found[1]
            assert room is not None
            slot = self.board.slot(room)
            if slot is not None and slot.puzzle.solved:
                self._say("This terminal is already solved.")
                return
            self.sim.pause()  # the world waits while the puzzle screen is open
            self.manager.push(PuzzleState(self.manager, self.board, room, self.mission.name_of(room), self, self.hints))
        elif not self.can_exit:
            needs = []
            if self.solved < self.total_puzzles:
                needs.append(f"solve every puzzle ({self.solved} of {self.total_puzzles} done)")
            if self.remaining_checkpoints():
                needs.append("visit " + ", ".join(self.mission.name_of(c) for c in self.remaining_checkpoints()))
            self._say("The exit is sealed. You still need to " + " and ".join(needs) + ".")
        else:
            self.sim.win()
            if self._on_complete is not None:
                self._say("LEVEL CLEAR. You reached the exit with every puzzle solved.")
                self._on_complete(self)
            else:
                self._say("LEVEL CLEAR (field mode). You reached the exit with every puzzle solved.")

    def puzzle_closed(self, room: str) -> None:
        """The puzzle screen was closed: the world runs again."""
        self.sim.resume()
        slot = self.board.slot(room)
        if slot is not None and slot.puzzle.solved:
            given = self.__dict__.setdefault("_kits_given", set())
            kit = ""
            if room not in given:  # Phase 1 upgrade: each solved puzzle gives one medical kit (once per puzzle)
                given.add(room)
                if self.sim.add_treatment():
                    kit = f" Medical kit found: {self.sim.treatments_left} treatment(s) (T)."
            self._say(f"Puzzle solved ({self.solved} of {self.total_puzzles}).{kit}")

    def handle_action(self, action: Action) -> None:
        if action is Action.PAUSE:
            if self.sim.state is SimState.PAUSED:
                self.sim.resume()
                self._say("Resumed.")
            else:
                self.sim.pause()
                self._say("Paused. The world is frozen. Type pause again to resume.")
        elif action is Action.FIELD_RESTART:
            self._start_fresh()
            self._say("The level restarted from the beginning.")
        elif action is Action.INTERACT:
            self.interact()
        elif action is Action.BACK:
            self._on_leave()

    # ----- messages ---------------------------------------------------------------------------------------
    def _say(self, text: str) -> None:
        self.messages.append(text)

    def _stopped_reason(self) -> str:
        return {SimState.PAUSED: "The game is paused. Type pause to resume.",
                SimState.CAUGHT: "You were caught. Type restart to try again, or back to leave.",
                SimState.WON: "The level is cleared. Type restart to play again, or back to leave."}[self.sim.state]

    def _enter_room_if_new(self) -> None:
        room = self.sim.room_at(self.sim.player.tile)
        if room is None or room == self.current_room:
            return
        self.current_room = room
        if room in self.visited:
            return
        self.visited.add(room)
        self.clue_lines = list(self.board.describe_new_clues(self.board.visit(room), self.manager.puzzle_assist))
        self.messages += list(self.mission.arrival_lines(room))
        self.room_notes[room] = list(self.mission.arrival_lines(room)) + list(self.clue_lines)
        self._say(f"You enter {self.mission.name_of(room)}.")
        slot = self.board.slot(room)
        if slot is not None and not slot.puzzle.solved:
            self._say(f"An interactive puzzle is here: {slot.puzzle.title}. Walk up to the terminal (T) and use it.")

    def _report_danger(self) -> None:
        for event in self.sim.events:  # Delivery A: the simulation's own news (found a spot, wounded, breathe again)
            if "caught you" not in event:
                self._say(event)
        self.sim.events.clear()
        if self.sim.state is SimState.CAUGHT and self.sim.caught_by == "blood loss":
            self._say("You collapse from blood loss. Type restart to try again.")
            return
        if self.sim.state is SimState.CAUGHT:
            self._say(f"CAUGHT by {self.sim.caught_by}. Type restart to try again.")
            return
        chasing = [e for e in self.sim.enemies if e.state.name in ("CHASE", "ATTACK")]
        if chasing:
            self._say(f"DANGER: {len(chasing)} infected {'is' if len(chasing) == 1 else 'are'} after you!")


def _walk_path(world, start, goal):  # noqa: ANN001, ANN202
    """Shortest 4-way walking path (doors count as passable), or [] when there is none."""
    from collections import deque
    prev = {start: None}
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        if cur == goal:
            break
        x, y = cur
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if nxt not in prev and world.passable(*nxt):
                prev[nxt] = cur
                queue.append(nxt)
    if goal not in prev:
        return []
    path = []
    node = goal
    while node is not None:
        path.append(node)
        node = prev[node]
    return path[::-1]
