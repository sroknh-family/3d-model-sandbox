"""
Automated GLB + Blender QA verifier for the 8 Kahoot-Style Clean Anime 3D Mascots.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python qa_kahoot_audit.py
"""

import json
import os
import struct
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

import bpy
from kahoot_core import set_char_clip_frame, restore_char_nla_mode

REQUIRED_ANIMS = ["Idle", "Walk", "Sit", "Emote"]


def read_glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jlen])


def eval_z(col):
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
    manifest = json.load(open(os.path.join(OUT_DIR, "manifest.json"), encoding="utf-8"))
    assets = manifest["assets"]
    failures = []
    print(f"[KAHOOT QA] Auditing {len(assets)} characters + 2D art...")

    for p in [manifest["art2d"]["castSheet"], manifest["art2d"]["actionSheet"]] + manifest["art2d"]["svgs"]:
        full = os.path.join(OUT_DIR, p)
        if not os.path.isfile(full) or os.path.getsize(full) < 200:
            failures.append(f"Missing/empty 2D art: {p}")

    for a in assets:
        aid = a["id"]
        for k in ("glb", "usdz", "obj", "mtl", "stl", "preview", "svg2d"):
            fp = os.path.join(OUT_DIR, a["files"][k])
            if not os.path.isfile(fp) or os.path.getsize(fp) < 100:
                failures.append(f"{aid}: missing/empty {k}")
        gj = read_glb_json(os.path.join(OUT_DIR, a["files"]["glb"]))
        anims = [an.get("name") for an in gj.get("animations", [])]
        skins = len(gj.get("skins", []))
        miss = [r for r in REQUIRED_ANIMS if r not in anims]
        if skins < 1 or miss:
            failures.append(f"{aid}: skins={skins}, missing={miss}")

    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT_DIR, "kahoot_anime_assets.blend"))
    for a in assets:
        aid = a["id"]
        col = bpy.data.collections.get(f"Kahoot_{aid}")
        arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
        empty_m = sum(1 for o in col.objects if o.type == 'MESH' and (len(o.data.materials) == 0 or any(m is None for m in o.data.materials)))
        unw = sum(1 for o in col.objects if o.type == 'MESH' for v in o.data.vertices if sum(g.weight for g in v.groups) < 0.5)
        set_char_clip_frame(arm, "Idle", 1)
        z0, z1 = eval_z(col)
        restore_char_nla_mode(arm)
        ok = (empty_m == 0 and unw == 0 and abs(z0) <= 0.015)
        if not ok:
            failures.append(f"{aid}: empty_m={empty_m}, unw={unw}, idle_min_z={z0:.4f}")
        print(f"  [{'PASS' if ok else 'FAIL'}] {aid:18s} idle_z=[{z0:+.4f},{z1:+.4f}]m  empty_m={empty_m}  unw={unw}")

    print("=" * 68)
    print(f"[KAHOOT QA SUMMARY] Total: {len(assets)} | Failures: {len(failures)}")
    for fl in failures:
        print(f"  FAIL: {fl}")
    print("=" * 68)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
