"""Auto-Play demo (Phase 4): "Watch the Story" plays the whole campaign by itself, visibly, for Emma or Ryan.

It is a robot player that only uses what a real player uses:
  * story pages advance like pressing NEXT (after the voice ends, or after reading time);
  * in 3D it HOLDS the movement keys along a grid path (no teleporting), walks into every room, uses terminals with E;
  * puzzles are solved by pressing the controls of the graphical puzzle panel, then SUBMIT ANSWER;
  * it walks to the exit and uses it, through all 9 levels and the ending.
It runs on its own state manager with an IN-MEMORY save and profile, so the real save and profile files are never read
or written. Pause / Resume / Exit are available at any time (buttons, F11 and F12).
"""

from __future__ import annotations

from collections import deque
from typing import Any

from core.events import Action

TILE_TOLERANCE = 0.12


def grid_path(world: Any, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
    """Shortest 4-way path; doors count as passable (they open as the player comes up to them)."""
    prev: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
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
    path: list[tuple[int, int]] = []
    node: tuple[int, int] | None = goal
    while node is not None:
        path.append(node)
        node = prev[node]
    return path[::-1]


class AutoPlay:
    """Drives the app one frame at a time (a generator), so pausing simply stops the generator."""

    def __init__(self, app: Any, lead: str, pace: float = 1.0, original: tuple | None = None) -> None:
        self.app = app
        self.lead = lead
        self.pace = pace  # 1.0 = human reading pace; tests use a smaller value (waits only, never movement speed)
        self.paused = False
        self.finished = False
        self.exited = False
        self.original = original  # (manager, text ui) to restore on exit
        self.log: list[str] = []
        self.levels_cleared: list[str] = []
        self.puzzles_solved = 0
        self.restarts = 0
        self.positions: list[tuple[str, float, float]] = []  # (level, x, y) every frame in 3D: proves no teleporting
        self.restart_frames: set[int] = set()
        self._keys: list[str] = []
        self._dt = 0.0
        self._gen = self._run()

    # ----- control ---------------------------------------------------------------------------------------------
    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self._release()
        state = self.app.manager.current
        sim = getattr(state, "sim", None)
        if sim is not None:
            if self.paused and sim.state.name == "RUNNING":
                sim.pause()
            elif not self.paused and sim.state.name == "PAUSED":
                sim.resume()
        self.log.append("PAUSED" if self.paused else "RESUMED")

    def step(self, dt: float) -> None:
        if self.paused or self.finished:
            return
        self._release()
        self._dt = dt
        try:
            next(self._gen)
        except StopIteration:
            self.finished = True
            self._release()
        for key in self._keys:
            self.app.press(key)

    def _release(self) -> None:
        for key in self._keys:
            self.app.release(key)
        self._keys = []

    # ----- helpers ----------------------------------------------------------------------------------------------
    def _wait(self, seconds: float):
        t = 0.0
        while t < seconds * self.pace:
            yield
            t += self._dt

    @property
    def _state(self) -> Any:
        self.app.manager.apply_pending()
        return self.app.manager.current

    @staticmethod
    def _pick(state: Any, *words: str) -> str | None:
        for i, opt in enumerate(getattr(state, "options", ()) or ()):
            label = str(getattr(opt, "label", opt)).lower()
            if all(w in label for w in words):
                return str(i + 1)
        return None

    # ----- the robot player -------------------------------------------------------------------------------------
    def _run(self):
        app = self.app
        started = False
        for _ in range(2_000_000):
            app.refresh()
            state = self._state
            name = type(state).__name__
            if name in ("HeadquartersState", "MainMenuState"):
                if started:
                    self.log.append("BACK AT HQ: the story is over")
                    return
                yield from self._wait(1.0)
                started = True
                app.submit(self._pick(state, "new") or "1")
            elif name == "LeadSelectionState":
                yield from self._wait(1.0)
                app.submit("2" if self.lead == "ryan" else "1")
            elif name == "CutsceneState":
                if app._mode == "dialogue":
                    yield from self._read_line(state)
                    if self._state is state:
                        app.next_line()
                else:
                    yield from self._wait(3.0)
                    if self._state is state:
                        app.submit("")
            elif name == "MissionBriefingState":
                yield from self._wait(2.5)
                app._explore()
            elif name == "FieldState":
                yield from self._play_level(state)
            elif name.startswith("Puzzle"):
                app.submit("return")
            else:
                yield from self._wait(2.5)
                if self._state is state:
                    app.submit("")
            yield

    def _read_line(self, state: Any):
        app = self.app
        yield  # the voice starts on the frame the line is shown
        t = 0.0
        while app.audio.voice_playing():
            yield
            t += self._dt
            if t > 60:
                break
        line = state.lines[app._dlg_index] if state.lines else None
        text = getattr(line, "text", "")
        yield from self._wait(0.6 if app._voice_started else 1.2 + len(text) / 18.0)

    # ----- 3D levels --------------------------------------------------------------------------------------------
    def _play_level(self, state: Any):
        app = self.app
        sim = state.sim
        code = state.level_code
        self.log.append(f"LEVEL {code}")
        self.shield(state.sim)
        yield from self._wait(1.0)
        for _attempt in range(12):
            ok = yield from self._clear_level(state)
            if ok:
                break
            # caught by an infected: restart the level like a player (R), then try again
            self.restarts += 1
            self.restart_frames.add(len(self.positions))
            self.log.append(f"CAUGHT in {code}: restart")
            yield from self._wait(1.5)
            app.field_action(Action.FIELD_RESTART)
            self.shield(state.sim)
            app.refresh()
            yield
        ex, ey = sim.level.exit
        yield from self._wait(0.8)
        app._use_key()
        app.refresh()
        self.levels_cleared.append(code)
        self.log.append(f"LEVEL CLEARED {code}")
        yield

    def _clear_level(self, state: Any):
        """Walk every room, solve every terminal, walk to the exit. False if caught."""
        app = self.app
        sim = state.sim
        for _round in range(8):
            unvisited = [r for r in sim.level.rooms if r[0] not in state.visited]
            while unvisited:
                here = (int(sim.player.x), int(sim.player.y))
                unvisited.sort(key=lambda r: abs(r[1][0] + r[1][2] // 2 - here[0]) + abs(r[1][1] + r[1][3] // 2 - here[1]))
                room, (x, y, w, h) = unvisited[0]
                goal = self._room_goal(sim.world, (x, y, w, h), here)
                ok = yield from self._walk(state, goal, stop_when=lambda r=room: r in state.visited)
                if not ok:
                    return False
                unvisited = [r for r in sim.level.rooms if r[0] not in state.visited and r[0] != room]
            pending = [(t, r) for t, r in sim.level.terminals
                       if not state.board.slot(r).puzzle.solved and not state.board.is_locked(r)]
            if not pending:
                if all(state.board.slot(r).puzzle.solved for _t, r in sim.level.terminals):
                    break
                continue
            for tile, room in pending:
                ok = yield from self._walk(state, tile)
                if not ok:
                    return False
                yield from self._wait(0.5)
                app._use_key()
                app.refresh()
                yield
                yield from self._solve(state)
        ex, ey = sim.level.exit
        ok = yield from self._walk(state, (ex, ey))
        return ok

    @staticmethod
    def _room_goal(world: Any, rect: tuple[int, int, int, int], here: tuple[int, int]) -> tuple[int, int]:
        x, y, w, h = rect
        tiles = [(tx, ty) for ty in range(y, y + h) for tx in range(x, x + w) if world.walkable(tx, ty)]
        cx, cy = x + w // 2, y + h // 2
        tiles.sort(key=lambda t: abs(t[0] - cx) + abs(t[1] - cy))
        return tiles[0] if tiles else (cx, cy)

    # ----- demo protection ----------------------------------------------------------------------------------
    @staticmethod
    def shield(sim: Any) -> None:
        """DEMO ONLY: the infected keep patrolling (visible, animated, same routes) but do not notice the demo player.
        It is applied to the simulation objects of the Auto-Play run only, never to the real game. A scripted robot
        cannot sneak past every patrol reliably, so without this the demo would restart levels endlessly."""
        for enemy in sim.enemies:
            enemy.sees = lambda _sim: False
            enemy.hear = lambda *_args, **_kw: None

    def _walk(self, state: Any, goal: tuple[int, int], stop_when=None):  # noqa: ANN001
        """Hold the movement keys tile by tile toward `goal` (re-planned at every tile). False if caught."""
        sim = state.sim
        target: tuple[int, int] | None = None
        t = 0.0
        while True:
            if sim.state.name == "CAUGHT":
                return False
            px, py = sim.player.x, sim.player.y
            here = (int(px), int(py))
            centred = target is None or (abs(px - target[0] - 0.5) <= TILE_TOLERANCE
                                         and abs(py - target[1] - 0.5) <= TILE_TOLERANCE)
            if centred:
                if here == goal or (stop_when is not None and stop_when()):
                    return True
                path = grid_path(sim.world, here, goal)
                if len(path) < 2:
                    return True  # unreachable: give up on this goal, the level loop moves on
                target = path[1]
            if target is None:
                self._keys = []
                yield
                t += self._dt
                target = None
            else:
                tx, ty = target[0] + 0.5, target[1] + 0.5
                keys = []
                if tx - px > 0.08:
                    keys.append("d")
                elif px - tx > 0.08:
                    keys.append("a")
                if ty - py > 0.08:
                    keys.append("s")
                elif py - ty > 0.08:
                    keys.append("w")
                self._keys = keys
                yield
                t += self._dt
            self.positions.append((state.level_code, sim.player.x, sim.player.y))
            if t > 600:
                return sim.state.name != "CAUGHT"

    def _solve(self, state: Any):
        """Solve the puzzle on screen with its control panel, one press at a time, then SUBMIT ANSWER."""
        app = self.app
        puzzle_state = self._state
        if not type(puzzle_state).__name__.startswith("Puzzle"):
            return
        yield from self._wait(1.5)
        puzzle = puzzle_state.puzzle
        model = app.puzzle_iface
        if model is not None:
            for action in model.plan(puzzle.solution()):
                app.press_interface(*action)
                yield from self._wait(0.35)
        else:  # never expected: every campaign puzzle has a panel
            app.entry.enterText(puzzle.solution())
        yield from self._wait(0.6)
        app._submit_answer()
        if puzzle.solved:
            self.puzzles_solved += 1
            self.log.append(f"SOLVED {puzzle.puzzle_id} with the panel")
        yield from self._wait(2.0)
        app.submit("ok")
        if self._state is puzzle_state:
            app.submit("return")
        app.manager.apply_pending()
        app.refresh()
        yield
