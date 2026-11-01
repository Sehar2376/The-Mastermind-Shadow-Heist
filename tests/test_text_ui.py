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


def test_headquarters_screen() -> None:
    manager, _, _ = make_ui()
    text = screen(manager)
    assert settings.TITLE.upper() in text and "> 1. New Game" in text and "2. Instructions" in text


def test_instructions_screen() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("down"); ui.handle_command("ok")
    assert "HOW TO PLAY" in screen(manager) and "Choose your team" in screen(manager)


def test_team_screen_shows_choices_skills_and_coverage() -> None:
    manager, ui, _ = make_ui()
    ui.handle_command("ok")
    text = screen(manager)
    assert "[ ] Alex" in text and "technology 9" in text and "Always on the team: The Professor" in text
    assert "[MISSING] technology" in text and "2 left to choose" in text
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
    assert "MISSION BRIEFING" in briefing and "Prototype Lab" in briefing and "in any order" in briefing
    assert "Your team: The Professor, Alex, Sarah" in briefing


def test_planning_screen_shows_the_map_but_no_advice_until_asked() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    planning = screen(manager)
    assert "ROUTE PLANNING" in planning and "[START]" in planning and "[GOAL]" in planning
    assert "[CHECKPOINT]" in planning and "Your route: Atrium" in planning
    assert "Still to visit (any order): Prototype Lab" in planning
    assert "You are in: Atrium. Where next?" in planning and "> 1. Grand Gallery (2 min)" in planning
    assert "Hints used: 0" in planning
    assert "Assistant" not in planning and "Suggested" not in planning     # nothing is suggested by itself
    assert "Total:" not in planning and "Algorithm" not in planning


def test_the_player_walks_with_ok_and_the_screen_follows() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("down"); ui.handle_command("ok")                     # Service Corridor
    planning = screen(manager)
    assert "Your route: Atrium -> Service Corridor" in planning and "So far: 1 steps, 2 minutes." in planning
    ui.handle_command("undo")
    after_undo = screen(manager)
    assert "Your route: Atrium" in after_undo and "Your route: Atrium -> Service Corridor" not in after_undo
    assert "So far: 0 steps, 0 minutes." in after_undo


def test_a_hint_appears_only_after_it_is_asked_and_is_counted_on_screen() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("hint")
    planning = screen(manager)
    assert "Assistant (hint 1): Try Service Corridor next" in planning and "Hints used: 1" in planning
    ui.handle_command("route")
    assert "Assistant (hint 2): Best route from here: Atrium -> Service Corridor" in screen(manager)
    assert "Hints used: 2 (cost so far: 30 points" in screen(manager)
    ui.handle_command("down"); ui.handle_command("ok")                     # moving clears the old hint text...
    assert "Assistant (hint" not in screen(manager) and "Hints used: 2" in screen(manager)   # ...not the count


def test_finishing_too_early_is_refused_with_a_reason() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    ui.handle_command("finish")
    assert "ROUTE PLANNING" in screen(manager) and "must end at The Vault" in screen(manager)


def test_review_screen_compares_the_players_route_with_the_best_and_shows_the_score() -> None:
    manager, ui, _ = make_ui()
    to_planning(ui)
    for command in ("down", "ok",            # Service Corridor
                    "down", "ok",            # Prototype Lab
                    "down", "down", "ok",    # The Vault (the slow 10-minute door)
                    "finish"):
        ui.handle_command(command)
    review = screen(manager)
    assert "ROUTE REVIEW" in review and "YOUR route:" in review and "Total: 3 steps, 14 minutes." in review
    assert "The assistant's route by A* (least time):" in review and "Total: 4 hops, 9 minutes." in review
    assert "Your route takes 5 minutes longer than the best route." in review
    assert "Hints used: 0" in review and "Score: 80 / 100 (Professional)" in review
    assert "time penalty -20, hint penalty -0" in review and "Algorithm" not in review
    ui.handle_command("compare")
    table = screen(manager)
    assert "locations examined" in table and "Your route" in table and "Dijkstra" in table and "BFS" in table
    ui.handle_command("algo")
    assert "route by BFS (fewest hops)" in screen(manager)
    ui.handle_command("back")
    assert "cannot be changed" in screen(manager) and "ROUTE REVIEW" in screen(manager)
    ui.handle_command("ok")
    assert "PLAN CONFIRMED" in screen(manager) and "Score: 80 / 100 (Professional)" in screen(manager)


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
    assert "Unknown command 'dance'" in output[-1]
    ui.handle_command("help")
    assert "select" in output[-1] and "quit" in output[-1]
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
    for expected in ("AUTOMATIC DEMO", "CHOOSE YOUR TEAM", "MISSION BRIEFING", "ROUTE PLANNING", "ROUTE REVIEW",
                     "PLAN CONFIRMED", "locations examined", "> ok", f"{minutes} minutes.",
                     "Your route is as fast as the best route.", "Hints used: 0",
                     "Score: 100 / 100 (Mastermind)"):
        assert expected in text, expected
    assert "Assistant (hint" not in text                       # the demo asks for no hints at all


def test_the_demo_picks_a_team_that_covers_the_mission() -> None:
    manager, ui, output = make_ui(paths=DataPaths(mission=settings.MISSIONS_DIR / "mission2.json"))
    ui.run_demo()
    text = "\n".join(output)
    assert "Your team: The Professor, Alex, Sarah, Nina" in text      # Nina is the only one with observation 7+
    briefing = text.split("MISSION BRIEFING")[1].split("ROUTE PLANNING")[0]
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
    assert settings.TITLE.upper() in out and "> 2. Instructions" in out and manager.should_quit


def test_text_ui_ends_cleanly_when_piped_input_runs_out(monkeypatch, capsys) -> None:
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    TextUI(new_state_manager()).run()
    assert settings.TITLE.upper() in capsys.readouterr().out


# --- main.py ------------------------------------------------------------------------------------------
def test_main_demo_runs_to_the_end(capsys) -> None:
    assert main.main(["--demo", "--no-log"]) == 0
    out = capsys.readouterr().out
    assert "PLAN CONFIRMED" in out and "Leg 1:" in out


def test_main_with_a_broken_mission_explains_in_the_menu(capsys) -> None:
    assert main.main(["--demo", "--no-log", "--mission", "does_not_exist.json"]) == 0
    assert settings.TEXT_LOAD_FAILED in capsys.readouterr().out


def test_main_options(capsys) -> None:
    args = main.parse_args(["--seed", "5", "--mission", "x.json", "--log-level", "DEBUG"])
    assert args.seed == 5 and str(args.mission) == "x.json" and args.ui == "text" and args.log_level == "DEBUG"
    with pytest.raises(SystemExit) as stop:
        main.parse_args(["--help"])
    assert stop.value.code == 0
