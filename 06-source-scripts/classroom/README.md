# Classroom & Cambodia School 3D Sandbox Asset Kit (54 Objects + Rigged Avatars + State Machine)

A complete, QA-verified **54-object modular 3D classroom asset kit** including **2 rigged, multi-animation Cambodian classroom avatars** (`avatar_student_kh` and `avatar_teacher_kh`), **6 embedded skeletal animations**, and a **zero-dependency Avatar State Machine & Conditions Controller**.

## Automated & Visual QA Status
- **Environment & furniture (`qa_audit.py`):** **52 / 52 PASS** (0 failures, 0 warnings)
- **Rigged avatars & GLB binaries (`qa_avatar_audit.py`):** **PASS** (0 failures; `skins=1` and all **6 named animations** verified in both `.glb` files; 0 empty materials, 0 unweighted vertices, `z = 0.000 m` floor contact in `Idle`, `Sitting_Idle`, and `Sitting_Write`, `z = +0.002 m` in `Walk` contact)

## Rigged Classroom Avatars (2 New — 6 Embedded Animations Each)
| ID | Name | Khmer | Height | Style |
| :--- | :--- | :--- | :---: | :--- |
| `avatar_student_kh` | Cambodian Student Avatar | សិស្សកម្ពុជា | `1.64 m` | White short-sleeve collared shirt + blue pocket badge, navy trousers, belt, school shoes |
| `avatar_teacher_kh` | Cambodian Teacher Avatar | គ្រូបង្រៀន | `1.72 m` | Sky-blue long-sleeve shirt + navy tie, thin glasses, charcoal trousers, belt, dress shoes |

Each avatar `.glb` contains **6 embedded skeletal NLA animation clips** (`Blender 5.1 Slotted Actions -> GLB`):
1. `Idle` (looping, 2.0 s) — natural breathing & relaxed stance
2. `Walk` (looping, 1.0 s) — opposing arm/leg stride, knee bend, pelvis bob
3. `Sit_Down` (one-shot, 1.0 s) — smooth hinge/bend descent onto `0.45 m` seat
4. `Sitting_Idle` (looping, 2.0 s) — seated upright, `90°` knees, feet flat at `Z = 0.000`
5. `Sitting_Write` (looping, 2.0 s) — leaning forward with hands on `0.75 m` desk writing
6. `Stand_Up` (one-shot, 1.0 s) — smooth momentum rise back to `Idle`

## Avatar Controller: Conditions & Statements (`avatar_controller/`)
- `avatar_controller/avatar_conditions.json` — Declarative state machine spec (7 states, 6 animations, full transition guard table, and seat anchor metadata for all 12 chair/bench asset types including 2-seat benches `cambodia_double_desk` and `cambodia_wooden_bench`).
- `avatar_controller/avatar_state_machine.js` — Zero-dependency ES module exporting `STATES`, `ANIMATIONS`, `SeatRegistry`, and `AvatarController`:
  - Explicit `if / else if / else` guard statements for `moveTo`, `sitOn`, `startWriting`, `stopWriting`, `standUp`, `stop`, and `update(dt)`.
  - Seat occupancy locking, multi-seat bench slots (`id#0`, `id#1`), nearby-desk guard for writing, queued stand-up-then-walk, room bounds clamping, circle obstacle sliding, and `onAnimationChange` / `onStateChange` hooks for Three.js `AnimationMixer`.
- `avatar_controller/test_avatar_state_machine.mjs` — Node.js unit test suite covering every state, guard, and edge case.

Run controller tests:
```bash
node avatar_controller/test_avatar_state_machine.mjs
```

## Complete 54-Asset Breakdown
1. **Tables & Desks (14):** 6 authentic Cambodian (`cambodia_double_desk`, `cambodia_steel_double_desk`, `cambodia_lecture_bench`, `cambodia_teacher_desk`, `cambodia_tablet_arm_chair`, `cambodia_folding_table`) + 8 modern/specialized (`student_table`, `teacher_desk`, `single_student_desk`, `round_group_table`, `trapezoid_table`, `computer_lab_desk`, `science_lab_table`, `drafting_art_table`)
2. **Chairs & Seating (10):** 3 Cambodian (`cambodia_wooden_chair`, `cambodia_wooden_bench`, `cambodia_plastic_chair`) + 7 modern/lab (`student_chair`, `teacher_chair`, `lab_stool`, `drafting_stool`, `folding_chair`, `stackable_modern_chair`, `reading_armchair`)
3. **Floor Tiles (5 — `1×1 m`, top flush `Z = 0`):** `tile_khmer_pattern`, `tile_ceramic_kh`, `tile_terrazzo`, `tile_wood_plank`, `tile_lab_slate`
4. **Doors, Windows & Wall (7):** `door_cambodia_double`, `door_classroom_single`, `door_sliding_glass`, `window_cambodia_louver`, `window_sliding_aluminum`, `window_clerestory`, `wall_segment_plain`
5. **Boards & Teaching (4):** `whiteboard`, `chalkboard`, `bulletin_board`, `podium`
6. **Storage & Decor (4):** `bookshelf`, `storage_cabinet`, `wall_clock`, `trash_bin`
7. **Equipment & Props (8):** `ceiling_fan`, `wall_fan`, `ac_split_unit`, `ceiling_projector`, `projector_screen`, `ceiling_light_led`, `water_dispenser`, `desktop_computer`
8. **Rigged Avatars (2):** `avatar_student_kh`, `avatar_teacher_kh`

## Rebuild & Audit Commands
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_classroom_pack.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_tables_pack.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_full_expansion.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_avatars_pack.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python qa_audit.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python qa_avatar_audit.py
```
