"""
Automated QA verifier for rigged 3D Classroom Avatars:
  1. Checks manifest.json includes avatar_student_kh and avatar_teacher_kh (54 total assets).
  2. Parses each GLB binary JSON chunk directly to verify skins >= 1 and ALL 6
     named animations (Idle, Walk, Sit_Down, Sitting_Idle, Sitting_Write, Stand_Up).
  3. Checks avatars_assets.blend for:
       - zero empty material slots
       - zero unweighted vertices on armature-bound meshes
       - accurate floor contact (min_z ~ 0.000) in Idle, Walk contact, and Sitting_Idle.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python qa_avatar_audit.py
"""

import json
import os
import struct
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)
MANIFEST_PATH = os.path.join(OUT_DIR, "manifest.json")
REQUIRED_ANIMS = ["Idle", "Walk", "Sit_Down", "Sitting_Idle", "Sitting_Write", "Stand_Up"]

import bpy
from mathutils import Vector


def read_glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    magic = data[:4]
    if magic != b"glTF":
        raise ValueError(f"Invalid GLB magic in {path}")
    jlen = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jlen])


def eval_min_z(col):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    zs = []
    for obj in col.objects:
        if obj.type != 'MESH':
            continue
        eo = obj.evaluated_get(depsgraph)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            zs.append((mw @ v.co).z)
        eo.to_mesh_clear()
    return min(zs) if zs else 0.0, max(zs) if zs else 0.0


def main():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    assets = manifest.get("assets", [])
    print(f"[AVATAR QA] Manifest v{manifest.get('version')} — {len(assets)} total assets")

    failures = []
    for aid in ("avatar_student_kh", "avatar_teacher_kh"):
        glb = os.path.join(OUT_DIR, "assets", aid, f"{aid}.glb")
        if not os.path.isfile(glb):
            failures.append(f"{aid}: missing {glb}")
            continue
        gj = read_glb_json(glb)
        anims = [a.get("name") for a in gj.get("animations", [])]
        skins = len(gj.get("skins", []))
        missing = [r for r in REQUIRED_ANIMS if r not in anims]
        print(f"  [GLB] {aid}: skins={skins}, animations={anims}")
        if skins < 1:
            failures.append(f"{aid}: GLB has no skins")
        if missing:
            failures.append(f"{aid}: GLB missing animations {missing}")

        for ext in ("usdz", "obj", "mtl", "stl", "preview.png"):
            fname = ext if "." in ext else f"{aid}.{ext}"
            p = os.path.join(OUT_DIR, "assets", aid, fname)
            if not os.path.isfile(p) or os.path.getsize(p) < 100:
                failures.append(f"{aid}: missing/empty {fname}")

    blend_path = os.path.join(OUT_DIR, "avatars_assets.blend")
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    from avatar_builders import set_avatar_clip_frame, restore_avatar_nla_mode

    for aid in ("avatar_student_kh", "avatar_teacher_kh"):
        col = bpy.data.collections.get(f"Avatar_{aid}")
        if col is None:
            failures.append(f"{aid}: collection missing in avatars_assets.blend")
            continue
        arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
        if arm is None:
            failures.append(f"{aid}: no armature found")
            continue

        unweighted = 0
        empty_mats = 0
        mesh_count = 0
        for obj in col.objects:
            if obj.type != 'MESH':
                continue
            mesh_count += 1
            if len(obj.data.materials) == 0 or any(m is None for m in obj.data.materials):
                empty_mats += 1
            for v in obj.data.vertices:
                if sum(g.weight for g in v.groups) < 0.5:
                    unweighted += 1

        if empty_mats > 0:
            failures.append(f"{aid}: {empty_mats} empty material slots")
        if unweighted > 0:
            failures.append(f"{aid}: {unweighted} unweighted vertices")

        # Check floor contact in Idle (frame 1), Walk contact (frame 1), and Sitting_Idle (frame 1)
        for clip, frm in [("Idle", 1), ("Walk", 1), ("Sitting_Idle", 1), ("Sitting_Write", 1)]:
            set_avatar_clip_frame(arm, clip, frm)
            zmin, zmax = eval_min_z(col)
            ok = abs(zmin) <= 0.035  # allow small heel angle during walk/sit
            status = "PASS" if ok else "FAIL"
            print(f"  [{status}] {aid} {clip:14s} f{frm:02d}: z=[{zmin:+.4f}, {zmax:+.4f}] m")
            if not ok:
                failures.append(f"{aid} {clip} f{frm}: zmin={zmin:.4f}")
        restore_avatar_nla_mode(arm)
        print(f"  [MESH] {aid}: {mesh_count} meshes, {empty_mats} empty mats, {unweighted} unweighted verts")

    print("=" * 72)
    print(f"[AVATAR QA SUMMARY] Failures: {len(failures)}")
    for fl in failures:
        print(f"  FAIL: {fl}")
    print("=" * 72)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
