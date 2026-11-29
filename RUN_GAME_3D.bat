@echo off
rem ======================================================================
rem  Mastermind: Shadow Heist - 3D window (Panda3D) launcher
rem  Same as RUN_GAME.bat (Python check, .venv, requirements) but opens the
rem  red-and-black 3D window:   python main.py --graphical
rem  Extra arguments are passed on, for example:  RUN_GAME_3D.bat --field 1.1
rem ======================================================================
call "%~dp0RUN_GAME.bat" --graphical %*
