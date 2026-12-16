"""Delivery B: the shader pipeline (real-time lighting, shadows and fog) with a safe fallback.

With a GPU (or any OpenGL that runs GLSL) the scene is drawn by panda3d-simplepbr: per-pixel PBR lighting of the glTF
materials, shadow maps from the player's flashlight, exponential fog and filmic tone mapping. Without GLSL (the software
renderer the tests use, very old drivers) or without the package, the game keeps Panda's fixed-function lighting:
everything still works, it only looks simpler.

Switch it off with the environment variable MASTERMIND_SHADERS=0 (troubleshooting).
"""

from __future__ import annotations

import os
from typing import Any

from panda3d.core import NodePath

MAX_LIGHTS = 8
MSAA_SAMPLES = 4      # 16 Dec 2026: anti-aliasing in the shader pipeline (MASTERMIND_MSAA=0 turns it off)
NORMAL_MAPS = False   # 16 Dec 2026: surface detail from normal maps (MASTERMIND_NORMAL_MAPS=1 to try; see CHANGES.md)


class Pipeline:
    """Holds the shader pipeline (or None) and the helpers the views use."""

    def __init__(self, base: Any) -> None:
        self.base = base
        self.pbr: Any = None
        self.msaa = 0
        self.reason = ""
        self.active = False
        if os.environ.get("MASTERMIND_SHADERS", "1") == "0":
            self.reason = "switched off (MASTERMIND_SHADERS=0)"
            return
        gsg = base.win.getGsg() if base.win is not None else None
        if gsg is None or not gsg.getSupportsBasicShaders() or not gsg.getSupportsGlsl():
            self.reason = "this renderer has no GLSL shaders (fixed-function lighting used)"
            return
        try:
            import simplepbr
        except ImportError:
            self.reason = "panda3d-simplepbr is not installed (pip install -r requirements-3d.txt)"
            return
        # 16 Dec 2026: 4x anti-aliasing (MSAA) in the pipeline's own buffer: before, msaa_samples=0 left every edge
        # jagged with shaders on (the window's multisample setting does not reach that buffer). If the driver cannot
        # make a multisampled buffer, the pipeline starts again without it; only then fixed-function is used.
        samples = int(os.environ.get("MASTERMIND_MSAA", str(MSAA_SAMPLES)))
        normal_maps = os.environ.get("MASTERMIND_NORMAL_MAPS", "1" if NORMAL_MAPS else "0") == "1"
        for msaa in dict.fromkeys((samples, 0)):
            try:
                self.pbr = simplepbr.init(render_node=base.render, window=base.win, camera_node=base.cam,
                                          max_lights=MAX_LIGHTS, enable_shadows=True, enable_fog=True,
                                          use_normal_maps=normal_maps, use_emission_maps=True, exposure=0.0,
                                          msaa_samples=msaa, shadow_bias=0.02)
                self.msaa = msaa
                break
            except Exception as exc:  # noqa: BLE001 - any driver problem: fall back, never crash the game
                self.reason = f"shader pipeline could not start ({exc.__class__.__name__}); fixed-function used"
                self.pbr = None
        if self.pbr is None:
            return
        self.active = True
        from ui import field_view  # final update: keep colour textures sRGB under the shader pipeline
        field_view.SHADED_PIPELINE = True
        from ui import architecture  # 13 Dec 2026: lit architecture colours as linear light (no pale walls)
        architecture.LINEAR_COLOURS = True
        self.reason = (f"simplepbr: per-pixel lighting, shadows, fog, tone mapping, {self.msaa}x anti-aliasing"
                       + (", normal maps" if normal_maps else ""))
        self.update()

    def update(self) -> None:
        """Run the pipeline's per-frame step now (it also runs as a task; frames drawn by hand need it too)."""
        if self.pbr is None:
            return
        try:
            self.pbr._update(_Task)
        except Exception:  # noqa: BLE001 - a private helper of the package: never let it stop a frame
            self.base.render.setShaderInput("camera_world_position", self.base.camera.getPos(self.base.render))

    @staticmethod
    def unlit(node: NodePath) -> NodePath:
        """Glowing things (light panels, glows, billboards): no lighting and no PBR shader, drawn as they are."""
        node.setLightOff(1)
        node.setShaderOff(1)
        return node


class _Task:
    DS_cont = 1
