"""
Build Step 1: Youthful Modern Anime / VRoid / Zepeto Teen Form 1 Master Bases
derived from Official Blender Studio CC0 `GEO-body_female_stylized`.

Outputs:
  - blender/sources/studio_form1_master.blend       (MasterArmature + MasterBody_Classic + MasterBody_Soft)
  - blender/sources/studio_landmarks.json           (Exact calibrated landmarks for Classic & Soft)
  - public/avatars/bases/base_human_form.glb        (<= 380,000 bytes, max_IBM_diff == 0.00000000)
  - public/avatars/previews/base_human_form.png     (512x512, bright clean studio preview)
  - public/avatars/bases/base_human_form_soft.glb   (<= 380,000 bytes, max_IBM_diff == 0.00000000)
  - public/avatars/previews/base_human_form_soft.png(512x512, bright clean studio preview)
  - blender/studio_human_base_check.png             (1536x1024 3x2 pose + large face/hair QA sheet)

Run:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
    /Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/avatar-sandbox-app/blender/build_studio_human_bases.py
"""

import json
import os
import struct
import sys
import numpy as np
import bpy
from mathutils import Vector

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from studio_human_core import (  # noqa: E402
    BASES_DIR,
    PREVIEWS_DIR,
    MASTER_BLEND_PATH,
    LANDMARKS_JSON_PATH,
    get_col,
    link,
    create_shared_rig,
    set_clip_frame,
    build_studio_materials,
    import_and_prepare_artist_mesh,
    pose_align_to_shared_bones,
    sculpt_youthful_teen_anatomy,
    apply_ellipsoidal_face_normals,
    rig_uncut_body_to_shared_bones,
    assign_body_materials,
    build_studio_eyes_and_brows,
    split_body_into_regions_with_custom_normals,
    build_studio_hair_classic,
    build_studio_hair_soft,
    measure_landmarks,
    add_studio_animations,
    export_studio_glb,
    setup_studio_scene,
    point_studio_cam,
    render_studio,
)

EXPECTED_BONES = [
    "Hips", "Spine", "Chest", "Neck", "Head", "Ear.L", "Ear.R",
    "UpperArm.L", "LowerArm.L", "Hand.L",
    "UpperArm.R", "LowerArm.R", "Hand.R",
    "Tail_01", "Tail_02", "Tail_03",
    "Thigh.L", "Shin.L", "Foot.L",
    "Thigh.R", "Shin.R", "Foot.R",
]
EXPECTED_ANIMS = {"idle", "walk", "sit_down", "sitting", "wave"}
REQUIRED_MATS = {
    "M_HumanSkin", "M_HumanHair", "M_HumanEye", "M_HumanEyeLight",
    "M_HumanLip", "M_HumanMouthLine", "M_HumanSclera",
    "M_HumanPupil", "M_HumanGlint", "M_FaceBlush", "M_HumanUnder",
}
MAX_BYTES = 380_000


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24


def evaluated_mesh_z_bounds(col):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_z, max_z = 1e9, -1e9
    for obj in col.objects:
        if obj.type != 'MESH' or not obj.visible_get():
            continue
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            wz = (mw @ v.co).z
            if wz < min_z:
                min_z = wz
            if wz > max_z:
                max_z = wz
        ev.to_mesh_clear()
    return min_z, max_z


def verify_landmark_alignment(landmarks_all):
    """Verify Classic & Soft shared head & limb landmarks match within <= 3.0mm!"""
    c = landmarks_all["classic"]
    s = landmarks_all["soft"]

    checks = [
        ("head_center", Vector(c["head_center"]), Vector(s["head_center"])),
        ("eye_z",       c["eye_L"][2],            s["eye_L"][2]),
        ("brow_z",      c["brow_z"],              s["brow_z"]),
        ("ear_z",       c["ear_L"][2],            s["ear_L"][2]),
        ("crown_z",     c["crown_z"],             s["crown_z"]),
        ("elbow_L",     Vector(c["elbow_L"]),     Vector(s["elbow_L"])),
        ("wrist_L",     Vector(c["wrist_L"]),     Vector(s["wrist_L"])),
    ]
    print("\n=== CLASSIC vs SOFT SHARED LANDMARK ALIGNMENT ===")
    ok = True
    for name, vc, vs in checks:
        if isinstance(vc, Vector):
            diff_mm = (vc - vs).length * 1000.0
            print(f"  {name:12s}: Classic={[round(x,4) for x in vc]} | Soft={[round(x,4) for x in vs]} | diff={diff_mm:.2f} mm")
        else:
            diff_mm = abs(vc - vs) * 1000.0
            print(f"  {name:12s}: Classic={vc:.5f} | Soft={vs:.5f} | diff={diff_mm:.2f} mm")
        if diff_mm > 3.01:
            print(f"    [FAIL] {name} diff {diff_mm:.2f} mm > 3.00 mm!")
            ok = False
    print("=================================================\n")
    return ok


def build_calibrated_master_blend():
    """Create & save `studio_form1_master.blend` (MasterArmature + MasterBody_Classic + MasterBody_Soft)
    plus `studio_landmarks.json`."""
    reset_scene()
    col_master = get_col("StudioForm1Master")
    master_arm = create_shared_rig("MasterArmature", col_master)
    mats = build_studio_materials()

    landmarks_all = {}
    eye_specs_all = {}

    for variant in ("classic", "soft"):
        soft = (variant == "soft")
        tmp_col = get_col(f"_Prep_{variant}")
        body, raw_eyes, eye_specs = import_and_prepare_artist_mesh(variant, tmp_col)
        pose_align_to_shared_bones(body, raw_eyes, eye_specs, variant, tmp_col)
        joints = sculpt_youthful_teen_anatomy(body, variant)
        assign_body_materials(body, mats, soft=soft)
        # Apply smooth ellipsoidal proxy face normals (~80% front-face blend, zero muddy shadows!)
        apply_ellipsoidal_face_normals(body, blend_strength=0.82)
        rig_uncut_body_to_shared_bones(body, master_arm, joints, variant, tmp_col)

        for eo in raw_eyes.values():
            ed = eo.data
            bpy.data.objects.remove(eo, do_unlink=True)
            bpy.data.meshes.remove(ed, do_unlink=True)

        link(body, col_master)
        bpy.data.collections.remove(tmp_col)

        lm = measure_landmarks(body, eye_specs, joints)
        landmarks_all[variant] = lm
        eye_specs_all[variant] = {
            tag: {
                "center": [float(d["center"].x), float(d["center"].y), float(d["center"].z)],
                "radius": float(d["radius"]),
            }
            for tag, d in eye_specs.items()
        }
        print(f"[MASTER] {body.name}: verts={len(body.data.vertices)}, polys={len(body.data.polygons)}, "
              f"height={lm['total_height']:.4f}m, shoulder_L={lm['shoulder_L']}, hip_z={lm['hip_z']:.4f}")

    if not verify_landmark_alignment(landmarks_all):
        raise RuntimeError("Landmark alignment exceeded 3.0mm tolerance!")

    os.makedirs(os.path.dirname(LANDMARKS_JSON_PATH), exist_ok=True)
    with open(LANDMARKS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(landmarks_all, f, indent=2)
    print(f"[LANDMARKS] Saved {LANDMARKS_JSON_PATH}")

    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND_PATH)
    print(f"[MASTER BLEND] Saved {MASTER_BLEND_PATH} ({os.path.getsize(MASTER_BLEND_PATH):,} bytes)")
    return landmarks_all, eye_specs_all


def build_variant_from_master(variant, landmarks, eye_specs_ser):
    """Build exportable modular Form 1 base scene from calibrated `studio_form1_master.blend`."""
    soft = (variant == "soft")
    master_name = "MasterBody_Soft" if soft else "MasterBody_Classic"

    reset_scene()
    with bpy.data.libraries.load(MASTER_BLEND_PATH, link=False) as (df, dt):
        dt.objects = [master_name]

    col_ref = get_col("_UncutRef")
    uncut_body = bpy.data.objects[master_name]
    link(uncut_body, col_ref)
    for m in list(uncut_body.modifiers):
        if m.type == 'ARMATURE':
            uncut_body.modifiers.remove(m)
    uncut_body.parent = None
    uncut_body.matrix_world.identity()

    col = get_col("base_human_form_soft" if soft else "base_human_form")
    arm = create_shared_rig("SharedRig", col)
    mats = build_studio_materials()

    # Re-ensure smooth ellipsoidal proxy face normals on uncut reference before DATA_TRANSFER!
    apply_ellipsoidal_face_normals(uncut_body, blend_strength=0.82)

    uncut_body.parent = arm
    mod = uncut_body.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm

    eye_specs = {
        tag: {"center": Vector(d["center"]), "radius": d["radius"]}
        for tag, d in eye_specs_ser.items()
    }
    face_extras = build_studio_eyes_and_brows(uncut_body, eye_specs, mats, col, soft=soft)
    split_body_into_regions_with_custom_normals(uncut_body, face_extras, arm, col)

    if soft:
        build_studio_hair_soft(uncut_body, landmarks, mats, col, arm)
    else:
        build_studio_hair_classic(uncut_body, landmarks, mats, col, arm)

    ref_mesh = uncut_body.data
    bpy.data.objects.remove(uncut_body, do_unlink=True)
    bpy.data.meshes.remove(ref_mesh, do_unlink=True)
    bpy.data.collections.remove(col_ref)

    add_studio_animations(arm, soft=soft)
    bpy.context.view_layer.update()
    min_z, max_z = evaluated_mesh_z_bounds(col)
    print(f"[BOUNDS] {variant} rest Z: min={min_z:.5f}, max={max_z:.5f}, height={max_z - min_z:.5f}")
    return col, arm


def capture_tile_to_array(tmp_path, width=512, height=512):
    render_studio(tmp_path, width=width, height=height)
    img = bpy.data.images.load(tmp_path, check_existing=False)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((height, width, 4))
    bpy.data.images.remove(img)
    return arr


def save_contact_sheet(tiles, cols, rows, out_path):
    th, tw, _ = tiles[0].shape
    canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
    for idx, tile in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        y0 = (rows - 1 - r) * th
        x0 = c * tw
        canvas[y0:y0 + th, x0:x0 + tw, :] = tile
    img = bpy.data.images.new("_studio_sheet", width=cols * tw, height=rows * th, alpha=True)
    img.pixels.foreach_set(canvas.ravel())
    img.filepath_raw = out_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    print(f"[SHEET] {out_path} ({cols * tw}x{rows * th})")


def _read_ibm_array(gltf, blob):
    acc_idx = gltf["skins"][0]["inverseBindMatrices"]
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"] * 16
    return struct.unpack_from(f"<{count}f", blob, offset)


def check_glb(glb_path, ref_bones, ref_ibms):
    with open(glb_path, "rb") as f:
        data = f.read()
    sz = len(data)
    jlen = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    bin_off = 20 + jlen
    blen = struct.unpack_from("<I", data, bin_off)[0]
    blob = data[bin_off + 8:bin_off + 8 + blen]

    errs = []
    if sz > MAX_BYTES:
        errs.append(f"size {sz:,} > {MAX_BYTES:,}")

    skins = gltf.get("skins", [])
    max_ibm_diff = -1.0
    if len(skins) != 1:
        errs.append(f"skins={len(skins)} (expected 1)")
    else:
        joints = [gltf["nodes"][j]["name"] for j in skins[0]["joints"]]
        if joints != ref_bones:
            errs.append(f"bone order mismatch: {joints}")
        else:
            ibms = _read_ibm_array(gltf, blob)
            max_ibm_diff = max(abs(a - b) for a, b in zip(ibms, ref_ibms))
            if max_ibm_diff > 1e-7:
                errs.append(f"max_IBM_diff={max_ibm_diff:.8f} > 0")

    anims = {a.get("name") for a in gltf.get("animations", [])}
    missing_anims = EXPECTED_ANIMS - anims
    if missing_anims:
        errs.append(f"missing anims: {sorted(missing_anims)}")

    mat_names = {m.get("name") for m in gltf.get("materials", [])}
    missing_mats = REQUIRED_MATS - mat_names
    if missing_mats:
        errs.append(f"missing materials: {sorted(missing_mats)}")

    min_y, max_y = 1e9, -1e9
    verts, tris = 0, 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is not None:
                acc = gltf["accessors"][pos_idx]
                verts += acc["count"]
                if "min" in acc:
                    min_y = min(min_y, acc["min"][1])
                if "max" in acc:
                    max_y = max(max_y, acc["max"][1])
            idx_acc = prim.get("indices")
            if idx_acc is not None:
                tris += gltf["accessors"][idx_acc]["count"] // 3

    if abs(min_y) > 0.0005:
        errs.append(f"glTF minY={min_y:.5f} (expected 0.0000)")

    status = "PASS" if not errs else f"FAIL ({'; '.join(errs)})"
    print(
        f"[QA] {os.path.basename(glb_path)}: {status} | {sz:,} bytes | {verts:,} verts, {tris:,} tris | "
        f"max_IBM_diff={max_ibm_diff:.8f} | minY={min_y:.5f}, maxY={max_y:.5f} | "
        f"anims={sorted(anims)} | mats={sorted(mat_names)}"
    )
    return not errs


def main():
    os.makedirs(BASES_DIR, exist_ok=True)
    os.makedirs(PREVIEWS_DIR, exist_ok=True)

    ref_path = os.path.join(BASES_DIR, "base_human.glb")
    with open(ref_path, "rb") as f:
        rdata = f.read()
    rjlen = struct.unpack_from("<I", rdata, 12)[0]
    ref_gltf = json.loads(rdata[20:20 + rjlen].decode("utf-8"))
    rbin_off = 20 + rjlen
    rblen = struct.unpack_from("<I", rdata, rbin_off)[0]
    ref_blob = rdata[rbin_off + 8:rbin_off + 8 + rblen]
    ref_bones = [ref_gltf["nodes"][j]["name"] for j in ref_gltf["skins"][0]["joints"]]
    ref_ibms = _read_ibm_array(ref_gltf, ref_blob)
    assert ref_bones == EXPECTED_BONES, f"Unexpected reference bones: {ref_bones}"

    # 1. Build & save calibrated master .blend + landmarks JSON
    landmarks_all, eye_specs_all = build_calibrated_master_blend()

    tmp_tile = os.path.join(BLENDER_DIR, "_studio_qa_tile.png")
    qa_tiles = [None] * 6

    # 2. Teen Boy (`base_human_form.glb`)
    col_c, arm_c = build_variant_from_master("classic", landmarks_all["classic"], eye_specs_all["classic"])
    out_c = os.path.join(BASES_DIR, "base_human_form.glb")
    export_studio_glb(col_c, out_c, with_animations=True)

    cam = setup_studio_scene(bg_hex="#262D3B", samples=36)

    # 512x512 studio preview (Boy front-3/4 idle)
    set_clip_frame(arm_c, "idle", 1)
    point_studio_cam(cam, (0.38, -2.14, 0.56), (0.0, 0.0, 0.49), lens=62.0)
    render_studio(os.path.join(PREVIEWS_DIR, "base_human_form.png"), width=512, height=512)

    # Tile 0: Boy front idle
    set_clip_frame(arm_c, "idle", 1)
    point_studio_cam(cam, (0.0, -2.14, 0.52), (0.0, 0.0, 0.49), lens=62.0)
    qa_tiles[0] = capture_tile_to_array(tmp_tile)

    # Tile 1: Boy walk 3/4
    set_clip_frame(arm_c, "walk", 1)
    wz0, wz1 = evaluated_mesh_z_bounds(col_c)
    print(f"[POSE classic] walk f1 Z bounds: min={wz0:.5f}, max={wz1:.5f}")
    point_studio_cam(cam, (1.52, -1.50, 0.52), (0.0, 0.0, 0.48), lens=62.0)
    qa_tiles[1] = capture_tile_to_array(tmp_tile)

    # Log Boy sitting bounds too
    set_clip_frame(arm_c, "sitting", 1)
    sz0, sz1 = evaluated_mesh_z_bounds(col_c)
    print(f"[POSE classic] sitting f1 Z bounds: min={sz0:.5f}, max={sz1:.5f}")

    # Tile 3: Boy wave front-3/4
    set_clip_frame(arm_c, "wave", 1)
    hand_r = arm_c.matrix_world @ arm_c.pose.bones["Hand.R"].tail
    print(f"[POSE classic] wave f1 Hand.R tail: ({hand_r.x:.3f}, {hand_r.y:.3f}, {hand_r.z:.3f})")
    point_studio_cam(cam, (-0.72, -2.04, 0.56), (0.0, 0.0, 0.50), lens=62.0)
    qa_tiles[3] = capture_tile_to_array(tmp_tile)

    # Tile 4: LARGE Boy face/hair close-up (front-3/4 so eyes, sparkles, blush, smile & curtain locks shine!)
    set_clip_frame(arm_c, "idle", 1)
    hc_c = landmarks_all["classic"]["head_center"]
    point_studio_cam(cam, (0.17, -0.45, hc_c[2] + 0.018), (0.0, -0.025, hc_c[2] - 0.002), lens=80.0)
    qa_tiles[4] = capture_tile_to_array(tmp_tile)

    # 3. Teen Girl (`base_human_form_soft.glb`)
    col_s, arm_s = build_variant_from_master("soft", landmarks_all["soft"], eye_specs_all["soft"])
    out_s = os.path.join(BASES_DIR, "base_human_form_soft.glb")
    export_studio_glb(col_s, out_s, with_animations=True)

    cam = setup_studio_scene(bg_hex="#262D3B", samples=36)

    # 512x512 studio preview (Girl front-3/4 idle, matched framing to Boy)
    set_clip_frame(arm_s, "idle", 1)
    point_studio_cam(cam, (0.38, -2.14, 0.56), (0.0, 0.0, 0.49), lens=62.0)
    render_studio(os.path.join(PREVIEWS_DIR, "base_human_form_soft.png"), width=512, height=512)

    # Log Girl walk bounds
    set_clip_frame(arm_s, "walk", 1)
    swz0, swz1 = evaluated_mesh_z_bounds(col_s)
    print(f"[POSE soft] walk f1 Z bounds: min={swz0:.5f}, max={swz1:.5f}")

    # Tile 2: Girl sitting 3/4
    set_clip_frame(arm_s, "sitting", 1)
    ssz0, ssz1 = evaluated_mesh_z_bounds(col_s)
    print(f"[POSE soft] sitting f1 Z bounds: min={ssz0:.5f}, max={ssz1:.5f}")
    point_studio_cam(cam, (1.38, -1.26, 0.44), (0.0, -0.05, 0.36), lens=62.0)
    qa_tiles[2] = capture_tile_to_array(tmp_tile)

    # Tile 5: LARGE Girl face/hair close-up (front-3/4 matching Boy!)
    set_clip_frame(arm_s, "idle", 1)
    hc_s = landmarks_all["soft"]["head_center"]
    point_studio_cam(cam, (0.17, -0.45, hc_s[2] + 0.018), (0.0, -0.025, hc_s[2] - 0.002), lens=80.0)
    qa_tiles[5] = capture_tile_to_array(tmp_tile)

    # Stitch 3x2 contact sheet (`blender/studio_human_base_check.png`, 1536x1024)
    sheet_path = os.path.join(BLENDER_DIR, "studio_human_base_check.png")
    save_contact_sheet(qa_tiles, cols=3, rows=2, out_path=sheet_path)

    # 4. Verify BOTH GLBs
    ok_c = check_glb(out_c, ref_bones, ref_ibms)
    ok_s = check_glb(out_s, ref_bones, ref_ibms)
    if not (ok_c and ok_s):
        sys.exit(1)
    print("\nALL STUDIO FORM 1 YOUTHFUL ANIME TEEN BASES PASSED QA.")


if __name__ == "__main__":
    main()
