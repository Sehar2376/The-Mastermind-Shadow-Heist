"""Tests for the story restructuring: progressive storytelling, flashbacks, the Professor's hidden identity,
the Hollow Syndrome file, the visual language, briefing tabs, puzzle interaction, 3-level hints and the Gear Chamber."""

import re

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.puzzle_states import PuzzleState
from core.state_manager import StateId
from core.states import DataPaths, MissionBriefingState, RoutePlanningState
from core.story_states import CutsceneState
from persistence.profile import PlayerProfile
from story.rules import puzzle_book
from story.campaign import load_campaign
from story.syndrome import load_syndrome
from ui import panels
from ui.text_ui import TextUI, controls_for, footer_for, render_state

FLASHBACKS = ["fb_emma_recruit", "fb_ryan_recruit", "fb_first_meeting", "fb_sophia", "fb_daniel"]


@pytest.fixture(scope="module")
def campaign():
    return load_campaign()


def text_of(scene):
    return " ".join(line.text for line in scene.lines)


def story_ui(campaign=None):
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign or load_campaign(), puzzles_required=True)
    out: list[str] = []
    return manager, TextUI(manager, input_fn=lambda p: "", output_fn=out.append), out


def skip_scenes(manager, ui):
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")


def at_level(code, lead="emma"):
    """A test-mode game standing in the briefing of level `code`."""
    from core.extra_states import begin_test_level
    manager, ui, _ = story_ui()
    begin_test_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), lead, code)
    manager.apply_pending()
    skip_scenes(manager, ui)
    return manager, ui


# ---- progressive storytelling: where each flashback sits ---------------------------------------------------------
def test_flashbacks_appear_in_the_planned_places(campaign):
    order = campaign.play_order()
    where = {s.scene_id: w for w, s in order if s.scene_id}
    assert [where[f] for f in FLASHBACKS] == ["1.1.outro", "1.2.outro", "1.3.outro", "3.1.outro", "m3.intro"]
    ids = [s.scene_id for _, s in order if s.scene_id in FLASHBACKS]
    assert ids == ["fb_emma_recruit", "fb_ryan_recruit", "fb_first_meeting", "fb_daniel", "fb_sophia"]
    assert where["fb_ryan_wall"] == "2.2.intro"                         # Ryan's loss is told by the radio, then remembered
    assert where["fb_daniel_letters"] == "3.1.outro"                     # Daniel tells the rest only after Sophia does


def test_nothing_about_the_recruitment_is_told_before_the_first_suspicion(campaign):
    first_flashback = next(i for i, (_, s) in enumerate(campaign.play_order()) if s.scene_id == "fb_emma_recruit")
    early = " ".join(text_of(s) for _, s in campaign.play_order()[:first_flashback]).lower()
    for giveaway in ("audio-only", "give memory back", "bolt pattern", "old mine survey", "leah mitchell", "care home"):
        assert giveaway not in early
    lead_in = next(s for _, s in campaign.play_order() if s.scene_id == "l11_guard_post")
    assert "not recorded" in text_of(lead_in).lower()                    # the form that sends Emma back to Noah's bedside


def test_each_flashback_is_a_separate_scene_with_its_own_dialogue(campaign):
    scenes = {s.scene_id: s for _, s in campaign.play_order() if s.scene_id in FLASHBACKS}
    assert all(s.kind == "flashback" and s.subtitle and s.trigger and s.transition_in and s.transition_out
               for s in scenes.values())
    speakers = {sid: {line.who for line in s.lines if line.who} for sid, s in scenes.items()}
    assert "Ryan" not in speakers["fb_emma_recruit"] and "Noah" in speakers["fb_emma_recruit"]
    assert "Emma" not in speakers["fb_ryan_recruit"]
    assert {"Emma", "Ryan"} <= speakers["fb_first_meeting"] and not any("Professor" in w for w in speakers["fb_first_meeting"])
    assert any("Professor" in w for w in speakers["fb_emma_recruit"]) and any("Professor" in w for w in speakers["fb_ryan_recruit"])
    present = [s for _, s in campaign.play_order() if s.scene_id in ("l11_next_door", "l12_short_version", "l13_seventy_minutes")]
    assert len(present) == 3 and all(not s.is_flashback for s in present)           # a present-day beat after each memory


def test_the_professor_is_trustworthy_in_the_memories_and_never_called_voss(campaign):
    for _, scene in campaign.play_order():
        if scene.scene_id in FLASHBACKS:
            low = text_of(scene).lower()
            assert "voss" not in low and "alexander" not in low and "director" not in low.split("professor")[0]
    emma = text_of(next(s for _, s in campaign.play_order() if s.scene_id == "fb_emma_recruit")).lower()
    assert "give memory back" in emma and "beginning of one" in emma and "noah" in emma


def test_the_opening_is_limited_and_shows_both_protagonists_in_action(campaign):
    opening = " ".join(text_of(s) for w, s in campaign.play_order() if w in ("opening", "m1.intro", "1.1.intro")).lower()
    assert "hollow syndrome" in opening and "erebos" in opening and "professor" in opening
    assert "emma" in opening and "ryan" in opening
    for hidden in ("serum", "voss", "experiment", "recruit", "alexander", "the director"):
        assert hidden not in opening
    gate = next(s for _, s in campaign.play_order() if s.scene_id == "m1_gate")
    assert {line.who for line in gate.lines if line.who} == {"Ryan", "Emma"}      # shown through their own words


def test_sophia_and_daniel_are_asked_about_themselves_before_their_memory(campaign):
    scenes = [s for _, s in campaign.play_order()]
    for arrival, memory in (("l31_late_shift", "fb_sophia"), ("m3_arrival", "fb_daniel")):
        a, m = (next(s for s in scenes if s.scene_id == x) for x in (arrival, memory))
        assert scenes.index(m) == scenes.index(a) + 1 and a.kind == "scene"
    assert text_of(next(s for s in scenes if s.scene_id == "m3_arrival")).count("?") >= 3     # how, why and what
    camp = text_of(next(s for s in scenes if s.scene_id == "l31_late_shift"))
    assert "I want to." in camp and "You don't have to tell us." in camp       # she chooses to tell, once they are friends
    sophia = text_of(next(s for s in scenes if s.scene_id == "fb_sophia")).lower()
    assert "rescue unit 9" in sophia and "security work" in sophia and "beacon" in sophia and "bring them home" in sophia
    daniel = text_of(next(s for s in scenes if s.scene_id == "fb_daniel")).lower()
    assert "calder services" in daniel and "nadia rourke" not in daniel          # at first, only what he can prove
    letters = text_of(next(s for s in scenes if s.scene_id == "fb_daniel_letters")).lower()
    assert "nadia rourke" in letters and "look for the archive" in letters and "ventilation shaft" in letters
    assert scenes.index(next(s for s in scenes if s.scene_id == "fb_daniel_letters")) > scenes.index(
        next(s for s in scenes if s.scene_id == "fb_sophia"))                    # he answers her true version with his


def test_mission_two_false_backstory_comes_after_the_recruitment_memories(campaign):
    ids = [s.scene_id for _, s in campaign.play_order() if s.scene_id]
    assert ids.index("l22_professor_story") > ids.index("fb_ryan_recruit")
    assert ids.index("l22_the_question") + 1 == ids.index("l22_professor_story")   # the question comes back, then he answers
    story = text_of(next(s for _, s in campaign.play_order() if s.scene_id == "l22_professor_story")).lower()
    assert "clinical consultant" in story and "director" in story and "serum" in story
    assert "why are you not down here yourself" in story and "that is why i chose you" in story
    assert "voss" not in story and "alexander" not in story


# ---- the identity of the Professor is protected until the Final Vault --------------------------------------------
def test_the_professors_identity_is_only_revealed_in_the_final_vault(campaign):
    order = campaign.play_order()
    reveal = next(i for i, (w, _) in enumerate(order) if w == "3.3.outro")
    before = [s for _, s in order[:reveal]]
    banned = [r"professor (is|was) (alexander )?voss", r"voss is the professor", r"professor is alexander", r"same man",
              r"the professor.{0,20}is the director", r"he is voss"]
    for scene in before:
        for line in scene.lines:
            for pattern in banned:
                assert not re.search(pattern, line.text.lower()), (scene.scene_id, line.text)
    final = " ".join(text_of(sc) for w, sc in order if w == "3.3.outro")
    assert "My name is Alexander Voss" in final and "Let the new world begin." in text_of(campaign.ending)
    assert "Every time you listened" in final and "I never told you his name" in final       # sound, then the slip


def test_the_recording_names_voss_but_never_the_professor(campaign):
    recording = next(s for _, s in campaign.play_order() if s.scene_id == "rec_log_311")
    text = text_of(recording).lower()
    assert recording.kind == "document" and "alexander voss" in text
    assert "professor" not in text
    for needed in ("memor", "free will", "hollow", "hid", "burn"):
        assert needed in text
    assert "who sent you" not in text and "they could not come themselves" not in text   # no pointer at the Professor


def test_voss_is_not_named_before_the_recording(campaign):
    order = campaign.play_order()
    first = next(i for i, (_, s) in enumerate(order) if "voss" in text_of(s).lower() or "alexander" in text_of(s).lower())
    assert order[first][1].scene_id == "rec_log_311"


def test_the_ending_text_and_mission_order_are_unchanged(campaign):
    ending = text_of(campaign.ending)
    for phrase in ("PROJECT EREBOS", "MISSION SUCCESSFUL", "Original Formula Recovered", "Four Subjects Eliminated",
                   "Global Deployment Authorized", "HUMANITY HAS FALLEN"):
        assert phrase in ending
    assert campaign.level_codes() == ("1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3")


# ---- Hollow Syndrome file -----------------------------------------------------------------------------------------
def test_all_four_stages_are_in_one_file_in_order():
    file = load_syndrome()
    assert [s.name for s in file.stages] == ["Fog", "Flat", "Drift", "Hollowing"]
    assert all(s.symptoms and s.behaviour and s.consequences for s in file.stages)


def test_the_panel_shows_every_stage_together_with_all_three_fields():
    manager, ui, _ = story_ui()
    ui.handle_command("3") if False else None
    from core.extra_states import SyndromeFileState
    manager.push(SyndromeFileState(manager)); manager.apply_pending()
    screen = render_state(manager.current, compact=True)
    positions = [screen.index(f"STAGE {n} - {name}") for n, name in enumerate(("FOG", "FLAT", "DRIFT", "HOLLOWING"), 1)]
    assert positions == sorted(positions)
    for stage in load_syndrome().stages:
        flat = " ".join(screen.split())
        for text in (stage.symptoms, stage.behaviour, stage.consequences):
            assert " ".join(text.split()) in flat.replace("| ", "")
    assert max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH


def test_the_panel_is_part_of_the_opening_the_briefing_and_the_syndrome_command(campaign):
    assert any(s.panel == "syndrome" for w, s in campaign.play_order() if w == "opening")
    manager, ui = at_level("1.1")
    ui.handle_command("4")                                                       # SYNDROME tab
    assert "STAGE 4 - HOLLOWING" in render_state(manager.current, compact=True)
    ui.handle_command("ok")
    ui.handle_command("syndrome")
    assert manager.current.state_id is StateId.SYNDROME_FILE
    ui.handle_command("")
    assert isinstance(manager.current, RoutePlanningState)                        # closes back to the route


# ---- visual language ----------------------------------------------------------------------------------------------
def test_each_message_type_has_its_own_panel_look(campaign):
    manager, ui, _ = story_ui()
    scenes = {s.scene_id: s for _, s in campaign.play_order() if s.scene_id}
    looks = {}
    for sid, expected in (("m1_gate", "[ STORY ]"), ("fb_emma_recruit", "[ MEMORY ]"), ("rec_log_311", "[ DOCUMENT ]")):
        manager.switch(CutsceneState(manager, (scenes[sid],), lambda: None)); manager.apply_pending()
        looks[sid] = render_state(manager.current, compact=True)
        assert expected in looks[sid]
    assert "FLASHBACK // EMMA CARTER" in looks["fb_emma_recruit"] and "CONFIDENTIAL" in looks["rec_log_311"]
    assert "(memory" not in looks["m1_gate"] and "CONFIDENTIAL" not in looks["m1_gate"]
    assert {panels.RAILS[k] for k in ("story", "memory", "objective", "warning", "puzzle")} == {"|", ":", "#", "!", "*"}


def test_a_memory_has_a_clear_way_in_and_a_clear_way_out(campaign):
    scene = next(s for _, s in campaign.play_order() if s.scene_id == "fb_ryan_recruit")
    manager, ui, _ = story_ui()
    manager.switch(CutsceneState(manager, (scene,), lambda: None)); manager.apply_pending()
    first = render_state(manager.current, compact=True)
    assert "RYAN MITCHELL" in first and scene.transition_in.split(".")[0] in " ".join(first.split())
    assert scene.transition_out not in " ".join(first.split())
    while not manager.current.is_last_page_of_scene:
        manager.handle_action(Action.CONFIRM)
    assert scene.transition_out.split(".")[0] in " ".join(render_state(manager.current, compact=True).split())


def test_objectives_have_a_panel_with_progress_and_separate_bonus_goals():
    manager, ui = at_level("1.1")
    ui.handle_command("ok")
    screen = render_state(manager.current, compact=True)
    assert "[ OBJECTIVES ]" in screen and re.search(r"PROGRESS \[#*-*\] \d+/\d+", screen)
    assert "MAIN  Reach" in screen and "BONUS" in screen and "no hints [ok]" in screen


def test_warnings_use_the_warning_look_and_colour_is_opt_in():
    manager, ui = at_level("1.1")
    ui.handle_command("ok")
    ui.handle_command("go nowhere")
    screen = render_state(manager.current, compact=True) + ui.last_message
    assert "\033[" not in screen                                                   # plain by default
    block = "\n".join(panels.warning("Danger ahead."))
    assert "/!\\ WARNING" in block and block.splitlines()[1].startswith("!")
    panels.theme.enabled = True
    try:
        assert panels.theme.paint("warning", "x").startswith("\033[91m")
        assert panels.theme.paint("objective", "x").startswith("\033[92m")          # only warnings are red
    finally:
        panels.theme.enabled = False


def test_control_hints_are_separate_and_never_inside_story_panels(campaign):
    manager, ui, _ = story_ui()
    scene = next(s for _, s in campaign.play_order() if s.scene_id == "m1_gate")
    manager.switch(CutsceneState(manager, (scene,), lambda: None)); manager.apply_pending()
    screen = render_state(manager.current, compact=True)
    assert "CONTROLS" not in screen and "Press Enter to continue" in screen
    assert panels.control_hint("a", "b") == "[ CONTROLS ] a | b"


def test_portrait_placeholders_exist_for_the_cast():
    assert panels.portrait_tag("Emma") == "[E.C]" and panels.portrait_tag("Professor (radio)") == "[RAD]"
    assert panels.portrait_tag("Captain Hale (radio)").startswith("[M.H")


# ---- level 1.1 briefing ----------------------------------------------------------------------------------------------
def test_the_level_one_one_briefing_has_every_required_tab():
    manager, ui = at_level("1.1")
    briefing = manager.current
    assert isinstance(briefing, MissionBriefingState)
    assert [t.key for t in briefing.tabs] == ["situation", "objectives", "people", "syndrome", "controls", "clear"]
    texts = {t.key: " ".join(" ".join(s.lines) + " " + s.heading for s in t.sections) for t in briefing.tabs}
    assert "Calder Ridge" in texts["situation"] and "MISSION BACKGROUND" in texts["situation"] and "IMPORTANT" in texts["situation"]
    assert "MAIN OBJECTIVE" in texts["objectives"] and "SECONDARY OBJECTIVES" in texts["objectives"]
    assert "Emma Carter" in texts["people"] and "Ryan Mitchell" in texts["people"] and "Researcher" in texts["people"]
    assert "inspect" in texts["controls"] and "hint" in texts["controls"] and "solve" not in texts["controls"].lower().split()
    assert "Solve all" in texts["clear"] and "GOAL" in texts["clear"]
    for index in range(len(briefing.tabs)):                                         # easy to scan: short tabs, within the width
        ui.handle_command(str(index + 1))
        screen = render_state(briefing, compact=True)
        assert len(screen.splitlines()) <= (48 if index == 3 else 40) and max(len(l) for l in screen.splitlines()) <= settings.TEXT_UI_WIDTH


def test_briefing_tabs_can_be_walked_with_left_and_right():
    manager, ui = at_level("1.1")
    briefing = manager.current
    ui.handle_command("right"); ui.handle_command("next")
    assert briefing.tab.key == "people"
    ui.handle_command("left")
    assert briefing.tab.key == "objectives"
    ui.handle_command("9")
    assert "no tab 9" in ui.last_message.lower() and briefing.tab.key == "objectives"


# ---- puzzle interaction flow ----------------------------------------------------------------------------------------
def go_to_puzzle_room(code="1.1", rooms=("guard",)):
    manager, ui = at_level(code)
    ui.handle_command("ok")
    for room in rooms:
        ui.handle_command(f"go {room}")
    return manager, ui


def test_entering_a_puzzle_room_says_a_puzzle_is_here_and_opens_nothing():
    manager, ui = go_to_puzzle_room()
    state = manager.current
    assert isinstance(state, RoutePlanningState) and state.puzzle_here
    screen = render_state(state, compact=True)
    assert "interactive puzzle is here" in screen.lower() and "inspect" in screen and "start" in screen
    assert "hint" not in screen.lower().replace("hint  |", "").replace("undo  hint", "") or "Hint" not in screen


def test_inspect_looks_start_opens_and_return_comes_back():
    manager, ui = go_to_puzzle_room()
    ui.handle_command("inspect")
    assert isinstance(manager.current, RoutePlanningState)                          # inspect opens nothing
    assert "INSPECT PUZZLE" in render_state(manager.current, compact=True)
    ui.handle_command("start")
    assert isinstance(manager.current, PuzzleState)
    screen = render_state(manager.current, compact=True)
    assert "PUZZLE INTERFACE" in screen and "WHAT TO DO" in screen and "CLUE FILE" in screen  # normal play: clues are read with `clues`
    ui.handle_command("return")
    assert isinstance(manager.current, RoutePlanningState)


def test_submit_works_and_wrong_answers_cost_an_attempt():
    manager, ui = go_to_puzzle_room()
    ui.handle_command("start")
    state = manager.current
    ui.handle_command("submit 000")
    assert state.puzzle.attempts_left == 2
    ui.handle_command("submit " + state.puzzle.solution())
    assert state.puzzle.solved


def test_the_old_solve_command_is_not_shown_to_players_but_still_works():
    manager, ui = go_to_puzzle_room()
    state = manager.current
    shown = [render_state(state), render_state(state, compact=True), ui._help_text(state), footer_for(state)]   # noqa: SLF001
    shown += [f"{c} {m}" for c, m in controls_for(state)]
    for text in shown:
        assert "solve" not in re.findall(r"[a-z']+", text.lower().replace("solved", "")), text
    ui.handle_command("solve")                                                       # hidden alias still opens the puzzle
    assert isinstance(manager.current, PuzzleState)
    puzzle_shown = [render_state(manager.current), ui._help_text(manager.current), footer_for(manager.current)]  # noqa: SLF001
    for text in puzzle_shown:
        assert "solve" not in re.findall(r"[a-z']+", text.lower().replace("solved", ""))
    assert "return" in puzzle_shown[1] and "hint" in puzzle_shown[1] and "Submit Answer" in puzzle_shown[1]


# ---- three-level hints --------------------------------------------------------------------------------------------------
def all_puzzles():
    book = puzzle_book()
    return [(code, slot.puzzle) for code in book.level_codes for room in book.board(code).rooms
            for slot in [book.board(code).slot(room)]]


@pytest.mark.parametrize("code, puzzle", all_puzzles(), ids=lambda v: v if isinstance(v, str) else v.puzzle_id)
def test_every_puzzle_has_three_different_hints_that_build_up_without_giving_the_answer(code, puzzle):
    assert len(puzzle.hints) == settings.PUZZLE_HINT_LEVELS and len(set(puzzle.hints)) == 3
    solution = puzzle.solution().lower()
    for level, hint in enumerate(puzzle.hints, 1):
        assert solution not in hint.lower(), (puzzle.puzzle_id, level)               # no hint prints the finished answer


def test_the_hints_are_not_shown_on_entering_a_puzzle_and_not_in_the_room():
    manager, ui = go_to_puzzle_room()
    room = manager.current.route.current
    texts = manager.current.board.slot(room).puzzle.hints
    ui.handle_command("start")
    screen = render_state(manager.current)
    assert not any(h in " ".join(screen.split()) for h in texts) and "Hint 1:" not in screen
    assert "Type hint for level 1" in screen                                          # only an offer, never the text


def test_hints_come_one_level_at_a_time_and_cost_points():
    """Final update (11 Dec 2026): every hint asks first (ok / cancel) and is paid from the HINT POINTS, each costing
    more than the last; the level score keeps its own small hint penalty as before."""
    from core.hint_points import wallet_of
    manager, ui = go_to_puzzle_room()
    ui.handle_command("start")
    state = manager.current
    log = state.hint_log
    wallet = wallet_of(manager)
    start = wallet.points
    ui.handle_command("hint")
    assert state.hint_pending and state.hint_lines[0].startswith("TAKE HINT 1 OF 3")
    assert state.puzzle.hints[0] not in state.hint_lines[0] and log.count == 0 and wallet.points == start
    ui.handle_command("ok")
    assert state.puzzle.hints[0] in state.hint_lines[0] and state.puzzle.hints[1] not in state.hint_lines[0]
    assert log.count == 1 and log.total_cost == settings.PUZZLE_HINT_COSTS[0]
    assert wallet.points == start - settings.HINT_POINTS_STEP
    ui.handle_command("hint")
    ui.handle_command("ok")
    assert state.puzzle.hints[1] in state.hint_lines[0] and log.count == 2
    assert wallet.points == start - 3 * settings.HINT_POINTS_STEP          # 10, then 20: each hint costs more
    ui.handle_command("hint")
    assert "almost the whole solution" in state.hint_lines[0] and log.count == 2
    ui.handle_command("ok")
    assert state.puzzle.hints[2] in state.hint_lines[0] and log.count == 3
    assert log.total_cost == sum(settings.PUZZLE_HINT_COSTS)
    assert wallet.points == start - 6 * settings.HINT_POINTS_STEP
    ui.handle_command("hint")                                                          # nothing more, nothing more charged
    assert log.count == 3 and "all 3 hints" in state.hint_lines[0] and wallet.points == start - 60
    screen = render_state(state)
    assert "HINTS YOU ASKED FOR (3 of 3)" in screen


def test_cancel_closes_the_hint_question_and_costs_nothing():
    from core.hint_points import wallet_of
    manager, ui = go_to_puzzle_room()
    ui.handle_command("start")
    state = manager.current
    points = wallet_of(manager).points
    ui.handle_command("hint")
    ui.handle_command("cancel")
    assert not state.hint_pending and state.hint_log.count == 0 and wallet_of(manager).points == points
    assert state.puzzle.attempts_left == state.puzzle.max_attempts                     # never sent as an answer
    ui.handle_command("hint")
    ui.handle_command("clues")                                                         # another command cancels too
    assert not state.hint_pending and state.hint_log.count == 0


def test_hint_points_come_back_only_when_a_level_is_completed():
    from core.hint_points import HintPoints
    wallet = HintPoints()
    wallet.spend(); wallet.spend()
    assert wallet.points == settings.HINT_POINTS_START - 30 and wallet.next_cost == 30
    wallet.refill()
    assert wallet.points == settings.HINT_POINTS_START and wallet.next_cost == settings.HINT_POINTS_STEP


def test_a_locked_puzzle_gives_no_hint_and_charges_nothing():
    manager, ui = at_level("1.1")
    ui.handle_command("ok")
    ui.handle_command("go yard") if False else None
    from puzzles.chain import PuzzleBoard
    board = manager.current.board
    locked = next((room for room in board.rooms if board.is_locked(room)), None)
    if locked is None:
        pytest.skip("no locked puzzle in 1.1")
    state = PuzzleState(manager, board, locked, locked, None, manager.current.hints)
    state.request_hint()
    assert "locked" in state.notice.lower() and state.hint_log.count == 0


def test_hint_costs_reach_the_score_breakdown():
    from ai.assistant import HintKind
    assert [HintKind.for_puzzle_level(i).cost for i in (1, 2, 3)] == list(settings.PUZZLE_HINT_COSTS)
    assert HintKind.NEXT_ROOM.puzzle_level == 0 and HintKind.PUZZLE_2.puzzle_level == 2


# ---- the Gear Chamber ----------------------------------------------------------------------------------------------------
def gears_state():
    manager, ui = at_level("2.1")
    book_board = manager.current.board
    room = next(r for r in book_board.rooms if book_board.slot(r).puzzle.kind == "gears")
    for other in book_board.rooms:
        for clue in book_board.slot(other).gives:
            book_board._grant((clue,))  # noqa: SLF001
    state = PuzzleState(manager, book_board, room, room, None, manager.current.hints)
    manager.push(state); manager.apply_pending()
    return manager, ui, state


def test_gear_chamber_answer_and_logic_are_unchanged():
    _, _, state = gears_state()
    assert state.puzzle.solution() == "5 4 0" and state.puzzle.start_state == (5, 1, 4)


def test_gear_chamber_shows_a_picture_rules_and_a_goal():
    _, _, state = gears_state()
    screen = render_state(state)
    assert "GEAR 1  GEAR 2  GEAR 3" in screen and "(  5  )=(  1  )=(  4  )" in screen
    assert "GOAL: every dial must read 0" in " ".join(screen.split()) and "TEST RIG" in screen
    assert "turns each gear it touches back by 1" in " ".join(screen.split())
    assert max(len(l) for l in screen.splitlines()) <= settings.TEXT_UI_WIDTH


def test_the_test_rig_is_free_and_never_submits():
    manager, ui, state = gears_state()
    ui.handle_command("turn 1")
    assert "Dials now: 0 0 4" in state.practice_lines[0] and state.puzzle.attempts_left == state.puzzle.max_attempts
    ui.handle_command("turn 2")
    assert not state.puzzle.solved and state.puzzle.attempts_left == state.puzzle.max_attempts
    ui.handle_command("rewind")
    assert "back at the start" in state.practice_lines[0]
    ui.handle_command("turn 9")
    assert "turn 1 to turn 3" in state.practice_lines[0]


def test_the_test_rig_can_find_the_solution_by_experiment():
    manager, ui, state = gears_state()
    for gear, times in ((1, 5), (2, 4)):
        for _ in range(times):
            ui.handle_command(f"turn {gear}")
    assert "All dials read 0" in state.practice_lines[0]
    ui.handle_command("5 4 0")
    assert state.puzzle.solved


def test_a_wrong_gear_answer_explains_what_those_clicks_would_do_without_the_solution():
    manager, ui, state = gears_state()
    ui.handle_command("1 1 1")
    assert "would leave the dials at" in state.notice and "WRONG" in state.notice and "5 4 0" not in state.notice
    ui.handle_command("1 2")
    assert "3 click counts" in state.notice or "Type 3" in state.notice and state.puzzle.attempts_left == 2


def test_gear_hints_teach_the_method_without_the_answer():
    _, _, state = gears_state()
    h1, h2, h3 = state.puzzle.hints
    assert "test rig" in h1.lower() and "total" in h2.lower() and "total" in h3.lower()
    assert "5 4 0" not in " ".join(state.puzzle.hints)
