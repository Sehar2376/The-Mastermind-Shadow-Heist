"""The 3D view of FIELD MODE: textured grid walls, floor, doors, puzzle-prop terminals, the exit door, the animated
player (approved Emma model) and animated zombies. Pure presentation: positions and states come from FieldState.sim;
this module never changes the simulation (collision, enemies and interaction stay in world/ and core/).

Coordinates: tile (x, y) covers world x..x+1 and -y-1..-y (north = +Y), the same mapping the window always used.
The grid walls are exactly the level's wall tiles (preserved); they are only textured and made taller.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Callable

from panda3d.core import (TextureAttrib, AmbientLight, CardMaker, DirectionalLight, Fog, NodePath, PointLight, SamplerState, Texture,
                          TextureStage, TransparencyAttrib)

from ui.theme import load_texture

WALL_HEIGHT = 1.25
CHAR_SCALE = 0.82          # 1.8 m models -> about 1.5 tiles tall
TERMINAL_MODELS = ("password_terminal", "card_reader", "keypad_10digit", "symbol_panel", "wire_panel_4")
ZOMBIE_MODEL = "zombie_draft"
ZOMBIE_SCALE = 0.85
# Zombie update (30 Nov 2026): one supplied model per infected type, fitted by size (proportions kept), all darkened
# to a red-grey with a colour scale (textures, details and animations are not touched). zombie1_10_own_clips is left out
# until its missing Zombie.png texture is supplied.
ZOMBIE_LOOKS = {"normal": ("zombie_draft", "height", 1.53), "fast": ("zombie_crawl", "length", 1.45),
                "strong": ("crawling_zombie", "length", 1.75), "screamer": ("female_zombie_b", "height", 1.62)}
ZOMBIE_TINT = (0.60, 0.44, 0.44, 1.0)  # darker, red-grey: still readable in the dark rooms (never black)
ZOMBIE_CLIPS = {  # which clips stand in for the names the view asks for (models without walk/idle/run/attack)
    "fast": {"idle": ("crawl",), "walk": ("crawl",), "run": ("crawl_fast", "crawl"), "attack": ("crawl_fast",),
             "scream": ("crawl",)},
    "strong": {"run": ("walk",), "scream": ("idle",)},
}
ZOMBIE_CLIP_LIFT = {"crawl": 0.40, "crawl_fast": 0.64}  # zombie_crawl's crawl clips sink below its origin: lift them
FOLLOW_GAP = 0.95          # Phase 4: tiles between the lead and each companion walking behind
MODEL_TURN = {"sophia": 255.0}  # models whose mesh faces another way than the others


def _srgb_fix(node: NodePath) -> None:
    """The software renderer cannot read sRGB textures; plain RGB looks the same there. Harmless on a GPU."""
    for tex in node.findAllTextures():
        fmt = tex.getFormat()
        if fmt == Texture.F_srgb:
            tex.setFormat(Texture.F_rgb)
        elif fmt == Texture.F_srgb_alpha:
            tex.setFormat(Texture.F_rgba)


def fix_pbr_materials(node: NodePath) -> int:
    """Delivery A: make glTF PBR materials draw correctly WITHOUT a PBR shader (the game uses Panda's fixed lighting).

    glTF leaves metallicFactor at 1.0 when a metal/rough texture holds the real values. Panda then makes such a
    material fully metallic: diffuse colour BLACK and specular WHITE with shininess 0, i.e. a flat white glare over the
    whole surface: the "white clothing" on the characters' outfits (Wolf3D_Outfit_*, Sophia, Anna, ...). This keeps the
    texture and base colour exactly, takes the metal out and gives a small, soft highlight. The asset files are not
    changed. Returns how many materials needed the fix."""
    from panda3d.core import Material, MaterialAttrib
    fixed = 0
    for np_ in node.findAllMatches("**/+GeomNode"):
        gnode = np_.node()
        for i in range(gnode.getNumGeoms()):
            state = gnode.getGeomState(i)
            attrib = state.getAttrib(MaterialAttrib)
            if attrib is None or attrib.getMaterial() is None:
                continue
            old = attrib.getMaterial()
            base = old.getBaseColor() if old.hasBaseColor() else old.getDiffuse()
            metallic = old.getMetallic() if old.hasMetallic() else 0.0
            mat = Material(old.getName())
            mat.setDiffuse(base)
            mat.setAmbient(base)
            mat.setSpecular((0.06, 0.06, 0.06, 1))
            mat.setShininess(24.0)
            if old.hasEmission():
                mat.setEmission(old.getEmission())
            gnode.setGeomState(i, state.setAttrib(MaterialAttrib.make(mat)))
            fixed += 1 if metallic > 0.0 else 0
    return fixed


def _yaw_towards(dx: float, dy_world: float) -> float:
    """Panda heading (degrees) for a model facing -Y that should face the direction (dx, dy_world)."""
    return math.degrees(math.atan2(dx, -dy_world))


EVEN_SCALE = {"underground_entrance": 1.40 / 2.63, "fairy_hostel": 0.88 / 1.74}  # y factor that removes the stretch
UNTEXTURED_ROOMS = ("server_room",)


def _room_path(world: Any, a: tuple[int, int], b: tuple[int, int], rect: tuple[int, int, int, int]) -> list:
    """Shortest 4-way path from a to b inside the room rectangle (for walking lanes)."""
    from collections import deque
    x, y, w, h = rect
    prev = {a: None}
    q = deque([a])
    while q:
        cur = q.popleft()
        if cur == b:
            break
        cx, cy = cur
        for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if n not in prev and x <= n[0] < x + w and y <= n[1] < y + h and world.passable(*n):
                prev[n] = cur
                q.append(n)
    if b not in prev:
        return []
    out, cur = [], b
    while cur is not None:
        out.append(cur)
        cur = prev[cur]
    return out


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
        self.materials_fixed = fix_pbr_materials(self.model)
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
        self._raw_load = load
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
        self.documents: dict[str, tuple[float, float]] = {}
        self.room_skins: dict[str, str] = {}      # room id -> approved room model id shown there
        self.missing_assets: list[str] = []       # approved assets that could not be loaded (shown on the HUD)
        self.slide_doors: list[tuple[NodePath, float, float, float]] = []  # (panel, x, y, open amount 0..1)
        self._skin_nodes: dict[str, tuple[NodePath, NodePath]] = {}
        self.carve_report: dict[str, dict[str, int]] = {}
        self.lane_tiles: dict[str, set] = {}
        self._uppers: list[NodePath] = []
        self.textured_parts = 0
        from panda3d.core import Plane, PlaneNode, Point3, Vec3
        self._plane_node = PlaneNode("cutaway", Plane(Vec3(0, 0, -1), Point3(0, 0, 50)))
        self._cutaway = NodePath(self._plane_node)

    def load(self, asset_id: str, fallback: str) -> tuple[NodePath, bool]:
        """Load an approved asset; a missing one is never replaced silently: it is listed in missing_assets."""
        node, used = self._raw_load(asset_id, fallback)
        if not used and asset_id not in self.missing_assets:
            self.missing_assets.append(asset_id)
        return node, used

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
        self.missing_assets = []
        self.scene = self.base.render.attachNewNode("field-scene")
        self.enemies, self.terminals, self.terminal_glow, self.doors = {}, {}, {}, {}
        self.enemy_kinds, self._enemy_real = {}, set()
        self._last_pos = {}
        self.followers: list[tuple[str, AnimatedBody]] = []
        self._trail: list[tuple[float, float]] = []
        world = state.sim.world
        self._world_ref = world
        self.slide_doors = []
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
        self._place_hiding_spots(state)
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
        self._build_followers(state, lead)
        self.enemy_kinds: dict[str, str] = {}
        self._enemy_real: set[str] = set()
        for enemy in state.sim.enemies:
            kind = getattr(enemy, "kind", "normal")
            asset, measure, size = ZOMBIE_LOOKS.get(kind, ZOMBIE_LOOKS["normal"])
            znode, zused = self.load(asset, "models/box")
            scale = 0.6
            if zused:
                scale = ZOMBIE_SCALE if kind == "normal" else self._fit_scale(znode, measure, size)
            body = AnimatedBody(znode, scale, self.scene)
            if not zused:
                znode.setTextureOff(1)
                znode.setColor(0.7, 0.15, 0.15, 1)
            else:
                body.model.setColorScale(*ZOMBIE_TINT)
                # the supplied zombie textures carry soft alpha that made the infected look pale and see-through:
                # draw them opaque (details, textures and animations unchanged)
                body.model.setTransparency(TransparencyAttrib.MNone, 10)
                self._enemy_real.add(enemy.enemy_id)
            self.enemies[enemy.enemy_id] = body
            self.enemy_kinds[enemy.enemy_id] = kind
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

    @staticmethod
    def _fit_scale(node: NodePath, measure: str, size: float) -> float:
        """Uniform scale that makes a model `size` tiles tall (upright) or long (crawlers). Proportions are kept."""
        bounds = node.getTightBounds()
        if not bounds:
            return ZOMBIE_SCALE
        lo, hi = bounds
        ext = hi - lo
        native = ext.z if measure == "height" else max(ext.x, ext.y, 1e-6)
        return size / max(native, 1e-6)

    def _enemy_play(self, enemy_id: str, body: "AnimatedBody", wanted: tuple[str, ...], rate: float = 1.0) -> None:
        aliases = ZOMBIE_CLIPS.get(self.enemy_kinds.get(enemy_id, "normal"), {})
        names: list[str] = []
        for name in wanted:
            names += list(aliases.get(name, (name,)))
        clip = body.play(tuple(names), rate=rate)
        if clip is not None:
            body.model.setZ(ZOMBIE_CLIP_LIFT.get(clip.split("|")[-1].lower(), 0.0))

    # ----- Phase 4: the group walking behind the lead (visual only) --------------------------------------------
    def _build_followers(self, state: Any, lead: str) -> None:
        """Companions of this mission (M1 Emma + Ryan, M2 + Sophia, M3 + Daniel) walk behind the lead along the exact
        path the lead walked. Purely visual: they are not in the simulation, the AI, collisions or the save."""
        self.followers = []
        session = getattr(getattr(self.base, "manager", None), "session", None)
        try:
            team = [c.id for c in session.team] if session is not None else []
        except Exception:  # noqa: BLE001 - no campaign session (tests, classic levels)
            team = []
        for cid in team:
            if cid == lead or cid not in ("emma", "ryan", "sophia", "daniel"):
                continue
            node, used = self.load("player" if cid == "emma" else cid, "models/box")
            if not used:
                node.removeNode()
                continue
            body = AnimatedBody(node, CHAR_SCALE, self.scene)
            body.model.setH(MODEL_TURN.get(cid, 0.0))
            self.followers.append((cid, body))
        self._trail = self._start_trail(state, len(self.followers))
        for k, (_cid, body) in enumerate(self.followers):
            x, y = self._trail_point((k + 1) * FOLLOW_GAP)
            body.root.setPos(x, -y, 0)
            self._last_pos["follower:" + _cid] = (x, y)

    def _start_trail(self, state: Any, count: int) -> list[tuple[float, float]]:
        """A walkable line of tiles leading to the start, so the group starts lined up behind the lead."""
        world = state.sim.world
        px, py = state.sim.player.x, state.sim.player.y
        start = (int(px), int(py))
        want = int(count * FOLLOW_GAP) + 2
        prev = {start: None}
        queue = [start]
        far = start
        for tile in queue:
            far = tile
            depth, t = 0, tile
            while prev[t] is not None:
                t, depth = prev[t], depth + 1
            if depth >= want:
                break
            x, y = tile
            for nb in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nb not in prev and 0 <= nb[0] < world.width and 0 <= nb[1] < world.height and world.walkable(*nb):
                    prev[nb] = tile
                    queue.append(nb)
        path = []
        t = far
        while t is not None:
            path.append((t[0] + 0.5, t[1] + 0.5))
            t = prev[t]
        path[-1] = (px, py)
        return path  # from the far tile to the lead

    def _trail_point(self, distance: float) -> tuple[float, float]:
        trail = self._trail
        x, y = trail[-1]
        for k in range(len(trail) - 2, -1, -1):
            nx, ny = trail[k]
            step = math.hypot(nx - x, ny - y)
            if step >= distance and step > 0:
                f = distance / step
                return x + (nx - x) * f, y + (ny - y) * f
            distance -= step
            x, y = nx, ny
        return x, y

    def _update_followers(self, px: float, py: float, dt: float) -> None:
        if not getattr(self, "followers", None):
            return
        lx, ly = self._trail[-1]
        if math.hypot(px - lx, py - ly) >= 0.08:
            self._trail.append((px, py))
            if len(self._trail) > 400:
                del self._trail[:100]
        for k, (cid, body) in enumerate(self.followers):
            tx, ty = self._trail_point((k + 1) * FOLLOW_GAP)
            key = "follower:" + cid
            last = self._last_pos.get(key, (tx, ty))
            body.root.setPos(tx, -ty, 0)
            moved = math.hypot(tx - last[0], ty - last[1])
            if moved > 1e-4:
                body.face(_yaw_towards(tx - last[0], -(ty - last[1])), dt)
                speed = moved / max(dt, 1e-3)
                body.play(("run", "walk") if speed > 3.2 else ("walk",), rate=min(1.4, max(0.6, speed / 2.2)))
            else:
                body.play(("idle",))
            self._last_pos[key] = (tx, ty)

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

    ROOM_MAP_FILE = Path(__file__).resolve().parents[1] / "data" / "room_models.json"

    def _room_map(self) -> dict[str, str]:
        try:
            return json.loads(self.ROOM_MAP_FILE.read_text(encoding="utf-8")).get("rooms", {})
        except (OSError, ValueError):
            return {}

    def _room_skin(self, model_id: str, room: str, x: int, y: int) -> bool:
        """Put the approved room model on this room's floor plan (the grid stays underneath for collisions)."""
        node, used = self.load(model_id, "models/box")
        if not used:
            node.removeNode()
            return False
        _srgb_fix(node)
        for mat in node.findAllMaterials():
            if mat.hasBaseColor():
                mat.setDiffuse(mat.getBaseColor())
                mat.setAmbient(mat.getBaseColor())
            mat.setMetallic(0.0)
        holder = self.scene.attachNewNode(f"room-{room}")
        node.reparentTo(holder)
        holder.setPos(x, -y, 0.01)
        holder.setTwoSided(True)
        fix = EVEN_SCALE.get(model_id)
        if fix is not None:  # source is much narrower than 7 x 5: undo the stretch along y and centre it
            node.setScale(1.0, fix, 1.0)
            node.setY(-5.0 * (1.0 - fix) / 2.0)
        self.room_skins[room] = model_id
        self._skin_nodes[room] = (node, holder)
        return True

    def _texture_plain_parts(self, node: NodePath, texture: str = "tex_wall.png") -> None:
        """Give a model's untextured surfaces one of our existing textures (world-projected), keep textured ones."""
        from panda3d.core import TexGenAttrib, TextureStage
        tex = self._tex(texture, (0.5, 0.5, 0.5))
        if tex is None:
            return
        for gnp in node.findAllMatches("**/+GeomNode"):
            gnode = gnp.node()
            for i in range(gnode.getNumGeoms()):
                state = gnode.getGeomState(i)
                if state.hasAttrib(TextureAttrib.getClassType()) and state.getAttrib(TextureAttrib.getClassType()).getNumOnStages():
                    continue
                ts = TextureStage("plain-wall")
                new = state.addAttrib(TextureAttrib.make().addOnStage(ts, tex))
                new = new.addAttrib(TexGenAttrib.make().addStage(ts, TexGenAttrib.MWorldPosition))
                gnode.setGeomState(i, new)
                self.textured_parts += 1

    def _carve_skins(self, state: Any) -> None:
        """Open doorways in the room models and clear their walking lanes; split floor from the rest for the
        camera cutaway. Only the models change: the grid (collisions, doors, AI) is not touched."""
        from ui import room_skin
        sim = state.sim
        world = sim.world
        doors = world.find("D")
        targets = {t for t, _ in sim.level.terminals}
        if sim.level.exit is not None:
            targets.add(tuple(sim.level.exit))
        targets.add(tuple(int(v) for v in sim.level.start))
        targets |= {(int(dx), int(dy)) for dx, dy in self.documents.values()}
        rects = dict(sim.level.rooms)
        for room, (node, holder) in self._skin_nodes.items():
            x, y, w, h = rects[room]
            near = [(dx, dy) for dx, dy in doors
                    if (x <= dx < x + w and dy in (y - 1, y + h)) or (y <= dy < y + h and dx in (x - 1, x + w))]
            entries = [((dx, min(max(dy, y), y + h - 1)) if x <= dx < x + w else (min(max(dx, x), x + w - 1), dy))
                       for dx, dy in near]
            goals = [t for t in targets if x <= t[0] < x + w and y <= t[1] < y + h] + entries
            lanes: set[tuple[int, int]] = set()
            for a in entries:
                for b in goals:
                    lanes |= set(_room_path(world, a, b, (x, y, w, h)))
            self.carve_report[room] = room_skin.carve(node, holder, (x, y, w, h), near, lanes)
            self.lane_tiles[room] = lanes
            upper = room_skin.split(node, holder)
            if self.room_skins.get(room) in UNTEXTURED_ROOMS:  # grey source model: our floor and wall textures
                self._texture_plain_parts(node, "tex_floor.png")
                self._texture_plain_parts(upper, "tex_wall.png")
            upper.setClipPlane(self._cutaway)
            self._uppers.append(upper)

    def _place_hiding_spots(self, state: Any) -> None:
        """Delivery A: a tall locker at each hiding spot, its back to the wall. A spot the player has FOUND gets a faint
        green floor mark; one they are hiding in glows. Purely visual (the rules are in the simulation)."""
        from panda3d.core import CardMaker
        self.hiding_nodes = {}
        sim = state.sim
        for tile in getattr(sim, "hiding_spots", {}):
            x, y = tile
            walls = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if not sim.world.walkable(x + dx, y + dy)]
            dx, dy = walls[0] if walls else (0, -1)
            heading = _yaw_towards(-dx, dy)  # face away from the wall, into the room
            node = self._place("steel_locker", x + 0.5 + dx * 0.18, y + 0.5 + dy * 0.18, 1.45, heading)
            cm = CardMaker("hide-mark")
            cm.setFrame(-0.45, 0.45, -0.45, 0.45)
            mark = self.scene.attachNewNode(cm.generate())
            mark.setP(-90)
            mark.setPos(x + 0.5, -(y + 0.5), 0.03)
            mark.setColor(0.25, 0.95, 0.45, 0.35)
            mark.setTransparency(True)
            mark.setLightOff(1)
            mark.hide()
            self.hiding_nodes[tile] = (node, mark)

    def _update_hiding_spots(self, sim: Any) -> None:
        for tile, (node, mark) in getattr(self, "hiding_nodes", {}).items():
            if tile in sim.discovered_spots:
                mark.show()
                hidden_here = sim.in_hiding == tile
                mark.setColor(0.25, 0.95, 0.45, 0.75 if hidden_here else 0.30)
            else:
                mark.hide()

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
        busy |= set(getattr(sim, "hiding_spots", {}))  # Delivery A: the hiding lockers stand there
        self.documents = {}
        self.room_skins = {}
        self._skin_nodes, self.carve_report, self.lane_tiles, self._uppers = {}, {}, {}, []
        self.textured_parts = 0
        room_map = self._room_map()
        for room, (x, y, w, h) in sim.level.rooms:
            model_id = room_map.get(state.mission.name_of(room) or room)
            skinned = model_id is not None and self._room_skin(model_id, room, x, y)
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
            for asset, size in ([] if skinned else kit):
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
        self._cutaway.reparentTo(self.scene)
        self._carve_skins(state)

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
        """A real door tile: a sliding panel that sinks into the floor when the simulation opens the door."""
        horizontal = self._world_ref.tile_at(x - 1, y) == "#" and self._world_ref.tile_at(x + 1, y) == "#"
        self._slide_door(x, y, horizontal=horizontal)
        return self.slide_doors[-1][0]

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
            # Delivery A: inside a hiding locker the player is not drawn (the locker's floor mark glows instead)
            p.root.hide() if getattr(sim, "in_hiding", None) is not None else p.root.show()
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
        self._update_followers(px, py, dt)
        self._update_hiding_spots(state.sim)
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
            eid = enemy.enemy_id
            if moved:
                body.face(_yaw_towards(enemy.x - last[0], -(enemy.y - last[1])), dt, 360)
            elif name in ("CHASE", "ATTACK"):
                body.face(_yaw_towards(px - enemy.x, -(py - enemy.y)), dt, 360)
            elif getattr(enemy, "stationary", False):  # the Screamer slowly looks around (its facing turns)
                body.face(_yaw_towards(enemy.facing[0], -enemy.facing[1]), dt, 360)
            if name == "ATTACK":
                self._enemy_play(eid, body, ("attack",))
            elif name == "CHASE":
                self._enemy_play(eid, body, ("run", "walk"))
            elif moved:
                self._enemy_play(eid, body, ("walk",), rate=0.8)
            else:
                self._enemy_play(eid, body, ("idle", "scream"))
            if getattr(enemy, "screaming", 0.0) > 0:  # a scream: the body shakes
                body.model.setR(math.sin(globalClock.getFrameTime() * 45.0) * 7.0)  # noqa: F821
            elif eid in self._enemy_real:
                body.model.setR(0)
            if eid not in self._enemy_real:  # placeholder box only (a missing model): colour shows the state
                body.model.setColor(*((1.0, 0.2, 0.1, 1) if name in ("CHASE", "ATTACK") else (0.55, 0.15, 0.15, 1)))
            self._last_pos[enemy.enemy_id] = (enemy.x, enemy.y)
            events["enemy_states"][enemy.enemy_id] = name
        for tile, room in sim.level.terminals:
            solved = state.board.slot(room).puzzle.solved
            glow = self.terminal_glow.get(room)
            if glow is not None:
                pulse = 0.6 + 0.4 * math.sin(globalClock.getFrameTime() * (2.0 if not solved else 0.8))  # noqa: F821
                glow.setColorScale(*((0.2, 1.0, 0.35, pulse) if solved else (1.0, 0.12, 0.08, pulse)))
        world = sim.world
        for k, (holder, dx, dy, amount) in enumerate(self.slide_doors):
            want = 1.0 if world.door_open(int(dx), int(dy)) else 0.0
            amount = min(want, amount + dt * 3.5) if want > amount else max(want, amount - dt * 2.5)
            holder.setZ(-amount * (WALL_HEIGHT - 0.02))  # the panel slides down into the floor
            self.slide_doors[k] = (holder, dx, dy, amount)
        opened = list(getattr(sim, "doors_opened", []))
        if hasattr(sim, "doors_opened"):
            sim.doors_opened.clear()
        events["doors_opened"] = opened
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
        self._update_cutaway(px, py)

    CUT_AHEAD, CUT_HEIGHT, CUT_SLOPE = 0.9, 0.35, 1.1

    def _update_cutaway(self, px: float, py: float) -> None:
        """Clip what stands between the camera and the player (room models only, never the floor): a sloped plane
        just in front of the player, facing away from the camera. Works for every camera angle."""
        from panda3d.core import Plane, Point3, Vec3
        yaw = math.radians(self.cam_yaw)
        cx, cy = -math.sin(yaw), -math.cos(yaw)          # direction from the player towards the camera (world)
        p0 = Point3(px + cx * self.CUT_AHEAD, -py + cy * self.CUT_AHEAD, self.CUT_HEIGHT)
        k = self.CUT_SLOPE
        self._plane_node.setPlane(Plane(Vec3(-k * cx, -k * cy, -1.0), p0))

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
