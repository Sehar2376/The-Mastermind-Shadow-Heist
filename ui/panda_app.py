"""The Panda3D front end: a red-and-black story game window. It holds NO game rules.

Screens (all driven by the same state objects and commands as the text game):
    New Game / story levels -> walked in 3D (FieldState, ui/field_view.py). The manager's `field_campaign` flag is
                   turned on here, so the level briefing starts the 3D level; the classic route planner stays one
                   button away on the briefing.
    Emma / Ryan choice  -> a character-introduction screen with full-body renders.
    Story scenes        -> dialogue presentation: the speaker's portrait, name plate and the line underneath, one
                   line at a time (Enter, Space, click or NEXT). Narration is a caption. Documents are shown as files.
                   The Professor is a silhouette ("VOICE ON THE RADIO") until the Level 3.3 reveal scene.
    Puzzles             -> a puzzle panel with an answer box and buttons (Submit, Hint, Clues, Reset, Return).
    Other screens       -> the text screen cleaned of ASCII borders and keyboard footers, with clickable buttons.
Buttons and the answer box send the SAME commands as typing in the terminal game (TextUI.handle_command).

Sound: ui/audio.py (music per screen with cross-fades, effects, volumes on F1-F5).
Every asset is optional: a missing file falls back to the built-in look and the game keeps running.
Headless use (tests, servers): `make_app(..., headless=True)` uses an offscreen software buffer.
Set MASTERMIND_AUDIO=openal to hear sound while headless (used to record audio tests); a real window uses OpenAL.
"""

from __future__ import annotations

import os
import random

from panda3d.core import Filename, NodePath, PNMImage, TextNode, TransparencyAttrib, loadPrcFileData

from core.events import Action
from core.field_states import FieldState
from core.state_manager import StateManager
from ui import theme
from ui.assets import load_manifest, load_model
from ui.audio import AudioManager, cue_for_state
from ui.text_ui import TextUI, _available_words, render_state

_KEY_VECTORS = {"w": (0.0, -1.0), "s": (0.0, 1.0), "a": (-1.0, 0.0), "d": (1.0, 0.0),
                "arrow_up": (0.0, -1.0), "arrow_down": (0.0, 1.0), "arrow_left": (-1.0, 0.0), "arrow_right": (1.0, 0.0)}
_MAX_LINES = 26
_BUTTON_WORDS = ("ok", "back", "hint", "map", "lead", "resume", "restart", "clues", "reset", "finish", "undo")
TEXT_SCALE = 0.050       # body text: about 18 px at 720p, 27 px at 1080p
SMALL_SCALE = 0.040
TITLE_SCALE = 0.085


def _configure(headless: bool, size: tuple[int, int]) -> None:
    audio = "p3openal_audio" if (not headless or os.environ.get("MASTERMIND_AUDIO") == "openal") else "null"
    loadPrcFileData("", f"win-size {size[0]} {size[1]}\nwindow-title Mastermind: Shadow Heist\naudio-library-name {audio}\n"
                        "sync-video 1\nframebuffer-multisample 1\nmultisamples 4\ntext-anisotropic-degree 4")
    if headless:
        loadPrcFileData("", "window-type offscreen\nload-display p3tinydisplay\nframebuffer-multisample 0")


def make_app(manager: StateManager, headless: bool = False, size: tuple[int, int] = (1280, 720)) -> MastermindApp:
    """Build the application (opens the window, or an offscreen buffer when headless)."""
    _configure(headless, size)
    return MastermindApp(manager)


from direct.gui.DirectGui import DGG, DirectButton, DirectEntry, DirectFrame  # noqa: E402
from direct.gui.OnscreenImage import OnscreenImage  # noqa: E402
from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

from ui.field_view import FieldView  # noqa: E402

try:  # registers the .glb loader (panda3d-gltf); without it models fall back to placeholders
    import gltf  # noqa: F401
except ImportError:  # pragma: no cover
    pass

_BTN_COLOURS = ((0.20, 0.01, 0.02, 0.95), (0.62, 0.05, 0.06, 1), (0.36, 0.02, 0.03, 1), (0.12, 0.10, 0.10, 0.6))


class MastermindApp(ShowBase):
    """The window."""

    def __init__(self, manager: StateManager) -> None:
        super().__init__()
        self.manager = manager
        manager.field_campaign = True  # story levels are walked in 3D in the window (route planner still available)
        self.ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=lambda text: None)
        self.disableMouse()
        self.setBackgroundColor(0.02, 0.0, 0.0)
        self.held: set[str] = set()
        self.fonts = theme.Fonts(self.loader)
        self.audio = AudioManager(self.loader)
        self.view = FieldView(self, lambda asset_id, fallback: load_model(self.loader, asset_id, fallback),
                              load_manifest())
        self.field_nodes: dict[str, NodePath] = {}
        self.professor_revealed = False
        self._built_for: FieldState | None = None
        self._screen_key: object = None
        self._buttons: list[DirectButton] = []
        self._cards: list[NodePath] = []
        self._last_state_type = ""
        self._last_enemy_states: dict[str, str] = {}
        self._step_distance = 0.0
        self._growl_timer = 4.0
        self._breath_timer = 0.0
        self._last_solved = -1
        self._last_messages: list[str] = []
        self._toast_time = 0.0
        self._fade = 0.0
        self._dlg_key: object = None
        self._dlg_index = 0
        self._dlg_alpha = 1.0
        self._dlg_speaker = None
        self._doc_open = False
        self._mode = ""
        self._build_gui()
        for key in list(_KEY_VECTORS) + ["lshift", "lcontrol"]:
            self.accept(key, self.press, [key])
            self.accept(key + "-up", self.release, [key])
        for key, action in (("p", Action.PAUSE), ("escape", Action.PAUSE), ("r", Action.FIELD_RESTART), ("b", Action.BACK)):
            self.accept(key, self.field_action, [action])
        self.accept("e", self._use_key)
        self.accept("space", self._advance_key)
        self.accept("enter", self._advance_key)
        self.accept("mouse1", self._advance_click)
        self.accept("q", self._turn_camera, [-45])
        self.accept("z", self._turn_camera, [45])
        self.accept("wheel_up", self._zoom, [0.88])
        self.accept("wheel_down", self._zoom, [1.14])
        self.accept("f1", self._volume, ["music", -0.1])
        self.accept("f2", self._volume, ["music", 0.1])
        self.accept("f3", self._volume, ["sfx", -0.1])
        self.accept("f4", self._volume, ["sfx", 0.1])
        self.accept("f5", self._mute)
        self.accept("window-event", self._window_event)
        self.taskMgr.add(self._frame, "mastermind-frame")
        self.refresh()

    # ----- compatibility: the 3D scene node and placeholder flag -------------------------------------------------
    @property
    def scene(self) -> NodePath:
        return self.view.scene

    @property
    def player_is_model(self) -> bool:
        return self.view.player_is_model

    @property
    def aspect(self) -> float:
        try:
            return max(1.0, self.getAspectRatio())
        except Exception:  # noqa: BLE001
            return 16 / 9

    def _window_event(self, window) -> None:  # noqa: ANN001
        self.windowEvent(window)
        self._screen_key = None  # lay the screen out again for the new size
        self.refresh()

    # ----- GUI --------------------------------------------------------------------------------------------------
    def _text(self, scale: float, colour, font=None, align=TextNode.ALeft, wrap: float | None = None,  # noqa: ANN001
              shadow: bool = False) -> OnscreenText:
        return OnscreenText(text="", pos=(0, 0), scale=scale, fg=colour, align=align, font=font or self.fonts.text,
                            mayChange=True, parent=self.aspect2d, wordwrap=wrap, shadow=(0, 0, 0, 0.9) if shadow else None)

    def _build_gui(self) -> None:
        f = self.fonts
        bg = theme.load_texture(self.loader, "bg_main.png")
        self.backdrop = OnscreenImage(image=bg, parent=self.render2d) if bg is not None else None
        if self.backdrop is not None:
            self.backdrop.setBin("background", 0)
            self.backdrop.setDepthWrite(False)
        self.panel = DirectFrame(frameColor=theme.PANEL, frameSize=(0, 1, 0, 1), parent=self.aspect2d)
        self.panel_rule = DirectFrame(frameColor=theme.PANEL_EDGE, frameSize=(0, 1, 0, 0.006), parent=self.aspect2d)
        self.brand = self._text(0.05, theme.RED, f.title)
        self.brand.setText(theme.TITLE)
        self.heading = self._text(0.075, theme.WHITE, f.title)
        self.console = self._text(TEXT_SCALE, theme.TEXT, f.text)
        self.portrait = OnscreenImage(image=theme.load_texture(self.loader, "glow_red.png"), parent=self.aspect2d)
        self.portrait_frame = DirectFrame(frameColor=theme.PANEL_EDGE, frameSize=(-0.01, 0.01, -0.01, 0.01), parent=self.aspect2d)
        self.portrait_frame.setBin("fixed", 0)
        self.portrait.setBin("fixed", 1)
        self.portrait.setTransparency(TransparencyAttrib.MAlpha)
        self.portrait.hide()
        self.portrait_frame.hide()
        self.portrait_name = self._text(0.065, theme.RED, f.title, TextNode.ACenter)
        self.dialogue_box = DirectFrame(frameColor=(0.03, 0.0, 0.01, 0.88), frameSize=(0, 1, 0, 1), parent=self.aspect2d)
        self.dialogue_rule = DirectFrame(frameColor=theme.PANEL_EDGE, frameSize=(0, 1, 0, 0.006), parent=self.aspect2d)
        self.dialogue_box.hide()
        self.dialogue_rule.hide()
        self.hud_frame = DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.78), frameSize=(0, 1, 0, 1), parent=self.aspect2d)
        self.hud_rule = DirectFrame(frameColor=theme.PANEL_EDGE, frameSize=(0, 1, 0, 0.005), parent=self.aspect2d)
        self.hud_title = self._text(0.062, theme.WHITE, f.title)
        self.hud = self._text(SMALL_SCALE, theme.TEXT, f.text)
        self.hud_status = self._text(SMALL_SCALE, theme.RED_TEXT, f.text)
        self.alert = self._text(0.075, theme.RED, f.title, TextNode.ACenter, shadow=True)
        self.prompt = self._text(0.062, theme.WHITE, f.title, TextNode.ACenter, shadow=True)
        self.controls = self._text(0.036, theme.GREY_TEXT, f.text)
        self.toast = self._text(0.045, theme.AMBER, f.text, TextNode.ARight)
        self.entry = DirectEntry(text="", scale=0.055, width=22, initialText="", numLines=1, focus=1, command=self.submit,
                                 frameColor=(0.22, 0.03, 0.05, 1.0), text_fg=(1, 1, 1, 1), text_font=f.text,
                                 parent=self.aspect2d, relief=DGG.FLAT, frameSize=(-0.3, 22.3, -0.45, 1.0))
        self.entry_label = self._text(0.04, theme.RED_TEXT, f.text)
        self.doc_frame = DirectFrame(frameColor=(0.09, 0.07, 0.06, 0.97), frameSize=(0, 1, 0, 1), parent=self.aspect2d)
        self.doc_title = self._text(0.07, (0.95, 0.85, 0.75, 1), f.title)
        self.doc_text = self._text(0.046, (0.93, 0.90, 0.85, 1), f.text)
        for node in (self.doc_frame, self.doc_title, self.doc_text):
            node.hide()
        self.fader = DirectFrame(frameColor=(0, 0, 0, 0), frameSize=(-4, 4, -2, 2), parent=self.aspect2d)
        self.fader.setTransparency(TransparencyAttrib.MAlpha)
        self.fader.setBin("gui-popup", 100)
        for k, node in enumerate((self.panel, self.panel_rule, self.dialogue_box, self.dialogue_rule, self.hud_frame,
                                  self.hud_rule)):
            node.setBin("fixed", 0)
        self.portrait_frame.setBin("fixed", 1)
        self.portrait.setBin("fixed", 2)
        for node in (self.brand, self.heading, self.console, self.portrait_name, self.hud_title, self.hud,
                     self.hud_status, self.alert, self.prompt, self.controls, self.toast, self.entry_label):
            node.setBin("fixed", 10)
        self.doc_frame.setBin("fixed", 30)
        self.doc_title.setBin("fixed", 31)
        self.doc_text.setBin("fixed", 31)
        self._click = self.audio._load("sfx", "ui_click")
        self._hover = self.audio._load("sfx", "ui_hover")

    def _set_backdrop(self, name: str) -> None:
        if self.backdrop is None:
            return
        tex = theme.load_texture(self.loader, name) if getattr(self, "_backdrop_name", "") != name else None
        if tex is not None:
            self.backdrop.setImage(tex)
            self.backdrop.reparentTo(self.render2d)
            self.backdrop.setBin("background", 0)
            self._backdrop_name = name

    def _clear_buttons(self) -> None:
        for b in self._buttons:
            b.destroy()
        self._buttons = []

    def _clear_cards(self) -> None:
        for c in self._cards:
            c.removeNode()
        self._cards = []

    def _button(self, label: str, command, x: float, y: float, width: float, scale: float = 0.045,  # noqa: ANN001
                extra=None) -> DirectButton:  # noqa: ANN001
        b = DirectButton(text=label, text_font=self.fonts.text, text_scale=scale, text_align=TextNode.ALeft,
                         text_fg=theme.WHITE, text_pos=(0.03, -0.015), frameSize=(0, width, -0.045, 0.06),
                         frameColor=_BTN_COLOURS, relief=DGG.FLAT, pos=(x, 0, y), command=command,
                         extraArgs=[] if extra is None else extra, parent=self.aspect2d,
                         clickSound=self._click, rolloverSound=self._hover)
        self._buttons.append(b)
        return b

    def _menu_buttons(self, state, x: float, y: float, width: float) -> None:  # noqa: ANN001
        items: list[tuple[str, str]] = []
        options = getattr(state, "options", None)
        if options:
            for i, opt in enumerate(options):
                items.append((f"{i + 1}   {getattr(opt, 'label', str(opt))}", str(i + 1)))
        words = _available_words(state) if state is not None else set()
        for w in _BUTTON_WORDS:
            if w in words and not (options and w == "ok") and not (w == "ok" and type(state).__name__ == "MissionBriefingState"
                                                                   and getattr(self.manager, "session", None) is not None):
                items.append(({"ok": "CONTINUE", "back": "BACK"}.get(w, w.upper()), w))
        max_chars = int(width / 0.024)
        for k, (label, command) in enumerate(items[:12]):
            text = label if len(label) <= max_chars else label[:max_chars - 1] + "..."
            self._button(text, self._send, x, y - k * 0.12, width, extra=[command])

    def _send(self, command: str) -> None:
        self.submit(command)

    # ----- input ----------------------------------------------------------------------------------------------
    def press(self, key: str) -> None:
        self.held.add(key)

    def release(self, key: str) -> None:
        self.held.discard(key)

    def move_vector(self) -> tuple[float, float]:
        dx = sum(_KEY_VECTORS[k][0] for k in self.held if k in _KEY_VECTORS)
        dy = sum(_KEY_VECTORS[k][1] for k in self.held if k in _KEY_VECTORS)
        return self.view.screen_to_grid(dx, dy)

    def move_mode(self) -> str:
        return "run" if "lshift" in self.held else ("sneak" if "lcontrol" in self.held else "walk")

    def field_action(self, action: Action) -> None:
        if isinstance(self.manager.current, FieldState):
            if self._doc_open and action is not Action.INTERACT:
                self._close_document()
                return
            if action is Action.INTERACT and self.manager.current.sim.nearby() is not None:
                self.audio.sfx("terminal_beep", 0.8)
            self.manager.handle_action(action)
            self.refresh()

    def _use_key(self) -> None:
        """E in the 3D level: close an open document, read a document lying here, or use a terminal/the exit."""
        state = self.manager.current
        if not isinstance(state, FieldState):
            return
        if self._doc_open:
            self._close_document()
            return
        if state.sim.nearby() is None:
            doc = self.view.document_near(state)
            if doc is not None:
                self._open_document(state, doc)
                return
        self.field_action(Action.INTERACT)

    def _advance_key(self) -> None:
        """Enter/Space: next dialogue line (story scenes)."""
        if self._mode == "dialogue" and not self.entry["focus"]:
            self.next_line()

    def _advance_click(self) -> None:
        if self._mode == "dialogue" and self.mouseWatcherNode.hasMouse():
            y = self.mouseWatcherNode.getMouse().getY()
            if y > -0.2:  # clicks on the lower buttons are handled by the buttons themselves
                self.next_line()

    def _turn_camera(self, degrees: float) -> None:
        if isinstance(self.manager.current, FieldState):
            self.view.rotate_camera(degrees)

    def _zoom(self, factor: float) -> None:
        if isinstance(self.manager.current, FieldState):
            self.view.zoom(factor)

    def _volume(self, which: str, delta: float) -> None:
        self.show_toast(self.audio.change_volume(which, delta))
        self.audio.sfx("ui_hover")

    def _mute(self) -> None:
        self.show_toast(self.audio.toggle_mute())

    def show_toast(self, text: str, seconds: float = 2.5) -> None:
        self.toast.setText(text)
        self._toast_time = seconds

    def submit(self, text: str) -> None:
        """A line typed in the box (or a button) goes to the same command interpreter the terminal game uses."""
        self.entry.enterText("")
        state_before = self.manager.current
        word = text.strip().lower()
        if self._mode == "dialogue" and word == "" and type(state_before).__name__ == "CutsceneState":
            if self._dlg_index < self._dialogue_count(state_before) - 1:
                self.next_line()
                return
        self.audio.sfx("ui_back" if word in ("back", "b", "quit", "return") else "ui_click", 0.7)
        self.ui.handle_command(text)
        self._puzzle_feedback(state_before, word)
        self.refresh()

    def _puzzle_feedback(self, state, word: str) -> None:  # noqa: ANN001
        puzzle = getattr(state, "puzzle", None)
        if puzzle is None or not type(state).__name__.startswith("Puzzle"):
            return
        notice = getattr(state, "notice", "") or ""
        if puzzle.solved and self._last_solved == 0:
            self.audio.sfx("puzzle_success")
        elif notice.upper().startswith("WRONG"):
            self.audio.sfx("puzzle_error")
        elif word.startswith("hint"):
            self.audio.sfx("ui_notify", 0.7)
        else:
            self.audio.sfx("puzzle_interact", 0.6)
        self._last_solved = 1 if puzzle.solved else 0

    # ----- frame ----------------------------------------------------------------------------------------------
    def _frame(self, task):
        self.update_frame(min(globalClock.getDt(), 0.1))  # noqa: F821  (Panda3D builtin)
        return task.cont

    def update_frame(self, dt: float) -> None:
        """One frame: in field mode drive the simulation from the held keys, then redraw; run fades and sounds."""
        state = self.manager.current
        if isinstance(state, FieldState):
            if not self._doc_open:
                state.tick(dt, self.move_vector(), self.move_mode())
            self.refresh(light=True, dt=dt)
        self.audio.update(dt)
        if self._toast_time > 0:
            self._toast_time -= dt
            if self._toast_time <= 0:
                self.toast.setText("")
        if self._fade > 0:
            self._fade = max(0.0, self._fade - dt * 2.5)
            self.fader["frameColor"] = (0, 0, 0, self._fade)
        if self._dlg_alpha < 1.0:  # speaker change: portrait and line fade in
            self._dlg_alpha = min(1.0, self._dlg_alpha + dt * 4.0)
            self.portrait.setAlphaScale(self._dlg_alpha)
            self.console.setAlphaScale(self._dlg_alpha)
        if self.manager.should_quit:
            self.userExit()

    def _transition(self, state) -> None:  # noqa: ANN001
        """Called when the screen type changes: fade from black and a cinematic sound."""
        name = type(state).__name__ if state is not None else ""
        if name == self._last_state_type:
            return
        previous, self._last_state_type = self._last_state_type, name
        if not previous:
            return
        self._fade = 0.85
        self.fader["frameColor"] = (0, 0, 0, self._fade)
        scene = getattr(state, "scene", None)
        if name == "CutsceneState" and getattr(scene, "kind", "") == "card":
            self.audio.sfx("transition_impact", 0.9)
        elif name == "FieldState" or previous == "FieldState":
            self.audio.sfx("transition_riser" if previous == "FieldState" else "door_open", 0.7)
        else:
            self.audio.sfx("transition_whoosh", 0.6)

    def refresh(self, light: bool = False, dt: float = 0.0) -> None:
        """Show the right thing for the current state: the 3D scene with a HUD, or a 2D screen."""
        self.manager.apply_pending()
        state = self.manager.current
        self._transition(state)
        in_field = isinstance(state, FieldState)
        if in_field:
            self._enter_mode("field")
            self.scene.show()
            if self._built_for is not state:
                self.view.build(state)
                self.field_nodes = {"player": self.view.player.root}
                self.field_nodes.update({f"terminal:{room}": node for room, node in self.view.terminals.items()})
                if self.view.exit is not None:
                    self.field_nodes["exit"] = self.view.exit
                self.field_nodes.update({eid: body.root for eid, body in self.view.enemies.items()})
                self._built_for = state
                self._last_enemy_states = {}
                self._last_solved = state.solved
                self._close_document()
            events = self.view.update(state, dt, any(k in _KEY_VECTORS for k in self.held), self.move_mode())
            self._field_sounds(state, events, dt)
            self._field_hud(state)
            self.console.setText("")
        else:
            self.scene.hide()
            self._built_for = None
            self.hud.setText("")
            self._screen(state)
        self.audio.play_music(self._cue(state))

    def _cue(self, state) -> str:  # noqa: ANN001
        if isinstance(state, FieldState):
            sim = state.sim
            hunting = any(e.state.name in ("CHASE", "ATTACK") for e in sim.enemies)
            room = (state.mission.name_of(state.current_room) if state.current_room else "") or ""
            return cue_for_state(state, hunting, "lab" in room.lower(), bool(sim.enemies))
        return cue_for_state(state)

    # ----- screen modes -------------------------------------------------------------------------------------------
    _ALL = ("panel", "panel_rule", "heading", "console", "portrait", "portrait_frame", "portrait_name", "dialogue_box",
            "dialogue_rule", "hud_frame", "hud_rule", "hud_title", "hud", "hud_status", "alert", "prompt", "entry",
            "entry_label")
    _SHOWN = {"field": ("hud_frame", "hud_rule", "hud_title", "hud", "hud_status", "alert", "prompt"),
              "text": ("panel", "panel_rule", "heading", "console"),
              "dialogue": ("heading", "console", "dialogue_box", "dialogue_rule", "portrait", "portrait_frame", "portrait_name"),
              "lead": ("heading",),
              "puzzle": ("panel", "panel_rule", "heading", "console", "entry", "entry_label")}

    def _enter_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        shown = self._SHOWN.get(mode, ())
        for name in self._ALL:
            node = getattr(self, name)
            node.show() if name in shown else node.hide()
        self._clear_buttons()
        self._clear_cards()
        self._screen_key = None
        if self.backdrop is not None:
            self.backdrop.hide() if mode == "field" else self.backdrop.show()
        self.entry["focus"] = 1 if mode == "puzzle" else 0
        a = self.aspect
        self.brand.setPos(-a + 0.06, 0.92)
        self.toast.setPos(a - 0.06, 0.92)
        self.controls.setPos(-a + 0.06, -0.965)
        self.brand.show() if mode != "field" else self.brand.hide()
        if mode != "field":
            self.alert.setText("")
            self.prompt.setText("")
            self.controls.setText("F1/F2 music   F3/F4 effects   F5 mute")

    def _screen(self, state) -> None:  # noqa: ANN001
        name = type(state).__name__ if state is not None else ""
        scene = getattr(state, "scene", None)
        if name == "LeadSelectionState":
            self._lead_screen(state)
        elif name == "CutsceneState" and getattr(scene, "kind", "scene") in ("scene", "flashback") \
                and getattr(scene, "panel", "") != "syndrome":
            self._dialogue_screen(state)
        elif name.startswith("Puzzle"):
            self._puzzle_screen(state)
        else:
            self._text_screen(state)

    def _layout_panel(self, left: float, right: float, top: float, bottom: float) -> None:
        self.panel["frameSize"] = (left, right, bottom, top)
        self.panel_rule["frameSize"] = (left, right, top - 0.003, top + 0.003)

    def _text_screen(self, state) -> None:  # noqa: ANN001
        """Menus, briefings, documents, the route planner and every other screen: cleaned text + buttons."""
        self._enter_mode("text")
        a = self.aspect
        name = type(state).__name__ if state is not None else ""
        scene = getattr(state, "scene", None)
        tabular = name in ("RoutePlanningState", "RouteReviewState", "LevelSelectState", "TechChartState",
                           "TeamSelectionState") or (getattr(scene, "panel", "") == "syndrome")
        raw = self._render(state, wide=not tabular) if state is not None else ""
        lines = theme.clean_screen(raw + (self.ui.last_message or ""))
        self.console["font"] = self.fonts.body if tabular else self.fonts.text
        scale = 0.040 if tabular else TEXT_SCALE
        right = a - 1.05
        self._layout_panel(-a + 0.05, right, 0.74, -0.86)
        self._fit_text(lines, right - (-a + 0.05) - 0.12, 1.50, scale, 0.030 if tabular else 0.036)
        self.console.setPos(-a + 0.12, 0.64)
        title = getattr(state, "title", "") or name.replace("State", "")
        self.heading.setText(str(title).upper())
        self.heading.setScale(min(0.075, (right + a - 0.1) / max(1, len(str(title)) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.79)
        if name == "CutsceneState" and getattr(scene, "is_flashback", False):
            self._set_backdrop("bg_flashback.png")
        elif name == "CutsceneState":
            self._set_backdrop("bg_story.png")
        else:
            self._set_backdrop("bg_main.png")
        key = ("text", id(state), len(getattr(state, "options", ()) or ()), getattr(state, "selected_index", None))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            self._menu_buttons(state, right + 0.08, 0.62, a - right - 0.14)
            if name == "MissionBriefingState" and getattr(self.manager, "session", None) is not None:
                y = 0.62 - 0.12 * len(self._buttons) - 0.06
                self._button("EXPLORE THE LEVEL IN 3D", self._explore, right + 0.08, y, a - right - 0.14)
                self._button("CLASSIC ROUTE PLANNER", self._route_planner, right + 0.08, y - 0.12, a - right - 0.14)

    @staticmethod
    def _render(state, wide: bool) -> str:  # noqa: ANN001
        """The text-game screen. Prose screens are rendered with very long lines so the window wraps them to its own
        panel width (the terminal wraps at 74 columns); tables and maps keep the terminal width."""
        import settings
        if not wide:
            return render_state(state, compact=True)
        old = settings.TEXT_UI_WIDTH
        try:
            settings.TEXT_UI_WIDTH = 160
            return render_state(state, compact=True)
        finally:
            settings.TEXT_UI_WIDTH = old

    def _fit_text(self, lines: list[str], width: float, height: float, scale: float, smallest: float) -> None:
        """Put lines in the console, wrapped to `width`; shrink the type (never below `smallest`) until they fit
        `height`; if they still do not fit, cut the end and say so. Nothing ever runs off the panel."""
        self.console["align"] = TextNode.ALeft
        text = "\n".join(lines)
        node = self.console.textNode
        while True:
            self.console.setScale(scale)
            self.console["wordwrap"] = width / scale
            self.console.setText(text)
            rows = node.getNumRows()
            if rows * scale * node.getLineHeight() <= height or scale <= smallest:
                break
            scale = max(smallest, scale - 0.002)
        limit = int(height / (scale * node.getLineHeight()))
        if rows > limit:
            wrapped = node.getWordwrappedText().split("\n")
            self.console.setText("\n".join(wrapped[:limit - 1] + ["... (the rest is in the text game: python main.py)"]))

    def _explore(self) -> None:
        state = self.manager.current
        if hasattr(state, "start_exploration"):
            self.audio.sfx("ui_click")
            state.start_exploration()
            self.refresh()

    def _route_planner(self) -> None:
        state = self.manager.current
        if hasattr(state, "start_route_planner"):
            self.audio.sfx("ui_click")
            state.start_route_planner()
            self.refresh()

    # ----- Emma / Ryan introduction --------------------------------------------------------------------------
    def _lead_screen(self, state) -> None:  # noqa: ANN001
        self._enter_mode("lead")
        self.professor_revealed = False  # a new story: the Professor is a voice on the radio again
        a = self.aspect
        self._set_backdrop("bg_story.png")
        self.heading.setText("CHOOSE YOUR CHARACTER")
        self.heading.setScale(0.075)
        self.heading.setPos(-a + 0.06, 0.79)
        self.console.setText(render_state(state, compact=True))  # kept for tests and screen readers (hidden)
        key = ("lead", id(state), getattr(state, "selected_index", None), round(a, 2))
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        characters = getattr(state, "characters", ())
        n = max(1, len(characters))
        card_w = min(1.5, (2 * a - 0.3) / n - 0.1)
        for i, ch in enumerate(characters):
            x0 = -((card_w + 0.1) * n - 0.1) / 2 + i * (card_w + 0.1)
            card = self.aspect2d.attachNewNode(f"card-{ch.id}")
            self._cards.append(card)
            selected = i == (getattr(state, "selected_index", 0) or 0)
            DirectFrame(frameColor=(0.05, 0.0, 0.01, 0.92), frameSize=(x0, x0 + card_w, -0.86, 0.70), parent=card)
            DirectFrame(frameColor=theme.RED if selected else theme.PANEL_EDGE, frameSize=(x0, x0 + card_w, 0.694, 0.70),
                        parent=card)
            img = theme.UI_DIR / "portraits" / f"{ch.id}_full.png"
            if not img.is_file():
                img = theme.UI_DIR / "portraits" / f"{ch.id}.png"
            if img.is_file():
                tex = self.loader.loadTexture(Filename.fromOsSpecific(str(img)))
                h = 0.62
                w = h * tex.getOrigFileXSize() / max(1, tex.getOrigFileYSize())
                OnscreenImage(image=tex, pos=(x0 + 0.04 + w, 0, 0.05), scale=(w, 1, h), parent=card)
            tx = x0 + 0.1 + 2 * 0.62 * 560 / 900
            name = OnscreenText(text=ch.name.upper(), pos=(tx, 0.55), scale=0.085, fg=theme.WHITE, font=self.fonts.title,
                                align=TextNode.ALeft, parent=card)
            role = OnscreenText(text=ch.role, pos=(tx, 0.46), scale=0.05, fg=theme.RED_TEXT, font=self.fonts.text,
                                align=TextNode.ALeft, parent=card)
            bio = OnscreenText(text=getattr(ch, "bio", ""), pos=(tx, 0.36), scale=0.044, fg=theme.TEXT, font=self.fonts.text,
                               align=TextNode.ALeft, parent=card, wordwrap=(x0 + card_w - tx - 0.05) / 0.044)
            for t in (name, role, bio):
                t.reparentTo(card)
            self._button(f"PLAY AS {ch.name.split()[0].upper()}", self._send, tx, -0.74, x0 + card_w - tx - 0.05,
                         scale=0.05, extra=[str(i + 1)])

    # ----- story scenes as dialogue ----------------------------------------------------------------------------
    @staticmethod
    def _dialogue_count(state) -> int:  # noqa: ANN001
        return max(1, len(getattr(state, "lines", ()) or ()))

    def next_line(self) -> None:
        state = self.manager.current
        if type(state).__name__ != "CutsceneState":
            return
        if self._dlg_index < self._dialogue_count(state) - 1:
            self._dlg_index += 1
            self.audio.sfx("ui_hover", 0.5)
            self._dialogue_screen(state)
        else:
            self.submit("ok")

    def _dialogue_screen(self, state) -> None:  # noqa: ANN001
        self._enter_mode("dialogue")
        a = self.aspect
        scene = state.scene
        if scene.title in theme.REVEAL_SCENE_TITLES:
            self.professor_revealed = True
        page_key = (id(state), getattr(state, "_index", 0), state.title)
        if page_key != self._dlg_key:
            self._dlg_key = page_key
            self._dlg_index = 0
            self._dlg_speaker = None
        lines = list(state.lines)
        self._dlg_index = min(self._dlg_index, max(0, len(lines) - 1))
        line = lines[self._dlg_index] if lines else None
        who = getattr(line, "who", "") if line is not None else ""
        text = getattr(line, "text", "") if line is not None else ""
        self._set_backdrop("bg_flashback.png" if scene.is_flashback else "bg_story.png")
        sub = f"   //   FLASHBACK: {scene.subtitle.upper()}" if scene.is_flashback and scene.subtitle else ""
        heading = state.title.upper() + sub
        self.heading.setText(heading)
        self.heading.setScale(min(0.075, (2 * a - 0.2) / max(1, len(heading) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.79)
        card = theme.speaker_card(who, self.professor_revealed) if who else None
        box_top, box_bottom = -0.30, -0.86
        self.dialogue_box["frameSize"] = (-a + 0.05, a - 0.05, box_bottom, box_top)
        self.dialogue_rule["frameSize"] = (-a + 0.05, a - 0.05, box_top - 0.003, box_top + 0.003)
        if card is not None and card[0] is not None:
            if self._dlg_speaker != who:
                self.portrait.setImage(self.loader.loadTexture(Filename.fromOsSpecific(str(card[0]))))
                self.portrait.setTransparency(TransparencyAttrib.MAlpha)
                self._dlg_alpha = 0.0
            self.portrait.setScale(0.36, 1, 0.36)
            self.portrait.setPos(0, 0, 0.30)
            self.portrait_frame["frameSize"] = (-0.372, 0.372, -0.372 + 0.30, 0.372 + 0.30)
            self.portrait.show()
            self.portrait_frame.show()
            self.portrait_name.setText(card[1])
            self.portrait_name.setPos(0, -0.19)
            self.console["font"] = self.fonts.text
            self.console.setText(text)
        else:
            self.portrait.hide()
            self.portrait_frame.hide()
            self.portrait_name.setText(card[1] if card else "")
            self.portrait_name.setPos(0, -0.19)
            self.console["font"] = self.fonts.italic
            self.console.setText(text)
            if self._dlg_speaker != who:
                self._dlg_alpha = 0.0
        self._dlg_speaker = who
        self.console.setScale(0.056)
        self.console["wordwrap"] = (2 * a - 0.4) / 0.056
        self.console["align"] = TextNode.ACenter
        self.console.setPos(0, -0.42)
        key = ("dialogue", page_key, self._dlg_index, round(a, 2))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            count = len(lines)
            label = "NEXT  >" if self._dlg_index < count - 1 else "CONTINUE  >>"
            self._button(label, self.next_line, a - 0.62, -0.80, 0.55, scale=0.05)
            self._button(f"{self._dlg_index + 1} / {count}   SKIP PAGE", self._send, -a + 0.08, -0.80, 0.62, scale=0.04,
                         extra=["ok"])

    # ----- puzzles ----------------------------------------------------------------------------------------------
    def _puzzle_screen(self, state) -> None:  # noqa: ANN001
        self._enter_mode("puzzle")
        a = self.aspect
        self._set_backdrop("bg_puzzle.png")
        raw = self._render(state, wide=True)
        lines = theme.clean_screen(raw + (self.ui.last_message or ""))
        right = a - 0.95
        self._layout_panel(-a + 0.05, right, 0.74, -0.86)
        self.console["font"] = self.fonts.text
        self._fit_text(lines, right + a - 0.2, 1.50, 0.046, 0.034)
        self.console.setPos(-a + 0.12, 0.64)
        view = getattr(state, "view", None)
        title = f"PUZZLE: {view.title}" if view is not None else "PUZZLE"
        self.heading.setText(title.upper())
        self.heading.setScale(min(0.075, (right + a - 0.1) / max(1, len(title) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.79)
        self.entry.setPos(right + 0.10, 0, 0.42)
        width = max(8.0, (a - right - 0.22) / 0.055)
        self.entry["width"] = width
        self.entry["frameSize"] = (-0.3, width + 0.3, -0.45, 1.0)
        self.entry_label.setText("YOUR ANSWER  (Enter submits)")
        self.entry_label.setPos(right + 0.10, 0.53)
        key = ("puzzle", id(state), getattr(view, "solved", None), getattr(view, "locked_out", None), round(a, 2))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            w = a - right - 0.18
            x = right + 0.10
            buttons = []
            if view is None or view.can_answer:
                buttons.append(("SUBMIT ANSWER", self._submit_answer, None))
                if view is None or view.hints_available:
                    buttons.append(("ASK FOR A HINT", self._send, ["hint"]))
            if view is not None and view.locked_out:
                buttons.append(("RESET THE LOCK", self._send, ["reset"]))
            buttons.append(("CLUES FOUND", self._send, ["clues"]))
            buttons.append(("LEAVE (PROGRESS KEPT)" if not getattr(view, "solved", False) else "CONTINUE", self._send,
                            ["return" if not getattr(view, "solved", False) else "ok"]))
            for k, (label, fn, extra) in enumerate(buttons):
                self._button(label, fn, x, 0.24 - k * 0.12, w, scale=0.046, extra=extra)
        self.entry.setFocus() if self.entry["focus"] else None

    def _submit_answer(self) -> None:
        answer = self.entry.get().strip()
        if answer:
            self.submit("submit " + answer)

    # ----- field HUD, documents and sound -----------------------------------------------------------------------
    def _field_hud(self, state: FieldState) -> None:
        a = self.aspect
        sim = state.sim
        room = state.mission.name_of(state.current_room) if state.current_room else "Corridor"
        width = min(1.55, a)
        left, top = -a + 0.04, 0.97
        self.hud_title.setText(room.upper())
        self.hud_title.setPos(left + 0.04, top - 0.085)
        status = f"FIELD MODE {state.level_code}     TERMINALS {state.solved}/{state.total_puzzles}"
        left_cp = state.remaining_checkpoints()
        if left_cp:
            status += f"     PLACES TO CHECK {len(left_cp)}"
        status += "     " + {"run": "RUNNING", "sneak": "SNEAKING"}.get(self.move_mode(), "WALKING")
        self.hud_status.setText("")
        self.hud["wordwrap"] = (width - 0.08) / SMALL_SCALE
        messages = [m for m in state.messages if not m.startswith("DANGER")][-3:]
        text = "\n".join(messages)
        if state.coach is not None:
            text += "\nTRAINING: " + state.coach.line(state)
        self.hud.setText(status + "\n" + text)
        self.hud.setPos(left + 0.04, top - 0.15)
        n_lines = max(1, self.hud.textNode.getNumRows())
        bottom = top - 0.19 - n_lines * SMALL_SCALE * self.hud.textNode.getLineHeight()
        self.hud_frame["frameSize"] = (left, left + width, bottom, top)
        self.hud_rule["frameSize"] = (left, left + width, bottom - 0.004, bottom + 0.001)
        near = sim.nearby()
        doc = self.view.document_near(state) if near is None else None
        if self._doc_open:
            self.prompt.setText("[E]  CLOSE")
        elif near is not None:
            self.prompt.setText(f"[E]  USE THE {near[0].upper()}")
        elif doc is not None:
            self.prompt.setText("[E]  READ")
        else:
            self.prompt.setText("")
        self.prompt.setPos(0, -0.78)
        hunting = [e for e in sim.enemies if e.state.name in ("CHASE", "ATTACK")]
        self.alert["fg"] = theme.RED
        if sim.state.name == "PAUSED":
            self.alert.setText("PAUSED  -  PRESS P TO RESUME")
        elif sim.state.name == "CAUGHT":
            self.alert.setText("CAUGHT  -  PRESS R TO TRY AGAIN")
        elif hunting:
            self.alert.setText("!  INFECTED HUNTING YOU  !")
        elif state.can_exit:
            self.alert["fg"] = theme.GREEN
            self.alert.setText("EXIT UNLOCKED  -  REACH THE DOOR")
        else:
            self.alert.setText("")
        self.alert.setPos(0, 0.62)
        self.controls.setText("WASD move   Shift run   Ctrl sneak   E use / read   Q/Z turn   wheel zoom   "
                              "P pause   R restart   B back   F1-F5 sound")
        self.controls.show()

    def _open_document(self, state: FieldState, room: str) -> None:
        a = self.aspect
        half = min(1.25, a - 0.2)
        lines = state.room_notes.get(room) or [f"Nothing more to read in {state.mission.name_of(room)}."]
        self.doc_title.setText(state.mission.name_of(room).upper() + "  -  NOTES AND CLUES")
        self.doc_title.setPos(-half + 0.08, 0.50)
        self.doc_text.setScale(0.054)
        self.doc_text["wordwrap"] = (2 * half - 0.16) / 0.054
        self.doc_text.setText("\n\n".join(lines))
        self.doc_text.setPos(-half + 0.08, 0.36)
        rows = self.doc_text.textNode.getNumRows()
        bottom = max(-0.80, 0.36 - rows * 0.054 * self.doc_text.textNode.getLineHeight() - 0.10)
        self.doc_frame["frameSize"] = (-half, half, bottom, 0.62)
        for node in (self.doc_frame, self.doc_title, self.doc_text):
            node.show()
        self._doc_open = True
        self.audio.sfx("ui_notify", 0.6)

    def _close_document(self) -> None:
        for node in (self.doc_frame, self.doc_title, self.doc_text):
            node.hide()
        self._doc_open = False

    def _field_sounds(self, state: FieldState, events: dict, dt: float) -> None:
        speed = events.get("player_speed", 0.0)
        mode = self.move_mode()
        if speed > 0.05:
            self._step_distance += speed * dt
            stride = {"run": 0.95, "sneak": 0.55}.get(mode, 0.7)
            if self._step_distance >= stride:
                self._step_distance = 0.0
                self.audio.sfx("footstep", {"run": 0.9, "sneak": 0.3}.get(mode, 0.6), rate=random.uniform(0.92, 1.08))
        for _door in events.get("doors_opened", ()):
            self.audio.sfx("door_open", 0.6)
        for eid, name in events.get("enemy_states", {}).items():
            before = self._last_enemy_states.get(eid)
            if before != name:
                if name == "CHASE":
                    self.audio.sfx("zombie_growl", 1.0)
                    self.audio.sfx("heartbeat", 0.8)
                elif name == "ATTACK":
                    self.audio.sfx("zombie_attack", 1.0)
            self._last_enemy_states[eid] = name
        hunting = any(n in ("CHASE", "ATTACK") for n in events.get("enemy_states", {}).values())
        self._growl_timer -= dt
        if state.sim.enemies and self._growl_timer <= 0:
            self._growl_timer = random.uniform(5.0, 9.0)
            nearest = min(((e.x - state.sim.player.x) ** 2 + (e.y - state.sim.player.y) ** 2) ** 0.5 for e in state.sim.enemies)
            if nearest < 9:
                self.audio.sfx("zombie_growl", max(0.25, 1.0 - nearest / 10))
                self.audio.sfx("zombie_step", 0.4)
        if hunting:
            self._breath_timer -= dt
            if self._breath_timer <= 0:
                self._breath_timer = 4.0
                self.audio.sfx("breathing", 0.6)
        if state.solved > self._last_solved >= 0:
            self.audio.sfx("puzzle_success")
        self._last_solved = state.solved
        if state.messages and state.messages != self._last_messages:
            if self._last_messages:
                self.audio.sfx("ui_notify", 0.35)
            self._last_messages = list(state.messages)
        if state.sim.state.name == "CAUGHT" and getattr(self, "_caught_sounded", None) is not state.sim:
            self._caught_sounded = state.sim
            self.audio.sfx("transition_impact", 1.0)
            self.audio.sfx("alarm", 0.5)

    # ----- helpers for tests and tools ----------------------------------------------------------------------------
    def screenshot_image(self) -> PNMImage:
        self.graphicsEngine.renderFrame()
        self.graphicsEngine.renderFrame()
        image = PNMImage()
        self.win.getScreenshot(image)
        return image

    def destroy(self) -> None:
        self.audio.stop_all()
        super().destroy()
