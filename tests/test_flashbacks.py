"""Progressive storytelling: the four character flashbacks, when they play, what they show and what they must not."""

import json
import re

import pytest

import settings
from core.bootstrap import new_state_manager
from core.errors import CampaignDataError
from core.story_states import CutsceneState
from persistence.profile import PlayerProfile
from story.campaign import Line, Scene, _scene, _scenes, load_campaign
from story.session import CampaignSession
from ui.text_ui import TextUI, render_state

FLASHBACK_LEVELS = ("1.3", "2.3")  # the level whose finish plays a mission outro or the next mission's intro


@pytest.fixture(scope="module")
def campaign():
    return load_campaign()


def flashbacks(scenes):
    return [scene for scene in scenes if scene is not None and scene.is_flashback]


def all_story_scenes(campaign):
    out = [campaign.opening, campaign.ending]
    for mission in campaign.missions:
        out += [mission.intro, mission.outro, *mission.intro_then, *mission.outro_then]
        for level in mission.levels:
            out += [level.intro, level.outro, *level.intro_then, *level.outro_then]
    return [scene for scene in out if scene is not None]


def spoken(scene, who):
    return [line.text for line in scene.lines if line.who == who]


def route(scenes, lead):
    """The scenes as one route sees them (Story V4: some scenes and lines belong to Emma's or Ryan's route only)."""
    return [seen for seen in (scene.for_lead(lead) for scene in scenes if scene is not None) if seen is not None]


def text_of(scenes):
    return " ".join(line.text for scene in scenes for line in scene.playable_lines())


# ----- the scene model ------------------------------------------------------------------------------------------
def memory(**changes):
    data = {"kind": "flashback", "title": "T", "subtitle": "Someone - long ago", "trigger": "why",
            "transition_in": "Into the memory.", "transition_out": "Back to now.", "lines": ["A line."]}
    data.update(changes)
    return data


def test_a_flashback_scene_is_read_with_its_trigger_and_transitions() -> None:
    scene = _scene({"x": memory()}, "x", "test")
    assert scene.is_flashback and scene.subtitle == "Someone - long ago" and scene.trigger == "why"
    assert [line.text for line in scene.playable_lines()] == ["Into the memory.", "A line.", "Back to now."]


def test_an_ordinary_scene_has_no_transitions_and_plays_its_own_lines() -> None:
    scene = _scene({"x": {"title": "T", "lines": ["A line."]}}, "x", "test")
    assert not scene.is_flashback and scene.playable_lines() == scene.lines


@pytest.mark.parametrize("change", [{"subtitle": None}, {"trigger": None}, {"transition_in": None}, {"transition_out": None},
                                    {"transition_in": " "}, {"kind": "dream"}])
def test_a_flashback_needs_every_part(change) -> None:
    data = memory(**change)
    data = {k: v for k, v in data.items() if v is not None}
    with pytest.raises(CampaignDataError):
        _scene({"x": data}, "x", "test")


def test_an_ordinary_scene_cannot_carry_memory_fields() -> None:
    with pytest.raises(CampaignDataError, match="flashback only"):
        _scene({"x": {"title": "T", "lines": ["A line."], "trigger": "why"}}, "x", "test")


@pytest.mark.parametrize("raw", ["text", [], [memory()] * 17, [5]])  # Story V4: the limit is 16
def test_a_then_list_must_be_a_short_list_of_scenes(raw) -> None:
    with pytest.raises(CampaignDataError):
        _scenes({"intro_then": raw}, "intro_then", "test")


def test_a_missing_then_list_is_empty() -> None:
    assert _scenes({}, "intro_then", "test") == ()


def test_lead_placeholder_is_filled_in_transitions_too(campaign) -> None:
    session = CampaignSession(campaign, "ryan")
    scene = Scene("T", (Line("", "x"),), "flashback", "S", "t", "{lead} remembers.", "{lead} wakes.")
    filled = session._fill(scene)[0]
    assert filled.transition_in == "Ryan remembers." and filled.transition_out == "Ryan wakes."


# ----- where the four memories are, and nowhere else --------------------------------------------------------------
def test_there_are_four_introductory_memories_and_four_closing_callbacks(campaign) -> None:
    m1, m2, m3 = campaign.missions
    assert [s.subtitle for level in m1.levels for s in flashbacks(level.outro_then)] == [
        "Emma Carter - fourteen days earlier", "Ryan Mitchell - twelve days earlier",
        "Emma Carter and Ryan Mitchell - the night of the descent"]
    assert not flashbacks(m1.outro_then)                                   # mission 1 ends on the suspicion, not on memories
    assert not flashbacks(m2.intro_then)                                   # Sophia keeps her story to herself at first
    assert [s.subtitle for s in flashbacks(m2.levels[1].intro_then)] == ["Ryan Mitchell - Sector 6, three years earlier"]
    assert [s.subtitle for s in flashbacks(m3.intro_then)] == ["Daniel Hayes - four years earlier"]
    assert [s.subtitle for s in flashbacks(m3.levels[0].outro_then)] == ["Sophia Reed - January 2048",
                                                                         "Daniel Hayes - three months after the invoice"]
    assert [s.title for s in flashbacks(route(m3.outro_then, "emma"))] == ["Ten Minutes", "The Drawing", "The Month I Waited",
                                                                          "The Kindest Voice", "If We Get Out"]
    # Story V4: Ryan's route adds one memory of Leah after the shared camp memory
    assert [s.title for s in flashbacks(route(m3.outro_then, "ryan"))] == ["Ten Minutes", "The Drawing", "The Month I Waited",
                                                                          "The Kindest Voice", "If We Get Out", "Load-Bearing"]
    assert len(flashbacks(route(all_story_scenes(campaign), "emma"))) == 12
    assert len(flashbacks(route(all_story_scenes(campaign), "ryan"))) == 13


def test_only_two_levels_hold_a_memory_and_never_the_opening_or_ending(campaign) -> None:
    """Memories are spread through the levels, one at a time, so the player is never handed them all at once."""
    assert not campaign.opening.is_flashback and not campaign.ending.is_flashback
    holders = [f"{mi + 1}.{li + 1}" for mi, mission in enumerate(campaign.missions) for li, level in enumerate(mission.levels)
               if flashbacks([level.intro, level.outro, *level.intro_then, *level.outro_then])]
    assert holders == ["1.1", "1.2", "1.3", "2.2", "3.1"]
    shared = ["the-clipboard", "the-crack", "rule-two", "sophia-snaps", "meeting-daniel", "the-badge", "the-true-version",
              "final-moment-sophia", "final-moment-ryan", "final-moment-daniel", "final-moment-emma", "the-notebook-falls"]
    assert sorted(s.trigger for s in flashbacks(route(all_story_scenes(campaign), "emma"))) == sorted(shared)
    assert sorted(s.trigger for s in flashbacks(route(all_story_scenes(campaign), "ryan"))) == sorted(
        [*shared, "final-moment-ryan-leah"])                              # Story V4: Ryan's last memory, his route only


def test_every_flashback_sits_between_two_present_day_scenes(campaign) -> None:
    m1, m2, m3 = campaign.missions
    for lead_in, then in ((m1.outro, m1.outro_then), (m2.intro, m2.intro_then), (m3.intro, m3.intro_then),
                          (m3.outro, m3.outro_then), (m2.levels[1].intro, m2.levels[1].intro_then),
                          (m3.levels[0].outro, m3.levels[0].outro_then)):
        sequence = [lead_in, *then]
        assert not sequence[0].is_flashback and not sequence[-1].is_flashback
        for index, scene in enumerate(sequence):
            if scene.is_flashback:
                assert not sequence[index - 1].is_flashback and not sequence[index + 1].is_flashback


def test_the_lead_in_scenes_ask_the_questions_that_trigger_each_memory(campaign) -> None:
    m1, m2, m3 = campaign.missions
    l11, l12, l13 = m1.levels
    assert "not recorded" in text_of([l11.outro_then[0]])                 # the roster that looks like Noah's form
    assert "crack" in text_of([l12.outro])                                # the wall Ryan cannot leave alone
    assert "Rule two" in text_of([l13.outro])                             # the granola bar from the lay-by
    suspicion = text_of([m1.outro])
    assert "He was right about the lift" in suspicion and "Then we ask him" in suspicion
    sophia = text_of([m2.intro])
    for beat in ("They follow noise", "Three shots", "Who are you?", "That is all you need to know.", "I don't know you."):
        assert beat in sophia                                       # she saves them first, and explains nothing
    assert "there is something we need to ask you" in sophia      # the question the corridor interrupts
    daniel = text_of([m3.intro])
    for question in ("How long have you been in here?", "How did you even get in?", "What are you after?"):
        assert question in daniel


# ----- timing, through the session --------------------------------------------------------------------------------
def play_levels(campaign, count, lead="emma"):
    session = CampaignSession(campaign, lead)
    steps = [session.opening_scenes()]
    for _ in range(count):
        steps.append(session.finish_level(90, "Mastermind", 15, 0).scenes)
    return session, steps


def test_nothing_is_remembered_before_the_first_suspicion(campaign) -> None:
    """The opening has no memory; then each level of mission 1 gives exactly one."""
    _, steps = play_levels(campaign, 3)
    assert not flashbacks(steps[0])
    assert [len(flashbacks(step)) for step in steps[1:4]] == [1, 1, 1]
    assert [flashbacks(step)[0].subtitle.split(" - ")[0] for step in steps[1:4]] == [
        "Emma Carter", "Ryan Mitchell", "Emma Carter and Ryan Mitchell"]


def test_emma_then_ryan_remember_when_level_1_3_ends(campaign) -> None:
    session, steps = play_levels(campaign, 3)
    titles = [scene.title for scene in steps[3]]
    assert titles[:6] == ["The Last Granola Bar", "The Lay-by", "Seventy Minutes", "The Service Lift", "Going Down",
                          "MISSION 01 COMPLETED"]
    assert [scene.title for scene in steps[1]][:4] == ["Inside", "The Guard Post", "The Message", "The Next Door"]
    assert [scene.title for scene in steps[2]][:3] == ["The Crack", "The Wall", "The Short Version"]


def test_sophia_remembers_right_after_she_appears_and_not_before(campaign) -> None:
    session, steps = play_levels(campaign, 3)
    titles = [scene.title for scene in steps[3]]
    assert titles[-2:] == ["A New Teammate", "The Corridor"]         # she arrives with no memory attached
    earlier = text_of([scene for step in steps[:3] for scene in step]) + text_of([campaign.missions[0].outro])
    assert "sophia" not in earlier.lower()


def test_sophia_remembers_unit_9_only_when_daniel_hands_her_the_badge(campaign) -> None:
    session, steps = play_levels(campaign, 7)       # the end of 3.1
    titles = [scene.title for scene in steps[7]]
    assert titles[:5] == ["The Camp", "Unit 9", "The True Version", "The Letters", "Late Shift"]
    camp = text_of([steps[7][0]])
    assert "CAPT. M. HALE" in camp and "ASH" in camp and "I want to." in camp


def test_daniel_remembers_right_after_he_appears_and_not_before(campaign) -> None:
    session, steps = play_levels(campaign, 6)
    titles = [scene.title for scene in steps[6]]
    assert titles[-3:] == ["The Fourth Member", "The Invoice", "Rations"]
    before_daniel = [scene for step in steps[:6] for scene in step]
    assert "daniel" not in text_of(before_daniel).lower()


def test_the_professors_false_backstory_comes_after_both_recruitment_memories(campaign) -> None:
    m1, m2, _ = campaign.missions
    assert sum(len(flashbacks(level.outro_then)) for level in m1.levels) == 3  # both recruitments and the first meeting
    level = m2.levels[1]                                                       # mission 2, level 2.2
    assert level.outro.title == "The Question"                                 # something brings the question back
    story = level.outro_then[0]
    assert story.title == "The Professor's Story"
    assert "clinical consultant" in text_of([story])
    assert level.outro_then[1].title == "The Quiet Room"                       # and afterwards they sit down together


def test_the_motivations_stay_hidden_until_the_first_memory(campaign) -> None:
    """Noah, Leah and the wall are Emma's and Ryan's reasons; the player learns them in the memories."""
    visible = [campaign.opening, campaign.missions[0].intro]
    visible += [campaign.missions[0].levels[0].intro]
    text = text_of(visible)
    for level in ("1_1", "1_2", "1_3"):
        text += " " + " ".join(s for s in strings(json.loads((settings.STORY_DIR / f"level_{level}.json").read_text(encoding="utf-8"))))
    puzzles = json.loads((settings.PUZZLE_FILE).read_text(encoding="utf-8"))["levels"]
    for code in ("1.1", "1.2", "1.3"):
        text += " " + " ".join(strings(puzzles[code]))
    for person in campaign.roster.specialists[:2]:
        text += " " + person.bio
    lowered = text.lower()
    for word in ("noah", "leah", "brother", "sister", "sector 6", "care home", "quarantine wall"):
        assert word not in lowered, word


def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


# ----- what each memory shows ------------------------------------------------------------------------------------------
def memory_by_name(campaign, name):
    """The INTRODUCTORY memory of a character (the first flashback with their name that is not a closing callback)."""
    return next(s for s in flashbacks(all_story_scenes(campaign)) if s.subtitle.startswith(name)
                and not s.trigger.startswith("final-moment"))


def callback_by_name(campaign, name):
    """The closing callback of a character (the one in the finale)."""
    return next(s for s in flashbacks(campaign.missions[2].outro_then) if s.subtitle.startswith(name))


def test_emmas_memory_shows_how_she_was_contacted_what_she_was_offered_and_why_she_said_yes(campaign) -> None:
    scene = memory_by_name(campaign, "Emma")
    text = text_of([scene])
    assert "care home" in text and "audio-only" in text                              # how he first contacted her
    assert "give memory back" in text and "the beginning of one" in text            # what he told her: a cure, carefully
    assert "My brother is in Drift" in text and "Noah" in text                       # her own motive
    assert "does not ask for money" in text and "Tomorrow. Tell me where." in text   # why she trusted him, and her answer
    assert spoken(scene, "Professor") and not spoken(scene, "Ryan")


def test_ryans_memory_is_a_different_scene_with_a_different_reason(campaign) -> None:
    emma, ryan = memory_by_name(campaign, "Emma"), memory_by_name(campaign, "Ryan")
    text = text_of([ryan])
    assert "Sector 6" in text and "LEAH" not in text                                 # the wall, but not yet who he lost
    wall = text_of(flashbacks(campaign.missions[1].levels[1].intro_then))
    assert "LEAH MITCHELL" in wall and "page four" in wall and "Forty-one people" in wall
    assert "a doctor" in wall and "concrete" in wall and "steel" not in wall           # Story V4: Leah is a doctor
    assert "bolt pattern" in text and "footnote" in text                             # he verified the claim like an engineer
    assert "Send me the coordinates" in text                                          # why and how he joined
    assert "care home" not in text and "Noah" not in text
    shared = set(spoken(emma, "Professor")) & set(spoken(ryan, "Professor"))
    assert shared == set()                                                           # no line is reused
    for scene in (emma, ryan):                                                       # but both carry the same quiet seed
        assert any("I left before the worst of it." in line for line in spoken(scene, "Professor"))


def test_sophias_memory_is_her_background_the_operation_and_why_she_came(campaign) -> None:
    text = text_of([memory_by_name(campaign, "Sophia")])
    assert "Northern Rescue Unit 9" in text and "overwatch" in text                   # background
    assert "beacon woke up" in text and "Ash, answer me" in text                      # what happened
    assert "A mine collapse, they say" in text                                        # the cover-up
    assert "she follows the beacon records" in text                                   # how she found her way here
    assert "bring them home" in text                                                  # why she continues


def test_daniels_memory_is_the_invoice_the_source_and_why_he_came(campaign) -> None:
    scene = memory_by_name(campaign, "Daniel")
    text = text_of([scene])
    assert "Calder Services" in text and "kept breathing" in text                    # what he tells strangers: the money
    assert "Rourke" not in text                                                      # the source is kept back
    letters = next(s for s in flashbacks(all_story_scenes(campaign)) if s.scene_id == "fb_daniel_letters")
    later = text_of([letters])
    assert "Dr. Nadia Rourke" in later and "look for the archive" in later           # told only once trust is earned
    assert "ventilation shaft" in later and "who kept paying for the air" in later
    assert not spoken(scene, "Professor") and not spoken(letters, "Professor")


def test_the_professor_says_hales_name_before_anyone_tells_him(campaign) -> None:
    """A fair-play slip: Sophia never names Hale on her first night, yet the radio does. She says so in the vault."""
    m2 = campaign.missions[1]
    present = [m2.intro, *m2.intro_then]
    assert not any("Hale" in t for scene in present for t in spoken(scene, "Sophia"))
    assert any("Captain Hale" in t for scene in present for t in spoken(scene, "Professor (radio)"))
    vault = campaign.missions[2].levels[2].outro.lines
    assert any(l.who == "Sophia" and "I never told you his name" in l.text for l in vault)


def test_the_professor_in_the_memories_is_kind_and_says_nothing_that_gives_him_away(campaign) -> None:
    for name in ("Emma", "Ryan"):
        scene = memory_by_name(campaign, name)
        said = " ".join(spoken(scene, "Professor")).lower()
        for word in ("voss", "director", "serum", "alexander", "formula", "obey", "control"):
            assert word not in said, (name, word)
        assert "take your time" in said  # his habit: both memories carry it
        assert "left before the worst of it" in said


def test_a_careful_player_can_catch_the_inconsistency_in_mission_2(campaign) -> None:
    text = text_of(campaign.missions[1].levels[1].outro_then[:1])
    assert "You told me you left before the worst of it." in text
    assert "Samuel called me back" in text and "I left that part out" in text


def test_no_memory_names_voss_or_the_professors_identity(campaign) -> None:
    for scene in flashbacks(all_story_scenes(campaign)):
        text = text_of([scene]).lower()
        assert "voss" not in text and "alexander" not in text


def test_the_confrontation_is_recognised_by_sound_then_face_then_voice(campaign) -> None:
    lines = campaign.missions[2].levels[2].outro.lines
    first = next(l for l in lines if l.who == "Emma")
    assert "Every time you listened" in first.text                          # the two taps she heard on every call
    narration = " ".join(l.text for l in lines[:6] if not l.who)
    assert "two soft taps" in narration and "uncut" in narration and "The same face" in narration
    assert any("without the static" in l.text for l in lines[:8])


# ----- how a memory looks on the text screen ---------------------------------------------------------------------------
def collect_pages(campaign, lead="emma"):
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    session = CampaignSession(campaign, lead)
    scenes = session.opening_scenes()[:1] + tuple(campaign.missions[0].levels[0].outro_then[:2])
    state = CutsceneState(manager, scenes, lambda: None)
    pages = []
    while True:
        pages.append(render_state(state))
        if state._index >= len(state._pages) - 1:
            return state, pages
        state.handle_action(__import__("core.events", fromlist=["Action"]).Action.CONFIRM)


def test_a_memory_page_has_its_own_frame_and_names_who_remembers(campaign) -> None:
    _, pages = collect_pages(campaign)
    memory_pages = [page for page in pages if "FLASHBACK //" in page]
    assert memory_pages and "FLASHBACK // EMMA CARTER - FOURTEEN DAYS EARLIER" in memory_pages[0]
    assert "~" * 20 in memory_pages[0] and "MEMORY IN PROGRESS..." in memory_pages[0]
    assert "CLASSIFIED RECORD" not in memory_pages[0]
    ordinary = [page for page in pages if "FLASHBACK //" not in page]
    assert all("CLASSIFIED RECORD //" in page and "TRANSMISSION IN PROGRESS" in page for page in ordinary)


def test_the_way_into_and_out_of_a_memory_is_shown(campaign) -> None:
    _, pages = collect_pages(campaign)
    text = " ".join(" ".join(pages).split())
    assert "~ The clipboard is cold in her hand." in text and "calling her name from the next door. ~" in text


def test_memory_pages_fit_the_screen_width(campaign) -> None:
    _, pages = collect_pages(campaign)
    assert all(len(line) <= settings.TEXT_UI_WIDTH for page in pages for line in page.splitlines())


def test_a_memory_takes_no_record_number(campaign) -> None:
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    ordinary = Scene("One", (Line("", "a"),))
    scenes = (ordinary, memory_scene(), Scene("Two", (Line("", "b"),)))
    state = CutsceneState(manager, scenes, lambda: None)
    numbers = []
    for _ in range(len(state._pages)):
        numbers.append(state.record_number)
        state.handle_action(__import__("core.events", fromlist=["Action"]).Action.CONFIRM)
    assert numbers[0] == 1 and numbers[-1] == 2 and 0 in numbers


def memory_scene():
    return Scene("Memory", (Line("", "x"),), "flashback", "Someone", "why", "In.", "Out.")


# ----- the whole story, end to end ---------------------------------------------------------------------------------------
def test_the_whole_story_shows_the_memories_in_order_and_never_before_their_moment(capsys) -> None:
    import main
    assert main.main(["--demo", "--no-log"]) == 0
    out = capsys.readouterr().out
    flat = " ".join(out.split())
    marks = {name: flat.index(f"FLASHBACK // {name}") for name in ("EMMA CARTER", "RYAN MITCHELL", "SOPHIA REED", "DANIEL HAYES")}
    assert flat.index("LEVEL 1.1 - PLAN YOUR ROUTE") < marks["EMMA CARTER"] < flat.index("LEVEL 1.2 - PLAN YOUR ROUTE")
    assert flat.index("LEVEL 1.2 - PLAN YOUR ROUTE") < marks["RYAN MITCHELL"] < flat.index("LEVEL 1.3 - PLAN YOUR ROUTE")
    assert flat.index("LEVEL 1.3 - PLAN YOUR ROUTE") < flat.index("FLASHBACK // EMMA CARTER AND RYAN MITCHELL") < flat.index(
        "MISSION 01 COMPLETED")
    assert flat.index("LEVEL 3.1 - PLAN YOUR ROUTE") < marks["SOPHIA REED"] < flat.index("LEVEL 3.2 - PLAN YOUR ROUTE")
    assert flat.index("LEVEL 2.2 - PLAN YOUR ROUTE") > flat.index("FLASHBACK // RYAN MITCHELL - SECTOR 6, THREE YEARS")
    assert flat.index("MISSION 03 - THE TRUTH BEHIND EREBOS") < marks["DANIEL HAYES"] < flat.index("LEVEL 3.1 - PLAN YOUR ROUTE")
    assert flat.count("FLASHBACK //") >= 4
    assert flat.index("The Professor's Story".upper()) > marks["RYAN MITCHELL"]            # the lie follows the memories
    assert flat.count("I am Alexander Voss") + flat.count("My name is Alexander Voss") >= 1
    assert flat.index("My name is Alexander Voss") > flat.index("LEVEL 3.3 - PLAN YOUR ROUTE")
    assert "THE END." in flat


def test_the_name_voss_first_appears_in_the_recording_in_the_whole_run(capsys) -> None:
    import main
    assert main.main(["--demo", "--no-log"]) == 0
    flat = " ".join(capsys.readouterr().out.split())
    first = flat.lower().index("voss")
    assert first > flat.index("LEVEL 3.2 - PLAN YOUR ROUTE")


def test_the_confrontation_matches_what_ryan_really_told_the_professor(campaign) -> None:
    """In his memory Ryan never speaks of Leah to the Professor, so in the vault he can say so, and Voss still knows."""
    ryan = memory_by_name(campaign, "Ryan")
    assert not [line for line in spoken(ryan, "Ryan") if "Leah" in line]
    assert not [line for line in spoken(ryan, "Professor") if "Leah" in line]
    lines = campaign.missions[2].levels[2].outro.lines
    assert any(l.who == "Ryan" and "I never told you about Leah" in l.text and "I never told anyone" in l.text for l in lines)
    told = text_of([campaign.missions[1].levels[1].intro])                    # yet the radio told Emma and Sophia
    assert "His sister lived on the other side of it" in told
    assert any(l.who == "Voss" and "names painted on your wall" in l.text and "Sector 6" in l.text for l in lines)


# ----- the four closing callbacks ---------------------------------------------------------------------------------------
def earlier_text(campaign) -> str:
    """Everything the player has seen before the finale: all scenes but the finale and the ending, the puzzle and level text."""
    m1, m2, m3 = campaign.missions
    scenes = [campaign.opening]
    for mission in (m1, m2):
        scenes += [mission.intro, mission.outro, *mission.intro_then, *mission.outro_then]
        for level in mission.levels:
            scenes += [level.intro, level.outro, *level.intro_then, *level.outro_then]
    scenes += [m3.intro, *m3.intro_then]
    for level in m3.levels:
        scenes += [level.intro, level.outro, *level.intro_then, *(level.outro_then if level is not m3.levels[-1] else ())]
    return " ".join(text_of([s]) for s in scenes if s is not None)


def test_the_finale_plays_the_deaths_in_order_with_a_memory_at_each_one(campaign) -> None:
    m3 = campaign.missions[2]
    sequence = route([m3.outro, *m3.outro_then], "emma")                  # Emma's route: the V3 finale, unchanged
    assert [s.title for s in sequence] == ["The Release", "Ten Minutes", "Holding the Door", "The Drawing", "The Wheel",
                                           "The Month I Waited", "The Notebook", "The Kindest Voice", "The Door Gives Way",
                                           "If We Get Out", "The Sea", "The File"]
    assert [s.subtitle.split(" - ")[0] for s in sequence if s.is_flashback] == ["Sophia Reed", "Ryan Mitchell", "Daniel Hayes",
                                                                                "Emma Carter", "The four of them"]
    ryan = route([m3.outro, *m3.outro_then], "ryan")                      # Ryan's route: the cut-back after the camp memory
    assert [s.title for s in ryan] == ["The Release", "Ten Minutes", "Holding the Door", "The Drawing", "The Wheel",
                                       "The Month I Waited", "The Notebook", "The Kindest Voice", "The Door Gives Way",
                                       "If We Get Out", "A LITTLE EARLIER", "The Corridor Side", "Load-Bearing", "Six Minutes",
                                       "The Sea", "The File"]
    assert not campaign.ending.is_flashback


@pytest.mark.parametrize("name", ["Sophia", "Ryan", "Daniel", "Emma"])
def test_every_callback_only_replays_lines_the_player_has_already_heard(campaign, name) -> None:
    """No new backstory in the ending: every quoted line of someone else is a line from an earlier scene."""
    earlier = " ".join(earlier_text(campaign).split())
    scene = callback_by_name(campaign, name)
    own = {"Sophia": {"Sophia"}, "Ryan": {"Ryan"}, "Daniel": {"Daniel"}, "Emma": {"Emma"}}[name]
    quoted = [line for line in scene.lines if line.who and line.who not in own]
    assert quoted
    for line in quoted:
        assert " ".join(line.text.split()) in earlier, (name, line.text)


@pytest.mark.parametrize("name, remembered", [
    ("Sophia", "I don't take that one."),
    ("Ryan", "That's not possible. That's... in a footnote."),
    ("Daniel", "I waited."),
    ("Emma", "Tomorrow. Tell me where."),
])
def test_each_callback_also_repeats_a_line_of_the_character_themself(campaign, name, remembered) -> None:
    earlier = " ".join(earlier_text(campaign).split())
    assert remembered in earlier
    assert any(remembered in line.text for line in callback_by_name(campaign, name).lines + memory_by_name(campaign, name).lines)


def test_each_callback_is_short(campaign) -> None:
    for scene in flashbacks(campaign.missions[2].outro_then):
        if not scene.trigger.startswith("final-moment"):
            continue                                       # the last memory is the whole conversation, on purpose
        if scene.scene_id == "fb_ryan_leah_last":
            continue                                       # Story V4: Ryan's approved last memory (Leah) is a full scene
        assert len(scene.lines) <= 9
        assert len([line for line in scene.lines if line.who]) <= 6
        assert sum(len(line.text) for line in scene.lines) < 1100


def test_the_four_callbacks_carry_four_different_feelings(campaign) -> None:
    emma = text_of([callback_by_name(campaign, "Emma")]).lower()
    ryan = text_of([callback_by_name(campaign, "Ryan")]).lower()
    sophia = text_of([callback_by_name(campaign, "Sophia")]).lower()
    daniel = text_of([callback_by_name(campaign, "Daniel")]).lower()
    assert "the way a lock hears a key" in emma and "exactly where to put its hand" in emma           # betrayed
    assert "a pair of hands" in ryan and "grateful" in ryan and "made to match" in ryan              # used
    assert "hale. ortiz. pike." in sophia and "counting ever since" in sophia                         # the weight of her team
    assert "on time" in daniel and "he waited" in daniel.replace("i waited", "he waited")           # regret
    for word in ("lock hears a key", "a pair of hands", "counting ever since", "on time"):
        assert [word in text for text in (emma, ryan, sophia, daniel)].count(True) == 1                # no shared feeling lines


def test_the_callbacks_do_not_name_voss_or_explain_anything_new(campaign) -> None:
    for scene in flashbacks(campaign.missions[2].outro_then):
        text = text_of([scene]).lower()
        assert "voss" not in text and "alexander" not in text and "serum" not in text and "formula" not in text


def test_the_file_scene_reduces_the_four_people_to_subject_numbers(campaign) -> None:
    m3 = campaign.missions[2]
    last = m3.outro_then[-1]
    text = text_of([last])
    assert last.title == "The File" and not last.is_flashback
    for number in ("Subject 41-A", "Subject 41-B", "Subject 41-C", "Subject 41-D"):
        assert number in text
    assert "He knew their names" in text
    for name in ("Emma", "Ryan", "Sophia", "Daniel"):
        assert name not in text                                    # the file has numbers; the player has the names
    assert [s.title for s in m3.outro_then][-1] == "The File"      # and the ending screen follows straight after


def test_the_ending_screen_follows_the_file(campaign) -> None:
    session = CampaignSession(campaign, "emma")
    for _ in range(9):
        step = session.finish_level(90, "Mastermind", 15, 0)
    titles = [scene.title for scene in step.scenes]
    assert titles[-2:] == ["The File", "Project Erebos"] and step.finished
    assert text_of([step.scenes[-1]]).count("Four Subjects Eliminated") == 1


def test_the_whole_run_shows_eight_memories_and_the_callbacks_only_after_the_confrontation(capsys) -> None:
    import main
    assert main.main(["--demo", "--no-log"]) == 0
    flat = " ".join(capsys.readouterr().out.split())
    reveal = flat.index("My name is Alexander Voss")
    for name in ("SOPHIA REED - THE RADIO VAN", "RYAN MITCHELL - SECTOR 6, AFTER MIDNIGHT", "DANIEL HAYES - THE NEWSROOM",
                 "EMMA CARTER - THE CORRIDOR BY THE VENDING MACHINE"):
        assert flat.index(f"FLASHBACK // {name}") > reveal
    order = [flat.index(f"FLASHBACK // {name}") for name in ("SOPHIA REED - THE RADIO VAN", "RYAN MITCHELL - SECTOR 6, AFTER",
                                                            "DANIEL HAYES - THE NEWSROOM", "EMMA CARTER - THE CORRIDOR")]
    assert order == sorted(order)
    assert flat.index("THE FILE") < flat.index("HUMANITY HAS FALLEN.") < flat.index("Let the new world begin")
    assert flat.count("FLASHBACK //") >= 8


def test_no_cutscene_page_is_a_single_closing_line(campaign) -> None:
    from core.story_states import _paginate
    scenes = [scene for mission in campaign.missions for scene in (mission.intro, mission.outro, *mission.intro_then, *mission.outro_then)
              if scene is not None]
    for scene in scenes:
        pages = _paginate(scene.playable_lines())
        if len(pages) > 1:
            assert len(pages[-1]) >= 2, scene.title


def test_a_short_scene_with_one_line_too_many_stays_on_one_page() -> None:
    from core.story_states import _paginate
    seven_short_lines = tuple(Line("", f"Line {n}.") for n in range(7))
    assert [len(page) for page in _paginate(seven_short_lines)] == [7]
    seven_long_lines = tuple(Line("", "x" * 200) for _ in range(7))
    assert [len(page) for page in _paginate(seven_long_lines)] == [3, 4]   # long lines still split, and the end is not orphaned
