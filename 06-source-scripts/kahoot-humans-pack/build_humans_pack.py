"""
Build script for the Kahoot!-Style Human Classroom Avatars Pack (8 characters):
  - Exports assets/<id>/<id>.{glb,usdz,obj,mtl,stl} & preview.png (5 clips:
    Idle, Walk, Sit, Sit_Write, Emote).
  - Saves kahoot_humans_assets.blend, manifest.json, kahoot_humans_showcase.{blend,glb,usdz}.
  - Renders renders/kahoot_humans_3d_catalog.png, kahoot_humans_3d_showcase.png,
    and kahoot_humans_animations_proof.png on a bright seamless curved cyclorama.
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

from human_core import (
    HUMAN_ANIMATIONS,
    build_human_materials,
    get_or_create_collection,
    set_char_clip_frame,
    restore_char_nla_mode,
    freeze_char_pose,
)
from humans_cambodia import CAMBODIA_SPECS, CAMBODIA_BUILDERS
from humans_modern import MODERN_SPECS, MODERN_BUILDERS

ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")

ALL_SPECS = CAMBODIA_SPECS + MODERN_SPECS
ALL_BUILDERS = {}
ALL_BUILDERS.update(CAMBODIA_BUILDERS)
ALL_BUILDERS.update(MODERN_BUILDERS)


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def configure_cycles(samples=48, res_x=640, res_y=480, exposure=-0.35):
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
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        try:
            scene.view_settings.look = 'AgX - Medium High Contrast'
        except Exception:
            scene.view_settings.look = 'None'
    scene.view_settings.exposure = exposure


def setup_studio(floor_color=(0.94, 0.95, 0.98, 1.0), bg_color=(0.91, 0.93, 0.98, 1.0)):
    col = get_or_create_collection("Studio")
    mesh_c = bpy.data.meshes.new("Studio_Cyclorama")
    fl = bpy.data.objects.new("Studio_Cyclorama", mesh_c)
    col.objects.link(fl)

    bm = bmesh.new()
    prof = [(-7.0, 0.0), (-4.0, 0.0), (-2.0, 0.0), (-0.5, 0.0), (0.8, 0.0), (1.8, 0.0)]
    r_cove = 2.6
    for i in range(1, 17):
        ang = -math.pi * 0.5 + (i / 16.0) * (math.pi * 0.5)
        prof.append((1.8 + r_cove * math.cos(ang), r_cove + r_cove * math.sin(ang)))
    prof.extend([(1.8 + r_cove, 6.0), (1.8 + r_cove, 10.5)])
    xs = [-12.0, -6.0, -2.5, 0.0, 2.5, 6.0, 12.0]
    grid = [[bm.verts.new((x, y, z)) for x in xs] for y, z in prof]
    for r in range(len(grid) - 1):
        for c in range(len(xs) - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_c)
    bm.free()
    for p in fl.data.polygons:
        p.use_smooth = True

    mf = bpy.data.materials.new("Stage_Cyclorama_Mat")
    bf = mf.node_tree.nodes.get("Principled BSDF")
    bf.inputs["Base Color"].default_value = floor_color
    bf.inputs["Roughness"].default_value = 0.82
    if "Specular IOR Level" in bf.inputs:
        bf.inputs["Specular IOR Level"].default_value = 0.14
    fl.data.materials.append(mf)

    world = bpy.data.worlds.new("Stage_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = bg_color
        bg.inputs["Strength"].default_value = 0.45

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
        _l("Key",  (2.4, -2.8, 2.5), (0, 0, 0.26), 190.0, (1.00, 0.98, 0.94), 2.8, 2.2),
        _l("Fill", (-2.8, -2.0, 1.8), (0, 0, 0.26), 115.0, (0.91, 0.95, 1.00), 3.2, 2.4),
        _l("Rim",  (0.0,  2.2, 2.4), (0, 0, 0.34), 145.0, (1.00, 0.99, 1.00), 3.2, 1.8),
    ]
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 50.0
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    bpy.context.scene.camera = cam
    return col, fl, lights, cam


def compute_bounds(col):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys, zs = [], [], []
    for o in col.objects:
        if o.type != 'MESH':
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wc = mw @ v.co
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
        eo.to_mesh_clear()
    return (Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))) if xs else (Vector((0, 0, 0)), Vector((0, 0, 0)))


def export_skinned(col, out_dir, stem):
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
    for o in col.objects:
        if o.type in ('ARMATURE', 'MESH'):
            o.select_set(True)
    if arm:
        bpy.context.view_layer.objects.active = arm

    bpy.ops.export_scene.gltf(
        filepath=os.path.join(out_dir, f"{stem}.glb"),
        export_format='GLB', use_selection=True, export_apply=False,
        export_skins=True, export_animations=True, export_animation_mode='NLA_TRACKS',
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    try:
        bpy.ops.wm.usd_export(
            filepath=os.path.join(out_dir, f"{stem}.usdz"),
            selected_objects_only=True, export_materials=True,
            export_textures_mode='NEW', overwrite_textures=True,
            export_lights=False, export_cameras=False, export_normals=True,
        )
    except Exception as exc:
        print(f"[WARN] USDZ warning for {stem}: {exc}")

    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in col.objects if o.type == 'MESH']
    for m in meshes:
        m.select_set(True)
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.wm.obj_export(filepath=os.path.join(out_dir, f"{stem}.obj"),
                          export_selected_objects=True, export_materials=True,
                          export_uv=True, export_normals=True, export_pbr_extensions=False)
    bpy.ops.wm.stl_export(filepath=os.path.join(out_dir, f"{stem}.stl"), export_selected_objects=True)


def build_contact_sheet(thumb_paths, specs, out_path, cols=4):
    rows = math.ceil(len(specs) / cols)
    tw, th = 640, 480
    pad = 16
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.94, 0.95, 0.97, 1.0], dtype=np.float32)
    bcolors = [[0.27, 0.09, 0.56, 1.0], [0.06, 0.42, 0.72, 1.0]]
    for idx, (path, spec) in enumerate(zip(thumb_paths, specs)):
        img = bpy.data.images.load(path)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)
        c = idx % cols
        r_bl = (rows - 1) - (idx // cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)
        canvas[y0 - 6:y0 + th + 6, x0 - 6:x0 + tw + 6] = bcolors[(idx // cols) % 2]
        canvas[y0:y0 + th, x0:x0 + tw] = arr
    out_img = bpy.data.images.new("kahoot_humans_3d_catalog", width=sw, height=sh, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[CATALOG] Saved {out_path}")


def build_and_export_all():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_human_materials()
    studio_col, floor, lights, cam = setup_studio()
    configure_cycles(samples=48, res_x=640, res_y=480, exposure=-0.35)

    cols = {}
    entries = []
    thumbs = []
    for spec in ALL_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Human_{aid}")
        cols[aid] = col
        arm = ALL_BUILDERS[aid](mats, col, prefix=aid)
        restore_char_nla_mode(arm)
        bpy.context.view_layer.update()

        bmin, bmax = compute_bounds(col)
        dims = bmax - bmin
        center = 0.5 * (bmin + bmax)

        export_skinned(col, os.path.join(ASSETS_DIR, aid), aid)

        for oid, ocol in cols.items():
            for o in ocol.objects:
                o.hide_render = (oid != aid)
        set_char_clip_frame(arm, "Idle", 1)
        radius = max(dims.length * 0.5, 0.16)
        fov_v = 2.0 * math.atan((cam.data.sensor_width * 0.75 * 0.5) / cam.data.lens)
        dist = (radius / math.sin(fov_v * 0.5)) * 1.15
        cam.location = center + Vector((0.38, -0.88, 0.24)).normalized() * dist
        point_at(cam, center)

        tpath = os.path.join(ASSETS_DIR, aid, "preview.png")
        bpy.context.scene.render.filepath = tpath
        bpy.ops.render.render(write_still=True)
        thumbs.append(tpath)
        restore_char_nla_mode(arm)
        print(f"[HUMAN] {aid:30s} {dims.x:.3f}x{dims.y:.3f}x{dims.z:.3f}m  z=[{bmin.z:+.4f},{bmax.z:+.4f}]")

        entry = {
            "id": aid,
            "name": spec["name"],
            "category": "kahoot_humans",
            "group": spec["category"],
            "style": "kahoot-chibi-bean-human",
            "placement": "floor",
            "defaultMountHeightM": 0.0,
            "rigged": True,
            "animations": HUMAN_ANIMATIONS,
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
                "svg2d": f"2d-art/svg/{aid}.svg",
            },
        }
        if "nameKm" in spec:
            entry["nameKm"] = spec["nameKm"]
        entries.append(entry)

    for c in cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "kahoot_humans_assets.blend"))

    manifest = {
        "name": "Kahoot!-Style Human Classroom Avatars Pack (2D + 3D)",
        "version": "1.0.0",
        "style": "Unified upright Kahoot! chibi-bean humans with clean dark oval eyes + 1 tiny glint dot.",
        "units": "meters",
        "animations": HUMAN_ANIMATIONS,
        "art2d": {
            "castSheet": "2d-art/humans_cast_2d.png",
            "actionSheet": "2d-art/humans_actions_2d.png",
            "svgs": [f"2d-art/svg/{s['id']}.svg" for s in ALL_SPECS],
        },
        "assets": entries,
        "showcase": {
            "blend": "kahoot_humans_showcase.blend",
            "glb": "kahoot_humans_showcase.glb",
            "usdz": "kahoot_humans_showcase.usdz",
            "renders": [
                "renders/kahoot_humans_3d_catalog.png",
                "renders/kahoot_humans_3d_showcase.png",
                "renders/kahoot_humans_animations_proof.png",
            ],
        },
    }
    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    build_contact_sheet(thumbs, ALL_SPECS, os.path.join(RENDERS_DIR, "kahoot_humans_3d_catalog.png"), cols=4)


def render_showcase_and_proofs():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_human_materials()
    studio_col, floor, lights, cam = setup_studio()
    lights[0].location = Vector((3.4, -3.8, 3.6))
    lights[0].data.energy = 360.0
    lights[0].data.size = 5.2
    lights[1].location = Vector((-3.6, -2.8, 2.6))
    lights[1].data.energy = 215.0
    lights[1].data.size = 5.2
    lights[2].location = Vector((0.0, 2.8, 3.2))
    lights[2].data.energy = 210.0
    lights[2].data.size = 5.8

    placements = [
        # Back row (4 Cambodian school cast)
        ("kahoot_human_student_boy_kh",   (-1.20,  0.68, 0.0),  0.14, "Idle",  1),
        ("kahoot_human_student_girl_kh",  (-0.40,  0.76, 0.0),  0.06, "Emote", 9),
        ("kahoot_human_teacher_man_kh",   ( 0.40,  0.76, 0.0), -0.06, "Idle",  1),
        ("kahoot_human_teacher_woman_kh", ( 1.20,  0.68, 0.0), -0.14, "Idle",  1),
        # Front row (4 modern Kahoot! students)
        ("kahoot_human_hoodie_boy",       (-1.02, -0.44, 0.0),  0.14, "Walk",  1),
        ("kahoot_human_sporty_girl",      (-0.34, -0.50, 0.0),  0.06, "Emote", 9),
        ("kahoot_human_stem_student",     ( 0.34, -0.50, 0.0), -0.06, "Sit",   1),
        ("kahoot_human_art_student",      ( 1.02, -0.44, 0.0), -0.14, "Idle",  1),
    ]
    show_col = get_or_create_collection("Showcase_Humans")
    for aid, loc, rz, clip, frm in placements:
        ct = get_or_create_collection(f"_HS_{aid}")
        arm = ALL_BUILDERS[aid](mats, ct, prefix=f"HS_{aid}")
        arm.location = Vector(loc)
        arm.rotation_euler = Euler((0.0, 0.0, rz), 'XYZ')
        freeze_char_pose(arm, clip, frm)
        for o in list(ct.objects):
            show_col.objects.link(o)
            ct.objects.unlink(o)
        bpy.data.collections.remove(ct)

    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in show_col.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT_DIR, "kahoot_humans_showcase.glb"),
        export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    try:
        bpy.ops.wm.usd_export(
            filepath=os.path.join(OUT_DIR, "kahoot_humans_showcase.usdz"),
            selected_objects_only=True, export_materials=True,
            export_textures_mode='NEW', overwrite_textures=True,
            export_lights=False, export_cameras=False, export_normals=True,
        )
    except Exception as exc:
        print(f"[WARN] Showcase USDZ warning: {exc}")

    configure_cycles(samples=64, res_x=1600, res_y=900, exposure=-0.35)
    cam.location = Vector((0.0, -3.55, 1.72))
    cam.data.lens = 36.0
    point_at(cam, (0.0, 0.14, 0.26))
    bpy.context.scene.render.filepath = os.path.join(RENDERS_DIR, "kahoot_humans_3d_showcase.png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "kahoot_humans_showcase.blend"))

    # 2. 5-Clip Animation Proof Strip: Schoolboy KH (top) & Hoodie Student (bottom)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_human_materials()
    studio_col, floor, lights, cam = setup_studio()
    lights[0].location = Vector((2.8, -3.2, 3.0))
    lights[0].data.energy = 280.0
    lights[0].data.size = 4.6
    lights[1].location = Vector((-2.8, -2.4, 2.2))
    lights[1].data.energy = 165.0
    lights[1].data.size = 4.6

    clips = [("Idle", 1), ("Walk", 1), ("Sit", 1), ("Sit_Write", 1), ("Emote", 9)]
    for row_idx, (aid, ry, rot_z) in enumerate([
        ("kahoot_human_student_boy_kh", 0.56, 0.26),
        ("kahoot_human_hoodie_boy", -0.34, 0.26),
    ]):
        for ci, (clip, frm) in enumerate(clips):
            cx = -1.16 + ci * 0.58
            ct = get_or_create_collection(f"HProof_{aid}_{clip}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"HP_{row_idx}_{ci}")
            arm.location = Vector((cx, ry, 0.0))
            arm.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
            freeze_char_pose(arm, clip, frm)

    configure_cycles(samples=48, res_x=1600, res_y=720, exposure=-0.35)
    cam.location = Vector((0.0, -3.55, 1.56))
    cam.data.lens = 40.0
    point_at(cam, (0.0, 0.10, 0.25))
    bpy.context.scene.render.filepath = os.path.join(RENDERS_DIR, "kahoot_humans_animations_proof.png")
    bpy.ops.render.render(write_still=True)


def main():
    build_and_export_all()
    render_showcase_and_proofs()
    print("[DONE] Kahoot!-Style Human Classroom Avatars 3D Pack complete.")


if __name__ == "__main__":
    main()
