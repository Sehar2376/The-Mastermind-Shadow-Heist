"""12 Dec 2026: rooms keep their colours (the earlier bug: furniture and rooms looked washed out and white).

Under the shader pipeline (simplepbr, any GPU) colour textures must stay sRGB; converting them to plain RGB is what made
rooms look white. Without shaders the software renderer needs plain RGB. Both paths are checked on real room models
(the same function the game runs on every room and furniture model: ui/field_view._srgb_fix)."""
import pytest

pytest.importorskip("panda3d")

from panda3d.core import Texture  # noqa: E402

ROOMS = ("old_abandoned_office", "lab_scene", "electrical_control_room", "hospital_operating_room")
SRGB = (Texture.F_srgb, Texture.F_srgb_alpha)


@pytest.fixture(scope="module")
def loader():
    from direct.showbase.Loader import Loader
    return Loader(None)


def _load(loader, room_id):
    from ui.assets import load_model
    node, used = load_model(loader, room_id, "models/box")
    if not used:
        pytest.skip(f"{room_id} not in this build")
    return node


@pytest.mark.parametrize("room_id", ROOMS)
def test_with_shaders_room_textures_stay_srgb(monkeypatch, loader, room_id):
    from ui import field_view
    node = _load(loader, room_id)
    before = {t.getName(): t.getFormat() for t in node.findAllTextures()}
    monkeypatch.setattr(field_view, "SHADED_PIPELINE", True)
    field_view._srgb_fix(node)
    after = {t.getName(): t.getFormat() for t in node.findAllTextures()}
    assert before, f"{room_id}: no textures (it would draw plain white)"
    assert after == before  # colour textures untouched: correct colours, not washed out


@pytest.mark.parametrize("room_id", ROOMS)
def test_without_shaders_no_room_texture_is_left_srgb(monkeypatch, loader, room_id):
    from ui import field_view
    node = _load(loader, room_id)
    monkeypatch.setattr(field_view, "SHADED_PIPELINE", False)
    field_view._srgb_fix(node)
    assert not [t.getName() for t in node.findAllTextures() if t.getFormat() in SRGB]


# ----- 13 Dec 2026: pale walls under the shader pipeline ------------------------------------------------------------------
def test_architecture_colours_are_linear_under_the_shader_pipeline(monkeypatch):
    """simplepbr reads vertex colours as linear light: the plaster colour 0.46 showed as about 0.71 (pale, almost white).
    With the shader pipeline the lit architecture stores linear colours; without it nothing changes."""
    from panda3d.core import GeomVertexReader
    from ui import architecture

    def first_colour(mesh):
        node = mesh.node()
        reader = GeomVertexReader(node.node().getGeom(0).getVertexData(), "color")
        return tuple(reader.getData4())

    plain = architecture.Mesh("t")
    plain.quad((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0, -1, 0), architecture.WALL_COL)
    assert first_colour(plain)[0] == pytest.approx(architecture.WALL_COL[0], abs=0.005)  # stored as 8-bit
    lin = architecture.Mesh("t", linear=True)
    lin.quad((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0, -1, 0), architecture.WALL_COL)
    assert first_colour(lin)[0] == pytest.approx(0.181, abs=0.005)   # sRGB 0.46 -> linear 0.18
    assert first_colour(lin)[3] == 1.0
    # the views switch it on together with the shader pipeline (one place: ui/render_pipeline.py)
    import inspect
    from ui import render_pipeline
    src = inspect.getsource(render_pipeline.Pipeline.__init__)
    assert "architecture.LINEAR_COLOURS = True" in src and "field_view.SHADED_PIPELINE = True" in src


def test_white_room_models_are_toned_down():
    from ui import field_view
    for model in ("lab_scene", "hospital_operating_room"):
        r, g, b, a = field_view.ROOM_TINT[model]
        assert max(r, g, b) <= 0.55 and a == 1.0
    # 16 Dec 2026: room_2 was pale because of a white veil layer (now hidden), not its textures: a light tint only
    assert field_view.VEIL_PARTS["room_2"] == ("Material2.001",) and max(field_view.ROOM_TINT["room_2"][:3]) <= 0.85
