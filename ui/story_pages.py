"""Phase 2: story scenes shown as pages of about two readable paragraphs (instead of one short line per screen).

A paragraph is a run of consecutive lines by the same speaker (the narrator counts as a speaker), about
PARAGRAPH_CHARS letters at most. A page holds about MAX_CHARS letters: two narration paragraphs, or up to four short
replies of a conversation; a paragraph longer than a page is split between lines. Every line keeps its
own voice file: on a page the lines are spoken one after another while the whole page stays on screen.
"""
from __future__ import annotations

from typing import Any

MAX_CHARS = 560
MAX_PARAGRAPHS = 4


def speaker_of(line: Any) -> str:
    who = (getattr(line, "who", "") or "").strip()
    return "narrator" if not who or who.lower() == "narrator" else who.split("(")[0].strip().lower()


PARAGRAPH_CHARS = 280


def paragraphs(lines: list) -> list[list[int]]:
    """Line indices grouped into paragraphs (same speaker in a row, about PARAGRAPH_CHARS letters at most)."""
    out: list[list[int]] = []
    for i, line in enumerate(lines):
        size = sum(len(getattr(lines[j], "text", "") or "") for j in out[-1]) if out else 0
        if out and speaker_of(lines[out[-1][-1]]) == speaker_of(line) and size < PARAGRAPH_CHARS:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def paginate(lines: list, max_chars: int = MAX_CHARS, max_paragraphs: int = MAX_PARAGRAPHS) -> list[list[list[int]]]:
    """Pages -> paragraphs -> line indices. Every line is on exactly one page, in order."""
    pages: list[list[list[int]]] = []
    page: list[list[int]] = []
    size = 0
    for para in paragraphs(lines):
        chunk: list[int] = []
        chunk_size = 0
        for i in para:
            n = len(getattr(lines[i], "text", "") or "")
            if chunk and size + chunk_size + n > max_chars:
                # this paragraph does not fit: close what we have and start a new page
                if page or chunk:
                    page.append(chunk)
                    pages.append(page)
                page, size, chunk, chunk_size = [], 0, [], 0
            chunk.append(i)
            chunk_size += n
        if page and (len(page) >= max_paragraphs or size + chunk_size > max_chars):
            pages.append(page)
            page, size = [], 0
        page.append(chunk)
        size += chunk_size
    if page:
        pages.append(page)
    return [[p for p in pg if p] for pg in pages if any(pg)]


def page_of(pages: list[list[list[int]]], index: int) -> int:
    for k, pg in enumerate(pages):
        if any(index in para for para in pg):
            return k
    return 0


def first_line(pages: list[list[list[int]]], page: int) -> int:
    return pages[page][0][0]


def last_line(pages: list[list[list[int]]], page: int) -> int:
    return pages[page][-1][-1]
