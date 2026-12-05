"""Story V4: the route foundation (Emma / Ryan), the shared continuity fixes (Phase 1) and the route content (Phase 2).

Spec: claude/Shadow_Heist_Story_V4_Final_Specification_v3.md (sections 4 and 8).
Engine tests use small copies of the story data with test-only scenes; story tests read the real data; the last tests
play the whole campaign as Emma and as Ryan through the real text screens.
"""

import json
import re
import shutil

import pytest

import settings
from core.errors import CampaignDataError
from story.campaign import SHARED, Line, Scene, _scenes, load_campaign
from story.ledger import problems, resolve
from story.session import CampaignSession


@pytest.fixture(scope="module")
def campaign():
    return load_campaign()


def flashback(**changes):
    data = {"kind": "flashback", "title": "T", "subtitle": "Someone - long ago", "trigger": "why",
            "transition_in": "Into the memory.", "transition_out": "Back to now.", "lines": ["A line."]}
    data.update(changes)
    return data


def story_copy(tmp_path, change):
    """A copy of the real story folder with campaign.json edited by `change(data)`; returns the campaign path."""
    folder = tmp_path / "story"
    shutil.copytree(settings.STORY_DIR, folder)
    path = folder / "campaign.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def find_scene(node, scene_id):
    if isinstance(node, dict):
        if node.get("id") == scene_id and "lines" in node:
            return node
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            hit = find_scene(item, scene_id)
            if hit is not None:
                return hit
    return None


def ids(order):
    return [scene.scene_id or scene.title for _, scene in order]


def scene_by_id(campaign, scene_id, lead=None):
    return next(scene for _, scene in campaign.play_order(lead) if scene.scene_id == scene_id)


def all_lines(campaign, lead=None):
    """(scene id, line) for every line in play order."""
    return [(scene.scene_id, line) for _, scene in campaign.play_order(lead) for line in scene.playable_lines()]


# ===== ENGINE ========================================================================================================
def test_a_scene_and_a_line_can_belong_to_one_route():
    scene = Scene("T", (Line("", "Both."), Line("Ryan", "Only Ryan.", "ryan"), Line("Emma", "Only Emma.", "emma")))
    assert [l.text for l in scene.for_lead("ryan").lines] == ["Both.", "Only Ryan."]
    assert [l.text for l in scene.for_lead("emma").lines] == ["Both.", "Only Emma."]
    assert [l.text for l in scene.for_lead(SHARED).lines] == ["Both."]
    assert scene.for_lead(None) is scene
    ryan_only = Scene("R", (Line("", "x"),), lead="ryan")
    assert ryan_only.for_lead("emma") is None and ryan_only.for_lead(SHARED) is None
    assert ryan_only.for_lead("ryan") is ryan_only


def test_a_scene_whose_every_line_belongs_to_another_route_is_dropped():
    scene = Scene("T", (Line("", "Only Ryan.", "ryan"),))
    assert scene.for_lead("emma") is None


def test_lead_keys_are_read_from_the_data(tmp_path):
    def change(data):
        data["missions"][0]["intro"]["lines"].append({"who": "", "text": "Ryan notices the hinges.", "lead": "ryan"})
        data["missions"][0]["intro_then"] = [{"id": "test_emma_only", "title": "Emma only", "lead": "emma",
                                              "lines": ["A private thought."]}]
    c = load_campaign(story_copy(tmp_path, change))
    gate = scene_by_id(c, "m1_gate")
    assert gate.lines[-1] == Line("", "Ryan notices the hinges.", "ryan")
    assert scene_by_id(c, "test_emma_only").lead == "emma"
    assert "test_emma_only" in ids(c.play_order("emma")) and "test_emma_only" not in ids(c.play_order("ryan"))
    assert "Ryan notices the hinges." not in [l.text for l in scene_by_id(c, "m1_gate", "emma").lines]


def test_a_session_shows_only_its_own_route(tmp_path):
    def change(data):
        data["missions"][0]["intro"]["lines"].append({"who": "", "text": "Ryan notices the hinges.", "lead": "ryan"})
    c = load_campaign(story_copy(tmp_path, change))
    for lead, expected in (("ryan", True), ("emma", False)):
        texts = [l.text for s in CampaignSession(c, lead).opening_scenes() for l in s.lines]
        assert ("Ryan notices the hinges." in texts) is expected


@pytest.mark.parametrize("bad", ["sophia", "voss", "nobody"])
def test_a_lead_that_is_not_playable_is_rejected(tmp_path, bad):
    def change(data):
        data["missions"][0]["intro"]["lead"] = bad
    with pytest.raises(CampaignDataError, match="not a playable character"):
        load_campaign(story_copy(tmp_path, change))


@pytest.mark.parametrize("bad", ["", "   ", 5, ["ryan"]])
def test_a_lead_must_be_a_character_id(tmp_path, bad):
    def change(data):
        data["missions"][0]["intro"]["lines"].append({"who": "", "text": "x", "lead": bad})
    with pytest.raises(CampaignDataError, match="lead"):
        load_campaign(story_copy(tmp_path, change))


def test_every_route_keeps_an_ending(tmp_path):
    def change(data):
        for line in data["ending"]["lines"]:
            if isinstance(line, dict):
                line["lead"] = "emma"
        data["ending"]["lines"] = [l if isinstance(l, dict) else {"who": "", "text": l, "lead": "emma"}
                                   for l in data["ending"]["lines"]]
    with pytest.raises(CampaignDataError, match="ending has nothing to show"):
        load_campaign(story_copy(tmp_path, change))


def test_the_routes_differ_only_where_the_spec_says(campaign):
    """Phase 2: Emma's route is the V3 scene list; Ryan's adds exactly the four finale scenes (spec 3)."""
    everything = ids(campaign.play_order())
    ryan_only = ["m3_ryan_card", "m3_ryan_last", "fb_ryan_leah_last", "m3_ryan_six_minutes"]
    assert ids(campaign.play_order("emma")) == [i for i in everything if i not in ryan_only]
    assert ids(campaign.play_order("ryan")) == everything
    assert [s.scene_id for _, s in campaign.play_order() if s.lead] == ryan_only
    assert all(s.lead == "ryan" for _, s in campaign.play_order() if s.lead)


def test_route_only_lines_are_exactly_the_approved_ones(campaign):
    """12 perspective lines (6 + 6), the moved "All four are dead" line (Emma) and three ending lines (Ryan)."""
    found = {"emma": [], "ryan": []}
    for _, scene in campaign.play_order():
        for line in scene.lines:
            if line.lead:
                found[line.lead].append(scene.scene_id or "ending")
    assert found["emma"] == ["l11_inside", "l12_short_version", "m2_arrival", "l22_quiet_room", "m3_arrival",
                             "l33_way_down", "m3_door_gives_way"]
    assert found["ryan"] == ["l11_inside", "l13_granola", "l21_knot", "l22_after_wall", "m3_arrival", "l33_way_down",
                             "ending", "ending", "ending"]


@pytest.mark.parametrize("count, ok", [(15, True), (16, True), (17, False)])
def test_a_then_list_holds_up_to_sixteen_scenes(count, ok):
    raw = {"intro_then": [flashback()] * count}
    if ok:
        assert len(_scenes(raw, "intro_then", "test")) == count
    else:
        with pytest.raises(CampaignDataError, match="1 to 16 scenes"):
            _scenes(raw, "intro_then", "test")


def test_the_finale_fits_the_limit_in_both_routes(campaign):
    """Mission 3's outro_then: 11 shared scenes + 4 Ryan scenes = 15 (limit 16)."""
    finale = campaign.missions[2].outro_then
    assert len(finale) == 15
    assert len([s for s in finale if s.for_lead("emma")]) == 11 and len([s for s in finale if s.for_lead("ryan")]) == 15


def test_a_final_moment_flashback_for_ryan_plays_only_in_ryans_finale(tmp_path):
    """The trigger Phase 2 will use (final-moment-ryan-leah), proven on a test-only scene."""
    def change(data):
        finale = data["missions"][2]["outro_then"]
        at = [s["id"] for s in finale].index("fb_if_we_get_out") + 1
        finale.insert(at, flashback(id="test_ryan_last", lead="ryan", subtitle="Ryan Mitchell - test memory",
                                    trigger="final-moment-ryan-leah"))
    c = load_campaign(story_copy(tmp_path, change))
    ryan, emma = ids(c.play_order("ryan")), ids(c.play_order("emma"))
    assert "test_ryan_last" not in emma
    assert ryan.index("fb_if_we_get_out") + 1 == ryan.index("test_ryan_last") < ryan.index("m3_the_sea")
    memory = scene_by_id(c, "test_ryan_last", "ryan")
    assert memory.is_flashback and memory.trigger == "final-moment-ryan-leah"
    assert memory.playable_lines()[0].text == "Into the memory." and memory.playable_lines()[-1].text == "Back to now."
    played = CampaignSession.starting_at(c, "ryan", "3.3").finish_level_test(100, "A", 1.0, 0).scenes
    assert "test_ryan_last" in [s.scene_id for s in played]
    played = CampaignSession.starting_at(c, "emma", "3.3").finish_level_test(100, "A", 1.0, 0).scenes
    assert "test_ryan_last" not in [s.scene_id for s in played]


@pytest.mark.parametrize("lead", ["emma", "ryan"])
def test_test_mode_shows_the_right_route_at_every_level(tmp_path, lead):
    def change(data):
        for mission in data["missions"]:
            for level in mission["levels"]:
                for part in ("intro", "outro"):
                    if level.get(part):
                        level[part]["lines"].append({"who": "", "text": f"only {lead}", "lead": lead})
    c = load_campaign(story_copy(tmp_path, change))
    other = "ryan" if lead == "emma" else "emma"
    for code in c.level_codes():
        for player in (lead, other):
            session = CampaignSession.starting_at(c, player, code)
            assert session.test_mode
            shown = [l.text for s in session.test_start_scenes() for l in s.lines]
            shown += [l.text for s in session.finish_level_test(100, "A", 1.0, 0).scenes for l in s.lines]
            if player == other:
                assert f"only {lead}" not in shown, (code, player)


def test_a_clue_in_one_route_only_is_caught(tmp_path):
    """dead_consultant is planted in m3_arrival ("never got out"). Make that line Ryan-only: the ledger must object."""
    def change(data):
        lines = find_scene(data, "m3_arrival")["lines"]
        i = next(i for i, l in enumerate(lines) if isinstance(l, dict) and "never got out" in l["text"])
        lines[i]["lead"] = "ryan"
    c = load_campaign(story_copy(tmp_path, change))
    found = problems(c)
    assert any("dead_consultant" in p and "only in one route" in p for p in found), found


def test_the_ledger_is_correct_in_both_routes(campaign):
    assert problems(campaign) == []
    for lead in campaign.leads:
        assert "never got out" in resolve("scene:m3_arrival", campaign, lead)
    assert "never got out" in resolve("scene:m3_arrival", campaign, SHARED)


# ===== CONTINUITY (shared text, both routes) =========================================================================
def test_leah_is_a_doctor_not_a_nurse(campaign):
    wall = " ".join(l.text for l in scene_by_id(campaign, "fb_ryan_wall").lines)
    assert "because she is a doctor" in wall and "nurse" not in wall


def test_the_original_wall_is_concrete(campaign):
    wall = " ".join(l.text for l in scene_by_id(campaign, "fb_ryan_wall").lines)
    snap = " ".join(l.text for l in scene_by_id(campaign, "l22_snap").lines)
    assert "A concrete wall" in wall and "the concrete splits" in wall and "steel" not in wall
    assert "less concrete than he drew" in snap and "steel" not in snap


def test_the_exact_third_is_kept_for_the_vault(campaign):
    holders = {sid for sid, line in all_lines(campaign) if "by a third" in line.text or "one-third" in line.text}
    assert holders == {"l33_final_vault"}


def test_the_rebuilt_wall_and_its_clue_are_unchanged(campaign):
    first = scene_by_id(campaign, "fb_ryan_recruit").lines[0].text
    assert "sheet steel over the gap" in first and "THE REMEMBERED, a project of the Halden-Marsh Foundation" in first


def test_ryan_warned_them_before_the_wall_went_up(campaign):
    text = " ".join(l.text for l in scene_by_id(campaign, "fb_ryan_recruit").lines)
    assert "the warning you filed before the Sector 6 wall went up" in text
    assert "dissent" not in text and "after the Sector 6 review" not in text


def test_ryan_joins_to_be_useful_not_to_investigate_sector_6(campaign):
    scene = scene_by_id(campaign, "fb_ryan_recruit")
    text = " ".join(l.text for l in scene.lines)
    assert "trouble began" not in text and "where it began" not in text
    assert "I am not calling about your wall." in text and "help a great many people" in text
    assert "It might as well be somebody useful." in " ".join(l.text for l in scene.lines if l.who == "Ryan")
    # the sentence his final callback quotes is unchanged
    assert "I need someone who can open what is mechanical and restore what is electrical." in text
    callback = " ".join(l.text for l in scene_by_id(campaign, "cb_ryan_leah").lines)
    assert "I need someone who can open what is mechanical and restore what is electrical." in callback


def test_public_blame_is_shown_by_the_graffiti_and_one_front_page(campaign):
    recruit = scene_by_id(campaign, "fb_ryan_recruit")
    assert recruit.lines[1].text.startswith("Under the plaque, someone has written in black marker: ASK THE ENGINEER.")
    assert "LEAH" not in " ".join(l.text for l in recruit.lines)  # still not who he lost
    daniel = scene_by_id(campaign, "m3_daniel_return")
    exchange = " ".join(l.text for l in daniel.lines)
    assert "SECTOR 6 WALL FAILS AFTER SIX DAYS. ENGINEER NAMED." in exchange
    said_by_daniel = " ".join(l.text for l in daniel.lines if l.who == "Daniel").lower()
    for word in ("dead", "killed", "review", "sabotage", "on purpose", "deliberately", "your fault"):
        assert word not in said_by_daniel, word
    for word in ("car park", "culvert", "firm"):
        assert word not in exchange.lower(), word


def test_daniel_learns_ryans_name_before_he_uses_it(campaign):
    lines = all_lines(campaign)
    introduced = next(i for i, (sid, l) in enumerate(lines)
                      if l.who == "Ryan" and l.text.startswith("Ryan Mitchell, by the way."))
    first_use = next(i for i, (sid, l) in enumerate(lines) if l.who == "Daniel" and "Mitchell" in l.text)
    assert introduced < first_use


def test_ryans_answer_matches_the_record(campaign):
    said = " ".join(l.text for l in scene_by_id(campaign, "m3_daniel_return").lines if l.who == "Ryan")
    assert "less concrete than I drew" in said and "eleven pages before the first load was poured" in said
    assert "page four" in said and "Theirs was on the cheque." in said
    assert "Leah" not in said and "third" not in said


def test_leah_is_never_named_to_the_professor_or_in_the_present_before_the_vault(campaign):
    for lead in campaign.leads:
        for _, scene in campaign.play_order(lead):
            if scene.scene_id == "l33_final_vault":
                break
            for line in scene.lines:
                if line.who.startswith(("Professor", "Voss")):
                    assert "Leah" not in line.text, (scene.scene_id, line.text)
                if not scene.is_flashback:
                    assert "Leah" not in line.text, (scene.scene_id, line.text)


def test_sophias_rescue_of_daniel_is_quiet(campaign):
    arrival = scene_by_id(campaign, "m3_arrival")
    text = " ".join(l.text for l in arrival.lines)
    assert "length of pipe" in text and "Sophia does not draw the gun" in text
    narration = " ".join(l.text for l in arrival.lines if not l.who)
    assert re.findall(r"\bshots?\b", narration) == ["shot"] and "One shot in here would wake the whole floor" in text
    assert "Sophia raises the gun" not in text
    thanks = [l for l in arrival.lines if l.who == "Daniel (to Sophia)"]
    assert thanks and "It does not mean I trust you." in thanks[0].text
    assert any("Forgive me if I don't hand you my notebook yet." in l.text for l in arrival.lines)  # still wary
    earlier = " ".join(l.text for l in scene_by_id(campaign, "m2_arrival").lines)
    assert "Three shots" in earlier and "fourth shot" in earlier  # her first rescue is the loud one


def test_the_professor_is_revealed_as_voss_only_in_level_3_3(campaign):
    """V3 canon: Rourke names the Director, Alexander Voss, in 3.2; the Professor is unmasked as Voss in 3.3."""
    for lead in campaign.leads:
        mentions = []
        for _, scene in campaign.play_order(lead):
            if scene.scene_id == "l33_final_vault":
                assert any(l.who == "Voss" for l in scene.lines)  # the reveal itself
                break
            for line in scene.playable_lines():
                assert line.who != "Voss", scene.scene_id
                if "Voss" in line.text:
                    mentions.append(scene.scene_id)
                if line.who.startswith("Professor"):
                    assert "Voss" not in line.text, scene.scene_id
        assert mentions and mentions[0] == "rec_log_311"  # the Director's name, never before 3.2
        assert set(mentions) <= {"rec_log_311", "l33_after_testimony"}


def test_the_infection_stages_are_untouched(campaign):
    stages = json.loads(settings.SYNDROME_FILE.read_text(encoding="utf-8"))["stages"]
    assert [s["name"] for s in stages] == ["Fog", "Flat", "Drift", "Hollowing"]
    release = " ".join(l.text for l in scene_by_id(campaign, "m3_release").lines)
    assert "There is a fifth." in release


def test_the_story_file_is_ascii_only():
    assert all(ord(ch) < 128 for ch in settings.CAMPAIGN_FILE.read_text(encoding="utf-8"))


# ===== PRESENTATION: a route-only memory really plays, framed as a memory ============================================
# How a flashback "fires" in this engine: `trigger` is descriptive data (what starts the memory). Nothing looks it up at
# run time. A memory plays because of WHERE it sits in the scene lists: the session hands the scenes to CutsceneState,
# which pages through them, and the text UI draws a flashback page with "FLASHBACK // <subtitle>" and the transitions
# framed as "~ ... ~". So "the trigger works" means: the scene is handed out at that point, in that route, and is drawn
# as a memory. The test below drives that real path (session -> CutsceneState -> render_state).
def _render_all(manager, scenes):
    from core.events import Action
    from core.story_states import CutsceneState
    from ui.text_ui import render_state
    state = CutsceneState(manager, scenes, lambda: None)
    pages = []
    while True:
        pages.append(render_state(state))
        if state._index >= len(state._pages) - 1:
            return pages
        state.handle_action(Action.CONFIRM)


@pytest.mark.parametrize("lead", ["ryan", "emma"])
def test_ryans_final_moment_memory_is_played_and_drawn_as_a_memory_only_for_ryan(tmp_path, lead):
    from core.bootstrap import new_state_manager
    from persistence.profile import PlayerProfile

    def change(data):
        finale = data["missions"][2]["outro_then"]
        at = [s["id"] for s in finale].index("fb_if_we_get_out") + 1
        finale.insert(at, flashback(id="test_ryan_last", lead="ryan", subtitle="Ryan Mitchell - test memory",
                                    trigger="final-moment-ryan-leah", title="Test Memory",
                                    transition_in="Into the test memory.", transition_out="Back from the test memory.",
                                    lines=["A test line inside the memory."]))
    c = load_campaign(story_copy(tmp_path, change))
    manager = new_state_manager(profile=PlayerProfile(), campaign=c)
    scenes = CampaignSession.starting_at(c, lead, "3.3").finish_level_test(100, "A", 1.0, 0).scenes
    pages = _render_all(manager, scenes)
    memory = [i for i, page in enumerate(pages) if "FLASHBACK // RYAN MITCHELL - TEST MEMORY" in page]
    if lead == "emma":
        assert memory == [] and not any("A test line inside the memory." in p for p in pages)
        return
    assert len(memory) == 1
    page = pages[memory[0]]
    assert "~ Into the test memory. ~" in page and "A test line inside the memory." in page
    assert "~ Back from the test memory. ~" in page
    assert "CLASSIFIED RECORD" not in page  # a memory takes no record number
    before = max(i for i, p in enumerate(pages) if "IF WE GET OUT" in p)
    after = min(i for i, p in enumerate(pages) if "THE SEA" in p)
    assert before < memory[0] < after


# ===== SAVE / LOAD keeps the route ===================================================================================
def test_a_saved_ryan_game_resumes_as_ryan_on_ryans_route(tmp_path):
    from core.bootstrap import new_state_manager
    from core.extra_states import continue_saved_game
    from core.states import DataPaths
    from persistence.campaign_save import CampaignSave, SavedProgress
    from persistence.profile import PlayerProfile

    def change(data):
        level = data["missions"][2]["levels"][2]  # 3.3
        level["intro"]["lines"] += [{"who": "", "text": "Only Ryan sees this.", "lead": "ryan"},
                                    {"who": "", "text": "Only Emma sees this.", "lead": "emma"}]
    c = load_campaign(story_copy(tmp_path, change))
    path = tmp_path / "save" / "campaign.json"
    CampaignSave(path).write(SavedProgress("ryan", "3.3", (("3.2", 90, "Mastermind", 15.0, 0),)))
    assert json.loads(path.read_text())["lead_id"] == "ryan"
    manager = new_state_manager(profile=PlayerProfile(), campaign=c, campaign_save=CampaignSave(path))
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    assert continue_saved_game(manager, paths) == ""
    session = manager.session
    assert session.lead.id == "ryan" and session.level_code == "3.3" and not session.test_mode
    shown = [l.text for s in session.resume_scenes() for l in s.lines]
    assert "Only Ryan sees this." in shown and "Only Emma sees this." not in shown


# ===== PHASE 2: perspective lines =========================================================================================
PERSPECTIVE = {
    "emma": {
        "l11_inside": "Emma looks at the mugs the way she would look at a ward left in a hurry.",
        "l12_short_version": "Emma has noticed he touches every wall they pass,",
        "m2_arrival": "Emma looks at the fallen shapes before she looks at the shooter. Stage four. Hollowing.",
        "l22_quiet_room": "Emma takes her own pulse without meaning to. Ninety-two.",
        "m3_arrival": "Emma looks him over the way she would a patient in triage.",
        "l33_way_down": "If Noah were in this lift he would ask whether it was raining.",
    },
    "ryan": {
        "l11_inside": "Ryan reads the ceiling out of habit.",
        "l13_granola": "Ryan watches her eat it.",
        "l21_knot": "When nobody is looking, Ryan ties it a seventh time.",
        "l22_after_wall": "Ryan takes the torch and checks the next hinge with it.",
        "m3_arrival": "Ryan works out the drop from the north-face vent",
        "l33_way_down": "Ryan thinks about a bookshelf, for no reason at all,",
    },
}


@pytest.mark.parametrize("lead", ["emma", "ryan"])
def test_each_route_has_its_own_six_observations(campaign, lead):
    other = "ryan" if lead == "emma" else "emma"
    for scene_id, start in PERSPECTIVE[lead].items():
        mine = " ".join(l.text for l in scene_by_id(campaign, scene_id, lead).lines)
        assert start in mine, (lead, scene_id)
        seen_by_other = scene_by_id(campaign, scene_id, other)
        assert start not in " ".join(l.text for l in seen_by_other.lines), (other, scene_id)
    for start in PERSPECTIVE[other].values():
        assert start not in " ".join(l.text for _, line in all_lines(campaign, lead) for l in [line])


def test_perspective_lines_sit_where_the_spec_puts_them(campaign):
    def after(scene_id, lead, anchor, start):
        texts = [l.text for l in scene_by_id(campaign, scene_id, lead).lines]
        i = next(n for n, t in enumerate(texts) if t.startswith(anchor))
        assert texts[i + 1].startswith(start), (scene_id, lead)
    after("l11_inside", "emma", "Coffee mugs with dried rings", PERSPECTIVE["emma"]["l11_inside"])
    after("l11_inside", "ryan", "Coffee mugs with dried rings", PERSPECTIVE["ryan"]["l11_inside"])
    after("l12_short_version", "emma", "Mine neither.", PERSPECTIVE["emma"]["l12_short_version"])
    after("l13_granola", "ryan", "Emma takes it.", PERSPECTIVE["ryan"]["l13_granola"])
    after("m2_arrival", "emma", "A light hits them from behind.", PERSPECTIVE["emma"]["m2_arrival"])
    after("l21_knot", "ryan", "It's Tuesday somewhere.", PERSPECTIVE["ryan"]["l21_knot"])
    after("l22_quiet_room", "emma", "Emma laughs once", PERSPECTIVE["emma"]["l22_quiet_room"])
    after("l22_after_wall", "ryan", "This time Emma smiles.", PERSPECTIVE["ryan"]["l22_after_wall"])
    after("m3_arrival", "emma", "Thank you. That was very quiet.", PERSPECTIVE["emma"]["m3_arrival"])
    after("m3_arrival", "ryan", "Through a vent on the north face.", PERSPECTIVE["ryan"]["m3_arrival"])
    after("l33_way_down", "emma", "Emma holds the photograph of Noah", PERSPECTIVE["emma"]["l33_way_down"])
    after("l33_way_down", "ryan", "Emma holds the photograph of Noah", PERSPECTIVE["ryan"]["l33_way_down"])


# ===== PHASE 2: Ryan's finale and the ending ===============================================================================
RYAN_FINALE = ["fb_if_we_get_out", "m3_ryan_card", "m3_ryan_last", "fb_ryan_leah_last", "m3_ryan_six_minutes", "m3_the_sea"]


def test_ryans_cut_back_comes_after_the_shared_camp_memory(campaign):
    order = ids(campaign.play_order("ryan"))
    start = order.index("fb_if_we_get_out")
    assert order[start:start + 6] == RYAN_FINALE
    emma = ids(campaign.play_order("emma"))
    assert emma[emma.index("fb_if_we_get_out") + 1] == "m3_the_sea"


def test_the_cut_back_is_announced_by_a_flashback_card(campaign):
    card = scene_by_id(campaign, "m3_ryan_card", "ryan")
    assert card.kind == "card" and card.label == "FLASHBACK" and card.title == "A LITTLE EARLIER"
    assert card.lines[0].text == ("The corridor side of the pressure door. Ryan Mitchell is still alive. "
                                  "On the other side, so are Emma and Daniel.")
    assert [s.title for _, s in campaign.play_order()].count("A LITTLE EARLIER") == 1
    assert all(s.label == "" for _, s in campaign.play_order() if s.scene_id != "m3_ryan_card")


def test_a_card_label_is_checked(tmp_path):
    def wrong_kind(data):
        data["missions"][0]["intro"]["label"] = "FLASHBACK"
    with pytest.raises(CampaignDataError, match="only a card"):
        load_campaign(story_copy(tmp_path, wrong_kind))

    def wrong_word(data):
        finale = data["missions"][2]["outro_then"]
        next(s for s in finale if s["id"] == "m3_ryan_card")["label"] = "MEMORY"
    with pytest.raises(CampaignDataError, match="MISSION, FLASHBACK"):
        load_campaign(story_copy(tmp_path / "b", wrong_word))


def test_the_flashback_card_is_drawn_with_a_flashback_frame(campaign):
    from core.bootstrap import new_state_manager
    from persistence.profile import PlayerProfile
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    card = _render_all(manager, (scene_by_id(campaign, "m3_ryan_card", "ryan"),))[0]
    plain = re.sub(r"\x1b\[[0-9;]*m", "", card)
    assert "[ FLASHBACK ]" in plain and "[ MISSION ]" not in plain and "A LITTLE EARLIER" in plain
    mission = _render_all(manager, (CampaignSession(campaign, "ryan").opening_scenes()[2],))[0]
    assert "[ MISSION ]" in re.sub(r"\x1b\[[0-9;]*m", "", mission)  # ordinary mission cards keep their frame


def test_ryan_dies_first_and_the_door_is_not_broken_twice(campaign):
    six = [l.text for l in scene_by_id(campaign, "m3_ryan_six_minutes", "ryan").lines]
    text = " ".join(six)
    died = text.index("Ryan Mitchell dies in the corridor")
    assert "He is the first of the three to die. Behind the glass, Emma and Daniel are still alive." in text
    assert died < text.index("has already been told: it is the same moment the door gives way")
    assert six[-1] == "All four are dead. The infected killed them. Voss never raised a hand."
    ryan_lines = [l.text for _, l in all_lines(campaign, "ryan")]
    assert sum(t.startswith("The door gives way.") for t in ryan_lines) == 1
    last = " ".join(l.text for l in scene_by_id(campaign, "m3_ryan_last", "ryan").lines)
    assert last.startswith("A few minutes before the door gave way. Before the notebook fell.")
    assert "There is nowhere to go that is not through them." in last and "no other door" not in last


@pytest.mark.parametrize("lead, where", [("emma", "m3_door_gives_way"), ("ryan", "m3_ryan_six_minutes")])
def test_all_four_are_dead_exactly_once_per_route(campaign, lead, where):
    hits = [sid for sid, l in all_lines(campaign, lead) if l.text == "All four are dead. The infected killed them. "
                                                                      "Voss never raised a hand."]
    assert hits == [where]
    order = ids(campaign.play_order(lead))
    assert order.index(where) < order.index("m3_the_sea")


def test_ryans_last_memory_is_leah_and_she_never_asked(campaign):
    memory = scene_by_id(campaign, "fb_ryan_leah_last", "ryan")
    assert memory.is_flashback and memory.trigger == "final-moment-ryan-leah"
    assert memory.subtitle == "Ryan Mitchell - Leah's flat, four years earlier"
    text = " ".join(l.text for l in memory.lines)
    assert "the doctor or the cleaner" in text and "stethoscope" in text and "nurse" not in text
    assert "She never asked him for anything." in text and "Not to carry on what she started." in text
    leah = " ".join(l.text for l in memory.lines if l.who == "Leah").lower()
    for request in ("promise me", "for me", "carry on", "keep going", "finish"):
        assert request not in leah, request
    assert "One front page was enough. A stranger with a marker pen agreed." in text
    assert memory.transition_out.startswith("The flat is gone. He is back in the corridor")


def test_new_route_text_adds_no_unsupported_dates_or_seasons(campaign):
    route_text = []
    for _, scene in campaign.play_order():
        for line in scene.lines:
            if scene.lead or line.lead:
                route_text.append(line.text)
        if scene.lead:
            route_text += [scene.title, scene.transition_in, scene.transition_out]
    joined = " ".join(route_text)
    for word in ("2045", "2046", "Spring", "spring", "volunteer", "culvert", "car park", "July"):
        assert word not in joined, word


def test_both_endings_close_the_same_way(campaign):
    v3_ending = ["PROJECT EREBOS", "MISSION SUCCESSFUL", "Original Formula Recovered", "Four Subjects Eliminated",
                 "Global Deployment Authorized", "HUMANITY HAS FALLEN.", "Let the new world begin."]
    for lead in ("emma", "ryan"):
        ending = campaign.ending.for_lead(lead)
        texts = [l.text for l in ending.lines]
        assert texts[:7] == v3_ending
        assert texts[-2:] == ["Cut to black.", "THE END."]
        assert "Now he asks what you need." in texts[10]  # the is_it_raining payoff, shared
    emma = [l.text for l in campaign.ending.for_lead("emma").lines]
    assert len(emma) == 13 and emma[10].endswith("Now he asks what you need.")
    ryan = [l.text for l in campaign.ending.for_lead("ryan").lines]
    assert ryan[11:14] == [
        "Sector 6. The rebuilt wall, the row of painted names, the small plaque under the last one.",
        "The man selling flowers sets out his buckets beside the wall. Nobody stops at LEAH MITCHELL today.",
        "Then, like everyone else in the street, he stops, and lifts his head toward a sound too low to hear."]


def test_the_emma_route_finale_text_is_v3(campaign):
    """Emma's finale scenes are shared V3 scenes; only the moved line is now marked as hers."""
    door = scene_by_id(campaign, "m3_door_gives_way")
    assert [l.lead for l in door.lines] == ["", "", "", "emma"]
    assert door.lines[0].text == "Is it raining?" and door.lines[0].who == "Emma"


# ===== PHASE 2: whole campaign, played through the real screens ============================================================
def _play_campaign(lead, limit=6000):
    """Play the whole story as `lead` with the demo player, returning every screen shown (colour codes removed)."""
    from core.bootstrap import new_state_manager
    from core.states import HeadquartersState
    from core.story_states import LeadSelectionState
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from ui.demo import DemoPlayer
    from ui.text_ui import TextUI, render_state

    class Player(DemoPlayer):
        def next_command(self, state):
            if isinstance(state, LeadSelectionState):
                return "1" if lead == "emma" else "2"
            return super().next_command(state)

    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    ui = TextUI(manager, input_fn=lambda p: "", output_fn=lambda text: None)
    player, screens, chosen = Player(), [], None
    for _ in range(limit):
        state = manager.current
        if state is None or manager.should_quit:
            break
        if isinstance(state, HeadquartersState) and manager.story_finished:
            break
        screens.append(re.sub(r"\x1b\[[0-9;]*m", "", render_state(state)))
        if manager.session is not None:
            chosen = manager.session.lead.id
        command = player.next_command(state)
        if command is None:
            break
        ui.handle_command(command)
    return manager, chosen, " ".join(" ".join(screens).split())


@pytest.fixture(scope="module")
def ryan_run():
    return _play_campaign("ryan")


@pytest.fixture(scope="module")
def emma_run():
    return _play_campaign("emma")


def test_a_whole_ryan_campaign_plays_to_the_end(ryan_run):
    manager, chosen, flat = ryan_run
    assert chosen == "ryan" and manager.story_finished
    assert "You play as Ryan." in flat
    # his route's own text is shown, in order, and Emma's is not
    marks = ["Ryan reads the ceiling out of habit.", "Ryan watches her eat it.", "Ryan ties it a seventh time.",
             "Ryan takes the torch and checks the next hinge", "Ryan works out the drop from the north-face vent",
             "Ryan thinks about a bookshelf", "IF WE GET OUT", "[ FLASHBACK ]", "A LITTLE EARLIER",
             "THE CORRIDOR SIDE", "FLASHBACK // RYAN MITCHELL - LEAH'S FLAT, FOUR YEARS EARLIER", "SIX MINUTES",
             "Ryan Mitchell dies in the corridor", "THE SEA", "THE FILE", "Nobody stops at LEAH MITCHELL today.",
             "THE END."]
    positions = [flat.index(m) for m in marks]
    assert positions == sorted(positions), [m for m, p in zip(marks, positions)]
    for start in PERSPECTIVE["emma"].values():
        assert start not in flat
    assert flat.count("All four are dead. The infected killed them. Voss never raised a hand.") == 1


def test_a_whole_emma_campaign_plays_to_the_end(emma_run):
    manager, chosen, flat = emma_run
    assert chosen == "emma" and manager.story_finished
    assert "You play as Emma." in flat
    marks = ["Emma looks at the mugs", "Emma has noticed he touches every wall", "Stage four. Hollowing.",
             "Emma takes her own pulse", "Emma looks him over the way she would a patient in triage",
             "If Noah were in this lift", "THE DOOR GIVES WAY", "All four are dead.", "IF WE GET OUT", "THE SEA",
             "THE FILE", "Now he asks what you need.", "THE END."]
    positions = [flat.index(m) for m in marks]
    assert positions == sorted(positions), [m for m, p in zip(marks, positions)]
    for start in PERSPECTIVE["ryan"].values():
        assert start not in flat
    for ryan_only in ("A LITTLE EARLIER", "LOAD-BEARING", "Six days would be nice", "Nobody stops at LEAH MITCHELL"):
        assert ryan_only not in flat
    assert flat.count("All four are dead. The infected killed them. Voss never raised a hand.") == 1


@pytest.mark.parametrize("run", ["emma_run", "ryan_run"])
def test_both_whole_runs_reveal_the_professor_only_in_the_vault(run, request):
    _, _, flat = request.getfixturevalue(run)
    reveal = flat.index("My name is Alexander Voss")
    assert flat.index("The man who did this is Dr. Alexander Voss.") < reveal  # Rourke names the Director in 3.2
    assert flat.index("I never told you about Leah.") > reveal               # Ryan names her only in the vault


# ===== Phase 2 polish: Leah's speaker tag =================================================================================
def test_leah_has_a_two_letter_speaker_tag_like_everyone_else(campaign):
    from core.bootstrap import new_state_manager
    from persistence.profile import PlayerProfile
    from ui import panels
    assert panels.portrait_tag("Leah") == "[L.M]"
    assert panels.portrait_tag("Ryan") == "[R.M]" and panels.portrait_tag("Emma") == "[E.C]"  # others unchanged
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    for scene_id, lead in (("fb_ryan_leah_last", "ryan"), ("fb_ryan_wall", "emma"), ("fb_ryan_wall", "ryan")):
        pages = _render_all(manager, (scene_by_id(campaign, scene_id, lead),))
        plain = re.sub(r"\x1b\[[0-9;]*m", "", " ".join(pages))
        assert "[L.M] LEAH" in plain and "[L] LEAH" not in plain, scene_id
