"""Tests for the text front end and the command line."""

import pytest

import main
import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.states import DataPaths
from ui.text_ui import TextUI, render_state


def make_ui(commands: list[str] | None = None, paths: DataPaths | None = None):
    manager = new_state_manager(paths=paths or DataPaths())
    output: list[str] = []
    feed = iter(commands or [])

    def fake_input(prompt: str) -> str:
        try:
            return next(feed)
        except StopIteration:
            raise EOFError from None

    return manager, TextUI(manager, input_fn=fake_input, output_fn=output.append), output


def screen(manager) -> str:
    return render_state(manager.current)


def flat(manager) -> str:
    """The screen with all runs of spaces and line breaks squeezed to one space (so column widths and
    line wrapping do not matter to a test)."""
    return " ".join(screen(manager).split())


def test_headquarters_screen() -> None:
    manager, _, _ = make_ui()
    text = screen(manager)
    assert settings.TITLE.upper() in text and "> 1. New Game" in text and "2. How to Play" in text


def test_instructions_screen() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("down"); ui.handle_command("ok")
    text = screen(manager)
    assert "HOW TO PLAY" in text and "TEAM" in text and "CHECKPOINT" in text and "GOAL" in text
    assert "Every hint costs points" in text and "submit the route" in text


def test_team_screen_shows_choices_skills_and_coverage() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("ok")
    text = screen(manager)
    assert "STEP 1 OF 4 - CHOOSE YOUR TEAM" in text and "Difficulty: Easy" in text
    assert "1. [ ] Alex" in text and "technology 9" in text and "The Professor: logic 8" in text
    assert "[MISSING] technology" in text and "2 left to pick" in text
    assert "analysis" not in text and "observation" not in text          # only the skills this mission needs
    ui.handle_command("select")
    assert "[x] Alex" in screen(manager) and "[OK     ] technology" in screen(manager)


def to_planning(ui) -> None:
    for command in ("ok", "select", "down", "select", "ok", "ok"):
        ui.handle_command(command)


def test_briefing_screen() -> None:
    manager, ui, _ = make_ui()
    for command in ("ok", "select", "down", "select", "ok"):
        ui.handle_command(command)
    briefing = screen(manager)
    assert "STEP 2 OF 4 - MISSION BRIEFING" in briefing and "The Clockwork Archive  |  Difficulty: Easy" in briefing
    squeezed = " ".join(briefing.split())
    assert "OBJECTIVE Visit Prototype Lab, then reach The Vault." in squeezed
    assert "START Atrium CHECKPOINT Prototype Lab GOAL The Vault" in squeezed
    assert "YOUR TEAM (skills this mission needs) The Professor logic 8 | technology 4" in squeezed
    assert "Alex logic 6 | technology 9" in squeezed and "Sarah logic 9 | technology 4" in squeezed


def test_planning_screen_shows_the_objectives_and_the_options_but_no_advice_until_asked() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    planning = flat(manager)
    assert "STEP 3 OF 4 - PLAN YOUR ROUTE" in planning and "Visit Prototype Lab, then reach The Vault." in planning
    assert "[x] START Atrium you began here" in planning and "[ ] CHECKPOINT Prototype Lab still to visit" in planning
    assert "[ ] GOAL The Vault after the checkpoints" in planning
    assert "Atrium [START]" in planning and "YOU ARE IN: Atrium." in planning
    assert "> 1. Grand Gallery 2 min 2. Service Corridor 2 min" in planning
    assert "Hints used" not in planning and "ASSISTANT" not in planning     # nothing about the assistant until it is used
    assert "Assistant (" not in planning and "Try " not in planning        # nothing is suggested by itself
    assert "Algorithm" not in planning and "FINAL SCORE" not in planning


def test_the_player_walks_with_ok_and_the_screen_follows() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("down"); ui.handle_command("ok")                     # Service Corridor
    planning = flat(manager)
    assert "Atrium [START] -> Service Corridor" in planning and "(1 step, 2 min)" in planning
    ui.handle_command("undo")
    after_undo = flat(manager)
    assert "YOUR ROUTE SO FAR (0 steps, 0 min) Atrium [START] YOU ARE IN: Atrium." in after_undo


def test_a_hint_appears_only_after_it_is_asked_and_is_counted_on_screen() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("hint")
    planning = screen(manager)
    assert "Assistant (hint 1, -5 points): Try Service Corridor next" in planning
    assert "Hints used: 1 (-5 points so far)" in planning
    ui.handle_command("route")
    assert "Assistant (hint 2, -25 points): Best route from here: Atrium -> Service Corridor" in flat(manager)
    assert "Hints used: 2 (-30 points so far)" in screen(manager)
    ui.handle_command("down"); ui.handle_command("ok")                     # moving clears the old hint text...
    assert "Assistant (hint" not in screen(manager) and "Hints used: 2" in screen(manager)   # ...not the count


def test_finishing_too_early_is_refused_with_a_reason() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("finish")
    assert "PLAN YOUR ROUTE" in screen(manager) and "!! The route must end at The Vault" in screen(manager)


def test_review_screen_compares_the_players_route_with_the_best_and_shows_the_score() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    for command in ("down", "ok",            # Service Corridor
                    "down", "ok",            # Prototype Lab
                    "down", "down", "ok"):   # The Vault (the slow 10-minute door)
        ui.handle_command(command)
    assert "ROUTE IS COMPLETE" in screen(manager)
    ui.handle_command("finish")
    review = flat(manager)
    assert "STEP 4 OF 4 - ROUTE REVIEW" in review and "YOUR ROUTE (3 steps, 14 min)" in review
    assert "BEST ROUTE BY A* (least time)" in review and "4 steps, 9 min" in review
    # the score is shown as plain arithmetic: start - time penalty - hint penalty = final
    assert "Start 100 Time penalty -20 5 min slower than the best route x 4 points" in review
    assert "Hint penalty 0 no hints used" in review
    assert "FINAL SCORE 80 / 100 Professional" in review and "Algorithm" not in review
    assert "COMPARISON" not in review
    ui.handle_command("compare")
    table = flat(manager)
    assert "Rooms checked" in table and "Your route" in table and "Dijkstra" in table and "BFS" in table
    assert "WHAT THIS MEANS" in table and "fewest rooms is not always fastest" in table
    ui.handle_command("algo")
    assert "BEST ROUTE BY BFS (fewest hops)" in screen(manager)
    ui.handle_command("back")
    assert "!! Your route is submitted and cannot be changed." in screen(manager) and "ROUTE REVIEW" in screen(manager)
    ui.handle_command("ok")
    assert "ROUTE CONFIRMED" in screen(manager) and "FINAL SCORE 80 / 100 Professional" in flat(manager)


def test_missing_skill_warning_on_the_briefing() -> None:
    manager, ui, _ = make_ui(paths=DataPaths(mission=settings.MISSIONS_DIR / "mission2.json"))
    for command in ("ok", "select", "down", "select", "down", "select", "ok"):    # Alex, Sarah, Daniel
        ui.handle_command(command)
    assert "[MISSING] observation" in screen(manager) and "Some skills are missing" in screen(manager)


def test_commands_map_to_actions_and_unknown_commands_are_explained() -> None:
    manager, ui, output = make_ui()
    ui.handle_command("DOWN")                       # case does not matter
    assert manager.current.selected_index == 1
    ui.handle_command("up")
    assert manager.current.selected_index == 0
    ui.handle_command("dance")
    assert "I do not know the command 'dance'" in ui.last_message and "Type help" in ui.last_message
    ui.handle_command("help")
    assert "Choose that option" in ui.last_message and "quit" in ui.last_message
    ui.handle_command("")                           # Enter alone = ok
    assert manager.current.state_id.name == "TEAM_SELECTION"


@pytest.mark.parametrize("word", ["quit", "exit", "q", " QUIT "])
def test_quit_commands(word) -> None:
    manager, ui, _ = make_ui()
    ui.handle_command(word)
    assert manager.should_quit


def test_run_stops_when_input_ends() -> None:
    manager, ui, output = make_ui(["down"])         # one command, then end of input
    ui.run()
    assert len(output) == 2 and not manager.should_quit


@pytest.mark.parametrize("number, minutes", [(1, 9), (2, 18), (3, 27)])
def test_the_demo_plays_every_mission_to_the_end_and_exits(number, minutes) -> None:
    manager, ui, output = make_ui(paths=DataPaths(mission=settings.MISSIONS_DIR / f"mission{number}.json"))
    ui.run_demo()
    text = "\n".join(output)
    assert manager.should_quit
    for expected in ("AUTOMATIC DEMO", "CHOOSE YOUR TEAM", "MISSION BRIEFING", "PLAN YOUR ROUTE", "ROUTE REVIEW",
                     "ROUTE CONFIRMED", "Rooms checked", "> ok", f"{minutes} min", "ROUTE IS COMPLETE",
                     "your route is as fast as the best route", "no hints used",
                     "FINAL SCORE 100 / 100 Mastermind"):
        assert expected in " ".join(text.split()), expected
    assert "Assistant (hint" not in text                       # the demo asks for no hints at all


def test_the_demo_picks_a_team_that_covers_the_mission() -> None:
    manager, ui, output = make_ui(paths=DataPaths(mission=settings.MISSIONS_DIR / "mission2.json"))
    ui.run_demo()
    text = "\n".join(output)
    briefing = text.split("STEP 2 OF 4")[1].split("STEP 3 OF 4")[0]
    for name in ("The Professor", "Alex", "Sarah", "Nina"):           # Nina is the only one with observation 7+
        assert name in briefing
    assert "MISSING" not in briefing


def test_demo_output_is_identical_every_time() -> None:
    texts = []
    for _ in range(2):
        _, ui, output = make_ui()
        ui.run_demo()
        texts.append("\n".join(output))
    assert texts[0] == texts[1]


def test_the_demo_stops_instead_of_looping_forever() -> None:
    manager, ui, output = make_ui()
    ui.run_demo(max_commands=3)
    assert not manager.should_quit and sum(1 for line in output if line.startswith("> ")) == 3


def test_text_ui_reads_real_piped_input(monkeypatch, capsys) -> None:
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("down\nquit\n"))
    manager = new_state_manager()
    TextUI(manager).run()
    out = capsys.readouterr().out
    assert settings.TITLE.upper() in out and "> 2. How to Play" in out and manager.should_quit


def test_text_ui_ends_cleanly_when_piped_input_runs_out(monkeypatch, capsys) -> None:
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    TextUI(new_state_manager()).run()
    assert settings.TITLE.upper() in capsys.readouterr().out


# --- main.py ------------------------------------------------------------------------------------------
def test_main_demo_runs_to_the_end(capsys) -> None:
    assert main.main(["--demo", "--no-log", "--classic"]) == 0
    out = capsys.readouterr().out
    assert "ROUTE CONFIRMED" in out and "Leg 1:" in out


def test_main_with_a_broken_mission_explains_in_the_menu(capsys) -> None:
    assert main.main(["--demo", "--no-log", "--classic", "--mission", "does_not_exist.json"]) == 0
    assert settings.TEXT_LOAD_FAILED in capsys.readouterr().out


def test_main_options(capsys) -> None:
    args = main.parse_args(["--seed", "5", "--mission", "x.json", "--log-level", "DEBUG"])
    assert args.seed == 5 and str(args.mission) == "x.json" and args.ui == "text" and args.log_level == "DEBUG"
    with pytest.raises(SystemExit) as stop:
        main.parse_args(["--help"])
    assert stop.value.code == 0
