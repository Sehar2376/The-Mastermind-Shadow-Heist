"""The 3D view of FIELD MODE: a modelled level (walls, ceilings, corridors, pipes, lights, doors: ui/architecture.py),
the approved room models, puzzle-prop terminals, the exit door, the animated player (approved Emma / Ryan models),
companions and animated zombies, seen through a third-person over-the-shoulder camera (or the classic overhead view). Pure presentation: positions and states come from FieldState.sim;
this module never changes the simulation (collision, enemies and interaction stay in world/ and core/).

Coordinates: tile (x, y) covers world x..x+1 and -y-1..-y (north = +Y), the same mapping the window always used.
Delivery B: the grid stays the only source of collisions; the meshes are built around it. Characters are drawn at
real-world proportion to the rooms (a tile is about 1.6 m; a person about 1.75 m).
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Callable

from panda3d.core import (TextureAttrib, AmbientLight, CardMaker, DirectionalLight, Fog, NodePath, PointLight, SamplerState, Texture,
                          TransparencyAttrib)

from ai.pathfinding import walk_path
from ui.theme import load_texture

from ui import architecture, theme
from ui.render_pipeline import Pipeline

WORLD_SCALE = 0.77         # Delivery B: characters at real proportion to the rooms (1.45 -> about 1.12 tall)
CHAR_SCALE = 0.82 * WORLD_SCALE  # 1.8 m models -> about 1.1 tiles tall (a tile is about 1.6 m)
TERMINAL_MODELS = ("password_terminal", "card_reader", "keypad_10digit", "symbol_panel", "wire_panel_4")
ZOMBIE_SCALE = 0.85 * WORLD_SCALE
# Zombie update (30 Nov 2026): one supplied model per infected type, fitted by size (proportions kept), all darkened
# to a red-grey with a colour scale (textures, details and animations are not touched). zombie1_10_own_clips is left out
# until its missing Zombie.png texture is supplied.
ZOMBIE_LOOKS = {"normal": ("zombie_draft", "height", 1.53 * WORLD_SCALE),
                "fast": ("zombie_crawl", "length", 1.45 * WORLD_SCALE),
                "strong": ("crawling_zombie", "length", 1.75 * WORLD_SCALE),
                "screamer": ("female_zombie_b", "height", 1.62 * WORLD_SCALE)}
ZOMBIE_TINT = (0.60, 0.44, 0.44, 1.0)  # darker, red-grey: still readable in the dark rooms (never black)
ZOMBIE_CLIPS = {  # which clips stand in for the names the view asks for (models without walk/idle/run/attack)
    "fast": {"idle": ("crawl",), "walk": ("crawl",), "run": ("crawl_fast", "crawl"), "attack": ("crawl_fast",),
             "scream": ("crawl",)},
    "strong": {"run": ("walk",), "scream": ("idle",)},
}
ZOMBIE_CLIP_LIFT = {"crawl": 0.40 * WORLD_SCALE, "crawl_fast": 0.64 * WORLD_SCALE}  # zombie_crawl's crawl clips sink below its origin: lift them
FOLLOW_GAP = 0.80          # Phase 4: tiles between the lead and each companion walking behind
# Demo update (5 Dec 2026): bodies never pass through each other ON SCREEN. Visual only: the simulation (positions,
# collisions, AI, catching) is exactly as before.
BODY_GAP = 0.62            # a zombie is never DRAWN closer than this to the player or a companion (tiles)
DODGE_GAP = 0.95           # a companion steps aside when a zombie comes this close
MODEL_TURN = {"sophia": 255.0}  # models whose mesh faces another way than the others
# Delivery B: the camera
THIRD_PERSON, OVERHEAD, FIRST_PERSON = "third", "overhead", "first"
CAMERA_CYCLE = (THIRD_PERSON, OVERHEAD, FIRST_PERSON)   # V: third person -> eagle eye (overhead) -> first person
CAMERA_NAMES = {THIRD_PERSON: "THIRD PERSON", OVERHEAD: "EAGLE EYE (overhead)", FIRST_PERSON: "FIRST PERSON"}
# Eagle eye (overhead): elevated survival-horror view. Distance from the player in tiles (min keeps a whole room in
# view, so it can never zoom into the character), fixed look-down angle, and how fast the smooth follow catches up.
EAGLE_DIST, EAGLE_MIN, EAGLE_MAX = 8.8, 6.5, 14.0  # 20 Dec 2026: a room and its exits in view, the player still large
EAGLE_PITCH, EAGLE_PITCH_MIN, EAGLE_PITCH_MAX = 54.0, 45.0, 72.0
EAGLE_WALL_CUT = 1.05  # eagle eye: every wall and tall room part is cut at this height (a fixed doll's-house cut)
EAGLE_FOLLOW, EAGLE_SNAP = 7.0, 3.0
TP_MIN, TP_MAX = 1.5, 4.5  # third-person distance; the mouse wheel goes past either end into first person / eagle eye
BRIGHTNESS_LEVELS = 5      # Settings -> BRIGHTNESS (0 darkest .. 4 brightest)
_FOG_THIRD = (0.13, 0.09, 0.065, 0.045, 0.03)
_AMB_SHADED = (0.07, 0.12, 0.18, 0.26, 0.36)
_AMB_FIXED = (0.30, 0.42, 0.55, 0.68, 0.82)
_EXPOSURE = (-0.4, 0.15, 0.55, 0.95, 1.35)
SHOULDER = 0.16            # a small offset to the right (final 3D update: mostly centred behind the player)
PIVOT_Z = 1.02             # the point the camera orbits (just above the player's shoulder)
CAM_TOP = 1.60             # highest camera point in third person (ceiling 1.78, beams from 1.68, pipes from 1.60)
CAM_MARGIN = 0.28          # the camera keeps this far from a wall
TP_BODY_GAP = 0.85         # third person: the camera keeps at least this far from the player's centre
ACTIVE_LIGHTS = 5          # nearest ceiling lights switched on at a time (plus flashlight, fill and exit)


# Final update (11 Dec 2026): True while the shader pipeline (simplepbr) runs. It decodes sRGB colour textures itself;
# turning them into plain RGB there made every model look pale, washed out and almost white (furniture, rooms).
SHADED_PIPELINE = False


def _srgb_fix(node: NodePath) -> None:
    """The software renderer cannot read sRGB textures; plain RGB looks the same there. With the shader pipeline
    the textures stay sRGB (correct colours and contrast). Either way: mipmaps + anisotropic filtering, so furniture
    and room textures stay sharp at a distance and at a slant (no blur, no shimmer)."""
    for tex in node.findAllTextures():
        tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        tex.setMagfilter(SamplerState.FT_linear)
        tex.setAnisotropicDegree(8)
        if SHADED_PIPELINE:
            continue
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
UNTEXTURED_ROOMS = ("server_room", "room_2")  # Phase 2: room_2's grey parts showed plain white
# Phase 2: room_2 (Main Corridor, Keypad Hall ...) drew one layer as speckled noise: that layer is meant to be
# alpha-blended (its material's alpha), so it is drawn as a transparent layer, slightly in front of the part under it.
DEPTH_OFFSET_PARTS: dict[str, tuple[str, ...]] = {}
# 16 Dec 2026: that room_2 layer ("Material2.001", 46,000 vertices over the whole room) is a plain white 32x32 texture
# with no alpha of its own (a JPEG): drawn blended it laid a pale white veil over the entire room, so the office
# furniture (cubicles, desks, files, monitors, posters) could not be seen and the room looked blurred. It is hidden.
VEIL_PARTS = {"room_2": ("Material2.001",)}
ROOM_TINT = {"room_2": (0.62, 0.56, 0.54, 1.0)}  # Phase 2: room_2 read washed out, almost white: a darker, warmer tone
# 13 Dec 2026: the white lab and operating-room models (and room_2 under the shader pipeline) still read almost
# white: a darker, grimy tone. Only the colour scale on screen; the model files are not changed.
ROOM_TINT.update({"room_2": (0.80, 0.74, 0.72, 1.0),  # 16 Dec 2026: lighter again (the veil, not the textures, was pale)
                  "lab_scene": (0.52, 0.47, 0.46, 1.0),
                  "hospital_operating_room": (0.50, 0.47, 0.46, 1.0)})


def _load_clip_speeds() -> dict[str, dict[str, float]]:
    """16 Dec 2026: how fast each walk / run / crawl clip carries its body over the floor (tiles per second at the size
    the game draws the model), measured by tools/measure_clip_speeds.py. Empty if the file is missing."""
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "data" / "clip_speeds.json").read_text())
    except (OSError, ValueError):
        return {}


CLIP_SPEEDS = _load_clip_speeds()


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
        fix_pbr_materials(self.model)
        self.current: str | None = None
        self.heading = 0.0
        self.speeds: dict[str, float] = {}  # clip -> its own ground speed (CLIP_SPEEDS); empty: the old fixed rates
        self.smooth_speed = 0.0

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

    def move(self, speed: float) -> str | None:
        """16 Dec 2026: no sliding feet. The moving clip whose own ground speed is closest to the body's speed, played
        at  speed / clip speed  (so a planted foot stays put). Slight preference for the clip already playing, so it
        does not flicker between walk and run. None when this model has no measured clips."""
        self.smooth_speed = speed if self.smooth_speed <= 0 else self.smooth_speed * 0.6 + speed * 0.4
        best = None
        for name, clip_speed in self.speeds.items():
            clip = self.pick(name)
            if clip_speed <= 0 or clip is None:
                continue
            err = abs(math.log(max(self.smooth_speed, 1e-3) / clip_speed)) * (0.9 if clip == self.current else 1.0)
            if best is None or err < best[0]:
                best = (err, name, clip_speed)
        if best is None:
            return None
        return self.play((best[1],), rate=max(0.5, min(2.2, self.smooth_speed / best[2])))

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
        self.cam_yaw, self.cam_dist, self.cam_pitch = 0.0, EAGLE_DIST, EAGLE_PITCH  # eagle-eye (overhead) view
        self._eagle_focus: tuple[float, float] | None = None  # smoothed point the eagle-eye camera follows
        self.camera_mode = THIRD_PERSON
        self.tp_dist, self.tp_pitch = 3.0, 28.0  # final 3D update: elevated, behind and above the player
        self.brightness = 2  # third person: distance behind, look-down angle (mouse / keys)
        self.pipeline: Pipeline | None = None
        self.flashlight: NodePath | None = None
        self.flashlight_on = False  # off at the start (F): its beam is a bright disc on near walls
        self.arch: Any = None
        self.light_pool: list[tuple[NodePath, tuple[float, float, float]]] = []
        self.active_lights: list[NodePath] = []
        self.fixtures: list[tuple[NodePath, float, tuple[float, float, float]]] = []
        self.apparitions: Any = None
        self.scare_effects = True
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
    def _tex(self, name: str) -> Any:
        tex = load_texture(self.base.loader, name)
        if tex is not None:
            tex.setWrapU(SamplerState.WM_repeat)
            tex.setWrapV(SamplerState.WM_repeat)
            tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            if SHADED_PIPELINE:  # 13 Dec 2026: our wall/floor images are sRGB; read as linear they looked washed out
                if tex.getFormat() in (Texture.F_rgb, Texture.F_rgb8):
                    tex.setFormat(Texture.F_srgb)
                elif tex.getFormat() in (Texture.F_rgba, Texture.F_rgba8):
                    tex.setFormat(Texture.F_srgb_alpha)
        return tex

    def build(self, state: Any) -> None:
        self._release_level()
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
        self._room_rects = {name: rect for name, rect in state.sim.level.rooms}
        self._model_blocked = False
        if hasattr(self, "_room_tops"):
            del self._room_tops  # measured again for this level's room models
        self.slide_doors = []
        self._lights()
        # floor
        cm = CardMaker("floor")
        cm.setFrame(0, world.width, -world.height, 0)
        cm.setUvRange((0, 0), (world.width / 2, world.height / 2))
        floor = self.scene.attachNewNode(cm.generate())
        floor.setP(-90)
        tex = self._tex("tex_floor.png")
        if tex is not None:
            floor.setTexture(tex)
        else:
            floor.setColor(0.22, 0.22, 0.25, 1)
        # Delivery B: the modelled level around the grid (walls, ceiling, corridors, pipes, lights, doors)
        self.arch = architecture.build(world, tuple(state.sim.level.rooms), self._tex("tex_wall.png"),
                                       self._tex("tex_floor.png"), state.level_code)
        self.arch.root.reparentTo(self.scene)
        self.arch.root.setClipPlane(self._cutaway)  # overhead view only (third person turns the clip off)
        for (x, y), door in self.arch.doors.items():
            self.slide_doors.append((door["holder"], x + 0.5, y + 0.5, 0.0))
            self.doors[(x, y)] = door["holder"]
            Pipeline.unlit(door["lamp"])
        for pos, colour, tag in self.arch.lights:
            self._add_pool_light(pos, colour, tag)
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
            hz = self._tex("tex_hazard.png")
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
        self._emergency_beacons(state)
        # the player: approved Emma model (slot "player"), smiley placeholder only if the file is missing
        session = getattr(getattr(self.base, "manager", None), "session", None)
        lead = getattr(getattr(session, "lead", None), "id", "emma")
        node, used = self.load("ryan" if lead == "ryan" else "player", "models/smiley")  # Ryan route plays as Ryan
        self.player_is_model = used
        if used:
            self.player = AnimatedBody(node, CHAR_SCALE, self.scene)
            self.player.speeds = CLIP_SPEEDS.get("ryan" if lead == "ryan" else "emma", {})
        else:
            self.player = AnimatedBody(node, 0.4, self.scene)
            node.setTextureOff(1)
            node.setColor(0.95, 0.9, 0.3, 1)
        # 19 Dec 2026: from the eagle eye the player is small: a soft light ring on the floor shows where they are
        self.player_marker = self._glow(self.player.root, 1.3, (0.55, 0.95, 1.0, 0.9))
        self.player_marker.setTexture(_white_glow(), 1)  # white-blue, never mistaken for an infected's red ring
        self.player_marker.show() if self.camera_mode == OVERHEAD else self.player_marker.hide()
        self._build_followers(state, lead)
        self.enemy_kinds: dict[str, str] = {}
        self.threat_rings: dict[str, NodePath] = {}
        self._enemy_real: set[str] = set()
        for enemy in state.sim.enemies:
            kind = getattr(enemy, "kind", "normal")
            asset, measure, size = ZOMBIE_LOOKS.get(kind, ZOMBIE_LOOKS["normal"])
            znode, zused = self.load(asset, "models/box")
            scale = 0.6
            if zused:
                scale = ZOMBIE_SCALE if kind == "normal" else self._fit_scale(znode, measure, size)
            body = AnimatedBody(znode, scale, self.scene)
            if zused:
                body.speeds = CLIP_SPEEDS.get(asset, {})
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
            # final 3D update: a red warning ring on the floor under an infected the player has been warned about
            ring = self._glow(body.root, 1.25, (1.0, 0.15, 0.08, 0.0))
            ring.hide()
            self.threat_rings[enemy.enemy_id] = ring
        # a soft fill lamp that follows the player, the flashlight (shadows with the shader pipeline) + fog
        lamp = PointLight("player-lamp")
        lamp.setColor((0.55, 0.50, 0.46, 1))
        lamp.setAttenuation((0.8, 0.0, 0.35))
        self.lamp = self.scene.attachNewNode(lamp)
        self.scene.setLight(self.lamp)
        self._build_flashlight()
        fog = Fog("field-fog")
        fog.setColor(0.03, 0.005, 0.005)
        fog.setExpDensity(0.16)
        self.scene.setFog(fog)
        self.fog = fog
        from ui.horror_fx import Apparitions, DustMotes
        self.dust = DustMotes(self.scene)
        self.apparitions = Apparitions(self.scene, world, self.arch.corridor_tiles, state.level_code)
        self._cam_pos = None
        try:
            self._measure_room_models()
        except Exception:  # noqa: BLE001 - only a camera nicety: never stop a level for it
            self._model_blocked = False
        self._apply_camera_mode()
        self.preload_scene()

    def preload_scene(self) -> None:
        """Final update (11 Dec 2026): upload every model, texture and shader of the level to the graphics card now,
        while the level is starting, instead of the first time each room comes into view. Rooms (above all the big
        Mission 2 and 3 levels) no longer appear piece by piece while the player explores. Visual only."""
        win = getattr(self.base, "win", None)
        gsg = win.getGsg() if win is not None else None
        if gsg is None:
            return
        try:
            self.scene.prepareScene(gsg)
            self._light_level = {}
            for node, _pos in self.light_pool:  # every ceiling light on for the warm-up frames: all shader variants
                self.scene.setLight(node)
            for _ in range(2):
                self.base.graphicsEngine.renderFrame()
            for node, _pos in self.light_pool:
                if node not in self.active_lights:
                    self.scene.clearLight(node)
        except Exception:  # noqa: BLE001 - a warm-up only: never stop a level for it
            pass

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

    @staticmethod
    def _enemy_move(body: "AnimatedBody", enemy: Any, last: tuple[float, float], dt: float) -> bool:
        clip = body.move(math.hypot(enemy.x - last[0], enemy.y - last[1]) / max(dt, 1e-3))
        if clip is None:
            return False
        body.model.setZ(ZOMBIE_CLIP_LIFT.get(clip.split("|")[-1].lower(), 0.0))
        return True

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
            body.speeds = CLIP_SPEEDS.get(cid, {})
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
        self.follower_points = {}  # where the companions are drawn this frame (zombies are kept apart from them)
        if not getattr(self, "followers", None):
            return
        lx, ly = self._trail[-1]
        if math.hypot(px - lx, py - ly) >= 0.08:
            self._trail.append((px, py))
            if len(self._trail) > 400:
                del self._trail[:100]
        sim = getattr(self, "_frame_sim", None)
        hiding = sim is not None and getattr(sim, "in_hiding", None) is not None
        for k, (cid, body) in enumerate(self.followers):
            tx, ty = self._trail_point((k + 1) * FOLLOW_GAP)
            key = "follower:" + cid
            tx, ty = self._dodge(key, tx, ty, sim, dt)
            if not hiding:
                self.follower_points[cid] = (tx, ty)
            last = self._last_pos.get(key, (tx, ty))
            body.root.setPos(tx, -ty, 0)
            if hiding:  # demo update: the whole team ducks out of sight while the lead hides in a locker
                body.root.hide()
            elif self.camera_mode in (THIRD_PERSON, FIRST_PERSON) and self._cam_pos is not None:  # never block the view
                near = math.hypot(tx - self._cam_pos[0], -ty - self._cam_pos[1])
                body.root.hide() if near < 0.75 else body.root.show()
            else:
                body.root.show()
            moved = math.hypot(tx - last[0], ty - last[1])
            if moved > 1e-4:
                body.face(_yaw_towards(tx - last[0], -(ty - last[1])), dt)
                speed = moved / max(dt, 1e-3)
                if body.move(speed) is None:
                    body.play(("run", "walk") if speed > 3.2 else ("walk",), rate=min(1.4, max(0.6, speed / 2.2)))
            else:
                body.play(("idle",))
            self._last_pos[key] = (tx, ty)

    def _dodge(self, key: str, tx: float, ty: float, sim: Any, dt: float) -> tuple[float, float]:
        """Demo update (visual only): a companion steps aside from a zombie that comes too close, then eases back
        onto the lead's trail. It never steps into a wall."""
        offsets = self.__dict__.setdefault("_dodge_offsets", {})
        ox, oy = offsets.get(key, (0.0, 0.0))
        want = (0.0, 0.0)
        if sim is not None:
            for enemy in sim.enemies:
                dx, dy = tx - enemy.x, ty - enemy.y
                dist = math.hypot(dx, dy)
                if dist < DODGE_GAP:
                    if dist < 1e-3:
                        dx, dy, dist = 1.0, 0.0, 1.0
                    push = DODGE_GAP - dist
                    want = (want[0] + dx / dist * push, want[1] + dy / dist * push)
        rate = min(1.0, dt * 8.0)
        ox, oy = ox + (want[0] - ox) * rate, oy + (want[1] - oy) * rate
        nx, ny = tx + ox, ty + oy
        world = getattr(sim, "world", None)
        if world is not None and not world.walkable(int(nx), int(ny)):
            ox, oy, nx, ny = 0.0, 0.0, tx, ty
        offsets[key] = (ox, oy)
        return nx, ny

    @staticmethod
    def _keep_apart(ex: float, ey: float, people: list, world: Any = None) -> tuple[float, float]:
        """Demo update (visual only): where to DRAW a zombie so it never stands inside a person on screen."""
        x0, y0 = ex, ey
        # companions first, the player LAST (the player wins when both cannot be satisfied; companions also dodge)
        for px, py in list(people[1:]) * 2 + list(people[:1]):
            dx, dy = ex - px, ey - py
            dist = math.hypot(dx, dy)
            if dist < BODY_GAP:
                if dist < 1e-3:
                    dx, dy, dist = 0.0, 1.0, 1.0
                ex, ey = px + dx / dist * BODY_GAP, py + dy / dist * BODY_GAP
        if world is not None and not world.walkable(int(ex), int(ey)):
            if not people:
                return x0, y0
            px, py = people[0]  # against a wall: the nearest free spot around the player at the same gap
            base = math.atan2(y0 - py, x0 - px)
            for turn in (0.0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8, math.pi):
                cx, cy = px + math.cos(base + turn) * BODY_GAP, py + math.sin(base + turn) * BODY_GAP
                if world.walkable(int(cx), int(cy)):
                    return cx, cy
            return x0, y0  # boxed in by walls: drawn where the simulation has it
        return ex, ey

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
        if model_id in ROOM_TINT:
            tint = ROOM_TINT[model_id]
            if SHADED_PIPELINE:  # 13 Dec 2026: the shader multiplies in linear light; same darkening as without shaders
                tint = architecture._to_linear(tint)
            holder.setColorScale(*tint)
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
        tex = self._tex(texture)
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
        props = set(targets) | set(getattr(sim, "hiding_spots", {}))
        patrols: set[tuple[int, int]] = set()
        for enemy in sim.enemies:  # each infected walks the shortest path between its waypoints
            route, node_ = [], getattr(enemy.route, "head", None)
            while node_ is not None and (not route or node_ is not enemy.route.head):
                route.append(tuple(node_.value)); node_ = node_.next
            for a, b in zip(route, route[1:] + route[:1]):
                patrols |= set(walk_path(world, a, b))
        for room, (node, holder) in self._skin_nodes.items():
            x, y, w, h = rects[room]
            lift = room_skin.floor_height(node, holder, (x, y, w, h))
            if lift > 0.12:  # 16 Dec 2026: the model's floor is raised (people looked sunk into it): lower it
                node.setZ(node.getZ() - lift)
                self.floor_drops[room] = round(lift, 2)
            near = [(dx, dy) for dx, dy in doors
                    if (x <= dx < x + w and dy in (y - 1, y + h)) or (y <= dy < y + h and dx in (x - 1, x + w))]
            entries = [((dx, min(max(dy, y), y + h - 1)) if x <= dx < x + w else (min(max(dx, x), x + w - 1), dy))
                       for dx, dy in near]
            goals = [t for t in targets if x <= t[0] < x + w and y <= t[1] < y + h] + entries
            lanes: set[tuple[int, int]] = set()
            for a in entries:
                for b in goals:
                    lanes |= set(walk_path(world, a, b, (x, y, w, h)))  # BFS kept inside the room
            # 16 Dec 2026: doorways are still cut triangle by triangle (walls); furniture is now removed as WHOLE pieces
            # wherever someone walks (lanes and the infected's patrol routes) or where the game puts its own props
            # (terminals, hiding lockers, notes folder, exit, start), so nothing is sliced, floats or stands in another
            # piece. Visual only: the grid, the AI and the puzzles are not changed.
            report = room_skin.carve(node, holder, (x, y, w, h), near, ())
            clear = lanes | props | patrols
            report["pieces_removed"] = room_skin.clear_pieces(node, holder, (x, y, w, h), clear)
            self.carve_report[room] = report
            self.lane_tiles[room] = lanes
            upper = room_skin.split(node, holder)
            if self.room_skins.get(room) in UNTEXTURED_ROOMS:  # grey source model: our floor and wall textures
                self._texture_plain_parts(node, "tex_floor.png")
                self._texture_plain_parts(upper, "tex_wall.png")
            upper.setClipPlane(self._cutaway)
            self._uppers.append(upper)
            for part in VEIL_PARTS.get(self.room_skins.get(room), ()):
                for gnp in list(node.findAllMatches("**/+GeomNode")) + list(upper.findAllMatches("**/+GeomNode")):
                    if gnp.getName().startswith(part):
                        gnp.hide()
            for part in DEPTH_OFFSET_PARTS.get(self.room_skins.get(room), ()):  # after carving: the pieces are final
                for gnp in list(node.findAllMatches("**/+GeomNode")) + list(upper.findAllMatches("**/+GeomNode")):
                    if gnp.getName().startswith(part):
                        gnp.setDepthOffset(2)
                        gnp.setTransparency(TransparencyAttrib.MAlpha)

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
        self.floor_drops: dict[str, float] = {}
        room_map = self._room_map()
        for room, (x, y, w, h) in sim.level.rooms:
            model_id = room_map.get(state.mission.name_of(room) or room)
            skinned = model_id is not None and self._room_skin(model_id, room, x, y)
            name = (state.mission.name_of(room) or room).lower()
            cx = x + w // 2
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
            if "lab" in name:  # lab rooms: cold light (the ceiling fittings of the architecture carry the light)
                self._tint_room_lights(room, (0.55, 0.70, 0.85))
        self._cutaway.reparentTo(self.scene)
        self._carve_skins(state)

    def document_near(self, state: Any, reach: float = 1.3) -> str | None:
        """The room whose notes folder the player stands next to, or None."""
        px, py = state.sim.player.x, state.sim.player.y
        best = None
        for room, (dx, dy) in self.documents.items():
            d = math.hypot(dx - px, dy - py)
            if d <= reach and (best is None or d < best[0]):
                best = (d, room)
        return None if best is None else best[1]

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
        Pipeline.unlit(card)
        card.setColorScale(*colour)
        card.setDepthWrite(False)
        return card

    def _lights(self) -> None:
        amb = AmbientLight("amb")
        shaded = self.pipeline is not None and self.pipeline.active
        amb.setColor((0.10, 0.08, 0.08, 1) if shaded else (0.42, 0.36, 0.36, 1))  # real lights carry the scene in 3D
        sun = DirectionalLight("key")
        sun.setColor((0.06, 0.05, 0.05, 1) if shaded else (0.40, 0.36, 0.36, 1))
        sun_np = self.scene.attachNewNode(sun)
        sun_np.setHpr(-30, -60, 0)
        self.amb_np = self.scene.attachNewNode(amb)
        self.scene.setLight(self.amb_np)
        self.scene.setLight(sun_np)
        self.sun_np = sun_np

    # ----- per frame -----------------------------------------------------------------------------------------
    def _emergency_beacons(self, state: Any) -> None:
        """Phase 2: a red emergency beacon high on a wall of every room: a glowing lamp that pulses slowly (each room
        a little out of step), so the rooms feel like a facility on emergency power. Picture only: no light is added,
        nothing in the game changes."""
        from panda3d.core import ColorBlendAttrib
        self._beacons = []
        tex = theme.load_texture(self.base.loader, "glow_red.png")
        for k, (room, (x, y, w, h)) in enumerate(state.sim.level.rooms):
            root = self.scene.attachNewNode(f"beacon-{room}")
            root.setPos(x + w / 2, -y - 0.12, 2.05)
            lamp = CardMaker("beacon-lamp")
            lamp.setFrame(-0.09, 0.09, -0.05, 0.05)
            body = root.attachNewNode(lamp.generate())
            body.setColor(1.0, 0.15, 0.1, 1)
            body.setLightOff(1)
            glow = CardMaker("beacon-glow")
            glow.setFrame(-0.9, 0.9, -0.6, 0.6)
            g = root.attachNewNode(glow.generate())
            if tex is not None:
                g.setTexture(tex)
            g.setY(0.02)
            g.setTransparency(TransparencyAttrib.MAlpha)
            g.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
            g.setDepthWrite(False)
            g.setLightOff(1)
            g.setBin("fixed", 2)
            root.setTwoSided(True)
            self._beacons.append((g, body, k * 0.7))

    def _pulse_beacons(self, t: float) -> None:
        for glow, body, phase in getattr(self, "_beacons", []):
            v = 0.5 + 0.5 * math.sin(t * 2.4 + phase)
            glow.setColorScale(1.0, 0.25, 0.2, 0.25 + 0.55 * v)
            body.setColorScale(0.6 + 0.4 * v, 0.6 + 0.4 * v, 0.6 + 0.4 * v, 1)

    def update(self, state: Any, dt: float, moving: bool, mode: str) -> dict[str, Any]:
        """Move and animate everything. Returns events for sound: footsteps, enemy state changes."""
        sim = state.sim
        self._pulse_beacons(sim.time)
        events: dict[str, Any] = {"enemy_states": {}}
        px, py = sim.player.x, sim.player.y
        p = self.player
        if p is not None:
            p.root.setPos(px, -py, 0 if self.player_is_model else 0.35)
            # Delivery A: inside a hiding locker the player is not drawn (the locker's floor mark glows instead)
            hidden = getattr(sim, "in_hiding", None) is not None or self.camera_mode == FIRST_PERSON
            p.root.hide() if hidden else p.root.show()
            last = self._last_pos.get("player")
            if last is not None and (abs(px - last[0]) + abs(py - last[1])) > 1e-4:
                p.face(_yaw_towards(px - last[0], -(py - last[1])), dt)
                speed = math.hypot(px - last[0], py - last[1]) / max(dt, 1e-3)
                if p.move(speed) is not None:
                    pass  # 16 Dec 2026: clip and rate from the real speed (feet do not slide)
                elif mode == "run":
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
        self._frame_sim = sim
        self._update_followers(px, py, dt)
        self._update_hiding_spots(state.sim)
        if self.lamp is not None:
            self.lamp.setPos(px, -py, 1.25)
        self._update_lights(px, py, dt)
        if getattr(self, "dust", None) is not None:
            self.dust.update(px, -py, dt)
        if self.apparitions is not None:
            self.apparitions.update(sim, dt, enabled=self.scare_effects and self.camera_mode != OVERHEAD)
        for enemy in sim.enemies:
            body = self.enemies.get(enemy.enemy_id)
            if body is None:
                continue
            people = [(px, py)] + list(getattr(self, "follower_points", {}).values())
            dx_, dy_ = self._keep_apart(enemy.x, enemy.y, people, sim.world)
            body.root.setPos(dx_, -dy_, 0)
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
            if getattr(enemy, "recover", 0.0) > 0.0:  # final update: staggering after a bite (the escape window)
                self._enemy_play(eid, body, ("idle", "walk"), rate=0.6)
            elif name == "ATTACK":
                self._enemy_play(eid, body, ("attack",))
            elif moved and body.speeds and self._enemy_move(body, enemy, last, dt):
                pass  # 16 Dec 2026: walk / run / crawl chosen and timed by the real speed (feet do not slide)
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
            amount = min(want, amount + dt * 2.6) if want > amount else max(want, amount - dt * 1.8)
            door = self.arch.doors.get((int(dx), int(dy))) if self.arch is not None else None
            if door is not None:  # the two leaves slide apart into the walls; the lamp turns green when open
                ease = amount * amount * (3 - 2 * amount)
                for leaf, sign in door["leaves"]:
                    off = sign * ease * (door["half"] + 0.02)
                    leaf.setPos(off, 0, 0) if door["along_x"] else leaf.setPos(0, off, 0)
                door["lamp"].setColor((0.2, 1.0, 0.35, 1) if want else (1.0, 0.12, 0.08, 1))
            self.slide_doors[k] = (holder, dx, dy, amount)
        opened = list(getattr(sim, "doors_opened", []))
        if hasattr(sim, "doors_opened"):
            sim.doors_opened.clear()
        events["doors_opened"] = opened
        if self.exit_light is not None:
            self.exit_light.node().setColor((0.1, 1.2, 0.3, 1) if state.can_exit else (1.2, 0.1, 0.05, 1))
        self._camera(px, py, dt)
        return events

    def set_threat_marks(self, ids: set[str]) -> None:
        """Final 3D update: pulse a red ring on the floor under each infected the player is being warned about."""
        t = globalClock.getFrameTime()  # noqa: F821
        pulse = 0.55 + 0.35 * abs(math.sin(t * 4.0))
        for eid, ring in getattr(self, "threat_rings", {}).items():
            if eid in ids:
                ring.show()
                ring.setColorScale(1.0, 0.15, 0.08, pulse)
                ring.setScale(0.9 + 0.2 * pulse)
            else:
                ring.hide()

    # ----- Delivery B: lights ------------------------------------------------------------------------------------
    def _add_pool_light(self, pos: tuple[float, float, float], colour: tuple[float, float, float], tag: str) -> None:
        """A ceiling light: its glowing panel is always drawn; its PointLight is switched on only when it is one of the
        nearest few (keeps the shader inside its light budget and the frame rate steady)."""
        light = PointLight(f"ceiling-{tag}")
        light.setColor((colour[0] * 1.6, colour[1] * 1.6, colour[2] * 1.6, 1))
        light.setAttenuation((1.0, 0.0, 0.55))
        node = self.scene.attachNewNode(light)
        node.setPos(*pos)
        self.light_pool.append((node, pos))
        panel = architecture.light_panel(self.scene, pos, colour, 0.42 if tag.startswith("corridor") else 0.7,
                                         0.10 if tag.startswith("corridor") else 0.18)
        Pipeline.unlit(panel)
        seed = (sum(ord(c) for c in tag) % 97) / 97.0
        self.fixtures.append((panel, seed, colour))
        node.setPythonTag("base_colour", light.getColor())
        node.setPythonTag("flicker_seed", seed)

    def _tint_room_lights(self, room: str, colour: tuple[float, float, float]) -> None:
        for node, _pos in self.light_pool:
            if node.getName().startswith(f"ceiling-room:{room}:"):
                node.node().setColor((colour[0] * 1.6, colour[1] * 1.6, colour[2] * 1.6, 1))
                node.setPythonTag("base_colour", node.node().getColor())

    def _update_lights(self, px: float, py: float, dt: float) -> None:
        """Switch on the nearest ceiling lights; some fittings flicker (a dying tube), a few stutter now and then."""
        t = globalClock.getFrameTime()  # noqa: F821
        wanted = sorted(self.light_pool, key=lambda item: (item[1][0] - px) ** 2 + (item[1][1] + py) ** 2)[:ACTIVE_LIGHTS]
        nodes = [n for n, _ in wanted]
        if nodes != self.active_lights:
            for node in self.active_lights:
                if node not in nodes:
                    self.scene.clearLight(node)
            for node in nodes:
                if node not in self.active_lights:
                    self.scene.setLight(node)
            self.active_lights = nodes
        # final update: a light that is switched on fades in over about half a second (it never pops on, so the
        # rooms ahead do not seem to appear one by one while the player walks)
        fade = getattr(self, "_light_level", None)
        if fade is None:
            fade = self._light_level = {}
        for node in list(fade):
            if node not in nodes:
                del fade[node]
        for node in nodes:
            seed = node.getPythonTag("flicker_seed") or 0.0
            base = node.getPythonTag("base_colour")
            fade[node] = min(1.0, fade.get(node, 0.15) + dt * 1.8)
            level = _flicker(t, seed) * fade[node]
            node.node().setColor((base[0] * level, base[1] * level, base[2] * level, 1))
        for panel, seed, colour in self.fixtures:
            level = _flicker(t, seed)
            panel.setColorScale(level, level, level, 1)

    def _build_flashlight(self) -> None:
        """The player's flashlight: a spotlight from the right shoulder along the view, casting shadows when the
        shader pipeline runs (F switches it on and off)."""
        from panda3d.core import PerspectiveLens, Spotlight
        spot = Spotlight("flashlight")
        lens = PerspectiveLens()
        lens.setFov(46)
        lens.setNearFar(0.15, 14.0)
        spot.setLens(lens)
        spot.setColor((0.75, 0.73, 0.70, 1))
        spot.setAttenuation((1.0, 0.0, 0.22))
        spot.setExponent(40.0)  # soft edge (fixed-function lighting)
        if self.pipeline is not None and self.pipeline.active:
            spot.setShadowCaster(True, 1024, 1024)
        self.flashlight = self.scene.attachNewNode(spot)
        if self.flashlight_on:
            self.scene.setLight(self.flashlight)

    def toggle_flashlight(self) -> bool:
        self.flashlight_on = not self.flashlight_on
        if self.flashlight is not None:
            self.scene.setLight(self.flashlight) if self.flashlight_on else self.scene.clearLight(self.flashlight)
        return self.flashlight_on

    # ----- the camera ---------------------------------------------------------------------------------------------
    def rotate_camera(self, degrees: float) -> None:
        self.cam_yaw = (self.cam_yaw + degrees) % 360.0

    def look(self, yaw_degrees: float, pitch_degrees: float) -> None:
        """Mouse look (third person): turn the view; the pitch stays between looking up a little and looking down."""
        self.cam_yaw = (self.cam_yaw + yaw_degrees) % 360.0
        self.tp_pitch = max(-18.0, min(48.0, self.tp_pitch + pitch_degrees))

    def zoom(self, factor: float) -> None:
        """Mouse wheel / + and -: one smooth zoom across all three views. Zoom in from third person into first person,
        zoom out of third person up into the eagle-eye overhead view (and back)."""
        if self.camera_mode == FIRST_PERSON:
            if factor > 1.0:
                self.tp_dist = TP_MIN + 0.2
                self.set_camera_mode(THIRD_PERSON)
        elif self.camera_mode == THIRD_PERSON:
            want = self.tp_dist * factor
            if want < TP_MIN:
                self.set_camera_mode(FIRST_PERSON)
            elif want > TP_MAX:
                self.cam_dist = EAGLE_DIST  # enter eagle eye at a whole-room height, never a close-up
                self.set_camera_mode(OVERHEAD)
            else:
                self.tp_dist = want
        else:
            want = self.cam_dist * factor
            if want < EAGLE_MIN and self.cam_dist <= EAGLE_MIN + 1e-6:
                self.tp_dist = TP_MAX - 0.3  # already at the closest room view: zooming in again goes back down
                self.set_camera_mode(THIRD_PERSON)
            else:
                self.cam_dist = max(EAGLE_MIN, min(EAGLE_MAX, want))

    def toggle_camera_mode(self) -> str:
        """V: third person -> eagle eye (overhead) -> first person -> third person."""
        k = CAMERA_CYCLE.index(self.camera_mode) if self.camera_mode in CAMERA_CYCLE else 0
        return self.set_camera_mode(CAMERA_CYCLE[(k + 1) % len(CAMERA_CYCLE)])

    def set_camera_mode(self, mode: str) -> str:
        self.camera_mode = mode
        self._apply_camera_mode()
        return mode

    def set_brightness(self, level: int) -> int:
        """0..4: fill light, fog thickness and exposure together (Settings -> BRIGHTNESS)."""
        self.brightness = max(0, min(BRIGHTNESS_LEVELS - 1, int(level)))
        self._apply_camera_mode()
        if self.pipeline is not None and self.pipeline.pbr is not None:
            self.pipeline.pbr.exposure = _EXPOSURE[self.brightness]
        return self.brightness

    def _apply_camera_mode(self) -> None:
        third = self.camera_mode in (THIRD_PERSON, FIRST_PERSON)  # "inside" views: ceiling on, no cut-away
        lens = self.base.camLens
        # third person: a 0.25 near plane hides the few room-model parts (beams, ramps) the camera passes close to
        lens.setNearFar(0.05 if self.camera_mode == FIRST_PERSON else 0.25 if third else 0.3, 60.0)
        lens.setFov(75 if third else 50)
        if self.player is not None:
            self.player.root.show() if self.camera_mode != FIRST_PERSON else self.player.root.hide()
        marker = getattr(self, "player_marker", None)
        if marker is not None:
            marker.show() if self.camera_mode == OVERHEAD else marker.hide()
        if self.arch is not None:
            if third:
                self.arch.root.setClipPlaneOff()
                if self.arch.ceiling is not None:
                    self.arch.ceiling.show()
            else:
                self.arch.root.setClipPlane(self._cutaway)
                if self.arch.ceiling is not None:
                    self.arch.ceiling.hide()  # the overhead camera looks through the roof
        for upper in self._uppers:
            upper.setClipPlaneOff() if third else upper.setClipPlane(self._cutaway)
        b = getattr(self, "brightness", 2)
        if getattr(self, "fog", None) is not None:
            self.fog.setExpDensity(_FOG_THIRD[b] if third else 0.012)  # eagle eye: the camera is far, keep it clear
        shaded = self.pipeline is not None and self.pipeline.active
        if getattr(self, "amb_np", None) is not None:  # the overhead view sees whole rooms: more fill light
            level = (_AMB_SHADED if shaded else _AMB_FIXED)[b] * (1.0 if third else 2.1)
            self.amb_np.node().setColor((level, level * 0.88, level * 0.86, 1))
            sun = level * (0.6 if third else 1.1)
            self.sun_np.node().setColor((sun, sun * 0.9, sun * 0.88, 1))
        self._cam_pos = None

    def _camera(self, px: float, py: float, dt: float) -> None:
        if self.camera_mode == FIRST_PERSON:
            self._camera_first(px, py)
        elif self.camera_mode == THIRD_PERSON:
            self._camera_third(px, py, dt)
        else:
            self._camera_overhead(px, py, dt)
        self._aim_flashlight(px, py)

    def _camera_first(self, px: float, py: float) -> None:
        """Through the character's eyes (the body is hidden); mouse look turns the head."""
        yaw = math.radians(self.cam_yaw)
        fx, fy = math.sin(yaw), math.cos(yaw)
        self._cam_pos = (px + fx * 0.10, -py + fy * 0.10, 1.00)
        self.base.camera.setPos(*self._cam_pos)
        self.base.camera.setHpr(-self.cam_yaw, -(self.tp_pitch - 12.0), 0)

    def _camera_overhead(self, px: float, py: float, dt: float) -> None:
        """Eagle eye: an elevated survival-horror view (fixed look-down angle, whole-room height). It follows a
        smoothed point near the player, so the room glides instead of jerking; it is far above the character, so it
        can never enter or clip the player model; walls between the camera and the player are cut away."""
        self.cam_pitch = max(EAGLE_PITCH_MIN, min(EAGLE_PITCH_MAX, self.cam_pitch))
        self.cam_dist = max(EAGLE_MIN, min(EAGLE_MAX, self.cam_dist))
        focus = self._eagle_focus
        if self._cam_pos is None or focus is None or math.hypot(px - focus[0], py - focus[1]) > EAGLE_SNAP:
            focus = (px, py)  # first frame, a new level or a teleport: snap
        else:
            k = 1.0 - math.exp(-EAGLE_FOLLOW * max(0.0, dt))
            focus = (focus[0] + (px - focus[0]) * k, focus[1] + (py - focus[1]) * k)
        self._eagle_focus = focus
        fx, fy = focus
        yaw, pitch = math.radians(self.cam_yaw), math.radians(self.cam_pitch)
        back = self.cam_dist * math.cos(pitch)
        self._cam_pos = (fx - math.sin(yaw) * back, -fy - math.cos(yaw) * back, self.cam_dist * math.sin(pitch) + 0.8)
        self.base.camera.setPos(*self._cam_pos)
        self.base.camera.lookAt(fx, -fy, 0.55)
        self._update_cutaway(px, py)

    TP_SWINGS = (0.0, 25.0, -25.0, 50.0, -50.0, 75.0, -75.0, 100.0, -100.0, 135.0, -135.0, 160.0, -160.0, 180.0)

    def _tp_free(self, px: float, py: float, swing: float, back: float, pitch: float):  # noqa: ANN202
        """Free room for the camera behind the player, turned `swing` degrees from straight behind.
        Returns (usable distance, pivot, direction). Straight behind keeps the small shoulder offset when it fits."""
        a = math.radians(self.cam_yaw + swing)
        bx, by = math.sin(a), math.cos(a)
        if swing == 0.0:
            rx, ry = by, -bx
            best = None
            for side in (SHOULDER, SHOULDER * 0.5, 0.0):   # narrow corridor: the shoulder offset shrinks first
                pivot = (px + rx * side * 0.55, -py + ry * side * 0.55, PIVOT_Z)
                if side and not self._clear((px, -py), pivot):
                    continue
                want = [pivot[0] - bx * back + rx * side * 0.45, pivot[1] - by * back + ry * side * 0.45, 0.0]
                total = max(1e-6, math.dist(pivot[:2], want[:2]))
                free = min(total, self._free_distance(pivot, want))
                d = ((want[0] - pivot[0]) / total, (want[1] - pivot[1]) / total)
                free = self._model_limit(pivot, d, free)
                if best is None or free > best[0] + 0.15:
                    best = (free, pivot, d)
                if free >= total * 0.95:
                    break
            return best
        pivot = (px, -py, PIVOT_Z)
        free = min(back, self._free_distance(pivot, [px - bx * back, -py - by * back, 0.0]))
        free = self._model_limit(pivot, (-bx, -by), free)
        return free, pivot, (-bx, -by)

    def _model_limit(self, pivot, d, free: float) -> float:  # noqa: ANN001
        """Phase 1 upgrade: shorten an arm that would end behind a room model's own wall (see _model_ray)."""
        if not self._model_blocked or free <= 0.2 or getattr(self, "_rays_off", False):
            return free
        cache = self.__dict__.setdefault("_ray_cache", {})
        key = (round(pivot[0] * 4), round(pivot[1] * 4), round(d[0] * 20), round(d[1] * 20), round(free * 4))
        if key not in cache:
            if len(cache) > 20000:
                cache.clear()
            end = (pivot[0] + d[0] * free, pivot[1] + d[1] * free, 1.45)
            hit = self._model_ray((pivot[0], pivot[1], 1.15), end)
            cache[key] = free if hit is None else max(0.0, free * hit - 0.18)
        return cache[key]

    def _camera_third(self, px: float, py: float, dt: float) -> None:
        """Behind and a little above the player, along the view direction; smooth follow.
        Camera-collision logic (a spring arm on the level grid and the room models):
          * the arm is pulled in at once when a wall or closed door would come between camera and player (it never
            goes through one), and lets out again smoothly (no sudden zoom-ins or jumps);
          * backed against a wall, the arm swings round (smoothly; past 100 degrees only in a dead-end corner) to
            wherever there is room,
            preferring straight behind, so the camera never has to sit on the player;
          * it always keeps at least TP_BODY_GAP from the player's centre where the level allows, and stays above
            head height when close; in the rare spot with no room at all the character is faded, never cut open."""
        pitch = math.radians(self.tp_pitch)
        back = self.tp_dist * math.cos(pitch)
        snap = self._cam_pos is None or dt <= 0 or getattr(self, "_tp_swing", None) is None
        # 1. which way round has room? (hysteresis: change only for a clearly better side)
        enough = min(back, TP_BODY_GAP + 0.6)              # "room enough": more than this does not matter

        def score(swing: float, usable: float) -> float:
            if usable >= min(back, TP_BODY_GAP):          # keeps clear of the body: prefer straight behind
                return min(usable, enough) - 0.012 * abs(swing)
            return usable - 2.0 - 0.001 * abs(swing)       # too close to the body: any side that is clear wins

        # grid walls first (cheap), then the room models' own walls only for the best candidates (a model can only
        # shorten an arm, so once a checked candidate beats every unchecked one, the rest need no ray)
        self._rays_off = True
        try:
            rough = {swing: score(swing, self._tp_free(px, py, swing, back, pitch)[0]) for swing in self.TP_SWINGS}
        finally:
            self._rays_off = False
        scores = dict(rough)
        checked: set = set()
        for swing in sorted(rough, key=rough.get, reverse=True):
            best_checked = max((scores[c] for c in checked), default=-99.0)
            if best_checked >= rough[swing]:
                break
            scores[swing] = score(swing, self._tp_free(px, py, swing, back, pitch)[0])
            checked.add(swing)
        for swing in rough:
            if swing not in checked:
                scores[swing] = min(rough[swing], -50.0)  # not checked against the models: never chosen
        best = max(scores, key=scores.get)
        models_were = self._model_blocked
        if scores[best] < -1.0 and models_were:
            # only furniture of a room model is in the way on every side: let the camera pass over that furniture
            # (walls and doors still stop it) rather than sit on the player
            self._model_blocked = False
            for swing in self.TP_SWINGS:
                usable = self._tp_free(px, py, swing, back, pitch)[0]
                if usable >= min(back, TP_BODY_GAP):
                    scores[swing] = min(usable, min(back, TP_BODY_GAP + 0.6)) - 0.012 * abs(swing)
            best = max(scores, key=scores.get)
        try:
            self._camera_third_place(px, py, dt, pitch, back, snap, scores, best)
        finally:
            self._model_blocked = models_were

    def _camera_third_place(self, px, py, dt, pitch, back, snap, scores, best) -> None:  # noqa: ANN001
        current = 0.0 if snap else self._tp_target
        if snap or scores[best] > scores.get(current, -9.0) + 0.12:
            self._tp_target = best
        if scores[0.0] >= scores[self._tp_target] - 0.02:   # straight behind is (nearly) as good: go back to it
            self._tp_target = 0.0
        # 2. turn the arm smoothly towards that side
        if snap:
            self._tp_swing = self._tp_target
        else:
            k = 1.0 - math.exp(-dt * 6.0)
            step = self._tp_swing + (self._tp_target - self._tp_swing) * k
            if abs(step - self._tp_target) > 0.5 and \
                    self._tp_free(px, py, step, back, pitch)[0] < min(back, TP_BODY_GAP) <= \
                    self._tp_free(px, py, self._tp_target, back, pitch)[0]:
                step = self._tp_target  # turning round would sweep through the wall into the body: cut across
            self._tp_swing = step
        swing = self._tp_swing if abs(self._tp_swing) > 0.5 else 0.0
        free, pivot, (dx, dy) = self._tp_free(px, py, swing, back, pitch)
        # 3. arm length: pulled in at once by a wall, let out smoothly
        target = back if free >= back - 1e-3 else max(min(free, TP_BODY_GAP), free - 0.25)  # stop short of a wall
        if snap:
            self._tp_len = min(back, free)
        elif target < self._tp_len:
            self._tp_len += (target - self._tp_len) * (1.0 - math.exp(-dt * 10.0))
        else:
            self._tp_len += (target - self._tp_len) * (1.0 - math.exp(-dt * 4.0))
        self._tp_len = min(self._tp_len, free)              # hard limit: never through a wall
        want = [pivot[0] + dx * self._tp_len, pivot[1] + dy * self._tp_len, 0.0]
        near = math.hypot(want[0] - px, want[1] + py)
        # 4. height: above the shoulder; the closer the camera has to be, the more it looks down over the head
        high = PIVOT_Z + self.tp_dist * math.sin(pitch) * 0.85
        low = PIVOT_Z + 0.18 + max(near, 1.1) * 0.28     # never below about head height + 0.3
        want[2] = min(high, low, self._camera_ceiling(want[0], want[1]), self._camera_ceiling(px, -py))
        if self._cam_pos is None or snap:
            self._cam_pos = tuple(want)
        else:
            k = 1.0 - math.exp(-dt * 14.0)
            pos = [c + (w - c) * k for c, w in zip(self._cam_pos, want)]
            # the smoothing must not take a short cut through a wall or through the body
            if self._free_distance(pivot, pos) + 1e-3 < math.dist(pivot[:2], pos[:2]) or \
                    math.hypot(pos[0] - px, pos[1] + py) < min(near, TP_BODY_GAP) - 1e-3:
                pos = list(want)
            self._cam_pos = tuple(pos)
        gap = math.hypot(self._cam_pos[0] - px, self._cam_pos[1] + py)
        self._fade_player(gap)
        # close to the player (a short corridor, a wall behind): widen the lens a little so the whole body, head to
        # feet, still fits, instead of a close-up of the back of the head
        fov = 75.0 + 20.0 * min(1.0, max(0.0, (1.7 - gap) / 0.85))
        cur = self.base.camLens.getFov()[0]
        fov = fov if snap else cur + (fov - cur) * (1.0 - math.exp(-dt * 6.0))
        if abs(fov - cur) > 0.05:
            self.base.camLens.setFov(fov)
        # look ahead the way the player faces; only when swung far round (a dead-end corner) turn to the player
        b = min(1.0, max(0.0, (abs(swing) - 60.0) / 60.0))
        yaw = math.radians(self.cam_yaw)
        fx, fy = math.sin(yaw) * (1.0 - b) - dx * b, math.cos(yaw) * (1.0 - b) - dy * b
        norm = math.hypot(fx, fy) or 1.0
        fx, fy = fx / norm, fy / norm
        self.base.camera.setPos(*self._cam_pos)
        # look at the floor some way AHEAD of the player: the whole character stays in view, and so does the floor in
        # front (to steer, and to see what comes); the steeper the pitch, the closer the point
        ahead = 2.0 + 1.4 * (1.0 - min(1.0, max(0.0, pitch / math.radians(28.0))))
        look_z = 0.10 + 0.5 * (1.0 - min(1.0, max(0.0, pitch / math.radians(28.0))))
        tx, ty = pivot[0] + fx * ahead, pivot[1] + fy * ahead
        self.base.camera.lookAt(tx, ty, look_z)
        # keep the feet in view too when a wall has pulled the camera in close: tilt down just enough
        cx, cy, cz = self._cam_pos
        half_v = math.radians(self.base.camLens.getFov()[1] / 2.0)
        base_angle = math.atan2(cz - look_z, max(0.05, math.hypot(tx - cx, ty - cy)))
        feet_angle = math.atan2(cz - 0.02, max(0.05, math.hypot(px - cx, -py - cy)))
        head_angle = math.atan2(cz - 1.25, max(0.05, math.hypot(px - cx, -py - cy)))
        angle = min(max(base_angle, feet_angle - half_v * 0.8), head_angle + half_v * 0.8)  # the head stays in view
        if angle > base_angle + 1e-4:
            self.base.camera.setP(-math.degrees(angle))

    def _fade_player(self, gap: float) -> None:
        """Only where the level leaves no room for the camera at all: fade the character a little instead of
        showing the camera inside the model (fully solid again as soon as there is room)."""
        body = self.player.root if self.player is not None else None
        if body is None:
            return
        alpha = 1.0 if gap >= TP_BODY_GAP else max(0.35, (gap - 0.25) / (TP_BODY_GAP - 0.25))
        if alpha >= 0.999:
            if getattr(self, "_player_faded", False):
                body.clearColorScale()
                body.clearTransparency()
                self._player_faded = False
            return
        from panda3d.core import TransparencyAttrib
        body.setTransparency(TransparencyAttrib.MAlpha)
        body.setAlphaScale(alpha)
        self._player_faded = True

    def _camera_ceiling(self, wx: float, wy: float) -> float:
        """How high the third-person camera may go at a world point: under the corridor beams, and inside a room
        model, under that model's own ceiling or roof parts (some approved rooms are lower than the corridors)."""
        if not hasattr(self, "_room_tops"):
            self._room_tops = {}
            for room, (_node, holder) in getattr(self, "_skin_nodes", {}).items():
                bounds = holder.getTightBounds()
                if bounds:
                    self._room_tops[room] = bounds[1].z
        gx, gy = int(math.floor(wx)), int(math.floor(-wy))
        for room, (x, y, w, h) in getattr(self, "_room_rects", {}).items():
            if x <= gx < x + w and y <= gy < y + h and room in self._room_tops:
                top = self._room_tops[room]
                if top < 1.45:  # a low room model (walls only, no ceiling at camera height): nothing to hit
                    return CAM_TOP
                return max(1.30, min(CAM_TOP, top - 0.18))
        return CAM_TOP

    def _clear(self, a: tuple[float, float], b: tuple[float, float, float]) -> bool:
        """True when the straight line from a to b (world X, Y) stays in walkable space with the camera margin."""
        return self._free_distance((a[0], a[1], 0.0), [b[0], b[1], 0.0]) >= math.dist(a, b[:2]) - 1e-6

    def _free_distance(self, pivot: tuple[float, float, float], want: list[float]) -> float:
        """How far the camera can move from the pivot toward `want` before a wall tile (grid ray march)."""
        world = getattr(self, "_world_ref", None)
        if world is None:
            return math.dist(pivot[:2], want[:2])
        dx, dy = want[0] - pivot[0], want[1] - pivot[1]
        total = math.hypot(dx, dy)
        if total < 1e-6:
            return 0.0
        steps = max(2, int(total / 0.04))
        for k in range(1, steps + 1):
            f = k / steps
            wx, wy = pivot[0] + dx * f, pivot[1] + dy * f
            # keep a margin: test the point a little beyond, and to the sides
            for ox, oy in ((0, 0), (CAM_MARGIN, 0), (-CAM_MARGIN, 0), (0, CAM_MARGIN), (0, -CAM_MARGIN)):
                gx, gy = int(math.floor(wx + ox)), int(math.floor(-(wy + oy)))
                if not world.in_bounds(gx, gy) or not world.walkable(gx, gy) or \
                        (world.tile_at(gx, gy) == "D" and not world.door_open(gx, gy)):  # a closed door blocks it too
                    return max(0.0, total * (k - 1) / steps)
            # final 3D update: furniture and inner walls of the approved room models (measured once per level)
            if self._model_blocked and f * total > 0.55 and \
                    self._model_hit(int(math.floor(wx * 2)), int(math.floor(-wy * 2))):
                return max(0.0, total * (k - 1) / steps)
        return total

    def _measure_room_models(self) -> None:
        """Final 3D update: get ready to find where the room models have something at camera height (shelves,
        machines, inner walls). Probed lazily, half a tile at a time, only where the camera actually goes, and
        remembered for the level (a vertical probe from 1.55 down to 0.95 against that room's model only)."""
        from panda3d.core import BitMask32, CollisionHandlerQueue, CollisionNode, CollisionSegment, CollisionTraverser
        self._model_cache: dict[tuple[int, int], bool] = {}
        self._ray_cache = {}
        self._probe_trav, self._probe_queue = CollisionTraverser("camera-probe"), CollisionHandlerQueue()
        self._probe_seg = CollisionSegment(0, 0, 1.55, 0, 0, 0.95)
        node = CollisionNode("camera-probe")
        node.addSolid(self._probe_seg)
        node.setFromCollideMask(BitMask32.bit(20))  # Panda's default "visible geometry" mask
        node.setIntoCollideMask(BitMask32.allOff())
        if getattr(self, "_probe_np", None) is not None:
            self._probe_np.removeNode()
        self._probe_np = self.base.render.attachNewNode(node)
        self._probe_trav.addCollider(self._probe_np, self._probe_queue)
        self._model_blocked = True  # probing is on for this level

    def _model_hit(self, sx: int, sy: int) -> bool:
        """Is there room-model geometry at camera height in half-tile cell (sx, sy)? (probed once, then cached)"""
        cache = self._model_cache
        if (sx, sy) in cache:
            return cache[(sx, sy)]
        hit = False
        gx, gy = sx // 2, sy // 2
        for room, (x0, y0, w, h) in getattr(self, "_room_rects", {}).items():
            if x0 <= gx < x0 + w and y0 <= gy < y0 + h and room in getattr(self, "_skin_nodes", {}):
                x, y = (sx + 0.5) / 2.0, (sy + 0.5) / 2.0
                self._probe_seg.setPointA(x, -y, 1.55)
                self._probe_seg.setPointB(x, -y, 0.95)
                self._probe_queue.clearEntries()
                self._probe_trav.traverse(self._skin_nodes[room][1])
                hit = self._probe_queue.getNumEntries() > 0
                break
        cache[(sx, sy)] = hit
        return hit

    def _model_ray(self, a: tuple[float, float, float], b: tuple[float, float, float]) -> float | None:
        """Phase 1 upgrade: where (0..1 along a -> b) the first room-model surface is, or None. Only the room models of
        the rooms the two ends are in are tested (cheap enough to do every frame)."""
        if not hasattr(self, "_probe_seg") or not getattr(self, "_skin_nodes", None):
            return None
        rooms = set()
        for wx, wy in ((a[0], a[1]), (b[0], b[1])):
            gx, gy = int(math.floor(wx)), int(math.floor(-wy))
            for room, (x0, y0, w, h) in getattr(self, "_room_rects", {}).items():
                if x0 <= gx < x0 + w and y0 <= gy < y0 + h and room in self._skin_nodes:
                    rooms.add(room)
        if not rooms:
            return None
        length = math.dist(a, b)
        if length < 1e-6:
            return None
        self._probe_seg.setPointA(*a)
        self._probe_seg.setPointB(*b)
        best = None
        for room in rooms:
            self._probe_queue.clearEntries()
            self._probe_trav.traverse(self._skin_nodes[room][1])
            for i in range(self._probe_queue.getNumEntries()):
                p = self._probe_queue.getEntry(i).getSurfacePoint(self.base.render)
                f = math.dist(a, (p.x, p.y, p.z)) / length
                best = f if best is None or f < best else best
        return best

    def _aim_flashlight(self, px: float, py: float) -> None:
        if self.flashlight is None:
            return
        if self.camera_mode in (THIRD_PERSON, FIRST_PERSON):
            cam = self.base.camera
            self.flashlight.setPos(self.base.render, cam.getPos(self.base.render))
            self.flashlight.setHpr(self.base.render, cam.getHpr(self.base.render))
        else:  # overhead: held by the player, pointing where they face
            heading = self.player.root.getH() if self.player is not None else 0.0
            self.flashlight.setPos(px, -py, 1.0)
            self.flashlight.setHpr(heading + 180.0, -18.0, 0)

    def _update_cutaway(self, px: float, py: float) -> None:
        """Doll's-house cut for the eagle eye (19 Dec 2026): every wall and tall room part is cut at the SAME height,
        everywhere, so the whole room, its doors and the corridors are always readable from above and nothing pops in
        or out as the player walks. (Before, a slanted cut followed the player: walls on the camera's side kept
        appearing and vanishing, and rooms looked as if they were being built while you walked.)"""
        from panda3d.core import Plane, Point3, Vec3
        if getattr(self, "_cut_fixed", False):
            return
        self._plane_node.setPlane(Plane(Vec3(0, 0, 1), Point3(0, 0, EAGLE_WALL_CUT)))
        self._cut_fixed = True

    def screen_to_grid(self, dx: float, dy: float) -> tuple[float, float]:  # same mapping in both camera modes
        """Turn a key direction (screen: up = away from the camera) into a grid direction for the simulation."""
        if dx == 0 and dy == 0:
            return dx, dy
        yaw = math.radians(self.cam_yaw)
        c, s = math.cos(yaw), math.sin(yaw)
        # grid y grows southward (world -Y); camera forward on the grid is (sin yaw, -cos yaw)
        gx = dx * c - dy * s
        gy = dx * s + dy * c
        return gx, gy

    def _release_level(self) -> None:
        """Demo update: let go of the previous level before a new one is built. The light pool used to keep every old
        level's lamps alive, and Actors keep their animation data until cleaned up, so memory grew with every level."""
        self.light_pool = []
        bodies = [getattr(self, "player", None)] + [b for _c, b in getattr(self, "followers", [])] + \
            list(getattr(self, "enemies", {}).values())
        for body in bodies:
            actor = getattr(body, "actor", None)
            if actor is not None:
                try:
                    actor.cleanup()
                except Exception:  # noqa: BLE001 - already gone: nothing to free
                    pass

    def destroy(self) -> None:
        self._release_level()
        self.scene.removeNode()


_WHITE_GLOW = None


def _white_glow() -> Texture:
    """A soft white ring of light (made once in code) for the player's marker."""
    global _WHITE_GLOW
    if _WHITE_GLOW is None:
        from panda3d.core import PNMImage
        size = 64
        img = PNMImage(size, size, 4)
        for y in range(size):
            for x in range(size):
                d = math.hypot(x / (size - 1) - 0.5, y / (size - 1) - 0.5) * 2
                ring = max(0.0, 1 - abs(d - 0.72) / 0.22) ** 1.5
                img.setXelA(x, y, 1, 1, 1, min(1.0, ring + max(0.0, 0.25 * (1 - d))) if d < 1 else 0.0)
        _WHITE_GLOW = Texture("player-marker")
        _WHITE_GLOW.load(img)
    return _WHITE_GLOW


def _flicker(t: float, seed: float) -> float:
    """Light level 0..1.1 over time: steady for most fittings, a dying tube for about one in five."""
    if seed < 0.2:  # a failing tube: long dark gaps and stutter
        phase = (t * (0.7 + seed)) % 4.0
        if phase < 0.35:
            return 0.15 + 0.85 * (1.0 if math.sin(t * 60.0 + seed * 40) > 0.2 else 0.0)
        return 0.95 + 0.05 * math.sin(t * 9.0 + seed * 10)
    return 0.92 + 0.06 * math.sin(t * 2.3 + seed * 20) + 0.02 * math.sin(t * 17.0 + seed * 7)
