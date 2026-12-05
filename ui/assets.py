"""Optional 3D artwork for the Panda3D window (graphics phase G0: setup only).

`assets/manifest.json` lists the approved models: where each file will live inside `assets/`, its role, its licence and
whether it still needs work. Right now no model file is inside the project (every entry has "in_project": false), so
`load_model` always hands back the built-in placeholder the window used before (for example Panda3D's models/smiley).

Rules this module keeps:
  * It never raises. A missing manifest, a broken manifest, a missing file or a file Panda3D cannot read all fall back
    to the placeholder and are logged once.
  * It never imports Panda3D itself. The caller passes in its loader, so the text game and the tests that run without
    Panda3D can import this file safely. Only ui/panda_app.py uses it.
  * Only entries under "assets" can be loaded. Entries under "pending" (undecided, or no model, such as Noah) never are.

.glb files need the optional package panda3d-gltf (requirements-3d.txt). Without it a .glb fails to load and the
placeholder is used instead.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.logging_config import get_logger

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"
MANIFEST_FILE = ASSETS_DIR / "manifest.json"

_log = get_logger("assets")
_warned: set[str] = set()
_cache: dict[Path, dict[str, Any]] = {}


LOAD_PROBLEMS: list[str] = []  # models that fell back to a placeholder this session (shown to the player once)


def _warn_once(key: str, message: str) -> None:
    if key not in _warned:
        _warned.add(key)
        _log.info(message)
        if not key.startswith("missing:"):
            LOAD_PROBLEMS.append(message)


def load_manifest(path: Path | str = MANIFEST_FILE) -> dict[str, Any]:
    """The manifest as a dict, or {} if it is missing or unreadable (never raises)."""
    path = Path(path)
    if path in _cache:
        return _cache[path]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("assets", []), list):
            raise ValueError("manifest must be an object with an 'assets' list")
    except (OSError, ValueError) as exc:
        _warn_once(f"manifest:{path}", f"asset manifest not used ({exc}); placeholders only")
        data = {}
    _cache[path] = data
    return data


def find_entry(asset_id: str, manifest: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The approved entry whose id or slot is `asset_id` (for example "emma" or "player"), or None."""
    manifest = load_manifest() if manifest is None else manifest
    for entry in manifest.get("assets", []):
        if isinstance(entry, dict) and asset_id in (entry.get("id"), entry.get("slot")):
            return entry
    return None


def asset_file(asset_id: str, manifest: dict[str, Any] | None = None, root: Path = ASSETS_DIR) -> Path | None:
    """The model file for `asset_id` if the entry is approved, marked in_project and the file really exists."""
    entry = find_entry(asset_id, manifest)
    if entry is None or not entry.get("in_project") or not entry.get("file"):
        return None
    path = root / entry["file"]
    return path if path.is_file() else None


def load_model(loader: Any, asset_id: str, fallback: str, manifest: dict[str, Any] | None = None,
               root: Path = ASSETS_DIR) -> tuple[Any, bool]:
    """Load the approved model for `asset_id`, or the placeholder `fallback`.

    Returns (node, used_asset). used_asset is False whenever the placeholder was loaded, so the caller can keep
    styling the placeholder exactly as before.
    """
    path = asset_file(asset_id, manifest, root)
    if path is not None:
        try:
            try:  # Panda3D wants its own path form (C:\\x on Windows becomes /c/x)
                from panda3d.core import Filename
                target: Any = Filename.fromOsSpecific(str(path))
            except ImportError:
                target = path.as_posix()
            node = loader.loadModel(target)
            if node is not None and not getattr(node, "isEmpty", lambda: False)():
                return node, True
            _warn_once(f"empty:{asset_id}", f"asset '{asset_id}' loaded empty; using placeholder")
        except Exception as exc:  # any loader failure (no panda3d-gltf, bad file) must not stop the game
            _warn_once(f"fail:{asset_id}", f"asset '{asset_id}' could not be loaded ({exc}); using placeholder")
    else:
        _warn_once(f"missing:{asset_id}", f"asset '{asset_id}' not in the project yet; using placeholder {fallback}")
    return loader.loadModel(fallback), False
