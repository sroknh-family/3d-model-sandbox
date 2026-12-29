"""
Build script for the 2 rigged, multi-animation 3D Cambodian Classroom Avatars:
  - avatar_student_kh (សិស្សកម្ពុជា, 1.64 m)
  - avatar_teacher_kh (គ្រូបង្រៀន, 1.72 m)

Each avatar exports:
  - assets/<id>/<id>.glb (skinned + ALL 6 embedded NLA animation tracks!)
  - assets/<id>/<id>.usdz, .obj, .mtl, .stl
  - assets/<id>/preview.png (640x480 studio portrait)

Also saves avatars_assets.blend, updates manifest.json (v2.1.0, 54 total assets),
and renders 3 visual QA proof sheets:
  - renders/avatar_showcase.png     (1440x960)
  - renders/avatar_walk_cycle.png   (1600x520, 4 sequential Walk frames)
  - renders/avatar_sit_sequence.png (1600x520, Idle -> Sit_Down -> Sitting_Idle -> Sitting_Write)

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_avatars_pack.py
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

from classroom_builders import (
    BUILDERS as CORE_BUILDERS,
    build_materials,
    get_or_create_collection,
    link_to_collection,
)
from table_builders import (
    TABLE_BUILDERS,
    generate_teak_texture,
    add_extended_table_materials,
)
from build_classroom_pack import (
    point_at,
    configure_cycles,
    setup_thumbnail_studio,
)
from avatar_builders import (
    AVATAR_SPECS,
    AVATAR_ANIMATIONS,
    AVATAR_BUILDERS,
    build_avatar_materials,
    set_avatar_clip_frame,
    restore_avatar_nla_mode,
)

TEX_DIR = os.path.join(OUT_DIR, "textures")
ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")


def load_room_mats():
    oak_a = bpy.data.images.load(os.path.join(TEX_DIR, "oak_albedo.png"))
    oak_r = bpy.data.images.load(os.path.join(TEX_DIR, "oak_roughness.png"))
    cork_a = bpy.data.images.load(os.path.join(TEX_DIR, "cork_albedo.png"))
    teak_a = bpy.data.images.load(os.path.join(TEX_DIR, "teak_kh_albedo.png"))
    oak_a.colorspace_settings.name = 'sRGB'
    oak_r.colorspace_settings.name = 'Non-Color'
    cork_a.colorspace_settings.name = 'sRGB'
    teak_a.colorspace_settings.name = 'sRGB'
    mats = build_materials({"oak_albedo": oak_a, "oak_roughness": oak_r, "cork_albedo": cork_a})
    add_extended_table_materials(mats, teak_a, oak_r)
    return mats


def export_skinned_avatar(col, out_dir, stem):
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in col.objects:
        if o.type in ('ARMATURE', 'MESH'):
            o.select_set(True)
    arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
    if arm:
        bpy.context.view_layer.objects.active = arm

    glb = os.path.join(out_dir, f"{stem}.glb")
    usdz = os.path.join(out_dir, f"{stem}.usdz")
    obj = os.path.join(out_dir, f"{stem}.obj")
    stl = os.path.join(out_dir, f"{stem}.stl")

    # IMPORTANT: Do NOT set export_apply=True for skinned meshes or it strips the Armature modifier!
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
    print(f"[EXPORT] Saved skinned GLB {glb}")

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
        print(f"[EXPORT] Saved USDZ {usdz}")
    except Exception as exc:
        print(f"[WARN] USDZ export warning for {stem}: {exc}")

    # Static rest-pose OBJ / STL for universal fallback
    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in col.objects if o.type == 'MESH']
    for m in meshes:
        m.select_set(True)
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.wm.obj_export(
        filepath=obj, export_selected_objects=True, export_materials=True,
        export_uv=True, export_normals=True, export_pbr_extensions=False,
    )
    bpy.ops.wm.stl_export(filepath=stl, export_selected_objects=True)


def build_and_export_avatars():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    av_mats = build_avatar_materials()
    studio_col, floor, lights, cam = setup_thumbnail_studio()
    configure_cycles(samples=48, res_x=640, res_y=480, exposure=-0.08)

    cols = {}
    new_entries = []
    for spec in AVATAR_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Avatar_{aid}")
        cols[aid] = col
        arm = AVATAR_BUILDERS[aid](av_mats, col, prefix=aid)

        # Export GLB with all 6 NLA animation tracks BEFORE muting anything
        restore_avatar_nla_mode(arm)
        export_skinned_avatar(col, os.path.join(ASSETS_DIR, aid), aid)

        # Render portrait thumbnail in friendly Idle frame 1
        for oid, ocol in cols.items():
            hide = (oid != aid)
            for o in ocol.objects:
                o.hide_render = hide
        set_avatar_clip_frame(arm, "Idle", 1)
        cam.location = Vector((1.25, -3.55, 1.25))
        cam.data.lens = 44.0
        point_at(cam, (0.0, 0.0, spec["heightM"] * 0.50))
        tpath = os.path.join(ASSETS_DIR, aid, "preview.png")
        bpy.context.scene.render.filepath = tpath
        bpy.ops.render.render(write_still=True)
        restore_avatar_nla_mode(arm)
        print(f"[AVATAR] Exported & rendered {aid}")

        new_entries.append({
            "id": aid,
            "name": spec["name"],
            "nameKm": spec["nameKm"],
            "category": spec["category"],
            "region": spec["region"],
            "placement": spec["placement"],
            "defaultMountHeightM": spec["defaultMountHeightM"],
            "dimensionsM": {"width": 0.48, "depth": 0.28, "height": spec["heightM"]},
            "rigged": True,
            "animations": AVATAR_ANIMATIONS,
            "files": {
                "glb": f"assets/{aid}/{aid}.glb",
                "usdz": f"assets/{aid}/{aid}.usdz",
                "obj": f"assets/{aid}/{aid}.obj",
                "mtl": f"assets/{aid}/{aid}.mtl",
                "stl": f"assets/{aid}/{aid}.stl",
                "preview": f"assets/{aid}/preview.png",
            },
        })

    for c in cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    blend_path = os.path.join(OUT_DIR, "avatars_assets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[BLEND] Saved {blend_path}")

    # Merge into manifest.json (preserve all 52 existing assets -> 54 total!)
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
    manifest["version"] = "2.1.0"
    manifest["avatarController"] = {
        "conditions": "avatar_controller/avatar_conditions.json",
        "module": "avatar_controller/avatar_state_machine.js",
        "tests": "avatar_controller/test_avatar_state_machine.mjs",
        "blend": "avatars_assets.blend",
        "renders": [
            "renders/avatar_showcase.png",
            "renders/avatar_walk_cycle.png",
            "renders/avatar_sit_sequence.png",
        ],
    }
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[MANIFEST] Updated {mpath} -> {len(ordered)} total assets")


def _new_avatar_instance(aid, av_mats, loc, rot_z, clip, frame, tag):
    col = get_or_create_collection(f"Inst_{tag}")
    arm = AVATAR_BUILDERS[aid](av_mats, col, prefix=tag)
    arm.location = Vector(loc)
    arm.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
    set_avatar_clip_frame(arm, clip, frame)
    # Freeze the evaluated pose onto pose bones & remove animation_data so later
    # frame_set() calls for neighboring avatars NEVER reset this avatar's pose!
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_eval = arm.evaluated_get(depsgraph)
    frozen = {pb.name: (pb.location.copy(), pb.rotation_euler.copy()) for pb in arm_eval.pose.bones}
    arm.animation_data_clear()
    for bname, (loc_v, rot_e) in frozen.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.location = loc_v
            pb.rotation_euler = rot_e
    bpy.context.view_layer.update()
    return arm


def _new_furn_instance(builder_dict, fid, room_mats, loc, rot_z, tag):
    col = get_or_create_collection(f"Furn_{tag}")
    root = builder_dict[fid](room_mats, col, prefix=tag)
    root.location = Vector(loc)
    root.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
    return root


def _setup_strip_studio(cam_loc, cam_target, lens=40.0, res_x=1600, res_y=520, samples=48):
    col, floor, lights, cam = setup_thumbnail_studio()
    # Widen key & fill lights for horizontal strip shots
    lights[0].location = Vector((3.2, -3.5, 3.2))
    lights[0].data.energy = 320.0
    lights[0].data.size = 4.6
    lights[1].location = Vector((-3.5, -2.5, 2.2))
    lights[1].data.energy = 190.0
    lights[1].data.size = 4.8
    lights[2].location = Vector((0.0, 3.5, 3.0))
    lights[2].data.energy = 190.0
    lights[2].data.size = 5.5
    cam.location = Vector(cam_loc)
    cam.data.lens = lens
    point_at(cam, cam_target)
    configure_cycles(samples=samples, res_x=res_x, res_y=res_y, exposure=-0.06)
    return cam


def render_avatar_proofs():
    # 1. Hero Showcase (Student & Teacher standing + Student sitting at desk + Student on Cambodia double desk)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    av_mats = build_avatar_materials()
    room_mats = load_room_mats()
    _new_avatar_instance("avatar_student_kh", av_mats, (-1.60, 0.00, 0.0), 0.18, "Idle", 1, "Show_Stu")
    _new_avatar_instance("avatar_teacher_kh", av_mats, (-0.95, 0.00, 0.0), -0.15, "Idle", 1, "Show_Tch")
    # Seated at modern student_table + student_chair (facing +Y -> rot_z = pi)
    _new_furn_instance(CORE_BUILDERS, "student_table", room_mats, (0.35, 0.18, 0.0), 0.0, "Show_ST")
    _new_furn_instance(CORE_BUILDERS, "student_chair", room_mats, (0.35, -0.22, 0.0), math.pi, "Show_SC")
    _new_avatar_instance("avatar_student_kh", av_mats, (0.35, -0.22, 0.0), math.pi, "Sitting_Write", 1, "Show_SitW")
    # Seated on iconic Cambodia hardwood double desk attached bench (facing +Y -> rot_z = pi)
    _new_furn_instance(TABLE_BUILDERS, "cambodia_double_desk", room_mats, (1.85, 0.00, 0.0), 0.0, "Show_KH")
    _new_avatar_instance("avatar_student_kh", av_mats, (1.55, -0.22, 0.0), math.pi, "Sitting_Idle", 1, "Show_KHSit")
    _setup_strip_studio((1.65, -4.75, 1.62), (0.15, -0.05, 0.80), lens=35.0, res_x=1440, res_y=960, samples=64)
    out = os.path.join(RENDERS_DIR, "avatar_showcase.png")
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Rendered {out}")

    # 2. Walk Cycle Sequence (4 sequential frames side-by-side facing right-ish so stride pops!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    av_mats = build_avatar_materials()
    for idx, (x, frm) in enumerate([(-1.65, 1), (-0.55, 7), (0.55, 13), (1.65, 19)]):
        _new_avatar_instance("avatar_student_kh", av_mats, (x, 0.0, 0.0), math.pi * 0.5, "Walk", frm, f"Walk_{idx}")
    _setup_strip_studio((0.0, -5.85, 1.08), (0.0, 0.0, 0.82), lens=35.0, res_x=1600, res_y=520, samples=48)
    out = os.path.join(RENDERS_DIR, "avatar_walk_cycle.png")
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Rendered {out}")

    # 3. Sit Sequence (Idle -> Sit_Down mid -> Sitting_Idle -> Sitting_Write on real chair + desk!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    av_mats = build_avatar_materials()
    room_mats = load_room_mats()
    stages = [
        (-2.25, "Idle", 1, False, False),
        (-0.85, "Sit_Down", 13, True, False),
        ( 0.65, "Sitting_Idle", 1, True, False),
        ( 2.15, "Sitting_Write", 1, True, True),
    ]
    for idx, (x, clip, frm, has_chair, has_desk) in enumerate(stages):
        if has_chair:
            _new_furn_instance(CORE_BUILDERS, "student_chair", room_mats, (x, 0.0, 0.0), math.pi * 0.5, f"SeqC_{idx}")
        if has_desk:
            _new_furn_instance(CORE_BUILDERS, "student_table", room_mats, (x + 0.42, 0.0, 0.0), -math.pi * 0.5, f"SeqD_{idx}")
        _new_avatar_instance("avatar_student_kh", av_mats, (x, 0.0, 0.0), math.pi * 0.5, clip, frm, f"SeqA_{idx}")
    _setup_strip_studio((0.10, -6.55, 1.25), (0.10, 0.0, 0.80), lens=35.0, res_x=1600, res_y=520, samples=48)
    out = os.path.join(RENDERS_DIR, "avatar_sit_sequence.png")
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Rendered {out}")


def main():
    build_and_export_avatars()
    render_avatar_proofs()
    print("[DONE] Rigged Cambodian Classroom Avatars complete.")


if __name__ == "__main__":
    main()
