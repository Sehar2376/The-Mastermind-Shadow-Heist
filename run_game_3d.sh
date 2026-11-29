#!/bin/sh
# Mastermind: Shadow Heist - 3D window on Linux/macOS
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
exec .venv/bin/python main.py --graphical "$@"
