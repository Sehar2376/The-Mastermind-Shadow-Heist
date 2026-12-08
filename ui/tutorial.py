"""The first-time animated tutorial (Phase 2): a narrated, subtitled walk-through played on the REAL game.

A new player sees it right after the title screen, in place of the old "Have you played before?" question; anyone can
watch it again from the main menu (WATCH TUTORIAL). It is not a pre-recorded film: the real level 1.1 is played by a
scripted player on a throw-away sandbox (its own state manager, profile and save, like Auto-Play), so every move,
door, terminal, puzzle panel, infected, locker, wound and menu on screen is the game itself. Nothing is saved and the
campaign is never touched.

The narrator speaks every line (assets/audio/voice/tut_*.ogg, made offline with tools/gen_tutorial_voice.py) and each
line is shown as a subtitle, cut into short parts timed to the speech. While a control is explained, its key cap
lights up on the key panel at the moment the scripted player presses it, and the part of the screen being explained
(the NEXT arrow, the minimap, the blood bar) is framed by a pulsing red box.

Skip: Escape or SKIP TUTORIAL at any time. Replay: REPLAY at any time, or REPLAY TUTORIAL on the last card. Either way
the player ends on the main menu (Player Mode, with the Developer Mode switch in the corner).

The script (chapters, keys and every spoken line with its length) is data/tutorial_script.json.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from ui.autoplay import AutoPlay

SCRIPT_FILE = Path(__file__).resolve().parents[1] / "data" / "tutorial_script.json"
LEVEL = "1.1"
TITLE_CARD = 1.1  # seconds: a chapter's title on a full black screen (fades in, holds, fades out)
WHITE = (0.97, 0.95, 0.93, 1)
TEXT = (0.88, 0.85, 0.82, 1)
GREY = (0.60, 0.56, 0.54, 1)
RED = (0.85, 0.10, 0.10, 1)
DARK_RED = (0.45, 0.03, 0.04, 1)
AMBER = (1.0, 0.70, 0.20, 1)
KEY_FACE = (0.13, 0.02, 0.03, 0.95)
KEY_LIT = (0.80, 0.08, 0.09, 1)
# the key panel label for each key name the script uses -> the Panda3D key names that light it
KEY_NAMES = {"W": ("w", "arrow_up"), "A": ("a", "arrow_left"), "S": ("s", "arrow_down"), "D": ("d", "arrow_right"),
             "Shift": ("lshift", "shift"), "Ctrl": ("lcontrol", "control"), "Esc": ("escape",), "Enter": ("enter",),
             "Mouse": ("mouse",), "Wheel": ("wheel",), "Q": ("q",), "Z": ("z",), "V": ("v",), "M": ("m",),
             "E": ("e",), "J": ("j",), "H": ("h",), "T": ("t",), "C": ("c",), "Tab": ("tab",), "K": ("k",),
             "P": ("p",)}
KEY_HINTS = {"W": "forward", "A": "left", "S": "back", "D": "right", "Shift": "run (loud)", "Ctrl": "sneak (silent)",
             "Esc": "skip tutorial", "Enter": "enter the level", "Mouse": "look around", "Wheel": "zoom",
             "Q": "turn left", "Z": "turn right", "V": "change view", "M": "full map", "E": "use",
             "J": "journal", "H": "hide / come out", "T": "treat a wound", "C": "hold your breath", "Tab": "menu",
             "K": "Field Guide", "P": "pause"}


def load_script(path: Path = SCRIPT_FILE) -> dict:
    """The tutorial script: {"chapters": [{"id", "title", "keys", "lines": [{"key", "text", "seconds"}]}]}."""
    return json.loads(path.read_text(encoding="utf-8"))


def subtitle_parts(text: str, limit: int = 64) -> list[str]:
    """Cut one spoken line into short subtitle parts (sentences, then commas or colons when a sentence is long)."""
    parts: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if len(sentence) <= limit:
            parts.append(sentence)
            continue
        current = ""
        for piece in re.split(r"(?<=[,:])\s+", sentence):
            if current and len(current) + 1 + len(piece) > limit:
                parts.append(current)
                current = piece
            else:
                current = f"{current} {piece}".strip()
        if current:
            parts.append(current)
    out: list[str] = []
    for p in parts:  # still too long (no comma to cut at): cut into even halves at a space
        while len(p) > limit:
            words = p.split()
            best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(p) / 2))
            out.append(" ".join(words[:best]))
            p = " ".join(words[best:])
        out.append(p)
    return [p for p in out if p]


def part_at(text: str, elapsed: float, length: float) -> tuple[int, str]:
    """(index, text) of the subtitle part being spoken `elapsed` seconds into a line `length` seconds long. The parts
    share the time in proportion to their length in letters (the narrator speaks at an even pace)."""
    parts = subtitle_parts(text)
    if not parts:
        return 0, ""
    total = sum(len(p) for p in parts)
    at = max(0.0, min(1.0, elapsed / length if length > 0 else 1.0)) * total
    run = 0
    for i, p in enumerate(parts):
        run += len(p)
        if at < run:
            return i, p
    return len(parts) - 1, parts[-1]


class TutorialPlay(AutoPlay):
    """The scripted player and director (a frame-by-frame generator, like Auto-Play)."""

    is_tutorial = True

    def __init__(self, app: Any, pace: float = 1.0, original: tuple | None = None, with_intro: bool = True) -> None:
        super().__init__(app, "emma", pace=pace, original=original, level=LEVEL)
        from ui.story_intro import load_slides
        self.script = load_script()
        self.chapters = self.script["chapters"]
        self.slides = load_slides()
        self.lines = {ln["key"]: ln for ch in self.chapters for ln in ch["lines"]}
        self.lines.update({sl["key"]: sl for sl in self.slides})
        self.with_intro = with_intro
        self.skip_intro = False
        self.slide_index = -1
        self.phase = "intro" if with_intro else "tutorial"
        self.chapter_index = -1
        self.chapter: dict | None = None
        self.title_card = 0.0          # seconds the big chapter title is still shown
        self.line_key: str | None = None
        self.line_time = 0.0
        self.flashes: dict[str, float] = {}  # key-panel name -> seconds it stays lit
        self.highlight: str | None = None    # "next", "minimap", "blood" or "route": framed on screen
        self.camera_free = False             # True while the tutorial turns the camera itself (Auto-Play's follow off)
        self.spoken: list[str] = []          # every line spoken, in order (tests)
        self.chapters_shown: list[str] = []
        self.shown: list[str] = []           # what was demonstrated (tests): "walk", "run", "map", "puzzle", ...
        self.ended = False
        self.time = 0.0
        self._staggered: dict = {}
        self._gen = self._tutorial()

    # ----- frame ----------------------------------------------------------------------------------------------
    def step(self, dt: float) -> None:
        self.time += dt
        self.title_card = max(0.0, self.title_card - dt)
        for k in list(self.flashes):
            self.flashes[k] -= dt
            if self.flashes[k] <= 0:
                del self.flashes[k]
        if self.line_key is not None:
            self.line_time += dt
        for enemy, until in list(self._staggered.items()):
            if self.time >= until:
                enemy.__dict__.pop("update", None)
                del self._staggered[enemy]
        super().step(dt)

    def _unstagger(self, enemy: Any) -> None:
        enemy.__dict__.pop("update", None)
        self._staggered.pop(enemy, None)

    def _stagger(self, enemy: Any, seconds: float) -> None:
        """The infected stands still for a moment (its state is kept: afterwards it hunts on)."""
        enemy.update = lambda dt, sim: None
        self._staggered[enemy] = self.time + seconds

    @property
    def subtitle(self) -> str:
        if self.line_key is None:
            return ""
        line = self.lines[self.line_key]
        return part_at(line["text"], self.line_time, self._length(self.line_key))[1]

    def _length(self, key: str) -> float:
        line = self.lines[key]
        return float(line.get("seconds") or 0.4 * len(line["text"].split()))

    def lit(self, name: str) -> bool:
        """Is this key-panel key lit now (held by the scripted player, or just pressed)?"""
        if name in self.flashes:
            return True
        held = getattr(self.app, "held", set())
        return any(k in held for k in KEY_NAMES.get(name, ()))

    # ----- building blocks ------------------------------------------------------------------------------------
    def _chapter(self, cid: str):
        index = next(i for i, ch in enumerate(self.chapters) if ch["id"] == cid)
        self.chapter_index, self.chapter = index, self.chapters[index]
        self.chapters_shown.append(cid)
        self.title_card = TITLE_CARD
        self.highlight = None
        self.log.append(f"CHAPTER {cid}")
        t = 0.0
        while t < TITLE_CARD * max(self.pace, 0.25):  # the title on a black screen, then the game again
            yield
            t += self._dt
        self.title_card = 0.0

    def _say(self, key: str, after: float = 0.35):
        """Speak one line (voice + subtitle) and wait until it is over."""
        self.line_key, self.line_time = key, 0.0
        self.spoken.append(key)
        self.app.audio.play_voice(key, "narration")
        t, length = 0.0, (self._length(key) + after) * self.pace
        while t < length:
            yield
            t += self._dt
        self.line_key = None

    def _flash(self, name: str, seconds: float = 1.2) -> None:
        self.flashes[name] = seconds

    def _both(self, *gens):
        """Run several generators side by side (narration and action) until all are done."""
        alive = list(gens)
        while alive:
            keys: list[str] = []
            for g in list(alive):
                self._keys = []
                try:
                    next(g)
                except StopIteration:
                    alive.remove(g)
                keys += self._keys
            self._keys = keys
            if alive:
                yield

    def _then(self, *gens):
        for g in gens:
            yield from g

    def _hold(self, keys: list[str], seconds: float):
        """Hold keys (the real movement keys) for game seconds."""
        t = 0.0
        while t < seconds:
            self._keys = list(keys)
            yield
            t += self._dt

    def _until(self, test, seconds: float):  # noqa: ANN001
        t = 0.0
        while t < seconds and not test():  # real game seconds: the infected moves at its own speed
            yield
            t += self._dt

    def _sim(self):
        state = self._state
        return getattr(state, "sim", None)

    # ----- the sandbox ----------------------------------------------------------------------------------------
    def _make_safe(self, state: Any) -> None:
        """The tutorial never ends in a game over: being caught and bleeding out are switched off on this sandbox."""
        sim = state.sim
        sim.catch_player = lambda enemy_id: None
        original = sim._bleed

        def bleed(dt: float, _orig=original, _sim=sim) -> None:
            _orig(dt)
            _sim.blood = max(_sim.blood, 35.0)
        sim._bleed = bleed

    @staticmethod
    def _park(enemy: Any, x: float, y: float) -> None:
        """Put an infected aside, standing still, until the tutorial needs it."""
        enemy.x, enemy.y = x, y
        enemy.last_known = None
        from world.enemy import EnemyState
        enemy.state = EnemyState.PATROL
        enemy.update = lambda dt, sim: None

    @staticmethod
    def _release_enemy(enemy: Any, x: float, y: float) -> None:
        enemy.__dict__.pop("update", None)
        enemy.x, enemy.y = x, y
        enemy.path = []

    def _orbit(self, seconds: float, degrees: float):
        """Turn the camera slowly round the player (a cinematic look)."""
        view = self.app.view
        t = 0.0
        speed = degrees / max(seconds, 0.01)
        while t < seconds:
            view.cam_yaw = (view.cam_yaw + speed * self._dt) % 360.0
            yield
            t += self._dt

    # ----- the script -----------------------------------------------------------------------------------------
    def _tutorial(self):
        import settings
        from core.states import DataPaths
        from core.story_states import begin_level
        from story.session import CampaignSession
        from world.enemy import EnemyState
        app = self.app
        manager = app.manager
        paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
        session = CampaignSession.starting_at(manager.campaign, "emma", LEVEL)
        session.test_mode = True
        manager.session = session
        begin_level(manager, paths)
        manager.apply_pending()
        app.refresh()
        yield

        # 0. THE STORY (about one minute, on black, before any game picture)
        if self.with_intro:
            yield from self._story_intro()
        self.phase = "tutorial"

        # 1. HOW TO PLAY (then the real briefing of level 1.1 shows)
        yield from self._chapter("welcome")
        self._flash("Esc", 3.0)
        yield from self._say("tut2_01")

        # 2. THE BRIEFING
        yield from self._chapter("briefing")
        self.highlight = "route"
        yield from self._both(self._say("tut2_02"), self._then(self._wait(4.2), self._flash_now("Enter")))
        self.highlight = None
        app.audio.sfx("ui_click", 0.6)
        app._explore()
        manager.apply_pending()
        app.refresh()
        yield
        state = self._state
        if type(state).__name__ != "FieldState":
            self.log.append(f"TUTORIAL: expected the level, found {type(state).__name__}")
            return
        self._make_safe(state)
        sim = state.sim
        zombie = sim.enemies[0]
        home = (zombie.x, zombie.y)
        self._park(zombie, 41.5, 12.5)        # in the far room until the infected chapter

        # 3. MOVE: walk, run, sneak
        yield from self._chapter("move")
        yield from self._both(self._say("tut2_03"), self._then(
            self._wait(1.0), self._hold(["w"], 0.5), self._hold(["a"], 0.4), self._hold(["s"], 0.5),
            self._hold(["d"], 0.4), self._wait(0.3), self._hold(["d", "lshift"], 0.35), self._hold(["a", "lshift"], 0.35),
            self._wait(0.3), self._hold(["w", "lcontrol"], 0.8), self._hold(["s", "lcontrol"], 0.8)))
        self.shown += ["walk", "run", "sneak"]
        yield from self._centre(state)

        # 4. LOOK AND CAMERA
        yield from self._chapter("look")
        self.camera_free = True
        yield from self._both(self._say("tut2_04"), self._then(
            self._flash_during("Mouse", self._orbit(1.3, 50.0)),
            self._press("Q", lambda: app._turn_camera(-45)), self._wait(0.5),
            self._press("Z", lambda: app._turn_camera(45)), self._wait(0.6),
            self._press("V", app._camera_mode_key), self._wait(0.9),
            self._press("V", app._camera_mode_key), self._wait(0.9),
            self._press("V", app._camera_mode_key), self._wait(0.2),
            self._press("Wheel", lambda: app._zoom(0.88)), self._wait(0.2),
            self._press("Wheel", lambda: app._zoom(1.14))))
        if app.view.camera_mode != "third":
            app.view.set_camera_mode("third")
        self.camera_free = False
        self.shown += ["look", "camera"]

        # 5. ROUTE AND MAP
        yield from self._chapter("route")
        self.highlight = "next"
        yield from self._both(self._say("tut2_05"), self._walk(state, (16, 3), escape=False, limit=30.0))
        self.highlight = None
        self.shown.append("route")
        yield from self._both(self._say("tut2_06"), self._then(
            self._wait(0.5), self._press("M", app._toggle_map), self._wait(3.3),
            self._press("M", lambda: app._toggle_map() if app.map.full else None)))
        if app.map.full:
            app._toggle_map()
        self.shown.append("map")

        # 6. TERMINALS AND PUZZLES
        yield from self._chapter("terminal")
        tile, _room = sim.level.terminals[0]
        yield from self._walk(state, tile, escape=False, limit=20.0)
        self._flash("E")
        app._use_key()
        manager.apply_pending()
        app.refresh()
        yield
        if type(self._state).__name__.startswith("Puzzle"):
            yield from self._both(self._say("tut2_07"), self._solve(state))
            self.shown.append("puzzle")
        manager.apply_pending()
        app.refresh()
        yield
        yield from self._both(self._say("tut2_08"), self._then(
            self._wait(1.2), self._press("J", app.toggle_journal), self._wait(2.8),
            self._press("J", lambda: app.toggle_journal() if app._journal_open else None)))
        if app._journal_open:
            app.toggle_journal()
        self.shown.append("journal")

        # 7. THE INFECTED: a run is heard, it comes, it wounds
        yield from self._chapter("infected")
        self._release_enemy(zombie, 22.5, 3.5)  # in the corridor just past the Guard Post door
        yield from self._walk(state, (16, 3), escape=False, limit=10.0)
        before = sim.wounds
        yield from self._both(self._say("tut2_09"), self._then(
            self._wait(0.6), self._hold(["d", "lshift"], 0.35), self._hold(["a", "lshift"], 0.35),
            self._hold(["d", "lshift"], 0.35), self._hold(["a", "lshift"], 0.35),
            self._hear_check(zombie, sim)))
        self.shown.append("noise")
        yield from self._until(lambda: sim.wounds > before, 12.0)
        if sim.wounds == before:  # never expected: the infected could not reach the player in time
            zombie.x, zombie.y = sim.player.x + 1.0, sim.player.y
            zombie.last_known = sim.player.tile
            zombie._go(EnemyState.CHASE, sim, "tutorial")
            yield from self._until(lambda: sim.wounds > before, 6.0)
        if sim.wounds == before:
            sim.wounds += 1
            sim.bleeding = True
        self.shown.append("wound")
        self._stagger(zombie, 30.0)  # it staggers after the bite, until the player is in the locker (the head start)
        self.highlight = "blood"
        locker = min(sim.hiding_spots, key=lambda s: abs(s[0] + 0.5 - sim.player.x) + abs(s[1] + 0.5 - sim.player.y))
        yield from self._both(self._say("tut2_10"), self._walk(state, locker, run=True, escape=False, limit=8.0))
        self.highlight = None

        # 8. HIDE AND TREAT
        yield from self._chapter("hide")
        yield from self._walk(state, locker, run=True, escape=False, limit=6.0)
        yield from self._centre(state)
        yield from self._both(self._say("tut2_11"), self._then(
            self._wait(1.6), self._press("H", lambda: app._field_survival_key("hide")),
            self._wait(1.0), self._press("T", lambda: app._field_survival_key("treat"))))
        if sim.in_hiding is None:  # never expected: not on the locker; stand on it and try once more
            self._place(sim, locker)
            app._field_survival_key("hide")
        self._unstagger(zombie)  # it comes on again: it searches, but the player is hidden
        if sim.in_hiding is not None:
            self.shown.append("hide")
            for e in sim.enemies:
                if e.state in (EnemyState.CHASE, EnemyState.ATTACK):
                    e.lose_player_hiding(sim)
        if sim.bleeding:
            app._field_survival_key("treat")
        if not sim.bleeding:
            self.shown.append("treat")
        yield from self._until(lambda: self._all_calm(sim), 2.0)
        if not self._all_calm(sim):
            for e in sim.enemies:
                e.lose_player(sim)
        self._flash("H")
        app._field_survival_key("hide") if sim.in_hiding is not None else None
        yield from self._wait(0.4)

        # 9. HOLD YOUR BREATH
        yield from self._chapter("breath")
        zombie.last_known = sim.player.tile
        zombie.x, zombie.y = self._near_tile(sim, 4)
        zombie._go(EnemyState.CHASE, sim, "tutorial: heard the locker door")
        yield from self._both(self._say("tut2_12"), self._then(
            self._until(lambda: math.hypot(zombie.x - sim.player.x, zombie.y - sim.player.y) < 2.6, 2.0),
            self._press("C", app._hold_breath_key)))
        if sim.stealth_active:
            self.shown.append("breath")
        self._park(zombie, *home)              # back to its own room, out of the way

        # 10. MENU AND HELP, then the goal of every level
        yield from self._chapter("menu")
        yield from self._both(self._say("tut2_13"), self._then(
            self._wait(0.3), self._press("Tab", app.toggle_game_menu), self._wait(1.5),
            self._press("Tab", app.close_popup), self._wait(0.4),
            self._press("K", app.show_controls_help), self._wait(1.3),
            self._press("K", lambda: app._guide.close() if getattr(app, "_guide", None) is not None else None),
            self._flash_now("P")))
        if getattr(app, "_guide", None) is not None:
            app._guide.close()
        app.close_popup()
        self.shown.append("menu")
        self.camera_free = True
        self.highlight = "next"
        yield from self._both(self._say("tut2_14", after=0.6), self._orbit(self._length("tut2_14") * self.pace, 40.0))
        self.highlight = None
        self.camera_free = False
        self.ended = True
        self.log.append("TUTORIAL FINISHED")

    def _story_intro(self):
        """The story introduction: slide by slide, each faded in from black and back to black."""
        from ui.story_intro import FADE_IN, FADE_OUT, IntroSlide
        overlay = getattr(self.app, "_tutorial_overlay", None)
        for k, slide in enumerate(self.slides):
            if self.skip_intro:
                break
            self.slide_index = k
            node = IntroSlide(self.app, slide, overlay.slide_parent) if overlay is not None else None
            self.line_key, self.line_time = slide["key"], 0.0
            self.spoken.append(slide["key"])
            self.app.audio.play_voice(slide["key"], "narration")
            hold = (self._length(slide["key"]) + 0.15) * self.pace
            total = hold + FADE_OUT * max(self.pace, 0.25)
            t = 0.0
            while t < total and not self.skip_intro:
                alpha = min(1.0, t / (FADE_IN * max(self.pace, 0.25)))
                if t > hold:
                    alpha = max(0.0, 1.0 - (t - hold) / (FADE_OUT * max(self.pace, 0.25)))
                if node is not None:
                    node.update(self._dt, alpha)
                yield
                t += self._dt
            if node is not None:
                node.destroy()
            self.line_key = None
        if self.skip_intro:
            self.app.audio.stop_voice()
            self.line_key = None
        self.slide_index = -1
        self.log.append("STORY INTRO DONE" if not self.skip_intro else "STORY INTRO SKIPPED")

    # ----- small helpers for the script -----------------------------------------------------------------------
    def _press(self, name: str, fn):  # noqa: ANN001
        """Light a key on the panel and do what that key does in the game (one frame)."""
        self._flash(name)
        fn()
        self.app.refresh()
        yield

    def _hear_check(self, zombie: Any, sim: Any):
        """The infected must have heard the running; if not, the same noise again (one frame)."""
        from world.enemy import EnemyState
        if zombie.state is EnemyState.PATROL:
            zombie.hear(sim, sim.player.tile, 20.0)
        yield

    def _flash_now(self, name: str):
        self._flash(name, 1.5)
        yield

    def _flash_during(self, name: str, gen):  # noqa: ANN001
        for _ in gen:
            self._flash(name, 0.15)
            yield

    @staticmethod
    def _place(sim: Any, tile: tuple[int, int]) -> None:
        sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5

    def _near_tile(self, sim: Any, steps: int) -> tuple[float, float]:
        """A walkable tile about `steps` from the player (where the infected comes from for the breath demo)."""
        best = None
        for tile, n in self._reachable(sim.world, sim.player.tile, steps + 1).items():
            if n == steps and (best is None or tile[0] > best[0]):
                best = tile
        tile = best or sim.player.tile
        return tile[0] + 0.5, tile[1] + 0.5


class TutorialOverlay:
    """Everything drawn on top of the game while the tutorial plays: subtitles, the chapter title and progress, the
    key panel, the highlight box, SKIP / REPLAY, and the final card. Dark red and black, like the rest of the game."""

    def __init__(self, app: Any, play: TutorialPlay) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        self.app, self.play = app, play
        self.nodes: list[Any] = []
        a = app.aspect
        self.root = app.aspect2d.attachNewNode("tutorial-overlay")
        self.root.setBin("gui-popup", 95)
        self.root.setDepthWrite(False)
        self.root.setDepthTest(False)
        font, title = app.fonts.text, app.fonts.title
        # during the story introduction a solid black screen stays behind the slides, so nothing of the game shows
        # through while a slide fades in or out
        from panda3d.core import CardMaker
        cm = CardMaker("intro-black")
        cm.setFrame(-a - 0.1, a + 0.1, -1.1, 1.1)
        self.intro_black = self.root.attachNewNode(cm.generate())
        self.intro_black.setColor(0, 0, 0, 1)
        self.intro_black.setBin("gui-popup", 91)
        # the story intro's slides (below everything else of the overlay), then the chapter title cards
        self.slide_parent = self.root.attachNewNode("slides")
        self.slide_parent.setBin("gui-popup", 92)

        # a chapter's title on a FULL BLACK screen: nothing of the game shows through
        self.card_root = self.root.attachNewNode("title-card")
        self.card_root.setBin("gui-popup", 96)
        DirectFrame(frameColor=(0, 0, 0, 1), frameSize=(-a - 0.1, a + 0.1, -1.1, 1.1), parent=self.card_root)
        self.card_step = OnscreenText(text="", pos=(0, 0.30), scale=0.046, fg=AMBER, font=title,
                                      align=TextNode.ACenter, parent=self.card_root, mayChange=True)
        self.card = OnscreenText(text="", pos=(0, 0.10), scale=0.13, fg=WHITE, shadow=(0.5, 0.02, 0.02, 1), font=title,
                                 align=TextNode.ACenter, parent=self.card_root, mayChange=True)
        self.card_rule = DirectFrame(frameColor=RED, frameSize=(-0.5, 0.5, 0.045, 0.053), parent=self.card_root)
        self.card_root.setTransparency(True)
        self.card_root.hide()
        # subtitles sit low, between the blood bar (left) and SKIP / REPLAY (right), clear of the puzzle panels
        self.sub_band = DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.86), frameSize=(-0.88, 0.88, -0.985, -0.80),
                                    parent=self.root)
        DirectFrame(frameColor=(0.62, 0.05, 0.06, 1), frameSize=(-0.88, 0.88, -0.804, -0.800), parent=self.sub_band)
        self.subtitle = OnscreenText(text="", pos=(0, -0.935), scale=0.052, fg=WHITE, shadow=(0, 0, 0, 1), font=font,
                                     align=TextNode.ACenter, wordwrap=32, parent=self.root, mayChange=True)
        self.step_text = OnscreenText(text="", pos=(-0.85, -0.845), scale=0.032, fg=AMBER, font=title,
                                      align=TextNode.ALeft, parent=self.root, mayChange=True, shadow=(0, 0, 0, 1))
        self.pips = []
        n = len(play.chapters)
        for i in range(n):
            x = 0.86 - (n - i) * 0.05
            self.pips.append(DirectFrame(frameColor=(0.25, 0.05, 0.05, 1), frameSize=(0, 0.04, -0.846, -0.834),
                                         pos=(x, 0, 0), parent=self.root))
        # the key panel (right side)
        self.key_panel = self.root.attachNewNode("keys")
        self._key_nodes: list[tuple[str, Any, Any]] = []
        self._key_chapter = None
        # the highlight box
        self.box = [DirectFrame(frameColor=RED, frameSize=(0, 0, 0, 0), parent=self.root) for _ in range(4)]
        self.box_label = OnscreenText(text="", pos=(0, 0), scale=0.032, fg=AMBER, font=title, align=TextNode.ACenter,
                                      parent=self.root, mayChange=True)
        # SKIP and REPLAY (bottom right), always there
        colours = ((0.22, 0.02, 0.03, 0.95), (0.62, 0.05, 0.06, 1), (0.40, 0.03, 0.04, 1), (0.1, 0.1, 0.1, 0.6))
        self.buttons = []
        self.skip_story = DirectButton(text="SKIP STORY  >", text_font=title, text_scale=0.034, text_fg=WHITE,
                                       frameColor=colours, frameSize=(0, 0.36, -0.035, 0.055), text_pos=(0.18, -0.004),
                                       relief=DGG.FLAT, pos=(-a + 0.04, 0, -0.93), command=app.skip_story_intro,
                                       parent=self.root, clickSound=app._click, rolloverSound=app._hover)
        for k, (label, fn, w) in enumerate((("SKIP TUTORIAL  (Esc)", app.skip_tutorial, 0.46),
                                            ("REPLAY", app.replay_tutorial, 0.24))):
            x = a - 0.04 - w if k == 0 else a - 0.04 - 0.46 - 0.03 - w
            b = DirectButton(text=label, text_font=title, text_scale=0.034, text_fg=WHITE, frameColor=colours,
                             frameSize=(0, w, -0.035, 0.055), text_pos=(w / 2, -0.004), relief=DGG.FLAT,
                             pos=(x, 0, -0.93), command=fn, parent=self.root, clickSound=app._click,
                             rolloverSound=app._hover)
            self.buttons.append(b)
        self.end_nodes: list[Any] = []
        self._end_shown = False
        self.update(0.0)

    # ----- per frame ------------------------------------------------------------------------------------------
    def update(self, dt: float) -> None:  # noqa: ARG002
        play = self.play
        t = play.time
        self.subtitle.setText(play.subtitle)
        self.sub_band.show() if play.subtitle else self.sub_band.hide()
        ch = play.chapter
        if ch is not None:
            self.step_text.setText(f"STEP {play.chapter_index + 1} OF {len(play.chapters)}   -   {ch['title']}")
        for i, pip in enumerate(self.pips):
            on = i <= play.chapter_index
            cur = i == play.chapter_index
            pip["frameColor"] = (0.95, 0.15, 0.12, 1) if cur else ((0.62, 0.05, 0.06, 1) if on else (0.22, 0.05, 0.05, 1))
        # chapter title card on black: fades in, holds, fades out (the game shows again after it)
        if play.title_card > 0 and ch is not None:
            elapsed = TITLE_CARD - play.title_card
            k = max(0.0, min(1.0, elapsed / 0.25, play.title_card / 0.35))
            self.card.setText(ch["title"])
            self.card_step.setText(f"STEP {play.chapter_index + 1} OF {len(play.chapters)}")
            self.card_root.setAlphaScale(k)
            self.card_root.show()
        else:
            self.card_root.hide()
        intro = play.phase == "intro"
        self.intro_black.show() if intro else self.intro_black.hide()
        self.skip_story.show() if intro else self.skip_story.hide()
        for node in [self.step_text] + self.pips:
            node.hide() if intro or play.title_card > 0 else node.show()
        self._update_keys(t)
        # the key panel stands beside the game; on a puzzle screen the puzzle's own buttons are there instead
        self.key_panel.show() if self.app._mode in ("field", "briefing") and play.phase != "intro" \
            and play.title_card <= 0 else self.key_panel.hide()
        self._update_box(t)
        if play.finished and not self._end_shown:
            self.show_end()

    def _update_keys(self, t: float) -> None:
        from direct.gui.DirectGui import DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        play = self.play
        ch = play.chapter
        cid = ch["id"] if ch else None
        if cid != self._key_chapter:
            self._key_chapter = cid
            for _n, cap, label in self._key_nodes:
                cap.destroy()
                label.destroy()
            self._key_nodes = []
            for node in getattr(self, "_key_back", []):
                node.destroy()
            self._key_back = []
            keys = ch["keys"] if ch else []
            a = self.app.aspect
            x0, y0, step = a - 0.60, 0.12, 0.115  # below the MENU (Tab) button
            if keys:
                bottom = y0 - (len(keys) - 1) * step - 0.075
                back = DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.78), frameSize=(x0 - 0.13, a - 0.03, bottom, y0 + 0.13),
                                   parent=self.key_panel)
                DirectFrame(frameColor=(0.62, 0.05, 0.06, 1), frameSize=(x0 - 0.13, a - 0.03, y0 + 0.124, y0 + 0.13),
                            parent=back)
                OnscreenText(text="KEYS", pos=(x0 - 0.10, y0 + 0.07), scale=0.036, fg=AMBER, font=self.app.fonts.title,
                             align=TextNode.ALeft, parent=back)
                self._key_back.append(back)
            for i, name in enumerate(keys):
                y = y0 - i * step
                w = 0.19 if len(name) > 2 else 0.11
                cap = DirectFrame(frameColor=KEY_FACE, frameSize=(-w / 2, w / 2, -0.048, 0.048), pos=(x0, 0, y),
                                  parent=self.key_panel, text=name, text_font=self.app.fonts.title, text_scale=0.046,
                                  text_fg=WHITE, text_pos=(0, -0.016))
                DirectFrame(frameColor=(0.62, 0.05, 0.06, 1), frameSize=(-w / 2, w / 2, 0.041, 0.048), parent=cap)
                label = OnscreenText(text=KEY_HINTS.get(name, ""), pos=(x0 + 0.13, y - 0.014), scale=0.040, fg=TEXT,
                                     font=self.app.fonts.text, align=TextNode.ALeft, parent=self.key_panel,
                                     shadow=(0, 0, 0, 1))
                self._key_nodes.append((name, cap, label))
        for name, cap, label in self._key_nodes:
            on = play.lit(name)
            pulse = 0.5 + 0.5 * math.sin(t * 9.0)
            cap["frameColor"] = (KEY_LIT[0] * (0.85 + 0.15 * pulse), KEY_LIT[1], KEY_LIT[2], 1) if on else KEY_FACE
            cap.setScale(1.12 if on else 1.0)
            label.setFg(WHITE if on else TEXT)

    def target_bounds(self, name: str):
        """(left, right, bottom, top) on aspect2d of a HUD element the narrator is talking about, or None."""
        app = self.app
        node = None
        if name == "next":
            node = getattr(app, "goal_text", None)
        elif name == "minimap":
            node = getattr(getattr(app, "map", None), "frame", None)
        elif name == "blood":
            node = getattr(app, "blood_back", None)
        elif name == "route":
            return (0.0, app.aspect - 0.05, -0.50, 0.33)
        if node is None or node.isEmpty() or node.isHidden():
            return None
        pad = 0.03
        bounds = node.getTightBounds(app.aspect2d)
        if bounds is None and hasattr(node, "__getitem__"):
            try:  # a DirectFrame: its frame is drawn by the GUI item, so use its frameSize
                l, r, b, t = node["frameSize"]
            except (KeyError, TypeError, ValueError):
                return None
            lo = app.aspect2d.getRelativePoint(node, (l, 0, b))
            hi = app.aspect2d.getRelativePoint(node, (r, 0, t))
            bounds = (lo, hi)
        if bounds is None:
            return None
        lo, hi = bounds
        return min(lo[0], hi[0]) - pad, max(lo[0], hi[0]) + pad, min(lo[2], hi[2]) - pad, max(lo[2], hi[2]) + pad

    def _update_box(self, t: float) -> None:
        hidden = self.play.title_card > 0 or self.play.phase == "intro"
        bounds = self.target_bounds(self.play.highlight) if self.play.highlight and not hidden else None
        if bounds is None:
            for edge in self.box:
                edge.hide()
            self.box_label.setText("")
            return
        l, r, b, top = bounds
        w = 0.008
        alpha = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 6.0))
        sizes = ((l, r, top - w, top), (l, r, b, b + w), (l, l + w, b, top), (r - w, r, b, top))
        for edge, size in zip(self.box, sizes):
            edge["frameSize"] = size
            edge["frameColor"] = (0.95, 0.12, 0.10, alpha)
            edge.show()
        label = {"next": "YOUR NEXT GOAL", "minimap": "MINIMAP", "blood": "BLOOD", "route": "YOUR ROUTE"}
        self.box_label.setText(label.get(self.play.highlight, ""))
        self.box_label.setPos((l + r) / 2, b - 0.045 if b > -0.5 else top + 0.02)

    # ----- the last card --------------------------------------------------------------------------------------
    def show_end(self) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        self._end_shown = True
        app = self.app
        a = app.aspect
        for b in self.buttons + [self.skip_story]:
            b.hide()
        veil = DirectFrame(frameColor=(0.01, 0.0, 0.0, 1.0), frameSize=(-a, a, -1, 1), parent=self.root,
                           state=DGG.NORMAL)
        self.end_nodes.append(veil)
        OnscreenText(text="YOU ARE READY", pos=(0, 0.30), scale=0.15, fg=WHITE, font=app.fonts.title,
                     shadow=(0.5, 0.02, 0.02, 1), align=TextNode.ACenter, parent=veil)
        DirectFrame(frameColor=RED, frameSize=(-0.66, 0.66, 0.235, 0.245), parent=veil)
        lines = ("Move quietly: the infected hear you.   Follow the NEXT arrow.",
                 "E use   M map   J journal   H hide   C hold your breath   T treat   Tab menu   K Field Guide",
                 "Watch this tutorial again any time: main menu, WATCH TUTORIAL.")
        for i, line in enumerate(lines):
            OnscreenText(text=line, pos=(0, 0.12 - i * 0.075), scale=0.040, fg=TEXT if i != 1 else AMBER,
                         font=app.fonts.text, align=TextNode.ACenter, parent=veil)
        colours = ((0.22, 0.02, 0.03, 0.95), (0.62, 0.05, 0.06, 1), (0.40, 0.03, 0.04, 1), (0.1, 0.1, 0.1, 0.6))
        for k, (label, fn) in enumerate((("REPLAY TUTORIAL", app.replay_tutorial),
                                         ("CONTINUE TO MAIN MENU  (Enter)", app.skip_tutorial))):
            w = 0.62
            x = -0.66 + k * (w + 0.08)
            DirectButton(text=label, text_font=app.fonts.title, text_scale=0.040, text_fg=WHITE, frameColor=colours,
                         frameSize=(0, w, -0.045, 0.065), text_pos=(w / 2, -0.004), relief=DGG.FLAT,
                         pos=(x, 0, -0.22), command=fn, parent=veil, clickSound=app._click, rolloverSound=app._hover)

    def destroy(self) -> None:
        self.root.removeNode()
