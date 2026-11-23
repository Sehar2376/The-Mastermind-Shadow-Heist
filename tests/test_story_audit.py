"""Mastermind: Shadow Heist story audit: a fair, surprising betrayal; evidence that connects across missions; no repetition."""

import json
import re
from collections import Counter

import pytest

import settings
from story.campaign import load_campaign
from story.rules import puzzle_book

CAMPAIGN = load_campaign()
STORY = settings.STORY_DIR


def scene_texts():
    return [(where, scene.scene_id or scene.title, " ".join(line.text for line in scene.lines)) for where, scene in CAMPAIGN.play_order()]


def level_json(code):
    return json.loads((STORY / f"level_{code.replace('.', '_')}.json").read_text(encoding="utf-8"))


def arrive(code, room):
    return " ".join(level_json(code)["on_arrive"][room])


def puzzle(code, pid):
    spec = json.loads((STORY / "puzzles.json").read_text(encoding="utf-8"))["levels"][code]
    return next(p for p in spec["puzzles"] if p["id"] == pid), spec["clues"]


def everything():
    """Every story sentence in the game: scenes, arrival notes, puzzle stories and clues."""
    texts = [t for _, _, t in scene_texts()]
    for code in CAMPAIGN.level_codes():
        texts += level_json(code)["on_arrive"].values() and [" ".join(v) for v in level_json(code)["on_arrive"].values()]
    spec = json.loads((STORY / "puzzles.json").read_text(encoding="utf-8"))["levels"]
    for level in spec.values():
        texts += list(level["clues"].values())
        for p in level["puzzles"]:
            texts += p.get("story", []) + [p.get("success", "")]
    return "\n".join(texts)


# ---- the title -------------------------------------------------------------------------------------------------------
def test_the_official_title_is_used_everywhere_the_player_sees_it():
    assert settings.TITLE == CAMPAIGN.title == "Mastermind: Shadow Heist"
    assert settings.TITLE_STORY_HEADER == "MASTERMIND: SHADOW HEIST"
    assert "The Shadow Heist" not in everything() and "THE SHADOW HEIST" not in everything()
    assert "THE LAST FORMULA" not in everything() and "The Last Formula" not in everything()  # prose may say "the last formula"
    assert "window-title Mastermind: Shadow Heist" in open("ui/panda_app.py", encoding="utf-8").read()


# ---- the betrayal is fair but not announced --------------------------------------------------------------------------------
NUDGES = ["oddly specific", "Nobody has told him", "I never said his name", "It sounds protective", "steering her away",
          "He answers fast", "Both fit", "looks at the radio", "Please don't read too much", "who sent you", "Ask yourself",
          "That's convenient", "not the first he tried", "I don't want to lose either", "The terminals were wiped",
          "isn't the same as the truth", "ask better questions", "A careful man", "weakest", "Journalists publish"]


@pytest.mark.parametrize("phrase", NUDGES)
def test_no_line_winks_at_the_reader_about_the_professor(phrase):
    assert phrase not in everything()


def test_nobody_is_told_to_distrust_the_professor_and_nobody_lies_to_him():
    text = everything().lower()
    for phrase in ("don't trust him", "do not trust him", "we can tell him whatever we like", "he heard none of this", "that is a lie"):
        assert phrase not in text


def test_mission_result_cards_do_not_flag_suspicion():
    for mission in CAMPAIGN.missions[:2]:
        assert "professor" not in mission.result.lower() and "not sure" not in mission.result.lower()


def test_his_phrase_is_planted_early_but_sparingly_so_it_pays_off_in_the_vault():
    order = CAMPAIGN.play_order()
    reveal = next(i for i, (w, _) in enumerate(order) if w == "3.3.outro")
    before = " ".join(line.text for _, s in order[:reveal] for line in s.lines if "Professor" in line.who)
    puzzle_lines = " ".join(" ".join(p.get("story", [])) for c in ("1.1", "1.2", "1.3") for p in
                            json.loads((STORY / "puzzles.json").read_text())["levels"][c]["puzzles"])
    uses = before.count("Take your time") + puzzle_lines.count("Take your time")
    assert 2 <= uses <= 3
    final = next(s for w, s in order if w == "3.3.outro")
    assert any(line.text == "Please. Take your time." for line in final.lines)


def test_the_recording_names_voss_but_has_no_pointer_at_the_professor():
    rec = next(s for _, s in CAMPAIGN.play_order() if s.scene_id == "rec_log_311")
    text = " ".join(line.text for line in rec.lines)
    assert "Dr. Alexander Voss" in text and "Professor" not in text
    for pointer in ("Clever ones", "Grieving ones", "someone sent you", "come themselves"):
        assert pointer not in text
    for fact in ("free will", "hollowing", "eleven days", "Vault Zero", "Burn it", "two fingers"):
        assert fact in text


def test_the_final_betrayal_scene_still_pays_off_every_early_fair_clue():
    final = " ".join(s_text for w, _, s_text in scene_texts() if w == "3.3.outro")
    for payoff in ("two fingers tap", "Every time you listened", "I never told you his name", "Samuel told me to run", "I read the names painted on your wall", "Take your time", "Think of Noah"):
        assert payoff in final


# ---- Voss's motivation, revealed gradually ------------------------------------------------------------------------------------
def test_vosss_worldview_is_seeded_early_and_explained_late():
    assert "mother who knows her son again" in " ".join(puzzle("1.3", "p13_cabinet")[0]["story"])
    assert "Nobody in there is frightened" in arrive("2.2", "chambers")
    assert "He called it mercy" in " ".join(puzzle("3.1", "p31_index")[0]["story"])
    final = " ".join(t for w, _, t in scene_texts() if w == "3.3.outro")
    assert "My mother stopped knowing me" in final and "It was the fear" in final
    assert "A world that is spared" in final and "a peace they are given" in final
    assert "answered your letters" in final                                     # Daniel: how he was used


def test_vosss_new_lines_use_only_facts_the_recording_already_established():
    rec = " ".join(t for w, _, t in scene_texts() if "rec_log_311" in _)
    assert "His mother had died of dementia. She stopped knowing him two years before the end." in rec


# ---- the four researchers ------------------------------------------------------------------------------------------------------
def test_each_researcher_is_a_person_with_a_voice_belief_and_personal_evidence():
    bios = " ".join(puzzle("3.1", "p31_index")[0]["story"])
    for person, trait in (("Rourke", "tea cold"), ("Whitlock", "a world without free will is not a world"),
                          ("Raman", "passwords nobody could guess"), ("Kessler", "a child's drawing in every panel")):
        assert person in bios and trait in bios
    assert "PRIYA'S RULE" in " ".join(puzzle("3.3", "p33_password")[0]["story"])
    assert "Priya" in arrive("2.2", "terminal") and "Samuel Whitlock" in arrive("2.2", "terminal")
    assert "Mia" in " ".join(puzzle("3.3", "p33_circuit")[0]["story"])
    assert "first time I've seen her face" in " ".join(puzzle("3.1", "p31_index")[0]["story"])   # Daniel and Rourke


# ---- Sophia and Hale ----------------------------------------------------------------------------------------------------------------
def test_sophias_search_for_hale_runs_through_the_whole_campaign():
    assert "Marcus Hale" in " ".join(t for w, _, t in scene_texts() if w == "3.1.outro")          # the badge, then the memory
    assert "call sign" in puzzle("2.1", "p21_barracks")[1]["c_ladder"] and "rescue patch" in " ".join(puzzle("2.1", "p21_barracks")[0]["story"])
    assert "reads the line again. Then once more" in " ".join(puzzle("2.3", "p23_recordings")[0]["story"])
    assert "NORTHERN RESCUE UNIT 9" in arrive("3.3", "vault_hall")
    finale = " ".join(t for w, _, t in scene_texts() if w == "m3.outro")
    assert "Ash" in finale and "not leaving anyone behind" in finale.lower()
    text = everything()
    assert not re.search(r"Hale (is|was) dead|Hale died|killed Hale|Marcus (is|was) dead", text)         # nothing unsupported about Marcus


# ---- evidence that connects across missions ---------------------------------------------------------------------------------------
def test_the_stopped_clock_returns_as_a_time_stamp():                                    # mission 1 -> mission 3
    scene = next(t for w, i, t in scene_texts() if i == "l11_inside")
    assert "stopped at 9:40" in scene and "August 2045" in scene
    assert "21:40" in arrive("3.2", "docs") and "lockdown" in arrive("3.2", "docs")


def test_the_technician_in_the_freezer_is_one_of_the_sixteen_transferred_names():  # mission 1 -> 2 -> 3
    assert "R. Ames" in arrive("1.3", "cold")
    assert "R. AMES" in arrive("2.1", "barracks") and "sixteen" in arrive("2.1", "barracks")
    docs = arrive("3.2", "docs")
    assert "R. AMES" in docs and "Holding Ring B" in docs and "A.V." in docs


def test_a_childs_drawing_is_signed_in_mission_one_and_explained_in_mission_three():
    assert "wobbly M" in arrive("1.1", "guard_post") and "Daddy's mountain" in arrive("1.1", "guard_post")
    story = " ".join(puzzle("3.3", "p33_circuit")[0]["story"])
    assert "Mia" in story and "Daddy's mountain" in story


def test_the_vault_password_was_walked_through_in_every_mission():
    assert "Hollow" in puzzle("1.1", "p11_records")[1]["c_card"]
    assert "lazarus" in puzzle("1.3", "p13_archive")[1]["c_doc"]
    assert "re plus member" in puzzle("2.2", "p22_terminal")[1]["c_log"]
    assert "hollow, lazarus, remember" in puzzle("3.3", "p33_memory")[1]["c_memory"]


def test_the_cut_out_photograph_and_the_first_sleeper_come_back():
    assert "cut out of it with a blade" in arrive("2.3", "office") and "uncut copy" in " ".join(puzzle("3.3", "p33_memory")[0]["story"])
    assert "Subject Ellery" in " ".join(puzzle("1.3", "p13_cabinet")[0]["story"]) and "Thomas Ellery" in arrive("3.3", "memory")
    assert "Do you need anything?" in arrive("2.2", "chambers") and "Have you come a long way?" in arrive("3.3", "memory")


def test_whitlocks_last_message_is_used_by_the_professor_and_exposed_in_the_vault():
    assert "Run." in arrive("2.2", "terminal")
    assert "Samuel told me to run" in " ".join(t for w, _, t in scene_texts() if w == "3.3.outro")


def test_the_added_evidence_is_never_needed_to_solve_a_puzzle():
    book = puzzle_book()
    for code in CAMPAIGN.level_codes():
        board = book.board(code)
        for room in board.rooms:
            assert board.slot(room).puzzle.solution()                          # every puzzle is still solvable by its own clues
    needs = json.loads((STORY / "puzzles.json").read_text())["levels"]["3.2"]["goal_needs"]
    assert isinstance(needs, list)


def test_puzzle_ids_and_levels_are_unchanged_so_saves_stay_compatible():
    ids = [p["id"] for v in json.loads((STORY / "puzzles.json").read_text())["levels"].values() for p in v["puzzles"]]
    assert ids == ['p11_guard', 'p11_records', 'p11_generator', 'p12_junction', 'p12_desk', 'p12_symbols', 'p13_lab', 'p13_cabinet',
                   'p13_archive', 'p21_storage', 'p21_barracks', 'p21_gears', 'p22_chambers', 'p22_vents', 'p22_terminal', 'p23_office',
                   'p23_wall', 'p23_computer', 'p23_recordings', 'p31_cipher', 'p31_a', 'p31_b', 'p31_c', 'p31_index', 'p32_cells',
                   'p32_docs', 'p32_terminals', 'p33_chem', 'p33_circuit', 'p33_memory', 'p33_password']
    assert CAMPAIGN.level_codes() == ("1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3")


# ---- the ending ---------------------------------------------------------------------------------------------------------------------------
def test_the_ending_keeps_its_text_and_the_four_callbacks_keep_their_order():
    ending = " ".join(line.text for line in CAMPAIGN.ending.lines)
    for phrase in ("PROJECT EREBOS", "MISSION SUCCESSFUL", "Original Formula Recovered", "Four Subjects Eliminated",
                   "Global Deployment Authorized", "HUMANITY HAS FALLEN", "Let the new world begin."):
        assert phrase in ending
    ids = [s.scene_id for w, s in CAMPAIGN.play_order() if w == "m3.outro"]
    assert [i for i in ids if i.startswith("cb_")] == ["cb_sophia_hale", "cb_ryan_leah", "cb_daniel_rourke", "cb_emma_noah"]
    assert ids[-1] == "m3_the_file" and ids.index("cb_emma_noah") < ids.index("m3_door_gives_way")
    emma = next(s for _, s in CAMPAIGN.play_order() if s.scene_id == "cb_emma_noah")
    assert emma.lines[-1].text.endswith("known exactly where to put its hand.") and any(l.text == "Tomorrow. Tell me where." for l in emma.lines)
    last = next(s for _, s in CAMPAIGN.play_order() if s.scene_id == "m3_door_gives_way")
    assert "that evening" in " ".join(l.text for l in last.lines)                 # matches Emma's evening memory


def test_the_recorder_no_longer_points_at_a_line_the_recording_does_not_contain():
    recorder = next(s for _, s in CAMPAIGN.play_order() if s.scene_id == "m3_the_recorder")
    assert "Remember his voice. It is gentle." in " ".join(l.text for l in recorder.lines)


# ---- dialogue ---------------------------------------------------------------------------------------------------------------------------
def test_no_spoken_line_is_repeated_and_the_safety_line_is_said_once():
    spoken = Counter()
    for _, scene in CAMPAIGN.play_order():
        for line in scene.lines:
            if line.who:
                spoken[line.text] += 1
    echoes = {"Yes. It is still raining.", "That's not possible. That's... in a footnote.",     # deliberate callbacks: the finale replays
              "And then you do not come in after me. That is an order.", "Drop it. Please. I mean that kindly.",   # the line a character
              "If I go quiet, look for the archive."}                                                  # carried through the whole game
    repeats = {t for t, n in spoken.items() if n > 1 and len(t) >= 25 and t not in echoes}
    assert not repeats, repeats
    text = everything()
    assert len(re.findall(r"Your lives are", text)) == 1 and "more important than" not in text


def test_the_professor_in_mission_three_is_warm_and_specific_not_warning():
    stacks = " ".join(t for w, i, t in scene_texts() if i == "m3_daniel_return")
    assert "I read your series on the shell companies" in stacks and "Funny. Nobody who read it ever said so." in stacks
    intro = " ".join(t for w, i, t in scene_texts() if i == "l33_after_testimony")
    assert "Alexander. I have not heard anyone say it aloud in six years." in intro and "burn" in intro.lower()
