"""
Build script for the 12-Table Classroom & Cambodia School Table Pack,
plus a 3D Showroom displaying all 14 table types together.

Additive only: preserves all existing assets in classroom-sandbox-3d/
and merges all 12 new tables into manifest.json (24 total assets).

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_tables_pack.py
"""

import json
import math
import os
import sys
import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

import bpy
import bmesh
from mathutils import Vector, Matrix

from classroom_builders import (
    BUILDERS as CORE_BUILDERS,
    build_materials,
    get_or_create_collection,
    link_to_collection,
    assign_single_mat,
)
from build_classroom_pack import (
    point_at,
    configure_cycles,
    compute_bounds,
    setup_thumbnail_studio,
    export_collection_assets,
    auto_frame_camera,
)
from table_builders import (
    TABLE_SPECS,
    TABLE_BUILDERS,
    generate_teak_texture,
    add_extended_table_materials,
)

TEX_DIR = os.path.join(OUT_DIR, "textures")
ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")


def load_all_materials():
    oak_a = bpy.data.images.load(os.path.join(TEX_DIR, "oak_albedo.png"))
    oak_r = bpy.data.images.load(os.path.join(TEX_DIR, "oak_roughness.png"))
    cork_a = bpy.data.images.load(os.path.join(TEX_DIR, "cork_albedo.png"))
    oak_a.colorspace_settings.name = 'sRGB'
    oak_r.colorspace_settings.name = 'Non-Color'
    cork_a.colorspace_settings.name = 'sRGB'
    teak_a = generate_teak_texture(TEX_DIR)
    mats = build_materials({"oak_albedo": oak_a, "oak_roughness": oak_r, "cork_albedo": cork_a})
    add_extended_table_materials(mats, teak_a, oak_r)
    return mats


def build_tables_catalog_sheet(thumb_paths, out_path):
    """Composite 12 table thumbnails into a 4x3 contact sheet:
    Warm amber-gold border = Cambodian tables (top 6); slate-blue = international (bottom 6)."""
    cols, rows = 4, 3
    tw, th = 640, 480
    pad = 16
    sheet_w = cols * tw + (cols + 1) * pad
    sheet_h = rows * th + (rows + 1) * pad
    canvas = np.full((sheet_h, sheet_w, 4), [0.92, 0.93, 0.95, 1.0], dtype=np.float32)

    for idx, (path, spec) in enumerate(zip(thumb_paths, TABLE_SPECS)):
        img = bpy.data.images.load(path)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)

        c = idx % cols
        r_top = idx // cols
        r_bl = (rows - 1) - r_top
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)

        border_col = [0.78, 0.52, 0.14, 1.0] if spec["region"] == "cambodia" else [0.24, 0.36, 0.52, 1.0]
        canvas[y0 - 5:y0 + th + 5, x0 - 5:x0 + tw + 5] = border_col
        canvas[y0:y0 + th, x0:x0 + tw] = arr

    out_img = bpy.data.images.new("tables_catalog_sheet", width=sheet_w, height=sheet_h, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[CATALOG] Saved {out_path}")


def build_and_export_tables():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = load_all_materials()
    studio_col, floor, lights, cam = setup_thumbnail_studio()
    configure_cycles(samples=32, res_x=640, res_y=480, exposure=-0.10)

    new_entries = []
    thumb_paths = []
    asset_cols = {}

    for spec in TABLE_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Table_{aid}")
        asset_cols[aid] = col
        TABLE_BUILDERS[aid](mats, col, prefix=aid)
        bpy.context.view_layer.update()

        bmin, bmax = compute_bounds(col)
        dims = bmax - bmin

        adir = os.path.join(ASSETS_DIR, aid)
        export_collection_assets(col, adir, aid)

        for other_id, other_col in asset_cols.items():
            hide = (other_id != aid)
            for o in other_col.objects:
                o.hide_render = hide

        # For Cambodia double desk, show slightly higher front-right angle so bench + top both pop
        if aid == "cambodia_double_desk":
            center = 0.5 * (bmin + bmax)
            cam.location = center + Vector((1.55, -1.75, 1.05))
            point_at(cam, center)
        else:
            auto_frame_camera(cam, bmin, bmax, "floor")

        thumb_path = os.path.join(adir, "preview.png")
        bpy.context.scene.render.filepath = thumb_path
        bpy.ops.render.render(write_still=True)
        thumb_paths.append(thumb_path)
        print(f"[TABLE] {aid}: {dims.x:.3f} x {dims.y:.3f} x {dims.z:.3f} m")

        entry = {
            "id": aid,
            "name": spec["name"],
            "category": spec["category"],
            "region": spec["region"],
            "seats": spec["seats"],
            "placement": spec["placement"],
            "defaultMountHeightM": spec["defaultMountHeightM"],
            "dimensionsM": {
                "width": round(float(dims.x), 3),
                "depth": round(float(dims.y), 3),
                "height": round(float(dims.z), 3),
            },
            "files": {
                "glb": f"assets/{aid}/{aid}.glb",
                "usdz": f"assets/{aid}/{aid}.usdz",
                "obj": f"assets/{aid}/{aid}.obj",
                "mtl": f"assets/{aid}/{aid}.mtl",
                "stl": f"assets/{aid}/{aid}.stl",
                "preview": f"assets/{aid}/preview.png",
            },
        }
        if "nameKm" in spec:
            entry["nameKm"] = spec["nameKm"]
        new_entries.append(entry)

    # Unhide & save tables_assets.blend
    for c in asset_cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    blend_path = os.path.join(OUT_DIR, "tables_assets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[BLEND] Saved {blend_path}")

    # Merge into manifest.json (preserve existing 12 assets!)
    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    existing_by_id = {a["id"]: a for a in manifest.get("assets", [])}
    ordered = list(manifest.get("assets", []))
    for entry in new_entries:
        if entry["id"] in existing_by_id:
            idx = next(i for i, a in enumerate(ordered) if a["id"] == entry["id"])
            ordered[idx] = entry
        else:
            ordered.append(entry)
    manifest["assets"] = ordered
    manifest["version"] = "1.1.0"
    manifest["tablesShowcase"] = {
        "blend": "tables_showcase.blend",
        "glb": "tables_showcase.glb",
        "usdz": "tables_showcase.usdz",
        "renders": [
            "renders/tables_catalog_sheet.png",
            "renders/tables_showcase.png",
        ],
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[MANIFEST] Updated {manifest_path} -> {len(ordered)} total assets")

    build_tables_catalog_sheet(thumb_paths, os.path.join(RENDERS_DIR, "tables_catalog_sheet.png"))


def build_tables_showcase():
    """Place ALL 14 table types (6 Cambodia + 8 International) in 3 clean gallery rows."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = load_all_materials()

    floor_col = get_or_create_collection("Showroom_Floor")
    tables_col = get_or_create_collection("Showroom_Tables")
    studio_col = get_or_create_collection("Studio")

    # Studio floor
    mesh_f = bpy.data.meshes.new("Showroom_BaseFloor")
    fl = bpy.data.objects.new("Showroom_BaseFloor", mesh_f)
    link_to_collection(fl, floor_col)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=64, radius=48.0)
    bm.to_mesh(mesh_f)
    bm.free()
    mat_fl = bpy.data.materials.new("Showroom_FloorMat")
    bsdf = mat_fl.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.83, 0.84, 0.86, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.86
    bsdf.inputs["Specular IOR Level"].default_value = 0.16
    fl.data.materials.append(mat_fl)

    # All 14 tables arranged in 3 tidy rows (computed dynamically by width + gap so zero overlap)
    rows = [
        # Back row: all 6 Cambodian school / university tables
        (2.15, 0.45, [
            ("cambodia_double_desk", TABLE_BUILDERS),
            ("cambodia_steel_double_desk", TABLE_BUILDERS),
            ("cambodia_lecture_bench", TABLE_BUILDERS),
            ("cambodia_teacher_desk", TABLE_BUILDERS),
            ("cambodia_tablet_arm_chair", TABLE_BUILDERS),
            ("cambodia_folding_table", TABLE_BUILDERS),
        ]),
        # Middle row: 4 specialized / teacher international tables
        (0.10, 0.55, [
            ("teacher_desk", CORE_BUILDERS),
            ("computer_lab_desk", TABLE_BUILDERS),
            ("science_lab_table", TABLE_BUILDERS),
            ("drafting_art_table", TABLE_BUILDERS),
        ]),
        # Front row: 4 core classroom tables
        (-1.85, 0.55, [
            ("student_table", CORE_BUILDERS),
            ("single_student_desk", TABLE_BUILDERS),
            ("round_group_table", TABLE_BUILDERS),
            ("trapezoid_table", TABLE_BUILDERS),
        ]),
    ]

    for r_idx, (ry, gap, items) in enumerate(rows):
        built = []
        total_w = 0.0
        for aid, builder_dict in items:
            col_tmp = get_or_create_collection(f"_Show_{aid}")
            root = builder_dict[aid](mats, col_tmp, prefix=f"SH_{aid}")
            bpy.context.view_layer.update()
            bmin, bmax = compute_bounds(col_tmp)
            w = float(bmax.x - bmin.x)
            built.append((root, col_tmp, w))
            total_w += w
        total_w += gap * (len(built) - 1)
        cur_x = -total_w * 0.5
        for root, col_tmp, w in built:
            root.location = Vector((cur_x + w * 0.5, ry, 0.0))
            for o in list(col_tmp.objects):
                link_to_collection(o, tables_col)
            bpy.data.collections.remove(col_tmp)
            cur_x += w + gap

    bpy.context.view_layer.update()

    # Export showroom GLB & USDZ (tables only)
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in tables_col.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    sh_glb = os.path.join(OUT_DIR, "tables_showcase.glb")
    sh_usdz = os.path.join(OUT_DIR, "tables_showcase.usdz")
    bpy.ops.export_scene.gltf(
        filepath=sh_glb, export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    bpy.ops.wm.usd_export(
        filepath=sh_usdz, selected_objects_only=True, export_materials=True,
        export_textures_mode='NEW', overwrite_textures=True,
        export_lights=False, export_cameras=False, export_uvmaps=True, export_normals=True,
    )
    print(f"[SHOWCASE] Exported {sh_glb} & {sh_usdz}")

    # Studio lights & elevated wide camera framing all 14 tables
    world = bpy.data.worlds.new("Show_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.81, 0.83, 0.86, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    def _slight(name, loc, target, energy, color, sx, sy):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.shape = 'RECTANGLE'
        ld.size = sx
        ld.size_y = sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        link_to_collection(lo, studio_col)
        point_at(lo, target)

    _slight("Key",  (7.5, -7.0, 8.2), (0.0, 0.2, 0.5), 1400.0, (1.00, 0.96, 0.90), 8.0, 5.0)
    _slight("Fill", (-8.0, -5.5, 6.0), (0.0, 0.2, 0.5), 680.0, (0.90, 0.94, 1.00), 9.0, 5.0)
    _slight("Rim",  (0.0,   7.5, 7.2), (0.0, 0.2, 0.6), 720.0, (0.98, 0.99, 1.00), 10.0, 4.0)

    cam_d = bpy.data.cameras.new("Show_Cam")
    cam_d.lens = 36.0
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Show_Cam", cam_d)
    cam.location = Vector((6.20, -9.20, 5.45))
    link_to_collection(cam, studio_col)
    point_at(cam, (0.0, 0.25, 0.48))
    bpy.context.scene.camera = cam

    configure_cycles(samples=64, res_x=1600, res_y=900, exposure=-0.10)
    out_png = os.path.join(RENDERS_DIR, "tables_showcase.png")
    bpy.context.scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[SHOWCASE] Rendered {out_png}")

    bpy.ops.file.pack_all()
    sh_blend = os.path.join(OUT_DIR, "tables_showcase.blend")
    bpy.ops.wm.save_as_mainfile(filepath=sh_blend)
    print(f"[BLEND] Saved {sh_blend}")


def main():
    build_and_export_tables()
    build_tables_showcase()
    print("[DONE] 12-Table Classroom & Cambodia Pack complete.")


if __name__ == "__main__":
    main()
