# Asset licence ledger

Every third-party model, texture, sound or font used by the game is listed here
with its source, author and its REAL licence. No model file is inside the project
yet (graphics phase G0 is setup only). Add a row BEFORE a file goes into the project.

| File | What it is | Source URL | Author | Licence | Attribution needed? |
|---|---|---|---|---|---|
| (none yet) | | | | | |

Licence policy (updated in graphics phase G0, 28 Nov 2026):

- Record the licence the source page actually states: CC0, CC BY, CC BY-NC, own work,
  Mixamo terms, or "fan model / game rip". Never write CC0 unless the source says CC0.
- If the licence cannot be confirmed, write "not verified" and do not ship the file
  until it is checked.
- Several approved models are fan models or game rips of commercial characters, and
  one room is CC BY-NC. They are allowed only because this is a university project
  that is not published. Replace them before any public release.
- CC BY assets need the credit line in `CREDITS.md`.
- `assets/manifest.json` lists every approved asset, its role and its licence note.
  Undecided assets sit under "pending" and must not be added to the project.

---|---|---|---|---|---|
| (none yet) | | | | | |

Allowed sources: Kenney (CC0), Quaternius (CC0), and other CC0 or clearly
free-to-use packs. Check each licence page; if in doubt, do not use the file.

---

# Placeholder assets

The game is still terminal based, so there is no artwork yet. These placeholders are marked so they can be replaced:

| Placeholder | Where | Replace with |
|---|---|---|
| Bracketed initials, e.g. `[E.C]`, `[RAD]` | `ui/panels.py` (`portrait_tag`) | Character portraits (Panda3D UI) |
| Panel rails and borders (`\|`, `:`, `#`, `!`, `*`) | `ui/panels.py` | Styled UI frames per message type |
| ASCII gear picture and test rig | `puzzles/gears.py` (`diagram`) | An interactive 3D or 2D gear panel |
| `<<< MEMORY BEGINS >>>` banners | `ui/text_ui.py` | A flashback transition (fade, filter) |
| `/!\` warning icon | `ui/panels.py` | A warning icon |

All story text, hints and stage data live in `data/`, separate from presentation, so a graphical front end reads the same
`PuzzleView`, `Scene` (kind, subtitle, panel), briefing `Tab` and `SyndromeFile` objects.

---

## Panda3D front end (`ui/panda_app.py`)

No project artwork exists yet. The 3D view uses only what Panda3D ships itself, so no licence row is needed:
`models/box` (walls, terminals, exit, infected), `models/smiley` (player), the `cmtt12` monospace font, and a floor texture
generated in code. Replace them with real models and textures when art exists (and add a row to the ledger above first).
