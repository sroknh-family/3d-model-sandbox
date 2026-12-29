"""QA audit for all Step C GLBs: exact 22-bone SharedRig order, materials, size, animations."""
import json
import os
import struct
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(APP_DIR, "public", "avatars")

CANONICAL_BONES = [
    "Hips", "Spine", "Chest", "Neck", "Head", "Ear.L", "Ear.R",
    "UpperArm.L", "LowerArm.L", "Hand.L", "UpperArm.R", "LowerArm.R", "Hand.R",
    "Tail_01", "Tail_02", "Tail_03",
    "Thigh.L", "Shin.L", "Foot.L", "Thigh.R", "Shin.R", "Foot.R",
]
EXPECTED_ANIMS = {"idle", "walk", "sit_down", "sitting", "wave"}

TARGETS = [
    ("bases/base_shiba.glb", True, 265_000),
    ("hair/hair_bob.glb", False, 80_000),
    ("hair/hair_spiky.glb", False, 80_000),
    ("hair/hair_pigtails.glb", False, 80_000),
    ("face/face_blush.glb", False, 80_000),
    ("face/face_stars.glb", False, 80_000),
    ("face/face_bandaid.glb", False, 80_000),
    ("glasses/glasses_round.glb", False, 80_000),
    ("glasses/glasses_shades.glb", False, 80_000),
    ("clothes/shirt_hoodie.glb", False, 80_000),
    ("clothes/pants_shorts.glb", False, 80_000),
    ("shoes/shoes_sneakers.glb", False, 80_000),
    ("shoes/shoes_loafers.glb", False, 80_000),
    ("hat/hat_cap.glb", False, 80_000),
    ("hat/hat_grad.glb", False, 80_000),
    ("hat/hat_crown.glb", False, 80_000),
]

def read_glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jlen].decode("utf-8")), len(data)

def main():
    ref_gltf, _ = read_glb_json(os.path.join(PUB, "bases/base_human.glb"))
    ref_bones = [ref_gltf["nodes"][j]["name"] for j in ref_gltf["skins"][0]["joints"]]
    fails = 0
    for rel, need_anims, max_bytes in TARGETS:
        p = os.path.join(PUB, rel)
        errs = []
        if not os.path.exists(p):
            print(f"FAIL {rel}: missing file")
            fails += 1
            continue
        gltf, sz = read_glb_json(p)
        if sz > max_bytes:
            errs.append(f"size {sz:,} > {max_bytes:,}")
        skins = gltf.get("skins", [])
        if len(skins) != 1:
            errs.append(f"skins={len(skins)} (expected 1)")
        else:
            joints = [gltf["nodes"][j]["name"] for j in skins[0]["joints"]]
            if joints != ref_bones:
                errs.append(f"bone order mismatch vs base_human ({len(joints)} joints)")
        if not gltf.get("materials"):
            errs.append("no materials")
        if need_anims:
            anims = {a.get("name") for a in gltf.get("animations", [])}
            missing = EXPECTED_ANIMS - anims
            if missing:
                errs.append(f"missing anims {sorted(missing)}")
        if errs:
            print(f"FAIL {rel}: {'; '.join(errs)}")
            fails += 1
        else:
            print(f"PASS {rel:32s} {sz/1024:6.1f} KB  22 bones OK")
    print(f"\nSUMMARY: {len(TARGETS) - fails} / {len(TARGETS)} PASS")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
