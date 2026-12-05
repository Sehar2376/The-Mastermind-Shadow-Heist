@echo off
rem ======================================================================
rem  Mastermind: Shadow Heist - 3D window in GRAPHICS SAFE MODE
rem  Use this if the 3D window closes by itself or shows a black screen.
rem  Same game, simpler lighting (no shader pipeline: no shadows or fog).
rem ======================================================================
set "MASTERMIND_SHADERS=0"
call "%~dp0RUN_GAME.bat" --graphical %*
