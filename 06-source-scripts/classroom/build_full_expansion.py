"""
Master expansion build script for the 52-object Modular 3D Classroom &
Cambodia School Sandbox Kit (Blender 5.1+, Cycles Metal GPU).

Additive only: preserves all 24 existing assets in classroom-sandbox-3d/
and adds 28 new assets:
  - 8 chairs & seating (chair_builders.py)
  - 12 architecture & tiles (architecture_builders.py)
  - 8 equipment & props (equipment_builders.py)

Generates:
  - assets/<id>/<id>.{glb,usdz,obj,mtl,stl} & preview.png for all 28 new assets
  - expansion_assets.blend (packed textures, all 28 assets)
  - Updated manifest.json (v2.0.0, 52 total assets)
  - renders/chairs_catalog.png, architecture_catalog.png, equipment_catalog.png
  - cambodia_classroom_demo.{blend,glb,usdz} + renders/cambodia_classroom.png
  - modern_stem_classroom_demo.{blend,glb,usdz} + renders/modern_stem_classroom.png

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_full_expansion.py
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
from mathutils import Vector, Matrix, Euler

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
)
from table_builders import (
    TABLE_BUILDERS,
    generate_teak_texture,
    add_extended_table_materials,
)
from chair_builders import CHAIR_SPECS, CHAIR_BUILDERS, add_chair_materials
from architecture_builders import ARCH_SPECS, ARCH_BUILDERS, add_architecture_materials
from equipment_builders import EQUIP_SPECS, EQUIP_BUILDERS, add_equipment_materials

TEX_DIR = os.path.join(OUT_DIR, "textures")
ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")

ALL_NEW_SPECS = CHAIR_SPECS + ARCH_SPECS + EQUIP_SPECS
ALL_NEW_BUILDERS = {}
ALL_NEW_BUILDERS.update(CHAIR_BUILDERS)
ALL_NEW_BUILDERS.update(ARCH_BUILDERS)
ALL_NEW_BUILDERS.update(EQUIP_BUILDERS)


def load_full_materials():
    oak_a = bpy.data.images.load(os.path.join(TEX_DIR, "oak_albedo.png"))
    oak_r = bpy.data.images.load(os.path.join(TEX_DIR, "oak_roughness.png"))
    cork_a = bpy.data.images.load(os.path.join(TEX_DIR, "cork_albedo.png"))
    oak_a.colorspace_settings.name = 'sRGB'
    oak_r.colorspace_settings.name = 'Non-Color'
    cork_a.colorspace_settings.name = 'sRGB'

    teak_a = generate_teak_texture(TEX_DIR) if not os.path.isfile(os.path.join(TEX_DIR, "teak_kh_albedo.png")) \
        else bpy.data.images.load(os.path.join(TEX_DIR, "teak_kh_albedo.png"))
    teak_a.colorspace_settings.name = 'sRGB'

    mats = build_materials({"oak_albedo": oak_a, "oak_roughness": oak_r, "cork_albedo": cork_a})
    add_extended_table_materials(mats, teak_a, oak_r)
    add_chair_materials(mats, TEX_DIR)
    add_architecture_materials(mats, TEX_DIR)
    add_equipment_materials(mats, TEX_DIR)
    return mats


def frame_asset_camera(cam, bmin, bmax, spec):
    center = 0.5 * (bmin + bmax)
    dims = bmax - bmin
    radius = max(dims.length * 0.5, 0.14)
    fov_v = 2.0 * math.atan((cam.data.sensor_width * 0.75 * 0.5) / cam.data.lens)
    dist = (radius / math.sin(fov_v * 0.5)) * 1.18

    placement = spec["placement"]
    if placement == "floor_tile":
        direction = Vector((0.32, -0.52, 0.92)).normalized()
        dist = (radius / math.sin(fov_v * 0.5)) * 1.05
    elif placement == "ceiling":
        direction = Vector((0.64, -0.76, -0.34)).normalized()
        dist = (radius / math.sin(fov_v * 0.5)) * 1.04
    elif placement == "wall":
        direction = Vector((0.38, -0.90, 0.16)).normalized()
    else:
        direction = Vector((0.62, -0.74, 0.42)).normalized()

    cam.location = center + direction * dist
    point_at(cam, center)


def build_contact_sheet(thumb_paths, specs, out_path, cols=4):
    rows = math.ceil(len(specs) / cols)
    tw, th = 640, 480
    pad = 16
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.92, 0.93, 0.95, 1.0], dtype=np.float32)

    for idx, (path, spec) in enumerate(zip(thumb_paths, specs)):
        img = bpy.data.images.load(path)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)
        c = idx % cols
        r_bl = (rows - 1) - (idx // cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)
        bcol = [0.78, 0.52, 0.14, 1.0] if spec.get("region") == "cambodia" else [0.24, 0.36, 0.52, 1.0]
        canvas[y0 - 5:y0 + th + 5, x0 - 5:x0 + tw + 5] = bcol
        canvas[y0:y0 + th, x0:x0 + tw] = arr

    out_img = bpy.data.images.new(os.path.basename(out_path), width=sw, height=sh, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[CATALOG] Saved {out_path} ({sw}x{sh})")


def build_and_export_expansion():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = load_full_materials()
    studio_col, floor, lights, cam = setup_thumbnail_studio()
    # Add subtle low bounce light so ceiling fixture undersides & deep shadows read crisp
    ld_low = bpy.data.lights.new("Bounce_Low", type='AREA')
    ld_low.energy = 85.0
    ld_low.color = (0.96, 0.98, 1.0)
    ld_low.shape = 'RECTANGLE'
    ld_low.size = 3.2
    ld_low.size_y = 2.6
    lo_low = bpy.data.objects.new("Bounce_Low", ld_low)
    lo_low.location = Vector((0.8, -1.8, -1.6))
    link_to_collection(lo_low, studio_col)
    point_at(lo_low, (0, 0, 0))

    configure_cycles(samples=32, res_x=640, res_y=480, exposure=-0.08)

    new_entries = []
    thumbs_by_id = {}
    asset_cols = {}

    for spec in ALL_NEW_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Exp_{aid}")
        asset_cols[aid] = col
        ALL_NEW_BUILDERS[aid](mats, col, prefix=aid)
        bpy.context.view_layer.update()

        bmin, bmax = compute_bounds(col)
        dims = bmax - bmin

        adir = os.path.join(ASSETS_DIR, aid)
        export_collection_assets(col, adir, aid)

        for oid, ocol in asset_cols.items():
            hide = (oid != aid)
            for o in ocol.objects:
                o.hide_render = hide

        # Hide studio floor for tiles, ceiling fixtures, and non-ground wall items
        hide_floor = spec["placement"] in ("floor_tile", "ceiling") or (
            spec["placement"] == "wall" and spec.get("defaultMountHeightM", 0.0) > 0.0
        )
        floor.hide_render = hide_floor
        # Keep low bounce active only for ceiling fixtures so floor renders stay grounded
        lo_low.hide_render = (spec["placement"] != "ceiling")

        frame_asset_camera(cam, bmin, bmax, spec)
        tpath = os.path.join(adir, "preview.png")
        bpy.context.scene.render.filepath = tpath
        bpy.ops.render.render(write_still=True)
        thumbs_by_id[aid] = tpath
        print(f"[EXP] {aid:26s} {spec['placement']:10s} {dims.x:.3f}x{dims.y:.3f}x{dims.z:.3f}m")

        entry = {
            "id": aid,
            "name": spec["name"],
            "category": spec["category"],
            "region": spec.get("region", "international"),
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
        if "seats" in spec:
            entry["seats"] = spec["seats"]
        if spec.get("centeredInWall"):
            entry["centeredInWall"] = True
        new_entries.append(entry)

    # Restore visibility & save expansion_assets.blend
    floor.hide_render = False
    lo_low.hide_render = False
    for c in asset_cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    exp_blend = os.path.join(OUT_DIR, "expansion_assets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=exp_blend)
    print(f"[BLEND] Saved {exp_blend}")

    # Merge into manifest.json cleanly (preserve prior 24 assets -> 52 total)
    mpath = os.path.join(OUT_DIR, "manifest.json")
    with open(mpath, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    ordered = list(manifest.get("assets", []))
    idx_by_id = {a["id"]: i for i, a in enumerate(ordered)}
    for e in new_entries:
        if e["id"] in idx_by_id:
            ordered[idx_by_id[e["id"]]] = e
        else:
            ordered.append(e)
    manifest["assets"] = ordered
    manifest["version"] = "2.0.0"
    manifest["fullShowcases"] = {
        "cambodiaClassroom": {
            "blend": "cambodia_classroom_demo.blend",
            "glb": "cambodia_classroom_demo.glb",
            "usdz": "cambodia_classroom_demo.usdz",
            "render": "renders/cambodia_classroom.png",
        },
        "modernStemClassroom": {
            "blend": "modern_stem_classroom_demo.blend",
            "glb": "modern_stem_classroom_demo.glb",
            "usdz": "modern_stem_classroom_demo.usdz",
            "render": "renders/modern_stem_classroom.png",
        },
        "catalogs": [
            "renders/catalog_sheet.png",
            "renders/tables_catalog_sheet.png",
            "renders/chairs_catalog.png",
            "renders/architecture_catalog.png",
            "renders/equipment_catalog.png",
        ],
    }
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[MANIFEST] Updated {mpath} -> {len(ordered)} total assets")

    # Build 3 catalog contact sheets
    build_contact_sheet([thumbs_by_id[s["id"]] for s in CHAIR_SPECS], CHAIR_SPECS,
                        os.path.join(RENDERS_DIR, "chairs_catalog.png"), cols=4)
    build_contact_sheet([thumbs_by_id[s["id"]] for s in ARCH_SPECS], ARCH_SPECS,
                        os.path.join(RENDERS_DIR, "architecture_catalog.png"), cols=4)
    build_contact_sheet([thumbs_by_id[s["id"]] for s in EQUIP_SPECS], EQUIP_SPECS,
                        os.path.join(RENDERS_DIR, "equipment_catalog.png"), cols=4)


# ---------------------------------------------------------------------------
# Segmented Wall Helper (guarantees zero plaster clipping through doors/windows)
# ---------------------------------------------------------------------------
def _make_box(name, size_xyz, center_xyz, mat, col):
    mesh = bpy.data.meshes.new(name)
    o = bpy.data.objects.new(name, mesh)
    link_to_collection(o, col)
    o.location = Vector(center_xyz)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size_xyz, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    assign_single_mat(o, mat)
    return o


def _build_left_wall_with_openings(wall_x_center, y_min, y_max, wall_h, thickness, openings, mats, col):
    """Build left wall (normal +X) along Y with exact rectangular openings:
    openings = list of (y0, y1, z0, z1)."""
    mat_w = mats["wall_plaster"]
    mat_b = mats["baseboard_dark"]
    ops_sorted = sorted(openings, key=lambda t: t[0])
    cur_y = y_min
    idx = 0
    for y0, y1, z0, z1 in ops_sorted:
        if y0 > cur_y + 1e-3:
            pw = y0 - cur_y
            _make_box(f"LeftPier_{idx}", (thickness, pw, wall_h), (wall_x_center, cur_y + pw * 0.5, wall_h * 0.5), mat_w, col)
            _make_box(f"LeftBase_{idx}", (0.018, pw, 0.10), (wall_x_center + thickness * 0.5 + 0.009, cur_y + pw * 0.5, 0.05), mat_b, col)
            idx += 1
        ow = y1 - y0
        oyc = 0.5 * (y0 + y1)
        if z0 > 1e-3:
            _make_box(f"LeftSill_{idx}", (thickness, ow, z0), (wall_x_center, oyc, z0 * 0.5), mat_w, col)
            _make_box(f"LeftBaseOp_{idx}", (0.018, ow, 0.10), (wall_x_center + thickness * 0.5 + 0.009, oyc, 0.05), mat_b, col)
        if z1 < wall_h - 1e-3:
            hh = wall_h - z1
            _make_box(f"LeftHeader_{idx}", (thickness, ow, hh), (wall_x_center, oyc, z1 + hh * 0.5), mat_w, col)
        cur_y = y1
        idx += 1
    if y_max > cur_y + 1e-3:
        pw = y_max - cur_y
        _make_box(f"LeftPier_End", (thickness, pw, wall_h), (wall_x_center, cur_y + pw * 0.5, wall_h * 0.5), mat_w, col)
        _make_box(f"LeftBase_End", (0.018, pw, 0.10), (wall_x_center + thickness * 0.5 + 0.009, cur_y + pw * 0.5, 0.05), mat_b, col)


def _lookup_builder(aid):
    if aid in CORE_BUILDERS:
        return CORE_BUILDERS[aid]
    if aid in TABLE_BUILDERS:
        return TABLE_BUILDERS[aid]
    return ALL_NEW_BUILDERS[aid]


def _setup_room_lighting(studio_col, cam_loc, cam_target, lens=28.0):
    world = bpy.data.worlds.new("Room_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.78, 0.82, 0.88, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    def _l(name, loc, tgt, energy, col_rgb, sx, sy):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.color = col_rgb
        ld.shape = 'RECTANGLE'
        ld.size = sx
        ld.size_y = sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        link_to_collection(lo, studio_col)
        point_at(lo, tgt)

    # Warm sunlight streaming through left windows + soft overhead studio fill
    _l("Sun_Window", (-5.5, 0.5, 2.4), (0.8, 0.4, 0.8), 850.0, (1.00, 0.94, 0.84), 3.6, 2.2)
    _l("Room_Key",   (4.8, -4.0, 5.2), (-0.4, 0.3, 0.8), 640.0, (1.00, 0.97, 0.92), 3.8, 3.0)
    _l("Room_Fill",  (0.5, -1.8, 4.4), ( 0.0, 0.5, 0.9), 260.0, (0.90, 0.94, 1.00), 4.6, 3.6)

    cam_d = bpy.data.cameras.new("Room_Cam")
    cam_d.lens = lens
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Room_Cam", cam_d)
    cam.location = Vector(cam_loc)
    link_to_collection(cam, studio_col)
    point_at(cam, cam_target)
    bpy.context.scene.camera = cam
    return cam


def _export_and_render_demo(stem, render_name, shell_col, furn_col, studio_col, cam_loc, cam_target, lens=28.0):
    _setup_room_lighting(studio_col, cam_loc, cam_target, lens=lens)
    bpy.context.view_layer.update()

    # Export shell + furniture (no lights/camera)
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for c in (shell_col, furn_col) for o in c.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    glb = os.path.join(OUT_DIR, f"{stem}.glb")
    usdz = os.path.join(OUT_DIR, f"{stem}.usdz")
    bpy.ops.export_scene.gltf(
        filepath=glb, export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    bpy.ops.wm.usd_export(
        filepath=usdz, selected_objects_only=True, export_materials=True,
        export_textures_mode='NEW', overwrite_textures=True,
        export_lights=False, export_cameras=False, export_uvmaps=True, export_normals=True,
    )
    print(f"[DEMO] Exported {stem}.glb & {stem}.usdz")

    configure_cycles(samples=64, res_x=1440, res_y=960, exposure=-0.10)
    out_png = os.path.join(RENDERS_DIR, render_name)
    bpy.context.scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[DEMO] Rendered {render_name}")

    bpy.ops.file.pack_all()
    bpath = os.path.join(OUT_DIR, f"{stem}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=bpath)
    print(f"[BLEND] Saved {bpath}")


def build_cambodia_classroom_demo():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = load_full_materials()
    shell_col = get_or_create_collection("Shell")
    furn_col = get_or_create_collection("Furniture")
    studio_col = get_or_create_collection("Studio")

    def place(aid, loc, rot_z=0.0, tag="", col=furn_col):
        root = _lookup_builder(aid)(mats, col, prefix=f"{aid}_{tag}" if tag else aid)
        root.location = Vector(loc)
        root.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
        return root

    # 7x6 modular Khmer heritage pattern floor tiles (top flush at Z=0.000)
    for ix in range(7):
        for iy in range(6):
            tx = -3.0 + ix * 1.0
            ty = -2.5 + iy * 1.0
            place("tile_khmer_pattern", (tx, ty, 0.0), tag=f"{ix}_{iy}", col=shell_col)

    # Teaching wall (Y=+3.08, inner face +3.00) + Left wall with real window & door openings
    _make_box("Teach_Wall", (7.16, 0.16, 3.00), (-0.08, 3.08, 1.50), mats["wall_plaster"], shell_col)
    _make_box("Teach_Base", (7.00, 0.018, 0.10), (0.0, 2.991, 0.05), mats["baseboard_dark"], shell_col)

    # Openings on left wall (X=-3.48 center, inner face -3.40)
    _build_left_wall_with_openings(
        -3.48, -3.00, 3.00, 3.00, 0.16,
        [
            (-2.90, -1.30, 0.00, 2.50),  # door_cambodia_double
            (-1.05,  0.35, 0.90, 2.25),  # window_cambodia_louver #2
            ( 0.85,  2.25, 0.90, 2.25),  # window_cambodia_louver #1
        ],
        mats, shell_col,
    )
    place("door_cambodia_double",   (-3.48, -2.10, 0.00), rot_z=math.pi * 0.5, tag="main", col=shell_col)
    place("window_cambodia_louver", (-3.48, -0.35, 0.90), rot_z=math.pi * 0.5, tag="w2", col=shell_col)
    place("window_cambodia_louver", (-3.48,  1.55, 0.90), rot_z=math.pi * 0.5, tag="w1", col=shell_col)

    # Teaching wall fixtures (back flush at Y=+3.00, facing -Y)
    place("chalkboard",     (-0.25, 3.00, 0.95), tag="kh")
    place("wall_clock",     (-0.25, 3.00, 2.38), tag="kh")
    place("bulletin_board", ( 1.95, 3.00, 1.05), tag="kh")
    place("wall_fan",       (-2.45, 3.00, 2.05), tag="kh")

    # Overhead fixtures (cutaway ceiling height Z=3.00, shifted forward so chalkboard stays 100% unobstructed)
    place("ceiling_fan",       (-1.35, -0.45, 3.00), tag="f1")
    place("ceiling_fan",       ( 1.35, -0.45, 3.00), tag="f2")
    place("ceiling_light_led", ( 0.00,  0.90, 3.00), tag="l1")
    place("ceiling_light_led", ( 0.00, -1.75, 3.00), tag="l2")

    # Teacher zone
    place("cambodia_teacher_desk", (1.25, 1.72, 0.0), rot_z=math.pi, tag="main")
    place("cambodia_wooden_chair", (1.25, 2.28, 0.0), rot_z=0.0, tag="teacher")
    place("water_dispenser",       (2.98, 2.55, 0.0), rot_z=-0.35, tag="main")
    place("trash_bin",             (2.35, 2.15, 0.0), tag="main")
    # Put bookshelf on teaching wall right edge facing -Y toward students & camera (fully open view!)
    place("bookshelf",             (2.95, -0.55, 0.0), rot_z=-math.pi * 0.5, tag="main")
    place("cambodia_plastic_chair",(2.35, -2.05, 0.0), rot_z=2.35, tag="extra")

    # Student seating (4 hardwood double desks w/ attached bench + 2 steel MoEYS double desks w/ wooden benches)
    for tag, x, y in [("r1c1", -1.45, 0.15), ("r1c2", 0.55, 0.15), ("r2c1", -1.45, -1.05), ("r2c2", 0.55, -1.05)]:
        place("cambodia_double_desk", (x, y, 0.0), rot_z=0.0, tag=tag)
    for tag, x in [("r3c1", -1.45), ("r3c2", 0.55)]:
        place("cambodia_steel_double_desk", (x, -2.05, 0.0), rot_z=0.0, tag=tag)
        place("cambodia_wooden_bench",      (x, -2.50, 0.0), rot_z=0.0, tag=tag)

    _export_and_render_demo(
        "cambodia_classroom_demo", "cambodia_classroom.png",
        shell_col, furn_col, studio_col,
        cam_loc=(6.05, -5.95, 4.18), cam_target=(-0.25, 0.20, 0.86), lens=28.0,
    )


def build_modern_stem_classroom_demo():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = load_full_materials()
    shell_col = get_or_create_collection("Shell")
    furn_col = get_or_create_collection("Furniture")
    studio_col = get_or_create_collection("Studio")

    def place(aid, loc, rot_z=0.0, tag="", col=furn_col):
        root = _lookup_builder(aid)(mats, col, prefix=f"{aid}_{tag}" if tag else aid)
        root.location = Vector(loc)
        root.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
        return root

    # 7x6 modular tiles: terrazzo main zone + dark slate STEM/lab zone on right (ix >= 4)
    for ix in range(7):
        for iy in range(6):
            tx = -3.0 + ix * 1.0
            ty = -2.5 + iy * 1.0
            tid = "tile_lab_slate" if ix >= 4 else "tile_terrazzo"
            place(tid, (tx, ty, 0.0), tag=f"{ix}_{iy}", col=shell_col)

    # Teaching wall & Left wall with clean openings for door + sliding window + clerestory
    _make_box("Teach_Wall", (7.16, 0.16, 3.00), (-0.08, 3.08, 1.50), mats["wall_plaster"], shell_col)
    _make_box("Teach_Base", (7.00, 0.018, 0.10), (0.0, 2.991, 0.05), mats["baseboard_dark"], shell_col)

    _build_left_wall_with_openings(
        -3.48, -3.00, 3.00, 3.00, 0.16,
        [
            (-2.25, -1.25, 0.00, 2.20),  # door_classroom_single
            ( 0.55,  2.15, 0.95, 2.20),  # window_sliding_aluminum
            ( 0.55,  2.15, 2.38, 2.86),  # window_clerestory
        ],
        mats, shell_col,
    )
    place("door_classroom_single",   (-3.48, -1.75, 0.00), rot_z=math.pi * 0.5, tag="main", col=shell_col)
    place("window_sliding_aluminum", (-3.48,  1.35, 0.95), rot_z=math.pi * 0.5, tag="main", col=shell_col)
    place("window_clerestory",       (-3.48,  1.35, 2.38), rot_z=math.pi * 0.5, tag="main", col=shell_col)

    # Teaching wall fixtures
    place("whiteboard",       (-1.20, 3.00, 0.95), tag="stem")
    place("projector_screen", ( 1.45, 3.00, 1.15), tag="stem")
    place("ac_split_unit",    (-1.20, 3.00, 2.48), tag="stem")
    place("wall_clock",       ( 0.18, 3.00, 2.45), tag="stem")

    # Overhead fixtures
    place("ceiling_projector", ( 1.45,  0.55, 3.00), tag="p1")
    place("ceiling_light_led", (-1.20,  0.65, 3.00), tag="l1")
    place("ceiling_light_led", (-1.20, -1.45, 3.00), tag="l2")

    # Front-left collaborative hexagon pod (2 trapezoid tables snapped back-to-back)
    place("trapezoid_table", (-1.45, 0.92, 0.0), rot_z=0.0, tag="t1")
    place("trapezoid_table", (-1.45, 1.49, 0.0), rot_z=math.pi, tag="t2")
    place("student_chair",   (-1.45, 0.42, 0.0), rot_z=math.pi, tag="p1")
    place("student_chair",   (-2.05, 1.72, 0.0), rot_z=-0.55, tag="p2")
    place("student_chair",   (-0.85, 1.72, 0.0), rot_z= 0.55, tag="p3")

    # Front-right IT workstation (showing glowing monitor + keyboard + mouse + tower)
    place("computer_lab_desk",      (1.65, 1.45, 0.00), rot_z=0.0, tag="it1")
    place("desktop_computer",       (1.52, 1.48, 0.75), rot_z=0.0, tag="it1")
    place("stackable_modern_chair", (1.52, 0.95, 0.00), rot_z=math.pi, tag="it1")
    place("trash_bin",              (2.95, 2.05, 0.00), tag="stem")

    # Back-right Science Lab zone (on dark slate tiles) + cabinet moved to left wall facing +X into room!
    place("science_lab_table", (1.65, -0.95, 0.0), rot_z=0.0, tag="lab1")
    place("lab_stool",         (1.22, -1.52, 0.0), tag="s1")
    place("lab_stool",         (2.08, -1.52, 0.0), tag="s2")
    place("storage_cabinet",   (-3.12, -0.35, 0.0), rot_z=math.pi * 0.5, tag="stem")

    # Back-left Studio / Reading zone
    place("drafting_art_table", (-1.75, -1.35, 0.0), rot_z=-0.28, tag="d1")
    place("drafting_stool",     (-1.60, -1.94, 0.0), rot_z=math.pi - 0.28, tag="ds1")
    place("round_group_table",  ( 0.05, -1.25, 0.0), tag="rg1")
    place("reading_armchair",   (-0.48, -2.05, 0.0), rot_z=2.45, tag="ra1")
    place("folding_chair",      ( 0.62, -2.02, 0.0), rot_z=-2.55, tag="fc1")

    _export_and_render_demo(
        "modern_stem_classroom_demo", "modern_stem_classroom.png",
        shell_col, furn_col, studio_col,
        cam_loc=(6.05, -5.95, 4.18), cam_target=(-0.25, 0.20, 0.86), lens=28.0,
    )


def main():
    build_and_export_expansion()
    build_cambodia_classroom_demo()
    build_modern_stem_classroom_demo()
    print("[DONE] Full 52-asset Classroom & Cambodia Expansion complete.")


if __name__ == "__main__":
    main()
