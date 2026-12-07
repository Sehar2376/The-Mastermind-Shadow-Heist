"""Tests for the first-run experience: welcome, the guide for a new player, one-time tips, the short
footer, the map that opens once, and the profile that remembers all of it.

The rule behind all of them: tell the player something ONCE, then get out of the way.
"""

import json

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.state_manager import StateId
from core.states import DataPaths, RoutePlanningState
from persistence.profile import PlayerProfile
from ui.text_ui import TextUI, footer_for, render_state


def start(profile: PlayerProfile | None = None, mission: int = 1, intro: bool = True, clear: bool = False,
          clear_fn=None):
    """A game with a text UI whose printed output is collected (what a player would see)."""
    manager = new_state_manager(paths=DataPaths(mission=settings.MISSIONS_DIR / f"mission{mission}.json"),
                                profile=profile if profile is not None else PlayerProfile(), show_intro=intro)
    output: list[str] = []
    ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=output.append, clear_screen=clear, clear_fn=clear_fn)
    return manager, ui, output


def play(manager, ui, output, *commands: str) -> str:
    """Show the current screen, then type each command and show the screen again, like TextUI.run()."""
    for command in (None, *commands):
        if command is not None:
            ui.handle_command(command)
        if manager.current is not None and not manager.should_quit:
            ui._show(manager.current)
    return "\n".join(output)


TEAM = ("1", "2")


# --- The profile: remembers little, never breaks the game --------------------------------------------
def test_a_profile_without_a_file_lives_in_memory_only() -> None:
    profile = PlayerProfile()
    assert not profile.intro_seen and profile.tips_seen == frozenset()
    profile.mark_intro_seen()
    profile.mark_seen("team")
    assert profile.intro_seen and profile.has_seen("team") and not profile.has_seen("route")


def test_a_profile_is_saved_and_loaded(tmp_path) -> None:
    path = tmp_path / "save" / "profile.json"                                       # the folder does not exist yet
    profile = PlayerProfile(path)
    profile.mark_intro_seen()
    profile.mark_seen("team")
    profile.mark_seen("team")                                                        # twice: stored once
    again = PlayerProfile(path)
    assert again.intro_seen and again.tips_seen == {"team"}
    assert json.loads(path.read_text()) == {"version": 1, "intro_seen": True, "tips_seen": ["team"]}
    assert [p.name for p in path.parent.iterdir()] == ["profile.json"]               # no temp file left behind


@pytest.mark.parametrize("content", ["", "not json", "[]", "{}", '{"intro_seen": "yes", "tips_seen": []}',
                                     '{"intro_seen": true, "tips_seen": "team"}', '{"intro_seen": true, "tips_seen": [1]}',
                                     "\x00\x01"])
def test_a_damaged_profile_means_a_new_player_and_never_a_crash(tmp_path, content) -> None:
    path = tmp_path / "profile.json"
    path.write_text(content, encoding="utf-8")
    profile = PlayerProfile(path)
    assert not profile.intro_seen and profile.tips_seen == frozenset()
    profile.mark_seen("team")                                                        # and it repairs itself
    assert PlayerProfile(path).has_seen("team")


def test_a_profile_that_cannot_be_written_does_not_stop_the_game(tmp_path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, so a folder cannot be created below it")
    profile = PlayerProfile(blocker / "profile.json")
    profile.mark_intro_seen()                                                        # must not raise
    profile.mark_seen("team")
    assert profile.intro_seen and profile.has_seen("team")                           # remembered for this run


def test_reset_forgets_everything(tmp_path) -> None:
    path = tmp_path / "profile.json"
    profile = PlayerProfile(path)
    profile.mark_intro_seen()
    profile.mark_seen("team")
    profile.reset()
    assert not profile.intro_seen and profile.tips_seen == frozenset()
    assert not PlayerProfile(path).intro_seen


# --- The start of the game ---------------------------------------------------------------------------------
def test_the_game_without_intro_still_starts_at_the_main_menu() -> None:
    assert new_state_manager().current.state_id is StateId.HEADQUARTERS


def test_a_new_player_sees_welcome_then_the_guide_then_the_menu() -> None:
    """Phase 2: no "Have you played before?" question. The text game shows HOW TO PLAY, the 3D game the tutorial."""
    manager, ui, output = start()
    assert manager.current.state_id is StateId.WELCOME
    ui.handle_command("")
    assert manager.current.state_id is StateId.INSTRUCTIONS
    assert manager.profile.intro_seen
    ui.handle_command("")
    assert manager.current.state_id is StateId.HEADQUARTERS


def test_a_returning_player_goes_straight_to_the_menu() -> None:
    profile = PlayerProfile()
    profile.mark_intro_seen()
    manager, ui, _ = start(profile)
    ui.handle_command("")
    assert manager.current.state_id is StateId.HEADQUARTERS


def test_the_guide_is_shown_only_once_ever(tmp_path) -> None:
    path = tmp_path / "profile.json"
    manager, ui, _ = start(PlayerProfile(path))
    type_all(ui, "", "")
    manager2, ui2, _ = start(PlayerProfile(path))                                    # the next time the game is started
    assert manager2.current.state_id is StateId.WELCOME
    ui2.handle_command("")
    assert manager2.current.state_id is StateId.HEADQUARTERS                         # straight to the menu


def test_the_welcome_screen_is_a_proper_welcome() -> None:
    manager, _, _ = start()
    text = render_state(manager.current, compact=True)
    assert settings.TITLE.upper() in text and settings.TAGLINE in text
    assert "You are the Professor." in text and "Press Enter to begin." in text
    assert "CONTROLS" not in text and len(text.splitlines()) <= 16 and text.isascii()


def test_only_the_confirm_action_leaves_the_welcome() -> None:
    manager, _, _ = start()
    for action in (Action.NAV_DOWN, Action.BACK, Action.UNDO_STEP, Action.SELECT):
        manager.handle_action(action)
    assert manager.current.state_id is StateId.WELCOME


def test_the_old_first_time_question_is_gone() -> None:
    manager, ui, output = start()
    text = play(manager, ui, output, "", "")
    assert "Have you played before?" not in text and "I have played before" not in text
    assert not hasattr(StateId, "FIRST_TIME") and hasattr(StateId, "TUTORIAL")
    assert manager.current.state_id is StateId.HEADQUARTERS


def test_the_main_menu_has_three_plain_options() -> None:
    manager, ui, _ = start()
    type_all(ui, "", "")
    assert [o.label for o in manager.current.options] == ["New Game", "How to Play", "Exit"]


def type_all(ui, *commands: str) -> None:
    for command in commands:
        ui.handle_command(command)


# --- One short footer, not a controls block on every screen ---------------------------------------------------
def test_a_player_never_sees_the_controls_block_unless_they_ask() -> None:
    manager, ui, output = start()
    text = play(manager, ui, output, "", "", "1", *TEAM, "ok", "ok", "1", "2", "2")
    assert "CONTROLS" not in text and "Show these controls again" not in text
    assert text.count("|  help  |  quit") >= 5                                       # every screen ends in the short footer


def test_the_full_render_still_lists_every_control_for_other_front_ends() -> None:
    manager, _, _ = start(intro=False)
    assert "CONTROLS" in render_state(manager.current) and "CONTROLS" not in render_state(manager.current, compact=True)


def test_the_footer_is_one_short_line_for_each_screen() -> None:
    manager, ui, _ = start()
    type_all(ui, "", "")
    seen = set()
    for command in ("1", *TEAM, "ok", "ok", None):
        footer = footer_for(manager.current)
        assert "\n" not in footer and len(footer) <= settings.TEXT_UI_WIDTH - 4
        seen.add(manager.current.state_id)
        if command is not None:
            ui.handle_command(command)
    assert {StateId.TEAM_SELECTION, StateId.MISSION_BRIEFING, StateId.ROUTE_PLANNING} <= seen


def test_help_brings_the_full_list_back_on_request() -> None:
    manager, ui, output = start()
    type_all(ui, "", "", "1")
    ui.handle_command("help")
    assert "You can type:" in ui.last_message and "Pick or drop that specialist" in ui.last_message
    assert "Show how to play" in ui.last_message


# --- One-time tips ---------------------------------------------------------------------------------------------------
def test_each_tip_is_shown_the_first_time_and_never_again() -> None:
    manager, ui, output = start()
    text = play(manager, ui, output, "", "", "1", *TEAM, "ok", "ok", "go corridor", "undo", "go gallery", "undo")
    for tip in settings.TEXT_TIPS.values():
        assert text.count(" ".join(tip.split()[:6])) <= 1, tip                       # at most once in the whole session
    assert text.count("TIP:") == 4                                                   # team, briefing, route and the map


def test_the_tips_for_one_screen_are_not_repeated_on_the_next_redraw() -> None:
    manager, ui, output = start()
    play(manager, ui, output, "", "", "1")
    before = len([line for line in output if "TIP:" in line])
    play(manager, ui, output, "1", "2")                                              # more team screens
    assert before == 1 and len([line for line in output if "TIP:" in line]) == 1


def test_a_returning_profile_shows_no_tips_at_all(tmp_path) -> None:
    path = tmp_path / "profile.json"
    first, ui1, out1 = start(PlayerProfile(path))
    play(first, ui1, out1, "", "", "1", *TEAM, "ok", "ok", "1")
    assert "TIP:" in "\n".join(out1)
    second, ui2, out2 = start(PlayerProfile(path))
    text = play(second, ui2, out2, "", "1", *TEAM, "ok", "ok", "1")                  # same steps, second run
    assert "TIP:" not in text and "STEP 3 OF 4" in text


def test_help_shows_the_tip_for_the_screen_again() -> None:
    manager, ui, output = start()
    play(manager, ui, output, "", "", "1")
    ui.handle_command("help")
    assert "TIP: Type a number to pick a specialist" in ui.last_message


def test_reset_brings_the_welcome_and_tips_back() -> None:
    profile = PlayerProfile()
    manager, ui, output = start(profile)
    play(manager, ui, output, "", "", "1", *TEAM, "ok", "ok")
    assert profile.intro_seen and profile.tips_seen
    manager2, ui2, _ = start(profile, intro=False)                                    # back at the main menu
    ui2.handle_command("reset")
    assert "reset" in ui2.last_message and not profile.intro_seen and profile.tips_seen == frozenset()
    manager3, ui3, out3 = start(profile)
    assert manager3.current.state_id is StateId.WELCOME
    assert "TIP:" in play(manager3, ui3, out3, "", "", "1")


def test_reset_is_only_for_the_main_menu() -> None:
    profile = PlayerProfile()
    manager, ui, _ = start(profile, intro=False)
    type_all(ui, "1")                                                                 # team screen
    profile.mark_seen("team")
    ui.handle_command("reset")
    assert "only works on the main menu" in ui.last_message and profile.has_seen("team")


# --- The map opens by itself once ----------------------------------------------------------------------------------
def planning_output(profile: PlayerProfile):
    manager, ui, output = start(profile, intro=False)
    text = play(manager, ui, output, "1", *TEAM, "ok", "ok")
    assert isinstance(manager.current, RoutePlanningState)
    return manager, ui, output, text


def test_the_map_opens_by_itself_only_the_first_time_ever() -> None:
    profile = PlayerProfile()
    _, _, _, first = planning_output(profile)
    assert "MAP" in first and "The map shows the building" in first
    _, _, _, second = planning_output(profile)                                        # a second game, same player
    assert "MAP" not in second.split("STEP 3 OF 4")[1] and "The map shows the building" not in second


def test_the_map_is_not_redrawn_after_the_first_time_even_at_the_first_step() -> None:
    profile = PlayerProfile()
    manager, ui, output, _ = planning_output(profile)
    shown = len(output)
    play(manager, ui, output, "hint", "undo", "3")                                    # stays on the first step (bad input)
    assert all("MAP  (" not in chunk for chunk in output[shown:])


def test_the_map_command_always_works() -> None:
    profile = PlayerProfile()
    planning_output(profile)
    manager, ui, output, _ = planning_output(profile)                                 # the map is no longer automatic
    ui.handle_command("map")
    assert "MAP" in ui.last_message and ">> YOU <<" in ui.last_message


# --- A quieter route screen ---------------------------------------------------------------------------------------------
def test_the_assistant_block_appears_only_after_the_assistant_is_used() -> None:
    manager, ui, output, text = planning_output(PlayerProfile())
    assert "ASSISTANT" not in text and "Hints used" not in text
    after = play(manager, ui, output, "hint")
    assert "ASSISTANT" in after.split("STEP 3 OF 4")[-1] and "Hints used: 1 (-5 points so far)" in after


def test_a_free_answer_after_the_goal_also_shows_the_block_with_no_charge() -> None:
    manager, ui, output, _ = planning_output(PlayerProfile())
    type_all(ui, "go corridor", "go lab", "go archive", "go vault")
    assert manager.current.is_route_complete
    text = play(manager, ui, output, "hint")
    assert "Assistant (free)" in text and "Hints used: 0" in text


def test_later_route_screens_are_short() -> None:
    manager, ui, output, _ = planning_output(PlayerProfile())
    play(manager, ui, output, "2")
    screen = render_state(manager.current, compact=True)
    assert len(screen.splitlines()) <= 22 and "MAP" not in screen and "\n  OBJECTIVE\n" not in screen


# --- how, clear screen ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("word", ["how", "guide", "tutorial", "instructions", "rules"])
def test_how_shows_the_guide_on_any_screen_without_leaving_it(word) -> None:
    manager, ui, _ = start()
    type_all(ui, "", "", "1")                                                        # the team screen
    ui.handle_command(word)
    assert "HOW TO PLAY" in ui.last_message and "TEAM" in ui.last_message and "GOAL" in ui.last_message
    assert manager.current.state_id is StateId.TEAM_SELECTION


def test_the_screen_is_cleared_before_each_screen_when_asked() -> None:
    calls: list[str] = []
    manager, ui, output = start(clear=True, clear_fn=lambda: calls.append("clear"))
    play(manager, ui, output, "", "")
    assert len(calls) == 3 and len([c for c in output if c.startswith("=")]) == 3     # welcome, the guide, menu


def test_the_screen_is_never_cleared_by_default() -> None:
    calls: list[str] = []
    manager, ui, output = start(clear_fn=lambda: calls.append("clear"))
    play(manager, ui, output, "", "")
    assert calls == []


# --- main.py ----------------------------------------------------------------------------------------------------------------
def test_main_demo_starts_at_the_welcome_and_leaves_no_profile_behind(capsys, tmp_path) -> None:
    import main
    profile_path = tmp_path / "profile.json"
    assert main.main(["--demo", "--no-log", "--classic", "--profile", str(profile_path)]) == 0
    out = capsys.readouterr().out
    # the automatic demo keeps its original script byte for byte (it alone still shows the old question screen)
    assert out.index("Press Enter to begin.") < out.index("WELCOME, PROFESSOR") < out.index("HOW TO PLAY")
    assert out.index("HOW TO PLAY") < out.index("STEP 1 OF 4") < out.index("ROUTE CONFIRMED")
    assert not profile_path.exists()                                                  # a demo remembers nothing


def test_main_remembers_the_player_between_runs(monkeypatch, capsys, tmp_path) -> None:
    import io
    import main
    path = tmp_path / "profile.json"
    monkeypatch.setattr("sys.stdin", io.StringIO("\n2\nquit\n"))
    assert main.main(["--no-log", "--classic", "--profile", str(path)]) == 0
    capsys.readouterr()
    assert json.loads(path.read_text())["intro_seen"] is True
    monkeypatch.setattr("sys.stdin", io.StringIO("\nquit\n"))
    assert main.main(["--no-log", "--classic", "--profile", str(path)]) == 0
    out = capsys.readouterr().out
    assert "WELCOME, PROFESSOR" not in out and "> 1. New Game" in out                 # welcome, then straight to the menu
