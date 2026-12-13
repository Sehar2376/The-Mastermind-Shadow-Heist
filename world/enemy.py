"""An infected enemy: a finite-state machine with sight, hearing and pathfinding.

States:   PATROL       walk a looping route of waypoints (a circular linked list), pausing at each
          INVESTIGATE  walk to the place a noise came from
          CHASE        run after the player: straight at them when they are close, otherwise along an A* path that is
                       re-planned every 0.4 s or when the player changes tile
          ATTACK       in contact with the player; after 0.5 s in contact the player is caught
          SEARCH       go to where the player was last known and check a few tiles nearby (BFS area), then go back to patrol

Perception:  sight = inside the range, inside the field of view (or very close), and a clear line of sight (no wall between)
             hearing = the noise's loudness on this enemy's tile, after spreading around corners (Dijkstra), is audible

Safety rules (an enemy must never hang or loop forever):
  * path failure: walk to the reachable tile nearest the target instead, and give up the target (-> SEARCH / PATROL)
  * stuck detection: no real progress for 1.5 s drops the path and picks another waypoint
  * every state with a timer ends: INVESTIGATE (10 s), SEARCH (8 s), CHASE without sight (3 s)
"""

from __future__ import annotations

import math
from enum import Enum, auto
from typing import TYPE_CHECKING

import settings
from ai.pathfinding import astar_path, bfs_distances
from ds.circular_list import CircularLinkedList
from world import collision
from world.grid import GridGraph, GridWorld, Tile

if TYPE_CHECKING:
    from world.simulation import FieldSimulation


class EnemyState(Enum):
    PATROL = auto()
    INVESTIGATE = auto()
    CHASE = auto()
    ATTACK = auto()
    SEARCH = auto()


class Enemy:
    """One infected."""

    def __init__(self, enemy_id: str, x: float, y: float, route: list[Tile]) -> None:
        if not route:
            raise ValueError("an enemy needs at least one patrol waypoint")
        self.enemy_id = enemy_id
        self.x, self.y = x, y
        self.facing = (1.0, 0.0)
        self.route: CircularLinkedList[Tile] = CircularLinkedList()
        for waypoint in route:
            self.route.append(waypoint)
        self._waypoint = self.route.head
        self.state = EnemyState.PATROL
        self.path: list[Tile] = []
        self.target: Tile | None = None
        self.last_known: Tile | None = None
        self.search_points: list[Tile] = []
        self.transitions: list[tuple[float, str, str, str]] = []  # (time, from, to, why): the AI decision log
        self.path_failures = 0
        self._wait = 0.0
        self._state_time = 0.0
        self._unseen_time = 0.0
        self._attack_time = 0.0
        self.recover = 0.0  # final update: seconds left of the stagger after a bite (no moving, no biting)
        self._replan_in = 0.0
        self._stuck_time = 0.0
        self._stuck_from = (x, y)
        # zombie update (30 Nov 2026): the type and its numbers (settings.ZOMBIE_TYPES); "normal" = the old behaviour
        self.kind = "normal"
        self.speed_factor, self.sight_range, self.search_time, self.hearing = 1.0, settings.ENEMY_SIGHT_RANGE, \
            settings.ENEMY_SEARCH_TIME, 1.0
        self.stationary = False
        self.scream_cooldown = 0.0
        self.screaming = 0.0  # seconds left of the current scream (front end: sound, marker pulse)

    def set_kind(self, kind: str) -> None:
        """Normal, fast, strong or screamer. The patrol route stays the same."""
        stats = settings.ZOMBIE_TYPES[kind]
        self.kind = kind
        self.speed_factor = stats["speed"]
        self.sight_range = stats["sight"]
        self.search_time = stats["search"]
        self.hearing = stats["hearing"]
        self.stationary = bool(stats["stationary"])

    # ----- helpers --------------------------------------------------------------------------------------
    @property
    def tile(self) -> Tile:
        return GridWorld.tile_of(self.x, self.y)

    def _go(self, state: EnemyState, sim: FieldSimulation, why: str) -> None:
        if state is not self.state:
            self.transitions.append((round(sim.time, 3), self.state.name, state.name, why))
            self.state = state
            self._state_time = 0.0
        self._attack_time = 0.0 if state is not EnemyState.ATTACK else self._attack_time

    def sees(self, sim: FieldSimulation) -> bool:
        """Can this enemy see the player now? Range, field of view, then line of sight (cheap checks first)."""
        px, py = sim.player.x, sim.player.y
        dx, dy = px - self.x, py - self.y
        distance = math.hypot(dx, dy)
        if getattr(sim, "player_hidden", False):  # holding breath: no sight, no close sense
            return False
        # Phase 1 upgrade (sound first): an infected mainly HEARS you. It notices you by sight only very close
        # (ENEMY_DETECT_SIGHT); once it is chasing you it keeps you in view a little further (ENEMY_CHASE_SIGHT).
        cap = settings.ENEMY_CHASE_SIGHT if self.state in (EnemyState.CHASE, EnemyState.ATTACK) \
            else settings.ENEMY_DETECT_SIGHT
        reach = min(self.sight_range, cap) * (0.5 if sim.player.mode == "sneak" else 1.0)
        if distance > reach:
            return False
        if distance > settings.ENEMY_CLOSE_SENSE:
            cos_half = math.cos(math.radians(settings.ENEMY_FOV_DEGREES / 2))
            if (self.facing[0] * dx + self.facing[1] * dy) / distance < cos_half:
                return False
        return sim.world.line_of_sight(self.tile, sim.player.tile)

    def breathes_near(self, sim: FieldSimulation) -> bool:
        """Can this infected hear the player breathing? Within ENEMY_BREATH_RANGE tiles, straight line, walls do not
        stop it. Never while the player holds their breath."""
        if getattr(sim, "player_hidden", False):
            return False
        return math.hypot(sim.player.x - self.x, sim.player.y - self.y) <= settings.ENEMY_BREATH_RANGE

    def lose_player(self, sim: FieldSimulation) -> None:
        """The player holds their breath: drop the target at once and go back to the patrol (no search, no last-known
        position: nothing points at where the player is hiding)."""
        self.path = []
        self.target = None
        self.last_known = None
        self.search_points = []
        self._unseen_time = 0.0
        self._attack_time = 0.0
        self.screaming = 0.0
        if self.state is not EnemyState.PATROL:
            self._go(EnemyState.PATROL, sim, "lost the player: holding breath")

    def lose_player_hiding(self, sim: FieldSimulation) -> None:
        """The player got into a hiding spot unseen: a hunter loses its target and searches round the last place it saw
        the player (it cannot find them while they hide), then goes back to its patrol."""
        self._attack_time = 0.0
        if self.state in (EnemyState.CHASE, EnemyState.ATTACK):
            self._begin_search(sim, "lost the player: they hid")

    def hear(self, sim: FieldSimulation, source: Tile, loudness: float) -> None:
        """A noise reached this enemy. Chasing? It follows the sound (sound first: your footsteps keep it on your
        trail even where it cannot see you). Otherwise it goes and looks."""
        if self.stationary or self.state is EnemyState.ATTACK:
            return
        if self.state is EnemyState.CHASE:
            self.last_known = source
            self._unseen_time = 0.0
            return
        self.target = source
        self.last_known = source
        self.path = []
        self._go(EnemyState.INVESTIGATE, sim, f"heard noise {loudness:.1f} at {source}")

    # ----- pathfinding (budgeted) ------------------------------------------------------------------------
    def _plan(self, sim: FieldSimulation, goal: Tile) -> bool:
        """Plan a path to `goal` with A*. On failure plan to the nearest reachable tile. False if nothing could be planned."""
        if not sim.take_path_budget():
            return bool(self.path)  # out of budget this step: keep walking the old path
        graph = GridGraph(sim.world)
        result = astar_path(graph, self.tile, goal, max_expansions=settings.ENEMY_PATH_MAX_EXPANSIONS)
        if not result.found:
            self.path_failures += 1
            closest = result.closest_node
            if closest is not None and closest != self.tile:
                result = astar_path(graph, self.tile, closest, max_expansions=settings.ENEMY_PATH_MAX_EXPANSIONS)
            if not result.found:
                self.path = []
                return False
        self.path = list(result.path[1:])
        return bool(self.path) or self.tile == goal

    def _follow(self, sim: FieldSimulation, dt: float, speed: float) -> bool:
        """Walk along the path. Returns True once the path is finished."""
        if not self.path:
            return True
        tx, ty = GridWorld.center_of(self.path[0])
        dx, dy = tx - self.x, ty - self.y
        distance = math.hypot(dx, dy)
        if distance < 0.12:
            self.path.pop(0)
            return not self.path
        self.facing = (dx / distance, dy / distance)
        stride = min(speed * dt, distance)
        self.x, self.y, _, _ = collision.move(sim.world, self.x, self.y, self.facing[0] * stride, self.facing[1] * stride,
                                              settings.ENEMY_RADIUS)
        return False

    def _check_stuck(self, dt: float, speed: float) -> bool:
        """True when the enemy has made no real progress for a while although it should be walking."""
        if speed <= 0 or not self.path:
            self._stuck_time, self._stuck_from = 0.0, (self.x, self.y)
            return False
        self._stuck_time += dt
        if self._stuck_time >= settings.ENEMY_STUCK_TIME:
            moved = math.hypot(self.x - self._stuck_from[0], self.y - self._stuck_from[1])
            self._stuck_time, self._stuck_from = 0.0, (self.x, self.y)
            return moved < 0.3 * speed * settings.ENEMY_STUCK_TIME
        return False

    # ----- the machine ------------------------------------------------------------------------------------
    def _screamer_update(self, dt: float, sim: FieldSimulation) -> None:
        """A Screamer never moves. It slowly looks around; when it detects the player (sight or breathing) it screams:
        a loud noise from where it stands that sends the infected nearby to investigate."""
        self.scream_cooldown = max(0.0, self.scream_cooldown - dt)
        self.screaming = max(0.0, self.screaming - dt)
        if getattr(sim, "player_hidden", False):
            self.screaming = 0.0
        sees = self.sees(sim)
        if sees or self.breathes_near(sim):
            px, py = sim.player.x - self.x, sim.player.y - self.y
            norm = math.hypot(px, py) or 1.0
            self.facing = (px / norm, py / norm)
            if self.scream_cooldown <= 0:
                self.scream_cooldown = settings.SCREAMER_COOLDOWN
                self.screaming = 2.0
                sim.noise.enqueue(_scream_event(self.tile))
                sim.screams.append(self.enemy_id)
                self.transitions.append((round(sim.time, 3), self.state.name, self.state.name, "screamed: player detected"))
            return
        turn = math.radians(settings.SCREAMER_TURN_DEGREES_PER_SECOND) * dt
        fx, fy = self.facing
        self.facing = (fx * math.cos(turn) - fy * math.sin(turn), fx * math.sin(turn) + fy * math.cos(turn))

    def update(self, dt: float, sim: FieldSimulation) -> None:
        self._state_time += dt
        if self.recover > 0.0:  # final update: staggering after a bite; the player can get away
            self.recover = max(0.0, self.recover - dt)
            return
        if self.stationary:
            self._screamer_update(dt, sim)
            return
        sees = self.sees(sim)
        player_tile = sim.player.tile
        if not sees and self.state not in (EnemyState.CHASE, EnemyState.ATTACK) and self.breathes_near(sim) \
                and self.target != player_tile:
            # breathing heard (through walls too): go and look where it came from
            self.target = player_tile
            self.last_known = player_tile
            self.path = []
            self._go(EnemyState.INVESTIGATE, sim, "heard breathing")
        if sees:
            self.last_known = player_tile
            self._unseen_time = 0.0
        else:
            self._unseen_time += dt
        distance = math.hypot(sim.player.x - self.x, sim.player.y - self.y)

        # --- transitions out of every state ---
        if sees and self.state not in (EnemyState.CHASE, EnemyState.ATTACK):
            self.path = []
            self._go(EnemyState.CHASE, sim, "saw the player")
        if self.state is EnemyState.CHASE:
            if distance <= settings.ENEMY_ATTACK_RANGE and sees:
                self._go(EnemyState.ATTACK, sim, "in reach")
            elif self._unseen_time >= settings.ENEMY_LOSE_SIGHT_TIME:
                self._begin_search(sim, "lost sight for too long")
        elif self.state is EnemyState.ATTACK:
            if distance > settings.ENEMY_ATTACK_RANGE * 1.4:
                self._go(EnemyState.CHASE, sim, "the player got away")
        elif self.state is EnemyState.INVESTIGATE and self._state_time > 10.0:
            self._begin_search(sim, "investigating took too long")

        # --- what each state does ---
        speed = settings.ENEMY_SPEEDS[self.state.name.lower()] * self.speed_factor * settings.ENEMY_SPEED_SCALE
        if self.state is EnemyState.PATROL:
            self._patrol(sim, dt, speed)
        elif self.state is EnemyState.INVESTIGATE:
            self._investigate(sim, dt, speed)
        elif self.state is EnemyState.CHASE:
            self._chase(sim, dt, speed, sees, player_tile, distance)
        elif self.state is EnemyState.ATTACK:
            self._attack(sim, dt, distance)
        elif self.state is EnemyState.SEARCH:
            self._search(sim, dt, speed)

        if self.state not in (EnemyState.ATTACK,) and self._check_stuck(dt, speed):
            self.path = []
            if self.state is EnemyState.PATROL:
                self._waypoint = self._waypoint.next if self._waypoint else None  # try the next waypoint instead
            self.transitions.append((round(sim.time, 3), self.state.name, self.state.name, "stuck: dropped the path"))

    def _patrol(self, sim: FieldSimulation, dt: float, speed: float) -> None:
        assert self._waypoint is not None
        goal = self._waypoint.value
        if self.tile == goal and not self.path:
            self._wait += dt
            if self._wait >= 1.0:  # pause at the waypoint, then move on to the next one
                self._wait = 0.0
                self._waypoint = self._waypoint.next
            return
        if not self.path and not self._plan(sim, goal):
            self._waypoint = self._waypoint.next  # this waypoint cannot be reached: try the next one
            return
        self._follow(sim, dt, speed)

    def _investigate(self, sim: FieldSimulation, dt: float, speed: float) -> None:
        if self.target is None:
            self._begin_search(sim, "nothing to investigate")
            return
        if not self.path and self.tile != self.target and not self._plan(sim, self.target):
            self._begin_search(sim, "cannot reach the noise")
            return
        finished = self._follow(sim, dt, speed)
        if finished or self.tile == self.target:
            self._begin_search(sim, "reached the noise: nothing here")

    def _chase(self, sim: FieldSimulation, dt: float, speed: float, sees: bool, player_tile: Tile, distance: float) -> None:
        self._replan_in -= dt
        goal = player_tile if sees else (self.last_known or player_tile)
        if sees and distance < 2.5 and sim.world.line_of_sight(self.tile, player_tile):
            px, py = sim.player.x - self.x, sim.player.y - self.y  # close and clear: go straight at the player
            norm = math.hypot(px, py) or 1.0
            self.facing = (px / norm, py / norm)
            self.x, self.y, _, _ = collision.move(sim.world, self.x, self.y, self.facing[0] * speed * dt,
                                                  self.facing[1] * speed * dt, settings.ENEMY_RADIUS)
            self.path = []
            return
        if self.target != goal or self._replan_in <= 0 or not self.path:
            self.target = goal
            self._replan_in = settings.ENEMY_REPLAN_INTERVAL
            if not self._plan(sim, goal) and not self.path:
                self._begin_search(sim, "no path to the player")
                return
        if self._follow(sim, dt, speed) and not sees and self.tile == goal:
            self._begin_search(sim, "reached the last known position")

    def _attack(self, sim: FieldSimulation, dt: float, distance: float) -> None:
        self._attack_time += dt
        if self._attack_time >= settings.ENEMY_ATTACK_TIME and distance <= settings.ENEMY_ATTACK_RANGE * 1.4:
            # final update: a bite wounds (blood lost, bleeding), it does not kill; then the infected staggers back
            self._attack_time = 0.0
            sim.bite(self.enemy_id)
            self.recover = settings.BITE_RECOVER_SECONDS

    def _begin_search(self, sim: FieldSimulation, why: str) -> None:
        """Pick a few tiles around the last known position (a BFS area, up to 4 steps away) and check them one by one."""
        centre = self.last_known or self.tile
        self.path = []
        if sim.world.walkable(*centre):
            area = sorted(bfs_distances(GridGraph(sim.world), centre, max_steps=4))  # sorted: the same result every run
            picks = sim.rng.sample(area, min(3, len(area)))
            self.search_points = [centre] + [p for p in picks if p != centre]
        else:
            self.search_points = []
        self.target = None
        self._go(EnemyState.SEARCH, sim, why)

    def _search(self, sim: FieldSimulation, dt: float, speed: float) -> None:
        if self._state_time >= self.search_time or not self.search_points and not self.path:
            self.path = []
            self._go(EnemyState.PATROL, sim, "gave up searching")
            return
        if not self.path:
            goal = self.search_points[0]
            if self.tile == goal or not self._plan(sim, goal):
                self.search_points.pop(0)
                return
        if self._follow(sim, dt, speed):
            if self.search_points:
                self.search_points.pop(0)


def _scream_event(tile: Tile):  # noqa: ANN202
    from world.simulation import NoiseEvent
    return NoiseEvent(tile, settings.SCREAMER_LOUDNESS)
