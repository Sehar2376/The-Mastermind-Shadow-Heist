"""Checks that Panda3D works on THIS computer (run it before Phase 4B).

    python scripts/check_panda3d.py             # import check only
    python scripts/check_panda3d.py --window    # also opens a small window for 2 seconds

If the import fails on your newest Python, create a virtual environment with
Python 3.13 or 3.12 instead and install Panda3D there:
    pip install -r requirements-3d.txt
"""

from __future__ import annotations

import sys


def main() -> int:
    print(f"Python {sys.version.split()[0]}")
    try:
        from panda3d.core import PandaSystem, loadPrcFileData
    except ImportError as exc:
        print(f"FAIL: Panda3D could not be imported ({exc}).")
        print("      Install it with: pip install -r requirements-3d.txt")
        return 1
    print(f"OK: Panda3D {PandaSystem.get_version_string()} imported.")
    try:
        import gltf  # noqa: F401  (the panda3d-gltf package)
        from importlib.metadata import version
        print(f"OK: panda3d-gltf {version('panda3d-gltf')} installed (.glb models can load).")
    except Exception:
        print("NOTE: panda3d-gltf is not installed. The game still runs; approved .glb models would use placeholders.")
        print("      Install it with: pip install -r requirements-3d.txt")

    if "--window" not in sys.argv:
        print("Run again with --window to also test opening a window.")
        return 0

    loadPrcFileData("", "win-size 480 270\nwindow-title Panda3D check")
    from direct.showbase.ShowBase import ShowBase

    app = ShowBase()
    app.taskMgr.doMethodLater(2.0, lambda task: sys.exit(0), "close")  # close after 2 seconds
    print("OK: a window should be open now. It closes by itself.")
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
