# Cute Anime 3D Animals Pack (12 Rigged & Animated Characters)

A kawaii chibi anime **12-animal rigged 3D character pack** built in **Blender 5.1.2** (Cycles Metal GPU), featuring soft velvety plush PBR shaders, oversized sparkling anime eyes with dual glowing catchlights, rosy blush ovals, Khmer names, and **4 embedded skeletal NLA animations** inside every `.glb`.

## 4 Embedded Animations (All 12 Animals)
1. `Idle` (looping, 49 frames @ 24 fps) — breathing, subtle head tilt, gentle ear/tail motion
2. `Walk` (looping, 25 frames @ 24 fps) — bouncy diagonal trot, bird waddle, or bunny/frog hop
3. `Sit` (looping, 49 frames @ 24 fps) — adorable upright puppy/kitty sit or chibi seated pose
4. `Happy` (looping, 33 frames @ 24 fps) — joyful bounce, ear perk, rapid tail wag, or wing flap

## Complete 12-Animal Catalog
| ID | Name | Khmer | Category | Rig |
| :--- | :--- | :--- | :--- | :--- |
| `anime_cat` | Cute Anime Kitten | ឆ្មាតូច | `pets` | Quadruped |
| `anime_shiba` | Cute Anime Shiba Puppy | ឆ្កែស៊ីបា | `pets` | Quadruped |
| `anime_bunny` | Cute Anime Chibi Bunny | ទន្សាយតូច | `pets` | Biped / Hopper |
| `anime_panda` | Cute Anime Baby Panda | ខ្លាឃ្មុំផេនដា | `kawaii` | Biped |
| `anime_fox` | Cute Anime Kitsune Fox | កញ្ជ្រោងតូច | `kawaii` | Quadruped |
| `anime_capybara` | Cute Anime Capybara (with Yuzu) | កាពីបារ៉ា | `kawaii` | Quadruped |
| `anime_penguin` | Cute Anime Baby Penguin | ភេនឃ្វីនតូច | `birds` | Biped / Bird |
| `anime_duck` | Cute Anime Yellow Duckling | ទាតូច | `birds` | Biped / Bird |
| `anime_owl` | Cute Anime Forest Owl | ទីទុយតូច | `birds` | Biped / Bird |
| `anime_elephant` | Cute Cambodian Baby Elephant | ដំរីតូចកម្ពុជា | `wild` | Quadruped + Trunk |
| `anime_bear` | Cute Anime Teddy Bear | ខ្លាឃ្មុំតូច | `wild` | Biped |
| `anime_frog` | Cute Anime Matcha Frog | កង្កែបតូច | `wild` | Biped / Hopper |

## Files & Previews
- `animals_showcase.usdz` / `.glb` / `.blend` — all 12 animals posed in a pastel meadow showcase
- `renders/animals_catalog.png` — 4×3 catalog grid (pink = pets, orange = kawaii, blue = birds, green = wild)
- `renders/animals_showcase.png` — pastel meadow showcase render
- `renders/animals_animations_proof.png` — `Idle | Walk | Sit | Happy` proof strip for `anime_cat` & `anime_panda`
- `assets/<id>/` — `<id>.glb` (skinned + 4 animations), `<id>.usdz`, `<id>.obj`/`.mtl`, `<id>.stl`, `preview.png`
- `manifest.json` — machine-readable catalog

## Rebuild & Audit Commands
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_animals_pack.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python qa_animals_audit.py
```
