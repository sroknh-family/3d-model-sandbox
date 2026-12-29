"""
Master build script for the 12-Animal Cute Anime 3D Rigged & Animated Pack
(Blender 5.1+, Cycles Metal GPU).

Outputs inside /Users/asuna/.gemini/antigravity/scratch/anime-animals-3d/:
  - assets/<id>/<id>.glb   (skinned + ALL 4 embedded NLA animations: Idle, Walk, Sit, Happy!)
  - assets/<id>/<id>.usdz, .obj, .mtl, .stl
  - assets/<id>/preview.png (640x480 pastel studio portrait)
  - anime_animals_assets.blend (all 12 rigged animals in separate collections)
  - manifest.json (12 anime animals with Khmer names, categories & animation clips)
  - renders/animals_catalog.png          (4x3 pastel contact sheet)
  - animals_showcase.{blend,glb,usdz}    (all 12 in cheerful circle!)
  - renders/animals_showcase.png         (1600x900)
  - renders/animals_animations_proof.png (1600x680: cat & panda Idle/Walk/Sit/Happy!)

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_animals_pack.py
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
from mathutils import Vector, Euler

from animal_core import (
    ANIMAL_ANIMATIONS,
    build_anime_animal_materials,
    get_or_create_collection,
    set_animal_clip_frame,
    restore_animal_nla_mode,
)
from animals_pets import PETS_SPECS, PETS_BUILDERS
from animals_kawaii import KAWAII_SPECS, KAWAII_BUILDERS
from animals_birds import BIRDS_SPECS, BIRDS_BUILDERS
from animals_wild import WILD_SPECS, WILD_BUILDERS

ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")

ALL_SPECS = PETS_SPECS + KAWAII_SPECS + BIRDS_SPECS + WILD_SPECS
ALL_BUILDERS = {}
ALL_BUILDERS.update(PETS_BUILDERS)
ALL_BUILDERS.update(KAWAII_BUILDERS)
ALL_BUILDERS.update(BIRDS_BUILDERS)
ALL_BUILDERS.update(WILD_BUILDERS)


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def configure_cycles(samples=40, res_x=640, res_y=480, exposure=-0.05):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        gpu_found = False
        for d in prefs.devices:
            if d.type == 'METAL':
                d.use = True
                gpu_found = True
            else:
                d.use = False
        scene.cycles.device = 'GPU' if gpu_found else 'CPU'
    except Exception:
        scene.cycles.device = 'CPU'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        scene.view_settings.look = 'None'
    scene.view_settings.exposure = exposure


def setup_pastel_studio(floor_color=(0.91, 0.90, 0.93, 1.0), bg_color=(0.88, 0.91, 0.96, 1.0)):
    col = get_or_create_collection("Studio")
    mesh_f = bpy.data.meshes.new("Studio_Floor")
    fl = bpy.data.objects.new("Studio_Floor", mesh_f)
    col.objects.link(fl)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=64, radius=48.0)
    bm.to_mesh(mesh_f)
    bm.free()
    mf = bpy.data.materials.new("Pastel_Floor_Mat")
    bf = mf.node_tree.nodes.get("Principled BSDF")
    bf.inputs["Base Color"].default_value = floor_color
    bf.inputs["Roughness"].default_value = 0.88
    bf.inputs["Specular IOR Level"].default_value = 0.16
    fl.data.materials.append(mf)

    world = bpy.data.worlds.new("Pastel_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = bg_color
        bg.inputs["Strength"].default_value = 0.72

    def _l(name, loc, tgt, energy, color, sx, sy):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.shape = 'RECTANGLE'
        ld.size = sx
        ld.size_y = sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        point_at(lo, tgt)
        return lo

    lights = [
        _l("Key",  (1.8, -2.2, 2.1), (0, 0, 0.24), 130.0, (1.00, 0.97, 0.93), 2.0, 1.8),
        _l("Fill", (-2.2, -1.6, 1.4), (0, 0, 0.24), 75.0,  (0.92, 0.95, 1.00), 2.4, 2.0),
        _l("Rim",  (0.0,  2.4, 1.9), (0, 0, 0.28), 95.0,  (1.00, 0.98, 1.00), 2.4, 1.6),
    ]
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 48.0
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    bpy.context.scene.camera = cam
    return col, fl, lights, cam


def compute_bounds(col):
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    xs, ys, zs = [], [], []
    for obj in col.objects:
        if obj.type != 'MESH':
            continue
        eo = obj.evaluated_get(depsgraph)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wc = mw @ v.co
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
        eo.to_mesh_clear()
    if not xs:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def export_skinned_animal(col, out_dir, stem):
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
    for o in col.objects:
        if o.type in ('ARMATURE', 'MESH'):
            o.select_set(True)
    if arm:
        bpy.context.view_layer.objects.active = arm

    glb = os.path.join(out_dir, f"{stem}.glb")
    usdz = os.path.join(out_dir, f"{stem}.usdz")
    obj = os.path.join(out_dir, f"{stem}.obj")
    stl = os.path.join(out_dir, f"{stem}.stl")

    # Never pass export_apply=True for skinned meshes!
    bpy.ops.export_scene.gltf(
        filepath=glb,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_skins=True,
        export_animations=True,
        export_animation_mode='NLA_TRACKS',
        export_materials='EXPORT',
        export_lights=False,
        export_cameras=False,
        export_yup=True,
    )
    try:
        bpy.ops.wm.usd_export(
            filepath=usdz,
            selected_objects_only=True,
            export_materials=True,
            export_textures_mode='NEW',
            overwrite_textures=True,
            export_lights=False,
            export_cameras=False,
            export_normals=True,
        )
    except Exception as exc:
        print(f"[WARN] USDZ warning for {stem}: {exc}")

    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in col.objects if o.type == 'MESH']
    for m in meshes:
        m.select_set(True)
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.wm.obj_export(filepath=obj, export_selected_objects=True, export_materials=True,
                          export_uv=True, export_normals=True, export_pbr_extensions=False)
    bpy.ops.wm.stl_export(filepath=stl, export_selected_objects=True)


def build_contact_sheet(thumb_paths, specs, out_path, cols=4):
    rows = math.ceil(len(specs) / cols)
    tw, th = 640, 480
    pad = 16
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.95, 0.93, 0.96, 1.0], dtype=np.float32)
    cat_colors = {
        "pets":   [0.92, 0.48, 0.58, 1.0],
        "kawaii": [0.92, 0.62, 0.24, 1.0],
        "birds":  [0.34, 0.64, 0.88, 1.0],
        "wild":   [0.38, 0.72, 0.46, 1.0],
    }
    for idx, (path, spec) in enumerate(zip(thumb_paths, specs)):
        img = bpy.data.images.load(path)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)
        c = idx % cols
        r_bl = (rows - 1) - (idx // cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)
        bcol = cat_colors.get(spec.get("category"), [0.5, 0.5, 0.6, 1.0])
        canvas[y0 - 6:y0 + th + 6, x0 - 6:x0 + tw + 6] = bcol
        canvas[y0:y0 + th, x0:x0 + tw] = arr
    out_img = bpy.data.images.new("animals_catalog", width=sw, height=sh, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[CATALOG] Saved {out_path} ({sw}x{sh})")


def freeze_animal_pose(arm, clip, frame):
    set_animal_clip_frame(arm, clip, frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_eval = arm.evaluated_get(depsgraph)
    frozen = {pb.name: (pb.location.copy(), pb.rotation_euler.copy()) for pb in arm_eval.pose.bones}
    arm.animation_data_clear()
    for bname, (lv, re) in frozen.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.location = lv
            pb.rotation_euler = re
    bpy.context.view_layer.update()


def build_and_export_all():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_anime_animal_materials()
    studio_col, floor, lights, cam = setup_pastel_studio()
    configure_cycles(samples=40, res_x=640, res_y=480, exposure=-0.52)

    cols = {}
    entries = []
    thumbs = []
    for spec in ALL_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Animal_{aid}")
        cols[aid] = col
        arm = ALL_BUILDERS[aid](mats, col, prefix=aid)
        restore_animal_nla_mode(arm)
        bpy.context.view_layer.update()

        bmin, bmax = compute_bounds(col)
        dims = bmax - bmin
        center = 0.5 * (bmin + bmax)

        # Export rigged GLB with all 4 embedded animations + USDZ/OBJ/STL
        export_skinned_animal(col, os.path.join(ASSETS_DIR, aid), aid)

        # Render cute portrait thumbnail in Idle frame 1
        for oid, ocol in cols.items():
            hide = (oid != aid)
            for o in ocol.objects:
                o.hide_render = hide
        set_animal_clip_frame(arm, "Idle", 1)
        radius = max(dims.length * 0.5, 0.16)
        fov_v = 2.0 * math.atan((cam.data.sensor_width * 0.75 * 0.5) / cam.data.lens)
        dist = (radius / math.sin(fov_v * 0.5)) * 1.18
        cam.location = center + Vector((0.46, -0.84, 0.30)).normalized() * dist
        point_at(cam, center)

        tpath = os.path.join(ASSETS_DIR, aid, "preview.png")
        bpy.context.scene.render.filepath = tpath
        bpy.ops.render.render(write_still=True)
        thumbs.append(tpath)
        restore_animal_nla_mode(arm)
        print(f"[ANIMAL] {aid:18s} {dims.x:.3f}x{dims.y:.3f}x{dims.z:.3f}m  z=[{bmin.z:+.4f},{bmax.z:+.4f}]")

        entry = {
            "id": aid,
            "name": spec["name"],
            "category": spec["category"],
            "placement": "floor",
            "defaultMountHeightM": 0.0,
            "rigged": True,
            "animations": ANIMAL_ANIMATIONS,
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
        entries.append(entry)

    for c in cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    bpath = os.path.join(OUT_DIR, "anime_animals_assets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=bpath)
    print(f"[BLEND] Saved {bpath}")

    manifest = {
        "name": "Cute Anime 3D Animals Pack (Rigged & Animated)",
        "version": "1.0.0",
        "units": "meters",
        "coordinateSystem": {
            "blender": {"up": "+Z", "front": "-Y"},
            "gltf": {"up": "+Y", "front": "+Z"},
        },
        "animations": ANIMAL_ANIMATIONS,
        "assets": entries,
        "showcases": {
            "blend": "animals_showcase.blend",
            "glb": "animals_showcase.glb",
            "usdz": "animals_showcase.usdz",
            "renders": [
                "renders/animals_catalog.png",
                "renders/animals_showcase.png",
                "renders/animals_animations_proof.png",
            ],
        },
    }
    mpath = os.path.join(OUT_DIR, "manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[MANIFEST] Saved {mpath} ({len(entries)} animals)")

    build_contact_sheet(thumbs, ALL_SPECS, os.path.join(RENDERS_DIR, "animals_catalog.png"), cols=4)


def render_showcase_and_proofs():
    # 1. Cheerful Pastel Meadow Showcase (ALL 12 animals in 2 cute arc rows!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_anime_animal_materials()
    studio_col, floor, lights, cam = setup_pastel_studio(
        floor_color=(0.76, 0.89, 0.74, 1.0), bg_color=(0.82, 0.91, 0.99, 1.0),
    )
    lights[0].location = Vector((3.5, -4.0, 3.8))
    lights[0].data.energy = 380.0
    lights[0].data.size = 5.0
    lights[1].location = Vector((-4.0, -3.0, 2.6))
    lights[1].data.energy = 210.0
    lights[1].data.size = 5.0
    lights[2].location = Vector((0.0, 4.2, 3.2))
    lights[2].data.energy = 220.0
    lights[2].data.size = 6.0

    # Place all 12 in 2 adorable staggered arcs facing camera with varied animated poses!
    placements = [
        # Back row (6) — wide staggered arc so zero overlap with front row!
        ("anime_elephant", (-1.68,  0.80, 0.0),  0.22, "Idle",  1),
        ("anime_panda",    (-1.02,  0.86, 0.0),  0.14, "Sit",   1),
        ("anime_bear",     (-0.34,  0.90, 0.0),  0.05, "Idle",  1),
        ("anime_shiba",    ( 0.34,  0.88, 0.0), -0.08, "Sit",   1),
        ("anime_fox",      ( 1.02,  0.82, 0.0), -0.18, "Idle",  1),
        ("anime_capybara", ( 1.66,  0.74, 0.0), -0.25, "Sit",   1),
        # Front row (6) — playful mix of Happy/Walk/Sit/Idle clearly separated from back row!
        ("anime_bunny",    (-1.38, -0.42, 0.0),  0.20, "Idle",  1),
        ("anime_cat",      (-0.82, -0.50, 0.0),  0.10, "Sit",   1),
        ("anime_penguin",  (-0.26, -0.54, 0.0),  0.04, "Walk",  1),
        ("anime_duck",     ( 0.26, -0.54, 0.0), -0.04, "Idle",  1),
        ("anime_owl",      ( 0.82, -0.50, 0.0), -0.12, "Idle",  1),
        ("anime_frog",     ( 1.36, -0.42, 0.0), -0.22, "Idle",  1),
    ]
    show_col = get_or_create_collection("Showcase_Animals")
    for idx, (aid, loc, rz, clip, frm) in enumerate(placements):
        col_t = get_or_create_collection(f"_Sh_{aid}")
        arm = ALL_BUILDERS[aid](mats, col_t, prefix=f"SH_{aid}")
        arm.location = Vector(loc)
        arm.rotation_euler = Euler((0.0, 0.0, rz), 'XYZ')
        freeze_animal_pose(arm, clip, frm)
        for o in list(col_t.objects):
            show_col.objects.link(o)
            col_t.objects.unlink(o)
        bpy.data.collections.remove(col_t)

    # Export showcase GLB & USDZ (static posed scene for instant Quick Look!)
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in show_col.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT_DIR, "animals_showcase.glb"),
        export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    try:
        bpy.ops.wm.usd_export(
            filepath=os.path.join(OUT_DIR, "animals_showcase.usdz"),
            selected_objects_only=True, export_materials=True,
            export_textures_mode='NEW', overwrite_textures=True,
            export_lights=False, export_cameras=False, export_normals=True,
        )
    except Exception as exc:
        print(f"[WARN] Showcase USDZ warning: {exc}")

    configure_cycles(samples=64, res_x=1600, res_y=900, exposure=-0.50)
    cam.location = Vector((0.0, -3.75, 1.55))
    cam.data.lens = 36.0
    point_at(cam, (0.0, 0.14, 0.24))
    out_sh = os.path.join(RENDERS_DIR, "animals_showcase.png")
    bpy.context.scene.render.filepath = out_sh
    bpy.ops.render.render(write_still=True)
    print(f"[SHOWCASE] Rendered {out_sh}")

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "animals_showcase.blend"))

    # 2. Animation Proof Strip: Cat (top row) & Panda (bottom row) in Idle | Walk | Sit | Happy!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_anime_animal_materials()
    studio_col, floor, lights, cam = setup_pastel_studio()
    lights[0].location = Vector((2.6, -3.2, 2.8))
    lights[0].data.energy = 260.0
    lights[0].data.size = 4.2
    lights[1].location = Vector((-2.8, -2.2, 2.0))
    lights[1].data.energy = 155.0
    lights[1].data.size = 4.2

    clips = [("Idle", 1), ("Walk", 1), ("Sit", 1), ("Happy", 9)]
    for row_idx, (aid, ry, rot_z) in enumerate([("anime_cat", 0.55, 0.85), ("anime_panda", -0.35, 0.35)]):
        for ci, (clip, frm) in enumerate(clips):
            cx = -1.05 + ci * 0.70
            ct = get_or_create_collection(f"Proof_{aid}_{clip}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"PR_{row_idx}_{ci}")
            arm.location = Vector((cx, ry, 0.0))
            arm.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
            freeze_animal_pose(arm, clip, frm)

    configure_cycles(samples=48, res_x=1600, res_y=680, exposure=-0.50)
    cam.location = Vector((0.0, -3.25, 1.38))
    cam.data.lens = 42.0
    point_at(cam, (0.0, 0.05, 0.25))
    out_pr = os.path.join(RENDERS_DIR, "animals_animations_proof.png")
    bpy.context.scene.render.filepath = out_pr
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Rendered {out_pr}")


def main():
    build_and_export_all()
    render_showcase_and_proofs()
    print("[DONE] 12-Animal Cute Anime 3D Pack complete.")


if __name__ == "__main__":
    main()
