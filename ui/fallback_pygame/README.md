# Parked pygame code (Phases 1-3)

These four files drew the old 2D stealth-prototype screens with pygame. They are
PARKED: their extension is `.py.parked`, nothing imports them, and the tests skip
them. They were written for the old game's states, so they will not run as they are.

Why they are still here: if the 3D screens run late, the fallback plan is a 2D
screen for the same game logic. These files are the starting point (window, fixed
timestep loop, input handling, text drawing). To use them, rename to `.py`, install
`pygame-ce`, and adapt the drawing code to the new states in `core/states.py`.

If the fallback is not needed, these files are deleted after Phase 7.
