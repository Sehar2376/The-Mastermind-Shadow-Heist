# Mastermind: Shadow Heist

*Plan. Strategize. Escape.*

A single-player strategy and puzzle game (university project) that shows data structures and algorithms:
graphs, BFS, DFS, Dijkstra, A*, stacks, queues, priority queues and hash maps, plus a **rule-based** game AI
(no machine learning anywhere).

The project is uploaded in three parts by three team members, one after the other:

| Part | Owner | Contents |
|---|---|---|
| 1 | Member 1 | Data structures, search algorithms, core utilities, settings (this upload) |
| 2 | Member 2 | Mission engine, route planning, scoring, hint assistant, story data |
| 3 | Member 3 | Game states, text screen, entry point, full README |

## Setup (Python 3.12 or 3.13)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```
The game itself needs only the Python standard library. Details: `docs/PART_1_foundation.md`.
