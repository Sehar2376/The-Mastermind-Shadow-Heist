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

import math
import os
import random
import settings

from panda3d.core import Filename, NodePath, PNMImage, TextNode, TransparencyAttrib, WindowProperties, loadPrcFileData

from core.events import Action
from core.field_states import FieldState
from core.state_manager import StateManager
from story import voice_map
from ui import puzzle_ui, theme
from ui.assets import load_manifest, load_model
from ui.audio import AudioManager, cue_for_state
from ui.text_ui import TextUI, _available_words, render_state

_KEY_VECTORS = {"w": (0.0, -1.0), "s": (0.0, 1.0), "a": (-1.0, 0.0), "d": (1.0, 0.0),
                "arrow_up": (0.0, -1.0), "arrow_down": (0.0, 1.0), "arrow_left": (-1.0, 0.0), "arrow_right": (1.0, 0.0)}
_MAX_LINES = 26
_BUTTON_WORDS = ("ok", "back", "hint", "map", "lead", "resume", "restart", "clues", "reset", "finish", "undo")
TEXT_SCALE = 0.054       # body text: about 18 px at 720p, 27 px at 1080p
SMALL_SCALE = 0.046  # Delivery B update: larger, easier to read (was 0.040)
TITLE_SCALE = 0.085


def _configure(headless: bool, size: tuple[int, int]) -> None:
    audio = "p3openal_audio" if (not headless or os.environ.get("MASTERMIND_AUDIO") == "openal") else "null"
    loadPrcFileData("", f"win-size {size[0]} {size[1]}\nwindow-title Mastermind: Shadow Heist\naudio-library-name {audio}\n"
                        "sync-video 1\nframebuffer-multisample 1\nmultisamples 4\ntext-anisotropic-degree 4")
    if headless:
        # Delivery B: MASTERMIND_RENDERER=gl renders offscreen with real OpenGL (EGL; Mesa llvmpipe on servers), so the
        # shader pipeline (shadows, fog, PBR) can be tested and photographed without a screen. Default: the software
        # renderer the tests always used (fixed-function lighting only).
        display = "p3headlessgl" if os.environ.get("MASTERMIND_RENDERER") == "gl" else "p3tinydisplay"
        loadPrcFileData("", f"window-type offscreen\nload-display {display}\nframebuffer-multisample 0")


# Phase 4: in the 3D level there is no typing box, so instructions written for the text game are shown as the keys and
# buttons that really do it in the window (the text game keeps its own wording).
_WINDOW_WORDS = (
    ("Type clues to read it.", "Press J (journal) to read it."),
    ("Type pause again to resume.", "Press P or Esc (or RESUME) to go on."),
    ("Type pause to resume.", "Press P or Esc (or RESUME) to go on."),
    ("Type restart to try again, or back to leave.", "Press R (TRY AGAIN) or B (LEAVE THE LEVEL)."),
    ("Type restart to play again, or back to leave.", "Press R to play again or B to leave."),
    ("Type back to return to the menu.", "Press B to return to the menu."),
    ("type e to open the puzzle screen. There, type hint once, then type your answer",
     "press E at the terminal to open the puzzle. There, press ASK FOR A HINT once, then enter your answer"),
)


def _window_words(text: str) -> str:
    for old, new in _WINDOW_WORDS:
        text = text.replace(old, new)
    return text


def make_app(manager: StateManager, headless: bool = False, size: tuple[int, int] = (1280, 720),
             cinematics: bool | None = None) -> MastermindApp:
    """Build the application (opens the window, or an offscreen buffer when headless). `cinematics`: play the opening
    at start and the ending after THE END (default: in a real window only; tests call play_cinematic themselves)."""
    _configure(headless, size)
    app = MastermindApp(manager)
    app.headless = headless
    app.cinematics_enabled = (not headless) if cinematics is None else cinematics
    if getattr(manager, "campaign", None) is not None:
        manager.cinematic_tutorial = True  # Phase 2: a new player sees the animated tutorial (ui/tutorial.py)
    if app.cinematics_enabled and os.environ.get("MASTERMIND_SKIP_OPENING") != "1":
        # every launch (12 Dec 2026): the game's opening image, then the story trailer, then the How-to-Play
        # tutorial (its gameplay part: the trailer tells the story), then the main menu. SKIP goes on; a skip is
        # never remembered. (Until 12 Dec the opening flight played after the image; it no longer does at launch.)
        app.launch_sequence = True
        manager.play_tutorial_every_launch = True
        app.show_startup_image(lambda: app.play_trailer(app._trailer_done))
    return app


from direct.gui.DirectGui import DGG, DirectButton, DirectEntry, DirectFrame, DirectLabel, DirectSlider  # noqa: E402
from direct.gui.OnscreenImage import OnscreenImage  # noqa: E402
from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

from ui.field_view import BRIGHTNESS_LEVELS, CAMERA_NAMES, FIRST_PERSON, OVERHEAD, THIRD_PERSON, FieldView  # noqa: E402
from ui.horror_fx import DangerVignette, WarningBanner, hands_texture  # noqa: E402
from ui.howto_screen import HowToScreen, parse_guide  # noqa: E402
from ui.render_pipeline import Pipeline  # noqa: E402
from ui.map_view import MapView  # noqa: E402
from ui.menu_scene import MenuBackdrop  # noqa: E402
from ui.menus import MENU_MODES, MenuScreens  # noqa: E402

try:  # registers the .glb loader (panda3d-gltf); without it models fall back to placeholders
    import gltf  # noqa: F401
except ImportError:  # pragma: no cover
    pass

_BTN_COLOURS = ((0.20, 0.01, 0.02, 0.95), (0.62, 0.05, 0.06, 1), (0.36, 0.02, 0.03, 1), (0.12, 0.10, 0.10, 0.6))


class MastermindApp(MenuScreens, ShowBase):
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
        # Delivery B: real-time lighting, shadows and fog when the renderer runs shaders (fixed-function otherwise)
        self.pipeline = Pipeline(self)
        self.cinematic = None
        self.cinematics_enabled = False
        self.cinematics_played: list[str] = []
        self.view.pipeline = self.pipeline
        from ui import crash_guard
        self.view.brightness = max(0, min(4, int(crash_guard.load_pref("brightness", 2) or 0)))
        if self.pipeline.pbr is not None:
            self.view.set_brightness(self.view.brightness)
        self._mouse_look = False
        self._mouse_skip = True
        self.mouse_sensitivity = 0.12
        self.field_nodes: dict[str, NodePath] = {}
        self.professor_revealed = False
        self._built_for: FieldState | None = None
        self._screen_key: object = None
        self._buttons: list[DirectButton] = []
        self._howto = None  # the styled HOW TO PLAY guide while that screen is open (visual only)
        self._howto_key = None
        self.puzzle_iface = None  # Phase 4: the graphical control panel of the puzzle on screen
        self.autoplay = None  # Phase 4: the Auto-Play demo while it runs
        self._autoplay_nodes: list = []
        self._iface_state = None
        self._iface_cache: dict = {}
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
        self._settings_open = False
        self._settings_nodes: list = []
        self.auto_advance = True        # story lines move on by themselves when their voice ends
        self._voice_ident: object = None
        self._voice_started = False
        self._auto_wait = 0.0
        self.voice_log: list[tuple[str, str, bool]] = []
        self.doors_opened_count = 0
        from panda3d.core import ConfigVariableString
        self._real_audio = ConfigVariableString("audio-library-name", "null").getValue() != "null"
        self._build_gui()
        for key in list(_KEY_VECTORS) + ["lshift", "lcontrol", "lalt", "ralt"]:
            self.accept(key, self.press, [key])
            self.accept(key + "-up", self.release, [key])
        for key, action in (("p", Action.PAUSE), ("r", Action.FIELD_RESTART), ("b", Action.BACK)):
            self.accept(key, self._field_key, [action])
        self.accept("escape", self.escape)
        self.accept("e", self._use_key)
        self.accept(settings.STEALTH_KEY, self._hold_breath_key)
        self.accept(settings.HIDE_KEY, self._field_survival_key, ["hide"])
        # 11 Dec 2026 fix: Panda3D sends "control-c" / "shift-h" (not "c" / "h") while Ctrl or Shift is held, and C, H and
        # T are pressed while sneaking (Ctrl) or running (Shift), so they did nothing then. Same action for those events.
        for mod in ("shift-", "control-", "alt-", "shift-control-"):
            self.accept(mod + settings.STEALTH_KEY, self._hold_breath_key)
            self.accept(mod + settings.HIDE_KEY, self._field_survival_key, ["hide"])
            self.accept(mod + settings.TREAT_KEY, self._field_survival_key, ["treat"])  # 12 Dec 2026: T as well
        self.accept(settings.TREAT_KEY, self._field_survival_key, ["treat"])
        self.accept("f11", self._autoplay_pause_key)
        self.accept("f12", self.stop_autoplay)
        self.accept("space", self._advance_key)
        self.accept("enter", self._advance_key)
        self.accept("mouse1", self._advance_click)
        self.accept("v", self._camera_mode_key)
        self.accept("[", self._brightness_step, [-1])
        self.accept("]", self._brightness_step, [1])
        self.accept("f", self._flashlight_key)
        self.accept("q", self._turn_camera, [-45])
        self.accept("z", self._turn_camera, [45])
        self.accept("wheel_up", self._zoom, [0.88])
        for key in ("+", "=", "page_up"):  # zoom without a mouse wheel (laptops)
            self.accept(key, self._zoom, [0.85])
        for key in ("-", "page_down"):
            self.accept(key, self._zoom, [1.18])
        self.accept("wheel_down", self._zoom, [1.14])
        self.accept("f1", self._volume, ["music", -0.1])
        self.accept("f2", self._volume, ["music", 0.1])
        self.accept("f3", self._volume, ["sfx", -0.1])
        self.accept("f4", self._volume, ["sfx", 0.1])
        self.accept("f5", self._mute)
        self.accept("f6", self._volume, ["dialogue", -0.1])
        self.accept("f7", self._volume, ["dialogue", 0.1])
        self.accept("f8", self._volume, ["narration", -0.1])
        self.accept("f9", self._volume, ["narration", 0.1])
        self.accept("f10", self.toggle_settings)
        self.accept("m", self._toggle_map)
        self.accept("tab", self.toggle_game_menu)
        self.accept("j", self.toggle_journal)
        # one handler per page key (a second accept() on the same key replaces the first): the open Field Guide or
        # notebook turns its page, otherwise the key zooms, as before (8 Dec 2026)
        self.accept("page_down", self._page_key, [1])
        self.accept("page_up", self._page_key, [-1])
        self.accept("k", self.show_controls_help)  # Phase 1 upgrade: the controls and survival guide, any time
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
        # Delivery B: horror screen effects (presentation only)
        self.warning = WarningBanner(self.aspect2d, f.title)
        self.vignette = DangerVignette(self.render2d)
        self._warning_cooldown = 0.0
        bg = theme.load_texture(self.loader, "bg_main.png")
        self.backdrop = OnscreenImage(image=bg, parent=self.render2d) if bg is not None else None
        if self.backdrop is not None:
            self.backdrop.setBin("background", 0)
            self.backdrop.setDepthWrite(False)
        # Phase 4: the mission's group (lead + companions) behind present-day dialogue pages; own-work renders
        from ui.video_backdrop import VideoBackdrop
        self.video_bg = VideoBackdrop(self)  # Phase 2: the story video clips behind the story pages
        self._story_nodes: list = []
        self._story_fade = 1.0
        self.group_art = OnscreenImage(image=theme.load_texture(self.loader, "glow_red.png"), parent=self.aspect2d)
        self.group_art.setBin("background", 1)
        self.group_art.setDepthWrite(False)
        self.group_art.setTransparency(TransparencyAttrib.MAlpha)
        self.group_art.hide()
        self.group_art_name = ""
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
        self.controls = self._text(0.040, theme.TEXT, f.text)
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
        for node in (self.alert, self.prompt, self.controls, self.toast, self.brand):  # Phase 2: a box behind every HUD line
            self.text_box(node)
        self.doc_title.setBin("fixed", 31)
        self.doc_text.setBin("fixed", 31)
        self._click = self.audio._load("sfx", "ui_click")
        self._hover = self.audio._load("sfx", "ui_hover")
        self.map = MapView(self.aspect2d, f.text, f.title)
        self.disc_frame = DirectFrame(frameColor=(0.10, 0.07, 0.03, 0.95), frameSize=(-0.9, 0.9, -0.2, 0.2), parent=self.aspect2d)
        self.disc_frame.setBin("gui-popup", 20)
        self.disc_title = OnscreenText(text="", pos=(-0.84, 0.10), scale=0.06, fg=theme.AMBER, font=f.title,
                                       align=TextNode.ALeft, parent=self.disc_frame, mayChange=True)
        self.disc_text = OnscreenText(text="", pos=(-0.84, 0.01), scale=0.045, fg=theme.TEXT, font=f.text,
                                      align=TextNode.ALeft, parent=self.disc_frame, mayChange=True, wordwrap=1.68 / 0.045)
        self.disc_frame.hide()
        self._disc_time = 0.0
        self._notebook = None  # Phase 2: the clue notebook (ui/notebook.py) while it is open
        self._journal_nodes: list = []
        self._journal_tab = "CLUES"
        self._journal_open = False
        # Delivery A: the menu background, pop-ups, character cards and the survival HUD
        self.menu_bg = MenuBackdrop(self, lambda asset_id, fallback: load_model(self.loader, asset_id, fallback))
        self._popup_nodes: list = []
        self.popup_title = ""
        self.character_cards_shown: list[str] = []
        self._cards_done: set = set()
        self._char_card = None
        self.collection_body = None
        self.survival_advice_now = None
        self._build_survival_hud()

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
        for anim in getattr(self, "_band_anims", []):
            anim.finish()
        self._band_anims = []
        for b in self._buttons + getattr(self, "_frames", []):
            b.destroy()
        self._buttons = []
        self._frames = []  # Delivery A: menu panels and bars (not clickable, so not in _buttons)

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

    def _level_select_buttons(self, state, x: float, y: float, width: float) -> None:  # noqa: ANN001
        """Developer / test mode: the levels are drawn as tiles on the left (ui/dev_screens.py, click one); this
        column shows the chosen level and the START / PLAY AS / MODE / BACK buttons."""
        from ui.dev_screens import level_select_card
        chosen = state.entries[state.cursor]
        y2 = level_select_card(self, state, x, y, width)
        self._button(f"START LEVEL {chosen.code}  (M{chosen.mission_number})", self._send, x, y2, width, scale=0.042,
                     extra=["ok"])
        self._button(f"PLAY AS: {state.lead_name.upper()}  (switch)", self._send, x, y2 - 0.12, width, scale=0.038,
                     extra=["lead"])
        self._button("MODE: " + ("WALK THE MAP (3D)" if state.field_mode else "ROUTE PLANNING") + "  (switch)",
                     self._toggle_level_mode, x, y2 - 0.24, width, scale=0.036)
        self._button("BACK", self._send, x, y2 - 0.36, width, scale=0.042, extra=["back"])

    def chart_tab(self, key: str) -> None:
        """LOGIC AND TECHNOLOGY CHART: show tab `key` (CONNECTIONS or a category)."""
        self._chart_tab = key
        self.audio.sfx("ui_click", 0.6)
        self._screen_key = None
        self.refresh()

    def _chart_step(self, step: int) -> None:
        from ui.dev_screens import TABS
        keys = [k for k, _ in TABS]
        now = getattr(self, "_chart_tab", "connections")
        self.chart_tab(keys[(keys.index(now) + step) % len(keys)] if now in keys else keys[0])

    def _select_mission(self, number: int) -> None:
        state = self.manager.current
        index = state.first_level_of_mission(number) if hasattr(state, "first_level_of_mission") else None
        if index is not None:
            state.move_cursor_to(index)
            self.audio.sfx("ui_click", 0.7)
            self._screen_key = None
            self.refresh()

    def _select_level(self, index: int) -> None:
        state = self.manager.current
        if hasattr(state, "move_cursor_to") and state.move_cursor_to(index):
            self.audio.sfx("ui_click", 0.7)
            self._screen_key = None
            self.refresh()

    def _toggle_level_mode(self) -> None:
        state = self.manager.current
        if hasattr(state, "toggle_field_mode"):
            state.toggle_field_mode()
            self._screen_key = None
            self.refresh()

    # ----- input ----------------------------------------------------------------------------------------------
    def press(self, key: str) -> None:
        self.held.add(key)
        current = type(self.manager.current).__name__
        if current == "TechChartState" and key in ("arrow_left", "arrow_right"):  # the chart: change tab
            self._chart_step(1 if key == "arrow_right" else -1)
            return
        if current == "LevelSelectState" and key in ("arrow_left", "arrow_right", "arrow_up", "arrow_down"):
            state = self.manager.current
            step = {"arrow_up": -1, "arrow_down": 1, "arrow_left": -3, "arrow_right": 3}[key]
            self._select_level((state.cursor + step) % len(state.entries))
            return
        if self._guide_open() and key in ("arrow_left", "arrow_right"):  # the Field Guide: turn its pages
            self._guide.next() if key == "arrow_right" else self._guide.prev()
            return
        if self._mode == "collection" and key in ("arrow_left", "arrow_right", "a", "d"):  # Delivery A: browse tiles
            state = self.manager.current
            if hasattr(state, "select"):
                state.select(state.selected + (1 if key in ("arrow_right", "d") else -1))
                self.refresh()

    def _page_key(self, step: int) -> None:
        """Page Down / Page Up: the next or previous page of the Field Guide or notebook; otherwise zoom."""
        if self._guide_open():
            self._guide.next() if step > 0 else self._guide.prev()
        elif getattr(self, "_notebook", None) is not None:
            self._notebook.next_page() if step > 0 else self._notebook.prev_page()
        else:
            self._zoom(1.18 if step > 0 else 0.85)

    def release(self, key: str) -> None:
        self.held.discard(key)

    def move_vector(self) -> tuple[float, float]:
        dx = sum(_KEY_VECTORS[k][0] for k in self.held if k in _KEY_VECTORS)
        dy = sum(_KEY_VECTORS[k][1] for k in self.held if k in _KEY_VECTORS)
        if self.autoplay is not None and not getattr(self.autoplay, "paused", False):
            return dx, dy  # Auto-Play holds grid directions; the camera only watches (it turns behind the player)
        return self.view.screen_to_grid(dx, dy)

    def _update_horror_fx(self, state, dt: float) -> None:  # noqa: ANN001
        """WARNING banner timing and the heartbeat vignette (closer infected = faster, stronger pulse)."""
        self._warning_cooldown = max(0.0, self._warning_cooldown - dt)
        self.warning.update(dt)
        sim = state.sim
        danger = 0.0
        if sim.state.name == "RUNNING" and sim.in_hiding is None:
            for e in sim.enemies:
                if e.state.name in ("CHASE", "ATTACK"):
                    d = ((e.x - sim.player.x) ** 2 + (e.y - sim.player.y) ** 2) ** 0.5
                    danger = max(danger, max(0.25, 1.0 - d / 8.0))
        self.vignette.update(dt, danger, bool(sim.bleeding) and sim.state.name == "RUNNING",
                             enabled=self.view.scare_effects and self.autoplay is None)

    # ----- Delivery B: camera, flashlight, mouse look -------------------------------------------------------------
    def _camera_mode_key(self) -> None:
        if isinstance(self.manager.current, FieldState):
            mode = self.view.toggle_camera_mode()
            self.show_toast(f"CAMERA: {CAMERA_NAMES[mode]}   (V: next view, mouse wheel or + / -: zoom)", 3.0)

    def _flashlight_key(self) -> None:
        if isinstance(self.manager.current, FieldState):
            on = self.view.toggle_flashlight()
            self.audio.sfx("ui_click", 0.5)
            self.show_toast("FLASHLIGHT ON" if on else "FLASHLIGHT OFF", 1.5)

    def _look_allowed(self, state) -> bool:  # noqa: ANN001
        """Mouse look only while you walk a level: not paused, no puzzle, journal, map, paper, menu or pop-up open."""
        return (isinstance(state, FieldState) and self.view.camera_mode in (THIRD_PERSON, FIRST_PERSON)
                and self.autoplay is None
                and state.sim.state.name == "RUNNING" and not self._doc_open and not self._settings_open
                and not getattr(self, "_journal_open", False) and not getattr(self.map, "full", False)
                and not getattr(self, "_popup_nodes", []) and getattr(state, "open_puzzle", None) is None
                and not self._guide_open() and getattr(self, "_ach_screen", None) is None
                and self._mode == "field" and "lalt" not in self.held and "ralt" not in self.held)

    def _update_mouse_look(self, state) -> None:  # noqa: ANN001
        win = self.win
        if win is None or not hasattr(win, "movePointer") or not hasattr(win, "getPointer"):
            return  # offscreen (tests): no pointer
        want = self._look_allowed(state)
        if want != self._mouse_look:
            self._mouse_look = want
            self._mouse_skip = True
            props = WindowProperties()
            props.setCursorHidden(want)
            win.requestProperties(props)
        if not want:
            return
        cx, cy = win.getXSize() // 2, win.getYSize() // 2
        pointer = win.getPointer(0)
        if not self._mouse_skip and pointer.getInWindow():
            dx, dy = pointer.getX() - cx, pointer.getY() - cy
            if abs(dx) + abs(dy) < 400:  # a jump (window focus change) is ignored
                self.view.look(dx * self.mouse_sensitivity, dy * self.mouse_sensitivity * 0.8)
        win.movePointer(0, cx, cy)
        self._mouse_skip = False

    def _autoplay_camera(self, state, dt: float) -> None:  # noqa: ANN001
        """While Auto-Play walks, the third-person camera swings smoothly behind the player."""
        if self.autoplay is None or self.view.camera_mode == OVERHEAD or self.view.player is None \
                or getattr(self.autoplay, "camera_free", False):
            return
        want = (180.0 - self.view.player.root.getH()) % 360.0
        sim = state.sim
        px, py = sim.player.x, sim.player.y
        hunters = [e for e in sim.enemies if e.state.name in ("CHASE", "ATTACK", "SEARCH")
                   and math.hypot(e.x - px, e.y - py) < 10.0]
        view = self.view
        if hunters:  # demo update: during a hunt the camera turns and pulls back so the infected stays in the picture
            z = min(hunters, key=lambda e: math.hypot(e.x - px, e.y - py))
            heading = math.degrees(math.atan2(z.x - px, (z.y - py)))
            want = (180.0 - heading) % 360.0
            if not hasattr(self, "_ap_cam_saved"):
                self._ap_cam_saved = (view.tp_dist, view.tp_pitch)
            k = min(1.0, dt * 1.5)
            view.tp_dist += (4.2 - view.tp_dist) * k
            view.tp_pitch += (36.0 - view.tp_pitch) * k
        elif hasattr(self, "_ap_cam_saved"):  # the hunt is over: ease back to the normal view
            dist, pitch = self._ap_cam_saved
            k = min(1.0, dt * 1.0)
            view.tp_dist += (dist - view.tp_dist) * k
            view.tp_pitch += (pitch - view.tp_pitch) * k
            if abs(view.tp_dist - dist) < 0.02 and abs(view.tp_pitch - pitch) < 0.2:
                view.tp_dist, view.tp_pitch = dist, pitch
                del self._ap_cam_saved
        diff = (want - self.view.cam_yaw + 540.0) % 360.0 - 180.0
        self.view.cam_yaw = (self.view.cam_yaw + diff * min(1.0, dt * 2.5)) % 360.0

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

    def _save_notice(self) -> None:
        """Phase 4: say so on screen whenever the campaign save file is written (end of each story level)."""
        save = getattr(self.manager, "campaign_save", None)
        progress = getattr(save, "progress", None)
        key = (id(self.manager), progress)
        if getattr(self, "_last_save_key", None) is None or self._last_save_key[0] != id(self.manager):
            self._last_save_key = key
            return
        if key != self._last_save_key:
            self._last_save_key = key
            if progress is not None and self.autoplay is None:
                self.show_toast(f"PROGRESS SAVED  -  next: level {progress.next_level}", 4.0)

    def _field_survival_key(self, what: str) -> None:
        """H (hide / come out) and T (treat the bleeding) in the 3D level only, never while typing."""
        state = self.manager.current
        if not isinstance(state, FieldState) or self.entry["focus"] or self._doc_open:
            return
        hiding_before = state.sim.in_hiding is not None
        done = state.hide() if what == "hide" else state.treat()
        if done and self._achievements_count():
            if what == "treat":
                self.achievements.unlock("treat")
            elif not hiding_before:
                self.achievements.unlock("hide")
        self.audio.sfx("ui_click" if done else "ui_back", 0.6)
        self.show_toast(state.messages[-1].upper()[:90], 3.0)
        self.refresh()

    def _hold_breath_key(self) -> None:
        """C in the 3D level: hold your breath (stealth). Never while typing, never outside the level."""
        state = self.manager.current
        if not isinstance(state, FieldState) or self.entry["focus"] or self._doc_open:
            return
        hunted = any(e.state.name in ("CHASE", "ATTACK") for e in state.sim.enemies)
        started = state.hold_breath()
        if started and hunted and self._achievements_count():
            self.achievements.unlock("breath")
        self.audio.sfx("ui_click" if started else "ui_back", 0.6)
        self.show_toast(("HOLDING YOUR BREATH" if started else state.messages[-1]).upper()[:80], 3.0)
        self.refresh()

    def _field_key(self, action: Action) -> None:
        """P / R / B in the 3D level only, and never while text is being typed."""
        if self.entry["focus"] and not isinstance(self.manager.current, FieldState):
            return
        self.field_action(action)

    def escape(self) -> str:
        """Escape closes the TOPMOST thing only, and never presses anything behind it. Returns what it closed."""
        if self.skip_trailer():
            return "trailer"
        if self.skip_cinematic():
            return "cinematic"
        if getattr(self.autoplay, "is_tutorial", False):
            self.skip_tutorial()  # Phase 2: Escape skips the tutorial at any time
            return "tutorial"
        state = self.manager.current
        name = type(state).__name__
        if getattr(self, "_guide", None) is not None:
            self._guide.close()
            return "guide"
        if self._settings_open:
            self.toggle_settings()
            return "settings"
        if self.close_popup():
            return "popup"
        if getattr(self, "_ach_screen", None) is not None:  # Phase 2: the achievements list
            self._ach_screen.close()
            return "achievements"
        if self._journal_open:
            self._close_journal()
            return "journal"
        if isinstance(state, FieldState) and self.map.full:
            self._toggle_map()
            return "map"
        if self._doc_open:
            self._close_document()
            return "document"
        if name.startswith("Puzzle"):
            solved = getattr(getattr(state, "puzzle", None), "solved", False)
            self.submit("ok" if solved else "return")
            return "puzzle"
        if isinstance(state, FieldState):
            self.field_action(Action.PAUSE)
            return "pause"
        if name in ("SyndromeFileState", "TechChartState", "LevelSelectState", "ChapterSelectState",
                    "CharacterCollectionState"):
            self.state_back()
            return name
        return ""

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
        if self.continue_startup():
            return
        if self.skip_cinematic():
            return
        if getattr(self.autoplay, "is_tutorial", False):
            if self.autoplay.finished:
                self.skip_tutorial()  # the last card: Enter goes on to the main menu
            elif self.autoplay.phase == "intro":
                self.skip_story_intro()  # Enter during the story: on to the gameplay tutorial
            return  # the tutorial plays by itself; Enter does not press anything behind it
        if self._mode == "dialogue" and not self.entry["focus"]:
            self.next_page()
        elif self._mode == "intro" and not self._popup_nodes:
            self.submit("")
        elif self._mode == "briefing" and not self._popup_nodes and getattr(self, "_guide", None) is None:
            self._explore()  # Phase 1 upgrade: Enter on the briefing goes straight into the level

    def _advance_click(self) -> None:
        if self.continue_startup():
            return
        if self.skip_cinematic():
            return
        if self._mode == "dialogue" and self.mouseWatcherNode.hasMouse():
            y = self.mouseWatcherNode.getMouse().getY()
            if y > -0.8:  # clicks on the lower buttons are handled by the buttons themselves
                self.next_page()

    def _turn_camera(self, degrees: float) -> None:
        if isinstance(self.manager.current, FieldState):
            self.view.rotate_camera(degrees)

    def _zoom(self, factor: float) -> None:
        if isinstance(self.manager.current, FieldState) and self.map.full:
            self.map.zoom_by(1.0 / factor)  # Phase 2: the wheel zooms the open map, not the camera
            return
        if isinstance(self.manager.current, FieldState):
            before = self.view.camera_mode
            self.view.zoom(factor)
            if self.view.camera_mode != before:
                self.show_toast(f"CAMERA: {CAMERA_NAMES[self.view.camera_mode]}", 2.0)

    def _volume(self, which: str, delta: float) -> None:
        self.show_toast(self.audio.change_volume(which, delta))
        self.audio.sfx("ui_hover")

    def _mute(self) -> None:
        self.show_toast(self.audio.toggle_mute())

    # ----- sound settings (mouse) ----------------------------------------------------------------------------
    # ----- Phase 1 upgrade: the Field Guide (controls and survival rules, illustrated) -----------------------------
    def show_controls_help(self, page: int = 0) -> None:
        """Open the Field Guide (K, MENU -> CONTROLS, or by itself before a first-time player's first level)."""
        from ui.field_guide import FieldGuide
        if getattr(self, "_guide", None) is not None:
            return
        self.close_popup()
        self._guide = FieldGuide(self, self.aspect2d, page, on_close=self._guide_closed)  # the level waits meanwhile

    def _guide_closed(self) -> None:
        self._guide = None
        from ui import crash_guard
        crash_guard.save_pref("field_guide_seen", True)
        self._screen_key = None

    def _maybe_first_guide(self, state) -> None:  # noqa: ANN001
        """Before the very first level a player starts, show the Field Guide once (not during Auto-Play; not in the
        automatic tests, unless MASTERMIND_GUIDE=1)."""
        if self.autoplay is not None or getattr(self, "_guide", None) is not None or getattr(self, "_guide_checked", False):
            return
        self._guide_checked = True
        if getattr(self, "headless", False) and os.environ.get("MASTERMIND_GUIDE") != "1":
            return
        from ui import crash_guard
        if not crash_guard.load_pref("field_guide_seen", False):
            self.show_controls_help(0)

    def toggle_game_menu(self) -> None:
        """Phase 1 upgrade: the in-game MENU: every in-level option in one clear list, each with its key."""
        if self.popup_title == "MENU":
            self.close_popup()
            return
        state = self.manager.current
        if not isinstance(state, FieldState):
            return
        def run(fn, *args):  # noqa: ANN001, ANN202
            return lambda: (self.close_popup(), fn(*args))
        self.popup("MENU", ["Everything you can do in a level. The key in brackets does the same at any time."],
                   [("MAP  (M)", run(self._toggle_map)), ("JOURNAL / CLUES  (J)", run(self.toggle_journal)),
                    ("SOUND & SETTINGS", run(self.toggle_settings)), ("CAMERA VIEW  (V)", run(self._cycle_camera)),
                    ("CONTROLS  (K)", run(self.show_controls_help)), ("PAUSE  (P)", run(self.field_action, Action.PAUSE)),
                    ("CLOSE", self.close_popup)], columns=2)

    def _cycle_camera(self) -> None:
        self.view.toggle_camera_mode()
        self.show_toast(f"CAMERA: {CAMERA_NAMES[self.view.camera_mode]}", 2.0)

    def toggle_settings(self) -> None:
        """A panel with four volume sliders (music, effects, dialogue, narration), mute and auto-advance."""
        if self._settings_open:
            for n in self._settings_nodes:
                n.destroy() if hasattr(n, "destroy") else n.removeNode()
            self._settings_nodes = []
            self._settings_open = False
            if isinstance(self.manager.current, FieldState):
                self.manager.current.sim.resume() if self.manager.current.sim.state.name == "PAUSED" and \
                    getattr(self, "_paused_by_settings", False) else None
            self._paused_by_settings = False
            return
        self._settings_open = True
        state = self.manager.current
        self._paused_by_settings = False
        if isinstance(state, FieldState) and state.sim.state.name == "RUNNING":
            state.sim.pause()
            self._paused_by_settings = True
        self._settings_panel()

    # Phase 1 upgrade: one clear settings page in five labelled groups. Every control is a real, working button or
    # slider with a one-line explanation under it. The same controls and the same saved preferences as before.
    def _settings_panel(self) -> None:
        f = self.fonts
        a = self.aspect
        frame = DirectFrame(frameColor=(0.04, 0.0, 0.01, 1.0), frameSize=(-a, a, -1, 1),
                            parent=self.aspect2d, state=DGG.NORMAL)  # covers (and blocks clicks on) the screen behind
        frame.setBin("gui-popup", 80)  # above every menu label: nothing shows through
        self._settings_nodes.append(frame)
        DirectFrame(frameColor=(0.55, 0.04, 0.05, 1), frameSize=(-a, a, 0.80, 0.806), parent=frame)
        OnscreenText(text="SETTINGS", pos=(-a + 0.12, 0.85), scale=0.085, fg=theme.WHITE, font=f.title,
                     align=TextNode.ALeft, parent=frame)
        OnscreenText(text="Every change works at once and is kept for the next time you play.", pos=(-a + 0.62, 0.86),
                     scale=0.034, fg=theme.GREY_TEXT, font=f.text, align=TextNode.ALeft, parent=frame)
        close = DirectButton(text="CLOSE  (ESC)", text_font=f.title, text_scale=0.042, text_fg=theme.WHITE,
                             frameSize=(-0.20, 0.20, -0.04, 0.065), frameColor=_BTN_COLOURS, relief=DGG.FLAT,
                             pos=(a - 0.28, 0, 0.855), command=self.toggle_settings, parent=frame, clickSound=self._click)
        self._settings_nodes.append(close)
        col_w = min(1.15, a - 0.15)
        left, right = -a + 0.10, 0.06

        def group(title: str, hint: str, x: float, y: float) -> None:
            DirectFrame(frameColor=(0.55, 0.04, 0.05, 1), frameSize=(x, x + 0.008, y - 0.055, y + 0.03), parent=frame)
            OnscreenText(text=title, pos=(x + 0.03, y - 0.03), scale=0.052, fg=theme.WHITE, font=f.title,
                         align=TextNode.ALeft, parent=frame)
            OnscreenText(text=hint, pos=(x + 0.03 + len(title) * 0.034, y - 0.028), scale=0.030, fg=theme.GREY_TEXT,
                         font=f.text, align=TextNode.ALeft, parent=frame)

        def describe(text: str, x: float, y: float) -> None:
            OnscreenText(text=text, pos=(x, y), scale=0.031, fg=(0.80, 0.76, 0.74, 1), font=f.text, align=TextNode.ALeft,
                         parent=frame, wordwrap=(col_w - 0.05) / 0.031)

        def button(text: str, fn, x: float, y: float, width: float, extra=None) -> DirectButton:  # noqa: ANN001
            b = DirectButton(text=text, text_font=f.text, text_scale=0.040, text_fg=theme.WHITE, text_align=TextNode.ALeft,
                             text_pos=(0.03, -0.013), frameSize=(0, width, -0.04, 0.055), frameColor=_BTN_COLOURS,
                             relief=DGG.FLAT, pos=(x, 0, y), command=fn, extraArgs=extra or [], parent=frame,
                             clickSound=self._click, rolloverSound=self._hover)
            self._settings_nodes.append(b)
            return b

        self.settings_sliders = {}

        def slider(label: str, chan: str, x: float, y: float, note: str) -> None:
            OnscreenText(text=label, pos=(x, y - 0.012), scale=0.042, fg=theme.WHITE, font=f.text, align=TextNode.ALeft,
                         parent=frame)
            val = OnscreenText(text=f"{round(self.audio.get_volume(chan) * 100)}%", pos=(x + col_w - 0.02, y - 0.012),
                               scale=0.042, fg=theme.RED_TEXT, font=f.title, align=TextNode.ARight, parent=frame,
                               mayChange=True)
            sl = DirectSlider(range=(0, 1), value=self.audio.get_volume(chan), pageSize=0.1, scale=0.30,
                              pos=(x + col_w * 0.62, 0, y), parent=frame, thumb_frameColor=(0.85, 0.1, 0.1, 1),
                              frameColor=(0.25, 0.05, 0.06, 1), thumb_relief=DGG.FLAT)
            sl["command"] = self._slider_moved
            sl["extraArgs"] = [chan, sl, val]
            self.settings_sliders[chan] = sl
            describe(note, x, y - 0.06)

        # ---- left column: SOUND and VOICE
        y = 0.66
        group("SOUND", "what you hear", left, y)
        slider("Music", "music", left, y - 0.13, "The background music of menus, levels and the ending.")
        slider("Sound effects", "sfx", left, y - 0.26, "Footsteps, doors, zombies, alarms, puzzle sounds.")
        button("MUTE: ON" if self.audio.muted else "MUTE: OFF", self._mute_button, left, y - 0.375, 0.50)
        describe("Turns every sound off or on at once (F5 key).", left + 0.55, y - 0.385)
        y = 0.12
        group("VOICE", "the characters and the narrator", left, y)
        slider("Dialogue (characters)", "dialogue", left, y - 0.13, "The voices of Emma, Ryan and the others.")
        slider("Narration (narrator)", "narration", left, y - 0.26, "The narrator who reads the story screens.")
        button("AUTO-ADVANCE: ON" if self.auto_advance else "AUTO-ADVANCE: OFF", self._auto_button, left, y - 0.375, 0.50)
        describe("ON: the story moves to the next line by itself. OFF: press SPACE / click.", left + 0.55, y - 0.385)
        # ---- right column: DISPLAY, SURVIVAL MODE, ADVANCED
        y = 0.66
        group("DISPLAY", "what you see", right, y)
        level = self.view.brightness
        bar = "#" * (level + 1) + "-" * (BRIGHTNESS_LEVELS - 1 - level)
        b = button(f"BRIGHTNESS: {bar}  ( [ / ] )", self._brightness_step, right, y - 0.12, col_w * 0.75, [1])
        self.brightness_button = b
        describe(f"Level {level + 1} of {BRIGHTNESS_LEVELS}. Click to make the levels lighter (it wraps round to the "
                 "darkest). In a level: [ darker, ] lighter.", right, y - 0.19)
        self.camera_button = button("CAMERA: " + CAMERA_NAMES[self.view.camera_mode], self._camera_button, right,
                                    y - 0.30, col_w * 0.75)
        describe("Third person (behind you), Eagle Eye (from above, the whole room) or first person. V in a level.",
                 right, y - 0.37)
        y = 0.12
        group("SURVIVAL MODE", "help while you play", right, y)
        on = FieldState.assistant_enabled
        self.assistant_button = button("SURVIVAL ASSISTANT: ON" if on else "SURVIVAL ASSISTANT: OFF",
                                       self._assistant_button, right, y - 0.12, col_w * 0.75)
        describe("Short advice on screen when the infected are near (hide, hold your breath, treat a wound). It "
                 "never moves you.", right, y - 0.19)
        self.scare_button = button("SCARE EFFECTS: " + ("ON" if self.view.scare_effects else "OFF"),
                                   self._scare_button, right, y - 0.30, col_w * 0.75)
        describe("Sudden apparitions and screen shakes. Turn OFF for a calmer game.", right, y - 0.37)
        y = -0.42
        group("ADVANCED", "graphics", right, y)
        from ui import crash_guard
        safe = crash_guard.safe_mode_saved()
        self.graphics_button = button("GRAPHICS: SAFE MODE (restart to apply)" if safe else "GRAPHICS: FULL (shadows, fog)",
                                      self._graphics_button, right, y - 0.12, col_w * 0.75)
        describe(f"SAFE MODE uses simpler graphics for older computers. Now: {self.pipeline.reason}", right, y - 0.19)

    def _graphics_button(self) -> None:
        from ui import crash_guard
        crash_guard.set_safe_mode(not crash_guard.safe_mode_saved())
        self.show_toast("Graphics mode changes the next time the game starts.", 4.0)
        self.toggle_settings()
        self.toggle_settings()

    def _report_model_problems(self) -> None:
        """If the approved 3D models could not load (the player then looks like a yellow ball placeholder), say why
        once, so it can be fixed (usually: panda3d-gltf not installed in the Python that runs the game)."""
        from ui import assets as _assets
        if getattr(self, "_models_reported", False) or self.view.player_is_model:
            return  # only when the player really is the placeholder
        self._models_reported = True
        problems = _assets.LOAD_PROBLEMS[:4] or ["the player model could not be loaded"]
        try:
            import gltf  # noqa: F401
            gltf_ok = "panda3d-gltf is installed"
        except ImportError:
            gltf_ok = "panda3d-gltf is NOT installed in this Python: run RUN_GAME_3D.bat (it installs it)"
        from ui import crash_guard
        crash_guard._write(crash_guard.ERROR_FILE, "3D MODELS DID NOT LOAD\n" + gltf_ok + "\n" + "\n".join(_assets.LOAD_PROBLEMS))
        self.popup("3D MODELS DID NOT LOAD", [gltf_ok] + [p[:110] for p in problems] +
                   [f"Saved to: {crash_guard.ERROR_FILE}"], [("OK", self.close_popup)])

    def _brightness_step(self, delta: int) -> None:
        """Settings button (cycles up, wraps to the darkest) and the [ ] keys. Kept for the next start."""
        from ui import crash_guard
        level = self.view.brightness + delta
        if delta > 0 and level >= BRIGHTNESS_LEVELS and self._settings_open:
            level = 0
        level = self.view.set_brightness(level)
        crash_guard.save_pref("brightness", level)
        if self._settings_open:
            self.toggle_settings()
            self.toggle_settings()
        else:
            self.show_toast(f"BRIGHTNESS {level + 1} / {BRIGHTNESS_LEVELS}", 1.5)

    def _camera_button(self) -> None:
        self.view.toggle_camera_mode()
        self.toggle_settings()
        self.toggle_settings()

    def _scare_button(self) -> None:
        self.view.scare_effects = not self.view.scare_effects
        self.toggle_settings()
        self.toggle_settings()

    def _assistant_button(self) -> None:
        FieldState.assistant_enabled = not FieldState.assistant_enabled
        self.toggle_settings()
        self.toggle_settings()

    def _slider_moved(self, chan: str, slider, label) -> None:  # noqa: ANN001
        value = float(slider["value"])
        self.audio.set_volume(chan, value)
        label.setText(f"{round(value * 100)}%")

    def _mute_button(self) -> None:
        self.audio.toggle_mute()
        self.toggle_settings()
        self.toggle_settings()

    def _auto_button(self) -> None:
        self.auto_advance = not self.auto_advance
        self._screen_key = None
        self.toggle_settings()
        self.toggle_settings()

    def show_toast(self, text: str, seconds: float = 2.5) -> None:
        self.toast.setText(text)
        self._toast_time = seconds

    def submit(self, text: str) -> None:
        """A line typed in the box (or a button) goes to the same command interpreter the terminal game uses."""
        self.entry.enterText("")
        state_before = self.manager.current
        word = text.strip().lower()
        if self._mode == "dialogue" and word == "" and type(state_before).__name__ == "CutsceneState":
            from ui import story_pages
            pages = story_pages.paginate(list(state_before.lines)) if state_before.lines else [[[0]]]
            if story_pages.page_of(pages, self._dlg_index) < len(pages) - 1:
                self.next_page()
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
            if self._achievements_count():
                board, room = getattr(state, "board", None), getattr(state, "room", None)
                hints = board.hint_level(room) if board is not None and room is not None else 0
                self.achievements.puzzle_solved(puzzle.puzzle_id, hints)
            if self.autoplay is None or getattr(self.autoplay, "is_tutorial", False):
                from ui.transitions import SolvedStamp
                self._stamp_fx = SolvedStamp(self, puzzle.title)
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
        if self._update_startup(dt):
            return  # final update: the startup image is on screen
        if self._update_trailer(dt):
            return  # 12 Dec 2026: the story trailer is on screen
        if self.autoplay is None and type(self.manager.current).__name__ == "TutorialState" and self.cinematic is None:
            self.start_tutorial()  # Phase 2: a new player (or WATCH TUTORIAL): the animated tutorial starts
        if getattr(self.autoplay, "is_tutorial", False):
            self.autoplay.step(dt)
            if self._tutorial_overlay is not None:
                self._tutorial_overlay.update(dt)
        elif self.autoplay is not None:
            self.autoplay.step(dt)
            if self.autoplay.finished:
                if self.autoplay.level is None:
                    self.stop_autoplay()  # the whole story: back to the menu, as before
                elif not getattr(self.autoplay, "_finish_shown", False):
                    self.autoplay._finish_shown = True  # one level: stay, offer REPLAY / OTHER LEVEL / EXIT
                    self._autoplay_overlay()
        state = self.manager.current
        self._auto_close_solved_puzzle(state, dt)
        state = self.manager.current
        if isinstance(state, FieldState):
            self._update_mouse_look(state)
            self._autoplay_camera(state, dt)
            if not self._doc_open and getattr(self, "_guide", None) is None:  # the Field Guide holds the level still
                state.tick(dt, self.move_vector(), self.move_mode())
            self._watch_level_clear(state)
            self.refresh(light=True, dt=dt)
            self._update_horror_fx(state, dt)
        elif self._mouse_look:
            self._update_mouse_look(state)
        self.audio.update(dt)
        if self.cinematic is not None:
            self.cinematic.update(dt)
        self.menu_bg.update(dt)
        if self._howto is not None:
            self._howto.update(dt)
        if getattr(self, "_guide", None) is not None:
            self._guide.update(dt)
        self._animate_intro(dt)
        self._animate_collection(dt)
        self._animate_character_card(dt)
        if getattr(self, "_story_fade", 1.0) < 1.0:  # Phase 2: a new story page fades in
            self._story_fade = min(1.0, self._story_fade + dt * 3.0)
            for n in getattr(self, "_story_nodes", []):
                n.setAlphaScale(self._story_fade)
        if self.video_bg is not None:
            self.video_bg.update(dt)
        if getattr(self, "_card_fx", None) is not None:
            self._card_fx.update(dt)
        if getattr(self, "_stamp_fx", None) is not None and not self._stamp_fx.update(dt):
            self._stamp_fx = None
        self._update_achievement_toasts(dt)
        if getattr(self, "_clear_fx", None) is not None and not self._clear_fx.update(dt):
            self._clear_fx = None
            self._voice_ident = None  # the story voice waited for the transition: it starts now
            self._screen_key = None
        if self._mode == "dialogue" and self._real_audio and not self._settings_open and self.autoplay is None:
            state_now = self.manager.current
            if type(state_now).__name__ == "CutsceneState" and not self.audio.voice_playing():
                from ui import story_pages
                lines_now = list(state_now.lines)
                line = lines_now[self._dlg_index] if 0 <= self._dlg_index < len(lines_now) else None
                wait = 0.6 if self._voice_started else 1.5 + len(getattr(line, "text", "")) / 16.0
                pages = story_pages.paginate(lines_now) if lines_now else [[[0]]]
                k = story_pages.page_of(pages, self._dlg_index)
                within = self._dlg_index < story_pages.last_line(pages, k)
                if within or self.auto_advance:  # the page's lines are read one after another; then AUTO turns it
                    self._auto_wait += dt
                    if self._auto_wait >= (wait if within else wait + 0.8):
                        self._auto_wait = 0.0
                        self.next_line() if within else self.next_page()
        if self._disc_time > 0:
            self._disc_time -= dt
            if self._disc_time <= 0:
                self.disc_frame.hide()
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
        self.pipeline.update()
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

    # ----- Delivery B: the opening and ending cinematics ---------------------------------------------------------
    def play_cinematic(self, kind: str) -> None:
        """Play the opening or the ending over everything (skippable). The game state does not change meanwhile."""
        from ui.cinematics import Cinematic
        if self.cinematic is not None:
            self.cinematic.finish()
        if kind == "opening":
            campaign = self.manager.campaign
            lines = (getattr(campaign, "title", "MASTERMIND: SHADOW HEIST"), getattr(campaign, "tagline", ""))
        else:
            lines = ("HUMANITY HAS FALLEN.", "THE END.")  # the story's own last words (Project Erebos)
        self._cine_saved_mode = self._mode
        self._enter_mode("cinematic")
        self.menu_bg.hide()
        self.scene.hide()
        self.cinematic = Cinematic(self, kind, self.fonts.title, lines, on_done=self._cinematic_done)
        self.cinematics_played.append(kind)
        self.audio.sfx("transition_impact", 0.9)

    def _cinematic_done(self) -> None:
        self.cinematic = None
        self._mode = ""
        self._screen_key = None
        self.refresh()
        if getattr(self, "launch_sequence", False):  # final update: the launch goes on to the How-to-Play tutorial
            self.launch_sequence = False
            if type(self.manager.current).__name__ == "WelcomeState" and self.manager.campaign is not None:
                self.submit("")

    STARTUP_IMAGE = "startup_image.jpg"
    STARTUP_SECONDS = 5.0       # shown this long by itself
    STARTUP_MIN_SECONDS = 2.0   # Enter / Space / a click continue only after this (the image is never skipped)

    def show_startup_image(self, then) -> None:  # noqa: ANN001
        """Final update (11 Dec 2026): the game's own opening image, full screen, on every launch, before anything
        else. It fades in, stays, and fades out; then `then()` runs (the opening and the tutorial follow)."""
        tex = theme.load_texture(self.loader, self.STARTUP_IMAGE)
        if tex is None:
            then()
            return
        a = self.aspect
        iw, ih = tex.getOrigFileXSize() or 16, tex.getOrigFileYSize() or 9
        half_w = max(a, iw / ih)  # cover the screen, keep the proportions
        black = DirectFrame(frameColor=(0, 0, 0, 1), frameSize=(-3, 3, -1.2, 1.2), parent=self.aspect2d)
        img = OnscreenImage(image=tex, scale=(half_w, 1, half_w * ih / iw), parent=self.aspect2d)
        img.setTransparency(TransparencyAttrib.MAlpha)
        for n in (black, img):
            n.setBin("gui-popup", 300)
        img.setBin("gui-popup", 301)
        img.setAlphaScale(0.0)
        self._startup = {"nodes": [black, img], "img": img, "t": 0.0, "then": then, "leaving": False}
        self.audio.sfx("transition_riser", 0.7)

    def _update_startup(self, dt: float) -> bool:
        """Advance the startup image. True while it is showing (the rest of the frame waits)."""
        st = getattr(self, "_startup", None)
        if st is None:
            return False
        st["t"] += dt
        t = st["t"]
        if st["leaving"]:
            st["fade"] = st.get("fade", 1.0) - dt / 0.6
            st["img"].setAlphaScale(max(0.0, st["fade"]))
            if st["fade"] <= 0.0:
                for n in st["nodes"]:
                    n.destroy() if hasattr(n, "destroy") else n.removeNode()
                self._startup = None
                st["then"]()
            return True
        st["img"].setAlphaScale(min(1.0, t / 0.8))
        if t >= self.STARTUP_SECONDS:
            st["leaving"] = True
        return True

    # ----- the story trailer at launch (12 Dec 2026) -----------------------------------------------------------------
    TRAILER = "trailer.mp4"

    def play_trailer(self, then) -> None:  # noqa: ANN001
        """The story trailer (assets/video/trailer.mp4, 80 s, with its sound) full screen, after the opening image.
        SKIP TRAILER, Enter, Space, Escape or a click go on; at the end (or if the file cannot play) `then()` runs."""
        from pathlib import Path
        from panda3d.core import CardMaker, Filename, MovieTexture, TextureStage
        path = Path(__file__).resolve().parents[1] / "assets" / "video" / self.TRAILER
        tex = MovieTexture("trailer")
        if not path.is_file() or not tex.read(Filename.fromOsSpecific(str(path))):
            then()
            return
        black = DirectFrame(frameColor=(0, 0, 0, 1), frameSize=(-3, 3, -1.2, 1.2), parent=self.aspect2d)
        black.setBin("gui-popup", 300)
        cm = CardMaker("trailer")
        cm.setFrame(-1, 1, -1, 1)
        card = self.render2d.attachNewNode(cm.generate())
        card.setTexture(tex)
        card.setTexScale(TextureStage.getDefault(), tex.getTexScale())
        card.setBin("gui-popup", 301)
        card.setDepthTest(False)
        card.setDepthWrite(False)
        a = self.aspect
        skip = DirectButton(text="SKIP TRAILER", text_font=self.fonts.title, text_scale=0.042,
                            text_fg=theme.WHITE, frameColor=((0.30, 0.03, 0.05, 0.85), (0.60, 0.06, 0.08, 0.95),
                                                             (0.45, 0.05, 0.06, 0.95), (0.3, 0.1, 0.1, 0.6)),
                            frameSize=(-0.22, 0.22, -0.035, 0.065), relief=DGG.FLAT, pos=(a - 0.30, 0, -0.90),
                            command=self.skip_trailer, parent=self.aspect2d, clickSound=self._click)
        skip.setBin("gui-popup", 302)
        sound = None
        try:
            sound = self.loader.loadSfx(Filename.fromOsSpecific(str(path)))
        except Exception:  # noqa: BLE001 - no sound for this file: the picture still plays
            sound = None
        if sound is not None and sound.length() > 0:
            tex.synchronizeTo(sound)
            sound.setVolume(0.0 if self.audio.muted else max(self.audio.music_volume, self.audio.narration_volume))
            sound.play()
        else:
            sound = None
            tex.restart()  # from the first frame
        self.audio.play_music(None)  # no menu music under the trailer
        self._trailer = {"tex": tex, "sound": sound, "nodes": [black, card, skip], "t": 0.0, "then": then,
                         "length": tex.getVideoLength()}

    def _update_trailer(self, dt: float) -> bool:
        """True while the trailer is on screen (the rest of the frame waits)."""
        tr = getattr(self, "_trailer", None)
        if tr is None:
            return False
        tr["t"] += dt
        self.audio.update(dt)  # music fades keep running while the rest of the frame waits
        from panda3d.core import AudioSound
        sound, tex = tr["sound"], tr["tex"]
        ended = (sound.status() != AudioSound.PLAYING and tr["t"] > 1.0) if sound is not None \
            else tex.getTime() >= tr["length"] - 0.05
        if ended or tr["t"] > tr["length"] + 3.0:
            self.skip_trailer()
        return True

    def skip_trailer(self) -> bool:
        """End the trailer now (SKIP TRAILER, Enter, Space, Escape, a click) and go on. False if it is not playing."""
        tr = getattr(self, "_trailer", None)
        if tr is None:
            return False
        self._trailer = None
        if tr["sound"] is not None:
            tr["sound"].stop()
        tr["tex"].stop()
        for n in tr["nodes"]:
            n.destroy() if hasattr(n, "destroy") else n.removeNode()
        tr["then"]()
        return True

    def _trailer_done(self) -> None:
        """After the trailer at launch: the How-to-Play tutorial (gameplay part; the trailer told the story)."""
        if getattr(self, "launch_sequence", False):
            self.launch_sequence = False
            self._tutorial_without_story = True
            self._screen_key = None
            self.refresh()
            if type(self.manager.current).__name__ == "WelcomeState" and self.manager.campaign is not None:
                self.submit("")

    def continue_startup(self) -> bool:
        """Enter / Space / a click on the startup image: go on (only after STARTUP_MIN_SECONDS); on the trailer: skip it."""
        if self.skip_trailer():
            return True
        st = getattr(self, "_startup", None)
        if st is None:
            return False
        if st["t"] >= self.STARTUP_MIN_SECONDS:
            st["leaving"] = True
        return True

    def skip_cinematic(self) -> bool:
        if self.cinematic is None:
            return False
        self.cinematic.skip_now()
        return True

    def refresh(self, light: bool = False, dt: float = 0.0) -> None:
        """Show the right thing for the current state: the 3D scene with a HUD, or a 2D screen."""
        self.manager.apply_pending()
        if self.cinematic is not None:
            return  # a cinematic covers the screen; the state is drawn again when it ends
        state = self.manager.current
        if (self.cinematics_enabled and type(state).__name__ == "HeadquartersState"
                and getattr(self.manager, "story_finished", False) and "ending" not in self.cinematics_played):
            self.play_cinematic("ending")  # THE END has just been reached: the world falls, then the main menu
            return
        self._transition(state)
        in_field = isinstance(state, FieldState)
        if self._howto is not None and type(state).__name__ != "InstructionsState":
            self._drop_howto()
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
                self._report_model_problems()
                self._maybe_first_guide(state)
                self._last_enemy_states = {}
                self._last_solved = state.solved
                self._close_document()
            events = self.view.update(state, dt, any(k in _KEY_VECTORS for k in self.held), self.move_mode())
            self._field_sounds(state, events, dt)
            self._field_hud(state)
            self._survival_hud(state)
            self._threat_hud(state)
            self._goal_hud(state)
            self.map.documents = self.view.documents
            fx, fy = state.sim.player.facing if getattr(state.sim.player, "facing", None) else (0.0, -1.0)
            self.map.cam_yaw = self.view.cam_yaw if self.view.camera_mode != OVERHEAD else 0.0
            self.map.update(state, math.degrees(math.atan2(-fx, -fy)), self.aspect)
            if self.map.full:  # Phase 2: nothing of the HUD shows through the open map
                for n in ("goal_text", "goal_arrow", "blood_back", "blood_fill", "blood_text", "threat_text",
                          "threat_arrow", "room_banner", "assist_text", "controls"):
                    node = getattr(self, n, None)
                    if node is not None:
                        node.hide()
            self._collect_discoveries(state)
            self.console.setText("")
        else:
            self.scene.hide()
            self._built_for = None
            self.hud.setText("")
            self._screen(state)
        self._update_mode_chip(state, in_field)
        self.audio.play_music(self._cue(state))
        self._save_notice()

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
              "text": ("panel", "panel_rule", "heading", "console", "entry", "entry_label"),
              "dialogue": ("heading", "console", "dialogue_box", "dialogue_rule", "portrait", "portrait_frame", "portrait_name"),
              "lead": ("heading",),
              "puzzle": ("panel", "panel_rule", "heading", "console", "entry", "entry_label"),
              "paper": ("heading",),
              "card": ("heading", "console", "portrait_name"),
              "intro": (), "menu": (), "chapters": (), "collection": ()}

    def _enter_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        if self._mode == "card" and getattr(self, "_card_fx", None) is not None:
            self._card_fx.destroy()
            self._card_fx = None
        if self._mode == "dialogue":
            self.audio.stop_voice()
            self._voice_ident = None
            self.group_art.hide()
            self.group_art_name = ""
            self._clear_story()
            self._story_key = None
            if self.video_bg is not None:
                self.video_bg.hide()
        if self._mode == "paper" or mode == "paper":
            for node in (self.doc_frame, self.doc_title, self.doc_text):
                node.hide()
            self.doc_frame["frameColor"] = (0.09, 0.07, 0.06, 0.97)
            self.doc_title["fg"] = (0.95, 0.85, 0.75, 1)
            self.doc_text["fg"] = (0.93, 0.90, 0.85, 1)
        self.portrait_name["font"] = self.fonts.title
        self.portrait_name["fg"] = theme.RED
        self.console["fg"] = theme.TEXT
        self.map.show() if mode == "field" else self.map.hide()
        if mode != "field":
            self.disc_frame.hide()
            self._disc_time = 0.0
            if self._journal_open:
                self.toggle_journal()
        self._mode = mode
        shown = self._SHOWN.get(mode, ())
        for name in self._ALL:
            node = getattr(self, name)
            node.show() if name in shown else node.hide()
        self._clear_buttons()
        self._clear_cards()
        self._screen_key = None
        if self.backdrop is not None:
            self.backdrop.hide() if mode in ("field", "cinematic") or mode in MENU_MODES else self.backdrop.show()
        self.menu_bg.show() if mode in MENU_MODES else self.menu_bg.hide()
        if mode != "collection":
            self._collection_clear_model()
        if mode != "field":
            self._hide_survival_hud()
            self.close_popup()
            self.warning.time = 0.0
            self.warning.root.hide()
            self.vignette.update(10.0, 0.0, False, enabled=False)
        if mode == "field" or mode in MENU_MODES:
            self._hide_character_card()  # a "new character" card belongs to the story pages only
        self.entry["focus"] = 1 if mode in ("puzzle", "text") else 0
        a = self.aspect
        self.brand.setPos(-a + 0.06, 0.92)
        self.toast.setPos(a - 0.06, 0.92)
        self.controls.setPos(-a + 0.06, -0.965)
        self.brand.show() if mode not in ("field", "briefing") and mode not in MENU_MODES else self.brand.hide()
        self.controls.show() if mode == "field" and not getattr(self.autoplay, "is_tutorial", False) \
            else self.controls.hide()  # Phase 2: the key line belongs to the 3D level only
        if mode != "field":
            self.alert.setText("")
            self.prompt.setText("")
            self.controls.setText("F1/F2 music   F3/F4 effects   F6/F7 dialogue   F8/F9 narration   F5 mute   F10 sound panel")

    def _screen(self, state) -> None:  # noqa: ANN001
        name = type(state).__name__ if state is not None else ""
        scene = getattr(state, "scene", None)
        if name == "WelcomeState":
            self._intro_screen(state)
        elif name == "HeadquartersState":
            self._main_menu_screen(state)
        elif name == "ChapterSelectState":
            self._chapter_screen(state)
        elif name == "CharacterCollectionState":
            self._collection_screen(state)
        elif name == "LeadSelectionState":
            self._lead_screen(state)
        elif name == "CutsceneState" and getattr(scene, "panel", "") != "syndrome" and (
                getattr(scene, "kind", "scene") in ("scene", "flashback")
                or (scene.kind == "document" and any(getattr(x, "who", "") for x in state.lines))):
            self._dialogue_screen(state)
        elif name == "CutsceneState" and getattr(scene, "kind", "") == "document" and getattr(scene, "panel", "") != "syndrome":
            self._paper_screen(state)
        elif name == "CutsceneState" and getattr(scene, "kind", "") == "card":
            self._card_screen(state)
        elif name.startswith("Puzzle"):
            self._puzzle_screen(state)
        elif name == "MissionBriefingState" and getattr(self.manager, "session", None) is not None:
            self._briefing_screen(state)  # Phase 1 upgrade: a picture page with one way into the 3D level
        else:
            self._text_screen(state)

    def _paper_screen(self, state) -> None:  # noqa: ANN001
        """A record or file: shown as a sheet of paper (the words are exactly the story's)."""
        self._enter_mode("paper")
        a = self.aspect
        self._set_backdrop("bg_puzzle.png")
        half = min(1.15, a - 0.25)
        title = state.title.upper()
        self.heading.setText("DOCUMENT")
        self.heading.setScale(0.07)
        self.heading.setPos(-a + 0.06, 0.79)
        self.doc_title.setText(title)
        self.doc_title.setScale(min(0.07, (2 * half - 0.2) / max(1, len(title) * 0.42)))
        self.doc_title.setPos(-half + 0.10, 0.60)
        self.doc_title["fg"] = (0.30, 0.05, 0.05, 1)
        self.doc_text["fg"] = (0.10, 0.08, 0.07, 1)
        self.doc_text["font"] = self.fonts.text
        body = "\n".join(line.text if not line.who else f"{line.who}: {line.text}" for line in state.lines)
        size = 0.05
        while True:
            self.doc_text.setScale(size)
            self.doc_text["wordwrap"] = (2 * half - 0.20) / size
            self.doc_text.setText(body)
            rows = self.doc_text.textNode.getNumRows()
            if rows * size * self.doc_text.textNode.getLineHeight() <= 1.30 or size <= 0.034:
                break
            size -= 0.002
        self.doc_text.setPos(-half + 0.10, 0.48)
        self._journal_add("DOCUMENTS", "Document", state.title + ": " + body.replace("\n", " ")[:400])
        self.doc_frame["frameColor"] = (0.86, 0.82, 0.72, 0.98)
        self.doc_frame["frameSize"] = (-half, half, -0.86, 0.72)
        for node in (self.doc_frame, self.doc_title, self.doc_text):
            node.show()
        key = ("paper", id(state), getattr(state, "_index", 0), round(a, 2))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            self._button("CONTINUE  >>", self._send, a - 0.62, -0.88, 0.55, scale=0.05, extra=["ok"])
            self._button("SOUND", self.toggle_settings, a - 0.40, 0.88, 0.34, scale=0.04)

    def _card_screen(self, state) -> None:  # noqa: ANN001
        """A title card (mission start, mission result, FLASHBACK): Phase 2: a full black screen, the title grows in,
        a red rule sweeps out under it and the words below fade in (ui/transitions.py). Nothing shows through."""
        from ui.transitions import TitleTransition
        self._enter_mode("card")
        self._dlg_index = 0  # a card is one line: no index from the scene before survives it (8 Dec 2026 crash fix)
        self._dlg_key = None
        a = self.aspect
        scene = state.scene
        label = getattr(scene, "label", "") or "MISSION"
        title = state.title.upper()
        rest = [line.text for line in state.lines if line.text]
        self.heading.setText("")
        self.console.setText(title)  # for tests and screen readers (the card below is what is drawn)
        self.console.hide()
        self.portrait_name.setText("\n".join(rest))
        self.portrait_name.hide()
        key = ("card", id(state), getattr(state, "_index", 0), round(a, 2))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            if getattr(self, "_card_fx", None) is not None:
                self._card_fx.destroy()
            done = "COMPLETED" in title
            kicker = "MISSION COMPLETE" if done else label
            self._card_fx = TitleTransition(self, kicker, title, rest, seconds=None,
                                            accent=theme.AMBER if done else theme.RED, sort=40)
            self._button("CONTINUE  >>", self._send, a - 0.62, -0.88, 0.55, scale=0.05, extra=["ok"])
            for b in self._buttons:
                b.setBin("gui-popup", 45)

    def _howto_screen(self, state, lines: list[str], left: float, right: float) -> None:  # noqa: ANN001
        """HOW TO PLAY: the same lines, drawn as a styled guide (title with depth, step cards, tips) instead of plain
        console text. Visual only: buttons, the command box and every word stay the same. Any other message on the
        screen (for example 'help' output) falls back to the plain text, so nothing is ever hidden."""
        guide = parse_guide(lines) if type(state).__name__ == "InstructionsState" and not self.ui.last_message else None
        if guide is None:
            self._drop_howto()
            return
        self.console.setText("")
        key = (id(state), round(self.aspect, 2))
        if self._howto is None or self._howto_key != key:
            self._drop_howto()
            self._howto = HowToScreen(self.aspect2d, self.fonts, guide, left, right, 0.74, -0.86)
            self._howto_key = key

    def _drop_howto(self) -> None:
        if self._howto is not None:
            self._howto.destroy()
        self._howto, self._howto_key = None, None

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
        syndrome = self._syndrome_file(state)
        if syndrome is not None:  # Phase 4: the four stages as visual cards, exact text from syndrome.json
            self.console["font"] = self.fonts.text
            self._fit_text([syndrome.title, f"{syndrome.source}. {syndrome.note}"], right - (-a + 0.05) - 0.12, 0.20,
                           0.042, 0.032)
        else:
            self._fit_text(lines, right - (-a + 0.05) - 0.12, 1.50, scale, 0.030 if tabular else 0.036)
        self.console.setPos(-a + 0.12, 0.64)
        if name in ("TechChartState", "LevelSelectState"):
            self.console.hide()  # 8 Dec 2026: these two screens are drawn (ui/dev_screens.py)
        elif self.console.isHidden() and "console" in self._SHOWN.get(self._mode, ()):
            self.console.show()  # back from one of them: the text screens show their text again
        self._howto_screen(state, lines, -a + 0.05, right)
        # Phase 4: every "type ..." instruction on these screens has a working box (Enter sends it)
        self.entry.setPos(right + 0.10, 0, -0.66)
        self.entry["width"] = max(8.0, (a - right - 0.22) / 0.055)
        self.entry["frameSize"] = (-0.3, self.entry["width"] + 0.3, -0.45, 1.0)
        self.entry_label.setText("TYPE A COMMAND, THEN PRESS ENTER")
        self.entry_label.setPos(right + 0.10, -0.55)
        title = getattr(state, "title", "") or {"LevelSelectState": "Level Select"}.get(name, name.replace("State", ""))
        self.heading.setText(str(title).upper())
        self.heading.setScale(min(0.075, (right + a - 0.1) / max(1, len(str(title)) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.79)
        if name == "CutsceneState" and getattr(scene, "is_flashback", False):
            self._set_backdrop("bg_flashback.png")
        elif name == "CutsceneState":
            self._set_backdrop("bg_story.png")
        else:
            self._set_backdrop("bg_main.png")
        key = ("text", id(state), len(getattr(state, "options", ()) or ()), getattr(state, "selected_index", None),
               getattr(state, "cursor", None), getattr(state, "lead_id", None), getattr(state, "field_mode", None), self.dev_mode,
               getattr(self, "_chart_tab", "connections") if name == "TechChartState" else None, round(a, 2))
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            if name == "LevelSelectState":
                from ui.dev_screens import LevelSelectView
                LevelSelectView(self, state, -a + 0.05, right, 0.74, -0.86)  # 8 Dec 2026: drawn, not console text
                self._level_select_buttons(state, right + 0.08, 0.62, a - right - 0.14)
            else:
                self._menu_buttons(state, right + 0.08, 0.62, a - right - 0.14)
            if name == "TechChartState":
                from ui.dev_screens import ChartView
                self.chart_view = ChartView(self, state, -a + 0.05, right, 0.74, -0.86,
                                            getattr(self, "_chart_tab", "connections"))
            if syndrome is not None:
                self._buttons += self._syndrome_cards(syndrome, -a + 0.10, right - 0.05, 0.40, -0.82)
            if name == "HeadquartersState" and self.dev_mode and self.autoplay is None and \
                    getattr(self.manager, "campaign", None) is not None:
                y = 0.62 - 0.12 * len(self._buttons) - 0.10
                self._button("WATCH THE STORY (AUTO-PLAY): EMMA", self.start_autoplay, right + 0.08, y,
                             a - right - 0.14, scale=0.040, extra=["emma"])
                self._button("WATCH THE STORY (AUTO-PLAY): RYAN", self.start_autoplay, right + 0.08, y - 0.12,
                             a - right - 0.14, scale=0.040, extra=["ryan"])
                self._button("AUTO-PLAY ONE LEVEL (CHOOSE)", self.level_demo_picker, right + 0.08, y - 0.24,
                             a - right - 0.14, scale=0.040)
            if name == "MissionBriefingState" and getattr(self.manager, "session", None) is not None:
                y = 0.62 - 0.12 * len(self._buttons) - 0.06
                self._button("EXPLORE THE LEVEL IN 3D", self._explore, right + 0.08, y, a - right - 0.14)
                self._button("CLASSIC ROUTE PLANNER", self._route_planner, right + 0.08, y - 0.12, a - right - 0.14)

    @staticmethod
    def _syndrome_file(state):  # noqa: ANN001, ANN205
        """The Hollow Syndrome file when this screen shows it (the file panel or the story page), else None."""
        name = type(state).__name__ if state is not None else ""
        if name == "SyndromeFileState":
            return state.file
        scene = getattr(state, "scene", None)
        if name == "CutsceneState" and getattr(scene, "panel", "") == "syndrome" and getattr(state, "is_first_page_of_scene", False):
            from story.syndrome import load_syndrome
            return load_syndrome()
        return None

    def _syndrome_cards(self, file, left: float, right: float, top: float, bottom: float) -> list:  # noqa: ANN001
        """Four stage cards side by side, left to right in order, joined by arrows. Every word comes from the file."""
        out = []
        count = len(file.stages)
        gap = 0.07
        width = (right - left - gap * (count - 1)) / max(1, count)
        shades = ((0.20, 0.17, 0.10, 0.95), (0.24, 0.13, 0.07, 0.95), (0.28, 0.08, 0.05, 0.95), (0.30, 0.02, 0.03, 0.97))
        self.syndrome_card_text = []
        for k, stage in enumerate(file.stages):
            x = left + k * (width + gap)
            card = DirectFrame(frameColor=shades[min(k, len(shades) - 1)], frameSize=(0, width, bottom - top, 0),
                               pos=(x, 0, top), parent=self.aspect2d)
            edge = DirectFrame(frameColor=theme.PANEL_EDGE, frameSize=(0, width, -0.006, 0.006), parent=card)
            head = DirectLabel(text=f"STAGE {stage.number}", text_font=self.fonts.title, text_scale=0.045,
                               text_fg=theme.RED_TEXT, text_align=TextNode.ALeft, frameColor=(0, 0, 0, 0),
                               pos=(0.03, 0, -0.07), parent=card)
            name = DirectLabel(text=stage.name.upper(), text_font=self.fonts.title, text_scale=0.06,
                               text_fg=theme.WHITE, text_align=TextNode.ALeft, frameColor=(0, 0, 0, 0),
                               pos=(0.03, 0, -0.15), parent=card)
            body = "\n\n".join(f"{label}: {text}" for label, text in (
                ("Symptoms", stage.symptoms), ("Behaviour", stage.behaviour), ("Consequences", stage.consequences)))
            scale = 0.040
            text = DirectLabel(text=body, text_font=self.fonts.text, text_scale=scale, text_fg=theme.TEXT,
                               text_align=TextNode.ALeft, text_wordwrap=(width - 0.06) / scale,
                               frameColor=(0, 0, 0, 0), pos=(0.03, 0, -0.24), parent=card)
            self.syndrome_card_text.append((stage.number, stage.name, body))
            out += [text, name, head, edge, card]
            if k < count - 1:
                arrow = DirectLabel(text=">", text_font=self.fonts.title, text_scale=0.08, text_fg=theme.RED,
                                    frameColor=(0, 0, 0, 0), pos=(x + width + gap / 2, 0, (top + bottom) / 2),
                                    parent=self.aspect2d)
                out.append(arrow)
        return out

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
        """One line on (Auto-Play and tests): the next line on the page is highlighted and spoken; past the last line
        of the scene the story goes on."""
        state = self.manager.current
        if type(state).__name__ != "CutsceneState":
            return
        self.audio.stop_voice()
        if self._dlg_index < self._dialogue_count(state) - 1:
            self._dlg_index += 1
            self._dialogue_screen(state)
        else:
            self.submit("ok")

    def next_page(self) -> None:
        """NEXT (Enter / Space / click): the next page of the scene, or on past the scene's last page."""
        state = self.manager.current
        if type(state).__name__ != "CutsceneState":
            return
        from ui import story_pages
        self.audio.stop_voice()
        pages = story_pages.paginate(list(state.lines))
        k = story_pages.page_of(pages, self._dlg_index)
        if k + 1 < len(pages):
            self._dlg_index = story_pages.first_line(pages, k + 1)
            self._dialogue_screen(state)
        else:
            self.submit("ok")

    def skip_storyline(self) -> None:
        """SKIP STORYLINE: every story scene in a row is passed at once, up to the next screen that is not story (a
        briefing, a level, a puzzle, the menu). Nothing is lost: the journal keeps what the scenes added."""
        self.audio.stop_voice()
        for _ in range(400):
            state = self.manager.current
            if type(state).__name__ != "CutsceneState":
                break
            before = getattr(state, "_index", None)
            self._dlg_index = max(0, self._dialogue_count(state) - 1)
            self.submit("ok")
            self.manager.apply_pending()
            if self.manager.current is state and getattr(state, "_index", None) == before:
                break  # nothing moved on (never expected): stop rather than loop
        self._screen_key = None
        self.refresh()

    def _clear_story(self) -> None:
        for node in getattr(self, "_story_nodes", []):
            node.destroy() if hasattr(node, "destroy") else node.removeNode()
        self._story_nodes = []

    def _dialogue_screen(self, state) -> None:  # noqa: ANN001
        """Phase 2: story scenes as cinematic pages. Behind: one of the story video clips, darkened. In front: a black
        panel with about two paragraphs (narration in italics, a speaker's lines under their name and portrait),
        bold white text. The line being spoken is bright; the rest of the page is dimmed until its turn. The lines are
        spoken one after another; NEXT goes to the next page; SKIP STORYLINE passes the whole story part."""
        from ui import story_pages
        from ui.video_backdrop import clip_for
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
        if who and self.autoplay is None:
            self._maybe_character_card(state, who)  # Delivery A: a newly met character gets a short card
        text = getattr(line, "text", "") if line is not None else ""
        recording = scene.kind == "document"
        self._set_backdrop("bg_flashback.png" if scene.is_flashback else ("bg_puzzle.png" if recording else "bg_story.png"))
        session = getattr(self.manager, "session", None)
        mission = getattr(getattr(session, "mission", None), "number", None)
        if self.video_bg is not None:
            self.video_bg.show(clip_for(mission, flashback=scene.is_flashback, title=getattr(scene, "title", "")))
        if recording:
            heading = "AUDIO LOG  //  " + state.title.upper()
            self._journal_add("DOCUMENTS", "Audio log", state.title)
        elif scene.is_flashback:
            heading = state.title.upper() + (f"   //   MEMORY: {scene.subtitle.upper()}" if scene.subtitle else "   //   MEMORY")
        else:
            heading = state.title.upper()
        self.heading.setText(heading)
        self.heading.setScale(min(0.075, (2 * a - 0.2) / max(1, len(heading) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.82)
        self.text_box(self.heading, 0.80, 0.30)
        # the line on screen, for tests and screen readers (the page below is what is drawn)
        card = theme.speaker_card(who, self.professor_revealed) if who and who.lower() != "narrator" else None
        name = (card[1] if card else who.split("(")[0].strip().upper()) if who and who.lower() != "narrator" else ""
        self.console.setText(text)
        self.console.hide()
        self.portrait_name.setText(name if card is not None or not voice_map.is_narration(who) else
                                   ("MEMORY" if scene.is_flashback else ""))
        self.portrait_name.hide()
        self.dialogue_box.hide()
        self.dialogue_rule.hide()
        self.group_art.hide()
        pages = story_pages.paginate(lines) if lines else [[[0]]]
        k = story_pages.page_of(pages, self._dlg_index)
        page = pages[k]
        # the portrait column: the person speaking now, or the page's first pictured speaker
        cards = {}
        for para in page:
            w0 = getattr(lines[para[0]], "who", "") if lines else ""
            c = theme.speaker_card(w0, self.professor_revealed) if w0 and w0.lower() != "narrator" else None
            if c is not None and c[0] is not None:
                cards[para[0]] = (w0, c)
        show_card = card if (card is not None and card[0] is not None) else (next(iter(cards.values()))[1] if cards else None)
        if show_card is not None:
            if self._dlg_speaker != show_card[1]:
                self.portrait.setImage(self.loader.loadTexture(Filename.fromOsSpecific(str(show_card[0]))))
                self.portrait.setTransparency(TransparencyAttrib.MAlpha)
            px = -a + 0.42
            self.portrait.setScale(0.32, 1, 0.32)
            self.portrait.setPos(px, 0, 0.02)
            self.portrait_frame["frameSize"] = (px - 0.33, px + 0.33, -0.31, 0.35)
            self.portrait.show()
            self.portrait_frame.show()
            left, right = -a + 0.86, a - 0.12
            self._dlg_speaker = show_card[1]
        else:
            self.portrait.hide()
            self.portrait_frame.hide()
            left, right = -min(1.30, a - 0.2), min(1.30, a - 0.2)
            self._dlg_speaker = None
        layout_key = ("story", page_key, k, round(a, 2), self._dlg_index)
        if layout_key != getattr(self, "_story_key", None):
            new_page = (getattr(self, "_story_key", None) or (None,) * 4)[:4] != layout_key[:4]
            self._story_key = layout_key
            self._build_story_page(lines, page, left, right, scene, new_page)
            if show_card is not None:
                nm = OnscreenText(text=show_card[1], pos=(-a + 0.42, -0.40), scale=0.058, fg=theme.AMBER,
                                  font=self.fonts.title, align=TextNode.ACenter, parent=self.aspect2d, mayChange=True)
                self.text_box(nm, 0.85, 0.3)
                self._story_nodes.append(nm)
        self._start_voice(page_key, line)
        key = ("dialogue", page_key, k, round(a, 2), self.auto_advance)
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            label = "NEXT  >" if k < len(pages) - 1 else "CONTINUE  >>"
            self._button(label, self.next_page, a - 0.62, -0.90, 0.55, scale=0.05)
            self._button(f"PAGE {k + 1} / {len(pages)}", None, a - 1.18, -0.90, 0.50, scale=0.04)
            self._button(("AUTO: ON" if self.auto_advance else "AUTO: OFF"), self._toggle_auto, a - 1.64, -0.90, 0.40,
                         scale=0.04)
            self._button("SKIP STORYLINE", self.skip_storyline, -a + 0.08, -0.90, 0.56, scale=0.042)
            self._button("SOUND", self.toggle_settings, a - 0.40, 0.88, 0.34, scale=0.04)

    def _build_story_page(self, lines, page, left, right, scene, new_page: bool) -> None:  # noqa: ANN001
        """The black story panel and its paragraphs (rebuilt when the page or the line being spoken changes)."""
        self._clear_story()
        width = right - left
        scale = 0.060
        y = 0.62
        nodes: list = []
        blocks = []
        for para in page:
            first = lines[para[0]]
            w0 = getattr(first, "who", "") or ""
            narr = not w0 or w0.lower() == "narrator" or voice_map.is_narration(w0)
            c = theme.speaker_card(w0, self.professor_revealed) if not narr else None
            label = "" if narr else (c[1] if c else w0.split("(")[0].strip().upper())
            body = " ".join(getattr(lines[i], "text", "") for i in para)
            blocks.append((label, body, narr, self._dlg_index in para))
        # measure first so the panel fits its text
        measured = []
        total = 0.0
        for label, body, narr, cur in blocks:
            t = OnscreenText(text=body, pos=(left + 0.08, 0), scale=scale, fg=theme.WHITE,
                             font=self.fonts.italic if narr else self.fonts.text, align=TextNode.ALeft,
                             wordwrap=(width - 0.16) / scale, parent=self.aspect2d, mayChange=True)
            rows = max(1, t.textNode.getNumRows())
            h = rows * scale * t.textNode.getLineHeight() + (0.075 if label else 0.0)
            measured.append((t, h))
            total += h + 0.07
        top = min(0.62, 0.05 + (total + 0.10) / 2)
        bottom = top - total - 0.10
        panel = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.86), frameSize=(left, right, bottom, top), parent=self.aspect2d)
        DirectFrame(frameColor=(0.62, 0.05, 0.06, 1), frameSize=(left, right, top - 0.006, top), parent=panel)
        panel.setBin("fixed", 3)
        nodes.append(panel)
        y = top - 0.09
        for (label, body, narr, cur), (t, h) in zip(blocks, measured):
            if label:
                lab = OnscreenText(text=label, pos=(left + 0.08, y), scale=0.046, fg=theme.AMBER if cur else
                                   (0.75, 0.55, 0.20, 1), font=self.fonts.title, align=TextNode.ALeft,
                                   parent=self.aspect2d, mayChange=True)
                lab.setBin("fixed", 12)
                nodes.append(lab)
                y -= 0.075
            t.setPos(left + 0.08, y)
            t["fg"] = ((0.96, 0.92, 0.86, 1) if narr else theme.WHITE) if cur else (0.62, 0.58, 0.56, 1)
            t.setBin("fixed", 12)
            nodes.append(t)
            y -= h - (0.075 if label else 0.0) + 0.07
        self._story_nodes = nodes
        if new_page:
            for n in nodes:
                n.setAlphaScale(0.0)
            self._story_fade = 0.0

    def group_art_for(self) -> str:
        """The group picture for the current mission: the lead plus the mission team (M1 Emma + Ryan, M2 + Sophia,
        M3 + Daniel). Empty when there is no campaign session."""
        session = getattr(self.manager, "session", None)
        if session is None:
            return ""
        try:
            number = session.mission.number
            lead = session.lead.id
        except Exception:  # noqa: BLE001 - no mission yet
            return ""
        return f"group_{'ryan' if lead == 'ryan' else 'emma'}{min(3, max(1, int(number)))}.png"

    def _group_background(self, scene, hidden: bool) -> None:  # noqa: ANN001
        name = "" if hidden else self.group_art_for()
        if not name:
            self.group_art.hide()
            self.group_art_name = ""
            return
        if name != self.group_art_name:
            tex = theme.load_texture(self.loader, name)
            if tex is None:
                self.group_art.hide()
                self.group_art_name = ""
                return
            self.group_art.setImage(tex)
            self.group_art.setTransparency(TransparencyAttrib.MAlpha)
            self.group_art.setBin("background", 1)
            self.group_art_name = name
            w, h = tex.getOrigFileXSize() or tex.getXSize(), tex.getOrigFileYSize() or tex.getYSize()
            self._group_ratio = w / max(1, h)
        half = 0.56
        self.group_art.setScale(half * self._group_ratio, 1, half)
        self.group_art.setPos(min(self.aspect - 0.1 - half * self._group_ratio, 0.35), 0, 0.17)
        self.group_art.show()

    # ----- Phase 4: Auto-Play demo ---------------------------------------------------------------------------
    def start_autoplay(self, lead: str = "emma", pace: float = 1.0, level: str | None = None) -> None:
        """Watch the Story: a robot player plays the campaign for `lead` on its own state manager, with an in-memory
        save and profile, so the real save and profile files are never touched. Exit returns to this HQ."""
        if self.autoplay is not None or getattr(self.manager, "campaign", None) is None:
            return
        from core.bootstrap import new_state_manager
        from persistence.campaign_save import CampaignSave
        from persistence.profile import PlayerProfile
        from ui.autoplay import AutoPlay
        original = (self.manager, self.ui)
        demo = new_state_manager(profile=PlayerProfile(), campaign=self.manager.campaign, puzzles_required=True,
                                 campaign_save=CampaignSave(), puzzle_assist=self.manager.puzzle_assist)
        self._switch_manager(demo, TextUI(demo, input_fn=lambda prompt: "", output_fn=lambda text: None))
        self.autoplay = AutoPlay(self, lead, pace=pace, original=original, level=level)
        self._autoplay_overlay()
        self.refresh()

    def stop_autoplay(self) -> None:
        """Leave Auto-Play at once and go back to the real game's HQ, as it was."""
        ap = self.autoplay
        if ap is None:
            return
        if getattr(ap, "is_tutorial", False):
            self.skip_tutorial()
            return
        ap._release()
        ap.exited = not ap.finished
        if hasattr(self, "_ap_cam_saved"):  # demo update: give the player back their own camera distance
            self.view.tp_dist, self.view.tp_pitch = self._ap_cam_saved
            del self._ap_cam_saved
        self.last_autoplay = ap
        self.autoplay = None
        for node in self._autoplay_nodes:
            node.destroy()
        self._autoplay_nodes = []
        self.audio.stop_voice()
        self._switch_manager(*ap.original)
        self.refresh()

    def _watch_level_clear(self, state) -> None:  # noqa: ANN001
        """Phase 2: when a 3D level is cleared, a short LEVEL CLEARED transition on a black screen (not in Auto-Play
        or the tutorial, whose timing is their own)."""
        if state.sim.state.name != "WON" or getattr(state, "_clear_fx_shown", False) or self.autoplay is not None:
            return
        from ui.transitions import TitleTransition
        state._clear_fx_shown = True
        if self._achievements_count():
            lead = getattr(getattr(getattr(self.manager, "session", None), "lead", None), "id", "emma")
            self.achievements.level_cleared(state.level_code, lead, state.sim.wounds > 0)
        minutes, seconds = divmod(int(state.elapsed), 60)
        lines = [f"LEVEL {state.level_code} CLEARED",
                 f"{state.solved} of {state.total_puzzles} puzzles solved     time {minutes}:{seconds:02d}"]
        self._clear_fx = TitleTransition(self, "WELL DONE", state.mission.title.upper(), lines, seconds=3.4,
                                         accent=theme.AMBER, sort=99)
        self.audio.sfx("puzzle_success", 0.8)

    # ----- Phase 2: achievements -----------------------------------------------------------------------------------
    @property
    def achievements(self):  # noqa: ANN201
        """The player's achievements (core/achievements.py), saved next to the profile; one book per state manager,
        so Auto-Play and the tutorial's sandbox never earn anything for the player."""
        from core.achievements import AchievementBook
        m = self.manager
        book = m.__dict__.get("_achievements")
        if book is None:
            book = m.__dict__["_achievements"] = AchievementBook.for_profile(m.profile)
        return book

    def _achievements_count(self) -> bool:
        """True when what happens now may earn an achievement: the player's own game (not Auto-Play, not the tutorial's
        sandbox, not a developer test level)."""
        session = getattr(self.manager, "session", None)
        return (self.autoplay is None and not getattr(self.manager, "tutorial_sandbox", False)
                and not getattr(session, "test_mode", False))

    def _update_achievement_toasts(self, dt: float) -> None:
        toast = getattr(self, "_ach_toast", None)
        if toast is not None and not toast.update(dt):
            self._ach_toast = toast = None
        book = self.manager.__dict__.get("_achievements")
        if toast is None and book is not None and book.new:
            from ui.achievements_view import AchievementToast
            self._ach_toast = AchievementToast(self, book.new.pop(0))
            self.audio.sfx("puzzle_success", 0.6)

    def show_achievements(self) -> None:
        """Main menu -> ACHIEVEMENTS: the list with categories and progress."""
        from ui.achievements_view import AchievementsScreen
        if getattr(self, "_ach_screen", None) is not None:
            return
        self._ach_screen = AchievementsScreen(self, self.achievements, on_close=self._achievements_closed)

    def _achievements_closed(self) -> None:
        self._ach_screen = None

    @staticmethod
    def text_box(node, alpha: float = 0.78, margin: float = 0.35) -> None:  # noqa: ANN001
        """Phase 2: draw a dark box behind an OnscreenText so it reads over any picture (no box when it is empty)."""
        tn = getattr(node, "textNode", None)
        if tn is None:
            return
        tn.setCardColor(0.0, 0.0, 0.0, alpha)
        tn.setCardAsMargin(margin, margin, margin * 0.55, margin * 0.45)
        tn.setCardDecal(True)

    # ----- Phase 2: the animated first-time tutorial -----------------------------------------------------------------
    _tutorial_overlay = None

    def skip_story_intro(self) -> None:
        """SKIP STORY (or Enter) during the story introduction: on to the gameplay tutorial."""
        tp = self.autoplay
        if getattr(tp, "is_tutorial", False) and tp.phase == "intro":
            tp.skip_intro = True

    def start_tutorial(self, pace: float = 1.0) -> None:
        """Play the animated tutorial (ui/tutorial.py) on its own throw-away state manager, like Auto-Play: the real
        save and profile are never touched. The real game waits on its TutorialState until the tutorial ends."""
        if self.autoplay is not None or getattr(self.manager, "campaign", None) is None:
            return
        from core.bootstrap import new_state_manager
        from persistence.campaign_save import CampaignSave
        from persistence.profile import PlayerProfile
        from ui.tutorial import TutorialOverlay, TutorialPlay
        original = (self.manager, self.ui)
        first = self.manager.current
        if type(first).__name__ == "TutorialState" and not getattr(first, "replay", False):
            # 8 Dec 2026: the automatic tutorial plays once per profile. It is remembered as soon as it starts, so
            # closing the window, an error or a skip never makes it start again on the next launch. The main menu
            # keeps WATCH TUTORIAL for a replay at any time.
            self.manager.profile.mark_intro_seen()
        sandbox = new_state_manager(profile=PlayerProfile(), campaign=self.manager.campaign, puzzles_required=True,
                                    campaign_save=CampaignSave(), puzzle_assist=self.manager.puzzle_assist)
        sandbox.tutorial_sandbox = True
        self.close_popup()
        self._switch_manager(sandbox, TextUI(sandbox, input_fn=lambda prompt: "", output_fn=lambda text: None))
        with_story = not getattr(self, "_tutorial_without_story", False)  # at launch the trailer told the story
        self._tutorial_without_story = False
        self.autoplay = TutorialPlay(self, pace=pace, original=original, with_intro=with_story)
        self._tutorial_overlay = TutorialOverlay(self, self.autoplay)
        self.refresh()

    def _end_tutorial_run(self):  # noqa: ANN202
        """Stop the tutorial's sandbox and give the window back to the real game. Returns the finished run."""
        tp = self.autoplay
        if not getattr(tp, "is_tutorial", False):
            return None
        tp._release()
        tp.exited = not tp.finished
        if self._guide_open():
            self._guide.close()
        self.close_popup()
        if self._journal_open:
            self.toggle_journal()
        if self.map.full:
            self._toggle_map()
        if hasattr(self, "_ap_cam_saved"):
            self.view.tp_dist, self.view.tp_pitch = self._ap_cam_saved
            del self._ap_cam_saved
        if self.view.camera_mode != THIRD_PERSON:
            self.view.set_camera_mode(THIRD_PERSON)
        self.last_tutorial = tp
        self.autoplay = None
        if self._tutorial_overlay is not None:
            self._tutorial_overlay.destroy()
            self._tutorial_overlay = None
        self.audio.stop_voice()
        self._switch_manager(*tp.original)
        return tp

    def _guide_open(self) -> bool:
        return getattr(self, "_guide", None) is not None

    def skip_tutorial(self) -> None:
        """SKIP TUTORIAL / Escape / CONTINUE TO MAIN MENU: the tutorial ends and the player goes to the main menu
        (Player Mode, with the Developer Mode switch in the corner). The old first-time question is never shown."""
        tp = self._end_tutorial_run()
        if tp is None:
            return
        state = self.manager.current
        if getattr(tp, "ended", False):
            self.achievements.unlock("tutorial")  # watched to the end (the real game's book: the sandbox is gone)
        if type(state).__name__ == "TutorialState":
            state.finish()
        self.manager.apply_pending()
        self._screen_key = None
        self.refresh()

    def replay_tutorial(self) -> None:
        """REPLAY: the tutorial starts again from the beginning."""
        tp = self._end_tutorial_run()
        pace = tp.pace if tp is not None else 1.0
        self._screen_key = None
        self.start_tutorial(pace=pace)

    def watch_tutorial(self) -> None:
        """Main menu -> WATCH TUTORIAL: the same tutorial again; it ends back on the main menu."""
        if self.autoplay is not None or getattr(self.manager, "campaign", None) is None:
            return
        from core.states import DataPaths, TutorialState
        paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
        self.manager.switch(TutorialState(self.manager, paths, replay=True))
        self.manager.apply_pending()
        self.start_tutorial()

    # ----- Phase 1 upgrade: Player Mode / Developer Mode --------------------------------------------------------------
    MODE_CHIP_SCREENS = ("menu", "chapters", "collection", "text")

    @property
    def dev_mode(self) -> bool:
        return bool(getattr(self.manager, "dev_mode", False))

    def _update_mode_chip(self, state, in_field: bool) -> None:  # noqa: ANN001
        """The small switch in the top-right corner of the menu screens: which mode is on, and a button to change it.
        The game always starts in Player Mode."""
        show = (not in_field and self.autoplay is None and self._mode in self.MODE_CHIP_SCREENS
                and getattr(self.manager, "campaign", None) is not None)
        key = (show, self.dev_mode, round(self.aspect, 2))
        if key == getattr(self, "_mode_chip_key", None):
            return
        self._mode_chip_key = key
        for node in getattr(self, "_mode_chip_nodes", []):
            node.destroy()
        self._mode_chip_nodes = []
        if not show:
            return
        a = self.aspect
        dev = self.dev_mode
        badge = DirectLabel(text="DEVELOPER MODE" if dev else "PLAYER MODE", text_font=self.fonts.title,
                            text_scale=0.034, text_fg=theme.AMBER if dev else theme.WHITE,
                            frameColor=(0.35, 0.18, 0.02, 0.85) if dev else (0.30, 0.02, 0.03, 0.85),
                            frameSize=(-0.21, 0.21, -0.025, 0.045), pos=(a - 0.72, 0, 0.945), parent=self.aspect2d)
        switch = DirectButton(text="SWITCH TO PLAYER" if dev else "SWITCH TO DEVELOPER", text_font=self.fonts.text,
                              text_scale=0.030, text_fg=theme.WHITE, frameSize=(-0.25, 0.25, -0.025, 0.045),
                              frameColor=_BTN_COLOURS, relief=DGG.FLAT, pos=(a - 0.27, 0, 0.945),
                              command=self.toggle_dev_mode, parent=self.aspect2d,
                              clickSound=self._click, rolloverSound=self._hover)
        for n in (badge, switch):
            n.setBin("gui-popup", 10)
        self._mode_chip_nodes = [badge, switch]

    def toggle_dev_mode(self) -> None:
        if self.dev_mode:
            self.set_dev_mode(False)
            return
        self.popup("SWITCH TO DEVELOPER MODE?", [
            "Developer Mode shows EVERYTHING: every character, every level, the whole story (spoilers!), the test tools,",
            "Auto-Play (the full story or one level) and the demo video. Levels played from here are like replays:",
            "your saved game is not changed. Switch back with SWITCH TO PLAYER in the same corner."],
            [("SWITCH TO DEVELOPER", lambda: (self.close_popup(), self.set_dev_mode(True))), ("CANCEL", self.close_popup)])

    def set_dev_mode(self, on: bool) -> None:
        self.manager.dev_mode = bool(on)
        state = self.manager.current
        name = type(state).__name__
        # screens that show mode-dependent content are rebuilt so the change is seen at once
        if name in ("ChapterSelectState", "CharacterCollectionState"):
            from core.extra_states import ChapterSelectState, CharacterCollectionState
            if name == "ChapterSelectState":
                self.manager.switch(ChapterSelectState(self.manager, state._paths, state.lead_id))
            else:
                self.manager.switch(CharacterCollectionState(self.manager))
            self.manager.apply_pending()
        self._screen_key = None
        self.refresh()
        if getattr(self.autoplay, "is_tutorial", False):
            self.controls.hide()  # the tutorial's own subtitles use the bottom of the screen

    def replay_level_demo(self) -> None:
        """Level demo: play the same level again from its start (a fresh run, nothing carried over)."""
        ap = self.autoplay
        if ap is None or ap.level is None:
            return
        lead, pace, level = ap.lead, ap.pace, ap.level
        self.stop_autoplay()
        self.start_autoplay(lead, pace=pace, level=level)

    def other_level_demo(self) -> None:
        """Level demo: stop and choose another level (or leave from the chooser)."""
        ap = self.autoplay
        lead = ap.lead if ap is not None else "emma"
        self.stop_autoplay()
        self.level_demo_picker(lead)

    def _switch_manager(self, manager, ui) -> None:  # noqa: ANN001
        manager.field_campaign = True
        self.manager, self.ui = manager, ui
        self._built_for = None
        self._screen_key = None
        self.puzzle_iface = None
        self._close_document() if self._doc_open else None
        if self.map.full:
            self._toggle_map()

    def _autoplay_pause_key(self) -> None:
        if self.autoplay is not None and not getattr(self.autoplay, "is_tutorial", False):
            self.toggle_autoplay_pause()

    def toggle_autoplay_pause(self) -> None:
        if self.autoplay is None:
            return
        self.autoplay.toggle_pause()
        self._autoplay_overlay()

    def _autoplay_overlay(self) -> None:
        for node in self._autoplay_nodes:
            node.destroy()
        self._autoplay_nodes = []
        ap = self.autoplay
        if ap is None:
            return
        colours = ((0.05, 0.25, 0.10, 0.95), (0.10, 0.55, 0.20, 1), (0.08, 0.40, 0.15, 1), (0.1, 0.1, 0.1, 0.6))
        done = ap.level is not None and ap.finished
        text = f"AUTO-PLAY: {ap.lead.upper()}" + (f"  -  LEVEL {ap.level}" if ap.level else "")
        if done:
            text = f"LEVEL {ap.level} DEMO FINISHED"
        elif ap.paused:
            text += "   (PAUSED)"
        label = DirectLabel(text=text, text_font=self.fonts.title, text_scale=0.045, text_fg=theme.GREEN,
                            frameColor=(0, 0, 0, 0.75), frameSize=(-0.40, 0.40, -0.03, 0.06) if ap.level is None else (-0.62, 0.62, -0.03, 0.06),
                            pos=(0.25, 0, 0.93),
                            parent=self.aspect2d)
        label.setBin("gui-popup", 50)
        self._autoplay_nodes.append(label)
        if ap.level is None:  # the whole story: the same two controls as before
            buttons = (("RESUME (F11)" if ap.paused else "PAUSE (F11)", self.toggle_autoplay_pause),
                       ("EXIT (F12)", self.stop_autoplay))
        elif done:
            buttons = (("REPLAY LEVEL", self.replay_level_demo), ("OTHER LEVEL", self.other_level_demo),
                       ("RETURN TO MENU (F12)", self.stop_autoplay))
        else:
            buttons = (("RESUME (F11)" if ap.paused else "PAUSE (F11)", self.toggle_autoplay_pause),
                       ("REPLAY LEVEL", self.replay_level_demo), ("STOP: OTHER LEVEL", self.other_level_demo),
                       ("RETURN TO MENU (F12)", self.stop_autoplay))
        width = 0.36 if len(buttons) == 2 else 0.40
        x0 = -0.12 if len(buttons) == 2 else 0.25 - (len(buttons) * (width + 0.04) - 0.04) / 2
        for k, (text, fn) in enumerate(buttons):
            b = DirectButton(text=text, text_font=self.fonts.text, text_scale=0.034, text_fg=theme.WHITE,
                             frameSize=(0, width, -0.035, 0.055), text_pos=(width / 2, -0.005), frameColor=colours,
                             relief=DGG.FLAT, pos=(x0 + k * (width + 0.04), 0, 0.83), command=fn,
                             parent=self.aspect2d, clickSound=self._click, rolloverSound=self._hover)
            b.setBin("gui-popup", 50)
            self._autoplay_nodes.append(b)

    def _skip_page(self) -> None:
        self.audio.stop_voice()
        self.submit("ok")

    def _toggle_auto(self) -> None:
        self.auto_advance = not self.auto_advance
        self._screen_key = None
        self.refresh()

    def _start_voice(self, page_key, line) -> None:  # noqa: ANN001
        """Play the voice of the line on screen once (never two at a time)."""
        if getattr(self, "_clear_fx", None) is not None:
            return  # a LEVEL CLEARED transition is on screen: the voice starts after it
        ident = (page_key, self._dlg_index)
        if ident == self._voice_ident or line is None:
            return
        self._voice_ident = ident
        self._auto_wait = 0.0
        voice = voice_map.voice_for(line.who)
        if voice is None:  # subtitles only (no approved voice)
            self.audio.stop_voice()
            self._voice_started = False
            return
        key = voice_map.line_key(line.who, line.text)
        self._voice_started = self.audio.play_voice(key, "narration" if voice == "narrator" else "dialogue")
        self.voice_log.append((line.who, key, self._voice_started))

    # ----- puzzles ----------------------------------------------------------------------------------------------
    def _puzzle_screen(self, state) -> None:  # noqa: ANN001
        self._enter_mode("puzzle")
        a = self.aspect
        self._set_backdrop("bg_puzzle.png")
        raw = self._render(state, wide=True)
        lines = theme.clean_screen(raw + (self.ui.last_message or ""))
        if getattr(getattr(state, "view", None), "can_answer", False):
            # Phase 4: with the control panel below, the newest messages (wrong answer, hint, test rig ...) go on top
            # so the shorter text area never cuts them off
            from ui.text_ui import _messages
            news = theme.clean_screen("\n".join(_messages(state)) + (self.ui.last_message or ""))
            if any(line.strip() for line in news):
                lines = news + [""] + lines
        right = a - 0.95
        self._layout_panel(-a + 0.05, right, 0.74, -0.86)
        self.panel.hide()
        self.panel_rule.hide()
        self.console["font"] = self.fonts.text
        view = getattr(state, "view", None)
        model = self._puzzle_interface(state, view)
        self._fit_text(lines, right + a - 0.2, 0.62 if model is not None else 1.50, 0.046, 0.030)
        self.console.setPos(-a + 0.12, 0.64)
        self.console.hide()  # Phase 2: the text stays for tests and screen readers; the cards below are drawn
        title = f"PUZZLE: {view.title}" if view is not None else "PUZZLE"
        self.heading.setText(title.upper())
        self.heading.setScale(min(0.075, (right + a - 0.1) / max(1, len(title) * 0.42)))
        self.heading.setPos(-a + 0.06, 0.82)
        from ui.text_ui import _messages
        last = self.ui.last_message or ""
        # final update: CLUES FOUND opens its own window (before, its text went to the MESSAGE card, which had no room
        # under the control panel, so the button seemed to do nothing)
        clues_text = last.strip() if last.strip().upper().startswith(("CLUES YOU HAVE FOUND", "NO CLUES", "CLUES")) else ""
        news = [ln.strip(" |") for ln in theme.clean_screen("\n".join(_messages(state)) + ("" if clues_text else last))
                if ln.strip(" |-=")]
        notice = (getattr(state, "notice", "") or "").strip()
        if notice and notice not in news:
            news.append(notice)
        self.entry.setPos(right + 0.10, 0, 0.42)
        width = max(8.0, (a - right - 0.22) / 0.055)
        self.entry["width"] = width
        self.entry["frameSize"] = (-0.3, width + 0.3, -0.45, 1.0)
        self.entry_label.setText("YOUR ANSWER  (Enter submits)")
        self.entry_label.setPos(right + 0.10, 0.53)
        from core.hint_points import wallet_of
        wallet = wallet_of(self.manager)
        key = ("puzzle", id(state), getattr(view, "solved", None), getattr(view, "locked_out", None), round(a, 2),
               None if model is None else model.version, tuple(news), getattr(view, "attempts_left", None),
               getattr(state, "hint_pending", False), getattr(state, "hint_reveal", None), wallet.points, clues_text)
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            shown = self._puzzle_cards(view, news, -a + 0.05, right - 0.04, 0.72, 0.02 if model is not None else -0.84)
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
            buttons.append(("BACK TO GAME (Esc) - nothing lost" if not getattr(view, "solved", False)
                            else "COMPLETE - BACK TO GAME", self._send,
                            ["return" if not getattr(view, "solved", False) else "ok"]))
            for k, (label, fn, extra) in enumerate(buttons):
                self._button(label, fn, x, 0.24 - k * 0.12, w, scale=0.046, extra=extra)
            if view is None or (view.can_answer and view.hints_available):  # final update: the hint points
                pts = OnscreenText(text=f"HINT POINTS  {wallet.points}\nnext hint costs {wallet.next_cost}",
                                   pos=(x + 0.02, 0.24 - len(buttons) * 0.12 - 0.02), scale=0.040, fg=theme.AMBER,
                                   font=self.fonts.text, align=TextNode.ALeft, parent=self.aspect2d)
                self.text_box(pts, 0.8, 0.3)
                self._frames.append(pts)
            if news and not shown and not getattr(state, "hint_pending", False):
                # final update: no room for the MESSAGE card on the left: show the latest message (wrong answer,
                # correct, clue won ...) in the right-hand column instead, so it is never lost
                self._side_message(news, x, 0.24 - len(buttons) * 0.12 - 0.17, w)
            if model is not None:
                self._buttons += puzzle_ui.build_widgets(self, model, -a + 0.05, right - 0.04, -0.06, -0.84,
                                                         self._interface_changed)
            if getattr(state, "hint_pending", False) or getattr(state, "hint_reveal", None):
                self._hint_dialog(state, wallet)
            elif clues_text:
                self._clues_dialog(clues_text)
        self.entry.setFocus() if self.entry["focus"] else None

    def _side_message(self, news: list[str], x: float, top: float, width: float) -> None:
        """The latest puzzle message in the right-hand column (final update)."""
        parts: list[str] = []
        for item in news[-3:]:  # the same message can come twice (status line + notice): show it once
            core = item.lstrip("[!]* ").strip()
            if core and not any(core in p or p in core for p in parts):
                parts.append(core)
        text = " ".join(parts)[:300]
        wrong = "WRONG" in text.upper() or "LOCK" in text.upper()
        colour = (1.0, 0.55, 0.50, 1) if wrong else ((0.55, 1.0, 0.60, 1) if "CORRECT" in text.upper() else theme.WHITE)
        t = OnscreenText(text=text, pos=(x + 0.03, top - 0.09), scale=0.038, fg=colour, font=self.fonts.text,
                         align=TextNode.ALeft, wordwrap=(width - 0.06) / 0.038, parent=self.aspect2d)
        rows = max(1, t.textNode.getNumRows())
        h = 0.10 + rows * 0.038 * t.textNode.getLineHeight()
        box = DirectFrame(frameColor=(0, 0, 0, 0.86), frameSize=(x, x + width, top - h, top), parent=self.aspect2d)
        DirectFrame(frameColor=(0.85, 0.15, 0.12, 1) if wrong else theme.AMBER, frameSize=(x, x + 0.008, top - h, top),
                    parent=box)
        lab = OnscreenText(text="MESSAGE", pos=(x + 0.03, top - 0.045), scale=0.034, fg=theme.AMBER,
                           font=self.fonts.title, align=TextNode.ALeft, parent=self.aspect2d)
        box.setBin("fixed", 3)
        for n in (t, lab):
            n.setBin("fixed", 12)
        self._frames += [box, t, lab]

    def _clues_dialog(self, text: str) -> None:
        """Final update: CLUES FOUND as a window on top of the puzzle, with CLOSE."""
        veil = DirectFrame(frameColor=(0, 0, 0, 0.72), frameSize=(-3, 3, -1.2, 1.2), state=DGG.NORMAL,
                           parent=self.aspect2d, sortOrder=900)
        box = DirectFrame(frameColor=(0.05, 0.02, 0.02, 0.97), frameSize=(-1.05, 1.05, -0.62, 0.62),
                          parent=self.aspect2d, sortOrder=901)
        DirectFrame(frameColor=theme.AMBER, frameSize=(-1.05, 1.05, 0.605, 0.62), parent=box)
        veil.setBin("gui-popup", 200)
        box.setBin("gui-popup", 205)
        lines = [ln.strip() for ln in text.splitlines()]
        title = lines[0] if lines else "CLUES"
        body = " ".join(lines[1:]).replace(" 1. ", "\n1. ")
        import re
        body = re.sub(r"\s(\d{1,2})\.\s", lambda m: f"\n{m.group(1)}. ", " " + body).strip()
        head = OnscreenText(text=title, pos=(-0.98, 0.51), scale=0.060, fg=theme.AMBER, font=self.fonts.title,
                            align=TextNode.ALeft, parent=box)
        txt = OnscreenText(text=body, pos=(-0.98, 0.40), scale=0.042, fg=theme.WHITE, font=self.fonts.text,
                           align=TextNode.ALeft, wordwrap=1.96 / 0.042, parent=box)
        if txt.textNode.getNumRows() > 22:
            txt.setScale(0.042 * 22 / txt.textNode.getNumRows())
        for n in (head, txt):
            n.setBin("gui-popup", 210)
        self._frames += [veil, box]
        b = self._button("CLOSE", self._close_clues, -0.98, -0.53, 0.5, scale=0.042)
        b.reparentTo(box)
        b.setBin("gui-popup", 211)

    def _close_clues(self) -> None:
        self.ui.last_message = ""
        self._screen_key = None
        self.refresh()

    def _hint_dialog(self, state, wallet) -> None:  # noqa: ANN001
        """Final update (11 Dec 2026): the hint as a window on top of the puzzle. First the confirmation (what it costs
        in hint points, OK / CANCEL); after OK the hint itself (GOT IT). Before, the hint text was only added to the
        MESSAGE card, which had no room left under the control panel, so the hint never appeared."""
        veil = DirectFrame(frameColor=(0, 0, 0, 0.72), frameSize=(-3, 3, -1.2, 1.2), state=DGG.NORMAL,
                           parent=self.aspect2d, sortOrder=900)  # blocks clicks on the puzzle underneath
        box = DirectFrame(frameColor=(0.05, 0.02, 0.02, 0.97), frameSize=(-0.95, 0.95, -0.42, 0.42),
                          parent=self.aspect2d, sortOrder=901)
        DirectFrame(frameColor=theme.AMBER, frameSize=(-0.95, 0.95, 0.405, 0.42), parent=box)
        veil.setBin("gui-popup", 200)
        box.setBin("gui-popup", 205)
        if getattr(state, "hint_pending", False):
            used = state.board.hint_level(state.room)
            of = state.board.hint_count(state.room)
            title = f"TAKE HINT {used + 1} OF {of}?"
            strong = "\nThis last hint gives almost the whole solution." if used + 1 == of else ""
            body = (f"This hint costs {wallet.next_cost} hint points. You have {wallet.points}.\n"
                    f"Each hint costs more: the next one after this costs {wallet.cost_after_next}.{strong}\n"
                    "Your points come back only when you complete this level.\n\n"
                    "OK shows the hint. CANCEL closes this and lets you keep thinking.")
            buttons = [("OK - SHOW THE HINT", "ok"), ("CANCEL", "cancel")]
        else:
            number, of, text, paid = state.hint_reveal
            title = f"HINT {number} OF {of}"
            body = text + (f"\n\n(-{paid} hint points.  {wallet.points} left.)" if paid else "\n\n(shown again, free)")
            buttons = [("GOT IT", "dismiss")]
        head = OnscreenText(text=title, pos=(-0.88, 0.31), scale=0.062, fg=theme.AMBER, font=self.fonts.title,
                            align=TextNode.ALeft, parent=box)
        txt = OnscreenText(text=body, pos=(-0.88, 0.20), scale=0.045, fg=theme.WHITE, font=self.fonts.text,
                           align=TextNode.ALeft, wordwrap=1.76 / 0.045, parent=box)
        for n in (head, txt):
            n.setBin("gui-popup", 210)
        self._frames += [veil, box]
        for k, (label, word) in enumerate(buttons):
            b = self._button(label, self._send, -0.88 + k * 0.62, -0.33, 0.56, scale=0.042, extra=[word])
            b.reparentTo(box)
            b.setBin("gui-popup", 211)

    def _puzzle_cards(self, view, news: list[str], left: float, right: float, top: float, bottom: float) -> None:  # noqa: ANN001
        """Phase 2: the puzzle as designed cards instead of terminal text: where you are (room and terminal), THE SCENE,
        WHAT TO DO (with the panel's facts), YOUR CLUES, the latest message (a wrong answer in red, a hint in amber,
        anything else in white) and the attempts left. Bold text on black boxes, nothing cut off."""
        if view is None:
            return
        frames: list = []
        width = right - left

        def card(y: float, label: str, body: str, colour, scale: float = 0.048, accent=None, h_min: float = 0.0):  # noqa: ANN001, ANN202
            t = OnscreenText(text=body, pos=(left + 0.05, 0), scale=scale, fg=colour, font=self.fonts.text,
                             align=TextNode.ALeft, wordwrap=(width - 0.10) / scale, parent=self.aspect2d, mayChange=True)
            rows = max(1, t.textNode.getNumRows())
            h = max(h_min, 0.085 + rows * scale * t.textNode.getLineHeight() + 0.03)
            box = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.84), frameSize=(left, right, y - h, y), parent=self.aspect2d)
            DirectFrame(frameColor=accent or (0.62, 0.05, 0.06, 1), frameSize=(left, left + 0.008, y - h, y), parent=box)
            lab = OnscreenText(text=label, pos=(left + 0.05, y - 0.055), scale=0.040, fg=accent or theme.RED_TEXT,
                               font=self.fonts.title, align=TextNode.ALeft, parent=self.aspect2d)
            t.setPos(left + 0.05, y - 0.105)
            box.setBin("fixed", 3)
            for n in (lab, t):
                n.setBin("fixed", 12)
            frames.extend([box, lab, t])
            return y - h - 0.025

        y = top
        kicker = OnscreenText(text=f"TERMINAL  //  {view.room_name.upper()}", pos=(left + 0.01, 0.745), scale=0.036,
                              fg=theme.RED_TEXT, font=self.fonts.title, align=TextNode.ALeft, parent=self.aspect2d)
        frames.append(kicker)
        y -= 0.04
        if view.solved:
            y = card(y, "SOLVED", f"{view.title}: done. The way on is open.", (0.55, 1.0, 0.60, 1), 0.056,
                     (0.25, 0.75, 0.30, 1))
        what = view.instructions.strip()
        facts = [f for f in view.facts if f.strip()]
        if facts:
            what += "\n" + "\n".join(f"-  {f}" for f in facts[:6])
        y = card(y, "THE SCENE", view.description.strip(), theme.WHITE)
        y = card(y, "WHAT TO DO", what, theme.WHITE, 0.050, theme.AMBER)
        if view.locked_by_clues:
            clues = f"{view.missing_clues} clue(s) still missing: explore the level, then come back."
        elif view.relevant_clues:
            clues = "\n".join(f"-  {c}" for c in view.relevant_clues[:4])
        else:
            clues = f"You have found {view.clue_count} clue(s). Press CLUES FOUND (or J) to read them."
        if y - 0.2 > bottom:
            y = card(y, "YOUR CLUES", clues, (1.0, 0.86, 0.55, 1), 0.044, theme.AMBER)
        shown = False
        if news and y - 0.16 > bottom:
            text = " ".join(news[-3:])
            wrong = "WRONG" in text.upper() or "LOCK" in text.upper()
            colour = (1.0, 0.55, 0.50, 1) if wrong else ((1.0, 0.80, 0.35, 1) if "HINT" in text.upper() else theme.WHITE)
            card(y, "MESSAGE", text[:360], colour, 0.044, (0.85, 0.15, 0.12, 1) if wrong else theme.AMBER)
            shown = True
        if view.max_attempts and not view.solved:
            pips = OnscreenText(text="ATTEMPTS LEFT  " + "  ".join("■" if i < view.attempts_left else "□"
                                                                   for i in range(view.max_attempts)),
                                pos=(right, 0.745), scale=0.036, fg=theme.WHITE, font=self.fonts.text,
                                align=TextNode.ARight, parent=self.aspect2d)
            self.text_box(pips, 0.8, 0.25)
            frames.append(pips)
        self._frames = getattr(self, "_frames", []) + frames
        return shown

    def _puzzle_interface(self, state, view):  # noqa: ANN001, ANN202
        """The graphical control panel of the puzzle on screen (Phase 4), or None (solved, locked, no panel)."""
        puzzle = getattr(state, "puzzle", None)
        if view is None or puzzle is None or not view.can_answer:
            return None
        current = self.puzzle_iface
        if current is None or current.puzzle_id != view.puzzle_id or self._iface_state is not state:
            # reopening an unfinished puzzle brings back the panel as it was left (same puzzle object only)
            cached = self._iface_cache.get(view.puzzle_id)
            current = cached[1] if cached is not None and cached[0] is puzzle else puzzle_ui.interface_for(puzzle)
            self._iface_cache[view.puzzle_id] = (puzzle, current)
            self.puzzle_iface, self._iface_state = current, state
            if current is not None and current.answer() and not self.entry.get():
                self.entry.enterText(current.answer())
        if current is not None and current.kind == "password" and self.entry.get() != current.text:
            current.press("type", self.entry.get())  # the terminal mirrors what is typed in the answer box
        return current

    SOLVED_CLOSE_SECONDS = 2.6  # Phase 2: long enough to see the ACCESS GRANTED stamp

    def _auto_close_solved_puzzle(self, state, dt: float) -> None:  # noqa: ANN001
        """Phase 4: a SOLVED puzzle closes by itself after a moment and the game says so. An unfinished puzzle never
        closes by itself. (Auto-Play closes its puzzles itself, exactly as before.)"""
        puzzle = getattr(state, "puzzle", None)
        if self.autoplay is not None or puzzle is None or not type(state).__name__.startswith("Puzzle") \
                or not puzzle.solved or self._settings_open:
            self._solved_timer = 0.0
            return
        self._solved_timer = getattr(self, "_solved_timer", 0.0) + dt
        if self._solved_timer >= self.SOLVED_CLOSE_SECONDS:
            self._solved_timer = 0.0
            title = puzzle.title
            self.submit("ok")
            if self.manager.current is state:  # still here: leave like the CONTINUE button
                self.submit("return")
            self.show_toast(f"PUZZLE COMPLETE: {title}", 4.0)

    def _interface_changed(self) -> None:
        model = self.puzzle_iface
        if model is not None:
            self.entry.enterText(model.answer())
        self._screen_key = None
        self.refresh()

    def press_interface(self, *action) -> None:  # noqa: ANN002
        """Press one control of the puzzle panel on screen (used by the Auto-Play demo and the tests)."""
        model = self.puzzle_iface
        if model is not None:
            model.press(*action)
            self._interface_changed()

    def _submit_answer(self) -> None:
        answer = self.entry.get().strip()
        if answer:
            self.submit("submit " + answer)

    # ----- field HUD, documents and sound -----------------------------------------------------------------------
    # ----- discoveries, journal and map -----------------------------------------------------------------------
    def _toggle_map(self) -> None:
        if isinstance(self.manager.current, FieldState) and not self.entry["focus"]:
            self.map.toggle_full()
            self.audio.sfx("ui_click", 0.5)
            hud = (self.hud_frame, self.hud_rule, self.hud_title, self.hud, self.hud_status, self.alert, self.prompt,
                   self.controls, *self._buttons,
                   *(getattr(self, n) for n in ("goal_text", "goal_arrow", "blood_back", "blood_fill", "blood_text",
                                                "threat_text", "threat_arrow", "room_banner", "assist_text", "toast")
                     if getattr(self, n, None) is not None))
            for node in hud:
                node.hide() if self.map.full else node.show()
            if not self.map.full:
                for n in ("threat_arrow", "goal_arrow"):  # shown again by the HUD only when it has something to say
                    if getattr(self, n, None) is not None:
                        getattr(self, n).hide()
            if self.map.full:
                self.disc_frame.hide()

    def _collect_discoveries(self, state: FieldState) -> None:
        """New notes and clues found on entering a room go into the journal, and clues show in a DISCOVERY panel."""
        seen = getattr(self, "_journal_rooms", None)
        if seen is None or getattr(self, "_journal_level", None) is not state:
            self._journal_rooms, self._journal_level = set(), state
            seen = self._journal_rooms
        for room, lines in state.room_notes.items():
            if (id(state), room) in seen:
                continue
            seen.add((id(state), room))
            name = state.mission.name_of(room)
            arrival = list(state.mission.arrival_lines(room))
            clues = [line for line in lines if line not in arrival]
            for line in arrival:
                tab = "PHOTOGRAPHS" if "photo" in line.lower() else "NOTES"
                self._journal_add(tab, f"{state.level_code}  {name}", line)
            for line in clues:
                self._journal_add("CLUES", f"{state.level_code}  {name}", self._clue_entry(state, line))
            if clues:
                self.show_discovery("DISCOVERY  -  " + name.upper(), "\n".join(clues))

    @staticmethod
    def _clue_entry(state, line: str) -> str:
        """Phase 2: the notebook keeps the whole clue, not the text game's "#1 Title. Type clues to read it." line."""
        import re
        found = re.match(r"#(\d+) .*Type clues to read it\.$", line)
        board = getattr(state, "board", None)
        if not found or board is None:
            return _window_words(line)
        held = board.clues_held
        number = int(found.group(1))
        if not 0 < number <= len(held):
            return _window_words(line)
        return f"#{number} {board.clue_text(held[number - 1])}"

    @property
    def journal(self) -> dict:
        """Phase 2: the notebook of the lead being played, kept across levels (persistence/journal_store.py). Each
        state manager has its own, so Auto-Play and the tutorial never write into the player's notebook."""
        from persistence import journal_store
        m = self.manager
        session = getattr(m, "session", None)
        lead = getattr(getattr(session, "lead", None), "id", None) or "none"
        books = m.__dict__.setdefault("_journals", {})
        if lead not in books:
            books[lead] = journal_store.load(m.profile, lead) if lead != "none" else journal_store.empty()
        return books[lead]

    def _journal_add(self, tab: str, where: str, text: str) -> None:
        book = self.journal
        if (where, text) not in book[tab]:
            book[tab].append((where, text))
            from persistence import journal_store
            session = getattr(self.manager, "session", None)
            lead = getattr(getattr(session, "lead", None), "id", None)
            if lead and not getattr(session, "test_mode", False):
                journal_store.save(self.manager.profile, lead, book)
                if self._achievements_count():
                    self.achievements.notebook_size(sum(len(v) for v in book.values()))

    def show_discovery(self, title: str, text: str, seconds: float = 6.0) -> None:
        self.disc_title.setText(title)
        self.disc_text.setText(_window_words(text))
        rows = max(1, self.disc_text.textNode.getNumRows())
        self.disc_frame["frameSize"] = (-0.9, 0.9, 0.04 - rows * 0.045 * 1.2 - 0.06, 0.2)
        self.disc_frame.setPos(0, 0, -0.42)
        self.disc_frame.show()
        self._disc_time = seconds
        self.audio.sfx("ui_notify", 0.8)

    def toggle_journal(self, tab: str | None = None) -> None:
        """J: the clue notebook (Phase 2: an open book, NEXT / PREVIOUS PAGE, four bookmarks). J again closes it."""
        from ui.notebook import ClueNotebook
        if self._notebook is not None and tab is None:
            self._notebook.destroy()
            self._notebook = None
            self._journal_open = False
            return
        if self.entry["focus"] and tab is None and not type(self.manager.current).__name__.startswith("Puzzle"):
            return
        self._journal_tab = tab or self._journal_tab
        if self._notebook is not None:
            self._notebook.show_tab(self._journal_tab)
            return
        self._journal_open = True
        self._notebook = ClueNotebook(self, self.journal, self._journal_tab, on_close=self._notebook_closed)

    def _notebook_closed(self) -> None:
        self._notebook = None
        self._journal_open = False

    def _close_journal(self) -> None:
        if self._journal_open:
            self.toggle_journal()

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
        if hasattr(state, "stealth_status"):
            stealth = state.stealth_status()
            status += "\n" + (stealth + "  (press C)" if stealth == "STEALTH READY" else stealth)
        self.hud_status.setText("")
        self.hud["wordwrap"] = (width - 0.08) / SMALL_SCALE
        messages = [m for m in state.messages if not m.startswith("DANGER")][-3:]
        if self.view.missing_assets:
            messages.append("MISSING APPROVED ASSET (placeholder shown): " + ", ".join(self.view.missing_assets))
        text = "\n".join(messages)
        if state.coach is not None:
            text += "\nTRAINING: " + state.coach.line(state)
        self.hud.setText(status + "\n" + _window_words(text))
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
            self.alert.setText("PAUSED" if self.autoplay is not None else "")  # the pause menu has its own title
        elif sim.state.name == "CAUGHT":
            self.alert.setText("" if self.autoplay is None else "CAUGHT")
            if sim.caught_by == "blood loss":
                self.alert.setText("")
        elif getattr(sim, "player_hidden", False):
            self.alert["fg"] = (0.55, 0.85, 1.0, 1)
            self.alert.setText("HOLDING BREATH  -  THE INFECTED CANNOT SENSE YOU")
        elif hunting:
            self.alert.setText("!  INFECTED HUNTING YOU  !")
        elif state.can_exit:
            self.alert["fg"] = theme.GREEN
            self.alert.setText("EXIT UNLOCKED  -  REACH THE DOOR")
        else:
            self.alert.setText("")
        self.alert.setPos(0, 0.62)
        self.controls.setText("WASD move   Shift run   Ctrl sneak   E use / read   M map   J journal   Q/Z turn   "
                              "wheel zoom   C hold breath   H hide   T treat   P pause   F10 sound")
        if self.view.camera_mode != OVERHEAD:  # Delivery B
            self.controls.setText("WASD move   mouse look   Shift run   Ctrl sneak   E use   F flashlight   V camera   "
                                  "M map   J journal   C hold breath   H hide   T treat   P pause   Alt cursor")
        self.toast.setPos(a - 0.06, -0.88)
        stopped = sim.state.name if sim.state.name in ("PAUSED", "CAUGHT") and self.autoplay is None else ""
        if stopped == "PAUSED" and self._settings_open:
            stopped = ""  # settings opened from a level pause it: show the settings page, not the pause menu over it
        key = ("field", id(state), round(a, 2), stopped)
        if key != self._screen_key:
            self._screen_key = key
            self._clear_buttons()
            # Phase 1 upgrade: one MENU button in the corner opens the in-game menu (map, journal, sound, settings,
            # camera, controls, pause); it replaces the four small buttons that were here
            self._button("MENU  (Tab)", self.toggle_game_menu, a - 0.42, 0.33, 0.38, scale=0.040)
            # Phase 4: the pause and caught screens get real buttons (resume, restart, leave)
            # Delivery A: a centred pause menu over a dimmed screen (RESUME, SETTINGS, BACK TO MAIN MENU ...)
            if stopped == "PAUSED":
                menu = (("RESUME (P / Esc)", self.field_action, [Action.PAUSE]),
                        ("SETTINGS", self.toggle_settings, []),
                        ("RESTART THIS LEVEL (R)", self.field_action, [Action.FIELD_RESTART]),
                        ("LEAVE THE LEVEL (B)", self.field_action, [Action.BACK]),
                        ("BACK TO MAIN MENU", self.back_to_main_menu_clicked, []))
            elif stopped == "CAUGHT":
                menu = (("TRY AGAIN (R)", self.field_action, [Action.FIELD_RESTART]),
                        ("LEAVE THE LEVEL (B)", self.field_action, [Action.BACK]))
            else:
                menu = ()
            if menu:
                veil = DirectFrame(frameColor=(0, 0, 0, 0.55), frameSize=(-a, a, -1, 1), parent=self.aspect2d)
                veil.setBin("gui-popup", 28)
                back = DirectFrame(frameColor=(0.03, 0.0, 0.01, 0.90), parent=self.aspect2d,
                                   frameSize=(-0.52, 0.52, 0.36 - len(menu) * 0.12 - 0.02, 0.62))
                back.setBin("gui-popup", 29)
                rule = DirectFrame(frameColor=theme.RED, frameSize=(-0.52, 0.52, 0.614, 0.62), parent=self.aspect2d)
                rule.setBin("gui-popup", 30)
                title = OnscreenText(text="PAUSED" if stopped == "PAUSED" else (
                    "YOU BLED OUT" if sim.caught_by == "blood loss" else "CAUGHT"), pos=(0, 0.50), scale=0.08,
                                     fg=theme.WHITE if stopped == "PAUSED" else theme.RED, font=self.fonts.title,
                                     align=TextNode.ACenter, parent=self.aspect2d)
                title.setBin("gui-popup", 31)
                if stopped == "CAUGHT" and self.view.scare_effects:  # Delivery B: hands pressed against the glass
                    if getattr(self, "_hands_tex", None) is None:
                        self._hands_tex = hands_texture()
                    hands = OnscreenImage(image=self._hands_tex, pos=(0, 0, 0), scale=(a, 1, 1), parent=self.aspect2d)
                    hands.setTransparency(TransparencyAttrib.MAlpha)
                    hands.setBin("gui-popup", 28)
                    self._frames = getattr(self, "_frames", []) + [hands]
                self._frames = getattr(self, "_frames", []) + [veil, back, rule, title]  # gone with the buttons
            for k, (label, fn, extra) in enumerate(menu):
                b = self._mbutton(label, fn, 0, 0.36 - k * 0.12, 0.90, 0.10, 0.045, extra=extra,
                                  style="solid" if k == 0 else "menu", font=self.fonts.title)
                b.setBin("gui-popup", 30)
        if not getattr(self.autoplay, "is_tutorial", False):  # the tutorial's subtitles use the bottom of the screen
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
        hidden = getattr(state.sim, "player_hidden", False)
        self.sound_log_hidden = hidden
        # zombie update: a Screamer's scream, and the gasp when the held breath ends
        for _eid in getattr(state.sim, "screams", ()):
            self.audio.sfx("zombie_growl", 1.0, rate=1.35)
            self.audio.sfx("alarm", 0.5)
            self.show_toast("A SCREAMER HAS SEEN YOU - THE INFECTED ARE COMING", 3.5)
            self.scream_count = getattr(self, "scream_count", 0) + 1
        if getattr(state.sim, "screams", None):
            state.sim.screams.clear()
        if getattr(self, "_was_hidden", False) and not hidden and state.sim.state.name == "RUNNING":
            self.audio.sfx("breathing", 0.8)  # you breathe again
            self.show_toast("YOU BREATHE AGAIN - THE INFECTED CAN SENSE YOU", 3.0)
        self._was_hidden = hidden
        if speed > 0.05 and not hidden:  # holding breath: your own steps are silent too
            self._step_distance += speed * dt
            stride = {"run": 0.95, "sneak": 0.55}.get(mode, 0.7)
            if self._step_distance >= stride:
                self._step_distance = 0.0
                self.audio.sfx("footstep", {"run": 0.9, "sneak": 0.3}.get(mode, 0.6), rate=random.uniform(0.92, 1.08))
        for _door in events.get("doors_opened", ()):
            self.audio.sfx("door_open", 0.6)
            self.doors_opened_count += 1
        for eid, name in events.get("enemy_states", {}).items():
            before = self._last_enemy_states.get(eid)
            if before != name:
                if name == "CHASE":
                    self.audio.sfx("zombie_growl", 1.0)
                    self.audio.sfx("heartbeat", 0.8)
                    if before not in ("CHASE", "ATTACK") and self.view.scare_effects and self.autoplay is None \
                            and getattr(self, "_warning_cooldown", 0.0) <= 0:
                        self.warning.show("IT HAS SEEN YOU  -  RUN, HIDE (H) OR HOLD YOUR BREATH (C)")
                        self._warning_cooldown = 10.0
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
        if hunting and not hidden:  # holding breath: no breathing sound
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
        bites = getattr(state.sim, "bites", 0)
        if bites > getattr(self, "_bites_heard", 0) and getattr(self, "_bites_sim", None) is state.sim:
            self.audio.sfx("zombie_attack", 0.9)  # final update: a bite (wounded, not dead)
            self.show_toast("BITTEN!  You are bleeding - run, hide (H) or treat (T)", 3.0)
        self._bites_heard, self._bites_sim = bites, state.sim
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
        self.taskMgr.remove("mastermind-frame")  # never leave this window's frame task behind
        if self.cinematic is not None:
            self.cinematic.finish()
        super().destroy()
