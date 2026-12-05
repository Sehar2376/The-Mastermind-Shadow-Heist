# Licence findings and replacement comparison (revision 2, 29 Nov 2026)

## How each entry was checked
- **(M) Embedded metadata:** read from the original downloaded GLB (`asset.extras`: title, author, licence, source URL).
- **(P) Source page:** the Sketchfab page was fetched and its licence, author and description read.
- **(L) Project lists:** the download list and the asset-pack manifest in the project docs.

**Status:**
- **UNRESOLVED:** owner, source, textures or IP uncertain.
- **NOT USABLE COMMERCIALLY:** the licence or IP forbids it.
- **NOT CLEARED:** licence looks fine, but needs your final page and IP check.

No asset in this list is described as commercially cleared.

**CC BY 4.0 attribution** (applies to every CC BY row): credit the creator, link the source and the licence, and say if the work was changed. Our fitted rooms are changed (scaled, cut, decimated), so CREDITS will say "modified".

## A. Problem assets now in the game
| Asset | Used in | Creator | Source | Licence | Problem | Status |
|---|---|---|---|---|---|---|
| electrical_control_room | Generator Room 1.1, Junction Box 1.2, Power Junction 3.3 | netgis | sketchfab.com/3d-models/electrical-control-room-volklinger-ironworks-c0177b15e8164043a29aa56572f1a048 (M, P) | CC BY-NC 4.0 (P confirmed "CC Attribution-NonCommercial") | non-commercial | **NOT USABLE COMMERCIALLY** |
| silent_hill (Alessa's hospital room) | Memory Room 3.3 | LycorisThorn (M) | sketchfab.com/3d-models/silent-hill-alessas-hospital-room-34fb2ad16b6340a4b19eeca9ed238d88 (M, L) | CC BY 4.0 (M only; page could not be read) | Konami / Silent Hill IP | **NOT USABLE COMMERCIALLY** |
| silent_hill_2_examination_room | Locked Cabinet 1.3 | unknown | none (USDZ in the SHA_2 pack, no metadata) | unknown | Konami / Silent Hill 2 IP; no source | **UNRESOLVED / NOT USABLE COMMERCIALLY** |
| horror_stairway | Service Ladder 2.1, Descent Stair 3.2 | unknown | none (DAE "SketchUp 13", no metadata) | unknown | no source | **UNRESOLVED** |
| room_2 | Keypad Hall, Main Corridor, Laboratory Hall, Staff Corridor, Vault Corridor, Symbol Wall | Pasha | sketchfab.com/3d-models/room-2-f229111b699749dbbdb51048c1daa1ad (M, P) | CC BY 4.0 | page says textures "ripped from Silent Hill" (tag "slienthill") | **NOT USABLE COMMERCIALLY** (ripped textures) |
| low_poly_sci_fi_storage_room | Storage Rooms, Service Lift, Elevator Shaft, Working Elevator | metadata: TRUTH_319; page and profile: IQINSO | sketchfab.com/3d-models/low-poly-sci-fi-storage-room-free-download-5658e239fec74f0ea10afa86d641893b | CC BY 4.0 | author mismatch: the IQINSO profile lists this model; the TRUTH_319 profile could not be loaded. Probably a renamed account, not proven. | **UNRESOLVED** (credit owner) |
| scp_939_containment_chamber | Holding Cells, Empty Chambers | Yanez Designs (Anthony Yanez) | sketchfab.com/3d-models/scp-939-containment-chamber-02b85ff3fe884335b951e809fb7d2c44 (M, P) | CC BY 4.0 | SCP Foundation setting (CC BY-SA 3.0); textures' origin not stated | **NOT CLEARED** (share-alike question) |
| scp_106_containment_chamber | Containment Door, Cold Room, Airlock, Safe Room, Vault Chamber | Maxime66410 (M) | sketchfab.com/3d-models/scp-106-containment-chamber-82880bb22ad346f38d00579580524090 (M) | CC BY 4.0 (M only; page could not be read) | SCP setting; page unverified | **UNRESOLVED** |
| old_abandoned_office | 11 rooms | dasy444 | sketchfab.com/3d-models/office-is-old-abandoned-free-3977a108b2304b85a698f3dda1777015 (M, P) | CC BY 4.0 | page carries a "Generated with AI" label; origin of content unclear | **NOT CLEARED** |
| control_room_re_upload | Control Room, Ventilation Control | RaynaudL | sketchfab.com/3d-models/control-room-re-upload-e79e77650b5749f5a1ba18c5124e67b4 (M, P) | CC BY 4.0 | textures from philipk.net (separate terms, not checked) | **NOT CLEARED** |
| underground_entrance | Rusted Hatch, Exit Tunnel | roatti | sketchfab.com/3d-models/underground-enterance-358b1a2abeaf470ea15a57656388241d (M, P) | CC BY 4.0 | "inspired by Stranger Things" (inspiration only) | **NOT CLEARED** (low risk) |

## B. Other rooms in the game (licence looks fine, still NOT CLEARED)
| Asset | Creator | Licence | Page notes |
|---|---|---|---|
| lab_scene | Kaine_G | CC BY 4.0 (M, P) | class assignment; textured in Substance Painter |
| server_room | Scarecrow_original | CC BY 4.0 (M, P) | no franchise mentioned |
| private_detective_s_office | Zeps3D | CC BY 4.0 (M, P) | no franchise mentioned |
| entrance_1286 | lumoize | CC BY 4.0 (M, P) | fictional "Mining Vessel Evega" |
| fairy_hostel | vmrebenok | CC BY 4.0 (M, P) | no description |
| hospital_operating_room | Chenchanchong | CC BY 4.0 (M, P) | no franchise mentioned |

## C. Replacement options (previews in `room_fit_previews/`: each option inside the real game room)
**Fit to the 7 × 5 room:** the room models are stretched to 7 × 5 tiles. The "stretch" figure is the ratio between the x and y scale factors. 1.00 means no distortion; above about 1.25 the distortion is visible.

| Option | Creator / source | Licence | IP / texture concerns | Source size (m) | Stretch | Fit notes (from previews) | Status |
|---|---|---|---|---|---|---|---|
| storage_room | r0ddo, sketchfab.com/3d-models/storage-room-447a52e2283046fd837d00302709cbe1 (M, P) | CC BY 4.0 | none on the page | 8.15 × 7.46 × 3.0 | 1.28 | industrial floor, lockers, a dark pit and a machine in the middle; reads as storage, weak as a generator room | NOT CLEARED |
| control_room_re_upload | RaynaudL (see A) | CC BY 4.0 | philipk.net textures | 6.23 × 3.5 × 3.5 | 1.27 | clean sci-fi control consoles; bright | NOT CLEARED |
| server_room | Scarecrow_original | CC BY 4.0 | none | 11.19 × 6.03 × 3.0 | 1.32 | mostly grey/untextured (P2 would texture it); cable racks | NOT CLEARED |
| hospital_operating_room | Chenchanchong | CC BY 4.0 | none | 7.19 × 4.18 × 3.2 | 1.23 | bright medical room, operating table; fits Memory Room / Locked Cabinet poorly in mood | NOT CLEARED |
| private_detective_s_office | Zeps3D | CC BY 4.0 | none | 8.28 × 6.27 × 3.14 | 1.06 | warm office: desk, filing cabinets, sofa; good fit for Locked Cabinet / Memory Room (records, photographs) | NOT CLEARED |
| lab_scene | Kaine_G | CC BY 4.0 | none | 11.96 × 8.01 × 4.06 | 1.07 | lab with tank; an interior L-wall stands mid-room (partly blocks view) | NOT CLEARED |
| old_abandoned_office | dasy444 | CC BY 4.0 | "Generated with AI" label | 8.52 × 7.20 × 2.63 | 1.19 | debris office; already in 11 rooms | NOT CLEARED |
| grid room (no model) | own work | own | none | 7 × 5 | 1.00 | plain v2-style room with our generated furniture | usable |

Not suitable:
- lovecraft_s_apartment: the file breaks into scattered parts.
- rods_factory_extraction_room: an outdoor factory site.
- squid_game_control_room: CC BY-SA 4.0 and Netflix IP.

Per problem room (my ranking, not a decision):
- **Generator Room, Junction Box, Power Junction:**
  1. control_room_re_upload
  2. storage_room
  3. server_room

  There is no industrial machine room with a clean licence in our pool.
- **Memory Room:**
  1. private_detective_s_office
  2. hospital_operating_room
- **Locked Cabinet:**
  1. private_detective_s_office
  2. storage_room
- **Service Ladder / Descent Stair:** grid room, or old_abandoned_office. No approved stair model with a known licence exists.
- **room_2 (5 corridors + Symbol Wall):** grid room for the corridors, plus control_room_re_upload or lab_scene for Symbol Wall.

## D. Props
Source file names come from the asset-pack manifest (L). None of these files carries a source URL.

| Prop (in game) | Original file | Creator | Licence | Concerns | Status |
|---|---|---|---|---|---|
| safe | SafeFinal.fbx | unknown | unknown | several different "safe" models exist online; ours is not matched | **UNRESOLVED** |
| resident_evil_safe | RCPD-safe.fbx | unknown | unknown | texture shows the Umbrella Corporation logo (Capcom IP) | **NOT USABLE COMMERCIALLY** |
| keycard | item_keycard.glb ("animal company") | unknown | unknown | appears to come from the game "Animal Company" | **UNRESOLVED + IP risk** |
| document_folder | lowpolyfolder-old.glb | unknown | unknown | a likely but unproven match on Sketchfab | **UNRESOLVED** |
| small_bookshelf | Small_Bookshelf.blend | unknown | unknown | a CC0 alternative exists on OpenGameArt (not downloaded) | **UNRESOLVED** |
| microscope | FMB_Microscope_01.fbx | unknown | unknown | - | **UNRESOLVED** |
| glass_test_tube | Sketchfab_2023_07_18_16_28_05.blend | unknown (a Sketchfab export) | unknown | - | **UNRESOLVED** |
| old_rustic_stand | Stand.blend | unknown | unknown | - | **UNRESOLVED** |
| sci_fi_operating_table | Operatign_Table_SciFi.fbx | unknown | unknown | - | **UNRESOLVED** |
| sci_fi_keycard_holder | Keycard.obj | unknown | unknown | - | **UNRESOLVED** |
| animated_elevator | ElevatorAnimation.glb | unknown | unknown | - | **UNRESOLVED** |
| metal_door_scan | metaldoor.fbx | unknown | unknown | - | **UNRESOLVED** |
| old_map (not placed in rooms since v3) | old-map.blend | unknown | unknown | - | **UNRESOLVED** |
| sci_fi_monitor | Siamak (Payam) Tavakoli | CC BY 4.0 (M, P) | texture origin not stated | NOT CLEARED |
| door | DJMaesen | CC BY 4.0 (M, P) | texture origin not stated | NOT CLEARED |
| 18 puzzle props | project team | own work (made in code) | none | usable |

**Fastest way to resolve the props:** you may still have the browser history or the download pages for these files. The source page settles creator and licence in one step.

**Option if they stay unresolved:** I can make simple stand-ins in code, as with the 18 puzzle props. That is a visual change and needs your approval.

## E. Characters (flagged for completeness; no change proposed)
- **Sophia** (Ada Wong fan model) and **Daniel** (Leon RE4 / Dead by Daylight fan model): Capcom IP. **NOT USABLE COMMERCIALLY.**
- **Professor** ("tenth doctor" model, CC BY 4.0): a real actor's likeness and BBC IP. **NOT USABLE COMMERCIALLY** without clearance.
- **Emma and Ryan:** not re-checked in this round.
