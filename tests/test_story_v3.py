"""Story v3: the flow the author asked for, checked against the campaign text."""

import pytest

from story.campaign import load_campaign

CAMPAIGN = load_campaign()
ORDER = [s.scene_id for _, s in CAMPAIGN.play_order()]
SCENES = {s.scene_id: s for _, s in CAMPAIGN.play_order() if s.scene_id}


def text(scene_id: str) -> str:
    return " ".join(line.text for line in SCENES[scene_id].playable_lines())


def everything() -> str:
    return " ".join(line.text for _, s in CAMPAIGN.play_order() for line in s.playable_lines())


# ---- mission 1: one memory per level, the suspicion at the end -----------------------------------------------------------------
def test_each_mission_one_level_ends_with_its_own_memory():
    for level, memory in zip(CAMPAIGN.missions[0].levels, ("fb_emma_recruit", "fb_ryan_recruit", "fb_first_meeting")):
        assert memory in [s.scene_id for s in level.outro_then]


def test_mission_one_ends_on_the_question_not_on_memories():
    suspicion = text("m1_lift_suspicion")
    assert "Plans don't tell you which door sticks" in suspicion and "he tells us who he is" in suspicion


# ---- mission 2: the question is interrupted, comes back, and is answered -------------------------------------------------------
def test_the_question_is_interrupted_by_the_corridor_then_asked():
    assert "there is something we need to ask you" in text("m2_arrival")
    assert "knocked it clean out of her head" in text("m2_sophia_return")
    assert ORDER.index("l22_the_question") < ORDER.index("l22_professor_story") < ORDER.index("l22_quiet_room")


def test_the_professor_explains_why_he_hid_and_why_he_chose_them():
    story = text("l22_professor_story")
    assert "he will kill me" in story and "That is why I hid my name" in story
    assert "I am the last man who watched that formula being made" in story
    assert "Because you wanted to know" in story


def test_the_taps_are_only_a_sound_in_the_background():
    early = " ".join(text(i) for i in ("l11_radio", "m2_sophia_return", "l22_radio_back"))
    assert early.count("ticks twice") == 3
    for focus in ("she counts", "drums when he listens", "Emma hears it", "human habit"):
        assert focus not in early


def test_ryans_jokes_are_ones_anyone_can_follow():
    assert "Define" not in everything()
    assert "Does that count as telling you?" in text("l11_radio")
    assert "Both of them, if it is an emergency" in text("m2_sophia_return")


# ---- mission 3: Daniel earns trust, Sophia is comforted, Ryan gets them moving ----------------------------------------------------
def test_daniel_and_the_team_suspect_each_other_and_he_tells_only_part():
    arrival = text("m3_arrival")
    assert "You could be his people" in arrival and "We were about to say the same about you" in arrival
    assert "Not all of it" in arrival and "Rourke" not in text("fb_daniel")
    assert "Rourke" in text("fb_daniel_letters")
    assert ORDER.index("fb_sophia") < ORDER.index("fb_daniel_letters")


def test_the_lost_food_and_dying_torch_are_answered_by_the_new_teammate():
    assert "That was all our food" in text("l22_quiet_room") or "That was all our food" in everything()
    rations = text("m3_daniel_return")
    assert "I am fading" in rations and "Oh, thank you" in rations and "batteries to Sophia" in rations


def test_sophia_is_comforted_and_ryan_gets_her_moving_with_a_joke():
    assert "Emma kneels in front of her" in text("l31_late_shift")
    assert "Sunday. My mother's." in text("fb_sophia")
    assert "crying without a sound" in text("l31_after_unit9") and "My idiots." in text("l31_after_unit9")
    talk = text("l32_team_talk")
    assert "Captain Hale is not going to get justice by himself" in talk and "terrible for stairs" in talk


# ---- the cure, the doubt and the decision -----------------------------------------------------------------------------------------
def test_the_recording_says_it_is_the_carrier_and_emma_hesitates_before_agreeing():
    assert "It is the carrier" in text("rec_log_311") and "There is no cure yet" in text("rec_log_311")
    after = text("l33_after_testimony")
    assert "Then he lied to you" in after and "I want to keep him" in after
    assert after.index("We burn it. I am sorry, Emma") < after.index("We burn it. And then we find the real one")


# ---- the reveal and the ending ----------------------------------------------------------------------------------------------------
def test_daniels_badge_shows_the_professor_wore_a_dead_mans_story():
    assert "never got out" in text("m3_arrival") and "have not had the stomach to turn it over" in text("m3_arrival")
    assert "Julian Mercer" in text("rec_log_311")
    vault = text("l33_final_vault")
    assert "DR. J. MERCER" in vault and "When I needed one, I wore it" in vault


def test_voss_explains_his_method_gently_and_convincingly():
    vault = text("l33_final_vault")
    assert "I chose you for what you loved" in vault and "We break where we feel" in vault
    assert "almost possible to agree with him" in vault


def test_voss_threatens_noah_and_emma_gives_him_the_sample():
    tablet = text("l33_the_tablet")
    assert "Your brother has been in my care" in tablet and "Keep it, and he does not wake" in tablet
    assert tablet.index("Keep it") < tablet.index("puts the container in Voss's hand")


def test_the_fifth_stage_explains_how_he_walks_among_them_and_why_he_sent_others():
    release = text("m3_release")
    assert "There is a fifth" in release and "They hear me" in release
    assert "I did not know where it was" in release and "carry the lamp into the dark for you" in release
    assert "grey gas" in release and "nobody has burned anything" in release


def test_daniel_writes_it_all_down_and_the_notebook_falls():
    assert "Somebody always finds the notebook" in text("m3_the_recorder")
    assert "The notebook slips out of Emma's hand" in text("m3_door_gives_way")


def test_the_promise_is_shown_only_after_they_die_then_the_dream_then_the_truth():
    assert "If we get out of here" not in " ".join(text(i) for i in ORDER[:ORDER.index("m3_door_gives_way")] if i)
    assert ORDER.index("m3_door_gives_way") < ORDER.index("fb_if_we_get_out") < ORDER.index("m3_the_sea") < ORDER.index("m3_the_file")
    sea = text("m3_the_sea")
    assert "It is the world they were walking toward" in sea and sea.endswith("It never happens.")


@pytest.mark.parametrize("phrase", ["Not everything you are told is true", "angrier"])
def test_removed_lines_stay_removed(phrase):
    assert phrase not in everything()
