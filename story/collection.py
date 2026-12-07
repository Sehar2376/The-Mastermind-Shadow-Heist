"""Delivery A: the CHARACTER COLLECTION.

Every character who speaks in the story is listed, in the order the story introduces them. A character stays a locked
black silhouette ("???") until a scene in which they appear has really been shown to the player (never earlier: no
spoilers). Some characters are revealed in two steps:
  * The Professor: first only a voice on the radio (no face, the bio from characters.json), and his real face and name
    only after "The Professor Arrives" (end of Level 3.3), exactly as the dialogue portraits already do;
  * Dr. Nadia Rourke: first "Rourke" in Daniel's memory, her full name and work only after her own LOG 311.
Names, roles and biographies come only from the story data (characters.json and the scenes' own titles and lines);
nothing new is written about anyone.

Pure logic: no engine, no screen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# speaker labels in the scenes -> collection id (and the reveal stage that label gives)
_SPEAKERS = {"emma": ("emma", 1), "ryan": ("ryan", 1), "sophia": ("sophia", 1), "daniel": ("daniel", 1),
             "professor": ("professor", 1), "voss": ("professor", 2), "noah": ("noah", 1), "leah": ("leah", 1),
             "ines": ("ines", 1), "hale": ("hale", 1), "rourke": ("rourke", 1), "dr. rourke": ("rourke", 2)}
ORDER = ("emma", "ryan", "professor", "noah", "sophia", "leah", "daniel", "ines", "hale", "rourke")
MODELS = {"emma": "player", "ryan": "ryan", "sophia": "sophia", "daniel": "daniel", "professor": "professor"}
PORTRAITS = {"emma": "emma", "ryan": "ryan", "sophia": "sophia", "daniel": "daniel", "professor": "professor",
             "leah": "anna", "ines": "anna", "hale": "hale",
             # portrait update: the female scientist and Noah now have faces (from uploaded models, see
             # scripts/make_story_portraits.py); the same pictures as in their story scenes
             "rourke": "rourke", "noah": "noah"}  # the images the dialogue already uses (assets/ui/portraits)


def speaker_id(label: str) -> tuple[str, int] | None:
    """'Professor (radio)' -> ('professor', 1); 'Voss' -> ('professor', 2); 'Daniel (to Sophia)' -> ('daniel', 1)."""
    key = label.split("(")[0].strip().lower()
    if key.startswith("the "):
        key = key[4:]
    return _SPEAKERS.get(key) or _SPEAKERS.get(key.split(" ")[0] if not key.startswith("dr.") else key)


def reveals_in_scene(scene: Any) -> dict[str, int]:
    """Who a scene introduces, with the reveal stage (the highest per character)."""
    out: dict[str, int] = {}
    for line in getattr(scene, "lines", ()):
        hit = speaker_id(getattr(line, "who", "") or "")
        if hit is not None:
            out[hit[0]] = max(out.get(hit[0], 0), hit[1])
    return out


def story_scenes_in_order(campaign: Any) -> list[tuple[str, Any]]:
    """(where, scene) for the whole story in play order: opening, each mission's intro, each level's intro and outro,
    each mission's outro. `where` is the level code the scene belongs to, or 'opening' / 'M<n>'."""
    out = [("opening", s) for s in campaign.opening_scenes]
    for m in campaign.missions:
        out += [(f"M{m.number}", s) for s in m.intro_scenes]
        for lv in m.levels:
            out += [(lv.code, s) for s in lv.intro_scenes]
            out += [(lv.code + "+", s) for s in lv.outro_scenes]
        out += [(f"M{m.number}+", s) for s in getattr(m, "outro_scenes", ())]
    return out


def reveals_from_progress(campaign: Any, finished_levels: set[str]) -> dict[str, int]:
    """Characters a player already met before this feature existed: everything up to the end of the last FINISHED level
    (its outro included) counts as seen. Used so old profiles and saves fill the collection correctly."""
    if not finished_levels:
        return {}
    order = [lv.code for m in campaign.missions for lv in m.levels]
    last = max(order.index(c) for c in finished_levels if c in order)
    stop_after = order[last]
    out: dict[str, int] = {}
    reached = False
    for where, scene in story_scenes_in_order(campaign):
        for cid, stage in reveals_in_scene(scene).items():
            out[cid] = max(out.get(cid, 0), stage)
        if where == stop_after + "+":
            reached = True
        elif reached:
            break
    return out


@dataclass(frozen=True)
class Entry:
    """One card of the collection as the player may see it now."""

    cid: str
    stage: int  # 0 locked, 1 met, 2 fully revealed (only the Professor and Dr. Rourke have a stage 2)
    name: str
    role: str
    bio: str
    portrait: str | None  # portrait id (assets/ui/portraits/<id>.png) or None
    model: str | None  # 3D model asset id, or None
    first_seen: str  # where the player met them (scene title), "" while locked
    kind: str = ""  # PLAYABLE LEAD / TEAM MEMBER / RADIO CONTACT / FROM THE MEMORIES ("" while locked)
    skills: tuple[tuple[str, int], ...] = ()  # (skill, 0-10) from characters.json; () when the data has none

    @property
    def locked(self) -> bool:
        return self.stage == 0


KIND = {"emma": "PLAYABLE LEAD", "ryan": "PLAYABLE LEAD", "sophia": "TEAM MEMBER", "daniel": "TEAM MEMBER"}
SKILL_ORDER = ("logic", "technology", "analysis", "observation")


def _skills(char: Any) -> tuple[tuple[str, int], ...]:
    data = getattr(char, "skills", None) or {}
    if hasattr(data, "items"):
        values = dict(data.items())
    else:  # a skill record with attributes
        values = {k: getattr(data, k, None) for k in SKILL_ORDER}
    return tuple((k, int(values[k])) for k in SKILL_ORDER if isinstance(values.get(k), (int, float)))


def story_facts(campaign: Any, cid: str, codes: set[str]) -> dict:
    """What the player has really seen of a character: scenes and lines in the levels reached so far (`codes`, plus
    the opening and the intros/outros of missions whose levels were reached). {'scenes', 'lines', 'levels'}."""
    order = [lv.code for m in campaign.missions for lv in m.levels]
    reached_missions = {code.split(".")[0] for code in codes}
    scenes = lines = 0
    levels: list[str] = []
    for where, scene in story_scenes_in_order(campaign):
        base = where.rstrip("+")
        if where == "opening":
            seen = bool(codes)
        elif base.startswith("M"):
            seen = base[1:] in reached_missions
        else:
            seen = base in codes
        if not seen:
            continue
        said = sum(1 for line in getattr(scene, "lines", ()) if (speaker_id(getattr(line, "who", "") or "") or ("",))[0] == cid)
        if said:
            scenes += 1
            lines += said
            if base in order and base not in levels:
                levels.append(base)
    levels.sort(key=order.index)
    return {"scenes": scenes, "lines": lines, "levels": levels}


def first_scene_titles(campaign: Any) -> dict[str, tuple[str, str]]:
    """cid -> (scene title, scene subtitle) of the first scene each character speaks in."""
    out: dict[str, tuple[str, str]] = {}
    for _where, scene in story_scenes_in_order(campaign):
        for cid in reveals_in_scene(scene):
            out.setdefault(cid, (scene.title, getattr(scene, "subtitle", "") or ""))
    return out


def entries(campaign: Any, revealed: dict[str, int]) -> list[Entry]:
    """The whole collection in story order, each entry shown only as far as it has been revealed."""
    data = {c.id: c for c in campaign.characters.values()} if hasattr(campaign, "characters") and \
        isinstance(campaign.characters, dict) else {}
    firsts = first_scene_titles(campaign)
    out: list[Entry] = []
    for cid in ORDER:
        stage = revealed.get(cid, 0)
        where = firsts.get(cid, ("", ""))
        seen = f"{where[0]}" + (f" ({where[1]})" if where[1] else "") if stage else ""
        if stage == 0:
            out.append(Entry(cid, 0, "???", "Not met yet", "", None, None, ""))
            continue
        if cid == "professor":
            char = _character(campaign, "voss")
            if stage >= 2:
                out.append(Entry(cid, 2, "Professor Voss", "The Professor - revealed",
                                 (char.bio if char else "") + " At the end of Level 3.3 he arrives in person: Voss.",
                                 "professor", MODELS["professor"], seen, "REVEALED", _skills(char)))
            else:
                out.append(Entry(cid, 1, char.name if char else "The Professor", "Voice on the radio",
                                 char.bio if char else "", None, None, seen, "RADIO CONTACT", _skills(char)))
            continue
        if cid == "rourke":
            if stage >= 2:
                out.append(Entry(cid, 2, "Dr. Nadia Rourke", "Biochemist, Erebos Institute (her own words, Log 311)",
                                 "", PORTRAITS["rourke"], None, seen, "FROM THE LOGS"))
            else:
                out.append(Entry(cid, 1, "Rourke", "Met in a memory", "", PORTRAITS["rourke"], None, seen,
                                 "FROM THE MEMORIES"))
            continue
        char = _character(campaign, cid)
        if char is not None:
            out.append(Entry(cid, stage, char.name, char.role, char.bio, PORTRAITS.get(cid), MODELS.get(cid), seen,
                             KIND.get(cid, "CHARACTER"), _skills(char)))
        else:  # a character of the memories: only what the story itself says (name, and where they appear)
            name = {"noah": "Noah", "leah": "Leah", "ines": "Ines", "hale": "Hale"}.get(cid, cid.title())
            out.append(Entry(cid, stage, name, "Appears in a memory" if where[1] else "Appears in the story", "",
                             PORTRAITS.get(cid), None, seen, "FROM THE MEMORIES"))
    return out


def _character(campaign: Any, cid: str) -> Any:
    try:
        return campaign.character(cid)
    except (KeyError, ValueError, AttributeError):
        return None
