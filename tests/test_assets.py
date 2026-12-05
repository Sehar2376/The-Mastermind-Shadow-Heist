"""Graphics phase G0: the asset manifest and the placeholder-safe model loader (ui/assets.py).

These run without Panda3D (a fake loader stands in). The last test checks the real 3D window offscreen and is
skipped when Panda3D is not installed.
"""

import json
from pathlib import Path

import pytest

from ui import assets

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets" / "manifest.json"
REQUIRED = {"id", "category", "role", "source_file", "file", "status", "licence", "in_project"}


class FakeNode:
    def __init__(self, path):
        self.path = path

    def isEmpty(self):
        return False


class FakeLoader:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def loadModel(self, path):
        path = str(path)  # the window passes a panda3d Filename
        self.calls.append(path)
        if self.fail and path.endswith(".glb"):
            raise OSError("no glTF loader")
        return FakeNode(path)


@pytest.fixture(scope="module")
def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_is_ascii_json_with_required_fields(manifest):
    MANIFEST.read_bytes().decode("ascii")
    assert manifest["assets"], "approved assets are listed"
    for entry in manifest["assets"]:
        assert REQUIRED <= set(entry), entry.get("id")
        assert entry["status"] in {"ready", "prep"}
        assert entry["licence"].strip()


def test_manifest_ids_are_unique(manifest):
    ids = [e["id"] for e in manifest["assets"]] + [p["id"] for p in manifest["pending"]]
    assert len(ids) == len(set(ids))


def test_no_asset_is_labelled_cc0_without_proof(manifest):
    for entry in manifest["assets"]:
        assert "CC0" not in entry["licence"].replace("Never mark as CC0", ""), entry["id"]


def test_decisions_of_28_nov_are_kept(manifest):
    approved = {e["id"]: e for e in manifest["assets"]}
    pending = {p["id"]: p for p in manifest["pending"]}
    assert approved["emma"]["source_file"] == "emma__ready_player_me_female_character.glb"
    assert approved["emma"]["slot"] == "player"
    assert "noah" not in approved and pending["noah"]["status"] == "none"
    # 28 Nov 2026 23:03: the user approved Sophia = Ada Wong (final)
    assert approved["sophia"]["source_file"] == "sophia__ada_wong_rigged.glb" and "sophia" not in pending
    names = " ".join(e["source_file"] for e in manifest["assets"]).lower()
    assert "cartoon_asian" not in names and "shen_mei" not in names and "makima" not in names
    assert "noah" not in approved["anna"]["role"].lower().replace("never noah", "")
    assert pending["scp_106_monster"]["status"] == "decide"


def test_every_file_marked_in_project_exists(manifest):
    for entry in manifest["assets"]:
        if entry["in_project"] is True:  # "baked" = an animation clip stored inside a model file
            assert (ROOT / "assets" / entry["file"]).is_file(), entry["id"]


def test_missing_file_falls_back_to_placeholder(manifest, tmp_path):
    loader = FakeLoader()
    fake = {"assets": [{"id": "emma", "slot": "player", "file": "models/emma.glb", "in_project": True}]}
    node, used = assets.load_model(loader, "player", "models/smiley", fake, root=tmp_path)
    assert not used and node.path == "models/smiley" and loader.calls == ["models/smiley"]


def test_pending_or_unknown_ids_are_never_loaded(manifest):
    for asset_id in ("noah", "scp_106_monster", "no_such_asset"):
        loader = FakeLoader()
        node, used = assets.load_model(loader, asset_id, "models/box", manifest)
        assert not used and loader.calls == ["models/box"]


def test_present_file_is_used_and_a_broken_one_falls_back(tmp_path):
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "emma.glb").write_bytes(b"glTF")
    fake = {"assets": [{"id": "emma", "slot": "player", "file": "models/emma.glb", "in_project": True}]}
    node, used = assets.load_model(FakeLoader(), "player", "models/smiley", fake, root=tmp_path)
    assert used and node.path.endswith("models/emma.glb")
    node, used = assets.load_model(FakeLoader(fail=True), "player", "models/smiley", fake, root=tmp_path)
    assert not used and node.path == "models/smiley"


def test_broken_or_missing_manifest_never_raises(tmp_path):
    bad = tmp_path / "manifest.json"
    bad.write_text("{not json", encoding="utf-8")
    assert assets.load_manifest(bad) == {}
    assert assets.load_manifest(tmp_path / "absent.json") == {}
    node, used = assets.load_model(FakeLoader(), "player", "models/smiley", {})
    assert not used


def test_only_the_panda_window_imports_the_asset_module():
    users = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.py")
             if "tests" not in p.parts and p.name != "assets.py"
             and ("ui.assets" in p.read_text(encoding="utf-8") or "from ui import assets" in p.read_text(encoding="utf-8"))]
    assert users == ["ui/panda_app.py"]


def test_panda_window_uses_the_approved_emma_model():
    pytest.importorskip("panda3d")
    import settings
    from core.bootstrap import new_state_manager
    from core.extra_states import begin_field_level
    from core.field_states import FieldState
    from core.states import DataPaths
    from core.story_states import CutsceneState
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app

    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True)
    app = make_app(manager, headless=True, size=(320, 200))
    try:
        begin_field_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "1.1")
        manager.apply_pending()
        while not isinstance(manager.current, FieldState):
            assert isinstance(manager.current, CutsceneState)
            app.submit("")
            manager.apply_pending()
        app.refresh()
        player = app.field_nodes["player"]
        assert "smiley" not in player.getName() and app.player_is_model
    finally:
        app.destroy()
