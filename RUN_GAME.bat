@echo off
rem ======================================================================
rem  Mastermind: Shadow Heist - Windows launcher
rem  1. finds Python 3.11 or newer (3.12 or 3.13 recommended)
rem  2. creates a virtual environment in .venv (first run only)
rem  3. installs requirements.txt (pytest, and optional Panda3D)
rem  4. starts the game:  python main.py   (extra arguments are passed on,
rem     for example:  RUN_GAME.bat --demo)
rem ======================================================================
setlocal
cd /d "%~dp0"
title Mastermind: Shadow Heist

rem ---- 1. Find Python ------------------------------------------------------
set "PY="
for %%V in (3.13 3.12 3.11) do (
    if not defined PY (
        py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
    )
)
if not defined PY (
    py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
    python -c "import sys" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo.
    echo ERROR: Python was not found.
    echo Install Python 3.12 or 3.13 from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup. Then run this file again.
    goto :fail
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo.
    echo ERROR: this game needs Python 3.11 or newer. Found:
    %PY% --version
    echo Install Python 3.12 or 3.13 from https://www.python.org/downloads/
    goto :fail
)
echo Using:
%PY% --version

rem ---- 2. Virtual environment -------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Creating the virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo.
        echo ERROR: could not create the virtual environment.
        goto :fail
    )
)
set "VPY=.venv\Scripts\python.exe"

rem ---- 3. Dependencies ----------------------------------------------------------
echo.
echo Installing dependencies from requirements.txt ...
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo WARNING: installing requirements.txt failed ^(see the messages above^).
    echo The text game itself needs no extra packages, so it can still run.
    echo Without them: no tests ^(pytest^) and no 3D window ^(Panda3D^).
    echo Common causes: no internet connection, or a Python version Panda3D
    echo does not support yet ^(use Python 3.12 or 3.13^).
    echo.
    echo Press any key to start the text game anyway, or close this window to stop.
    pause >nul
)

rem ---- 4. Start the game ----------------------------------------------------------
echo.
echo Starting Mastermind: Shadow Heist ...
echo.
"%VPY%" main.py %*
set "RC=%errorlevel%"
if not "%RC%"=="0" (
    echo.
    echo ERROR: the game stopped with an error ^(exit code %RC%^). See the messages above.
    goto :fail
)
echo.
echo The game has closed.
pause
endlocal
exit /b 0

:fail
echo.
echo Press any key to close this window.
pause >nul
endlocal
exit /b 1
