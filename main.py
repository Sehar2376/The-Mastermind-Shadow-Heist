"""Mastermind: Shadow Heist - entry point.

Run with:  python main.py --ui text
Options:   python main.py --help
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import settings
from core.bootstrap import new_state_manager
from core.errors import GameError
from core.logging_config import configure_logging, get_logger
from core.states import DataPaths
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from ui.text_ui import TextUI

EXIT_OK = 0
EXIT_ERROR = 1


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Read command-line options."""
    parser = argparse.ArgumentParser(description=f"{settings.TITLE}: a planning and puzzle strategy game.")
    parser.add_argument("--ui", choices=["text"], default="text",
                        help="front end to use (for the 3D window add --graphical)")
    parser.add_argument("--demo", action="store_true", help="play a whole mission automatically instead of waiting for input")
    parser.add_argument("--mission", type=Path, default=settings.DEFAULT_MISSION_PATH,
                        help="mission file (default: data/missions/mission1.json)")
    parser.add_argument("--profile", type=Path, default=settings.PROFILE_FILE,
                        help="where the welcome/tips profile is saved (default: save/profile.json)")
    parser.add_argument("--assist", action="store_true",
                        help="practice mode: show each clue's text when found and on the puzzle screen (the demo always does)")
    parser.add_argument("--save", type=Path, default=settings.SAVE_FILE,
                        help="where the story progress is saved for Continue (default: save/campaign.json)")
    parser.add_argument("--graphical", action="store_true", help="open the Panda3D window (3D field mode + the text screens)")
    parser.add_argument("--headless", action="store_true", help="with --graphical: no window, render offscreen (tests, servers)")
    parser.add_argument("--frames", type=int, default=0, help="with --graphical: run this many frames, then exit")
    parser.add_argument("--field", metavar="LEVEL", help="TESTING: start straight in field mode on level LEVEL (for example 2.3)")
    parser.add_argument("--level", metavar="LEVEL", help="TESTING: start straight in route mode on level LEVEL (for example 3.3)")
    parser.add_argument("--no-color", action="store_true", help="plain text only (no ANSI colours)")
    parser.add_argument("--classic", action="store_true",
                        help="play the original single-mission game instead of the story")
    parser.add_argument("--campaign", type=Path, default=settings.CAMPAIGN_FILE, help="story file (default: data/story/campaign.json)")
    parser.add_argument("--roster", type=Path, default=settings.CHARACTERS_FILE, help="character roster file")
    parser.add_argument("--seed", type=int, default=settings.DEFAULT_SEED,
                        help=f"random seed (default {settings.DEFAULT_SEED})")
    parser.add_argument("--log-level", default=settings.LOG_LEVEL,
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="log detail")
    parser.add_argument("--no-typing", action="store_true", help="show cutscenes at once instead of typing them out")
    parser.add_argument("--no-log", action="store_true", help="show errors only")
    parser.add_argument("--log-file", default=settings.LOG_FILE, help="also write logs to this file")
    return parser.parse_args(argv)


def _start_at_level(manager, paths: DataPaths, campaign, code: str, how: str) -> None:  # noqa: ANN001
    """TESTING: skip the menus and start a level directly (a throw-away session; nothing is saved)."""
    from core.extra_states import begin_field_level, begin_test_level
    if code not in campaign.level_codes():
        raise GameError(f"There is no level {code!r}. Levels: {', '.join(campaign.level_codes())}.")
    lead = campaign.leads[0]
    (begin_field_level if how == "field" else begin_test_level)(manager, paths, lead, code)
    manager.apply_pending()


def main(argv: Sequence[str] | None = None) -> int:
    """Start the game. Returns a process exit code."""
    args = parse_args(argv)
    configure_logging(enabled=not args.no_log, level=args.log_level, log_file=args.log_file)
    logger = get_logger("main")
    try:
        # --demo remembers nothing (every demo starts as a first run); a real game uses the profile file.
        profile = PlayerProfile() if args.demo else PlayerProfile(args.profile)
        campaign = None if args.classic else load_campaign(args.campaign)
        manager = new_state_manager(args.seed, DataPaths(args.mission, args.roster), profile, show_intro=True,
                                    campaign=campaign, puzzles_required=campaign is not None,
                                    campaign_save=CampaignSave() if args.demo else CampaignSave(args.save),
                                    puzzle_assist=args.assist or args.demo)
        manager.demo_mode = bool(args.demo)  # the automatic demo runs exactly as it always did (no Characters entry)
        interactive = sys.stdout.isatty() and not args.demo
        color = interactive and not args.no_color and "NO_COLOR" not in os.environ
        ui = TextUI(manager, clear_screen=interactive, color=color,
                    typing_delay=settings.TEXT_UI_TYPING_DELAY if interactive and not args.no_typing else 0.0)
        paths = DataPaths(args.mission, args.roster)
        if (args.field or args.level) and campaign is None:
            raise GameError("--field and --level need the story campaign (do not use --classic).")
        for code, begin in ((args.field, "field"), (args.level, "route")):
            if code:
                _start_at_level(manager, paths, campaign, code, begin)
        if args.graphical:
            from ui import crash_guard
            from ui.panda_app import make_app  # imported only here: the text game never needs Panda3D
            _shaders, note = crash_guard.graphics_mode_at_start(args.headless)
            app = make_app(manager, headless=args.headless)
            if note:
                app.show_toast(note, 8.0)
            if args.frames:
                for _ in range(args.frames):
                    app.taskMgr.step()
                crash_guard.session_closed_cleanly()
                return EXIT_OK
            crash_guard.run_safely(app)  # an error no longer closes the window (see ui/crash_guard.py)
        elif args.demo:
            ui.run_demo(max_commands=2000 if campaign else 400)
        else:
            ui.run()
    except GameError as exc:
        logger.error("Cannot start or continue: %s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print()
        return EXIT_OK
    except Exception:  # noqa: BLE001 - last line of defence: log it, then exit cleanly
        logger.exception("Unexpected error.")
        try:
            from ui.crash_guard import ERROR_FILE, record_error
            record_error("start-up")
            print(f"\nThe game stopped with an error. Details: {ERROR_FILE}", file=sys.stderr)
        except Exception:  # noqa: BLE001
            pass
        return EXIT_ERROR
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
