"""Who speaks each story line aloud (approved 29 Nov 2026). Pure data rules: no audio, no Panda3D.

Characters speak only their own direct dialogue. A narrator reads every line with no speaker (environment,
observations, the way into and out of a flashback). The written text of documents and title cards is read on screen;
a recorded document with a speaker (Dr. Rourke's LOG 311 testimony) is spoken by that speaker.
The Professor is heard through a radio filter while he is 'Professor' / 'Professor (radio)', which is every line
before the Level 3.3 reveal; from the reveal on the story names him Voss and his voice is clean.
Leah, Hale, Ines and Noah have no approved voice yet: subtitles only.
"""

from __future__ import annotations

import hashlib

VOICE_IDS = ("emma", "ryan", "sophia", "daniel", "rourke", "professor", "professor_radio", "narrator")


def voice_for(who: str) -> str | None:
    """The voice id for a speaker, or None (subtitles only)."""
    key = who.split("(")[0].strip().lower()
    if key in ("", "narrator"):
        return "narrator"
    if key.startswith("the "):
        key = key[4:]
    if key == "professor":
        return "professor_radio"
    if key in ("voss", "alexander voss", "professor voss"):
        return "professor"
    if key in ("dr. rourke", "rourke", "dr rourke", "dr. nadia rourke"):
        return "rourke"
    first = key.split(" ")[0]
    return first if first in ("emma", "ryan", "sophia", "daniel") else None


def is_narration(who: str) -> bool:
    return voice_for(who) == "narrator"


def line_key(who: str, text: str) -> str:
    """The file name (without .ogg) of a line's recording."""
    voice = voice_for(who) or "none"
    return hashlib.sha1(f"{voice}|{text.strip()}".encode("utf-8")).hexdigest()[:16]
