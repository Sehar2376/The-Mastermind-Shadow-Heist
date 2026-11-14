"""The Panda3D front end: a real 3D view of FIELD MODE, plus the text screens in a console panel.

It does not hold any game rules. It reads the same state objects the text screen reads and sends the same commands:
    FieldState  -> drawn as a 3D scene (walls, floor, terminals, exit, the player and the infected); keys drive `FieldState.tick`
    any other state (menus, cutscenes, briefings, puzzles) -> its text screen is shown in a console panel with a typing box,
                   and typed lines go to the SAME TextUI.handle_command the terminal game uses.
So menus, story scenes, puzzles, hints and level select all work in the window, and the text game keeps working without it.

Assets: only what Panda3D itself ships (models/box, models/smiley, the cmtt12 monospace font) and a texture made in code.
There is no project artwork yet (see assets/ASSETS.md).

Headless use (tests, servers): `MastermindApp(..., headless=True)` uses an offscreen software buffer. A real window needs a display.
"""

from __future__ import annotations

import math

from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, NodePath, PNMImage, Texture, TextNode,
                          loadPrcFileData)

import settings
from core.events import Action
from core.field_states import FieldState
from core.state_manager import StateManager
from ui.text_ui import TextUI, render_state

_KEY_VECTORS = {"w": (0.0, -1.0), "s": (0.0, 1.0), "a": (-1.0, 0.0), "d": (1.0, 0.0),
                "arrow_up": (0.0, -1.0), "arrow_down": (0.0, 1.0), "arrow_left": (-1.0, 0.0), "arrow_right": (1.0, 0.0)}


def _configure(headless: bool, size: tuple[int, int]) -> None:
    loadPrcFileData("", f"win-size {size[0]} {size[1]}\nwindow-title Mastermind: The Shadow Heist\naudio-library-name null")
    if headless:
        loadPrcFileData("", "window-type offscreen\nload-display p3tinydisplay")


def make_app(manager: StateManager, headless: bool = False, size: tuple[int, int] = (1024, 640)) -> MastermindApp:
    """Build the application (opens the window, or an offscreen buffer when headless)."""
    _configure(headless, size)
    return MastermindApp(manager)


from direct.showbase.ShowBase import ShowBase  # noqa: E402  (after the config helpers so tests can import them first)
from direct.gui.DirectGui import DirectEntry  # noqa: E402
from direct.gui.OnscreenText import OnscreenText  # noqa: E402


class MastermindApp(ShowBase):
    """The window."""

    def __init__(self, manager: StateManager) -> None:
        super().__init__()
        self.manager = manager
        self.ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=lambda text: None)
        self.disableMouse()
        self.setBackgroundColor(0.03, 0.03, 0.05)
        self.held: set[str] = set()
        self.field_nodes: dict[str, NodePath] = {}
        self._built_for: FieldState | None = None
        self.scene = self.render.attachNewNode("field-scene")
        self._lights()
        font = self.loader.loadFont("cmtt12")
        self.console = OnscreenText(text="", pos=(-1.55, 0.92), scale=0.045, fg=(0.85, 0.9, 0.85, 1), align=TextNode.ALeft,
                                    font=font, mayChange=True, parent=self.aspect2d)
        self.hud = OnscreenText(text="", pos=(-1.55, 0.92), scale=0.045, fg=(0.9, 0.95, 0.8, 1), align=TextNode.ALeft,
                                font=font, mayChange=True, parent=self.aspect2d, bg=(0, 0, 0, 0.6))
        self.entry = DirectEntry(text="", scale=0.05, pos=(-1.55, 0, -0.95), width=60, initialText="", numLines=1,
                                 focus=1, command=self.submit, frameColor=(0.1, 0.1, 0.15, 0.9), text_fg=(1, 1, 1, 1),
                                 text_font=font, parent=self.aspect2d)
        for key in list(_KEY_VECTORS) + ["lshift", "lcontrol"]:
            self.accept(key, self.press, [key])
            self.accept(key + "-up", self.release, [key])
        for key, action in (("e", Action.INTERACT), ("p", Action.PAUSE), ("escape", Action.PAUSE), ("r", Action.FIELD_RESTART),
                            ("b", Action.BACK)):
            self.accept(key, self.field_action, [action])
        self.taskMgr.add(self._frame, "mastermind-frame")
        self.refresh()

    # ----- scene -----------------------------------------------------------------------------------------
    def _lights(self) -> None:
        ambient = AmbientLight("ambient")
        ambient.setColor((0.45, 0.45, 0.5, 1))
        sun = DirectionalLight("sun")
        sun.setColor((0.8, 0.8, 0.75, 1))
        sun_np = self.render.attachNewNode(sun)
        sun_np.setHpr(-30, -60, 0)
        self.render.setLight(self.render.attachNewNode(ambient))
        self.render.setLight(sun_np)

    def _floor_texture(self) -> Texture:
        image = PNMImage(64, 64)
        for y in range(64):
            for x in range(64):
                shade = 0.22 if (x // 32 + y // 32) % 2 == 0 else 0.26
                image.setXel(x, y, shade, shade, shade + 0.03)
        texture = Texture("floor")
        texture.load(image)
        return texture

    def _box(self, x: float, y: float, height: float, colour: tuple[float, float, float], parent: NodePath) -> NodePath:
        node = self.loader.loadModel("models/box")
        node.reparentTo(parent)
        node.setScale(1, 1, height)
        node.setPos(x, -y - 1, 0)  # tile (x, y) -> world (x, -y): north (up the map) is +Y
        node.setTextureOff(1)  # the stock box has a dark texture: plain colours read better
        node.setColor(*colour, 1)
        return node

    def build_field(self, state: FieldState) -> None:
        """Make the 3D scene for a level: floor, walls, terminals, exit, the player and one box per infected."""
        self.scene.removeNode()
        self.scene = self.render.attachNewNode("field-scene")
        world = state.sim.world
        floor_maker = CardMaker("floor")
        floor_maker.setFrame(0, world.width, -world.height, 0)
        floor = self.scene.attachNewNode(floor_maker.generate())
        floor.setP(-90)
        floor.setPos(0, 0, 0)
        floor.setTexture(self._floor_texture())
        floor.setTexScale(self._tex_stage(), world.width / 2, world.height / 2)
        walls = self.scene.attachNewNode("walls")
        for y in range(world.height):
            for x in range(world.width):
                if world.solid(x, y):
                    self._box(x, y, 0.8, (0.45, 0.48, 0.58), walls)
        walls.flattenStrong()
        self.field_nodes = {}
        for tile, room in state.sim.level.terminals:
            self.field_nodes[f"terminal:{room}"] = self._box(tile[0] + 0.2, tile[1] - 0.2, 0.7, (0.2, 0.7, 0.9), self.scene)
            self.field_nodes[f"terminal:{room}"].setScale(0.6, 0.6, 0.7)
        if state.sim.level.exit is not None:
            ex = self._box(state.sim.level.exit[0], state.sim.level.exit[1], 0.2, (0.9, 0.8, 0.2), self.scene)
            self.field_nodes["exit"] = ex
        player = self.loader.loadModel("models/smiley")
        player.reparentTo(self.scene)
        player.setScale(0.4)
        player.setTextureOff(1)
        player.setColor(0.95, 0.9, 0.3, 1)
        self.field_nodes["player"] = player
        for enemy in state.sim.enemies:
            node = self._box(0, 0, 1.0, (0.7, 0.15, 0.15), self.scene)
            node.setScale(0.6, 0.6, 1.0)
            self.field_nodes[enemy.enemy_id] = node
        self._built_for = state

    def _tex_stage(self):  # the default texture stage
        from panda3d.core import TextureStage
        return TextureStage.getDefault()

    def update_scene(self, state: FieldState) -> None:
        """Move every node to where the simulation says it is, and make the camera follow the player."""
        sim = state.sim
        px, py = sim.player.x, sim.player.y
        player = self.field_nodes["player"]
        player.setPos(px, -py, 0.35)
        for enemy in sim.enemies:
            node = self.field_nodes[enemy.enemy_id]
            node.setPos(enemy.x - 0.3, -enemy.y - 0.3, 0)
            alert = enemy.state.name in ("CHASE", "ATTACK")
            node.setColor(1.0, 0.2, 0.1, 1) if alert else node.setColor(0.55, 0.15, 0.15, 1)
        for tile, room in sim.level.terminals:
            solved = state.board.slot(room).puzzle.solved  # type: ignore[union-attr]
            self.field_nodes[f"terminal:{room}"].setColor(*((0.2, 0.9, 0.3) if solved else (0.2, 0.7, 0.9)), 1)
        self.camera.setPos(px, -py - 4.5, 15.0)
        self.camera.lookAt(px, -py, 0)

    # ----- input ----------------------------------------------------------------------------------------------
    def press(self, key: str) -> None:
        self.held.add(key)

    def release(self, key: str) -> None:
        self.held.discard(key)

    def move_vector(self) -> tuple[float, float]:
        dx = sum(_KEY_VECTORS[k][0] for k in self.held if k in _KEY_VECTORS)
        dy = sum(_KEY_VECTORS[k][1] for k in self.held if k in _KEY_VECTORS)
        return dx, dy

    def move_mode(self) -> str:
        return "run" if "lshift" in self.held else ("sneak" if "lcontrol" in self.held else "walk")

    def field_action(self, action: Action) -> None:
        if isinstance(self.manager.current, FieldState):
            self.manager.handle_action(action)
            self.refresh()

    def submit(self, text: str) -> None:
        """A line typed in the box goes to the same command interpreter the terminal game uses."""
        self.entry.enterText("")
        self.entry.setFocus()
        self.ui.handle_command(text)
        self.refresh()

    # ----- frame ----------------------------------------------------------------------------------------------
    def _frame(self, task):
        self.update_frame(min(globalClock.getDt(), 0.1))  # noqa: F821  (Panda3D builtin)
        return task.cont

    def update_frame(self, dt: float) -> None:
        """One frame: in field mode drive the simulation from the held keys, then redraw."""
        state = self.manager.current
        if isinstance(state, FieldState):
            state.tick(dt, self.move_vector(), self.move_mode())
            self.refresh(light=True)
        if self.manager.should_quit:
            self.userExit()

    def refresh(self, light: bool = False) -> None:
        """Show the right thing for the current state: the 3D scene with a small HUD, or the text screen in the console."""
        self.manager.apply_pending()
        state = self.manager.current
        in_field = isinstance(state, FieldState)
        self.scene.show() if in_field else self.scene.hide()
        if in_field:
            if self._built_for is not state:
                self.build_field(state)
            self.update_scene(state)
            sim = state.sim
            lines = [f"FIELD MODE {state.level_code}  room: {state.mission.name_of(state.current_room) if state.current_room else 'corridor'}",
                     f"puzzles {state.solved}/{state.total_puzzles}  mode: {self.move_mode()}  state: {sim.state.name}",
                     "WASD/arrows move  Shift run  Ctrl sneak  E use  P pause  R restart  B back", ""] + state.messages
            if state.coach is not None:
                lines += ["", "TRAINING: " + state.coach.line(state)]
            near = sim.nearby()
            if near is not None:
                lines.append("[E] use the " + near[0])
            self.hud.setText("\n".join(lines))
            self.console.setText("")
        else:
            self._built_for = None
            self.hud.setText("")
            screen = render_state(state, compact=True) if state is not None else ""
            self.console.setText(screen + (self.ui.last_message or ""))
            self.console.setScale(0.036)

    # ----- helpers for tests and tools ----------------------------------------------------------------------------
    def screenshot_image(self) -> PNMImage:
        self.graphicsEngine.renderFrame()
        self.graphicsEngine.renderFrame()
        image = PNMImage()
        self.win.getScreenshot(image)
        return image
