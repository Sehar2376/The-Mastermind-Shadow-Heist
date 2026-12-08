"""Auto-Play demo (Phase 4): "Watch the Story" plays the whole campaign by itself, visibly, for Emma or Ryan.

It is a robot player that only uses what a real player uses:
  * story pages advance like pressing NEXT (after the voice ends, or after reading time);
  * in 3D it HOLDS the movement keys along a grid path (no teleporting), walks into every room, uses terminals with E;
  * puzzles are solved by pressing the controls of the graphical puzzle panel, then SUBMIT ANSWER;
  * it walks to the exit and uses it, through all 9 levels and the ending;
  * demo update (5 Dec 2026): the infected are REAL (they see, hear and chase the robot exactly as they chase a player).
    When one hunts it, the robot escapes like a player: it runs (Shift) to the nearest hiding spot it has found and
    hides (H) until the hunt is over, or holds its breath (C), or outruns the infected. Once in the story it lets an
    infected reach it, so the demo shows the wound, the bleeding and the treatment (T).
    Demo pacing (Auto-Play only, never the real game): after the robot gets away, the infected that hunted it go on
    with their rounds and ignore it for DEMO_CALM_SECONDS, so the story can move on; and an attack wounds the robot but
    never ends the level (a scripted robot must not be stuck restarting); after the level's one treatment is used, an
    attack no longer wounds it. A robot boxed in by hunters is let go. The real game has none of these rules.
It runs on its own state manager with an IN-MEMORY save and profile, so the real save and profile files are never read
or written. Pause / Resume / Exit are available at any time (buttons, F11 and F12).
"""

from __future__ import annotations

from collections import deque
from typing import Any

from core.events import Action

TILE_TOLERANCE = 0.12
DEMO_CALM_SECONDS = 25.0  # Auto-Play only: how long an infected leaves the robot alone after it got away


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

    def __init__(self, app: Any, lead: str, pace: float = 1.0, original: tuple | None = None,
                 level: str | None = None) -> None:
        self.app = app
        self.lead = lead
        self.level = level  # demo update 2: one level only ("1.1" .. "3.3"); None = the whole story, as before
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
        self.encounters = 0       # demo update: times an infected hunted the robot
        self.escapes: list[str] = []  # how each hunt ended: hid / held breath / outran
        self.wound_shown = False  # the one scripted wound + treatment has been shown
        self.treated = 0
        self._calm_until: dict[str, float] = {}  # enemy id -> game time until which it leaves the robot alone
        self._bleed_since: float | None = None
        self._wounds_logged: dict[int, int] = {}  # id(simulation) -> wounds already written to the log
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
        if self.level is not None:
            yield from self._run_one_level(self.level)
            return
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

    def _run_one_level(self, code: str):
        """Level demo: start straight at `code`, through the game's own level-test path: the story that leads into
        the level, its real briefing, the real 3D level (the same FieldState, infected, puzzles and companions as in
        the story), the story after it, then the level-done screen. It runs on Auto-Play's own throw-away session
        (test mode), so nothing is advanced, saved or marked completed, and the campaign is never touched."""
        import settings
        from core.states import DataPaths
        from core.story_states import begin_level, play_scenes
        from story.session import CampaignSession
        app = self.app
        manager = app.manager
        paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
        self.log.append(f"LEVEL DEMO {code}")
        yield from self._wait(0.5)
        session = CampaignSession.starting_at(manager.campaign, self.lead, code)
        manager.session = session
        play_scenes(manager, session.test_start_scenes(), lambda: begin_level(manager, paths))
        app.refresh()
        played = False
        for _ in range(2_000_000):
            app.refresh()
            state = self._state
            name = type(state).__name__
            if played and name in ("TestLevelDoneState", "LevelSelectState", "HeadquartersState", "MainMenuState"):
                self.log.append(f"LEVEL DEMO FINISHED {code}")
                return
            if name == "CutsceneState":
                if app._mode == "dialogue":
                    yield from self._read_line(state)
                    if self._state is state:
                        app.next_line()
                else:
                    yield from self._wait(3.0)
                    if self._state is state:
                        app.submit("")
            elif name == "MissionBriefingState" and not played:
                yield from self._wait(2.5)
                app._explore()
            elif name == "FieldState" and not played:
                yield from self._play_level(state)
                played = True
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
        # The story may have moved on while the voice played (a click on NEXT, Enter or SKIP STORYLINE): the index then
        # belongs to the scene that was shown before. Read the line safely (8 Dec 2026 crash fix).
        lines = tuple(getattr(state, "lines", ()) or ())
        index = getattr(app, "_dlg_index", 0)
        line = lines[index] if 0 <= index < len(lines) else None
        text = getattr(line, "text", "")
        yield from self._wait(0.6 if app._voice_started else 1.2 + len(text) / 18.0)

    # ----- 3D levels --------------------------------------------------------------------------------------------
    def _play_level(self, state: Any):
        app = self.app
        sim = state.sim
        code = state.level_code
        self.log.append(f"LEVEL {code}")
        self._demo_pacing(state)
        yield from self._wait(1.0)
        for _attempt in range(12):
            ok = yield from self._clear_level(state)
            if ok:
                break
            # caught by an infected: restart the level like a player (R), then try again
            self.restarts += 1
            self.restart_frames.add(len(self.positions))
            self.log.append(f"CAUGHT in {code} by {state.sim.caught_by}: restart")
            yield from self._wait(1.5)
            app.field_action(Action.FIELD_RESTART)
            self._demo_pacing(state)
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

    # ----- demo pacing (Auto-Play only) ----------------------------------------------------------------------------
    def _demo_pacing(self, state: Any) -> None:
        """Applied to THIS Auto-Play run's simulation objects only (never the real game):
        * an infected that the robot just escaped from leaves it alone for DEMO_CALM_SECONDS (it keeps its rounds);
        * an attack wounds the robot but never ends the level; bleeding out still does;
        * after the level's one treatment is used, attacks no longer wound it (it cannot bleed out in the demo)."""
        sim = state.sim
        self._calm_until = {}
        for enemy in sim.enemies:
            for name in ("sees", "breathes_near"):
                real = getattr(type(enemy), name)
                setattr(enemy, name, (lambda e, r: (lambda s: False if self._calm(e, s) else r(e, s)))(enemy, real))
            real_hear = type(enemy).hear
            enemy.hear = (lambda e, r: (lambda s, *a, **k: None if self._calm(e, s) else r(e, s, *a, **k)))(enemy, real_hear)
        real_catch = type(sim).catch_player
        sim.catch_player = lambda who, _s=sim, _r=real_catch: _r(_s, who) if who == "blood loss" else None
        real_wound = type(sim)._wound_check

        def wound_check(_s=sim, _r=real_wound) -> None:  # once the level's treatment is used, no new wounds (demo)
            if _s.treatments_left == 0 and not _s.bleeding:
                _s._attacking = {e.enemy_id for e in _s.enemies if e.state.name == "ATTACK"}
                return
            _r(_s)
        sim._wound_check = wound_check

    def _calm(self, enemy: Any, sim: Any) -> bool:
        return sim.time < self._calm_until.get(enemy.enemy_id, -1.0)

    def _calm_down(self, sim: Any, hunters: list) -> None:
        for e in hunters:
            self._calm_until[e.enemy_id] = sim.time + DEMO_CALM_SECONDS

    # ----- walking, with real infected around --------------------------------------------------------------------
    def _walk(self, state: Any, goal: tuple[int, int], stop_when=None, run: bool = False, escape: bool = True,
              limit: float = 600.0):  # noqa: ANN001
        """Hold the movement keys tile by tile toward `goal` (re-planned at every tile). False if caught.
        run: hold Shift too. escape: when an infected starts hunting the robot, get away first (see _escape)."""
        sim = state.sim
        target: tuple[int, int] | None = None
        t = 0.0
        while True:
            if sim.state.name == "CAUGHT":
                return False
            if escape and self._hunters(sim):
                ok = yield from self._escape(state)
                if not ok:
                    return False
                target = None
                continue
            self._treat_if_needed(state)
            if sim.wounds:
                self.wound_shown = True  # a wound happened (scripted or not): the demo has shown it
            if sim.wounds > self._wounds_logged.get(id(sim), 0):
                self._wounds_logged[id(sim)] = sim.wounds
                self.log.append(f"WOUNDED in {state.level_code}: bleeding, blood {int(sim.blood)}")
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
            if run:
                keys.append("lshift")
            self._keys = keys
            yield
            t += self._dt
            self.positions.append((state.level_code, sim.player.x, sim.player.y))
            if t > limit:
                return sim.state.name != "CAUGHT"

    def _idle(self, state: Any, seconds: float, until=None):  # noqa: ANN001
        """Stand still (keys released) for game seconds, or until `until()` is true."""
        sim = state.sim
        t = 0.0
        while t < seconds and sim.state.name == "RUNNING" and not (until is not None and until()):
            self._keys = []
            yield
            t += self._dt
            self.positions.append((state.level_code, sim.player.x, sim.player.y))

    def _centre(self, state: Any):
        """Walk the last few centimetres onto the middle of the current tile."""
        sim = state.sim
        tx, ty = sim.player.tile[0] + 0.5, sim.player.tile[1] + 0.5
        t = 0.0
        while t < 1.0 and sim.state.name == "RUNNING":
            px, py = sim.player.x, sim.player.y
            keys = []
            if tx - px > 0.06:
                keys.append("d")
            elif px - tx > 0.06:
                keys.append("a")
            if ty - py > 0.06:
                keys.append("s")
            elif py - ty > 0.06:
                keys.append("w")
            if not keys:
                break
            self._keys = keys + ["lcontrol"]  # sneak: small careful steps
            yield
            t += self._dt
            self.positions.append((state.level_code, sim.player.x, sim.player.y))
        self._keys = []

    @staticmethod
    def _hunters(sim: Any) -> list:
        if getattr(sim, "in_hiding", None) is not None or getattr(sim, "stealth_active", False):
            return []
        return [e for e in sim.enemies if e.state.name in ("CHASE", "ATTACK")]

    def _treat_if_needed(self, state: Any) -> None:
        """Bleeding and the treatment is left: use it (T) as soon as no infected is touching the player."""
        sim = state.sim
        if not sim.bleeding:
            self._bleed_since = None
            return
        if self._bleed_since is None:
            self._bleed_since = sim.time
        if sim.treatments_left and sim.state.name == "RUNNING" and sim.time - self._bleed_since >= 2.0 and not any(
                e.state.name == "ATTACK" for e in sim.enemies):
            self.app._field_survival_key("treat")
            if not sim.bleeding:
                self.treated += 1
                self.log.append(f"TREATED the wound in {state.level_code} (T), blood {int(sim.blood)}")

    def _escape(self, state: Any):
        """An infected is hunting the robot: get away the way a player would. False if caught.
        1. the story's one scripted wound (first hunt in a room): it lets the infected reach it, then runs and treats;
        2. a hiding spot it has FOUND is near: run there (Shift) and hide (H) until the hunt is over;
        3. else, breath ready: hold the breath (C) - every hunter loses it at once;
        4. else: outrun the hunters (Shift) toward the tile farthest from them, then try again."""
        sim = state.sim
        self.encounters += 1
        hunted_by = list(self._hunters(sim))
        who = ", ".join(f"{e.enemy_id} ({getattr(e, 'kind', 'normal')})" for e in self._hunters(sim))
        self.log.append(f"HUNTED in {state.level_code} by {who}")
        if not self.wound_shown and sim.room_at(sim.player.tile) is not None and sim.treatments_left:
            ok = yield from self._take_a_hit(state)
            if not ok:
                return False
        for _round in range(8):
            if sim.state.name == "CAUGHT":
                return False
            if not self._hunters(sim):
                return True
            spot = self._nearest_found_spot(sim)
            if spot is not None and len(spot[1]) - 1 <= 18:
                ok = yield from self._walk(state, spot[0], run=True, escape=False, limit=8.0)
                if not ok:
                    return False
                if sim.player.tile == spot[0]:
                    yield from self._centre(state)  # step onto the locker's middle: hiding never jumps the player
                    self.app._field_survival_key("hide")
                    if sim.in_hiding is not None:
                        self.escapes.append("hid")
                        self.log.append(f"HID in a locker in {state.mission.name_of(sim.hiding_spots[spot[0]])}")
                        yield from self._idle(state, 2.5)
                        yield from self._idle(state, 30.0, until=lambda: self._all_calm(sim))
                        yield from self._idle(state, 1.0)
                        self._calm_down(sim, hunted_by)
                        self.app._field_survival_key("hide")
                        self.log.append("CAME OUT of hiding")
                        return sim.state.name != "CAUGHT"
            if sim.stealth_cooldown <= 0 and not sim.stealth_active:
                self.app._hold_breath_key()
                if sim.stealth_active:
                    self.escapes.append("held breath")
                    self.log.append(f"HELD BREATH (C) in {state.level_code}")
                    self._calm_down(sim, hunted_by)
                    yield from self._idle(state, 1.5)
                    return True
            before = sim.player.tile
            ok = yield from self._flee(state)
            if not ok:
                return False
            if sim.player.tile == before:
                yield from self._idle(state, 0.3)  # boxed in this moment: never loop without letting a frame pass
            if not self._hunters(sim):
                self.escapes.append("outran")
                self.log.append(f"OUTRAN the infected in {state.level_code}")
                self._calm_down(sim, hunted_by)
                return True
        # demo pacing: a robot that could not shake the hunters off (boxed in) is let go, so the story moves on
        self._calm_down(sim, hunted_by)
        for e in hunted_by:
            e.lose_player(sim)
        self.escapes.append("let go")
        self.log.append(f"DEMO PACING in {state.level_code}: the hunters were let go")
        return sim.state.name != "CAUGHT"

    def _take_a_hit(self, state: Any):
        """The story's one scripted wound: stand still until the infected reaches the robot (the wound starts the
        bleeding), then run at once (an attack needs 0.5 s of contact to catch). The treatment follows (T)."""
        sim = state.sim
        before = sim.wounds
        yield from self._idle(state, 8.0, until=lambda: sim.wounds > before or not self._hunters(sim))
        if sim.wounds > before:
            self.wound_shown = True
            self._wounds_logged[id(sim)] = sim.wounds
            self.log.append(f"WOUNDED in {state.level_code}: bleeding, blood {int(sim.blood)}")
            ok = yield from self._flee(state, seconds=1.6)
            if not ok:
                return False
            self._treat_if_needed(state)
        return sim.state.name != "CAUGHT"

    def _flee(self, state: Any, seconds: float = 3.5):
        """Run (Shift) to the reachable tile, within 10 steps, that is farthest from every hunter."""
        sim = state.sim
        hunters = self._hunters(sim) or [e for e in sim.enemies if e.state.name in ("CHASE", "ATTACK")]
        if not hunters:
            return True
        here = sim.player.tile
        best, best_score = here, -1.0
        for tile, steps in self._reachable(sim.world, here, 10).items():
            score = min(((tile[0] + 0.5 - e.x) ** 2 + (tile[1] + 0.5 - e.y) ** 2) ** 0.5 for e in hunters) - 0.05 * steps
            if score > best_score:
                best, best_score = tile, score
        return (yield from self._walk(state, best, run=True, escape=False, limit=seconds))

    @staticmethod
    def _reachable(world: Any, start: tuple[int, int], max_steps: int) -> dict:
        seen = {start: 0}
        queue = deque([start])
        while queue:
            cur = queue.popleft()
            if seen[cur] >= max_steps:
                continue
            x, y = cur
            for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nxt not in seen and world.walkable(*nxt):
                    seen[nxt] = seen[cur] + 1
                    queue.append(nxt)
        return seen

    @staticmethod
    def _nearest_found_spot(sim: Any):
        """(spot, BFS walking path) to the nearest hiding spot already found, like the Survival Assistant, or None."""
        best = None
        for spot in getattr(sim, "discovered_spots", []):
            path = grid_path(sim.world, sim.player.tile, spot)
            if path and (best is None or len(path) < len(best[1])):
                best = (spot, path)
        return best

    @staticmethod
    def _all_calm(sim: Any) -> bool:
        """No infected is hunting, investigating or searching close by: safe to come out."""
        px, py = sim.player.x, sim.player.y
        for e in sim.enemies:
            near = ((e.x - px) ** 2 + (e.y - py) ** 2) ** 0.5 < 6.0
            if e.state.name in ("CHASE", "ATTACK") or (near and e.state.name in ("SEARCH", "INVESTIGATE")):
                return False
            if near and not getattr(e, "stationary", False) and sim.world.line_of_sight(e.tile, sim.player.tile):
                return False
        return True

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
