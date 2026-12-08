"""Story protection (8 Dec 2026): every story, level, puzzle and character file must stay exactly as in the original
Story V4 game (Mastermind_Shadow_Heist_Story_V4_Final.zip). A failure here means the story text was changed.
"""
import hashlib
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data"
V4_SHA256 = {
    "characters.json": "bf2b7db19bfd86935d108eb5f6669a455f7c28087b10a44848fd1548ff0bb349",
    "missions/mission1.json": "b7f1af589f22f95e3cec0ec1ac7109bb6ef330cf832c5002c5c3d8e44cf749b0",
    "missions/mission2.json": "4fb1f5c6c3e00625245d8d27ef71a8b9a59abe8babb875a985ee39ac7386eba2",
    "missions/mission3.json": "01a78c792dbb8147781baa92360d6666501b7982d7629f26241f88475f6bb0b3",
    "story/briefings.json": "8553f31e23acad4cf681c8193f24c01f123a29cee6fcb8eb9cec1ccec1a8b235",
    "story/campaign.json": "8be4e3a1ab6981a523a4072fdb2706fc4883cd8043c94cd29db96fc12341e128",
    "story/characters.json": "03f5f9adfb1f9817cc96273268e7451fcbf6d57de475651a3dba71c9a36f74e6",
    "story/clue_ledger.json": "ddd8ea1b359ef381b9e833796fe527637820a11113205162b762f7e4d455ddb4",
    "story/level_1_1.json": "85b5abd096437b61fd1c314657c6651b2aaa8a87d45f7c4b4c565cb0e8dd2dd0",
    "story/level_1_2.json": "1384f1bde06c83ad055d9547aea678c3848e0d1893b1a1e4d1202e57bf5d68ed",
    "story/level_1_3.json": "09555cd4e8aa7417bfa70ad107aabf30a82b660f937079efe038e93bc0b843cd",
    "story/level_2_1.json": "e9bbe391a2019332b8aa215c5a7cce0aee5520e7e46e45fef364f35bbe5e56f9",
    "story/level_2_2.json": "10a94d4484bee315ad4dbd49772e7a0aa1855d4bbbecedaccd1e19ad8e5b2d3f",
    "story/level_2_3.json": "8cb0169db1c16efc19e923abd8d8f3d2f08a5f18d9ab43545d01a77ab338a4bb",
    "story/level_3_1.json": "a7dc99944fc482135665de4b07c14f4a8f175747ec8fa51620d378a48e8952d5",
    "story/level_3_2.json": "edc668963ddc7ca4cc1381f164d19ed187e557deab2795158d1a6e12dec00264",
    "story/level_3_3.json": "96648d049ad0428108a8f5aa9ade0f5d931d2655449d1bcaa01bd73c6db5c2a1",
    "story/puzzles.json": "2581f785ce57b922495b6a876493bd8fdc4c98a4c49eb3475257ddcd20624456",
    "story/syndrome.json": "c93f4cffca6ada89f65b8187a16e735db6ae6ffa6f4fc681d3a819b8cd3e45ae",
    "story/training_mission.json": "191b5f47a33b226a1364105a9108f9c58402187d645a5fc27d025688cdef8eb7",
    "story/training_puzzles.json": "0ff427faebf1f975f88cff724737741133e5a21e44886c4e6c48ee79bd0cd44c",
    "tech_chart.json": "094ca487766aeefe1eb2f77a6c561b99ae7f7d430dafa6d34aab90d869205c53",
}


@pytest.mark.parametrize("name", sorted(V4_SHA256))
def test_story_file_is_exactly_the_story_v4_original(name):
    assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == V4_SHA256[name]
