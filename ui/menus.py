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

    def _panel(self, left: float, right: float, bottom: float, top: float, alpha: float = 0.55,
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

    def popup(self, title: str, lines: list[str], buttons: list[tuple[str, Any]]) -> None:
        """A centred dark panel over a dimmed screen that blocks clicks behind it. Esc closes it (same as CANCEL)."""
        self.close_popup()
        a = self.aspect
        veil = DirectFrame(frameColor=(0, 0, 0, 0.72), frameSize=(-a, a, -1, 1), parent=self.aspect2d, state=DGG.NORMAL)
        veil.setBin("gui-popup", 60)
        half_w = min(1.05, a - 0.15)
        height = 0.36 + 0.065 * len(lines)
        top = height / 2 + 0.06
        box = DirectFrame(frameColor=(0.04, 0.0, 0.01, 0.96), frameSize=(-half_w, half_w, -height / 2 - 0.08, top),
                          parent=veil)
        DirectFrame(frameColor=theme.RED, frameSize=(-half_w, half_w, top - 0.006, top), parent=box)
        OnscreenText(text=title, pos=(0, top - 0.11), scale=0.06, fg=theme.WHITE, font=self.fonts.title,
                     align=TextNode.ACenter, parent=box)
        for k, line in enumerate(lines):
            OnscreenText(text=line, pos=(-half_w + 0.08, top - 0.22 - k * 0.065), scale=0.042, fg=theme.TEXT,
                         font=self.fonts.text, align=TextNode.ALeft, parent=box, wordwrap=(2 * half_w - 0.16) / 0.042)
        n = len(buttons)
        bw = min(0.55, (2 * half_w - 0.2 - 0.05 * (n - 1)) / max(1, n))
        for k, (label, fn) in enumerate(buttons):
            x = -((bw + 0.05) * n - 0.05) / 2 + bw / 2 + k * (bw + 0.05)
            self._mbutton(label, fn, x, -height / 2 + 0.0, bw, 0.10, 0.045, style="solid" if k == 0 else "small",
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

    def _intro_continue(self) -> None:
        self.submit("")

    def _animate_intro(self, dt: float) -> None:
        if self._mode != "intro":
            return
        self._intro_time = getattr(self, "_intro_time", 0.0) + dt
        for k, node in enumerate(getattr(self, "_intro_lines", [])):
            t = self._intro_time - 0.8 - k * 0.9
            node.setAlphaScale(max(0.0, min(1.0, t / 1.2)))

    # ----- generic centred choices (Have you played before?) -------------------------------------------------------
    def _centred_options_screen(self, state: Any) -> None:
        self._enter_mode("menu")
        a = self.aspect
        self.console.setText(self._render(state, wide=True))
        self.heading.setText("WELCOME")  # (hidden here; kept for tests and screen readers)
        key = ("centred", id(state), round(a, 2))
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        self._title_block(0.66, 0.12)
        self._label(str(getattr(state, "title", "")).upper(), 0, 0.30, 0.07, theme.WHITE, self.fonts.title)
        subtitle = getattr(state, "subtitle", "") or getattr(state, "prompt", "")
        if subtitle:
            self._label(subtitle, 0, 0.20, 0.045, theme.GREY_TEXT)
        options = list(getattr(state, "options", ()))
        self._panel(-0.55, 0.55, 0.10 - 0.12 * len(options) - 0.04, 0.12)
        for i, opt in enumerate(options):
            self._mbutton(str(getattr(opt, "label", opt)).upper(), self._send, 0, 0.04 - i * 0.12, 1.0, 0.10, 0.045,
                          extra=[str(i + 1)])

    # ----- the main menu (HeadquartersState) ------------------------------------------------------------------------
    def _main_menu_screen(self, state: Any) -> None:
        self._enter_mode("menu")
        a = self.aspect
        self.console.setText(self._render(state, wide=True))  # kept for tests and screen readers (not drawn)
        self.heading.setText("MAIN MENU")  # (hidden here; kept for tests and screen readers)
        save = self.manager.campaign_save.progress
        key = ("menu", id(state), round(a, 2), len(state.options), save, self.autoplay is None)
        if key == self._screen_key:
            return
        self._screen_key = key
        self._clear_buttons()
        self._clear_cards()
        self._title_block(0.72, 0.13)
        self._label(self._dashboard_line(), 0, 0.47, 0.040, theme.GREY_TEXT)
        index = {getattr(o, "label", str(o)): str(i + 1) for i, o in enumerate(state.options)}
        items: list[tuple[str, Any, list]] = []
        if settings.TEXT_MENU_CONTINUE in index:
            items.append(("CONTINUE", self._send, [index[settings.TEXT_MENU_CONTINUE]]))
        items.append(("NEW GAME", self._new_game_clicked, [index[settings.TEXT_MENU_NEW_GAME]]))
        if settings.TEXT_MENU_CHAPTERS in index:
            items.append(("CHAPTERS", self._send, [index[settings.TEXT_MENU_CHAPTERS]]))
        if settings.TEXT_MENU_CHARACTERS in index:
            items.append(("CHARACTERS", self._send, [index[settings.TEXT_MENU_CHARACTERS]]))
        if self.autoplay is None and getattr(self.manager, "campaign", None) is not None:
            items.append(("WATCH THE STORY", self._watch_story_clicked, []))
        if settings.TEXT_MENU_TRAINING in index:
            items.append(("FIELD TRAINING", self._send, [index[settings.TEXT_MENU_TRAINING]]))
        if settings.TEXT_MENU_INSTRUCTIONS in index:
            items.append(("HOW TO PLAY", self._send, [index[settings.TEXT_MENU_INSTRUCTIONS]]))
        items.append(("SETTINGS", self.toggle_settings, []))
        items.append(("EXIT", self._send, [index[settings.TEXT_MENU_EXIT]]))
        step = 0.105
        top = 0.37
        self._panel(-0.50, 0.50, top - step * len(items) - 0.03, top + 0.02)
        for k, (label, fn, extra) in enumerate(items):
            self._mbutton(label, fn, 0, top - 0.055 - k * step, 0.92, 0.095, 0.050, extra=extra)
        dev = [(lab, index[key_]) for lab, key_ in (("LEVEL SELECT [TEST]", settings.TEXT_MENU_LEVEL_SELECT),
                                                    ("WALK A LEVEL [TEST]", settings.TEXT_MENU_FIELD),
                                                    ("TECH CHART", settings.TEXT_MENU_TECH_CHART)) if key_ in index]
        self._label("DEVELOPER", 0, -0.80, 0.028, GREY, self.fonts.title)
        for k, (label, cmd) in enumerate(dev):
            x = -((0.52 + 0.04) * len(dev) - 0.04) / 2 + 0.26 + k * 0.56
            self._mbutton(label, self._send, x, -0.88, 0.52, 0.07, 0.034, extra=[cmd], style="small", fg=theme.GREY_TEXT)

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
            "Pause / resume: F11.   Exit: F12."],
            [("EMMA CARTER", lambda: (self.close_popup(), self.start_autoplay("emma"))),
             ("RYAN MITCHELL", lambda: (self.close_popup(), self.start_autoplay("ryan"))),
             ("CANCEL", self.close_popup)])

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
                status = {"replay": "completed", "continue": "available"}.get(kind, "locked")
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
        self.shown_cards = cards
        done = sum(1 for c in cards if c["status"] == "completed")
        # dashboard: who, how far, points so far
        self._label("CHAPTERS", -a + 0.10, 0.84, 0.085, theme.WHITE, self.fonts.title, TextNode.ALeft)
        self._panel(-a + 0.08, a - 0.08, 0.56, 0.76, alpha=0.6)
        portrait = theme.UI_DIR / "portraits" / f"{state.lead_id}.png"
        if portrait.is_file():
            tex = self.loader.loadTexture(str(portrait.as_posix()))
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
        edge = {"completed": GREEN_EDGE, "available": theme.RED, "locked": GREY}[status]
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
                 "locked": "LOCKED"}[status]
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
        met = sum(1 for e in entries if not e.locked)
        self._label("CHARACTERS", -a + 0.10, 0.84, 0.085, theme.WHITE, self.fonts.title, TextNode.ALeft)
        self._label(f"{met} OF {len(entries)} MET", -a + 0.10, 0.75, 0.036, theme.GREY_TEXT, self.fonts.title,
                    TextNode.ALeft)
        # left: the list (portrait tiles; locked = black tile with a lock)
        list_r = -a + 0.92
        self._panel(-a + 0.08, list_r, -0.82, 0.70, alpha=0.6)
        rows = len(entries)
        step = min(0.15, 1.46 / max(1, rows))
        for i, e in enumerate(entries):
            y = 0.62 - i * step
            sel = i == state.selected
            b = DirectButton(frameSize=(0, list_r - (-a + 0.10) - 0.02, -step * 0.46, step * 0.46),
                             frameColor=((0.45, 0.03, 0.05, 0.9) if sel else (0, 0, 0, 0), (0.55, 0.03, 0.05, 0.9),
                                         (0.35, 0.02, 0.04, 0.8), (0, 0, 0, 0)),
                             relief=DGG.FLAT, pos=(-a + 0.10, 0, y), command=self._select_character, extraArgs=[i],
                             parent=self.aspect2d, clickSound=self._click, rolloverSound=self._hover)
            self._buttons.append(b)
            thumb = step * 0.40
            self._portrait_or_silhouette(e, b, 0.02 + thumb, 0, thumb)
            OnscreenText(text=e.name.upper() if not e.locked else "? ? ?", pos=(0.06 + 2 * thumb, 0.005),
                         scale=min(0.042, step * 0.32), fg=theme.WHITE if not e.locked else GREY, font=self.fonts.title,
                         align=TextNode.ALeft, parent=b)
            OnscreenText(text=e.role if not e.locked else "locked", pos=(0.06 + 2 * thumb, -step * 0.26),
                         scale=min(0.03, step * 0.22), fg=theme.RED_TEXT if not e.locked else GREY,
                         font=self.fonts.text, align=TextNode.ALeft, parent=b)
        # centre: the full-body model (or a large portrait / silhouette)
        entry = entries[state.selected] if entries else None
        self._show_collection_model(entry, -a + 0.95, a - 1.30)
        # right: name, role, biography
        info_l = a - 1.25
        self._panel(info_l, a - 0.08, -0.82, 0.70, alpha=0.6)
        if entry is not None:
            if entry.locked:
                self._label("? ? ?", info_l + 0.06, 0.58, 0.08, GREY, self.fonts.title, TextNode.ALeft)
                self._label("Not met yet. This character appears later in the story.", info_l + 0.06, 0.46, 0.040,
                            theme.GREY_TEXT, align=TextNode.ALeft, wrap=(a - 0.15 - info_l) / 0.040)
            else:
                self._label(entry.name.upper(), info_l + 0.06, 0.58, 0.07, theme.WHITE, self.fonts.title, TextNode.ALeft,
                            wrap=(a - 0.15 - info_l) / 0.07)
                self._label(entry.role, info_l + 0.06, 0.48, 0.042, theme.RED_TEXT, align=TextNode.ALeft,
                            wrap=(a - 0.15 - info_l) / 0.042)
                text = entry.bio or "The story has not told more about them yet."
                self._label(text, info_l + 0.06, 0.36, 0.040, theme.TEXT, align=TextNode.ALeft,
                            wrap=(a - 0.15 - info_l) / 0.040)
                if entry.first_seen:
                    self._label("FIRST MET", info_l + 0.06, -0.58, 0.032, theme.GREY_TEXT, self.fonts.title,
                                TextNode.ALeft)
                    self._label(entry.first_seen, info_l + 0.06, -0.65, 0.034, theme.TEXT, align=TextNode.ALeft,
                                wrap=(a - 0.15 - info_l) / 0.034)
        back = self._mbutton("<  BACK", self.state_back, -a + 0.25, -0.92, 0.30, 0.07, 0.036, style="small",
                             font=self.fonts.title)
        back["text"] = "<  BACK"

    def _select_character(self, index: int) -> None:
        state = self.manager.current
        if hasattr(state, "select"):
            state.select(index)
            self.refresh()

    def _portrait_or_silhouette(self, entry: Any, parent: Any, x: float, y: float, half: float) -> None:
        if entry.portrait and not entry.locked:
            path = theme.UI_DIR / "portraits" / f"{entry.portrait}.png"
            if path.is_file():
                OnscreenImage(image=self.loader.loadTexture(path.as_posix()), pos=(x, 0, y), scale=(half, 1, half),
                              parent=parent)
                return
        if entry.cid == "professor" or entry.cid == "rourke" or entry.locked:
            name = "silhouette_rourke.png" if entry.cid == "rourke" and not entry.locked else "silhouette_radio.png"
            path = theme.UI_DIR / "portraits" / name
            if path.is_file():
                img = OnscreenImage(image=self.loader.loadTexture(path.as_posix()), pos=(x, 0, y), scale=(half, 1, half),
                                    parent=parent)
                if entry.locked:
                    img.setColorScale(0.25, 0.25, 0.25, 1)
                if entry.locked:
                    self._lock_icon(parent, x, y - half * 0.1, half * 0.35)
                return
        DirectFrame(frameColor=(0.08, 0.08, 0.08, 1), frameSize=(x - half, x + half, y - half, y + half), parent=parent)
        OnscreenText(text=entry.name[:1], pos=(x, y - half * 0.3), scale=half, fg=theme.GREY_TEXT, font=self.fonts.title,
                     parent=parent)

    def _show_collection_model(self, entry: Any, left: float, right: float) -> None:
        """The full-body 3D model turning slowly (a black silhouette while locked), drawn in its own small 3D view."""
        self._collection_clear_model()
        if entry is None:
            return
        model_id = entry.model
        if model_id is None and entry.locked and entry.cid in ("sophia", "daniel"):
            model_id = {"sophia": "sophia", "daniel": "daniel"}[entry.cid]  # the shape only, all black
        if model_id is None:
            holder = self.aspect2d.attachNewNode("collection-portrait")
            self._cards.append(holder)
            self._portrait_or_silhouette(entry, holder, (left + right) / 2, 0.0, 0.42)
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
            amb.setColor((0.38, 0.33, 0.33, 1))
            root.setLight(root.attachNewNode(amb))
            key = DirectionalLight("coll-key")
            key.setColor((0.95, 0.88, 0.80, 1))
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
            lens.setFov(28)
            cam.setLens(lens)
            cam_np = root.attachNewNode(cam)
            cam_np.setPos(0, -6.2, 1.05)
            cam_np.lookAt(0, 0, 0.9)
            self._coll_root, self._coll_cam = root, cam_np
            self._coll_turn = root.attachNewNode("turntable")
        return self._coll_turn

    def _collection_region(self, left: float, right: float) -> None:
        a = self.aspect
        l, r = (left + a) / (2 * a), (right + a) / (2 * a)
        if getattr(self, "_coll_dr", None) is None:
            dr = self.win.makeDisplayRegion(l, r, 0.08, 0.86)
            dr.setSort(5)
            dr.setClearDepthActive(True)
            dr.setCamera(self._coll_cam)
            self._coll_dr = dr
        else:
            self._coll_dr.setDimensions(l, r, 0.08, 0.86)
            self._coll_dr.setActive(True)
        lens = self._coll_cam.node().getLens()
        lens.setAspectRatio(max(0.2, (r - l) * self.win.getXSize()) / max(1, 0.78 * self.win.getYSize()))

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
        self.blood_text.setText(state.survival_status())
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

    def _hide_survival_hud(self) -> None:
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
                    img.setXelA(x, 63 - y if False else y, 1.0, 0.85, 0.25, 1.0)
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
        self.blood_text = OnscreenText(text="", pos=(0, 0), scale=0.032, fg=theme.TEXT, font=self.fonts.text,
                                       align=TextNode.ALeft, parent=self.aspect2d, mayChange=True, shadow=(0, 0, 0, 0.9))
        self._hide_survival_hud()
