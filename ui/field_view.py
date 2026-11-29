"""The 3D view of FIELD MODE: textured grid walls, floor, doors, puzzle-prop terminals, the exit door, the animated
player (approved Emma model) and animated zombies. Pure presentation: positions and states come from FieldState.sim;
this module never changes the simulation (collision, enemies and interaction stay in world/ and core/).

Coordinates: tile (x, y) covers world x..x+1 and -y-1..-y (north = +Y), the same mapping the window always used.
The grid walls are exactly the level's wall tiles (preserved); they are only textured and made taller.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable

from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, NodePath, PointLight, SamplerState, Texture,
                          TextureStage, TransparencyAttrib)

from ui.theme import load_texture

WALL_HEIGHT = 1.25
CHAR_SCALE = 0.82          # 1.8 m models -> about 1.5 tiles tall
TERMINAL_MODELS = ("password_terminal", "card_reader", "keypad_10digit", "symbol_panel", "wire_panel_4")
ZOMBIE_MODEL = "zombie_draft"
ZOMBIE_SCALE = 0.85


def _srgb_fix(node: NodePath) -> None:
    """The software renderer cannot read sRGB textures; plain RGB looks the same there. Harmless on a GPU."""
    for tex in node.findAllTextures():
        fmt = tex.getFormat()
        if fmt == Texture.F_srgb:
            tex.setFormat(Texture.F_rgb)
        elif fmt == Texture.F_srgb_alpha:
            tex.setFormat(Texture.F_rgba)


def _yaw_towards(dx: float, dy_world: float) -> float:
    """Panda heading (degrees) for a model facing -Y that should face the direction (dx, dy_world)."""
    return math.degrees(math.atan2(dx, -dy_world))


class AnimatedBody:
    """A model that may carry glTF clips. Wraps Actor; falls back to a static node when there are no clips."""

    def __init__(self, node: NodePath, scale: float, parent: NodePath) -> None:
        from direct.actor.Actor import Actor
        self.root = parent.attachNewNode("body")
        self.actor = None
        self.clips: tuple[str, ...] = ()
        try:
            actor = Actor(node)
            self.clips = tuple(actor.getAnimNames())
        except Exception:  # noqa: BLE001 - not a character: keep it static
            actor = None
        if actor is not None and self.clips:
            self.actor = actor
            actor.reparentTo(self.root)
        else:
            node.reparentTo(self.root)
        self.model = self.actor if self.actor is not None else node
        self.model.setScale(scale)
        _srgb_fix(self.model)
        self.current: str | None = None
        self.heading = 0.0

    def pick(self, *names: str) -> str | None:
        for name in names:
            for clip in self.clips:
                if clip.split("|")[-1].lower() == name:
                    return clip
        return None

    def play(self, wanted: tuple[str, ...], rate: float = 1.0, loop: bool = True) -> str | None:
        """Loop the first clip of `wanted` that exists (no restart if it is already playing)."""
        clip = self.pick(*wanted)
        if self.actor is None or clip is None:
            return None
        if clip != self.current:
            self.actor.loop(clip) if loop else self.actor.play(clip)
            self.current = clip
        self.actor.setPlayRate(rate, clip)
        return clip

    def face(self, heading: float, dt: float, speed: float = 540.0) -> None:
        diff = (heading - self.heading + 180.0) % 360.0 - 180.0
        step = max(-speed * dt, min(speed * dt, diff))
        self.heading += step
        self.root.setH(self.heading)


class FieldView:
    """Builds and updates the 3D scene for one FieldState."""

    def __init__(self, base: Any, load: Callable[[str, str], tuple[NodePath, bool]],
                 manifest: dict[str, Any] | None = None) -> None:
        self.base = base
        self.manifest = manifest or {}
        self.load = load
        self.scene: NodePath = base.render.attachNewNode("field-scene")
        self.player: AnimatedBody | None = None
        self.player_is_model = False
        self.enemies: dict[str, AnimatedBody] = {}
        self.terminals: dict[str, NodePath] = {}
        self.terminal_glow: dict[str, NodePath] = {}
        self.doors: dict[tuple[int, int], NodePath] = {}
        self.exit: NodePath | None = None
        self.exit_light: NodePath | None = None
        self.cam_yaw, self.cam_dist, self.cam_pitch = 0.0, 8.5, 63.0
        self._cam_pos: Any = None
        self._last_pos: dict[str, tuple[float, float]] = {}
        self.lamp: NodePath | None = None
        self.documents: dict[str, tuple[float, float]] = {}   # room -> (x, y) of its notes folder (grid units)
        self.slide_doors: list[tuple[NodePath, float, float, float]] = []  # (panel, x, y, open amount 0..1)

    # ----- build -------------------------------------------------------------------------------------------
    def _tex(self, name: str, fallback_colour: tuple[float, float, float]) -> Any:
        tex = load_texture(self.base.loader, name)
        if tex is not None:
            tex.setWrapU(SamplerState.WM_repeat)
            tex.setWrapV(SamplerState.WM_repeat)
            tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        return tex

    def build(self, state: Any) -> None:
        self.scene.removeNode()
        self.scene = self.base.render.attachNewNode("field-scene")
        self.enemies, self.terminals, self.terminal_glow, self.doors = {}, {}, {}, {}
        self._last_pos = {}
        world = state.sim.world
        self._lights()
        # floor
        cm = CardMaker("floor")
        cm.setFrame(0, world.width, -world.height, 0)
        cm.setUvRange((0, 0), (world.width / 2, world.height / 2))
        floor = self.scene.attachNewNode(cm.generate())
        floor.setP(-90)
        tex = self._tex("tex_floor.png", (0.2, 0.2, 0.2))
        if tex is not None:
            floor.setTexture(tex)
        else:
            floor.setColor(0.22, 0.22, 0.25, 1)
        # grid walls: exactly the level's wall tiles, textured and taller
        walls = self.scene.attachNewNode("walls")
        wall_tex = self._tex("tex_wall.png", (0.4, 0.4, 0.4))
        for y in range(world.height):
            for x in range(world.width):
                ch = world.tile_at(x, y)
                if ch in "# " and self._near_floor(world, x, y):
                    box = self.base.loader.loadModel("models/box")
                    box.reparentTo(walls)
                    box.setScale(1, 1, WALL_HEIGHT)
                    box.setPos(x, -y - 1, 0)
                    if wall_tex is not None:
                        box.setTexture(wall_tex, 1)
                        box.setTexScale(TextureStage.getDefault(), 1, WALL_HEIGHT / 2)
                    else:
                        box.setTextureOff(1)
                        box.setColor(0.35, 0.34, 0.36, 1)
                elif ch == "D":
                    self.doors[(x, y)] = self._door(x, y)
        walls.flattenStrong()
        # puzzle terminals: the approved puzzle-prop for that puzzle (Puzzle Props list), else a generic terminal
        for k, (tile, room) in enumerate(state.sim.level.terminals):
            node, used = self.load(self._prop_for_puzzle(state, room, k), "models/box")
            holder = self.scene.attachNewNode(f"terminal-{room}")
            node.reparentTo(holder)
            if used:
                _srgb_fix(node)
                lo, hi = node.getTightBounds()
                size = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z, 0.01)
                node.setScale(min(1.2 / size, 1.6))
            else:
                node.setScale(0.6, 0.6, 0.7)
                node.setTextureOff(1)
                node.setColor(0.2, 0.7, 0.9, 1)
            holder.setPos(tile[0] + 0.5, -tile[1] - 0.5, 0)
            self.terminals[room] = holder
            self.terminal_glow[room] = self._glow(holder, 1.4, (1.0, 0.15, 0.1, 0.8))
        # exit: the approved door model on a hazard pad
        if state.sim.level.exit is not None:
            ex, ey = state.sim.level.exit
            pad = CardMaker("exit-pad")
            pad.setFrame(0, 1, -1, 0)
            pad_np = self.scene.attachNewNode(pad.generate())
            pad_np.setP(-90)
            pad_np.setPos(ex, -ey, 0.01)
            hz = self._tex("tex_hazard.png", (0.8, 0.1, 0.1))
            if hz is not None:
                pad_np.setTexture(hz)
            node, used = self.load("door", "models/box")
            node.reparentTo(self.scene)
            if used:
                _srgb_fix(node)
                lo, hi = node.getTightBounds()
                node.setScale(1.0 / max(hi.x - lo.x, 0.01))
            else:
                node.setScale(1, 0.2, 1.6)
                node.setTextureOff(1)
                node.setColor(0.9, 0.8, 0.2, 1)
            node.setPos(ex + 0.5, -ey - 0.5, 0)
            self.exit = node
            plight = PointLight("exit-light")
            plight.setColor((1.2, 0.1, 0.05, 1))
            plight.setAttenuation((1, 0, 0.6))
            self.exit_light = self.scene.attachNewNode(plight)
            self.exit_light.setPos(ex + 0.5, -ey - 0.5, 1.6)
            self.scene.setLight(self.exit_light)
        self._dress_rooms(state)
        # the player: approved Emma model (slot "player"), smiley placeholder only if the file is missing
        session = getattr(getattr(self.base, "manager", None), "session", None)
        lead = getattr(getattr(session, "lead", None), "id", "emma")
        node, used = self.load("ryan" if lead == "ryan" else "player", "models/smiley")  # Ryan route plays as Ryan
        self.player_is_model = used
        if used:
            self.player = AnimatedBody(node, CHAR_SCALE, self.scene)
        else:
            self.player = AnimatedBody(node, 0.4, self.scene)
            node.setTextureOff(1)
            node.setColor(0.95, 0.9, 0.3, 1)
        for enemy in state.sim.enemies:
            znode, zused = self.load(ZOMBIE_MODEL, "models/box")
            body = AnimatedBody(znode, ZOMBIE_SCALE if zused else 0.6, self.scene)
            if not zused:
                znode.setTextureOff(1)
                znode.setColor(0.7, 0.15, 0.15, 1)
            self.enemies[enemy.enemy_id] = body
        # a lamp that follows the player (flashlight feel) + fog
        lamp = PointLight("player-lamp")
        lamp.setColor((1.1, 1.0, 0.9, 1))
        lamp.setAttenuation((0.6, 0.0, 0.08))
        self.lamp = self.scene.attachNewNode(lamp)
        self.scene.setLight(self.lamp)
        fog = Fog("field-fog")
        fog.setColor(0.04, 0.0, 0.0)
        fog.setExpDensity(0.045)
        self.scene.setFog(fog)
        self._cam_pos = None

    # ----- room dressing: furniture, lamps, notes folders, sliding doors (generated grid rooms only) -----------
    def _prop_for_puzzle(self, state: Any, room: str, k: int) -> str:
        slot = state.board.slot(room)
        pid = getattr(getattr(slot, "puzzle", None), "puzzle_id", "") if slot is not None else ""
        if pid:
            for entry in self.manifest.get("assets", []):
                role = str(entry.get("role", ""))
                if "props/puzzles/" in str(entry.get("file", "")) and pid in [r.strip().split(" ")[0] for r in role.split(",")]:
                    return entry["id"]
        return TERMINAL_MODELS[k % len(TERMINAL_MODELS)]

    def _place(self, asset: str, x: float, y: float, size: float, heading: float = 0.0) -> NodePath | None:
        node, used = self.load(asset, "models/box")
        if not used:
            node.removeNode()
            return None
        _srgb_fix(node)
        for mat in node.findAllMaterials():  # no PBR shader here: metallic surfaces would draw black, so drop metal
            if mat.hasBaseColor():
                mat.setDiffuse(mat.getBaseColor())
                mat.setAmbient(mat.getBaseColor())
            mat.setMetallic(0.0)
        holder = self.scene.attachNewNode(f"prop-{asset}")
        node.reparentTo(holder)
        lo, hi = node.getTightBounds()
        node.setScale(size / max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z, 0.01))
        lo, hi = node.getTightBounds(holder)
        node.setPos(-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)
        holder.setPos(x, -y, 0)
        holder.setH(heading)
        return holder

    def _dress_rooms(self, state: Any) -> None:
        """Furniture by room kind, a ceiling lamp per room, a notes folder (E to read) and sliding doors.
        Deterministic: the same level always looks the same. Props stand only on floor tiles away from the
        corridor lines and the terminal, so nothing blocks a path (props never change the simulation)."""
        sim = state.sim
        world = sim.world
        busy = {t for t, _ in sim.level.terminals}
        if sim.level.exit is not None:
            busy.add(sim.level.exit)
        busy.add(tuple(int(v) for v in getattr(sim.level, "start", (0, 0))))
        self.documents, self.slide_doors = {}, []
        for room, (x, y, w, h) in sim.level.rooms:
            name = (state.mission.name_of(room) or room).lower()
            cx, cy = x + w // 2, y + h // 2
            rng = random.Random(f"{state.level_code}:{room}")
            if any(k in name for k in ("lab", "clinic", "medical", "cell", "experiment", "chem")):
                kit = [("microscope", 0.7), ("glass_test_tube", 0.5), ("sci_fi_operating_table", 1.6)]
            elif any(k in name for k in ("archive", "record", "library", "office", "study", "file", "desk")):
                kit = [("small_bookshelf", 1.3), ("old_rustic_stand", 1.0), ("loose_books", 0.6)]
            elif any(k in name for k in ("security", "guard", "control", "server", "monitor", "comms", "barrack")):
                kit = [("sci_fi_monitor", 0.9), ("sci_fi_keycard_holder", 0.6), ("steel_locker", 1.3)]
            elif any(k in name for k in ("vault", "storage", "store", "warehouse")):
                kit = [("safe", 0.9), ("steel_locker", 1.3), ("old_rustic_stand", 1.0)]
            else:
                kit = [("old_rustic_stand", 1.0), ("sci_fi_monitor", 0.8), ("small_bookshelf", 1.2)]
            # free spots: along the top and bottom walls, not on the centre lines (corridors run through the centre)
            spots = [(i, j) for j in (y, y + h - 1) for i in range(x, x + w)
                     if abs(i - cx) > 1 and (i, j) not in busy and world.tile_at(i, j) == "."]
            rng.shuffle(spots)
            if spots:  # the notes folder first, on a small stand so it is easy to see
                dx, dy = spots.pop()
                self.documents[room] = (dx + 0.5, dy + 0.5)
                self._place("document_folder", dx + 0.5, dy + 0.5, 0.45, rng.uniform(0, 360))
                self._glow(self.scene.attachNewNode("doc-glow"), 0.9, (1.0, 0.8, 0.3, 0.6)).getParent().setPos(dx + 0.5, -dy - 0.5, 0)
            for asset, size in kit:
                if not spots:
                    break
                fx, fy = spots.pop()
                self._place(asset, fx + 0.5, fy + 0.5, size, 0 if fy == y else 180)
            lamp = PointLight(f"lamp-{room}")
            warm = (0.75, 0.62, 0.5, 1) if "lab" not in name else (0.5, 0.65, 0.75, 1)
            lamp.setColor(warm)
            lamp.setAttenuation((1, 0, 0.12))
            lnp = self.scene.attachNewNode(lamp)
            lnp.setPos(cx + 0.5, -cy - 0.5, WALL_HEIGHT + 0.6)
            self.scene.setLight(lnp)
            # doorways: corridor tiles just outside the room edge get a sliding door panel (visual only)
            for i in range(x, x + w):
                for j in (y - 1, y + h):
                    if world.tile_at(i, j) == ".":
                        self._slide_door(i, j, horizontal=True)
            for j in range(y, y + h):
                for i in (x - 1, x + w):
                    if world.tile_at(i, j) == ".":
                        self._slide_door(i, j, horizontal=False)

    def _slide_door(self, x: int, y: int, horizontal: bool) -> None:
        panel = self.base.loader.loadModel("models/box")
        holder = self.scene.attachNewNode("slide-door")
        panel.reparentTo(holder)
        tex = self._tex("tex_wall.png", (0.4, 0.4, 0.4))
        if tex is not None:
            panel.setTexture(tex, 1)
        panel.setColorScale(0.75, 0.55, 0.55, 1)
        if horizontal:
            panel.setScale(1, 0.12, WALL_HEIGHT)
            panel.setPos(-0.5, -0.06, 0)
        else:
            panel.setScale(0.12, 1, WALL_HEIGHT)
            panel.setPos(-0.06, -0.5, 0)
        holder.setPos(x + 0.5, -y - 0.5, 0)
        self.slide_doors.append((holder, x + 0.5, y + 0.5, 0.0))

    def document_near(self, state: Any, reach: float = 1.3) -> str | None:
        """The room whose notes folder the player stands next to, or None."""
        px, py = state.sim.player.x, state.sim.player.y
        best = None
        for room, (dx, dy) in self.documents.items():
            d = math.hypot(dx - px, dy - py)
            if d <= reach and (best is None or d < best[0]):
                best = (d, room)
        return None if best is None else best[1]

    @staticmethod
    def _near_floor(world: Any, x: int, y: int) -> bool:
        """Wall tiles that touch walkable space (solid rock far from any room is not drawn; it is never seen)."""
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if world.in_bounds(x + dx, y + dy) and world.tile_at(x + dx, y + dy) not in "# ":
                    return True
        return False

    def _door(self, x: int, y: int) -> NodePath:
        node, used = self.load("metal_door_scan", "models/box")
        node.reparentTo(self.scene)
        if used:
            _srgb_fix(node)
            lo, hi = node.getTightBounds()
            node.setScale(1.0 / max(hi.x - lo.x, 0.01), 1.0 / max(hi.x - lo.x, 0.01), WALL_HEIGHT / max(hi.z - lo.z, 0.01))
            node.setPos(x + 0.5, -y - 0.5, 0)
        else:
            node.setScale(1, 1, WALL_HEIGHT)
            node.setPos(x, -y - 1, 0)
            node.setTextureOff(1)
            node.setColor(0.5, 0.1, 0.1, 1)
        return node

    def _glow(self, parent: NodePath, size: float, colour: tuple[float, float, float, float]) -> NodePath:
        cm = CardMaker("glow")
        cm.setFrame(-size / 2, size / 2, -size / 2, size / 2)
        card = parent.attachNewNode(cm.generate())
        card.setP(-90)
        card.setZ(0.02)
        tex = load_texture(self.base.loader, "glow_red.png")
        if tex is not None:
            card.setTexture(tex)
        card.setTransparency(TransparencyAttrib.MAlpha)
        card.setLightOff(1)
        card.setColorScale(*colour)
        card.setDepthWrite(False)
        return card

    def _lights(self) -> None:
        amb = AmbientLight("amb")
        amb.setColor((0.55, 0.47, 0.47, 1))
        sun = DirectionalLight("key")
        sun.setColor((0.55, 0.50, 0.50, 1))
        sun_np = self.scene.attachNewNode(sun)
        sun_np.setHpr(-30, -60, 0)
        self.scene.setLight(self.scene.attachNewNode(amb))
        self.scene.setLight(sun_np)

    # ----- per frame -----------------------------------------------------------------------------------------
    def update(self, state: Any, dt: float, moving: bool, mode: str) -> dict[str, Any]:
        """Move and animate everything. Returns events for sound: footsteps, enemy state changes."""
        sim = state.sim
        events: dict[str, Any] = {"enemy_states": {}}
        px, py = sim.player.x, sim.player.y
        p = self.player
        if p is not None:
            p.root.setPos(px, -py, 0 if self.player_is_model else 0.35)
            last = self._last_pos.get("player")
            if last is not None and (abs(px - last[0]) + abs(py - last[1])) > 1e-4:
                p.face(_yaw_towards(px - last[0], -(py - last[1])), dt)
                speed = math.hypot(px - last[0], py - last[1]) / max(dt, 1e-3)
                if mode == "run":
                    p.play(("run", "walk"), rate=1.0)
                elif mode == "sneak":
                    p.play(("walk",), rate=0.55)
                else:
                    p.play(("walk",), rate=min(1.4, max(0.7, speed / 2.2)))
                events["player_speed"] = speed
            else:
                p.play(("idle",))
                events["player_speed"] = 0.0
            self._last_pos["player"] = (px, py)
        if self.lamp is not None:
            self.lamp.setPos(px, -py, 1.6)
        for enemy in sim.enemies:
            body = self.enemies.get(enemy.enemy_id)
            if body is None:
                continue
            body.root.setPos(enemy.x, -enemy.y, 0)
            last = self._last_pos.get(enemy.enemy_id)
            moved = last is not None and (abs(enemy.x - last[0]) + abs(enemy.y - last[1])) > 1e-4
            name = enemy.state.name
            if moved:
                body.face(_yaw_towards(enemy.x - last[0], -(enemy.y - last[1])), dt, 360)
            elif name in ("CHASE", "ATTACK"):
                body.face(_yaw_towards(px - enemy.x, -(py - enemy.y)), dt, 360)
            if name == "ATTACK":
                body.play(("attack",))
            elif name == "CHASE":
                body.play(("run", "walk"))
            elif moved:
                body.play(("walk",), rate=0.8)
            else:
                body.play(("idle", "scream"))
            if body.actor is None:
                body.model.setColor(*((1.0, 0.2, 0.1, 1) if name in ("CHASE", "ATTACK") else (0.55, 0.15, 0.15, 1)))
            self._last_pos[enemy.enemy_id] = (enemy.x, enemy.y)
            events["enemy_states"][enemy.enemy_id] = name
        for tile, room in sim.level.terminals:
            solved = state.board.slot(room).puzzle.solved
            glow = self.terminal_glow.get(room)
            if glow is not None:
                pulse = 0.6 + 0.4 * math.sin(globalClock.getFrameTime() * (2.0 if not solved else 0.8))  # noqa: F821
                glow.setColorScale(*((0.2, 1.0, 0.35, pulse) if solved else (1.0, 0.12, 0.08, pulse)))
        opened = []
        for k, (holder, dx, dy, amount) in enumerate(self.slide_doors):
            want = 1.0 if math.hypot(dx - px, dy - py) < 2.2 or any(math.hypot(dx - e.x, dy - e.y) < 1.6 for e in sim.enemies) else 0.0
            if want > amount and amount == 0.0:
                opened.append((dx, dy))
            amount = min(want, amount + dt * 3.0) if want > amount else max(want, amount - dt * 1.5)
            holder.setZ(-amount * (WALL_HEIGHT - 0.02))  # the panel slides down into the floor
            self.slide_doors[k] = (holder, dx, dy, amount)
        events["doors_opened"] = opened
        for (x, y), door in self.doors.items():
            if not sim.world.solid(x, y):
                door.hide()
        if self.exit_light is not None:
            self.exit_light.node().setColor((0.1, 1.2, 0.3, 1) if state.can_exit else (1.2, 0.1, 0.05, 1))
        self._camera(px, py, dt)
        return events

    def rotate_camera(self, degrees: float) -> None:
        self.cam_yaw = (self.cam_yaw + degrees) % 360.0

    def zoom(self, factor: float) -> None:
        self.cam_dist = max(3.5, min(16.0, self.cam_dist * factor))

    def _camera(self, px: float, py: float, dt: float) -> None:
        yaw, pitch = math.radians(self.cam_yaw), math.radians(self.cam_pitch)
        back = self.cam_dist * math.cos(pitch)
        want = (px - math.sin(yaw) * back, -py - math.cos(yaw) * back, self.cam_dist * math.sin(pitch) + 0.8)
        if self._cam_pos is None:
            self._cam_pos = want
        k = 1.0  # follow exactly (tests and the grid feel both want no lag)
        self._cam_pos = tuple(c + (w - c) * k for c, w in zip(self._cam_pos, want))
        self.base.camera.setPos(*self._cam_pos)
        self.base.camera.lookAt(px, -py, 0.7)

    def screen_to_grid(self, dx: float, dy: float) -> tuple[float, float]:
        """Turn a key direction (screen: up = away from the camera) into a grid direction for the simulation."""
        if dx == 0 and dy == 0:
            return dx, dy
        yaw = math.radians(self.cam_yaw)
        c, s = math.cos(yaw), math.sin(yaw)
        # grid y grows southward (world -Y); camera forward on the grid is (sin yaw, -cos yaw)
        gx = dx * c - dy * s
        gy = dx * s + dy * c
        return gx, gy

    def destroy(self) -> None:
        self.scene.removeNode()
