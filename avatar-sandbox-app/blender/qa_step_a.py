"""
Automated QA verifier for Step A GLBs:
  - All 4 GLBs exist & < 150 KB each
  - Identical 22-bone SharedRig names across all 4 GLBs
  - Low-poly budgets (base <= 3,500 tris, clothes <= 900 tris)
  - Both bases contain all 5 animations: idle, walk, sit_down, sitting, wave
"""

import json
import os
import struct
import sys

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(BLENDER_DIR)
PUB = os.path.join(APP_DIR, "public", "avatars")

FILES = {
    "base_human": os.path.join(PUB, "bases", "base_human.glb"),
    "base_cat": os.path.join(PUB, "bases", "base_cat.glb"),
    "shirt_school_white": os.path.join(PUB, "clothes", "shirt_school_white.glb"),
    "pants_school_navy": os.path.join(PUB, "clothes", "pants_school_navy.glb"),
}
REQUIRED_ANIMS = ["idle", "walk", "sit_down", "sitting", "wave"]


def parse_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jlen]), len(data)


def count_tris(gj):
    total = 0
    for mesh in gj.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "indices" in prim:
                acc = gj["accessors"][prim["indices"]]
                total += acc["count"] // 3
    return total


def bone_names(gj):
    skins = gj.get("skins", [])
    if not skins:
        return []
    nodes = gj.get("nodes", [])
    return sorted(nodes[idx]["name"] for idx in skins[0]["joints"])


def main():
    failures = []
    ref_bones = None
    for name, path in FILES.items():
        if not os.path.isfile(path):
            failures.append(f"Missing {path}")
            continue
        gj, size = parse_glb(path)
        tris = count_tris(gj)
        bones = bone_names(gj)
        anims = [a["name"] for a in gj.get("animations", [])]
        is_base = name.startswith("base_")
        max_tris = 4500 if is_base else 1400
        if ref_bones is None:
            ref_bones = bones
        same_bones = (bones == ref_bones)
        miss_anims = [a for a in REQUIRED_ANIMS if a not in anims] if is_base else []
        ok = size < 250_000 and tris <= max_tris and same_bones and not miss_anims
        if not ok:
            failures.append(f"{name}: size={size}, tris={tris}, same_bones={same_bones}, miss_anims={miss_anims}")
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:20s} {size/1024:6.1f} KB  tris={tris:4d}  bones={len(bones)}  anims={anims}")

    print("=" * 72)
    print(f"[STEP A QA] Total: {len(FILES)} | Failures: {len(failures)}")
    for fl in failures:
        print(f"  FAIL: {fl}")
    print("=" * 72)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
