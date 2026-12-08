"""Phase 2: the clue notebook (J): everything found, as an open book with two pages, turned with NEXT / PREVIOUS.

Four bookmarks: CLUES, DOCUMENTS, PHOTOGRAPHS, NOTES. Each entry is numbered, has an amber magnifier mark, says where
it was found (level and room) and gives the words found there, in dark bold ink on light paper. The pages are filled
by measuring each entry, so nothing is cut off. The notebook keeps everything a lead character has found across the
levels (saved next to the profile, see journal_store.py).
"""
from __future__ import annotations

from typing import Any

TABS = ("CLUES", "DOCUMENTS", "PHOTOGRAPHS", "NOTES")
PAPER = (0.88, 0.83, 0.72, 1)
PAPER_DARK = (0.78, 0.71, 0.58, 1)
INK = (0.12, 0.08, 0.06, 1)
INK_RED = (0.55, 0.06, 0.05, 1)
AMBER = (0.85, 0.55, 0.10, 1)
SCALE = 0.040
PAGE_TOP, PAGE_BOTTOM = 0.56, -0.62


class ClueNotebook:
    def __init__(self, app: Any, journal: dict, tab: str = "CLUES", spread: int = 0, on_close: Any = None) -> None:
        self.app = app
        self.journal = journal
        self.tab = tab if tab in TABS else "CLUES"
        self.spread = spread
        self.on_close = on_close
        self.root = None
        self.pages: list[list[tuple[int, str, str]]] = []
        self.build()

    # ----- layout -----------------------------------------------------------------------------------------------
    def _page_width(self) -> float:
        a = self.app.aspect
        return min(1.25, a - 0.30) - 0.20

    def paginate(self) -> list[list[tuple[int, str, str]]]:
        """Entries of the current tab, split into pages that fit (measured with the real font)."""
        from panda3d.core import TextNode
        items = list(self.journal.get(self.tab, []))
        width = self._page_width() - 0.16
        tn = TextNode("measure")
        tn.setFont(self.app.fonts.text)
        tn.setWordwrap(width / SCALE)
        pages: list[list[tuple[int, str, str]]] = []
        page: list[tuple[int, str, str]] = []
        used = 0.0
        room = PAGE_TOP - PAGE_BOTTOM
        for n, (where, text) in enumerate(items, start=1):
            tn.setText(text)
            h = 0.065 + max(1, tn.getNumRows()) * SCALE * tn.getLineHeight() + 0.05
            if page and used + h > room:
                pages.append(page)
                page, used = [], 0.0
            page.append((n, where, text))
            used += h
        if page:
            pages.append(page)
        return pages or [[]]

    def build(self) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        self.destroy()
        app = self.app
        a = app.aspect
        f = app.fonts
        self.pages = self.paginate()
        last_spread = max(0, (len(self.pages) - 1) // 2)
        self.spread = max(0, min(self.spread, last_spread))
        root = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.96), frameSize=(-a, a, -1, 1), parent=app.aspect2d,
                           state=DGG.NORMAL)
        root.setBin("gui-popup", 40)
        self.root = root
        half = min(1.25, a - 0.30)
        # the book: cover, two pages, the spine
        DirectFrame(frameColor=(0.22, 0.05, 0.04, 1), frameSize=(-half - 0.06, half + 0.06, -0.80, 0.74), parent=root)
        DirectFrame(frameColor=(0.40, 0.08, 0.06, 1), frameSize=(-half - 0.06, half + 0.06, 0.734, 0.74), parent=root)
        DirectFrame(frameColor=PAPER, frameSize=(-half, -0.02, -0.74, 0.68), parent=root)
        DirectFrame(frameColor=PAPER, frameSize=(0.02, half, -0.74, 0.68), parent=root)
        DirectFrame(frameColor=PAPER_DARK, frameSize=(-0.06, -0.02, -0.74, 0.68), parent=root)
        DirectFrame(frameColor=PAPER_DARK, frameSize=(0.02, 0.06, -0.74, 0.68), parent=root)
        DirectFrame(frameColor=(0.10, 0.03, 0.02, 1), frameSize=(-0.02, 0.02, -0.76, 0.70), parent=root)
        OnscreenText(text="CLUE NOTEBOOK", pos=(0, 0.80), scale=0.075, fg=(0.97, 0.95, 0.93, 1), font=f.title,
                     align=TextNode.ACenter, parent=root)
        # bookmarks
        for k, name in enumerate(TABS):
            on = name == self.tab
            w = 0.46
            x = -2 * (w + 0.03) + k * (w + 0.03) + 0.015
            b = DirectButton(text=f"{name}  ({len(self.journal.get(name, []))})", text_font=f.text, text_scale=0.038,
                             text_fg=(1, 1, 1, 1) if on else (0.85, 0.78, 0.70, 1), frameSize=(0, w, -0.035, 0.05),
                             text_pos=(w / 2, -0.008), relief=DGG.FLAT,
                             frameColor=((0.62, 0.05, 0.06, 1),) * 4 if on else
                             ((0.25, 0.06, 0.05, 1), (0.45, 0.06, 0.06, 1), (0.35, 0.05, 0.05, 1), (0.2, 0.2, 0.2, 1)),
                             pos=(x, 0, 0.62), command=self.show_tab, extraArgs=[name], parent=root,
                             clickSound=app._click)
            b.setPos(x, 0, 0.635)
        # the two pages
        for side, index in ((-1, 2 * self.spread), (1, 2 * self.spread + 1)):
            left = (-half + 0.08) if side < 0 else 0.10
            entries = self.pages[index] if index < len(self.pages) else []
            y = PAGE_TOP
            if not entries and index == 0:
                OnscreenText(text="Nothing found yet. Explore the rooms: what you find is written here.",
                             pos=(left, y - 0.05), scale=SCALE, fg=INK, font=f.italic, align=TextNode.ALeft,
                             wordwrap=(self._page_width() - 0.10) / SCALE, parent=root)
            for n, where, text in entries:
                mark = DirectFrame(frameColor=AMBER, frameSize=(-0.022, 0.022, -0.022, 0.022), pos=(left + 0.02, 0, y - 0.018),
                                   parent=root)
                mark.setR(45)
                OnscreenText(text=str(n), pos=(left + 0.02, y - 0.030), scale=0.030, fg=(1, 1, 1, 1), font=f.title,
                             align=TextNode.ACenter, parent=root)
                OnscreenText(text=where.upper(), pos=(left + 0.07, y - 0.030), scale=0.032, fg=INK_RED, font=f.title,
                             align=TextNode.ALeft, parent=root)
                t = OnscreenText(text=text, pos=(left + 0.07, y - 0.090), scale=SCALE, fg=INK, font=f.text,
                                 align=TextNode.ALeft, wordwrap=(self._page_width() - 0.16) / SCALE, parent=root)
                rows = max(1, t.textNode.getNumRows())
                y -= 0.065 + rows * SCALE * t.textNode.getLineHeight() + 0.05
            OnscreenText(text=str(index + 1), pos=(-half + 0.10 if side < 0 else half - 0.10, -0.70), scale=0.034,
                         fg=INK_RED, font=f.title, align=TextNode.ACenter, parent=root)
        # page turning and closing
        colours = ((0.22, 0.02, 0.03, 0.95), (0.62, 0.05, 0.06, 1), (0.40, 0.03, 0.04, 1), (0.15, 0.12, 0.12, 0.6))
        for label, fn, x, enabled in (("<  PREVIOUS PAGE", self.prev_page, -half - 0.06, self.spread > 0),
                                      ("NEXT PAGE  >", self.next_page, half + 0.06 - 0.50, self.spread < last_spread),
                                      ("CLOSE  (J)", self.close, -0.18, True)):
            w = 0.50 if "PAGE" in label else 0.36
            b = DirectButton(text=label, text_font=f.title, text_scale=0.040, text_fg=(1, 1, 1, 1) if enabled else
                             (0.5, 0.45, 0.45, 1), frameSize=(0, w, -0.04, 0.055), text_pos=(w / 2, -0.008),
                             relief=DGG.FLAT, frameColor=colours, pos=(x, 0, -0.91), command=fn if enabled else None,
                             parent=root, clickSound=app._click)
        OnscreenText(text=f"PAGES {2 * self.spread + 1}-{2 * self.spread + 2} OF {max(1, len(self.pages))}",
                     pos=(0, -0.985), scale=0.030, fg=(0.85, 0.80, 0.75, 1), font=f.text, align=TextNode.ACenter,
                     parent=root)

    # ----- actions ----------------------------------------------------------------------------------------------
    def show_tab(self, tab: str) -> None:
        self.tab, self.spread = tab, 0
        self.app.audio.sfx("ui_click", 0.5)
        self.build()

    def next_page(self) -> None:
        if 2 * (self.spread + 1) < len(self.pages):
            self.spread += 1
            self.app.audio.sfx("ui_hover", 0.7)
            self.build()

    def prev_page(self) -> None:
        if self.spread > 0:
            self.spread -= 1
            self.app.audio.sfx("ui_hover", 0.7)
            self.build()

    def close(self) -> None:
        self.destroy()
        if self.on_close is not None:
            self.on_close()

    def destroy(self) -> None:
        if self.root is not None:
            self.root.destroy()
            self.root = None
