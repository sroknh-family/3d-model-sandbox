"""
Automated GLB + Blender QA verifier for all 12 Cute Anime 3D Animals.

Checks:
  1. Every animal in manifest.json has non-empty .glb, .usdz, .obj, .mtl, .stl, preview.png.
  2. Parses every .glb binary JSON chunk to verify skins >= 1 and ALL 4 named
     animations: ['Idle', 'Walk', 'Sit', 'Happy'].
  3. Checks anime_animals_assets.blend for:
       - zero empty material slots
       - zero unweighted vertices
       - floor grounding in Idle (abs(min_z) <= 0.015 m)

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python qa_animals_audit.py
"""

import json
import os
import struct
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

import bpy
from animal_core import set_animal_clip_frame, restore_animal_nla_mode

REQUIRED_ANIMS = ["Idle", "Walk", "Sit", "Happy"]


def read_glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"glTF":
        raise ValueError(f"Invalid GLB header: {path}")
    jlen = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jlen])


def eval_bounds(col):
    dg = bpy.context.evaluated_depsgraph_get()
    zs = []
    for o in col.objects:
        if o.type != 'MESH':
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            zs.append((mw @ v.co).z)
        eo.to_mesh_clear()
    return (min(zs), max(zs)) if zs else (0.0, 0.0)


def main():
    mpath = os.path.join(OUT_DIR, "manifest.json")
    with open(mpath, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    assets = manifest.get("assets", [])
    print(f"[ANIMALS QA] Auditing {len(assets)} cute anime animals...")

    failures = []
    for a in assets:
        aid = a["id"]
        for k in ("glb", "usdz", "obj", "mtl", "stl", "preview"):
            p = os.path.join(OUT_DIR, a["files"][k])
            if not os.path.isfile(p) or os.path.getsize(p) < 100:
                failures.append(f"{aid}: missing/empty {k}")
        glb = os.path.join(OUT_DIR, a["files"]["glb"])
        gj = read_glb_json(glb)
        anims = [an.get("name") for an in gj.get("animations", [])]
        skins = len(gj.get("skins", []))
        miss = [r for r in REQUIRED_ANIMS if r not in anims]
        if skins < 1:
            failures.append(f"{aid}: skins={skins} (expected >=1)")
        if miss:
            failures.append(f"{aid}: missing animations {miss}")

    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT_DIR, "anime_animals_assets.blend"))
    for a in assets:
        aid = a["id"]
        col = bpy.data.collections.get(f"Animal_{aid}")
        if col is None:
            failures.append(f"{aid}: collection missing in .blend")
            continue
        arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
        if arm is None:
            failures.append(f"{aid}: no armature")
            continue
        empty_mats = 0
        unweighted = 0
        meshes = 0
        for o in col.objects:
            if o.type != 'MESH':
                continue
            meshes += 1
            if len(o.data.materials) == 0 or any(m is None for m in o.data.materials):
                empty_mats += 1
            for v in o.data.vertices:
                if sum(g.weight for g in v.groups) < 0.5:
                    unweighted += 1
        if empty_mats:
            failures.append(f"{aid}: {empty_mats} empty mats")
        if unweighted:
            failures.append(f"{aid}: {unweighted} unweighted verts")

        set_animal_clip_frame(arm, "Idle", 1)
        z0, z1 = eval_bounds(col)
        restore_animal_nla_mode(arm)
        ok = abs(z0) <= 0.015
        if not ok:
            failures.append(f"{aid}: Idle min_z={z0:.4f} (expected ~0.000)")
        status = "PASS" if ok and not empty_mats and not unweighted else "FAIL"
        print(f"  [{status}] {aid:18s} meshes={meshes:2d}  idle_z=[{z0:+.4f},{z1:+.4f}]m  anims={REQUIRED_ANIMS}")

    print("=" * 72)
    print(f"[ANIMALS QA SUMMARY] Total: {len(assets)} | Failures: {len(failures)}")
    for fl in failures:
        print(f"  FAIL: {fl}")
    print("=" * 72)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
