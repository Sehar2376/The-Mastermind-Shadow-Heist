"""Keeps the 3D window open when something goes wrong, and records what happened.

* run_safely(app): the game loop. A Python error in a frame, a button or a key no longer closes the window: the error is
  written to save/last_error.txt (and the log), the player gets a message and is brought back to the main menu.
* Graphics safe mode: if the previous 3D session ended without closing normally (a driver crash closes the window
  without any Python error), the next start switches off the shader pipeline by itself and says so. The player can also
  choose it: Settings -> GRAPHICS, RUN_GAME_3D_SAFE.bat, or the environment variable MASTERMIND_SHADERS=0.
"""

from __future__ import annotations

import json
import os
import time
import traceback
from pathlib import Path
from typing import Any

import settings

SAVE_DIR = settings.PROFILE_FILE.parent
ERROR_FILE = SAVE_DIR / "last_error.txt"
RUNNING_FLAG = SAVE_DIR / "3d_session_running.flag"
GRAPHICS_FILE = SAVE_DIR / "graphics.json"


def _write(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass


def graphics_mode_at_start(headless: bool) -> tuple[bool, str]:
    """Decide before the window opens whether the shader pipeline may run. Returns (shaders_allowed, note)."""
    if headless:
        return True, ""
    note = ""
    allowed = True
    try:
        prefs = json.loads(GRAPHICS_FILE.read_text(encoding="utf-8"))
        if prefs.get("safe_mode"):
            allowed, note = False, "Graphics: SAFE MODE (chosen in Settings)."
    except (OSError, ValueError, AttributeError):
        pass
    if RUNNING_FLAG.exists():
        allowed = False
        note = ("Graphics: SAFE MODE - the last 3D session closed unexpectedly, so shadows and fog are off. "
                "Settings -> GRAPHICS switches them on again.")
    if not allowed:
        os.environ["MASTERMIND_SHADERS"] = "0"
    _write(RUNNING_FLAG, time.strftime("%Y-%m-%d %H:%M:%S"))
    return allowed, note


def session_closed_cleanly() -> None:
    try:
        RUNNING_FLAG.unlink()
    except OSError:
        pass


def _prefs() -> dict:
    try:
        data = json.loads(GRAPHICS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_pref(key: str, default: Any) -> Any:
    value = _prefs().get(key, default)
    return default if value is None else value


def save_pref(key: str, value: Any) -> None:
    data = _prefs()
    data[key] = value
    _write(GRAPHICS_FILE, json.dumps(data))


def set_safe_mode(on: bool) -> None:
    save_pref("safe_mode", bool(on))


def safe_mode_saved() -> bool:
    try:
        return bool(json.loads(GRAPHICS_FILE.read_text(encoding="utf-8")).get("safe_mode"))
    except (OSError, ValueError, AttributeError):
        return False


def record_error(where: str) -> str:
    """Write the current exception to save/last_error.txt (and the log). Returns the text."""
    text = f"Mastermind: Shadow Heist - error report ({time.strftime('%Y-%m-%d %H:%M:%S')}, {where})\n\n" \
           + traceback.format_exc()
    _write(ERROR_FILE, text)
    try:
        from core.logging_config import get_logger
        get_logger("crash_guard").error("%s", text)
    except Exception:  # noqa: BLE001
        pass
    return text


def run_safely(app: Any, steps: int | None = None) -> None:
    """The window's main loop with recovery. Several errors in a few seconds: stop cleanly (no endless loop).
    `steps`: run only that many frames (tests)."""
    recent: list[float] = []
    try:
        while steps is None or steps > 0:
            if steps is not None:
                steps -= 1
            try:
                app.taskMgr.step()
            except (SystemExit, KeyboardInterrupt):
                raise
            except Exception:  # noqa: BLE001 - recover instead of closing the window
                record_error("game loop")
                now = time.monotonic()
                recent = [t for t in recent if now - t < 8.0] + [now]
                if len(recent) >= 5:
                    raise
                recover(app)
    finally:
        session_closed_cleanly()


def recover(app: Any) -> None:
    """After an error: close whatever was open, go back to the main menu and tell the player."""
    try:
        if getattr(app, "cinematic", None) is not None:
            app.cinematic = None
        app.close_popup()
    except Exception:  # noqa: BLE001
        pass
    try:
        from core.states import HeadquartersState
        manager = app.manager
        manager.session = None
        manager.switch(HeadquartersState(manager, manager.paths))
        manager.apply_pending()
        app._screen_key = None
        app._mode = ""
        app.refresh()
        app.popup("SOMETHING WENT WRONG", [
            "The game hit an error and went back to the main menu.",
            "Your saved game is safe.",
            f"Details were saved to: {ERROR_FILE}",
            "SHOW DETAILS shows them here (take a screenshot for the developers).",
        ], [("SHOW DETAILS", lambda: show_details(app)), ("OK", app.close_popup)])
    except Exception:  # noqa: BLE001
        record_error("recovery")


def error_summary(max_lines: int = 9) -> list[str]:
    """The most useful lines of the last error: the error itself and the game's own code lines that led to it."""
    try:
        text = ERROR_FILE.read_text(encoding="utf-8")
    except OSError:
        return ["(no details were saved)"]
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    error = lines[-1] if lines else "(empty)"
    frames = []
    for k, ln in enumerate(lines):
        if ln.strip().startswith("File ") and ("Mastermind" in ln or "\\ui\\" in ln or "/ui/" in ln or "\\core\\" in ln
                                               or "/core/" in ln or "\\world\\" in ln or "/world/" in ln):
            where = ln.strip().replace("File ", "")
            parts = where.replace("\\", "/").split("/")
            short = "/".join(parts[-2:]) if len(parts) > 1 else where
            code = lines[k + 1].strip() if k + 1 < len(lines) else ""
            frames.append(f"{short[:70]}   {code[:60]}")
    out = [f"ERROR: {error[:110]}"] + frames[-(max_lines - 1):]
    return out


def show_details(app: Any) -> None:
    app.close_popup()
    app.popup("ERROR DETAILS", error_summary(), [("OK", app.close_popup)])
