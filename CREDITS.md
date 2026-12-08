# Credits

Mastermind: Shadow Heist - THE LAST FORMULA. University project by Sehar, Laraib and Itrat.
Not for public release.

## 3D assets (approved, not yet inside the project)

Graphics phase G0 only prepares the asset system. No third-party model file is inside
the project yet. When a file is added, its credit line goes here, and a row goes into
`assets/ASSETS.md`.

Credits already known for approved assets:

| Asset | Used for | Author | Licence |
|---|---|---|---|
| "tenth doctor" (Sketchfab) | The Professor / Dr. Alexander Voss | igorviniciusfreitasouza | CC BY 4.0 |
| "LeonRE4DBD" (Sketchfab) | Daniel Hayes | Tremolo_1404_ | CC BY (fan model of a commercial character) |
| Volklinger electrical control room (Sketchfab) | Room pool | see source page | CC BY-NC (non-commercial only) |
| Mixamo animation clips | Player, infected and cutscene motion | Adobe Mixamo | Mixamo terms of use |
| 18 puzzle props (assets/props/puzzles) | Puzzle stations | Project team (made in code) | Own work |

Every other approved asset: licence not verified yet. Check each source page before the
file is added. See `assets/manifest.json`.

## Software

- Panda3D (BSD licence) - optional 3D window.
- panda3d-gltf (BSD licence) - optional .glb loading.

## Fonts, UI art and audio (28 Nov 2026)
- Fonts: Anton (Vernon Adams) and Anonymous Pro (Mark Simonson), SIL Open Font License 1.1 - licence texts in assets/fonts/.
- UI backgrounds, wall/floor/hazard textures and portraits: generated for this project (scripts/make_ui_art.py, scripts/make_portraits.py).
- All music and sound effects: original, synthesised for this project by scripts/make_audio.py (no samples, no outside music).

## Voice-over (29 Nov 2026)
- All spoken lines were generated offline with Piper (https://github.com/rhasspy/piper) using the voice model
  `en-us-libritts-high` from the Piper GitHub release v0.0.2. The model is trained on **LibriTTS**
  (Heiga Zen et al., 2019, http://www.openslr.org/60/), licence **CC BY 4.0** - this line is the required attribution.
  LibriTTS speakers used: Emma 372, Ryan 204, Sophia 0, Daniel 540, Dr. Nadia Rourke 864, Professor 498
  (radio filter before the Level 3.3 reveal, clean after), Narrator 846.
- The generator (piper-tts, GPL-3.0) was used only on the developer machine; it is not part of the game.
- The tutorial and story-introduction narration (Phase 2, 7 Dec 2026, assets/audio/voice/tut2_*.ogg and intro_*.ogg) use the same model and the same Narrator
  speaker (846), made with tools/gen_tutorial_voice.py.
- Leah, Hale, Ines and Noah have no voice yet (subtitles only) until voices are approved.

## Room models (29 Nov 2026)
- 16 approved room models are shown in the rooms listed in `data/room_models.json` (fitted by tools/fit_room.py).
  Their sources and licence notes are in `assets/manifest.json`; most are still "Not verified" and must be checked
  before any public release. The Volklinger electrical control room is CC BY-NC (non-commercial only).
- Source Sans 3 (Adobe, Paul D. Hunt) - SIL Open Font License 1.1 - licence text in assets/fonts/.

## Licence status of third-party models (Phase 4, 29 Nov 2026)
Full evidence: `docs/LICENCE_FINDINGS.md`; per-asset fields in `assets/manifest.json`
(creator, source_url, licence_exact, ip_concerns, commercial_status). **No third-party asset is commercially cleared.**

CC BY 4.0 credits (models modified: scaled, cut away, decimated, retextured where noted):
- lab_scene by Kaine_G; server_room ("Server room (high poly)") by Scarecrow_original; Private Detective's Office by Zeps3D;
  "office is old abandoned FREE" by dasy444; Room 2 by Pasha; Control Room (re-upload) by RaynaudL; Entrance 1286 by lumoize;
  Underground Enterance by roatti; Low poly Sci-Fi Storage room by IQINSO (file metadata names TRUTH_319, unresolved);
  Fairy Hostel by vmrebenok; Hospital operating room by Chenchanchong; SCP-939 Containment Chamber by Yanez Designs;
  SCP 106 Containment Chamber by Maxime66410; Silent Hill - Alessa's Hospital Room by LycorisThorn; Sci fi Monitor by
  Siamak (Payam) Tavakoli; Door by DJMaesen. All on sketchfab.com (links in the manifest).
- CC BY-NC 4.0: Electrical control room Voelklinger Ironworks by netgis - NON-COMMERCIAL ONLY.

Not usable commercially as they stand: electrical_control_room (CC BY-NC), silent_hill and silent_hill_2_examination_room
(Konami IP), room_2 (textures ripped from Silent Hill), resident_evil_safe (Capcom logo), the Sophia/Daniel fan models
(Capcom) and the Professor model (real actor likeness). Unresolved (no source): horror_stairway, silent_hill_2_examination_room,
12 props (safe, document_folder, small_bookshelf, microscope, glass_test_tube, old_rustic_stand, sci_fi_operating_table,
keycard, sci_fi_keycard_holder, animated_elevator, metal_door_scan, old_map). No replacement was made (not approved).

## Phase 4 additions (own work)
- `assets/ui/group_emma1..3.png`, `assets/ui/group_ryan1..3.png`: story-page group pictures rendered offscreen from the
  project's existing character models (Emma, Ryan, Sophia, Daniel). The renders are own work; the models inside them keep
  their own licence status above (Sophia/Daniel fan models: NOT USABLE commercially).
- Graphical puzzle panels, Hollow Syndrome stage cards and the Auto-Play overlay: drawn in code with the existing fonts.

## Delivery B: 3D upgrade (4 Dec 2026)
- Modelled level architecture (walls, ceilings, pipes, trays, vents, door frames and sliding doors), the opening and ending
  cinematics (procedural city), the horror effects (WARNING banner, heartbeat vignette, figures in the fog, hands on glass,
  dust) and every texture they use are generated in code for this project (`ui/architecture.py`, `ui/cinematics.py`,
  `ui/horror_fx.py`). No outside image or model was added; the reference pictures were used only as mood inspiration.
- panda3d-simplepbr (Mitchell Stokes and contributors), BSD-3-Clause: the optional shader pipeline (lighting, shadows, fog).

## Story portraits: Dr. Nadia Rourke and Noah (Dec 2026)

* `assets/ui/portraits/rourke.png` (the female scientist) is a still render of the uploaded model
  `shen_mei_from_resident_evil_infinite_darkness.glb` (from SHELTH_01_characters.zip). It was earlier set aside as a
  Sophia candidate only. Resident Evil is Capcom's property. Licence not checked: **not cleared for commercial use**.
* `assets/ui/portraits/noah.png` is a still render of the uploaded model `joyful_steps.glb` (unassigned until now).
  Source and licence not recorded: **not cleared for commercial use**.
* Only the two 512 x 512 pictures are in the game, not the models. They were made with `scripts/make_story_portraits.py`.

## Phase 2 (7 Dec 2026)
- Bold text: `assets/fonts/SourceSans3-Bold.ttf` and `SourceSans3-BoldItalic.ttf` are weight-700 instances of the
  bundled Source Sans 3 variable fonts, made with fontTools; same SIL Open Font License 1.1.
- Story video clips `assets/video/story_city_fire.mp4`, `story_city_smoke.mp4`, `story_ruins.mp4`: supplied by the
  project owner. Two carry an "iStock by Getty Images" watermark (unlicensed preview copies); the source of the third
  is not recorded. NOT cleared for release: replace them with licensed files before any public use.
- `assets/ui/exterior_erebos.jpg`: made for this project in code by `scripts/make_exterior_art.py` (no outside assets).
- Story introduction and tutorial narration (`intro_*.ogg`, `tut2_*.ogg`): Piper, en-us-libritts-high, speaker 846
  (LibriTTS, CC BY 4.0), made by tools/gen_tutorial_voice.py.

## Flashback clips (supplied by Sehar, 8 Dec 2026)
`assets/video/flashback_*.mp4`, shortened to 20 seconds, no sound, re-encoded:
* `flashback_home.mp4` (from `265444.mp4`) and `flashback_hospital.mp4` (from `327117.mp4`). Source and licence are not
  known to me.
* `flashback_lab.mp4`, `flashback_office.mp4` and `flashback_street.mp4`, from iStock preview files
  (`istockphoto-1293151910`, `-1317564728`, `-473318553`). They carry the "iStock by Getty Images" watermark: these are
  unlicensed previews and must be replaced with licensed files before any public release. In the game, a dark box
  covers the watermark.

None of these clips is cleared for commercial use.
