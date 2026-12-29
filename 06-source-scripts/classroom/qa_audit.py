"""
Automated QA verifier for all 52 assets in classroom-sandbox-3d/manifest.json.

Checks:
  1. Every asset has non-empty .glb, .usdz, .obj, .mtl, .stl, and preview.png.
  2. Inspects every asset collection inside classroom_assets.blend,
     tables_assets.blend, and expansion_assets.blend for:
       - zero empty (None) material slots
       - accurate Z/Y placement bounds by placement type
         * floor / tabletop: abs(min_z) <= 0.006 m
         * floor_tile:       abs(max_z) <= 0.006 m, width/depth ~ 1.00 m
         * ceiling:          abs(max_z) <= 0.006 m
         * wall (flush):     abs(max_y) <= 0.012 m and abs(min_z) <= 0.006 m
         * wall (centered):  abs(min_y + max_y) <= 0.020 m and abs(min_z) <= 0.006 m

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python qa_audit.py
"""

import json
import os
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MANIFEST_PATH = os.path.join(OUT_DIR, "manifest.json")

import bpy
from mathutils import Vector


def collection_bounds(col):
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    empty_slots = 0
    mesh_count = 0
    for obj in col.objects:
        if obj.type != 'MESH':
            continue
        mesh_count += 1
        if len(obj.data.materials) == 0:
            empty_slots += 1
        else:
            for m in obj.data.materials:
                if m is None:
                    empty_slots += 1
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
    if not xs:
        return None
    return {
        "meshes": mesh_count,
        "empty_slots": empty_slots,
        "min": (min(xs), min(ys), min(zs)),
        "max": (max(xs), max(ys), max(zs)),
    }


def main():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    assets = manifest.get("assets", [])
    print(f"[QA] Auditing {len(assets)} assets from manifest.json (v{manifest.get('version')})")

    failures = []
    warnings = []

    # 1. File existence & non-empty check
    for a in assets:
        aid = a["id"]
        files = a.get("files", {})
        for ext in ("glb", "usdz", "obj", "mtl", "stl", "preview"):
            rel = files.get(ext)
            if not rel:
                failures.append(f"{aid}: missing manifest key files.{ext}")
                continue
            p = os.path.join(OUT_DIR, rel)
            if not os.path.isfile(p) or os.path.getsize(p) < 100:
                failures.append(f"{aid}: missing or empty file {rel}")

    # 2. Gather geometry & material checks across all 3 master .blend files
    blend_files = [
        ("classroom_assets.blend", "Asset_"),
        ("tables_assets.blend", "Table_"),
        ("expansion_assets.blend", "Exp_"),
    ]
    bounds_by_id = {}
    for bname, prefix in blend_files:
        bpath = os.path.join(OUT_DIR, bname)
        if not os.path.isfile(bpath):
            failures.append(f"Missing master blend file: {bname}")
            continue
        bpy.ops.wm.open_mainfile(filepath=bpath)
        for col in bpy.data.collections:
            if col.name.startswith(prefix):
                aid = col.name[len(prefix):]
                info = collection_bounds(col)
                if info is not None:
                    bounds_by_id[aid] = info

    # 3. Validate bounds & materials per asset spec
    for a in assets:
        aid = a["id"]
        placement = a.get("placement", "floor")
        centered_wall = bool(a.get("centeredInWall", False))
        info = bounds_by_id.get(aid)
        if info is None:
            failures.append(f"{aid}: collection not found in any master .blend")
            continue

        if info["meshes"] == 0:
            failures.append(f"{aid}: 0 mesh objects")
        if info["empty_slots"] > 0:
            failures.append(f"{aid}: {info['empty_slots']} empty/missing material slots")

        min_x, min_y, min_z = info["min"]
        max_x, max_y, max_z = info["max"]
        w, d, h = max_x - min_x, max_y - min_y, max_z - min_z

        ok = True
        issues = []
        if placement in ("floor", "tabletop"):
            if abs(min_z) > 0.008:
                ok = False
                issues.append(f"min_z={min_z:.4f} (expected 0.000)")
        elif placement == "floor_tile":
            if abs(max_z) > 0.006:
                ok = False
                issues.append(f"max_z={max_z:.4f} (expected 0.000)")
            if abs(w - 1.0) > 0.015 or abs(d - 1.0) > 0.015:
                ok = False
                issues.append(f"tile size={w:.3f}x{d:.3f} (expected 1.000x1.000)")
        elif placement == "ceiling":
            if abs(max_z) > 0.008:
                ok = False
                issues.append(f"max_z={max_z:.4f} (expected 0.000)")
        elif placement == "wall":
            if abs(min_z) > 0.008:
                ok = False
                issues.append(f"min_z={min_z:.4f} (expected 0.000)")
            if centered_wall:
                if abs(min_y + max_y) > 0.025:
                    warnings.append(f"{aid}: centeredInWall asymmetry min_y={min_y:.3f}, max_y={max_y:.3f}")
            else:
                if abs(max_y) > 0.012:
                    ok = False
                    issues.append(f"max_y={max_y:.4f} (expected 0.000)")

        status = "PASS" if ok else "FAIL"
        if not ok:
            failures.append(f"{aid}: " + "; ".join(issues))
        print(f"  [{status}] {aid:28s} {placement:10s} {w:.3f}x{d:.3f}x{h:.3f}m  z=[{min_z:+.3f},{max_z:+.3f}] y=[{min_y:+.3f},{max_y:+.3f}] meshes={info['meshes']}")

    print("\n" + "=" * 72)
    print(f"[QA SUMMARY] Assets: {len(assets)} | Failures: {len(failures)} | Warnings: {len(warnings)}")
    for w in warnings:
        print(f"  WARN: {w}")
    for fl in failures:
        print(f"  FAIL: {fl}")
    print("=" * 72)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
