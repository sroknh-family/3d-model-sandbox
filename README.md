# 3D Model Sandbox — Classroom & Avatar Studio

Complete 3D classroom asset library and standalone interactive **3D Avatar Studio & Live Classroom Sandbox** web app (`avatar-sandbox-app/`), built with **Three.js + TypeScript + Vite + Blender 5.1**.

## What's Inside

### 1. Interactive Web App (`avatar-sandbox-app/`)
Standalone 3D Avatar Editor & Live 30-Student Classroom Sandbox running smoothly on low-end mobile devices (Smart 120Hz / Max 120 FPS / Eco Battery modes, 1-draw-call baked classroom avatars, virtual mobile joystick + vertical elevation pad, SSE multi-tab live attendance walk-in, and 2D fallback):

- **72 Verified Modular GLB Assets** sharing one canonical 22-bone `SharedRig` (`max_IBM_diff == 0.00000000`) with 5 animations (`idle`, `walk`, `sit_down`, `sitting`, `wave`):
  - **Form 1 — Modern Anime / VRoid / Zepeto Teen Student (`15` GLBs):** `base_human_form.glb` (Teen Boy), `base_human_form_soft.glb` (Teen Girl), 4 sculpted hairstyles, school uniform / tee / hoodie, trousers / pleated skirt / shorts, loafers / sneakers, and round glasses — with live skin, eye, hair, and outfit color customization.
  - **Roblox R15 & UGC Pack (`17` GLBs):** 5 R15 bases + 12 UGC hairstyles, hats, faces, outfits, and shoes.
  - **Creative Avatar Drop (`12` GLBs):** Astro Bot, Axolotl, Starlight Mage, Cyber Visor & Hover Kicks.
  - **Dark Knight Pack (`5` GLBs)** & **Stylized Chibi Cast (`23` GLBs).**

#### Quick Start (Web App)
```bash
cd avatar-sandbox-app
pnpm install
pnpm dev
```
Open `http://localhost:5179/`:
- `?tab=editor` — 3D Avatar Studio Editor (rotate, Full / Head / 2D modes, live color swatches, Save & Enter Class)
- `?tab=classroom` — Live 30-Student Classroom Walk-in & Mobile Teacher Joystick
- `?tab=step-a` — Shared-Body Clothing Compatibility Sandbox

#### Tests & Verification
```bash
cd avatar-sandbox-app
node tests/pathfinder.test.mjs
node tests/powerController.test.mjs
node tests/teacherControls.test.mjs
pnpm typecheck
pnpm build
python3 blender/qa_redesign.py
```

#### Rebuilding Form 1 Human Base Meshes (Optional)
All 72 ready-to-use `.glb` files plus the calibrated `avatar-sandbox-app/blender/sources/studio_form1_master.blend` and `studio_landmarks.json` are already included in this repo.
If you want to regenerate Form 1 bases from the upstream CC0 source pack using Blender 5.1, download **Blender Studio Human Base Meshes v1.4.1 (CC0)** from [blender.org/download/demo-files](https://www.blender.org/download/demo-files/#human-base-meshes) and extract `human_base_meshes_bundle.blend` into:
```text
avatar-sandbox-app/blender/sources/human-base-meshes-v1.4.1/human-base-meshes-bundle-v1.4.1/human_base_meshes_bundle.blend
```

---

### 2. Classroom & Character 3D Asset Studio Library (`82` Modular Assets)
Every Cambodian & modern classroom object, rigged character, 2D art sheet, Quick Look `.usdz` scene, and Blender generator script organized both by category and by file format:

```text
.
├── README.md                              # Project overview & setup
├── master_manifest.json                   # Unified manifest for all 82 classroom/cast assets + 2D art
├── avatar-sandbox-app/                    # Standalone Vite + Three.js 3D Avatar Studio & Classroom app (72 GLBs)
│   ├── src/                               # Three.js engine, soft-cel shader, avatar baker, pathfinder, joystick
│   ├── server/                            # Vite dev API & SSE live classroom sync
│   ├── data/                              # Avatar catalog, profiles & classroom state
│   ├── public/avatars/                    # 72 verified GLBs + 2D thumbnails
│   ├── blender/                           # Blender 5.1 Python builders, QA validator & proof renders
│   └── tests/                             # Unit tests (pathfinder, power controller, teacher controls)
├── 01-preview-gallery/                    # 28 numbered catalog sheets, 2D art & showcase PNGs
├── 02-quicklook-3d-scenes/                # 10 interactive .usdz scenes (Apple Quick Look)
├── 03-assets-by-category/                 # Complete asset bundles (.glb/.usdz/.obj/.stl/preview.png)
│   ├── 01-tables-cambodia/                # 6 Cambodian school desks & tables
│   ├── 02-tables-modern-and-labs/         # 8 modern & specialized lab/art tables
│   ├── 03-chairs-and-benches/             # 10 Cambodian & modern chairs/benches/stools
│   ├── 04-tiles-doors-windows-walls/      # 12 1x1m floor tiles, doors, windows & wall
│   ├── 05-boards-storage-decor/           # 8 boards, podium, storage, clock, bin
│   ├── 06-equipment-and-props/            # 8 fans, AC, projector, screen, LED, cooler, PC
│   ├── 07-avatars-rigged/                 # 2 realistic rigged Cambodian avatars (6 clips)
│   ├── 08-anime-animals-rigged/           # 12 rigged cute anime animals (4 clips)
│   ├── 09-kahoot-anime-mascots-2d-and-3d/ # 8 Kahoot-style animal avatars (3D + 2D SVG, 4 clips)
│   └── 10-kahoot-humans-2d-and-3d/        # 8 Kahoot-style human avatars (3D + 2D SVG, 5 clips)
├── 04-by-file-format/                     # Flat archive sorted by format (glb, usdz, obj, stl, blend, previews, 2d-art)
├── 05-sandbox-code/                       # Avatar state machine (conditions & statements) + manifests
└── 06-source-scripts/                     # Blender Python generators, QA scripts & procedural textures
```

#### Quick Test (Avatar State Machine)
```bash
node 05-sandbox-code/avatar_controller/test_avatar_state_machine.mjs
```

## License & Attribution
- Form 1 human base mesh topology is adapted from the official **Blender Studio Human Base Meshes v1.4.1** (CC0 Public Domain).
