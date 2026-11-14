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
        self._move_player(dt, move)
        self._drain_noise()
        for enemy in self.enemies:
            enemy.update(dt, self)

    def _move_player(self, dt: float, move: tuple[float, float]) -> None:
        player = self.player
        length = math.hypot(*move)
        player.moving = length > 1e-9
        if not player.moving:
            return
        dx, dy = move[0] / length, move[1] / length  # diagonal input is not faster than straight input
        player.facing = (dx, dy)
        stride = settings.FIELD_SPEEDS[player.mode] * dt
        player.x, player.y, _, _ = collision.move(self.world, player.x, player.y, dx * stride, dy * stride,
                                                  settings.FIELD_PLAYER_RADIUS)
        loudness = settings.FIELD_NOISE[player.mode]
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
            reach = dijkstra_costs(graph, event.tile, max_cost=event.loudness - settings.FIELD_HEARING_THRESHOLD)
            for enemy in self.enemies:
                cost = reach.get(enemy.tile)
                if cost is not None:
                    enemy.hear(self, event.tile, event.loudness - cost)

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
