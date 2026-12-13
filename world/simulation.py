"""The field simulation: one level on the grid with a player and infected enemies. Pure logic, fixed time step.

A front end (text or Panda3D) calls `advance(seconds, move, mode)` with the player's intent and then reads the state to
draw it. Nothing here draws anything.

States: RUNNING, PAUSED (the clock stops), CAUGHT (an infected reached the player), WON (set by the game rules).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum, auto

import settings
from ai.pathfinding import dijkstra_costs
from ds.queue import Queue
from world import collision
from world.enemy import Enemy
from world.grid import GridGraph, GridWorld, SoundGraph, Tile


class SimState(Enum):
    RUNNING = auto()
    PAUSED = auto()
    CAUGHT = auto()
    WON = auto()


@dataclass
class Player:
    x: float
    y: float
    mode: str = "walk"  # sneak, walk or run
    facing: tuple[float, float] = (0.0, 1.0)
    moving: bool = False

    @property
    def tile(self) -> Tile:
        return GridWorld.tile_of(self.x, self.y)


@dataclass(frozen=True)
class NoiseEvent:
    tile: Tile
    loudness: float


@dataclass(frozen=True)
class Level:
    """Everything a simulation needs: the map and what is on it."""

    name: str
    rows: tuple[str, ...]
    start: Tile
    exit: Tile | None
    terminals: tuple[tuple[Tile, str], ...]  # (tile, room id): a puzzle terminal
    rooms: tuple[tuple[str, tuple[int, int, int, int]], ...]  # (room id, (x, y, width, height)) in tiles
    patrols: tuple[tuple[Tile, ...], ...]  # one looping route per enemy


class FieldSimulation:
    """The running level."""

    def __init__(self, level: Level, seed: int = 1) -> None:
        self.level = level
        self.seed = seed
        self.reset()

    def reset(self) -> None:
        """Back to the start of the level (also used by restart). Builds everything fresh."""
        level = self.level
        self.world = GridWorld(level.rows)
        self.rng = random.Random(self.seed)
        self.player = Player(*GridWorld.center_of(level.start))
        self.enemies = [Enemy(f"infected-{i + 1}", *GridWorld.center_of(route[0]), list(route))
                        for i, route in enumerate(level.patrols)]
        self.state = SimState.RUNNING
        self.time = 0.0
        self.caught_by: str | None = None
        self.noise: Queue[NoiseEvent] = Queue()
        self.last_noise: NoiseEvent | None = None
        self.events: list[str] = []  # short messages for the front end (cleared by the front end)
        self._noise_clock = 0.0
        self._path_calls = 0
        self._leftover = 0.0
        self._door_tiles = self.world.find("D")
        self.doors_opened: list[tuple[int, int]] = []  # door tiles that opened (front end plays a sound, then clears)
        # zombie update: stealth (hold breath) and infected types
        self.stealth_active = False
        self.stealth_room: str | None = None  # the room the player was in when stealth began (None: a corridor)
        self.stealth_time = 0.0
        self.stealth_cooldown = 0.0
        self.stealth_log: list[tuple[float, str]] = []  # (time, what happened): started, ended (why)
        self.screams: list[str] = []  # enemy ids that screamed (front end plays a sound, then clears)
        # Delivery A: hiding spots, bleeding and its one treatment
        self.hiding_spots: dict[Tile, str] = self._choose_hiding_spots()  # tile -> room
        self.discovered_spots: list[Tile] = []  # in the order they were found
        self.in_hiding: Tile | None = None
        self.hide_log: list[tuple[float, str]] = []
        self.blood = settings.BLOOD_MAX
        self.bleeding = False
        self.treatments_left = settings.TREATMENTS_PER_LEVEL
        self.wounds = 0
        self.bites = 0  # final update: bites taken this attempt (each costs BITE_DAMAGE blood)
        self._attacking: set[str] = set()
        self.apply_enemy_kinds(getattr(self, "_enemy_kinds", ()))
        self._discover_spots()

    # ----- infected types and stealth ------------------------------------------------------------------------
    def apply_enemy_kinds(self, kinds: tuple[str, ...]) -> None:
        """Give each patrol slot its infected type (normal, fast, strong, screamer). Routes are not changed.
        Kept for restarts (reset)."""
        self._enemy_kinds = tuple(kinds)
        for enemy, kind in zip(self.enemies, self._enemy_kinds):
            enemy.set_kind(kind)

    @property
    def player_hidden(self) -> bool:
        """True while the player holds their breath or is inside a hiding spot: no infected can sense them."""
        return self.stealth_active or self.in_hiding is not None

    # ----- Delivery A: hiding spots -------------------------------------------------------------------------
    def _choose_hiding_spots(self) -> dict[Tile, str]:
        """Pick up to HIDING_SPOTS_PER_LEVEL hiding places (a locker against a wall), one per room, never in the start or
        exit room, never on a terminal, a door side or a patrol waypoint. Spread out: each next room is the one farthest
        from the rooms already chosen. Same level, same spots (no randomness). The level data is not changed."""
        level = self.level
        if not level.rooms:
            return {}
        start_room = self.room_at(level.start)
        avoid = {tile for tile, _room in level.terminals} | {level.start} | ({level.exit} if level.exit else set())
        avoid |= {tuple(p) for route in level.patrols for p in route}
        doors = set(self.world.find("D"))
        candidates: dict[str, Tile] = {}
        for room, (x, y, w, h) in level.rooms:
            if room == start_room:  # Phase 1 upgrade: every other room (the exit room too) gets a locker
                continue
            best: tuple[float, Tile] | None = None
            for ty in range(y, y + h):
                for tx in range(x, x + w):
                    tile = (tx, ty)
                    if tile in avoid or not self.world.walkable(tx, ty):
                        continue
                    near = [(tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)]
                    walls = sum(1 for n in near if not self.world.walkable(*n) and n not in doors)
                    if walls == 0 or any(n in doors for n in near):
                        continue
                    far = min([math.hypot(tx - d[0], ty - d[1]) for d in doors] or [9.0])
                    score = walls * 2.0 + far + 0.5 * min([math.hypot(tx - a[0], ty - a[1]) for a in avoid] or [9.0])
                    if best is None or score > best[0]:
                        best = (score, tile)
            if best is not None:
                candidates[room] = best[1]
        chosen: dict[Tile, str] = {}
        order = [r for r, _rect in level.rooms if r in candidates]
        while order and len(chosen) < settings.HIDING_SPOTS_PER_LEVEL:
            if not chosen:
                pick = order[len(order) // 2]
            else:
                pick = max(order, key=lambda r: min(math.hypot(candidates[r][0] - t[0], candidates[r][1] - t[1])
                                                     for t in chosen))
            chosen[candidates[pick]] = pick
            order.remove(pick)
        return chosen

    def _discover_spots(self) -> None:
        px, py = self.player.tile
        for tile in self.hiding_spots:
            if tile in self.discovered_spots:
                continue
            if math.hypot(tile[0] - px, tile[1] - py) <= settings.HIDING_DISCOVER_RANGE and \
                    self.world.line_of_sight((px, py), tile):
                self.discovered_spots.append(tile)
                self.events.append("You found a hiding spot. Press H there to hide.")
                self.hide_log.append((round(self.time, 3), f"discovered {tile}"))

    def hide(self) -> tuple[bool, str]:
        """Get into the hiding spot you stand at (or come out of it). Returns (changed, message)."""
        if self.state is not SimState.RUNNING:
            return False, "You can only hide while the level is running."
        if self.in_hiding is not None:
            self.in_hiding = None
            self.hide_log.append((round(self.time, 3), "came out"))
            return True, "You come out of hiding."
        here = self.player.tile
        spot = next((t for t in self.hiding_spots if math.hypot(t[0] + 0.5 - self.player.x, t[1] + 0.5 - self.player.y)
                     <= 0.9), None)
        if spot is None:
            return False, "There is no hiding spot here."
        if spot not in self.discovered_spots:
            self.discovered_spots.append(spot)
        hunters = [e for e in self.enemies if e.state.name in ("CHASE", "ATTACK")
                   and math.hypot(e.x - self.player.x, e.y - self.player.y) < settings.HIDING_TOO_CLOSE]
        if hunters:
            self.hide_log.append((round(self.time, 3), f"failed at {spot}: {hunters[0].enemy_id} too close"))
            return False, "Too close! It would see you get in. Get some distance first."
        self.in_hiding = spot
        self.player.x, self.player.y = spot[0] + 0.5, spot[1] + 0.5  # step into the locker you are touching
        self.player.moving = False
        for enemy in self.enemies:
            enemy.lose_player_hiding(self)
        self.hide_log.append((round(self.time, 3), f"hid at {spot} ({here})"))
        return True, "You hide. The infected lose you; they will search, then go back to their rounds."

    # ----- Delivery A: bleeding ----------------------------------------------------------------------------
    def _wound_check(self) -> None:
        attacking = {e.enemy_id for e in self.enemies if e.state.name == "ATTACK"}
        new = attacking - self._attacking
        self._attacking = attacking
        if new and not self.player_hidden and self.state is SimState.RUNNING:
            self.wounds += 1
            if not self.bleeding:
                self.bleeding = True
                left = (f"{self.treatments_left} treatment{'s' if self.treatments_left > 1 else ''} left: press T"
                        if self.treatments_left else "no treatment left: solve a puzzle to get one")
                self.events.append(f"You are wounded and bleeding! ({left})")

    def bite(self, enemy_id: str) -> None:
        """Final update (11 Dec 2026): an infected bit the player. Never instant death: blood is lost at once and the
        bleeding starts (or gets worse). The player collapses only when the blood reaches 0."""
        if self.state is not SimState.RUNNING or self.player_hidden:
            return
        self.bites = getattr(self, "bites", 0) + 1
        if not self.bleeding:  # a treated wound opens again
            self.bleeding = True
            self.wounds = max(self.wounds, 1)
        self.blood = max(0.0, self.blood - settings.BITE_DAMAGE)
        self.last_bite_by = enemy_id
        left = self.bleed_seconds_left()
        self.events.append(f"Bitten! You are bleeding - about {int(left)} s of blood left. Run, hide or treat (T).")
        if self.blood <= 0.0:
            self.catch_player("blood loss")

    def bleed_rate(self) -> float:
        """Blood lost per second now (0 when not bleeding). More wounds and running make it faster."""
        if not self.bleeding:
            return 0.0
        rate = settings.BLEED_PER_SECOND * (1.0 + settings.BLEED_PER_EXTRA_WOUND * max(0, self.wounds - 1))
        if self.player.mode == "run" and self.player.moving:
            rate *= settings.BLEED_RUN_FACTOR
        return rate

    def bleed_seconds_left(self) -> float:
        """The bleeding countdown: seconds until collapse at the current rate (walking pace if standing still)."""
        if not self.bleeding:
            return float("inf")
        rate = settings.BLEED_PER_SECOND * (1.0 + settings.BLEED_PER_EXTRA_WOUND * max(0, self.wounds - 1))
        return self.blood / rate if rate > 0 else float("inf")

    def speed_factor(self) -> float:
        """Bleeding slows the player down little by little: full speed at full blood, BLEED_SLOWEST_SPEED near 0."""
        if not self.bleeding:
            return 1.0
        frac = max(0.0, min(1.0, self.blood / settings.BLOOD_MAX))
        return settings.BLEED_SLOWEST_SPEED + (1.0 - settings.BLEED_SLOWEST_SPEED) * frac

    def _bleed(self, dt: float) -> None:
        if not self.bleeding or self.state is not SimState.RUNNING:
            return
        rate = self.bleed_rate()
        self.blood = max(0.0, self.blood - rate * dt)
        if self.blood <= 0.0:
            self.catch_player("blood loss")

    def treat(self) -> tuple[bool, str]:
        """Use one bleeding treatment (you start with one; each solved puzzle gives one more). Not used up when you are
        not bleeding."""
        if self.state is not SimState.RUNNING:
            return False, "You can only treat a wound while the level is running."
        if not self.bleeding:
            return False, "You are not bleeding."
        if self.treatments_left <= 0:
            return False, "No treatment left. Solve a puzzle to get one, or finish the level before you bleed out."
        self.treatments_left -= 1
        self.bleeding = False
        left = self.treatments_left
        return True, f"You bind the wound. The bleeding stops ({left if left else 'no'} treatment{'s' if left != 1 else ''} left)."

    def add_treatment(self) -> bool:
        """Phase 1 upgrade: a solved puzzle gives a medical kit (one more treatment, up to TREATMENTS_MAX)."""
        if self.treatments_left >= settings.TREATMENTS_MAX:
            return False
        self.treatments_left = min(settings.TREATMENTS_MAX, self.treatments_left + settings.TREATMENTS_PER_PUZZLE)
        return True

    def hold_breath(self) -> tuple[bool, str]:
        """Start stealth (C in the window, `hold` in the text game). Returns (started, message)."""
        if self.state is not SimState.RUNNING:
            return False, "You can only hold your breath while the level is running."
        if self.stealth_active:
            return False, "You are already holding your breath."
        if self.stealth_cooldown > 0:
            return False, f"Not ready yet: catch your breath for {math.ceil(self.stealth_cooldown)} more seconds."
        self.stealth_active = True
        self.stealth_room = self.room_at(self.player.tile)
        self.stealth_time = 0.0
        self._noise_clock = 0.0
        while not self.noise.is_empty():  # noise you already made before holding your breath is dropped too
            self.noise.dequeue()
        for enemy in self.enemies:
            enemy.lose_player(self)
        self.stealth_log.append((round(self.time, 3), f"started in {self.stealth_room or 'a corridor'}"))
        if self.stealth_room is not None:
            return True, "You hold your breath. The infected lose you until you leave this room."
        return True, (f"You hold your breath. The infected lose you for {int(settings.STEALTH_CORRIDOR_SECONDS)} "
                      "seconds, or until you enter a room.")

    def _update_stealth(self, dt: float) -> None:
        if not self.stealth_active:
            self.stealth_cooldown = max(0.0, self.stealth_cooldown - dt)
            return
        self.stealth_time += dt
        here = self.room_at(self.player.tile)  # the real room the player stands in (corridors: None)
        if self.stealth_room is not None:
            if here != self.stealth_room:
                self._end_stealth(f"left {self.stealth_room}")
        elif here is not None:
            self._end_stealth(f"entered {here}")
        elif self.stealth_time >= settings.STEALTH_CORRIDOR_SECONDS:
            self._end_stealth("corridor time over")

    def _end_stealth(self, why: str) -> None:
        self.stealth_active = False
        self.stealth_cooldown = settings.STEALTH_COOLDOWN_SECONDS
        self._noise_clock = 0.0
        self.stealth_log.append((round(self.time, 3), f"ended: {why}"))
        self.events.append("You breathe again.")

    # ----- control ---------------------------------------------------------------------------------------
    def pause(self) -> None:
        if self.state is SimState.RUNNING:
            self.state = SimState.PAUSED

    def resume(self) -> None:
        if self.state is SimState.PAUSED:
            self.state = SimState.RUNNING

    def win(self) -> None:
        if self.state is SimState.RUNNING:
            self.state = SimState.WON

    def catch_player(self, enemy_id: str) -> None:
        if self.state is SimState.RUNNING:
            self.state = SimState.CAUGHT
            self.caught_by = enemy_id
            self.events.append(f"{enemy_id} caught you.")

    def take_path_budget(self) -> bool:
        """Enemies share a small number of A* searches per step, so many enemies cannot freeze a frame."""
        if self._path_calls >= settings.ENEMY_PATH_BUDGET_PER_STEP:
            return False
        self._path_calls += 1
        return True

    # ----- stepping --------------------------------------------------------------------------------------
    def advance(self, seconds: float, move: tuple[float, float] = (0.0, 0.0), mode: str | None = None) -> int:
        """Run whole fixed steps for `seconds` of game time with this player intent. Returns how many steps ran."""
        if mode is not None:
            self.set_mode(mode)
        self._leftover += max(0.0, seconds)
        steps = 0
        while self._leftover >= settings.FIELD_STEP - 1e-9 and self.state is SimState.RUNNING:
            self._leftover -= settings.FIELD_STEP
            self.step(settings.FIELD_STEP, move)
            steps += 1
        if self.state is not SimState.RUNNING:
            self._leftover = 0.0
        return steps

    def set_mode(self, mode: str) -> None:
        if mode not in settings.FIELD_SPEEDS:
            raise ValueError(f"unknown movement mode {mode!r}")
        self.player.mode = mode

    def step(self, dt: float, move: tuple[float, float]) -> None:
        """One fixed step. Does nothing unless the simulation is RUNNING (paused, caught and won stop the world)."""
        if self.state is not SimState.RUNNING:
            return
        self.time += dt
        self._path_calls = 0
        self._move_player(dt, (0.0, 0.0) if self.in_hiding is not None else move)  # a hidden player stays put
        self._update_stealth(dt)
        self._discover_spots()
        self._drain_noise()
        for enemy in self.enemies:
            enemy.update(dt, self)
        self._wound_check()
        self._bleed(dt)
        self._auto_doors()

    DOOR_OPEN_REACH = 1.6   # a door opens when a body's centre comes this close to the door tile's centre
    DOOR_CLOSE_REACH = 2.2  # and closes again once every body is further than this (never on someone)

    def _auto_doors(self) -> None:
        """Automatic sliding doors: they open for the player and for the infected, and close behind them.
        A closed door blocks movement and sight and muffles sound (see GridWorld, SoundGraph)."""
        world = self.world
        if not self._door_tiles:
            return
        bodies = [(self.player.x, self.player.y)] + [(e.x, e.y) for e in self.enemies]
        for tile in self._door_tiles:
            cx, cy = tile[0] + 0.5, tile[1] + 0.5
            near = min(math.hypot(bx - cx, by - cy) for bx, by in bodies)
            if near <= self.DOOR_OPEN_REACH:
                if world.open_door(*tile):
                    self.doors_opened.append(tile)
            elif near > self.DOOR_CLOSE_REACH and world.door_open(*tile):
                world.close_door(*tile)

    def _move_player(self, dt: float, move: tuple[float, float]) -> None:
        player = self.player
        length = math.hypot(*move)
        player.moving = length > 1e-9
        if not player.moving:
            return
        dx, dy = move[0] / length, move[1] / length  # diagonal input is not faster than straight input
        player.facing = (dx, dy)
        stride = settings.FIELD_SPEEDS[player.mode] * dt * self.speed_factor()  # final update: bleeding slows you
        player.x, player.y, _, _ = collision.move(self.world, player.x, player.y, dx * stride, dy * stride,
                                                  settings.FIELD_PLAYER_RADIUS)
        loudness = 0.0 if self.player_hidden else settings.FIELD_NOISE[player.mode]  # holding breath: silent
        self._noise_clock += dt
        if loudness > 0 and self._noise_clock >= settings.FIELD_NOISE_INTERVAL:
            self._noise_clock = 0.0
            self.noise.enqueue(NoiseEvent(player.tile, loudness))

    def _drain_noise(self) -> None:
        """Spread each queued noise around corners (Dijkstra) and tell every enemy that can hear it."""
        graph = SoundGraph(self.world)
        while not self.noise.is_empty():
            event = self.noise.dequeue()
            self.last_noise = event
            best_ear = max([1.0] + [e.hearing for e in self.enemies])  # a Strong infected hears 1.5x as far
            reach = dijkstra_costs(graph, event.tile,
                                   max_cost=(event.loudness - settings.FIELD_HEARING_THRESHOLD) * best_ear)
            for enemy in self.enemies:
                cost = reach.get(enemy.tile)
                if cost is None:
                    continue
                heard = event.loudness - cost / enemy.hearing
                if heard >= settings.FIELD_HEARING_THRESHOLD:
                    enemy.hear(self, event.tile, heard)

    # ----- interaction -----------------------------------------------------------------------------------
    def nearby(self) -> tuple[str, str | None] | None:
        """The closest thing the player can use: ('terminal', room) or ('exit', None), within reach. None if nothing."""
        best: tuple[float, str, str | None] | None = None
        candidates = [(tile, "terminal", room) for tile, room in self.level.terminals]
        if self.level.exit is not None:
            candidates.append((self.level.exit, "exit", None))
        for tile, kind, key in candidates:
            cx, cy = GridWorld.center_of(tile)
            distance = math.hypot(cx - self.player.x, cy - self.player.y)
            if distance <= settings.FIELD_INTERACT_REACH and (best is None or distance < best[0]):
                best = (distance, kind, key)
        return None if best is None else (best[1], best[2])

    def room_at(self, tile: Tile) -> str | None:
        """The room whose rectangle contains this tile, if any (corridors belong to no room)."""
        for room, (x, y, w, h) in self.level.rooms:
            if x <= tile[0] < x + w and y <= tile[1] < y + h:
                return room
        return None

    def path_exists(self, a: Tile, b: Tile) -> bool:
        """Can a body walk from a to b? (a flood fill, used to prove a generated level is solvable)"""
        from ai.pathfinding import dfs_reachable
        return b in dfs_reachable(GridGraph(self.world), a)
