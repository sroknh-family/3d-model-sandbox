"""
Copy-only organizer that builds a clean, browsable master library inside the
user's EXISTING fun-thing folder:
  /Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/

Combines ALL 82 modular 3D assets + full 2D cel-shaded & SVG art packs:
  - 54 Classroom & Cambodia School Sandbox assets (incl. 2 realistic rigged avatars)
  - 12 Cute Anime Rigged Animals
  -  8 True Kahoot!-Style Animal Mascots (3D + 2D cel sheets + 8 SVGs)
  -  8 True Kahoot!-Style Human Classroom Avatars (3D + 2D cel sheets + 8 SVGs)

STRICTLY COPY-ONLY: never deletes or modifies any existing file anywhere on the
Mac (including /Users/asuna/fun-thing and ~/.gemini/antigravity/scratch/*).
"""

import json
import os
import shutil

SCRATCH = "/Users/asuna/.gemini/antigravity/scratch"
CLS_DIR = os.path.join(SCRATCH, "classroom-sandbox-3d")
ANI_DIR = os.path.join(SCRATCH, "anime-animals-3d")
KAH_DIR = os.path.join(SCRATCH, "kahoot-anime-pack")
KHH_DIR = os.path.join(SCRATCH, "kahoot-humans-pack")
TBL_DIR = os.path.join(SCRATCH, "school-table-3d")
DEST = "/Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio"


def cp(src, dst):
    if not os.path.exists(src):
        print(f"[SKIP MISSING] {src}")
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    return True


def cp_tree(src, dst):
    if not os.path.exists(src):
        print(f"[SKIP MISSING DIR] {src}")
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return True


def category_folder(asset, source_pack):
    aid = asset["id"]
    cat = asset.get("category", "")
    region = asset.get("region", "international")
    if source_pack == "kahoot_humans":
        return "10-kahoot-humans-2d-and-3d"
    if source_pack == "kahoot":
        return "09-kahoot-anime-mascots-2d-and-3d"
    if source_pack == "animals":
        return "08-anime-animals-rigged"
    if cat == "avatars":
        return "07-avatars-rigged"
    if cat == "tables":
        return "01-tables-cambodia" if region == "cambodia" else "02-tables-modern-and-labs"
    if cat == "chairs":
        return "03-chairs-and-benches"
    if cat == "seating":
        return "02-tables-modern-and-labs" if "table" in aid else "03-chairs-and-benches"
    if cat == "teaching":
        return "02-tables-modern-and-labs" if "desk" in aid else ("03-chairs-and-benches" if "chair" in aid else "05-boards-storage-decor")
    if cat in ("tiles", "doors", "windows", "walls"):
        return "04-tiles-doors-windows-walls"
    if cat in ("boards", "storage", "decor"):
        return "05-boards-storage-decor"
    if cat in ("equipment", "props"):
        return "06-equipment-and-props"
    return "06-equipment-and-props"


def main():
    os.makedirs(DEST, exist_ok=True)

    # 1. Preview Gallery (01-preview-gallery/) — 28 PNG sheets & showcases
    gallery = [
        (os.path.join(CLS_DIR, "renders", "catalog_sheet.png"),                  "01_classroom_core_catalog.png"),
        (os.path.join(CLS_DIR, "renders", "tables_catalog_sheet.png"),           "02_tables_catalog.png"),
        (os.path.join(CLS_DIR, "renders", "chairs_catalog.png"),                 "03_chairs_catalog.png"),
        (os.path.join(CLS_DIR, "renders", "architecture_catalog.png"),           "04_tiles_doors_windows_catalog.png"),
        (os.path.join(CLS_DIR, "renders", "equipment_catalog.png"),              "05_equipment_and_props_catalog.png"),
        (os.path.join(ANI_DIR, "renders", "animals_catalog.png"),                "06_anime_animals_catalog.png"),
        (os.path.join(CLS_DIR, "renders", "classroom_overview.png"),             "07_classroom_demo_overview.png"),
        (os.path.join(CLS_DIR, "renders", "classroom_front.png"),                "08_classroom_demo_front.png"),
        (os.path.join(CLS_DIR, "renders", "tables_showcase.png"),                "09_tables_14_showroom.png"),
        (os.path.join(CLS_DIR, "renders", "cambodia_classroom.png"),             "10_cambodia_classroom_showcase.png"),
        (os.path.join(CLS_DIR, "renders", "modern_stem_classroom.png"),          "11_modern_stem_classroom_showcase.png"),
        (os.path.join(CLS_DIR, "renders", "avatar_showcase.png"),                "12_avatars_showcase.png"),
        (os.path.join(CLS_DIR, "renders", "avatar_walk_cycle.png"),              "13_avatars_walk_cycle.png"),
        (os.path.join(CLS_DIR, "renders", "avatar_sit_sequence.png"),            "14_avatars_sit_sequence.png"),
        (os.path.join(ANI_DIR, "renders", "animals_showcase.png"),               "15_anime_animals_showcase.png"),
        (os.path.join(ANI_DIR, "renders", "animals_animations_proof.png"),       "16_anime_animals_animations.png"),
        (os.path.join(KAH_DIR, "2d-art",  "cast_concept_2d.png"),                "17_kahoot_2d_cast_concept.png"),
        (os.path.join(KAH_DIR, "2d-art",  "actions_turnaround_2d.png"),          "18_kahoot_2d_action_sheet.png"),
        (os.path.join(KAH_DIR, "2d-art",  "svg_2d_icons_sheet.png"),             "19_kahoot_2d_svg_icons.png"),
        (os.path.join(KAH_DIR, "renders", "kahoot_3d_catalog.png"),              "20_kahoot_3d_catalog.png"),
        (os.path.join(KAH_DIR, "renders", "kahoot_3d_showcase.png"),             "21_kahoot_3d_showcase.png"),
        (os.path.join(KAH_DIR, "renders", "kahoot_animations_proof.png"),        "22_kahoot_3d_animations.png"),
        (os.path.join(KHH_DIR, "2d-art",  "humans_cast_2d.png"),                 "23_kahoot_humans_2d_cast.png"),
        (os.path.join(KHH_DIR, "2d-art",  "humans_actions_2d.png"),              "24_kahoot_humans_2d_actions.png"),
        (os.path.join(KHH_DIR, "2d-art",  "humans_svg_icons_sheet.png"),         "25_kahoot_humans_2d_svg_icons.png"),
        (os.path.join(KHH_DIR, "renders", "kahoot_humans_3d_catalog.png"),       "26_kahoot_humans_3d_catalog.png"),
        (os.path.join(KHH_DIR, "renders", "kahoot_humans_3d_showcase.png"),      "27_kahoot_humans_3d_showcase.png"),
        (os.path.join(KHH_DIR, "renders", "kahoot_humans_animations_proof.png"), "28_kahoot_humans_3d_animations.png"),
    ]
    for src, dst_name in gallery:
        cp(src, os.path.join(DEST, "01-preview-gallery", dst_name))

    # 2. Quick Look 3D Showcases (02-quicklook-3d-scenes/) — 10 USDZs
    ql_files = [
        (os.path.join(CLS_DIR, "cambodia_classroom_demo.usdz"),                         "cambodia_classroom_demo.usdz"),
        (os.path.join(CLS_DIR, "modern_stem_classroom_demo.usdz"),                      "modern_stem_classroom_demo.usdz"),
        (os.path.join(CLS_DIR, "classroom_demo.usdz"),                                  "classroom_demo.usdz"),
        (os.path.join(CLS_DIR, "tables_showcase.usdz"),                                 "tables_showcase.usdz"),
        (os.path.join(ANI_DIR, "animals_showcase.usdz"),                                "animals_showcase.usdz"),
        (os.path.join(KAH_DIR, "kahoot_showcase.usdz"),                                 "kahoot_showcase.usdz"),
        (os.path.join(KHH_DIR, "kahoot_humans_showcase.usdz"),                          "kahoot_humans_showcase.usdz"),
        (os.path.join(CLS_DIR, "assets", "avatar_student_kh", "avatar_student_kh.usdz"), "avatar_student_kh.usdz"),
        (os.path.join(CLS_DIR, "assets", "avatar_teacher_kh", "avatar_teacher_kh.usdz"), "avatar_teacher_kh.usdz"),
        (os.path.join(TBL_DIR, "school_table.usdz"),                                    "school_table.usdz"),
    ]
    for src, dst_name in ql_files:
        cp(src, os.path.join(DEST, "02-quicklook-3d-scenes", dst_name))

    # 3. Showcase GLBs, master .blend files & 2D art packs in 04-by-file-format/
    fmt_dir = os.path.join(DEST, "04-by-file-format")
    for src_glb in [
        os.path.join(CLS_DIR, "cambodia_classroom_demo.glb"),
        os.path.join(CLS_DIR, "modern_stem_classroom_demo.glb"),
        os.path.join(CLS_DIR, "classroom_demo.glb"),
        os.path.join(CLS_DIR, "tables_showcase.glb"),
        os.path.join(ANI_DIR, "animals_showcase.glb"),
        os.path.join(KAH_DIR, "kahoot_showcase.glb"),
        os.path.join(KHH_DIR, "kahoot_humans_showcase.glb"),
    ]:
        cp(src_glb, os.path.join(fmt_dir, "glb", os.path.basename(src_glb)))
    for src_usdz, name in ql_files:
        cp(src_usdz, os.path.join(fmt_dir, "usdz", name))

    for src_blend in [
        os.path.join(TBL_DIR, "school_table.blend"),
        os.path.join(CLS_DIR, "classroom_assets.blend"),
        os.path.join(CLS_DIR, "classroom_demo.blend"),
        os.path.join(CLS_DIR, "tables_assets.blend"),
        os.path.join(CLS_DIR, "tables_showcase.blend"),
        os.path.join(CLS_DIR, "expansion_assets.blend"),
        os.path.join(CLS_DIR, "cambodia_classroom_demo.blend"),
        os.path.join(CLS_DIR, "modern_stem_classroom_demo.blend"),
        os.path.join(CLS_DIR, "avatars_assets.blend"),
        os.path.join(ANI_DIR, "anime_animals_assets.blend"),
        os.path.join(ANI_DIR, "animals_showcase.blend"),
        os.path.join(KAH_DIR, "kahoot_anime_assets.blend"),
        os.path.join(KAH_DIR, "kahoot_showcase.blend"),
        os.path.join(KHH_DIR, "kahoot_humans_assets.blend"),
        os.path.join(KHH_DIR, "kahoot_humans_showcase.blend"),
    ]:
        cp(src_blend, os.path.join(fmt_dir, "blend", os.path.basename(src_blend)))

    # 2D art mirrors (6 PNG sheets + 16 vector SVGs)
    for png_src in [
        os.path.join(KAH_DIR, "2d-art", "cast_concept_2d.png"),
        os.path.join(KAH_DIR, "2d-art", "actions_turnaround_2d.png"),
        os.path.join(KAH_DIR, "2d-art", "svg_2d_icons_sheet.png"),
        os.path.join(KHH_DIR, "2d-art", "humans_cast_2d.png"),
        os.path.join(KHH_DIR, "2d-art", "humans_actions_2d.png"),
        os.path.join(KHH_DIR, "2d-art", "humans_svg_icons_sheet.png"),
    ]:
        cp(png_src, os.path.join(fmt_dir, "2d-art-png", os.path.basename(png_src)))
    cp_tree(os.path.join(KAH_DIR, "2d-art", "svg"), os.path.join(fmt_dir, "2d-art-svg"))
    cp_tree(os.path.join(KHH_DIR, "2d-art", "svg"), os.path.join(fmt_dir, "2d-art-svg"))

    cp_tree(os.path.join(CLS_DIR, "textures"), os.path.join(fmt_dir, "obj", "textures"))

    # 4. Copy all 82 individual assets into 03-assets-by-category/ + 04-by-file-format/
    cls_manifest = json.load(open(os.path.join(CLS_DIR, "manifest.json"), encoding="utf-8"))
    ani_manifest = json.load(open(os.path.join(ANI_DIR, "manifest.json"), encoding="utf-8"))
    kah_manifest = json.load(open(os.path.join(KAH_DIR, "manifest.json"), encoding="utf-8"))
    khh_manifest = json.load(open(os.path.join(KHH_DIR, "manifest.json"), encoding="utf-8"))

    master_assets = []
    cat_counts = {}

    for pack_name, base_dir, assets in [
        ("classroom",     CLS_DIR, cls_manifest["assets"]),
        ("animals",       ANI_DIR, ani_manifest["assets"]),
        ("kahoot",        KAH_DIR, kah_manifest["assets"]),
        ("kahoot_humans", KHH_DIR, khh_manifest["assets"]),
    ]:
        has_svg = pack_name in ("kahoot", "kahoot_humans")
        for asset in assets:
            aid = asset["id"]
            cfolder = category_folder(asset, pack_name)
            cat_counts[cfolder] = cat_counts.get(cfolder, 0) + 1

            src_asset_dir = os.path.join(base_dir, "assets", aid)
            dst_asset_dir = os.path.join(DEST, "03-assets-by-category", cfolder, aid)
            cp_tree(src_asset_dir, dst_asset_dir)

            if has_svg:
                cp(os.path.join(base_dir, "2d-art", "svg", f"{aid}.svg"), os.path.join(dst_asset_dir, f"{aid}.svg"))

            cp(os.path.join(src_asset_dir, f"{aid}.glb"),  os.path.join(fmt_dir, "glb", f"{aid}.glb"))
            cp(os.path.join(src_asset_dir, f"{aid}.usdz"), os.path.join(fmt_dir, "usdz", f"{aid}.usdz"))
            cp(os.path.join(src_asset_dir, f"{aid}.obj"),  os.path.join(fmt_dir, "obj", f"{aid}.obj"))
            cp(os.path.join(src_asset_dir, f"{aid}.mtl"),  os.path.join(fmt_dir, "obj", f"{aid}.mtl"))
            cp(os.path.join(src_asset_dir, f"{aid}.stl"),  os.path.join(fmt_dir, "stl", f"{aid}.stl"))
            cp(os.path.join(src_asset_dir, "preview.png"), os.path.join(fmt_dir, "previews", f"{aid}.png"))

            entry = dict(asset)
            entry["pack"] = pack_name
            entry["categoryFolder"] = cfolder
            entry["files"] = {
                "glb": f"03-assets-by-category/{cfolder}/{aid}/{aid}.glb",
                "usdz": f"03-assets-by-category/{cfolder}/{aid}/{aid}.usdz",
                "obj": f"03-assets-by-category/{cfolder}/{aid}/{aid}.obj",
                "mtl": f"03-assets-by-category/{cfolder}/{aid}/{aid}.mtl",
                "stl": f"03-assets-by-category/{cfolder}/{aid}/{aid}.stl",
                "preview": f"03-assets-by-category/{cfolder}/{aid}/preview.png",
            }
            if has_svg:
                entry["files"]["svg2d"] = f"03-assets-by-category/{cfolder}/{aid}/{aid}.svg"
            entry["formatMirror"] = {
                "glb": f"04-by-file-format/glb/{aid}.glb",
                "usdz": f"04-by-file-format/usdz/{aid}.usdz",
                "obj": f"04-by-file-format/obj/{aid}.obj",
                "mtl": f"04-by-file-format/obj/{aid}.mtl",
                "stl": f"04-by-file-format/stl/{aid}.stl",
                "preview": f"04-by-file-format/previews/{aid}.png",
            }
            if has_svg:
                entry["formatMirror"]["svg2d"] = f"04-by-file-format/2d-art-svg/{aid}.svg"
            master_assets.append(entry)

    # 5. Sandbox code & manifests (05-sandbox-code/)
    cp_tree(os.path.join(CLS_DIR, "avatar_controller"), os.path.join(DEST, "05-sandbox-code", "avatar_controller"))
    cp(os.path.join(CLS_DIR, "manifest.json"), os.path.join(DEST, "05-sandbox-code", "classroom_manifest.json"))
    cp(os.path.join(ANI_DIR, "manifest.json"), os.path.join(DEST, "05-sandbox-code", "animals_manifest.json"))
    cp(os.path.join(KAH_DIR, "manifest.json"), os.path.join(DEST, "05-sandbox-code", "kahoot_manifest.json"))
    cp(os.path.join(KHH_DIR, "manifest.json"), os.path.join(DEST, "05-sandbox-code", "kahoot_humans_manifest.json"))

    # 6. Source scripts & textures (06-source-scripts/)
    for fname in os.listdir(CLS_DIR):
        if fname.endswith(".py") or fname.endswith(".md"):
            cp(os.path.join(CLS_DIR, fname), os.path.join(DEST, "06-source-scripts", "classroom", fname))
    cp_tree(os.path.join(CLS_DIR, "textures"), os.path.join(DEST, "06-source-scripts", "classroom", "textures"))
    for fname in os.listdir(ANI_DIR):
        if fname.endswith(".py") or fname.endswith(".md"):
            cp(os.path.join(ANI_DIR, fname), os.path.join(DEST, "06-source-scripts", "anime-animals", fname))
    for fname in os.listdir(KAH_DIR):
        if fname.endswith(".py") or fname.endswith(".md"):
            cp(os.path.join(KAH_DIR, fname), os.path.join(DEST, "06-source-scripts", "kahoot-anime-pack", fname))
    cp_tree(os.path.join(KAH_DIR, "2d-art", "svg"), os.path.join(DEST, "06-source-scripts", "kahoot-anime-pack", "2d-art", "svg"))
    for fname in os.listdir(KHH_DIR):
        if fname.endswith(".py") or fname.endswith(".md"):
            cp(os.path.join(KHH_DIR, fname), os.path.join(DEST, "06-source-scripts", "kahoot-humans-pack", fname))
    cp_tree(os.path.join(KHH_DIR, "2d-art", "svg"), os.path.join(DEST, "06-source-scripts", "kahoot-humans-pack", "2d-art", "svg"))
    cp(os.path.join(TBL_DIR, "build_table.py"), os.path.join(DEST, "06-source-scripts", "school-table-original", "build_table.py"))
    cp(os.path.join(SCRATCH, "organize_fun_thing.py"), os.path.join(DEST, "06-source-scripts", "organize_fun_thing.py"))

    # 7. Master manifest.json
    master_manifest = {
        "name": "Classroom Sandbox 3D Studio — Master 3D & 2D Asset Library",
        "version": "3.0.0",
        "root": DEST,
        "totalAssets": len(master_assets),
        "categoryCounts": dict(sorted(cat_counts.items())),
        "art2d": {
            "animalsCastPng": "04-by-file-format/2d-art-png/cast_concept_2d.png",
            "animalsActionPng": "04-by-file-format/2d-art-png/actions_turnaround_2d.png",
            "animalsSvgSheetPng": "04-by-file-format/2d-art-png/svg_2d_icons_sheet.png",
            "humansCastPng": "04-by-file-format/2d-art-png/humans_cast_2d.png",
            "humansActionPng": "04-by-file-format/2d-art-png/humans_actions_2d.png",
            "humansSvgSheetPng": "04-by-file-format/2d-art-png/humans_svg_icons_sheet.png",
            "svgs": [f"04-by-file-format/2d-art-svg/{a['id']}.svg" for a in kah_manifest["assets"] + khh_manifest["assets"]],
        },
        "quickLookScenes": [f"02-quicklook-3d-scenes/{n}" for _, n in ql_files],
        "galleryImages": [f"01-preview-gallery/{n}" for _, n in gallery],
        "avatarController": {
            "conditions": "05-sandbox-code/avatar_controller/avatar_conditions.json",
            "module": "05-sandbox-code/avatar_controller/avatar_state_machine.js",
            "tests": "05-sandbox-code/avatar_controller/test_avatar_state_machine.mjs",
        },
        "assets": master_assets,
    }
    with open(os.path.join(DEST, "master_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(master_manifest, f, indent=2, ensure_ascii=False)

    # 8. Master README.md
    readme = f"""# Classroom Sandbox 3D Studio

Complete organized library inside `/Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/` containing **every 3D model, 2D cel-shaded art sheet, 2D SVG portrait, Quick Look scene, avatar controller, and Blender source script**.

**Total Modular 3D Assets:** `{len(master_assets)}` (54 Classroom & Cambodia School Sandbox objects + 12 Cute Anime Animals + 8 Kahoot! Animals + 8 Kahoot! Human Classroom Avatars)

## Folder Architecture
```text
classroom-sandbox-3d-studio/
├── README.md                              # You are here
├── master_manifest.json                   # Unified manifest for all {len(master_assets)} assets + 2D art
├── 01-preview-gallery/                    # 28 numbered catalog sheets, 2D art & showcase PNGs
├── 02-quicklook-3d-scenes/                # 10 interactive .usdz scenes (double-click/Space in Finder)
├── 03-assets-by-category/                 # Every asset's complete bundle (.glb/.usdz/.obj/.stl/preview.png)
│   ├── 01-tables-cambodia/                # {cat_counts.get('01-tables-cambodia', 0)} authentic Cambodian desks & tables
│   ├── 02-tables-modern-and-labs/         # {cat_counts.get('02-tables-modern-and-labs', 0)} modern & specialized lab/art tables
│   ├── 03-chairs-and-benches/             # {cat_counts.get('03-chairs-and-benches', 0)} Cambodian & modern chairs/benches/stools
│   ├── 04-tiles-doors-windows-walls/      # {cat_counts.get('04-tiles-doors-windows-walls', 0)} 1x1m floor tiles, doors, windows & wall
│   ├── 05-boards-storage-decor/           # {cat_counts.get('05-boards-storage-decor', 0)} boards, podium, storage, clock, bin
│   ├── 06-equipment-and-props/            # {cat_counts.get('06-equipment-and-props', 0)} fans, AC, projector, screen, LED, cooler, PC
│   ├── 07-avatars-rigged/                 # {cat_counts.get('07-avatars-rigged', 0)} realistic rigged Cambodian avatars (6 clips)
│   ├── 08-anime-animals-rigged/           # {cat_counts.get('08-anime-animals-rigged', 0)} rigged cute anime animals (4 clips)
│   ├── 09-kahoot-anime-mascots-2d-and-3d/ # {cat_counts.get('09-kahoot-anime-mascots-2d-and-3d', 0)} Kahoot! animal avatars (3D + 2D SVG, 4 clips)
│   └── 10-kahoot-humans-2d-and-3d/        # {cat_counts.get('10-kahoot-humans-2d-and-3d', 0)} Kahoot! human avatars (3D + 2D SVG, 5 clips)
├── 04-by-file-format/                     # Flat grab-bag sorted directly by format
│   ├── glb/                               # All GLBs (Three.js, Godot, Unity, web)
│   ├── usdz/                              # All USDZs (Apple Quick Look / AR)
│   ├── obj/                               # All OBJs + MTLs + shared textures/
│   ├── stl/                               # All STLs (3D printing / CAD)
│   ├── blend/                             # All 15 master Blender 5.1 project files
│   ├── previews/                          # All {len(master_assets)} asset thumbnails
│   ├── 2d-art-png/                        # 6 2D cel-shaded cast, action & SVG contact sheets
│   └── 2d-art-svg/                        # 16 standalone 2D vector portraits (.svg)
├── 05-sandbox-code/                       # Avatar state machine (conditions & statements) + manifests
└── 06-source-scripts/                     # Every Blender Python generator, QA script & procedural texture
```

## Quick Test (Avatar State Machine)
```bash
node 05-sandbox-code/avatar_controller/test_avatar_state_machine.mjs
```
"""
    with open(os.path.join(DEST, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"[DONE] Organized {len(master_assets)} assets + 2D art into {DEST}")
    for k, v in sorted(cat_counts.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
