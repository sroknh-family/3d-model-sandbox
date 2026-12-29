"""QA audit for ALL 72 stylized, Roblox R15 & Realistic Human Form GLBs."""
import json
import os
import struct
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(APP_DIR, "public", "avatars")
EXPECTED_ANIMS = {"idle", "walk", "sit_down", "sitting", "wave"}

TARGETS = [
    ("bases/base_human.glb", True, 340_000),
    ("bases/base_cat.glb", True, 340_000),
    ("bases/base_shiba.glb", True, 340_000),
    ("bases/base_bunny.glb", True, 340_000),
    ("bases/base_frog.glb", True, 340_000),
    ("clothes/shirt_school_white.glb", False, 110_000),
    ("clothes/shirt_hoodie.glb", False, 110_000),
    ("clothes/shirt_jacket.glb", False, 110_000),
    ("clothes/pants_school_navy.glb", False, 110_000),
    ("clothes/pants_shorts.glb", False, 110_000),
    ("shoes/shoes_sneakers.glb", False, 110_000),
    ("shoes/shoes_loafers.glb", False, 110_000),
    ("hair/hair_bob.glb", False, 110_000),
    ("hair/hair_spiky.glb", False, 110_000),
    ("hair/hair_pigtails.glb", False, 110_000),
    ("face/face_blush.glb", False, 95_000),
    ("face/face_stars.glb", False, 95_000),
    ("face/face_bandaid.glb", False, 95_000),
    ("glasses/glasses_round.glb", False, 95_000),
    ("glasses/glasses_shades.glb", False, 95_000),
    ("hat/hat_cap.glb", False, 110_000),
    ("hat/hat_grad.glb", False, 110_000),
    ("hat/hat_crown.glb", False, 110_000),
    ("bases/base_knight.glb", True, 380_000),
    ("hat/hat_knight_helm.glb", False, 180_000),
    ("clothes/shirt_knight_armor.glb", False, 380_000),
    ("clothes/pants_knight_armor.glb", False, 240_000),
    ("shoes/shoes_knight_boots.glb", False, 180_000),
    # Creative Avatar & Outfit Drop (12 GLBs)
    ("bases/base_astro.glb", True, 340_000),
    ("bases/base_axolotl.glb", True, 340_000),
    ("clothes/shirt_astro_pack.glb", False, 120_000),
    ("hat/hat_astro_helm.glb", False, 120_000),
    ("hat/hat_sprout.glb", False, 120_000),
    ("hat/hat_wizard.glb", False, 120_000),
    ("clothes/shirt_mage_robe.glb", False, 120_000),
    ("clothes/pants_mage_skirt.glb", False, 120_000),
    ("hair/hair_cloud_bun.glb", False, 120_000),
    ("glasses/glasses_star_visor.glb", False, 120_000),
    ("face/face_cyber_cheek.glb", False, 120_000),
    ("shoes/shoes_hover_kicks.glb", False, 120_000),
    # Roblox R15 Avatar & UGC Drop (17 GLBs)
    ("bases/base_roblox_noob.glb", True, 340_000),
    ("bases/base_roblox_student.glb", True, 340_000),
    ("bases/base_roblox_bacon.glb", True, 340_000),
    ("bases/base_roblox_cat.glb", True, 340_000),
    ("bases/base_roblox_axolotl.glb", True, 340_000),
    ("hair/hair_roblox_bacon.glb", False, 120_000),
    ("hair/hair_roblox_messy.glb", False, 120_000),
    ("hair/hair_roblox_twin.glb", False, 120_000),
    ("hat/hat_roblox_dominus.glb", False, 120_000),
    ("hat/hat_roblox_valk.glb", False, 120_000),
    ("hat/hat_roblox_cap.glb", False, 120_000),
    ("glasses/glasses_roblox_shades.glb", False, 120_000),
    ("face/face_roblox_wink.glb", False, 120_000),
    ("clothes/shirt_roblox_hoodie.glb", False, 120_000),
    ("clothes/shirt_roblox_uniform.glb", False, 120_000),
    ("clothes/pants_roblox_cargo.glb", False, 120_000),
    ("shoes/shoes_roblox_kicks.glb", False, 120_000),
    # Form 1 — Clean Realistic Human Master Avatar (15 GLBs)
    ("bases/base_human_form.glb", True, 380_000),
    ("bases/base_human_form_soft.glb", True, 380_000),
    ("hair/hair_form_short.glb", False, 120_000),
    ("hair/hair_form_bob.glb", False, 120_000),
    ("hair/hair_form_long.glb", False, 120_000),
    ("hair/hair_form_ponytail.glb", False, 120_000),
    ("clothes/shirt_form_tee.glb", False, 120_000),
    ("clothes/shirt_form_school.glb", False, 120_000),
    ("clothes/shirt_form_hoodie.glb", False, 120_000),
    ("clothes/pants_form_trousers.glb", False, 120_000),
    ("clothes/pants_form_skirt.glb", False, 120_000),
    ("clothes/pants_form_shorts.glb", False, 120_000),
    ("shoes/shoes_form_sneakers.glb", False, 120_000),
    ("shoes/shoes_form_loafers.glb", False, 120_000),
    ("glasses/glasses_form_round.glb", False, 120_000),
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
                errs.append(f"bone order mismatch ({len(joints)} joints)")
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
            print(f"PASS {rel:34s} {sz/1024:6.1f} KB  22 bones OK")
    print(f"\nSUMMARY: {len(TARGETS) - fails} / {len(TARGETS)} PASS")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
