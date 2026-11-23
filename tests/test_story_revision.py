"""The approved story revision: ordinary human scenes, a helpful Professor, one larger revelation, and Noah's mystery kept open."""

import json
import re

import pytest

import settings
from core.bootstrap import new_state_manager
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from story.ledger import resolve
from ui.text_ui import TextUI, render_state

CAMPAIGN = load_campaign()
SCENES = {scene.scene_id: (where, scene) for where, scene in CAMPAIGN.play_order() if scene.scene_id}
ORDER = [scene.scene_id for _, scene in CAMPAIGN.play_order()]


def text(scene_id):
    return " ".join(line.text for line in SCENES[scene_id][1].lines)


def everything():
    parts = [" ".join(line.text for line in s.lines) for _, s in CAMPAIGN.play_order()]
    for code in CAMPAIGN.level_codes():
        data = json.loads((settings.STORY_DIR / f"level_{code.replace('.', '_')}.json").read_text(encoding="utf-8"))
        parts += [" ".join(v) for v in data["on_arrive"].values()]
    spec = json.loads((settings.STORY_DIR / "puzzles.json").read_text(encoding="utf-8"))["levels"]
    for level in spec.values():
        parts += list(level["clues"].values())
        for p in level["puzzles"]:
            parts += p.get("story", [])
    return "\n".join(parts)


# ---- the title ------------------------------------------------------------------------------------------------------------
def test_the_game_is_mastermind_shadow_heist_and_the_storyline_is_the_last_formula():
    assert settings.TITLE == "Mastermind: Shadow Heist" == CAMPAIGN.title and settings.SUBTITLE == "THE LAST FORMULA"
    from core.states import DataPaths, WelcomeState
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    manager = new_state_manager(profile=PlayerProfile(), campaign=CAMPAIGN, puzzles_required=True)
    screen = render_state(WelcomeState(manager, paths), compact=True)
    assert "MASTERMIND: SHADOW HEIST" in screen and "THE LAST FORMULA" in screen
    assert screen.index("MASTERMIND: SHADOW HEIST") < screen.index("THE LAST FORMULA")
    assert max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH
    classic = new_state_manager(profile=PlayerProfile())
    assert "THE LAST FORMULA" not in render_state(WelcomeState(classic, paths), compact=True)


# ---- continuity fixes -----------------------------------------------------------------------------------------------------
def test_rourkes_311_days_are_counted_from_the_lockdown_and_her_cable_explains_the_messages():
    rec = text("rec_log_311")
    assert "three hundred and eleven days since the doors closed" in rec
    assert "old ventilation control room, where one cable still ran out of the mountain" in rec and "Eleven days ago" in rec
    assert "I have been here three hundred and eleven days" not in rec
    assert "ventilation" in text("fb_daniel")
    cells = resolve("arrive:3.2:cells", CAMPAIGN)
    assert "311 of them" in cells and "older, softer pencil" in cells
    spec = json.loads((settings.STORY_DIR / "puzzles.json").read_text(encoding="utf-8"))["levels"]["3.2"]
    assert next(p for p in spec["puzzles"] if p["id"] == "p32_terminals")["words"] if "words" in next(p for p in spec["puzzles"] if p["id"] == "p32_terminals") else True


def test_noahs_papers_say_lowfield_march_2044_and_nothing_about_how_he_became_ill():
    emma = text("fb_emma_recruit")
    assert "Admitted March 2044" in emma and "Transferred from Lowfield Community Hospital" in emma
    assert emma.count("not recorded") == 1 and "reason for transfer, and under onset" in emma
    story = everything()
    assert not re.search(r"Noah[^.]{0,80}(caught|contracted|infected|got sick|became ill)[^.]{0,60}Lowfield", story)
    assert not re.search(r"Lowfield[^.]{0,80}(Noah)[^.]{0,60}(caught|contracted|infected)", story)
    reaction = text("l33_after_testimony")
    assert "It doesn't say why. It doesn't say when it started." in reaction and "doesn't have to mean anything" in reaction
    final = text("l33_final_vault") + " " + text("l33_the_tablet")
    assert "Whether he reached that window by my hand or by the wind, I cannot tell you" in final      # still a mystery
    assert "I never met your brother" in final


# ---- ordinary, human scenes ---------------------------------------------------------------------------------------------------
NEW_SCENES = ["m1_going_down", "l21_knot", "l22_quiet_room", "l31_late_shift_crackers", "fb_if_we_get_out"]


def test_every_approved_scene_exists_in_the_right_place():
    for scene_id in NEW_SCENES:
        assert scene_id in SCENES
    where = {i: SCENES[i][0] for i in NEW_SCENES}
    assert where == {"m1_going_down": "m1.outro", "l21_knot": "2.1.outro", "l22_quiet_room": "2.2.outro",
                     "l31_late_shift_crackers": "3.1.outro", "fb_if_we_get_out": "m3.outro"}
    assert ORDER.index("m1_going_down") == ORDER.index("m1_lift_suspicion") + 1              # after the suspicion, in the lift
    assert ORDER.index("l22_quiet_room") == ORDER.index("l22_professor_story") + 1          # they confront him, then they sit
    assert ORDER.index("fb_if_we_get_out") == ORDER.index("m3_door_gives_way") + 1          # the promise is shown when it is lost


@pytest.mark.parametrize("scene_id", NEW_SCENES)
def test_the_new_scenes_are_ordinary_people_not_exposition(scene_id):
    body = text(scene_id)
    for plot_word in ("Voss", "Director", "serum", "formula", "Professor", "betray", "Hollow Syndrome"):
        assert plot_word not in body                                                            # not about the mystery
    lines = SCENES[scene_id][1].lines
    spoken = [line for line in lines if line.who]
    assert 8 <= len(lines) <= 22 and len(spoken) >= 6
    assert sum(1 for line in spoken if len(line.text) < 25) >= 2                                # short reactions, not speeches
    assert max(len(line.text) for line in spoken) < 260                                         # nobody gives a lecture


def test_the_scenes_contain_humour_silence_and_small_kindnesses():
    going = text("m1_going_down")
    assert "I looked at a sandwich very hard" in going and "gloves" in going and "complain about something else" in going
    assert "Define" not in everything()                                                         # the joke nobody understood is gone
    assert "reef" in text("l21_knot") and "rabbit comes out of the hole" in text("l21_knot") and "It's Tuesday somewhere." in text("l21_knot")
    quiet = text("l22_quiet_room")
    assert "not saying anything wise" in quiet and "pours water" in quiet and "Structural dog." in quiet
    late = text("l31_late_shift_crackers")
    assert "Things I have eaten in Erebos" in late and "You get better at carrying it up stairs." in late and "That should be on a mug." in late
    assert "last cracker" in late
    assert "Half. It has gone a bit soft." in text("l33_after_testimony") and "Daniel takes it" not in text("l33_after_testimony")
    rations = text("m3_daniel_return")
    assert "I am fading" in rations and "Take some before you faint on my evidence" in rations and "batteries" in rations
    promise = text("fb_if_we_get_out")
    assert "I will carry the snacks" in promise and "You would eat them." in promise and "sleep for a week" in promise


def test_noahs_question_is_asked_once_and_never_explained_again():
    """'Is it raining?' is planted once, in the care home, and answered only by Emma's last words; the team never discusses it."""
    asked = [i for i in ORDER if i and "Is it raining?" in text(i)]
    assert asked == ["fb_emma_recruit", "m3_door_gives_way"]
    assert "Noah" not in text("l22_quiet_room") and "raining" not in text("l22_quiet_room")


def test_danielle_and_sophias_guilt_does_not_state_hales_fate():
    late = text("l31_after_unit9") + " " + text("l31_late_shift_crackers")
    assert "I never told anyone the true version." in late and "carrying it up stairs" in late
    assert not re.search(r"Hale (is|was) dead|Hale died|killed Hale|Marcus (is|was) dead", everything())


# ---- the knot pays off -----------------------------------------------------------------------------------------------------
def test_the_knot_is_taught_in_mission_two_and_holds_the_door_in_the_finale():
    assert ORDER.index("l21_knot") < ORDER.index("m3_the_wheel")
    wheel = text("m3_the_wheel")
    assert "the knot Sophia taught him in the dark" in wheel and "out of the hole, round the tree, back down" in wheel
    assert "the only knot he has ever got right the first time" in wheel


# ---- the Professor stays believable ---------------------------------------------------------------------------------------------
def test_the_professor_proves_useful_in_mission_one_before_anyone_questions_him():
    junction = resolve("arrive:1.2:junction", CAMPAIGN)
    assert "Don't open it, Ryan" in junction and "Page six of the schematics" in junction
    first_question = next(i for i, s in enumerate(ORDER) if s == "l22_professor_story")
    assert ORDER.index("m1_lift_suspicion") < first_question


def test_no_line_warns_the_player_about_the_professor():
    body = everything().lower()
    for phrase in ("don't trust him", "do not trust him", "he is lying", "something is wrong with the professor", "who sent you",
                   "he knows too much", "oddly specific", "nobody has told him", "steering her away", "he answers fast"):
        assert phrase not in body
    for scene_id in NEW_SCENES:
        assert "Professor" not in text(scene_id)


def test_the_new_clues_are_evidence_not_commentary():
    ledger = resolve("arrive:3.1:entry", CAMPAIGN)
    assert "Halden-Marsh Foundation" in ledger and "paint the names on the wall at Sector 6" in ledger
    assert "sentimental" in ledger and "Money hides in the kindest places" in ledger     # characters misread it, as intended
    assert "Professor" in ledger and "Voss" not in ledger


# ---- one larger revelation ---------------------------------------------------------------------------------------------------------
def test_the_vault_connects_erebos_the_syndrome_the_walls_and_noah_in_one_reframing():
    final = text("l33_final_vault") + " " + text("l33_the_tablet")
    for beat in ("Drift. The Quiet Lines. Forty-one million people behind fences.", "an instruction set. You stopped one sentence short",
                 "kept my work fed and warm and safe", "the paint was mine. I never missed a name", "You paid for the paint",
                 "They named it after the one in three I failed", "They sit at their windows and wait to be told what they need",
                 "That is the kindest thing about it", "Written, not burned", "It is part of why I wanted you here"):
        assert beat in final
    order = [final.index(b) for b in ("Drift. The Quiet Lines", "You paid for the paint", "wait to be told what they need", "Written, not burned",
                                      "Did you do this to him?", "I cannot tell you")]
    assert order == sorted(order)


def test_every_reframed_clue_was_planted_in_an_earlier_mission():
    assert "too tidy for a disease" in text("fb_emma_recruit") and "Halden-Marsh Foundation" in text("fb_ryan_recruit")
    assert "Do you need anything?" in resolve("arrive:2.2:chambers", CAMPAIGN) and "instruction set" in resolve("arrive:2.2:chambers", CAMPAIGN)
    assert "stable" in text("rec_log_311") and "Lowfield" in text("rec_log_311")
    assert "obey the nearest confident voice" in (settings.STORY_DIR / "syndrome.json").read_text(encoding="utf-8")


def test_the_ending_keeps_noah_and_sharpens_the_cliffhanger():
    ending = " ".join(line.text for line in CAMPAIGN.ending.lines)
    assert "a name has been written twice in the condensation and wiped half away" in ending
    assert "He used to ask whether he was safe. Now he asks what you need." in ending and "Do you need anything?" in ending
    assert "Is it raining?" in text("m3_door_gives_way") and "Is it raining?" not in text("cb_emma_noah")
    assert "his name again" in text("fb_emma_recruit") and "wrote this twice" in resolve("scene:m1_gate", CAMPAIGN)
    assert ending.strip().endswith("THE END") or "THE END" in ending or "Cut to black" in ending


def test_nothing_the_story_already_decided_was_broken():
    ids = [p["id"] for v in json.loads((settings.STORY_DIR / "puzzles.json").read_text())["levels"].values() for p in v["puzzles"]]
    assert len(ids) == 31 and ids[0] == "p11_guard" and ids[-1] == "p33_password"
    assert CAMPAIGN.level_codes() == ("1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3")
    final = text("l33_final_vault")
    for kept in ("My name is Alexander Voss", "Samuel told me to run", "Please. Take your time.", "I read the names painted on your wall"):
        assert kept in final
    assert "Every time you listened" in final and "uncut" in final
