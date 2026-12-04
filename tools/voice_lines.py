"""Dev tool: list every spoken line of the campaign (story scenes) with the voice that reads it.

Used by tools/gen_voice.py (offline voice generation) and by ui/voice.py's tests. No Panda3D, no TTS here.
Rules (approved 29 Nov 2026): characters speak only their own direct dialogue; a narrator reads every line with no
speaker (environment, observations, flashback way in/out); the written text of documents and title cards is read on screen, not voiced; a recorded
document with a speaker (Dr. Rourke's LOG 311 testimony) is spoken by that speaker, its framing lines by the narrator.
Leah, Hale, Ines and Noah have no approved voice: subtitles only.
"""
from __future__ import annotations


from story.voice_map import line_key, voice_for  # noqa: E402,F401


def all_scenes(campaign):
    seen, out = set(), []

    def walk(o, depth=0):
        if depth > 10 or id(o) in seen or isinstance(o, (str, int, float, bool, type(None))):
            return
        seen.add(id(o))
        if hasattr(o, "playable_lines") and hasattr(o, "kind"):
            out.append(o)
            return
        if isinstance(o, dict):
            o = list(o.values())
        if isinstance(o, (list, tuple)):
            for x in o:
                walk(x, depth + 1)
            return
        fields = getattr(o, "__dataclass_fields__", None) or getattr(o, "__dict__", {})
        for k in fields:
            try:
                walk(getattr(o, k), depth + 1)
            except Exception:  # noqa: BLE001
                pass
    walk(campaign)
    return out


def spoken_lines(campaign) -> list[tuple[str, str, str, str]]:
    """(key, voice, who, text) for every voiced line, without duplicates."""
    rows, keys = [], set()
    names = [campaign.character(lead).name.split()[0] for lead in campaign.leads]  # {lead} = the chosen first name
    for scene in all_scenes(campaign):
        if getattr(scene, "panel", "") or scene.kind == "card":
            continue
        recording = scene.kind == "document" and any(line.who for line in scene.lines)
        for line in scene.playable_lines():
          for text in ([line.text.replace("{lead}", n).strip() for n in names] if "{lead}" in line.text
                       else [line.text.strip()]):
            if scene.kind == "document" and not line.who and not recording:
                continue  # a written record is read on screen; a recording (LOG 311) is spoken, its frame by the narrator
            voice = voice_for(line.who)
            if not text or voice is None:
                continue
            key = line_key(line.who, text)
            if key not in keys:
                keys.add(key)
                rows.append((key, voice, line.who, text))
    return rows
