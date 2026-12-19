"""One safe way to write a JSON file, shared by the profile and the campaign save (19 Dec 2026: was written twice)."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def write_json_atomic(path: Path, payload: object) -> None:
    """Write `payload` to `path` through a temporary file, then replace the old file in one step, so a crash can never
    leave a half-written file. Raises OSError if the folder or the file cannot be written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
    os.replace(temp_name, path)
