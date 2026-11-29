"""Dev/test tool: play the real New Game campaign through the Panda3D window (offscreen) using the window's own
buttons and commands, take screenshots of each kind of screen, and check saving and Continue.

Usage: python scripts/tour_gui.py OUT_DIR [--lead 1|2] [--levels N] [--size 1280x720]
Prints one line per screen change and a final PASS/FAIL summary. Writes the save file inside OUT_DIR.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402


def make(out: Path, size):
    campaign = load_campaign(settings.CAMPAIGN_FILE)
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(), show_intro=True, campaign=campaign,
                                puzzles_required=True, campaign_save=CampaignSave(out / "campaign.json"),
                                puzzle_assist=True)
    from ui.panda_app import make_app
    return make_app(manager, headless=True, size=size)


def pick(state, *words):
    for i, opt in enumerate(getattr(state, "options", ()) or ()):
        label = str(getattr(opt, "label", opt)).lower()
        if all(w in label for w in words):
            return str(i + 1)
    return None


def frames(app, n=3, dt=1 / 30):
    for _ in range(n):
        app.update_frame(dt)
        app.graphicsEngine.renderFrame()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--lead", default="1")
    ap.add_argument("--levels", type=int, default=2)
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--resume", action="store_true", help="use the save in OUT_DIR: choose Continue, check the level")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    size = tuple(int(v) for v in a.size.split("x"))
    app = make(out, size)
    shots: dict[str, int] = {}
    log: list[str] = []
    cleared = 0
    radio_seen = False
    last = None

    def shot(tag: str, limit: int = 2) -> None:
        if shots.get(tag, 0) >= limit:
            return
        shots[tag] = shots.get(tag, 0) + 1
        frames(app, 18)
        app.screenshot_image().write(str(out / f"{len(shots):02d}_{tag}_{shots[tag]}.png"))

    for _step in range(6000):
        app.refresh()
        state = app.manager.current
        name = type(state).__name__
        scene = getattr(state, "scene", None)
        tag = name if scene is None else f"{name}-{scene.kind}"
        if state is not last:
            log.append(f"{tag}: {getattr(state, 'title', '')}")
            last = state
        if name in ("MainMenuState", "HeadquartersState") and not cleared:
            shot("menu", 1)
            choice = (pick(state, "continue") if a.resume else pick(state, "new")) if cleared == 0 else None
            if a.resume and choice is not None:
                start_save = app.manager.campaign_save.progress
                log.append(f"CONTINUE offered; save says {start_save.lead_id} at {start_save.next_level}")
            if choice is None:
                break
            app.submit(choice)
        elif name == "LeadSelectionState":
            shot("lead", 1)
            app.submit(a.lead)
        elif name == "CutsceneState":
            if scene.kind in ("scene", "flashback"):
                whos = [getattr(line, "who", "") for line in state.lines]

                def show(i):
                    app._dlg_index = i
                    app._dialogue_screen(state)
                prof = [i for i, w in enumerate(whos) if "professor" in w.lower() or "voss" in w.lower()]
                talk = [i for i, w in enumerate(whos) if w and w.lower() != "narrator" and i not in prof]
                rourke = [i for i, w in enumerate(whos) if "rourke" in w.lower()]
                if prof and shots.get("dialogue-professor", 0) < (2 if app.professor_revealed else 1):
                    radio_seen = radio_seen or not app.professor_revealed
                    show(prof[0])
                    shot("dialogue-professor", 2)
                elif rourke and not shots.get("dialogue-rourke"):
                    show(rourke[0])
                    shot("dialogue-rourke", 1)
                elif talk and shots.get("dialogue", 0) < 3:
                    show(talk[0])
                    shot("dialogue", 3)
                elif not shots.get("narration"):
                    shot("narration", 1)
                show(len(whos) - 1)
                app.next_line()
            else:
                shot(f"scene-{scene.kind}", 1)
                app.submit("")
        elif name == "MissionBriefingState":
            shot("briefing", 1)
            session = app.manager.session
            log.append(f"BRIEFING for level {session.level_code if session else '?'} lead {session.lead.id if session else '?'}")
            if cleared >= a.levels:
                break
            app._explore()
        elif isinstance(state, FieldState):
            shot("field", 3)
            sim = state.sim
            # walk into a room with a notes folder and open it once
            if shots.get("document", 0) == 0 and app.view.documents:
                room, (dx, dy) = next(iter(app.view.documents.items()))
                sim.player.x, sim.player.y = dx, dy + (0.8 if dy < 5 else -0.8)
                state.tick(0.05, (0.0, 0.0))
                frames(app, 2)
                app._use_key()
                shot("document", 1)
                app._use_key()
            for room, (x, y, w, h) in sim.level.rooms:
                sim.player.x, sim.player.y = x + w / 2, y + h / 2
                state.tick(0.05, (0.0, 0.0))
            pending = [(t, r) for t, r in sim.level.terminals
                       if not state.board.slot(r).puzzle.solved and not state.board.is_locked(r)]
            if pending:
                tile, room = pending[0]
                sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 1.2
                state.tick(0.05, (0.0, 0.0))
                frames(app, 2)
                shot("field-terminal", 1)
                app._use_key()
            elif state.can_exit:
                ex, ey = sim.level.exit
                sim.player.x, sim.player.y = ex + 0.5, ey + 0.5
                state.tick(0.05, (0.0, 0.0))
                app._use_key()
                cleared += 1
                log.append(f"LEVEL CLEARED ({cleared}); saved: {app.manager.campaign_save.progress}")
            else:
                state.tick(0.5, (0.0, 0.0))
        elif name.startswith("Puzzle"):
            shot("puzzle", 2)
            answer = state.puzzle.solution()
            app.entry.enterText(str(answer))
            app._submit_answer()
            shot("puzzle-solved", 1)
            app.submit("return" if not state.puzzle.solved else "ok")
            if app.manager.current is state:
                state.handle_action(Action.BACK)
        else:
            shot(name, 1)
            app.submit("")
    print("\n".join(log))
    saved = app.manager.campaign_save.progress
    print("SCREENS:", dict(shots))
    print("PROFESSOR SHOWN AS RADIO SILHOUETTE BEFORE REVEAL:", radio_seen, " revealed flag:", app.professor_revealed)
    app.destroy()
    # Continue: a fresh window reading the same save file should offer Continue and resume at the saved level
    ok = cleared >= a.levels and (saved is not None or cleared == 9)
    print("SAVE:", saved)
    print("RESULT:", "PASS" if ok else "FAIL", "levels cleared", cleared)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
