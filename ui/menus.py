"""Delivery A: the cinematic title, the centred main menu, stage cards, the character collection, the pause menu and the
confirmation pop-ups, plus the field's survival HUD (blood, hiding, the assistant's arrow).

A mixin for MastermindApp (ui/panda_app.py): it only draws and calls the same commands the buttons always used
(`submit`, the states' own options), so no game rule lives here. Visual direction (from the references the owner sent):
dark, see-through panels, red and black, big condensed title type, small quiet secondary actions, a slow living 3D
background with smoke and a flickering lamp.
"""

from __future__ import annotations

import math
from typing import Any

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib

import settings
from ui import theme

MENU_MODES = ("intro", "menu", "chapters", "collection")
_MENU_BTN = ((0.0, 0.0, 0.0, 0.0), (0.55, 0.03, 0.05, 0.95), (0.42, 0.02, 0.04, 0.80), (0.1, 0.1, 0.1, 0.0))
_SMALL_BTN = ((0.0, 0.0, 0.0, 0.0), (0.40, 0.02, 0.04, 0.9), (0.30, 0.02, 0.03, 0.7), (0.1, 0.1, 0.1, 0.0))
_SOLID_BTN = ((0.30, 0.02, 0.03, 0.95), (0.70, 0.05, 0.07, 1.0), (0.50, 0.03, 0.05, 1.0), (0.12, 0.10, 0.10, 0.6))
GREEN_EDGE = (0.30, 0.78, 0.40, 1.0)
GREY = (0.45, 0.42, 0.42, 1.0)


class MenuScreens:
    """Mixed into MastermindApp."""

    # ----- small building blocks ----------------------------------------------------------------------------------
    def _mbutton(self, label: str, command: Any, x: float, y: float, w: float, h: float = 0.10,  # noqa: PLR0913
                 scale: float = 0.052, extra: list | None = None, style: str = "menu", font: Any = None,
                 parent: Any = None, fg: Any = None) -> DirectButton:
        colours = {"menu": _MENU_BTN, "small": _SMALL_BTN, "solid": _SOLID_BTN}[style]
        b = DirectButton(text=label, text_font=font or (self.fonts.title if style == "menu" else self.fonts.text),
                         text_scale=scale, text_align=TextNode.ACenter, text_fg=fg or theme.WHITE,
                         text_shadow=(0, 0, 0, 0.9),
                         text_pos=(0, -scale * 0.36), frameSize=(-w / 2, w / 2, -h / 2, h / 2), frameColor=colours,
                         relief=DGG.FLAT, pos=(x, 0, y), command=command, extraArgs=extra or [],
                         parent=parent or self.aspect2d, clickSound=self._click, rolloverSound=self._hover)
        if parent is None:
            self._buttons.append(b)
        return b

    def _label(self, text: str, x: float, y: float, scale: float, fg: Any = theme.WHITE, font: Any = None,
               align: Any = TextNode.ACenter, wrap: float | None = None, parent: Any = None) -> OnscreenText:
        node = OnscreenText(text=text, pos=(x, y), scale=scale, fg=fg, font=font or self.fonts.text, align=align,
                            parent=parent or self.aspect2d, wordwrap=wrap, mayChange=True, shadow=(0, 0, 0, 0.85))
        if parent is None:
            self._cards.append(node)
        return node

    def _panel(self, left: float, right: float, bottom: float, top: float, alpha: float = 0.82,
               edge: Any = theme.PANEL_EDGE) -> DirectFrame:
        frame = DirectFrame(frameColor=(0.02, 0.0, 0.0, alpha), frameSize=(left, right, bottom, top), parent=self.aspect2d)
        DirectFrame(frameColor=edge, frameSize=(left, right, top - 0.004, top), parent=frame)
        DirectFrame(frameColor=(edge[0], edge[1], edge[2], 0.45), frameSize=(left, right, bottom, bottom + 0.003),
                    parent=frame)
        self._frames = getattr(self, "_frames", [])
        self._frames.append(frame)
        return frame

    def _title_block(self, y: float, big: float) -> None:
        glow = theme.load_texture(self.loader, "glow_red.png")
        if glow is not None:
            img = OnscreenImage(image=glow, pos=(0, 0, y + big * 0.05), scale=(big * 6.0, 1, big * 1.7),
                                parent=self.aspect2d)
            img.setTransparency(TransparencyAttrib.MAlpha)
            img.setAlphaScale(0.55)
            self._cards.append(img)
        self._label("MASTERMIND", 0, y, big, theme.WHITE, self.fonts.title)
        self._label("SHADOW HEIST", 0, y - big * 0.78, big * 0.52, theme.RED, self.fonts.title)

    # ----- pop-ups (confirmations, small choices) -----------------------------------------------------------------
    def close_popup(self) -> bool:
        nodes = getattr(self, "_popup_nodes", [])
        if not nodes:
            return False
        for n in nodes:
            n.destroy() if hasattr(n, "destroy") else n.removeNode()
        self._popup_nodes = []
        self.popup_title = ""
        return True

    def popup(self, title: str, lines: list[str], buttons: list[tuple[str, Any]], columns: int = 0) -> None:
        """A centred dark panel over a dimmed screen that blocks clicks behind it. Esc closes it (same as CANCEL).
        columns > 0 (Phase 1 upgrade): the buttons are laid out in a grid of that many columns (a menu)."""
        self.close_popup()
        a = self.aspect
        veil = DirectFrame(frameColor=(0, 0, 0, 0.88), frameSize=(-a, a, -1, 1), parent=self.aspect2d, state=DGG.NORMAL)
        veil.setBin("gui-popup", 60)
        half_w = min(1.05, a - 0.15)
        rows = (len(buttons) + columns - 1) // columns if columns else 1
        height = 0.36 + 0.065 * len(lines) + 0.13 * (rows - 1)
        top = height / 2 + 0.06
        box = DirectFrame(frameColor=(0.04, 0.0, 0.01, 1.0), frameSize=(-half_w, half_w, -height / 2 - 0.08, top),
                          parent=veil)
        DirectFrame(frameColor=theme.RED, frameSize=(-half_w, half_w, top - 0.006, top), parent=box)
        OnscreenText(text=title, pos=(0, top - 0.11), scale=0.06, fg=theme.WHITE, font=self.fonts.title,
                     align=TextNode.ACenter, parent=box)
        for k, line in enumerate(lines):
            OnscreenText(text=line, pos=(-half_w + 0.08, top - 0.22 - k * 0.065), scale=0.042, fg=theme.TEXT,
                         font=self.fonts.text, align=TextNode.ALeft, parent=box, wordwrap=(2 * half_w - 0.16) / 0.042)
        n = columns or len(buttons)
        bw = min(0.55 if not columns else 0.90, (2 * half_w - 0.2 - 0.05 * (n - 1)) / max(1, n))
        for k, (label, fn) in enumerate(buttons):
            col, row = (k % columns, k // columns) if columns else (k, 0)
            x = -((bw + 0.05) * n - 0.05) / 2 + bw / 2 + col * (bw + 0.05)
            y = top - 0.22 - 0.065 * len(lines) - 0.08 - row * 0.13 if columns else -height / 2 + 0.0
            self._mbutton(label, fn, x, y, bw, 0.10, 0.045, style="solid" if k == 0 else "small",
                          font=self.fonts.text, parent=box)
        self._popup_nodes = [veil]
        self.popup_title = title

    # ----- the cinematic title (WelcomeState) ---------------------------------------------------------------------
    def _intro_screen(self, state: Any) -> None:
        self._enter_mode("intro")
        a = self.aspect
        self.console.setText("\n".join([getattr(state, "title", ""), getattr(state, "tagline", "")]
                                       + list(getattr(state, "lines", ()))))  # kept for tests and screen readers
        self.heading.setText("TITLE")  # (hidden here; kept for tests and screen readers)
        key = ("intro", id(state), round(a, 2))
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        self._intro_time = 0.0
        self._title_block(0.30, 0.20)
        self._label(getattr(state, "subtitle", "") or settings.SUBTITLE, 0, -0.03, 0.045, theme.GREY_TEXT,
                    self.fonts.title)
        tag = self._label(getattr(state, "tagline", ""), 0, -0.14, 0.055, theme.TEXT, self.fonts.italic)
        self._intro_lines = []
        for k, line in enumerate(getattr(state, "lines", ())):
            node = self._label(line, 0, -0.32 - k * 0.07, 0.043, theme.GREY_TEXT)
            node.setAlphaScale(0.0)
            self._intro_lines.append(node)
        tag.setAlphaScale(1.0)
        self._mbutton("CONTINUE  >", self._send, a - 0.30, -0.86, 0.40, 0.085, 0.040, extra=["ok"], style="small",
                      font=self.fonts.title)
        self._label("press Enter", a - 0.30, -0.95, 0.028, theme.GREY_TEXT)

    def _animate_intro(self, dt: float) -> None:
        if self._mode != "intro":
            return
        self._intro_time = getattr(self, "_intro_time", 0.0) + dt
        for k, node in enumerate(getattr(self, "_intro_lines", [])):
            t = self._intro_time - 0.8 - k * 0.9
            node.setAlphaScale(max(0.0, min(1.0, t / 1.2)))

    # ----- generic centred choices (Have you played before?) -------------------------------------------------------

    # ----- the main menu (HeadquartersState) ------------------------------------------------------------------------
    def _main_menu_screen(self, state: Any) -> None:
        """19 Dec 2026 redesign: a cinematic left column over the living 3D backdrop. The title, the save status, ONE
        bright main action (CONTINUE, or NEW GAME), then the other entries as a quiet list, with SETTINGS and EXIT set
        apart. Developer Mode adds a console panel on the right with the test tools (teal, see _update_mode_chip)."""
        self._enter_mode("menu")
        a = self.aspect
        self.console.setText(self._render(state, wide=True))  # kept for tests and screen readers (not drawn)
        self.heading.setText("MAIN MENU")  # (hidden here; kept for tests and screen readers)
        save = self.manager.campaign_save.progress
        dev = bool(getattr(self.manager, "dev_mode", False))
        key = ("menu", id(state), round(a, 2), len(state.options), save, self.autoplay is None, dev)
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        accent = theme.DEV if dev else theme.RED
        x0 = -a + 0.20                              # the left edge of the column
        col_w = 0.86
        shade = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.62), frameSize=(-a, x0 + col_w + 0.14, -1, 1),
                            parent=self.aspect2d)
        DirectFrame(frameColor=(accent[0], accent[1], accent[2], 0.55),
                    frameSize=(x0 + col_w + 0.135, x0 + col_w + 0.14, -1, 1), parent=shade)
        self._frames = getattr(self, "_frames", []) + [shade]
        # title
        self._label("MASTERMIND", x0, 0.70, 0.150, theme.WHITE, self.fonts.title, align=TextNode.ALeft)
        self._label("SHADOW HEIST", x0 + 0.005, 0.585, 0.080, accent, self.fonts.title, align=TextNode.ALeft)
        DirectFrame(frameColor=accent, frameSize=(x0, x0 + 0.16, 0.548, 0.556), parent=shade)
        self._label(settings.SUBTITLE, x0 + 0.20, 0.538, 0.030, theme.GREY_TEXT, self.fonts.text, align=TextNode.ALeft)
        # save status
        self._label(self._dashboard_line(), x0, 0.43, 0.032, theme.GREY_TEXT, self.fonts.text, align=TextNode.ALeft,
                    wrap=col_w / 0.032)
        index = {getattr(o, "label", str(o)): str(i + 1) for i, o in enumerate(state.options)}
        play: list[tuple[str, Any, list]] = []
        if settings.TEXT_MENU_CONTINUE in index:
            play.append(("CONTINUE", self._send, [index[settings.TEXT_MENU_CONTINUE]]))
        play.append(("NEW GAME", self._new_game_clicked, [index[settings.TEXT_MENU_NEW_GAME]]))
        if settings.TEXT_MENU_CHAPTERS in index:
            play.append(("CHAPTERS", self._send, [index[settings.TEXT_MENU_CHAPTERS]]))
        if settings.TEXT_MENU_TRAINING in index:
            play.append(("FIELD TRAINING", self._send, [index[settings.TEXT_MENU_TRAINING]]))
        extras: list[tuple[str, Any, list]] = []
        if settings.TEXT_MENU_CHARACTERS in index:
            extras.append(("CHARACTERS", self._send, [index[settings.TEXT_MENU_CHARACTERS]]))
        if settings.TEXT_MENU_INSTRUCTIONS in index:
            extras.append(("HOW TO PLAY", self._send, [index[settings.TEXT_MENU_INSTRUCTIONS]]))
        if getattr(self.manager, "campaign", None) is not None and self.autoplay is None:
            extras.append(("WATCH TUTORIAL", self.watch_tutorial, []))  # Phase 2: the animated tutorial again
        if getattr(self.manager, "campaign", None) is not None:
            extras.append(("ACHIEVEMENTS", self.show_achievements, []))  # Phase 2
        system = [("SETTINGS", self.toggle_settings, []), ("EXIT", self._send, [index[settings.TEXT_MENU_EXIT]])]
        # the main action: one solid button
        label, fn, extra = play[0]
        cx = x0 + col_w / 2
        self._mbutton(label, fn, cx, 0.30, col_w, 0.115, 0.060, extra=extra, style="solid")
        # the rest: a quiet list, text on the left, a thin accent line on the left edge when pointed at
        y = 0.165
        step = 0.083
        groups = [g for g in (play[1:], extras, system) if g]
        for k, group in enumerate(groups):
            if k:  # a thin line between the groups (play / extras / settings and exit)
                DirectFrame(frameColor=(1, 1, 1, 0.12), frameSize=(x0, x0 + col_w, y + 0.045, y + 0.047), parent=shade)
                y -= 0.03
            for label, fn, extra in group:
                b = self._mbutton(label, fn, cx, y, col_w, 0.072, 0.048, extra=extra)
                b["text_align"] = TextNode.ALeft
                b["text_pos"] = (-col_w / 2 + 0.05, -0.048 * 0.36)
                y -= step
        # bottom left: the team
        self._label("Sehar Emaan  \u00b7  Laraib Babur  \u00b7  Itrat Zahra Naz", x0, -0.93, 0.026, (0.55, 0.52, 0.52, 1),
                    self.fonts.text, align=TextNode.ALeft)
        if not dev:  # Player Mode: only what a player needs; the tools are in Developer Mode (top-right corner)
            self._show_menu_lineup(x0 + col_w + 0.16, a - 0.04)
            return
        self._menu_lineup_clear()
        self._dev_console(state, index, x0 + col_w + 0.34, a - 0.12)

    # ----- 19 Dec 2026: the survivors stand in the empty space of the main menu -------------------------------------
    LINEUP = ("emma", "ryan", "sophia", "daniel")

    def _show_menu_lineup(self, left: float, right: float) -> None:
        """Emma, Ryan, Sophia and Daniel stand to the right of the menu. Someone the story has not introduced yet is a
        black shadow with a big red question mark; once the story introduces them (the same rule as the CHARACTERS
        collection, so nothing is spoiled), they step out of the shadow slowly the next time the menu is shown."""
        try:
            self._build_menu_lineup(left, right)
        except Exception:  # noqa: BLE001 - a missing model or 3D view never closes the menu
            from ui.crash_guard import record_error
            record_error("menu lineup")
            self._menu_lineup_clear()

    def _build_menu_lineup(self, left: float, right: float) -> None:
        from core.extra_states import collection_reveals
        from panda3d.core import (AmbientLight, Camera, DirectionalLight, NodePath, PerspectiveLens, Spotlight,
                                  TextNode as TN)
        from story.collection import MODELS
        from ui.field_view import AnimatedBody
        self._menu_lineup_clear()
        if getattr(self.manager, "campaign", None) is None:
            return
        reveals = collection_reveals(self.manager)
        known = {cid for cid in self.LINEUP if reveals.get(cid, 0) > 0}
        before = getattr(self, "_lineup_known", None)
        fresh = set() if before is None else known - before  # newly introduced since the menu was last shown
        self._lineup_known = known
        root = NodePath("menu-lineup")
        amb = AmbientLight("lineup-amb")
        amb.setColor((0.95, 0.88, 0.86, 1))
        root.setLight(root.attachNewNode(amb))
        key = Spotlight("lineup-key")
        key.setColor((3.4, 3.1, 2.8, 1))
        key.getLens().setFov(55)
        k = root.attachNewNode(key)
        k.setPos(-1.2, -4.5, 4.2)
        k.lookAt(0, 0, 1.0)
        root.setLight(k)
        rim = DirectionalLight("lineup-rim")
        rim.setColor((0.95, 0.12, 0.09, 1))
        r = root.attachNewNode(rim)
        r.setHpr(165, -12, 0)
        root.setLight(r)
        cam = Camera("lineup-cam")
        lens = PerspectiveLens()
        lens.setFov(30)
        cam.setLens(lens)
        cam_np = root.attachNewNode(cam)
        cam_np.setPos(0, -6.9, 1.15)
        cam_np.lookAt(0, 0, 0.98)
        self._lineup_root, self._lineup_bodies = root, []
        for k_, cid in enumerate(self.LINEUP):
            node, used = self.view.load(MODELS[cid], "models/box")
            if not used:
                node.removeNode()
                continue
            body = AnimatedBody(node, 1.0, root)
            lo, hi = body.root.getTightBounds()
            body.model.setScale(body.model.getScale() * (1.8 / max(0.01, hi.z - lo.z)))
            lo, hi = body.root.getTightBounds()
            body.model.setPos(body.model.getPos() - ((lo + hi) / 2) + (0, 0, (hi.z - lo.z) / 2))
            x = (k_ - 1.5) * 0.84
            body.root.setPos(x, 0.25 * abs(k_ - 1.5), 0)
            body.root.setH(-x * 9.0)  # turned a little towards the middle
            if cid == "sophia":
                body.model.setH(255)  # her model faces sideways (the same correction as the collection)
            if body.actor is not None:
                clip = body.pick("idle", "standing", "stand")
                if clip:
                    body.actor.loop(clip)
            mark = None
            if cid not in known or cid in fresh:  # a shadow with a big question mark
                body.model.setColorScale(0, 0, 0, 1)
                text = TN(f"lineup-q-{cid}")
                text.setText("?")
                text.setFont(self.fonts.title)
                text.setAlign(TN.ACenter)
                text.setTextColor(0.86, 0.08, 0.08, 1)
                mark = root.attachNewNode(text)
                mark.setScale(0.95)
                mid = (text.getLeft() + text.getRight()) / 2 * 0.95  # centre the glyph itself on the body
                mark.setPos(x - mid - 0.06, -0.05, 0.62)
                mark.setLightOff(1)
                mark.setDepthTest(False)
                mark.setBin("fixed", 20)
            name = TN(f"lineup-name-{cid}")
            name.setText(cid.upper() if cid in known else "? ? ?")
            name.setFont(self.fonts.title)
            name.setAlign(TN.ACenter)
            name.setTextColor(0.94, 0.92, 0.90, 1) if cid in known else name.setTextColor(0.45, 0.42, 0.42, 1)
            plate = root.attachNewNode(name)
            plate.setScale(0.16)
            plate.setPos(x, -0.55, -0.02)
            plate.setLightOff(1)
            # reveal: 0 = shadow, 1 = fully lit; a fresh character goes from 0 to 1 over a few seconds
            self._lineup_bodies.append({"body": body, "mark": mark, "plate": plate, "t": 0.0,
                                        "reveal": cid in fresh})
            if cid in fresh:
                plate.setAlphaScale(0.0)
                plate.setTransparency(True)
        a = self.aspect
        l, r_ = (left + a) / (2 * a), (right + a) / (2 * a)
        dr = self.win.makeDisplayRegion(l, r_, 0.03, 0.93)
        dr.setSort(5)
        dr.setClearDepthActive(True)
        dr.setCamera(cam_np)
        self._lineup_dr = dr
        self.menu_bg.set_band(False)
        lens.setAspectRatio(max(0.2, (r_ - l) * self.win.getXSize()) / max(1, 0.90 * self.win.getYSize()))

    def _animate_menu_lineup(self, dt: float) -> None:
        for item in getattr(self, "_lineup_bodies", []):
            if not item["reveal"]:
                continue
            item["t"] += dt
            k = min(1.0, max(0.0, (item["t"] - 0.8) / 3.0))  # a short pause, then three seconds out of the shadow
            v = k * k * (3 - 2 * k)
            item["body"].model.setColorScale(v, v, v, 1)
            if item["mark"] is not None:
                item["mark"].setAlphaScale(1.0 - v)
                item["mark"].setTransparency(True)
            item["plate"].setAlphaScale(v)
            if k >= 1.0:
                item["reveal"] = False
                if item["mark"] is not None:
                    item["mark"].removeNode()
                    item["mark"] = None

    def _menu_lineup_clear(self) -> None:
        for item in getattr(self, "_lineup_bodies", []):
            if item["body"].actor is not None:
                item["body"].actor.cleanup()
        self._lineup_bodies = []
        if getattr(self, "_lineup_root", None) is not None:
            self._lineup_root.removeNode()
            self._lineup_root = None
        if getattr(self, "_lineup_dr", None) is not None:
            self.win.removeDisplayRegion(self._lineup_dr)
            self._lineup_dr = None
            self.menu_bg.set_band(True)

    def _dev_console(self, state: Any, index: dict, left: float, right: float) -> None:
        """Developer Mode only: the test tools as console cards on the right (teal, monospace), each with what it does."""
        tools = [(lab, desc, self._send, [index[key_]]) for lab, desc, key_ in (
            ("LEVEL SELECT [TEST]", "Start any of the 9 levels directly", settings.TEXT_MENU_LEVEL_SELECT),
            ("WALK A LEVEL [TEST]", "Walk a level on the map in field mode", settings.TEXT_MENU_FIELD),
            ("TECH CHART", "Data structures, algorithms and where each one works", settings.TEXT_MENU_TECH_CHART))
            if key_ in index]
        if self.autoplay is None and getattr(self.manager, "campaign", None) is not None:
            tools.insert(0, ("WATCH THE STORY", "Auto-Play: the whole story plays by itself (spoilers)",
                             self._watch_story_clicked, []))
        top = 0.62
        card_h = 0.20
        bottom = top - 0.16 - len(tools) * (card_h + 0.03)
        box = DirectFrame(frameColor=theme.DEV_PANEL, frameSize=(left, right, bottom, top), parent=self.aspect2d)
        DirectFrame(frameColor=theme.DEV, frameSize=(left, right, top - 0.005, top), parent=box)
        self._frames = getattr(self, "_frames", []) + [box]
        self._label("DEVELOPER TOOLS", left + 0.05, top - 0.085, 0.040, theme.DEV, self.fonts.title, align=TextNode.ALeft)
        self._label("> every level and character unlocked; levels play as replays, the save is not changed",
                    left + 0.05, top - 0.13, 0.024, theme.GREY_TEXT, self.fonts.bold, align=TextNode.ALeft,
                    wrap=(right - left - 0.1) / 0.024)
        y = top - 0.18
        w = right - left - 0.10
        for label, desc, fn, extra in tools:
            card = DirectFrame(frameColor=(0.02, 0.10, 0.11, 0.95), frameSize=(left + 0.05, right - 0.05, y - card_h, y),
                               parent=box)
            DirectFrame(frameColor=theme.DEV, frameSize=(left + 0.05, left + 0.058, y - card_h, y), parent=card)
            b = self._mbutton(label, fn, left + 0.05 + w / 2, y - 0.065, w, 0.10, 0.040, extra=extra, style="small",
                              font=self.fonts.bold, fg=theme.DEV)
            b["text_align"] = TextNode.ALeft
            b["text_pos"] = (-w / 2 + 0.04, -0.040 * 0.36)
            self._label(desc, left + 0.09, y - 0.155, 0.027, theme.GREY_TEXT, self.fonts.text, align=TextNode.ALeft)
            y -= card_h + 0.03

    def _dashboard_line(self) -> str:
        campaign = self.manager.campaign
        save = self.manager.campaign_save.progress
        if campaign is None:
            return settings.TAGLINE
        total = campaign.level_count
        if save is None:
            done = max((len(self.manager.profile.completed_levels(l)) for l in campaign.leads), default=0)
            return f"NO SAVED GAME   |   {done} of {total} levels completed so far" if done else \
                "NO SAVED GAME   |   start a NEW GAME"
        name = campaign.character(save.lead_id).name.upper()
        part = "   |   LEVEL IN PROGRESS (saved half-way)" if save.level_state else ""
        return f"SAVED GAME: {name}   |   NEXT: LEVEL {save.next_level}   |   {len(save.results)} of {total} done{part}"

    def _new_game_clicked(self, command: str) -> None:
        save = self.manager.campaign_save.progress
        if save is None:
            self._send(command)
            return
        name = self.manager.campaign.character(save.lead_id).name
        self.popup("START A NEW GAME?", [
            f"You have a saved game: {name}, next level {save.next_level}"
            + (" (a level saved half-way)." if save.level_state else "."),
            "It is kept until you finish the first level of the new game; then the new game replaces it.",
            "Choose CONTINUE on the main menu instead to carry on with the saved game."],
            [("START NEW GAME", lambda: (self.close_popup(), self._send(command))), ("CANCEL", self.close_popup)])

    def _watch_story_clicked(self) -> None:
        self.popup("WATCH THE STORY (AUTO-PLAY)", [
            "The whole story plays by itself. Your saved game and profile are not touched.",
            "Pause / resume: F11.   Exit: F12.   ONE LEVEL: choose any level and watch only that one."],
            [("EMMA CARTER", lambda: (self.close_popup(), self.start_autoplay("emma"))),
             ("RYAN MITCHELL", lambda: (self.close_popup(), self.start_autoplay("ryan"))),
             ("ONE LEVEL", lambda: self.level_demo_picker()),
             ("CANCEL", self.close_popup)])

    def level_demo_picker(self, lead: str = "emma") -> None:
        """Auto-Play, one level: pick the lead and any level (1.1 .. 3.3); the demo starts right at that level.
        Nothing here changes the campaign: it is the same throw-away Auto-Play session as the full demo."""
        self.close_popup()
        self._level_demo_lead = lead
        a = self.aspect
        veil = DirectFrame(frameColor=(0, 0, 0, 0.88), frameSize=(-a, a, -1, 1), parent=self.aspect2d, state=DGG.NORMAL)
        veil.setBin("gui-popup", 60)
        half_w = min(1.05, a - 0.15)
        top, bottom = 0.78, -0.80
        box = DirectFrame(frameColor=(0.04, 0.0, 0.01, 1.0), frameSize=(-half_w, half_w, bottom, top), parent=veil)
        DirectFrame(frameColor=theme.RED, frameSize=(-half_w, half_w, top - 0.006, top), parent=box)
        OnscreenText(text="AUTO-PLAY: CHOOSE A LEVEL", pos=(0, top - 0.11), scale=0.06, fg=theme.WHITE,
                     font=self.fonts.title, align=TextNode.ACenter, parent=box)
        OnscreenText(text="The demo starts at the level you pick and plays only that level, with its real map, "
                          "infected, puzzles and story. Your saved game is not touched.",
                     pos=(-half_w + 0.08, top - 0.20), scale=0.038, fg=theme.TEXT, font=self.fonts.text,
                     align=TextNode.ALeft, parent=box, wordwrap=(2 * half_w - 0.16) / 0.038)
        # the lead
        y = top - 0.36
        OnscreenText(text="PLAY AS:", pos=(-half_w + 0.08, y - 0.015), scale=0.042, fg=theme.GREY_TEXT,
                     font=self.fonts.title, align=TextNode.ALeft, parent=box)
        for k, (cid, name) in enumerate((("emma", "EMMA CARTER"), ("ryan", "RYAN MITCHELL"))):
            chosen = cid == lead
            self._mbutton(("> " if chosen else "") + name, lambda c=cid: self.level_demo_picker(c),
                          -0.20 + k * 0.62, y, 0.56, 0.09, 0.040, style="solid" if chosen else "small",
                          font=self.fonts.text, parent=box)
        # the nine levels, one row per mission
        campaign = self.manager.campaign
        y -= 0.17
        for m, mission in enumerate(getattr(campaign, "missions", ())):
            OnscreenText(text=f"MISSION {mission.number}: {mission.title.upper()}", pos=(-half_w + 0.08, y - 0.015),
                         scale=0.038, fg=theme.RED_TEXT,
                         font=self.fonts.title, align=TextNode.ALeft, parent=box)
            y -= 0.10
            for k, level in enumerate(mission.levels):
                self._mbutton(f"LEVEL {level.code}", lambda c=level.code: self._start_level_demo(c),
                              -half_w + 0.40 + k * 0.62, y, 0.56, 0.09, 0.042, style="small",
                              font=self.fonts.text, parent=box)
            y -= 0.13
        self._mbutton("BACK", self._watch_story_clicked, -0.30, bottom + 0.09, 0.50, 0.09, 0.042, style="small",
                      font=self.fonts.text, parent=box)
        self._mbutton("CANCEL", self.close_popup, 0.30, bottom + 0.09, 0.50, 0.09, 0.042, style="small",
                      font=self.fonts.text, parent=box)
        self._popup_nodes = [veil]
        self.popup_title = "AUTO-PLAY: CHOOSE A LEVEL"

    def _start_level_demo(self, code: str) -> None:
        self.close_popup()
        self.start_autoplay(getattr(self, "_level_demo_lead", "emma"), level=code)

    # ----- Phase 1 upgrade: the mission briefing as a picture page ---------------------------------------------------
    def _briefing_screen(self, state: Any) -> None:
        """The level's briefing before the 3D level: a picture of the real level (with its infected) behind, the mission
        and level centred in bold, how far you are in the story, the situation, the route (start, checkpoints in order,
        goal) and what clears the level, then ONE big button into the 3D level. Every word comes from the briefing."""
        self._enter_mode("briefing")
        a = self.aspect
        session = self.manager.session
        code = session.level_code
        self.console.setText("\n".join(theme.clean_screen(self._render(state, wide=True))))  # tests / screen readers
        self.heading.setText("MISSION BRIEFING")
        dev = bool(getattr(self.manager, "dev_mode", False))
        key = ("briefing", id(state), round(a, 2), dev)
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        self._set_backdrop(f"briefing/level_{code.replace('.', '_')}.jpg")
        campaign = self.manager.campaign
        mission_def, _level = campaign.find_level(code)
        codes = list(campaign.level_codes())
        index = codes.index(code)
        tabs = {t.key: t for t in getattr(state, "tabs", ()) or ()}

        def lines_of(tab: str, heading: str | None = None) -> list[str]:
            t = tabs.get(tab)
            if t is None:
                return []
            return [l for sec in t.sections if heading is None or sec.heading == heading for l in sec.lines]

        # a dark band from the top and a dark panel at the bottom so the text reads over the picture
        shade = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.25), frameSize=(-a, a, -1, 1), parent=self.aspect2d)
        top_band = DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.80), frameSize=(-a, a, 0.42, 1), parent=self.aspect2d)
        rule = DirectFrame(frameColor=(0.60, 0.04, 0.05, 1), frameSize=(-a, a, 0.415, 0.42), parent=self.aspect2d)
        self._frames = getattr(self, "_frames", []) + [shade, top_band, rule]  # all removed with the screen
        self._label(f"MISSION {mission_def.number}  -  {mission_def.title.upper()}", 0, 0.86, 0.046, theme.RED_TEXT,
                    self.fonts.title)
        self._label(f"LEVEL {code}", 0, 0.70, 0.11, theme.WHITE, self.fonts.title)
        self._label(state.mission.title.upper(), 0, 0.58, 0.064, theme.WHITE, self.fonts.title)
        # progress: nine pips, this level lit
        pip_w = 0.075
        x0 = -(pip_w + 0.02) * len(codes) / 2
        for k, c in enumerate(codes):
            colour = theme.RED if k < index else ((0.95, 0.75, 0.25, 1) if k == index else (0.25, 0.22, 0.22, 1))
            pip = DirectFrame(frameColor=colour, frameSize=(0, pip_w, 0, 0.018), parent=self.aspect2d,
                              pos=(x0 + k * (pip_w + 0.02), 0, 0.485))
            self._frames.append(pip)
        self._label(f"LEVEL {index + 1} OF {len(codes)}   |   MISSION {mission_def.number} OF {len(campaign.missions)}"
                    f"   |   DIFFICULTY: {str(getattr(state.mission, 'difficulty', '')).upper() or '-'}",
                    0, 0.44, 0.034, theme.TEXT, self.fonts.title)
        # the situation (story text, exactly) on the left; the route and the goal on the right
        half = a - 0.10
        left_r = -0.04
        panel_l = DirectFrame(frameColor=(0.03, 0.0, 0.01, 0.74), frameSize=(-half, left_r, -0.66, 0.34),
                              parent=self.aspect2d)
        panel_r = DirectFrame(frameColor=(0.03, 0.0, 0.01, 0.74), frameSize=(left_r + 0.06, half, -0.66, 0.34),
                              parent=self.aspect2d)
        self._frames += [panel_l, panel_r]
        self._label("THE SITUATION", -half + 0.06, 0.26, 0.046, theme.RED_TEXT, self.fonts.title, TextNode.ALeft)
        situation = " ".join(lines_of("situation"))
        self._label(situation, -half + 0.06, 0.18, 0.040, theme.WHITE, self.fonts.text, TextNode.ALeft,
                    wrap=(left_r - (-half) - 0.12) / 0.040)
        team = lines_of("people")
        if team:
            self._label("YOUR TEAM", -half + 0.06, -0.28, 0.040, theme.RED_TEXT, self.fonts.title, TextNode.ALeft)
            for k, line in enumerate(team[:3]):
                self._label(line.split(".")[0] + ".", -half + 0.06, -0.35 - k * 0.07, 0.032, theme.TEXT, self.fonts.text,
                            TextNode.ALeft, wrap=(left_r - (-half) - 0.12) / 0.032)
        rx = left_r + 0.12
        self._label("YOUR ROUTE", rx, 0.26, 0.046, theme.RED_TEXT, self.fonts.title, TextNode.ALeft)
        places = lines_of("objectives", "PLACES")
        for k, line in enumerate(places):
            kind, _, place = line.partition(" ")
            kind = line[:12].strip()
            place = line[12:].strip() or place
            y = 0.17 - k * 0.085
            colour = theme.GREEN if kind.startswith("GOAL") else (theme.AMBER if kind.startswith("CHECK") else theme.WHITE)
            dot = DirectFrame(frameColor=colour, frameSize=(-0.016, 0.016, -0.016, 0.016), parent=self.aspect2d,
                              pos=(rx + 0.02, 0, y + 0.012))
            dot.setR(45)
            self._frames.append(dot)
            if k < len(places) - 1:
                link = DirectFrame(frameColor=(0.5, 0.45, 0.45, 0.8), frameSize=(-0.003, 0.003, -0.07, -0.02),
                                   parent=self.aspect2d, pos=(rx + 0.02, 0, y + 0.012))
                self._frames.append(link)
            self._label(kind, rx + 0.07, y, 0.034, colour, self.fonts.title, TextNode.ALeft)
            self._label(place, rx + 0.40, y, 0.040, theme.WHITE, self.fonts.text, TextNode.ALeft)
        clear = [l for l in lines_of("clear") if "submit your route" not in l.lower()]
        y = 0.17 - len(places) * 0.085 - 0.04
        self._label("TO CLEAR THE LEVEL", rx, y, 0.040, theme.RED_TEXT, self.fonts.title, TextNode.ALeft)
        for k, line in enumerate(clear):
            self._label("-  " + line, rx, y - 0.07 - k * 0.062, 0.034, theme.TEXT, self.fonts.text, TextNode.ALeft,
                        wrap=(half - rx - 0.05) / 0.034)
        # the actions: one big way in; the guide; developer extras only in Developer Mode
        self._mbutton("ENTER THE LEVEL  >   (Enter)", self._explore, 0, -0.80, 0.95, 0.12, 0.056, style="solid",
                           font=self.fonts.title)
        self._mbutton("FIELD GUIDE: CONTROLS  (K)", self.show_controls_help, -a + 0.50, -0.80, 0.70, 0.09, 0.036,
                      style="solid", font=self.fonts.text)
        if dev:
            self._mbutton("CLASSIC ROUTE PLANNER", self._route_planner, a - 0.50, -0.80, 0.70, 0.09, 0.036,
                          style="solid", font=self.fonts.text)
        self._label("The infected follow SOUND: walk or sneak, and do not run unless you must.", 0, -0.93, 0.034,
                    theme.GREY_TEXT, self.fonts.text)

    # ----- stage cards (ChapterSelectState) -------------------------------------------------------------------------
    def stage_cards(self, state: Any) -> list[dict]:
        """Every level of the story for the shown lead: completed / available / locked (the same rules as the state)."""
        campaign = self.manager.campaign
        from mission.loader import load_mission
        options = {code: str(i + 1) for i, (code, _kind) in enumerate(state.unlocked)}
        kinds = dict(state.unlocked)
        cards = []
        for mission in campaign.missions:
            for level in mission.levels:
                kind = kinds.get(level.code)
                status = {"replay": "completed", "continue": "available", "dev": "open"}.get(kind, "locked")
                cards.append({"code": level.code, "mission": mission.number, "mission_title": mission.title,
                              "title": load_mission(level.path).title, "status": status,
                              "command": options.get(level.code)})
        return cards

    def _chapter_screen(self, state: Any) -> None:
        self._enter_mode("chapters")
        a = self.aspect
        self.console.setText(self._render(state, wide=True))
        self.heading.setText("CHAPTERS")  # (hidden here; kept for tests and screen readers)
        key = ("chapters", id(state), round(a, 2))
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        campaign = self.manager.campaign
        lead = campaign.character(state.lead_id)
        cards = self.stage_cards(state)
        done = sum(1 for c in cards if c["status"] == "completed")
        # dashboard: who, how far, points so far
        self._label("CHAPTERS", -a + 0.10, 0.84, 0.085, theme.WHITE, self.fonts.title, TextNode.ALeft)
        self._panel(-a + 0.08, a - 0.08, 0.56, 0.76, alpha=0.6)
        portrait = theme.UI_DIR / "portraits" / f"{state.lead_id}.png"
        tex = self._safe_texture(portrait)
        if tex is not None:
            img = OnscreenImage(image=tex, pos=(-a + 0.20, 0, 0.66), scale=(0.085, 1, 0.085), parent=self.aspect2d)
            self._cards.append(img)
        self._label(lead.name.upper(), -a + 0.34, 0.68, 0.055, theme.WHITE, self.fonts.title, TextNode.ALeft)
        self._label(lead.role, -a + 0.34, 0.615, 0.036, theme.RED_TEXT, align=TextNode.ALeft)
        save = self.manager.campaign_save.progress
        points = sum(r[1] for r in save.results) if save is not None and save.lead_id == state.lead_id else 0
        bar_l, bar_r = -0.15, a - 0.75
        self._label(f"{done} OF {len(cards)} LEVELS COMPLETED", bar_l, 0.68, 0.040, theme.TEXT, self.fonts.title,
                    TextNode.ALeft)
        track = DirectFrame(frameColor=(0.2, 0.2, 0.2, 0.8), frameSize=(bar_l, bar_r, 0.60, 0.625), parent=self.aspect2d)
        fill = DirectFrame(frameColor=theme.RED, frameSize=(bar_l, bar_l + (bar_r - bar_l) * done / max(1, len(cards)),
                                                            0.60, 0.625), parent=self.aspect2d)
        self._frames = getattr(self, "_frames", []) + [track, fill]
        if points:
            self._label(f"{points} POINTS", a - 0.12, 0.68, 0.040, theme.AMBER, self.fonts.title, TextNode.ARight)
        for k, other in enumerate(campaign.leads):  # lead tabs
            label = campaign.character(other).name.split(" ")[0].upper()
            opt = None if other == state.lead_id else next(
                (str(i + 1) for i, o in enumerate(state.options) if campaign.character(other).name in o.label), None)
            b = self._mbutton(label, self._send if opt else (lambda: None), a - 0.62 + k * 0.27, 0.86, 0.25, 0.07, 0.036,
                              extra=[opt] if opt else [], style="solid" if other == state.lead_id else "small",
                              font=self.fonts.title)
            if other == state.lead_id:
                b["state"] = DGG.DISABLED
                b["frameColor"] = (0.62, 0.05, 0.06, 1)
        # the cards: a row per mission
        missions = sorted({c["mission"] for c in cards})
        row_h = 0.40
        card_w = min(0.70, (2 * a - 0.75) / 3 - 0.05)
        for r, number in enumerate(missions):
            row = [c for c in cards if c["mission"] == number]
            y = 0.40 - r * (row_h + 0.04)
            self._label(f"MISSION {number}", -a + 0.10, y - 0.03, 0.045, theme.RED, self.fonts.title, TextNode.ALeft)
            self._label(row[0]["mission_title"], -a + 0.10, y - 0.09, 0.032, theme.GREY_TEXT, align=TextNode.ALeft,
                        wrap=0.42 / 0.032)
            for k, card in enumerate(row):
                x0 = -a + 0.62 + k * (card_w + 0.05)
                self._stage_card(card, x0, y, card_w, row_h)
        back = self._mbutton("BACK", self.state_back, -a + 0.25, -0.92, 0.30, 0.07, 0.036, style="small",
                             font=self.fonts.title)
        back["text"] = "<  BACK"

    def state_back(self) -> None:
        """BACK on a menu screen: its own 'Back' option when it has one, else the back command."""
        state = self.manager.current
        for i, opt in enumerate(getattr(state, "options", ()) or ()):
            if str(getattr(opt, "label", "")).strip().lower() == "back":
                self._send(str(i + 1))
                return
        self._send("back")

    def _stage_card(self, card: dict, x0: float, top: float, w: float, h: float) -> None:
        status = card["status"]
        edge = {"completed": GREEN_EDGE, "available": theme.RED, "locked": GREY, "open": theme.DEV}[status]
        colours = ((0.05, 0.02, 0.02, 0.78), (0.30, 0.03, 0.04, 0.92), (0.18, 0.02, 0.03, 0.9), (0.04, 0.04, 0.04, 0.6))
        b = DirectButton(frameSize=(0, w, -h, 0), frameColor=colours, relief=DGG.FLAT, pos=(x0, 0, top),
                         command=self._card_clicked, extraArgs=[card], parent=self.aspect2d,
                         clickSound=self._click, rolloverSound=self._hover if status != "locked" else None)
        if status == "locked":
            b["frameColor"] = ((0.03, 0.03, 0.03, 0.75),) * 4
        self._buttons.append(b)
        DirectFrame(frameColor=edge, frameSize=(0, w, -0.006, 0), parent=b)
        DirectFrame(frameColor=edge, frameSize=(0, 0.006, -h, 0), parent=b)
        dim = status == "locked"
        OnscreenText(text=f"LEVEL {card['code']}", pos=(0.04, -0.075), scale=0.045, fg=GREY if dim else theme.WHITE,
                     font=self.fonts.title, align=TextNode.ALeft, parent=b)
        OnscreenText(text="? ? ?" if dim else card["title"], pos=(0.04, -0.14), scale=0.038,
                     fg=GREY if dim else theme.TEXT, font=self.fonts.text, align=TextNode.ALeft, parent=b,
                     wordwrap=(w - 0.08) / 0.038)
        badge = {"completed": "COMPLETED  -  REPLAY", "available": "AVAILABLE  -  CONTINUE",
                 "locked": "LOCKED", "open": "DEVELOPER  -  PLAY"}[status]
        OnscreenText(text=badge, pos=(0.04, -h + 0.05), scale=0.034, fg=edge, font=self.fonts.title,
                     align=TextNode.ALeft, parent=b)
        if status == "locked":
            self._lock_icon(b, w - 0.09, -h / 2)
        elif status == "completed":
            OnscreenText(text="OK", pos=(w - 0.07, -0.08), scale=0.05, fg=GREEN_EDGE, font=self.fonts.title,
                         align=TextNode.ACenter, parent=b)

    def _lock_icon(self, parent: Any, x: float, y: float, size: float = 0.05) -> None:
        """A small padlock drawn with two frames (no image needed)."""
        DirectFrame(frameColor=GREY, frameSize=(x - size, x + size, y - size, y + size * 0.3), parent=parent)
        DirectFrame(frameColor=GREY, frameSize=(x - size * 0.65, x - size * 0.4, y + size * 0.3, y + size * 1.0),
                    parent=parent)
        DirectFrame(frameColor=GREY, frameSize=(x + size * 0.4, x + size * 0.65, y + size * 0.3, y + size * 1.0),
                    parent=parent)
        DirectFrame(frameColor=GREY, frameSize=(x - size * 0.65, x + size * 0.65, y + size * 0.85, y + size * 1.1),
                    parent=parent)

    def _card_clicked(self, card: dict) -> None:
        if card["status"] == "locked" or not card["command"]:
            self.show_toast(f"LEVEL {card['code']} IS LOCKED: FINISH THE LEVELS BEFORE IT", 3.0)
            return
        self._send(card["command"])

    # ----- the character collection ----------------------------------------------------------------------------------
    def _collection_screen(self, state: Any) -> None:
        """A character-select style page: profile and abilities on the left, the 3D model on a lit pedestal in the
        middle, the skill file and biography on the right, every character as a tile along the bottom. Locked
        characters show the same layout with every field locked (no spoilers)."""
        self._enter_mode("collection")
        a = self.aspect
        self.console.setText(self._render(state, wide=True))
        self.heading.setText("CHARACTERS")  # (hidden here; kept for tests and screen readers)
        key = ("collection", id(state), round(a, 2), state.selected)
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        entries = state.entries
        entry = entries[state.selected] if entries else None
        met = sum(1 for e in entries if not e.locked)
        self.page_text = []
        holder = self.aspect2d.attachNewNode("collection-page")
        self._cards.append(holder)
        self._collection_header(holder, a, met, len(entries))
        left_l, left_r = -a + 0.08, -a + 0.98
        right_l, right_r = a - 0.98, a - 0.08
        self._collection_stage(holder, left_r + 0.04, right_l - 0.04)
        self._show_collection_model(entry, left_r + 0.04, right_l - 0.04)
        if entry is not None:
            self._collection_profile(holder, state, entry, left_l, left_r)
            self._collection_file(holder, state, entry, right_l, right_r)
        self._collection_roster(state, a)
        back = self._mbutton("<  BACK", self.state_back, -a + 0.25, -0.93, 0.30, 0.07, 0.036, style="small",
                             font=self.fonts.title)
        back["text"] = "<  BACK"
        self._label("< >  or click a tile to choose", a - 0.08, -0.95, 0.026, theme.GREY_TEXT, align=TextNode.ARight)

    # pieces of the collection page -------------------------------------------------------------------------------
    def _ctext(self, parent: Any, text: str, x: float, y: float, scale: float, fg: Any = theme.WHITE, font: Any = None,
              align: Any = TextNode.ALeft, wrap: float | None = None) -> OnscreenText:
        self.page_text = getattr(self, "page_text", []) + [text]  # what the page says (tests, screen readers)
        return OnscreenText(text=text, pos=(x, y), scale=scale, fg=fg, font=font or self.fonts.text, align=align,
                            parent=parent, wordwrap=wrap, mayChange=False)

    def _cbox(self, parent: Any, l: float, r: float, b: float, t: float, fill: Any = (0.02, 0.0, 0.0, 0.62),
             edge: Any = theme.RED, line: float = 0.004) -> DirectFrame:
        box = DirectFrame(frameColor=fill, frameSize=(l, r, b, t), parent=parent)
        for frame in ((l, r, t - line, t), (l, r, b, b + line), (l, l + line, b, t), (r - line, r, b, t)):
            DirectFrame(frameColor=edge, frameSize=frame, parent=box)
        return box

    def _cbar(self, parent: Any, l: float, r: float, y: float, fraction: float, colour: Any = theme.RED,
             h: float = 0.018) -> None:
        DirectFrame(frameColor=(0.20, 0.18, 0.18, 0.9), frameSize=(l, r, y - h / 2, y + h / 2), parent=parent)
        if fraction > 0:
            DirectFrame(frameColor=colour, frameSize=(l, l + (r - l) * max(0.0, min(1.0, fraction)), y - h / 2,
                                                       y + h / 2), parent=parent)

    def _collection_header(self, parent: Any, a: float, met: int, total: int) -> None:
        self._ctext(parent, "CHARACTERS", -a + 0.10, 0.86, 0.075, font=self.fonts.title)
        self._ctext(parent, f"{met} OF {total} MET", -a + 0.10, 0.79, 0.032, theme.GREY_TEXT, self.fonts.title)
        # the top rail: two red wings and a centre plate, like a character-select header
        DirectFrame(frameColor=(0.55, 0.04, 0.05, 0.85), frameSize=(-a + 0.95, -0.36, 0.865, 0.885), parent=parent)
        DirectFrame(frameColor=(0.55, 0.04, 0.05, 0.85), frameSize=(0.36, a - 0.08, 0.865, 0.885), parent=parent)
        plate = self._cbox(parent, -0.34, 0.34, 0.83, 0.92, fill=(0.08, 0.0, 0.01, 0.9))
        self._ctext(plate, "THE EREBOS FILES", 0, 0.858, 0.034, theme.WHITE, self.fonts.title, TextNode.ACenter)

    def _collection_stage(self, parent: Any, left: float, right: float) -> None:
        """A soft spotlight column and a glowing pedestal ring behind the 3D model (drawn in 2D, under it)."""
        cx = (left + right) / 2
        half = min(0.42, (right - left) / 2 - 0.02)
        light = OnscreenImage(image=self._spot_texture(), pos=(cx, 0, 0.12), scale=(half, 1, 0.72), parent=parent)
        light.setTransparency(TransparencyAttrib.MAlpha)
        ring = OnscreenImage(image=self._ring_texture(), pos=(cx, 0, -0.50), scale=(half * 0.95, 1, 0.11),
                             parent=parent)
        ring.setTransparency(TransparencyAttrib.MAlpha)

    def _spot_texture(self) -> Any:
        if getattr(self, "_spot_tex", None) is None:
            from panda3d.core import PNMImage, Texture
            img = PNMImage(64, 128, 4)
            for y in range(128):
                v = y / 127.0  # 0 top .. 1 bottom
                for x in range(64):
                    u = abs(x / 63.0 - 0.5) * 2
                    alpha = max(0.0, 1 - u ** 2) * (0.20 + 0.36 * v)  # Phase 1 upgrade: a brighter spotlight
                    img.setXelA(x, y, 0.95, 0.80, 0.70, alpha)
            tex = Texture("coll-spot")
            tex.load(img)
            self._spot_tex = tex
        return self._spot_tex

    def _ring_texture(self) -> Any:
        if getattr(self, "_ring_tex", None) is None:
            from panda3d.core import PNMImage, Texture
            size = 128
            img = PNMImage(size, size, 4)
            for y in range(size):
                for x in range(size):
                    d = math.hypot(x / (size - 1) - 0.5, y / (size - 1) - 0.5) * 2
                    rim = max(0.0, 1 - abs(d - 0.86) / 0.10)
                    disc = 0.35 if d < 0.80 else 0.0
                    glow = max(0.0, 1 - abs(d - 0.86) / 0.30) * 0.35
                    alpha = min(1.0, rim + glow + disc * 0.6)
                    if d >= 1.0:
                        alpha = 0.0
                    if rim > 0.05 or glow > 0.05:
                        img.setXelA(x, y, 0.95, 0.12 + 0.6 * rim, 0.08, alpha)
                    else:
                        img.setXelA(x, y, 0.12, 0.10, 0.10, alpha)
            tex = Texture("coll-ring")
            tex.load(img)
            self._ring_tex = tex
        return self._ring_tex

    def _collection_profile(self, parent: Any, state: Any, entry: Any, l: float, r: float) -> None:
        """Left: name, role, kind, a progress bar, three fact rows and the abilities."""
        w = r - l
        locked = entry.locked
        self._ctext(parent, "? ? ?" if locked else entry.name.upper(), l + 0.02, 0.58, 0.075 if len(entry.name) < 16
                   else 0.058, GREY if locked else theme.WHITE, self.fonts.title, wrap=w / 0.06)
        self._ctext(parent, "NOT MET YET" if locked else entry.role.upper(), l + 0.02, 0.50, 0.036,
                   GREY if locked else theme.RED_TEXT, self.fonts.title, wrap=w / 0.036)
        if not locked and entry.kind:
            badge = self._cbox(parent, l + 0.02, l + 0.02 + 0.03 + 0.021 * len(entry.kind), 0.405, 0.455,
                              fill=(0.30, 0.02, 0.03, 0.85), edge=theme.RED, line=0.003)
            self._ctext(badge, entry.kind, l + 0.035, 0.42, 0.026, theme.WHITE, self.fonts.title)
        facts = state.facts(entry.cid) if not locked else {"scenes": 0, "lines": 0, "levels": []}
        total = getattr(state, "levels_total", 9)
        if entry.cid in getattr(state, "led", {}):
            label, done = "LEVELS LED", state.led[entry.cid]
        else:
            label, done = "STORY LEVELS WITH THEM", len(facts["levels"])
        self._ctext(parent, label, l + 0.02, 0.33, 0.034, theme.TEXT, self.fonts.title)
        self._ctext(parent, "-" if locked else f"{done}/{total}", r - 0.02, 0.33, 0.034, theme.WHITE, self.fonts.title,
                   TextNode.ARight)
        self._cbar(parent, l + 0.02, r - 0.02, 0.29, 0 if locked else done / max(1, total), theme.RED, 0.016)
        rows = (("FIRST MET", "-" if locked else (entry.first_seen.split(" (")[0] or "-")),
                ("SCENES SO FAR", "-" if locked else str(facts["scenes"])),
                ("LINES HEARD", "-" if locked else str(facts["lines"])))
        for k, (name, value) in enumerate(rows):
            top = 0.22 - k * 0.105
            self._cbox(parent, l + 0.02, r - 0.02, top - 0.085, top, fill=(0.03, 0.0, 0.0, 0.7),
                      edge=(0.55, 0.05, 0.06, 0.9), line=0.003)
            self._ctext(parent, name, l + 0.05, top - 0.058, 0.036, theme.WHITE, self.fonts.title)
            self._ctext(parent, value if len(value) <= 24 else value[:23] + "...", r - 0.05, top - 0.058, 0.036,
                       theme.AMBER if not locked else GREY, self.fonts.text, TextNode.ARight)
        # abilities
        y = -0.15
        DirectFrame(frameColor=(0.45, 0.05, 0.06, 0.9), frameSize=(l + 0.02, l + w * 0.30, y - 0.002, y + 0.002),
                    parent=parent)
        DirectFrame(frameColor=(0.45, 0.05, 0.06, 0.9), frameSize=(r - w * 0.30, r - 0.02, y - 0.002, y + 0.002),
                    parent=parent)
        self._ctext(parent, "ABILITIES", (l + r) / 2, y - 0.014, 0.038, theme.WHITE, self.fonts.title, TextNode.ACenter)
        tiles = self._abilities(entry)
        tw = (w - 0.04 - 0.04 * 2) / 3
        for k, (glyph, name, level) in enumerate(tiles[:3]):
            x0 = l + 0.02 + k * (tw + 0.04)
            tile = self._cbox(parent, x0, x0 + tw, -0.42, -0.21, fill=(0.04, 0.0, 0.0, 0.8),
                             edge=GREY if locked else theme.RED, line=0.004)
            if locked:
                self._lock_icon(tile, x0 + tw / 2, -0.31, 0.045)
            else:
                self._ctext(tile, glyph, x0 + tw / 2, -0.335, 0.075, theme.AMBER, self.fonts.title, TextNode.ACenter)
            self._ctext(parent, "?" if locked else name, x0 + tw / 2, -0.475, 0.032, theme.WHITE, self.fonts.title,
                       TextNode.ACenter, wrap=tw / 0.032)
            for d in range(5):  # five pips under each ability (filled by its strength out of 10)
                on = not locked and d < round(level / 2)
                DirectFrame(frameColor=theme.AMBER if on else (0.25, 0.22, 0.22, 0.9),
                            frameSize=(x0 + 0.01 + d * (tw - 0.02) / 5, x0 + (d + 1) * (tw - 0.02) / 5,
                                       -0.535, -0.525), parent=parent)

    @staticmethod
    def _abilities(entry: Any) -> list[tuple[str, str, int]]:
        """Three ability tiles from real data: a lead's field abilities (the keys the player really has) and every
        character's strongest skills from characters.json. Characters without data get none (no invention)."""
        names = {"logic": ("L", "Logic"), "technology": ("T", "Technology"), "analysis": ("A", "Analysis"),
                 "observation": ("O", "Observation")}
        best = sorted(entry.skills, key=lambda kv: -kv[1])
        out = [(names[k][0], f"{names[k][1]} {v}", v) for k, v in best if k in names]
        if entry.kind == "PLAYABLE LEAD":
            out = out[:1] + [("C", "Hold breath (C)", 10), ("H", "Hide (H)", 10)]
        while len(out) < 3:
            out.append(("-", "Unknown", 0))
        return out[:3]

    def _collection_file(self, parent: Any, state: Any, entry: Any, l: float, r: float) -> None:
        """Right: an emblem, the skill file (four bars out of 10) and the biography or the story notes."""
        cx = (l + r) / 2
        emblem = OnscreenImage(image=self._ring_texture(), pos=(cx, 0, 0.66), scale=(0.13, 1, 0.13), parent=parent)
        emblem.setTransparency(TransparencyAttrib.MAlpha)
        letter = "?" if entry.locked else entry.name.replace("Dr. ", "").replace("The ", "")[:1].upper()
        self._ctext(parent, letter, cx, 0.625, 0.10, theme.WHITE, self.fonts.title, TextNode.ACenter)
        box = self._cbox(parent, l + 0.02, r - 0.02, 0.06, 0.50, fill=(0.03, 0.0, 0.0, 0.70), edge=theme.RED,
                        line=0.004)
        self._ctext(box, "SKILL FILE", l + 0.06, 0.445, 0.036, theme.AMBER, self.fonts.title)
        skills = dict(entry.skills)
        for k, name in enumerate(("logic", "technology", "analysis", "observation")):
            y = 0.37 - k * 0.085
            value = skills.get(name)
            self._ctext(box, name.upper(), l + 0.06, y, 0.034, theme.WHITE, self.fonts.title)
            self._ctext(box, "-" if entry.locked or value is None else f"{value}/10", r - 0.06, y, 0.034,
                       theme.AMBER if value is not None and not entry.locked else GREY, self.fonts.title,
                       TextNode.ARight)
            self._cbar(box, l + 0.06, r - 0.06, y - 0.03, 0 if entry.locked or value is None else value / 10.0,
                      theme.AMBER if k % 2 == 0 else theme.RED, 0.016)
        if not entry.locked and not entry.skills:
            self._ctext(box, "No skill file: known only from the story.", cx, 0.09, 0.026, theme.GREY_TEXT,
                       align=TextNode.ACenter)
        # biography, or what the story has shown of them
        self._ctext(parent, "BIOGRAPHY" if entry.bio else "IN THE STORY", l + 0.02, -0.02, 0.040, theme.AMBER,
                   self.fonts.title)
        if entry.locked:
            text = "Not met yet. This character appears later in the story."
        elif entry.bio:
            text = entry.bio
        else:
            facts = state.facts(entry.cid)
            where = ", ".join(facts["levels"]) or "the story so far"
            text = f"Appears in: {where}." + (f" First heard in {entry.first_seen}." if entry.first_seen else "")
        self._ctext(parent, text, l + 0.02, -0.10, 0.040, theme.WHITE if not entry.locked else GREY,
                   wrap=(r - l - 0.04) / 0.040)
        if not entry.locked and entry.bio:
            facts = state.facts(entry.cid)
            if facts["levels"]:
                self._ctext(parent, "SEEN IN LEVELS  " + "  ".join(facts["levels"]), l + 0.02, -0.66, 0.036,
                           theme.AMBER, self.fonts.title, wrap=(r - l - 0.04) / 0.036)

    def _collection_roster(self, state: Any, a: float) -> None:
        """Bottom: one tile per character (portrait, or a padlock while locked); the chosen one is outlined red."""
        entries = state.entries
        n = max(1, len(entries))
        tile = min(0.15, (2 * a - 1.0) / n - 0.02)
        x0 = -(n * (tile + 0.02) - 0.02) / 2
        y = -0.80
        for i, e in enumerate(entries):
            x = x0 + i * (tile + 0.02)
            sel = i == state.selected
            b = DirectButton(frameSize=(0, tile, -tile / 2, tile / 2),
                             frameColor=((0.55, 0.04, 0.05, 0.95) if sel else (0.06, 0.02, 0.02, 0.85),
                                         (0.55, 0.04, 0.05, 0.95), (0.35, 0.02, 0.04, 0.9), (0.05, 0.05, 0.05, 0.8)),
                             relief=DGG.FLAT, pos=(x, 0, y), command=self._select_character, extraArgs=[i],
                             parent=self.aspect2d, clickSound=self._click, rolloverSound=self._hover)
            self._buttons.append(b)
            self._portrait_or_silhouette(e, b, tile / 2, 0, tile / 2 - 0.012)
            if sel:
                DirectFrame(frameColor=theme.RED, frameSize=(0, tile, -tile / 2 - 0.012, -tile / 2 - 0.004), parent=b)

    def _select_character(self, index: int) -> None:
        state = self.manager.current
        if hasattr(state, "select"):
            state.select(index)
            self.refresh()

    def _safe_texture(self, path: Any) -> Any:
        """A picture from disk, or None if it is missing or cannot be read (the caller draws a plain fallback)."""
        if not path.is_file():
            return None
        try:
            return self.loader.loadTexture(_panda_path(path))
        except Exception:  # noqa: BLE001 - a picture must never stop a screen
            return None

    def _portrait_or_silhouette(self, entry: Any, parent: Any, x: float, y: float, half: float) -> None:
        if entry.portrait and not entry.locked:
            path = theme.UI_DIR / "portraits" / f"{entry.portrait}.png"
            tex = self._safe_texture(path)
            if tex is not None:
                OnscreenImage(image=tex, pos=(x, 0, y), scale=(half, 1, half), parent=parent)
                return
        if entry.cid == "professor" or entry.cid == "rourke" or entry.locked or not entry.portrait:
            name = "silhouette_rourke.png" if entry.cid == "rourke" and not entry.locked else "silhouette_radio.png"
            path = theme.UI_DIR / "portraits" / name
            tex = self._safe_texture(path)
            if tex is not None:
                img = OnscreenImage(image=tex, pos=(x, 0, y), scale=(half, 1, half), parent=parent)
                if entry.locked:
                    img.setColorScale(0.25, 0.25, 0.25, 1)
                if entry.locked:
                    self._lock_icon(parent, x, y - half * 0.1, half * 0.35)
                return
        DirectFrame(frameColor=(0.08, 0.08, 0.08, 1), frameSize=(x - half, x + half, y - half, y + half), parent=parent)
        OnscreenText(text=entry.name[:1], pos=(x, y - half * 0.3), scale=half, fg=theme.GREY_TEXT, font=self.fonts.title,
                     parent=parent)

    def _show_collection_model(self, entry: Any, left: float, right: float) -> None:
        """The full-body 3D model turning slowly (a black silhouette while locked), drawn in its own small 3D view.
        If the 3D view cannot be made on this computer, the portrait is shown instead (the screen never closes)."""
        try:
            self._show_collection_model_3d(entry, left, right)
        except Exception:  # noqa: BLE001
            from ui.crash_guard import record_error
            record_error("character model")
            self._collection_clear_model()
            holder = self.aspect2d.attachNewNode("collection-portrait")
            self._cards.append(holder)
            if entry is not None:
                self._portrait_or_silhouette(entry, holder, (left + right) / 2, 0.02, 0.36)

    def _show_collection_model_3d(self, entry: Any, left: float, right: float) -> None:
        self._collection_clear_model()
        if entry is None:
            return
        model_id = entry.model
        if model_id is None and entry.locked and entry.cid in ("sophia", "daniel"):
            model_id = {"sophia": "sophia", "daniel": "daniel"}[entry.cid]  # the shape only, all black
        if model_id is None:
            holder = self.aspect2d.attachNewNode("collection-portrait")
            self._cards.append(holder)
            self._portrait_or_silhouette(entry, holder, (left + right) / 2, 0.02, 0.36)
            return
        from ui.field_view import AnimatedBody
        node, used = self.view.load(model_id if model_id != "player" else "player", "models/box")
        if not used:
            node.removeNode()
            return
        scene = self._collection_scene()
        body = AnimatedBody(node, 1.0, scene)
        lo, hi = body.root.getTightBounds()
        height = max(0.01, hi.z - lo.z)
        body.model.setScale(body.model.getScale() * (1.8 / height))
        lo, hi = body.root.getTightBounds()
        body.model.setPos(body.model.getPos() - ((lo + hi) / 2) + (0, 0, (hi.z - lo.z) / 2))
        if model_id == "sophia":
            body.model.setH(255)
        if body.actor is not None:
            clip = body.pick("idle", "standing", "stand")
            if clip:
                body.actor.loop(clip)
        if entry.locked:
            body.model.setLightOff(1)
            body.model.setColorScale(0, 0, 0, 1)
            body.model.setTextureOff(1)
        self.collection_body = body
        self._collection_region(left, right)

    def _collection_scene(self) -> Any:
        from panda3d.core import AmbientLight, DirectionalLight, NodePath, PerspectiveLens, Camera
        if getattr(self, "_coll_root", None) is None:
            root = NodePath("collection-scene")
            amb = AmbientLight("coll-amb")
            amb.setColor((0.55, 0.50, 0.50, 1))
            root.setLight(root.attachNewNode(amb))
            key = DirectionalLight("coll-key")
            key.setColor((1.15, 1.05, 0.95, 1))
            k = root.attachNewNode(key)
            k.setHpr(-35, -25, 0)
            root.setLight(k)
            rim = DirectionalLight("coll-rim")
            rim.setColor((0.75, 0.10, 0.08, 1))
            r = root.attachNewNode(rim)
            r.setHpr(150, -10, 0)
            root.setLight(r)
            cam = Camera("coll-cam")
            lens = PerspectiveLens()
            lens.setFov(22)
            cam.setLens(lens)
            cam_np = root.attachNewNode(cam)
            cam_np.setPos(0, -6.2, 1.05)
            cam_np.lookAt(0, 0, 0.92)
            self._coll_root, self._coll_cam = root, cam_np
            self._coll_turn = root.attachNewNode("turntable")
        return self._coll_turn

    def _collection_region(self, left: float, right: float) -> None:
        a = self.aspect
        l, r = (left + a) / (2 * a), (right + a) / (2 * a)
        if getattr(self, "_coll_dr", None) is None:
            dr = self.win.makeDisplayRegion(l, r, 0.18, 0.86)
            dr.setSort(5)
            dr.setClearDepthActive(True)
            dr.setCamera(self._coll_cam)
            self._coll_dr = dr
        else:
            self._coll_dr.setDimensions(l, r, 0.18, 0.86)
            self._coll_dr.setActive(True)
        lens = self._coll_cam.node().getLens()
        lens.setAspectRatio(max(0.2, (r - l) * self.win.getXSize()) / max(1, 0.68 * self.win.getYSize()))

    def _collection_clear_model(self) -> None:
        body = getattr(self, "collection_body", None)
        if body is not None:
            if body.actor is not None:
                body.actor.cleanup()
            body.root.removeNode()
        self.collection_body = None
        if getattr(self, "_coll_dr", None) is not None:
            self._coll_dr.setActive(False)

    def _animate_collection(self, dt: float) -> None:
        if self._mode == "collection" and getattr(self, "_coll_turn", None) is not None:
            self._coll_turn.setH(self._coll_turn.getH() + 18.0 * dt)

    # ----- a newly met character: a short cinematic card during the story ---------------------------------------
    def show_character_card(self, cid: str) -> None:
        from core.extra_states import collection_reveals
        from story.collection import entries
        found = [e for e in entries(self.manager.campaign, collection_reveals(self.manager)) if e.cid == cid]
        if not found or found[0].locked:
            return
        entry = found[0]
        self._hide_character_card()
        a = self.aspect
        frame = DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.88), frameSize=(0, 1.05, -0.28, 0), parent=self.aspect2d,
                            pos=(a - 1.12, 0, 0.88))
        frame.setBin("gui-popup", 40)
        DirectFrame(frameColor=theme.RED, frameSize=(0, 0.008, -0.28, 0), parent=frame)
        self._portrait_or_silhouette(entry, frame, 0.15, -0.14, 0.11)
        OnscreenText(text="NEW CHARACTER" if entry.stage == 1 else "REVEALED", pos=(0.30, -0.07), scale=0.035,
                     fg=theme.RED_TEXT, font=self.fonts.title, align=TextNode.ALeft, parent=frame)
        OnscreenText(text=entry.name.upper(), pos=(0.30, -0.15), scale=0.06, fg=theme.WHITE, font=self.fonts.title,
                     align=TextNode.ALeft, parent=frame)
        OnscreenText(text=entry.role, pos=(0.30, -0.22), scale=0.034, fg=theme.TEXT, font=self.fonts.text,
                     align=TextNode.ALeft, parent=frame, wordwrap=0.72 / 0.034)
        self._char_card = frame
        self._char_card_time = 0.0
        self.character_cards_shown.append(cid)

    def _hide_character_card(self) -> None:
        card = getattr(self, "_char_card", None)
        if card is not None:
            card.destroy()
        self._char_card = None

    def _animate_character_card(self, dt: float) -> None:
        card = getattr(self, "_char_card", None)
        if card is None:
            return
        self._char_card_time += dt
        t = self._char_card_time
        card.setAlphaScale(min(1.0, t / 0.4) * (1.0 if t < 4.0 else max(0.0, 1.0 - (t - 4.0) / 0.8)))
        card.setX(self.aspect - 1.12 + max(0.0, 0.3 - t) * 1.2)
        if t > 4.8:
            self._hide_character_card()

    def _maybe_character_card(self, state: Any, speaker: str) -> None:
        """Called for each dialogue line shown: when its speaker is new on this page, introduce them."""
        from story.collection import speaker_id
        hit = speaker_id(speaker or "")
        newly = getattr(state, "newly_revealed", [])
        if hit is not None and hit[0] in newly and (id(state), hit[0]) not in self._cards_done:
            self._cards_done.add((id(state), hit[0]))
            self.show_character_card(hit[0])

    # ----- the pause menu and BACK TO MAIN MENU -----------------------------------------------------------------------
    def back_to_main_menu_clicked(self) -> None:
        from core.story_states import can_save_mid_level
        state = self.manager.current
        if not isinstance(state, self._field_state_class()):
            return
        if can_save_mid_level(self.manager, state):
            self.popup("SAVE AND RETURN TO THE MAIN MENU?",
                       ["This is what will be saved:"] + ["   " + line for line in state.save_summary()]
                       + ["CONTINUE on the main menu brings you back to this point."],
                       [("SAVE AND RETURN", self._save_and_return), ("CANCEL", self.close_popup)])
        else:
            why = "a test level" if getattr(self.manager.session, "test_mode", False) else (
                "a replay from Chapters" if getattr(self.manager.session, "replay", False) else "practice")
            self.popup("RETURN TO THE MAIN MENU?",
                       [f"This is {why}: it is not part of your saved story, so nothing here is saved.",
                        "Your saved game (if you have one) stays exactly as it is."],
                       [("RETURN", self._return_without_saving), ("CANCEL", self.close_popup)])

    def _field_state_class(self) -> Any:
        from core.field_states import FieldState
        return FieldState

    def _save_and_return(self) -> None:
        from core.story_states import save_mid_level
        state = self.manager.current
        ok = save_mid_level(self.manager, state)
        self.close_popup()
        self._go_main_menu()
        self.show_toast(f"GAME SAVED: LEVEL {state.level_code}, {state.solved} of {state.total_puzzles} PUZZLES"
                        if ok else "THE GAME COULD NOT BE SAVED", 4.0)
        self.last_save_result = ok

    def _return_without_saving(self) -> None:
        self.close_popup()
        self._go_main_menu()

    def _go_main_menu(self) -> None:
        from core.states import DataPaths, HeadquartersState
        paths = getattr(self.manager, "paths", None) or DataPaths()
        self.manager.session = None
        self.manager.switch(HeadquartersState(self.manager, paths))
        self.manager.apply_pending()
        self._screen_key = None
        self.refresh()

    # ----- the survival HUD in the 3D level --------------------------------------------------------------------------
    def _survival_hud(self, state: Any) -> None:
        if not hasattr(self, "assist_arrow"):
            return
        advice = state.survival_advice() if hasattr(state, "survival_advice") else None
        self.survival_advice_now = advice
        sim = state.sim
        # blood bar
        frac = max(0.0, min(1.0, sim.blood / settings.BLOOD_MAX))
        a = self.aspect
        self.blood_fill["frameSize"] = (0, 0.5 * frac, 0, 0.022)
        self.blood_fill["frameColor"] = (0.85, 0.06, 0.06, 1) if sim.bleeding else (0.55, 0.05, 0.06, 1)
        for n in (self.blood_back, self.blood_fill, self.blood_text):
            n.show()
        self.blood_back.setPos(-a + 0.08, 0, -0.80)
        self.blood_text.setPos(-a + 0.08, -0.765)
        from core.hint_points import wallet_of
        self.blood_text.setText(state.survival_status() + f"   HINT POINTS {wallet_of(self.manager).points}")
        if advice is None:
            self.assist_arrow.hide()
            self.assist_text.setText("")
            self.map.highlight = None
            return
        self.assist_text.setText(advice["text"])
        self.map.highlight = advice["spot"]
        step = advice.get("step")
        if not step or step == (0, 0):
            self.assist_arrow.hide()
            return
        yaw = math.radians(self.view.cam_yaw)
        wx, wy = step[0], -step[1]  # grid south (+y) is panda -y
        sx = wx * math.cos(yaw) - wy * math.sin(yaw)
        sy = wx * math.sin(yaw) + wy * math.cos(yaw)
        self.assist_arrow.setR(math.degrees(math.atan2(sx, sy)))
        self.assist_arrow.show()

    def _goal_hud(self, state: Any) -> None:
        """Phase 1 upgrade: NEXT: <place>, an arrow turned towards it (relative to the camera) and the distance."""
        if not hasattr(self, "goal_arrow"):
            return
        goal = state.next_goal() if hasattr(state, "next_goal") else None
        if goal is None:
            self.goal_arrow.hide()
            self.goal_text.setText("")
            return
        sim = state.sim
        dx, dy = goal["tile"][0] + 0.5 - sim.player.x, goal["tile"][1] + 0.5 - sim.player.y
        yaw = math.radians(self.view.cam_yaw)
        wx, wy = dx, -dy
        sx = wx * math.cos(yaw) - wy * math.sin(yaw)
        sy = wx * math.sin(yaw) + wy * math.cos(yaw)
        metres = math.hypot(dx, dy) * 1.6
        here = math.hypot(dx, dy) < 1.4
        self.goal_arrow.setR(math.degrees(math.atan2(sx, sy)))
        self.goal_arrow.show() if not here else self.goal_arrow.hide()
        text = f"NEXT:  {goal['label'].upper()}" + ("   -   YOU ARE THERE" if here else f"   {metres:.0f} m")
        self.goal_text.setText(text)
        width = self.goal_text.textNode.getWidth() * 0.040
        cx = 0.33  # between the level panel (left) and the minimap (right)
        self.goal_text.setPos(cx - width / 2 + 0.03, 0.872)
        self.goal_arrow.setPos(cx - width / 2 - 0.03, 0, 0.885)
        # entering a room: its name in large letters for a moment (and whether it is a checkpoint or has a terminal)
        room = getattr(state, "current_room", None)
        if room != getattr(self, "_banner_room", None):
            self._banner_room = room
            if room is not None and hasattr(state, "mission"):
                tags = []
                if room in getattr(state.mission, "checkpoints", ()):
                    tags.append(f"CHECKPOINT {list(state.mission.checkpoints).index(room) + 1}")
                if any(r == room for _t, r in sim.level.terminals):
                    tags.append("TERMINAL HERE (E)")
                if sim.level.exit is not None and sim.room_at(sim.level.exit) == room:
                    tags.append("EXIT HERE")
                self.room_banner.setText(state.mission.name_of(room).upper() + ("\n" + "   |   ".join(tags) if tags else ""))
                self._banner_time = 2.6
        t = getattr(self, "_banner_time", 0.0)
        if t > 0:
            self._banner_time = t - 1 / 30
            self.room_banner.setAlphaScale(min(1.0, t / 0.6))
        elif self.room_banner.getText():
            self.room_banner.setText("")

    def _hide_survival_hud(self) -> None:
        if hasattr(self, "goal_arrow"):
            self.goal_arrow.hide()
            self.goal_text.setText("")
            self.room_banner.setText("")
        if hasattr(self, "threat_arrow"):
            self.threat_arrow.hide()
            self.threat_text.setText("")
        if hasattr(self, "assist_arrow"):
            self.assist_arrow.hide()
            self.assist_text.setText("")
            for n in (self.blood_back, self.blood_fill, self.blood_text):
                n.hide()

    def _build_survival_hud(self) -> None:
        from panda3d.core import PNMImage, Texture
        img = PNMImage(64, 64, 4)
        img.fill(0, 0, 0)
        img.alphaFill(0)
        for y in range(64):
            for x in range(64):
                # an arrow pointing up: a triangle head and a short shaft
                head = y < 34 and abs(x - 31.5) <= (y - 2) * 0.62
                shaft = 34 <= y < 60 and abs(x - 31.5) <= 7
                if head or shaft:
                    img.setXelA(x, y, 1.0, 0.85, 0.25, 1.0)
        tex = Texture("assist-arrow")
        tex.load(img)
        self.assist_arrow = OnscreenImage(image=tex, pos=(0, 0, 0.50), scale=0.06, parent=self.aspect2d)
        self.assist_arrow.setTransparency(TransparencyAttrib.MAlpha)
        self.assist_arrow.hide()
        self.assist_text = OnscreenText(text="", pos=(0, 0.40), scale=0.042, fg=(1.0, 0.85, 0.30, 1),
                                        font=self.fonts.title, align=TextNode.ACenter, parent=self.aspect2d,
                                        mayChange=True, shadow=(0, 0, 0, 0.9), bg=(0, 0, 0, 0.7))
        self.blood_back = DirectFrame(frameColor=(0.15, 0.02, 0.02, 0.85), frameSize=(0, 0.5, 0, 0.022),
                                      parent=self.aspect2d)
        self.blood_fill = DirectFrame(frameColor=(0.55, 0.05, 0.06, 1), frameSize=(0, 0.5, 0, 0.022),
                                      parent=self.blood_back)
        self.blood_text = OnscreenText(text="", pos=(0, 0), scale=0.042, fg=theme.TEXT, font=self.fonts.text,
                                       align=TextNode.ALeft, parent=self.aspect2d, mayChange=True, shadow=(0, 0, 0, 0.9))
        # final 3D update: the early warning (a red chevron at the screen edge pointing at the infected, and a line)
        img = PNMImage(64, 64, 4)
        img.alphaFill(0)
        for y in range(64):
            for x in range(64):
                d = abs(x - 31.5)
                outer = y < 40 and d <= (y + 2) * 0.80
                inner = y < 40 and d <= (y - 14) * 0.80
                if outer and not inner:
                    img.setXelA(x, y, 1.0, 0.18, 0.10, 1.0)
        tex = Texture("threat-chevron")
        tex.load(img)
        self.threat_arrow = OnscreenImage(image=tex, pos=(0, 0, 0.6), scale=0.065, parent=self.aspect2d)
        self.threat_arrow.setTransparency(TransparencyAttrib.MAlpha)
        self.threat_text = OnscreenText(text="", pos=(0, -0.66), scale=0.046, fg=(1.0, 0.55, 0.45, 1),
                                        font=self.fonts.title, align=TextNode.ACenter, parent=self.aspect2d,
                                        mayChange=True, shadow=(0, 0, 0, 0.95), bg=(0.12, 0.0, 0.0, 0.75))
        # Phase 1 upgrade: the "NEXT" pointer at the top: where to go now (checkpoint, terminal or exit) and how far
        img = PNMImage(64, 64, 4)
        img.alphaFill(0)
        for y in range(64):
            for x in range(64):
                if (y < 34 and abs(x - 31.5) <= (y - 2) * 0.62) or (34 <= y < 60 and abs(x - 31.5) <= 7):
                    img.setXelA(x, y, 0.45, 1.0, 0.55, 1.0)
        tex = Texture("goal-arrow")
        tex.load(img)
        self.goal_arrow = OnscreenImage(image=tex, pos=(0, 0, 0.885), scale=0.035, parent=self.aspect2d)
        self.goal_arrow.setTransparency(TransparencyAttrib.MAlpha)
        self.goal_text = OnscreenText(text="", pos=(0.06, 0.872), scale=0.040, fg=(0.80, 1.0, 0.82, 1),
                                      font=self.fonts.title, align=TextNode.ALeft, parent=self.aspect2d, mayChange=True,
                                      shadow=(0, 0, 0, 0.95), bg=(0.0, 0.06, 0.02, 0.70))
        self.room_banner = OnscreenText(text="", pos=(0, 0.36), scale=0.070, fg=(0.97, 0.95, 0.93, 1),
                                        font=self.fonts.title, align=TextNode.ACenter, parent=self.aspect2d,
                                        mayChange=True, shadow=(0, 0, 0, 0.95))
        self.room_banner.setTransparency(TransparencyAttrib.MAlpha)
        for node in (self.assist_text, self.blood_text, self.threat_text, self.goal_text, self.room_banner):
            self.text_box(node)  # Phase 2: readable over the 3D picture
        self.threat_now: list = []
        self._threat_heard: dict[str, float] = {}
        self._threat_sound_at = -99.0
        self._hide_survival_hud()

    def _threat_hud(self, state: Any) -> None:
        """Final 3D update: warn early about an infected the player can know about (found room or in sight).

        A red chevron at the edge of the screen points at the nearest one, a line says what and how far, a soft growl
        sounds the first time each one comes in range (at most every 3 s), the minimap rings it and a red ring pulses
        on the floor under it. Infected in rooms not found yet are never shown."""
        if not hasattr(self, "threat_arrow"):
            return
        threats = state.threats() if hasattr(state, "threats") else []
        self.threat_now = threats
        ids = {t["id"] for t in threats}
        self.map.warned = ids
        self.view.set_threat_marks(ids)
        if not threats:
            self.threat_arrow.hide()
            self.threat_text.setText("")
            return
        t0 = threats[0]
        yaw = math.radians(self.view.cam_yaw)
        wx, wy = t0["dx"], -t0["dy"]
        sx = wx * math.cos(yaw) - wy * math.sin(yaw)
        sy = wx * math.sin(yaw) + wy * math.cos(yaw)
        ang = math.atan2(sx, sy)  # 0 = straight ahead on screen
        a = self.aspect
        self.threat_arrow.setPos(math.sin(ang) * min(a - 0.15, 0.95), 0, 0.05 + math.cos(ang) * 0.62)
        self.threat_arrow.setR(math.degrees(ang))
        self.threat_arrow.show()
        deg = (math.degrees(ang) + 360) % 360
        where = ("AHEAD", "AHEAD-RIGHT", "RIGHT", "BEHIND-RIGHT", "BEHIND", "BEHIND-LEFT", "LEFT", "AHEAD-LEFT")[
            int(((deg + 22.5) % 360) // 45)]
        metres = t0["distance"] * 1.6
        hunting = t0["state"] in ("CHASE", "ATTACK")
        what = "INFECTED" if t0["kind"] == "normal" else f"{t0['kind'].upper()} INFECTED"
        verb = "IS HUNTING YOU" if hunting else ("IS COMING CLOSER" if t0["approaching"] else "NEARBY")
        more = f"   (+{len(threats) - 1} more)" if len(threats) > 1 else ""
        self.threat_text.setText(f"! {what} {verb}  -  {where}, {metres:.0f} m{more}")
        now = globalClock.getFrameTime()  # noqa: F821
        for t in threats:
            last = self._threat_heard.get(t["id"], -99.0)
            if now - last > 12.0 and now - self._threat_sound_at > 3.0:
                self._threat_heard[t["id"]] = now
                self._threat_sound_at = now
                if getattr(self, "autoplay", None) is None:
                    self.audio.sfx("zombie_growl", max(0.25, 0.7 - t["distance"] * 0.06), rate=0.9)
                break


def _panda_path(path: Any) -> Any:
    """A file path in Panda3D's own form. Windows "C:\\Users\\..." (or "C:/Users/...") must become "/c/Users/...";
    passing the Windows form makes loadTexture fail ("Could not load texture")."""
    from panda3d.core import Filename
    return Filename.fromOsSpecific(str(path))
