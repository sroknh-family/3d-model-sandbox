# Kahoot-Style Clean Anime 2D + 3D Mascot Pack

8 chunky, rounded, bold color-blocked vinyl-toy / Kahoot-style anime animal mascots with **NORMAL calm eyes** (white oval sclera + crisp dark pupil + tiny subtle dot glint, clean eyebrows, calm/confident mouth — **NO giant sparkly eyes, NO pink cheek blush, NO babyish `:3` mouths**).

Includes **both 2D drawn art** (cel-shaded ink-outlined concept & action PNG sheets + 8 crisp vector `.svg` portraits) and **rigged, animated 3D models** (`.glb`, `.usdz`, `.obj`, `.mtl`, `.stl`, `preview.png`).

## Cast (8 Mascots)
| ID | Name | Rig | Animations |
| --- | --- | --- | --- |
| `kahoot_cat` | Kahoot Cool Cat | Quadruped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_shiba` | Kahoot Shiba | Quadruped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_fox` | Kahoot Fox | Quadruped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_panda` | Kahoot Panda | Biped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_penguin` | Kahoot Cool Penguin | Biped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_duck` | Kahoot Mascot Duck | Biped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_frog` | Kahoot Chill Frog | Biped | `Idle`, `Walk`, `Sit`, `Emote` |
| `kahoot_elephant` | Kahoot Baby Elephant (ដំរីតូច) | Quadruped + Trunk | `Idle`, `Walk`, `Sit`, `Emote` |

## Embedded Animations (Blender 5.1 Slotted Actions -> NLA -> glTF)
- `Idle` (49 frames, looping) — subtle breath and calm look
- `Walk` (25 frames, looping) — snappy stride / waddle
- `Sit` (49 frames, looping) — relaxed sit grounded flush at `Z = 0.000`
- `Emote` (33 frames, looping) — clean friendly wave / paw lift / bounce

## Files
- `2d-art/cast_concept_2d.png` — 2D flat cel-shaded cast lineup with anime ink outlines
- `2d-art/actions_turnaround_2d.png` — 2D action sheet (`Idle`, `Walk`, `Sit`, `Emote`)
- `2d-art/svg_2d_icons_sheet.png` — 4x2 contact sheet of all 8 vector portraits
- `2d-art/svg/*.svg` — 8 standalone cel-shaded 2D SVG portraits (`256×256`)
- `renders/kahoot_3d_catalog.png` — 3D catalog sheet
- `renders/kahoot_3d_showcase.png` — 3D group showcase
- `renders/kahoot_animations_proof.png` — 3D animation pose proof
- `kahoot_showcase.{blend,glb,usdz}` — interactive 8-character showcase scene
- `kahoot_anime_assets.blend` — master Blender 5.1 rigged asset collection
- `assets/<id>/` — individual `.glb`, `.usdz`, `.obj`, `.mtl`, `.stl`, `preview.png`
- `manifest.json` — full metadata manifest

## Rebuild & QA Commands
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_kahoot_pack.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python render_2d_sheets.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python qa_kahoot_audit.py
```
