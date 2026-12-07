"""The FIELD GUIDE: an illustrated, animated explanation of every control and survival rule (Phase 1 upgrade).

It opens by itself before a first-time player's first level (once; remembered in the preferences file) and at any
time with K or MENU -> CONTROLS. Five pages:
  1. MOVE AND LOOK      the movement keys, running and sneaking, the mouse, turning, zoom and the three cameras
  2. USE THINGS         E, F, M, J, Tab, P, K, F10 and the volume keys
  3. THEY HEAR YOU      the sound-first infected: an animated noise ring for sneaking / walking / running
  4. STAY ALIVE         C hold your breath, H hide in a locker, T treat a wound (with the exact rules)
  5. YOUR GOAL          the objective line, terminals and puzzles, the exit, and every colour on the map
Each page has drawn pictures (key caps that light up, moving dots and rings), so nothing is left unexplained.
Visual only: it changes no rule. The level is paused while the guide is open.
"""
from __future__ import annotations

import math
from typing import Any

import settings

PAGES = ("MOVE AND LOOK", "USE THINGS", "THE INFECTED HEAR YOU", "STAY ALIVE", "YOUR GOAL")
WHITE = (0.97, 0.95, 0.93, 1)
TEXT = (0.86, 0.83, 0.80, 1)
GREY = (0.62, 0.58, 0.56, 1)
RED = (0.85, 0.10, 0.10, 1)
AMBER = (1.0, 0.70, 0.20, 1)
GREEN = (0.35, 1.0, 0.45, 1)
KEY_FACE = (0.16, 0.03, 0.04, 1)
KEY_LIT = (0.72, 0.07, 0.08, 1)


class FieldGuide:
    """Built on `parent` (aspect2d). `on_close` is called when the player closes it."""

    def __init__(self, app: Any, parent: Any, page: int = 0, on_close: Any = None) -> None:
        self.app = app
        self.parent = parent
        self.page = max(0, min(len(PAGES) - 1, page))
        self.on_close = on_close
        self.time = 0.0
        self.root = None
        self.anim: list[Any] = []  # (kind, nodes, data) animated each frame
        self.shown_pages: set[int] = set()
        self._build()

    # ----- small drawing helpers ------------------------------------------------------------------------------
    def _text(self, text: str, x: float, y: float, scale: float, colour=TEXT, font=None, align="left",  # noqa: ANN001
              wrap: float | None = None) -> Any:
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        al = {"left": TextNode.ALeft, "center": TextNode.ACenter, "right": TextNode.ARight}[align]
        return OnscreenText(text=text, pos=(x, y), scale=scale, fg=colour, font=font or self.app.fonts.text,
                            align=al, parent=self.root, wordwrap=(wrap / scale) if wrap else None, mayChange=True)

    def _box(self, l: float, r: float, b: float, t: float, colour, parent=None) -> Any:  # noqa: ANN001
        from direct.gui.DirectGui import DirectFrame
        return DirectFrame(frameColor=colour, frameSize=(l, r, b, t), parent=parent or self.root)

    def _key(self, label: str, x: float, y: float, w: float = 0.13, h: float = 0.12) -> Any:
        """A keyboard key cap (a lit-up animation can light it)."""
        from direct.gui.DirectGui import DirectFrame
        from panda3d.core import TextNode
        cap = DirectFrame(frameColor=KEY_FACE, frameSize=(-w / 2, w / 2, -h / 2, h / 2), pos=(x, 0, y), parent=self.root)
        DirectFrame(frameColor=(0.55, 0.05, 0.06, 1), frameSize=(-w / 2, w / 2, h / 2 - 0.006, h / 2), parent=cap)
        DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.9), frameSize=(-w / 2, w / 2, -h / 2, -h / 2 + 0.008), parent=cap)
        from direct.gui.OnscreenText import OnscreenText
        OnscreenText(text=label, pos=(0, -0.018), scale=0.054 if len(label) < 3 else 0.038, fg=WHITE,
                     font=self.app.fonts.title, align=TextNode.ACenter, parent=cap)
        return cap

    def _row(self, keys: list[str], x: float, y: float, title: str, text: str, width: float) -> list[Any]:
        """Key caps, then a bold name and one line of explanation."""
        caps = []
        cx = x
        for k in keys:
            w = max(0.13, 0.04 + 0.034 * len(k))
            caps.append(self._key(k, cx + w / 2, y, w))
            cx += w + 0.02
        tx = x + 0.56
        self._text(title, tx, y + 0.006, 0.052, WHITE, self.app.fonts.title)
        self._text(text, tx, y - 0.058, 0.041, TEXT, wrap=width - 0.58)
        return caps

    def _dot(self, x: float, y: float, r: float, colour, parent=None) -> Any:  # noqa: ANN001
        """A small diamond marker (player / infected / terminal), as on the map."""
        node = self._box(-r, r, -r, r, colour, parent)
        node.setPos(x, 0, y)
        node.setR(45)
        return node

    def _ring(self, x: float, y: float, colour) -> Any:  # noqa: ANN001
        """A noise ring drawn with LineSegs (scaled by the animation)."""
        from panda3d.core import LineSegs
        seg = LineSegs("ring")
        seg.setThickness(3.0)
        seg.setColor(*colour)
        for i in range(41):
            a = i / 40 * 2 * math.pi
            seg.drawTo(math.cos(a), 0, math.sin(a)) if i else seg.moveTo(1, 0, 0)
        node = self.root.attachNewNode(seg.create())
        node.setPos(x, 0, y)
        node.setTransparency(True)
        return node

    # ----- pages --------------------------------------------------------------------------------------------
    def _build(self) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        if self.root is not None:
            self.root.destroy()
        self.anim = []
        self.time = 0.0
        self.shown_pages.add(self.page)
        a = self.app.aspect
        self.root = DirectFrame(frameColor=(0.02, 0.0, 0.005, 1.0), frameSize=(-a, a, -1, 1), parent=self.parent,
                                state=DGG.NORMAL)
        self.root.setBin("gui-popup", 85)
        self._box(-a, a, 0.795, 0.80, (0.55, 0.04, 0.05, 1))
        self._text("FIELD GUIDE", -a + 0.10, 0.84, 0.075, WHITE, self.app.fonts.title)
        self._text(f"{self.page + 1} / {len(PAGES)}   {PAGES[self.page]}", -a + 0.62, 0.846, 0.048, AMBER,
                   self.app.fonts.title)
        # page dots
        for k in range(len(PAGES)):
            self._box(a - 0.62 + k * 0.08, a - 0.58 + k * 0.08, 0.84, 0.88, RED if k == self.page else (0.3, 0.1, 0.1, 1))
        getattr(self, f"_page{self.page + 1}")(a)
        # buttons
        colours = ((0.20, 0.01, 0.02, 0.95), (0.62, 0.05, 0.06, 1), (0.36, 0.02, 0.03, 1), (0.12, 0.10, 0.10, 0.6))
        last = self.page == len(PAGES) - 1
        buttons = [("< BACK", self.prev, -0.70, self.page > 0), ("CLOSE (Esc)", self.close, 0.0, True),
                   ("START PLAYING" if last else "NEXT >", self.close if last else self.next, 0.70, True)]
        self.buttons = {}
        for label, fn, x, enabled in buttons:
            if not enabled:
                continue
            b = DirectButton(text=label, text_font=self.app.fonts.title, text_scale=0.045, text_fg=WHITE,
                             frameSize=(-0.30, 0.30, -0.045, 0.07), frameColor=colours, relief=DGG.FLAT,
                             pos=(x, 0, -0.90), command=fn, parent=self.root, clickSound=self.app._click,
                             rolloverSound=self.app._hover)
            self.buttons[label] = b

    def _page1(self, a: float) -> None:
        x, w = -a + 0.12, 2 * a - 0.24
        self._text("You walk through each level yourself. These keys move you and the camera.", x, 0.70, 0.040, WHITE,
                   wrap=w)
        # a WASD cross that lights up in turn, with a dot that walks the matching way
        cx, cy = -a + 0.40, 0.42
        caps = {"W": self._key("W", cx, cy + 0.12), "A": self._key("A", cx - 0.12, cy), "S": self._key("S", cx, cy),
                "D": self._key("D", cx + 0.12, cy)}
        arena = self._box(cx - 0.20, cx + 0.20, cy - 0.50, cy - 0.12, (0.08, 0.02, 0.03, 1))
        walker = self._dot(cx, cy - 0.31, 0.022, WHITE)
        self.anim.append(("wasd", (caps, walker), (cx, cy - 0.31)))
        self._text("W A S D or the arrow keys", cx - 0.22, cy - 0.58, 0.032, GREY)
        rows = [(["Shift"], "RUN", "Fast, but LOUD: the infected hear you from far away."),
                (["Ctrl"], "SNEAK", "Slow and SILENT: the infected cannot hear you."),
                (["Mouse"], "LOOK AROUND", "Move the mouse to look. Alt shows the mouse pointer."),
                (["Q", "Z"], "TURN THE CAMERA", "Turns the view 45 degrees left / right (useful in Eagle Eye)."),
                (["Wheel", "+", "-"], "ZOOM", "Closer or further. Zooming far out switches to Eagle Eye."),
                (["V"], "CAMERA VIEW", "Third person (behind you)  ->  Eagle Eye (from above)  ->  first person.")]
        for k, (keys, title, text) in enumerate(rows):
            self._row(keys, -a + 0.80, 0.56 - k * 0.205, title, text, a - (-a + 0.80) - 0.08)

    def _page2(self, a: float) -> None:
        x = -a + 0.12
        self._text("Walk up to something and press its key. A prompt at the bottom of the screen tells you when.",
                   x, 0.70, 0.040, WHITE, wrap=2 * a - 0.24)
        rows = [(["E"], "USE / READ", "Open a terminal (its puzzle), read a document or a note, open the exit door."),
                (["F"], "FLASHLIGHT", "On / off. Dark rooms are easier to see with it."),
                (["M"], "MAP", "The whole level: rooms, doors, terminals, the exit, the infected you know about."),
                (["J"], "JOURNAL", "Every clue, document, photo and note you found. Puzzles need them."),
                (["Tab"], "MENU", "Map, journal, sound and settings, camera, this guide, pause."),
                (["P"], "PAUSE", "Stops the level. R restarts it, B leaves it."),
                (["K"], "THIS GUIDE", "Opens the Field Guide again at any time."),
                (["F10"], "SETTINGS", "Sound, voices, brightness, camera, survival help, graphics.")]
        half = (len(rows) + 1) // 2
        col_w = a - 0.10
        for k, (keys, title, text) in enumerate(rows):
            col, row = divmod(k, half)
            self._row(keys, -a + 0.12 + col * col_w, 0.52 - row * 0.26, title, text, col_w - 0.08)

    def _page3(self, a: float) -> None:
        x, w = -a + 0.12, 2 * a - 0.24
        self._text("The infected find you mainly by SOUND. Your footsteps travel round corners and through doors.",
                   x, 0.70, 0.042, WHITE, wrap=w)
        lanes = [("STANDING STILL / SNEAKING (Ctrl)", "no sound: they do not hear you", 0.0, GREEN),
                 ("WALKING", "a little sound: heard only close by (about 2 tiles)", 0.16, AMBER),
                 ("RUNNING (Shift)", "a lot of sound: heard far away (about 8 tiles), they come running", 0.40, RED)]
        for k, (title, text, size, colour) in enumerate(lanes):
            y = 0.40 - k * 0.36
            px = -a + 0.55
            self._box(-a + 0.15, -a + 1.05, y - 0.16, y + 0.16, (0.07, 0.02, 0.03, 1))
            self._dot(px, y, 0.025, WHITE)
            zombie = self._dot(-a + 0.98, y, 0.025, colour if size else (0.5, 0.45, 0.45, 1))
            if size:
                ring = self._ring(px, y, colour)
                self.anim.append(("ring", (ring, zombie), (px, y, size, -a + 0.98, size > 0.3)))
            self._text(title, -a + 1.15, y + 0.03, 0.044, colour, self.app.fonts.title)
            self._text(text, -a + 1.15, y - 0.04, 0.036, TEXT, wrap=a - (-a + 1.15) - 0.1)
        self._text("They SEE you only when you are right next to them (about 1.5 tiles). Once one is chasing you, "
                   "your running keeps it on your trail. To lose it: stop running, sneak away, hide in a locker or "
                   "hold your breath.", x, -0.68, 0.038, WHITE, wrap=w)

    def _page4(self, a: float) -> None:
        x = -a + 0.12
        self._text("Three ways to survive when the infected come for you.", x, 0.70, 0.042, WHITE, wrap=2 * a - 0.24)
        room = int(settings.STEALTH_ROOM_NOTICE_SECONDS)
        corridor = int(settings.STEALTH_CORRIDOR_SECONDS)
        rest = int(settings.STEALTH_COOLDOWN_SECONDS)
        rows = [(["C"], "HOLD YOUR BREATH",
                 "The infected lose you at once. Started in a room, it protects you until you actually leave that "
                 f"room (a {room} s reminder is shown). Started in a corridor, it lasts {corridor} s. Then rest "
                 f"{rest} s before you can do it again."),
                (["H"], "HIDE IN A LOCKER",
                 "Every room except the start room has a locker. Stand at it and press H; press H again to come out. "
                 "It fails if a chasing infected is right behind you (get a little distance first)."),
                (["T"], "TREAT A WOUND",
                 f"An attack makes you bleed (about a minute until you collapse; running bleeds faster). T stops it. "
                 f"You start with {settings.TREATMENTS_PER_LEVEL} treatment; every puzzle you solve gives one more "
                 f"(up to {settings.TREATMENTS_MAX}).")]
        for k, (keys, title, text) in enumerate(rows):
            y = 0.50 - k * 0.36
            self._row(keys, x + 0.05, y, title, text, 2 * a - 0.30)
        # a little locker animation: the dot walks in, the locker door closes, the infected walks past
        lx, ly = a - 0.45, -0.70
        self._box(lx - 0.06, lx + 0.06, ly - 0.12, ly + 0.12, (0.25, 0.25, 0.27, 1))
        door = self._box(lx - 0.06, lx + 0.06, ly - 0.12, ly + 0.12, (0.42, 0.42, 0.45, 1))
        door.setTransparency(True)
        walker = self._dot(lx - 0.40, ly, 0.022, WHITE)
        zombie = self._dot(lx + 0.40, ly - 0.22, 0.022, RED)
        self.anim.append(("locker", (door, walker, zombie), (lx, ly)))

    def _page5(self, a: float) -> None:
        x, w = -a + 0.12, 2 * a - 0.24
        self._text("What to do in every level", x, 0.70, 0.046, WHITE, self.app.fonts.title)
        steps = ["Read the OBJECTIVE line at the top of the screen: it always says what to do next and where.",
                 "Find the terminals (red on the map) and press E to open their puzzles. The clues you collect (J) "
                 "help you solve them.",
                 "When every puzzle is solved the exit unlocks: the screen says EXIT UNLOCKED and the exit turns "
                 "green. Walk to it and press E.",
                 "Get caught or bleed out? Try again (R) from the start of the level."]
        for k, text in enumerate(steps):
            y = 0.58 - k * 0.15
            self._text(str(k + 1), x + 0.02, y - 0.01, 0.05, RED, self.app.fonts.title)
            self._text(text, x + 0.10, y, 0.037, TEXT, wrap=w * 0.55)
        # the map legend
        lx = 0.30
        self._text("THE MAP (M)", lx, 0.62, 0.046, WHITE, self.app.fonts.title)
        legend = [((1, 1, 1, 1), "You (the arrow shows where you face)"), ((1, 0.25, 0.2, 1), "Terminal to solve"),
                  ((0.35, 1, 0.45, 1), "Terminal solved / exit unlocked"), ((1, 0.7, 0.2, 1), "Exit (locked)"),
                  ((1, 0.85, 0.3, 1), "Notes and clues"), ((0.6, 0.8, 1, 1), "Place to check"),
                  ((0.25, 0.95, 0.45, 1), "Hiding locker you found"), ((0.95, 0.12, 0.12, 1), "Infected: normal"),
                  ((1.0, 0.55, 0.05, 1), "Infected: fast"), ((0.78, 0.25, 1.0, 1), "Infected: strong (hears well)"),
                  ((0.95, 0.95, 0.35, 1), "Infected: screamer (calls the others)")]
        from ui.map_view import ENEMY_COLOURS
        legend[-1] = (ENEMY_COLOURS.get("screamer", legend[-1][0]), legend[-1][1])
        for k, (colour, text) in enumerate(legend):
            y = 0.52 - k * 0.11
            dot = self._dot(lx + 0.03, y + 0.012, 0.02, colour)
            if k == 0:
                self.anim.append(("pulse", (dot,), None))
            self._text(text, lx + 0.09, y, 0.036, TEXT)

    # ----- animation and navigation -----------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        """Gentle, looping animations: key caps light up in turn, noise rings grow and fade, a locker closes."""
        self.time += dt
        t = self.time
        for kind, nodes, data in self.anim:
            if kind == "wasd":
                caps, walker = nodes
                order = ("W", "D", "S", "A")
                lit = order[int(t / 0.9) % 4]
                for k, cap in caps.items():
                    cap["frameColor"] = KEY_LIT if k == lit else KEY_FACE
                bx, by = data
                step = (t % 0.9) / 0.9
                dx, dy = {"W": (0, 1), "S": (0, -1), "A": (-1, 0), "D": (1, 0)}[lit]
                walker.setPos(bx + dx * 0.12 * math.sin(step * math.pi), 0, by + dy * 0.12 * math.sin(step * math.pi))
            elif kind == "ring":
                ring, zombie = nodes
                px, py, size, zx, comes = data
                phase = (t % 1.6) / 1.6
                ring.setScale(max(0.001, size * phase))
                ring.setAlphaScale(1.0 - phase)
                if comes:  # the infected walks towards a running player, then starts again
                    k = (t % 4.0) / 4.0
                    zombie.setPos(zx - (zx - px - 0.08) * k, 0, py)
            elif kind == "locker":
                door, walker, zombie = nodes
                lx, ly = data
                k = (t % 5.0) / 5.0
                inside = k > 0.35
                walker.setPos(lx - 0.40 + min(1.0, k / 0.35) * 0.40, 0, ly)
                walker.setAlphaScale(0.0 if inside else 1.0)
                door.setAlphaScale(1.0 if inside else 0.25)
                zombie.setPos(lx + 0.40 - k * 0.80, 0, ly - 0.22)
            elif kind == "pulse":
                nodes[0].setScale(1.0 + 0.25 * math.sin(t * 4.0))

    def next(self) -> None:
        if self.page < len(PAGES) - 1:
            self.page += 1
            self._build()

    def prev(self) -> None:
        if self.page > 0:
            self.page -= 1
            self._build()

    def close(self) -> None:
        self.destroy()
        if self.on_close is not None:
            self.on_close()

    def destroy(self) -> None:
        if self.root is not None:
            self.root.destroy()
            self.root = None
        self.anim = []
