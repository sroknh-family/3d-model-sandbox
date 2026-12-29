"""
Build Step 1A: Form 1 — Clean Realistic Human Master Avatar Bases (Classic & Soft).

Outputs:
  - public/avatars/bases/base_human_form.glb
  - public/avatars/previews/base_human_form.png        (512x512, #1E222B dark slate)
  - public/avatars/bases/base_human_form_soft.glb
  - public/avatars/previews/base_human_form_soft.png   (512x512, #1E222B dark slate)
  - blender/human_form_base_check.png                  (1536x1024 3x2 pose + face QA sheet)

Run:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
    /Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/avatar-sandbox-app/blender/build_human_form_bases.py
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

from human_form_core import (  # noqa: E402
    BASES_DIR,
    PREVIEWS_DIR,
    get_col,
    create_shared_rig,
    export_glb,
    set_clip_frame,
    _apply_pose,
    build_human_materials,
    build_human_body,
    build_human_hair_classic,
    build_human_hair_soft,
    add_human_animations,
    setup_human_studio,
    point_human_cam,
    render_to_path,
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
    "M_HumanSkin", "M_HumanHair", "M_HumanEye",
    "M_HumanLip", "M_HumanMouthLine", "M_HumanSclera",
    "M_HumanPupil", "M_HumanGlint", "M_HumanUnder",
}
MAX_BYTES = 340_000


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24


def evaluated_mesh_z_bounds(col):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_z = 1e9
    max_z = -1e9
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


def build_base(variant_name, soft=False):
    reset_scene()
    col = get_col(variant_name)
    arm = create_shared_rig("SharedRig", col)
    mats = build_human_materials()
    build_human_body(arm, mats, col, soft=soft, athletic_underlayer=True)
    if soft:
        build_human_hair_soft(mats, col, arm)
    else:
        build_human_hair_classic(mats, col, arm)
    add_human_animations(arm)

    # Verify rest-pose floor contact & height
    bpy.context.view_layer.update()
    min_z, max_z = evaluated_mesh_z_bounds(col)
    print(f"[BOUNDS] {variant_name} rest Z: min={min_z:.5f}, max={max_z:.5f}, height={max_z - min_z:.5f}")
    return col, arm


def capture_tile_to_array(tmp_path, width=512, height=512):
    render_to_path(tmp_path, width=width, height=height)
    img = bpy.data.images.load(tmp_path, check_existing=False)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((height, width, 4))
    bpy.data.images.remove(img)
    return arr


def save_contact_sheet(tiles, cols, rows, out_path):
    """Stitch list of (H, W, 4) float RGBA numpy arrays into a PNG (top-to-bottom row order)."""
    th, tw, _ = tiles[0].shape
    canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
    for idx, tile in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        # Blender image origin is bottom-left, so row 0 goes at the top
        y0 = (rows - 1 - r) * th
        x0 = c * tw
        canvas[y0:y0 + th, x0:x0 + tw, :] = tile
    img = bpy.data.images.new("_qa_sheet", width=cols * tw, height=rows * th, alpha=True)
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

    # Check global minY across all mesh POSITION accessors in glTF Y-up
    min_y = 1e9
    max_y = -1e9
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is None:
                continue
            acc = gltf["accessors"][pos_idx]
            if "min" in acc:
                min_y = min(min_y, acc["min"][1])
            if "max" in acc:
                max_y = max(max_y, acc["max"][1])

    if abs(min_y) > 0.0005:
        errs.append(f"glTF minY={min_y:.5f} (expected 0.0000)")

    # Total vertex/tri count
    verts = 0
    tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is not None:
                verts += gltf["accessors"][pos_idx]["count"]
            idx_acc = prim.get("indices")
            if idx_acc is not None:
                tris += gltf["accessors"][idx_acc]["count"] // 3

    status = "PASS" if not errs else f"FAIL ({'; '.join(errs)})"
    print(f"[QA] {os.path.basename(glb_path)}: {status} | {sz:,} bytes | {verts:,} verts, {tris:,} tris | "
          f"max_IBM_diff={max_ibm_diff:.8f} | minY={min_y:.5f}, maxY={max_y:.5f} | anims={sorted(anims)} | mats={sorted(mat_names)}")
    return not errs


def main():
    os.makedirs(BASES_DIR, exist_ok=True)
    os.makedirs(PREVIEWS_DIR, exist_ok=True)

    # Canonical bone order from existing base_human.glb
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

    tmp_tile = os.path.join(BLENDER_DIR, "_hf_qa_tile.png")
    qa_tiles = []

    # ------------------------------------------------------------------
    # 1. Human Form · Classic (`base_human_form.glb`)
    # ------------------------------------------------------------------
    col_c, arm_c = build_base("base_human_form", soft=False)
    out_c = os.path.join(BASES_DIR, "base_human_form.glb")
    export_glb(col_c, out_c, with_animations=True)

    cam = setup_human_studio(bg_hex="#1E222B", samples=32)

    # 512x512 studio preview (gentle idle poise, full body)
    set_clip_frame(arm_c, "idle", 1)
    point_human_cam(cam, (0.40, -2.12, 0.54), (0.0, 0.0, 0.460), lens=62.0)
    render_to_path(os.path.join(PREVIEWS_DIR, "base_human_form.png"), width=512, height=512)

    # Multi-pose QA check tiles for Classic (bare body, no hair on poses)
    hair_c = bpy.data.objects.get("region_default_hair")

    # Tile 0: idle front (bare body, no hair)
    if hair_c:
        hair_c.hide_render = True
    set_clip_frame(arm_c, "idle", 1)
    point_human_cam(cam, (0.0, -2.12, 0.50), (0.0, 0.0, 0.460), lens=62.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # Tile 1: walk side-3/4 (bare body)
    set_clip_frame(arm_c, "walk", 1)
    wz0, wz1 = evaluated_mesh_z_bounds(col_c)
    print(f"[POSE] walk f1 Z bounds: min={wz0:.5f}, max={wz1:.5f}")
    point_human_cam(cam, (1.54, -1.48, 0.50), (0.0, 0.0, 0.45), lens=62.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # Tile 2: sitting side-3/4 (bare body)
    set_clip_frame(arm_c, "sitting", 1)
    sz0, sz1 = evaluated_mesh_z_bounds(col_c)
    print(f"[POSE] sitting f1 Z bounds: min={sz0:.5f}, max={sz1:.5f}")
    point_human_cam(cam, (1.38, -1.24, 0.42), (0.0, -0.06, 0.33), lens=62.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # Tile 3: wave front-3/4 (bare body)
    set_clip_frame(arm_c, "wave", 1)
    hand_r_pos = arm_c.matrix_world @ arm_c.pose.bones["Hand.R"].tail
    print(f"[POSE] wave f1 Hand.R tail world pos: ({hand_r_pos.x:.3f}, {hand_r_pos.y:.3f}, {hand_r_pos.z:.3f})")
    point_human_cam(cam, (-0.76, -1.98, 0.54), (0.0, 0.0, 0.47), lens=62.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # Tile 4: Classic face + hair close-up 3/4
    if hair_c:
        hair_c.hide_render = False
    set_clip_frame(arm_c, "idle", 1)
    point_human_cam(cam, (0.25, -0.56, 0.865), (0.0, -0.01, 0.830), lens=75.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # ------------------------------------------------------------------
    # 2. Human Form · Soft (`base_human_form_soft.glb`)
    # ------------------------------------------------------------------
    col_s, arm_s = build_base("base_human_form_soft", soft=True)
    out_s = os.path.join(BASES_DIR, "base_human_form_soft.glb")
    export_glb(col_s, out_s, with_animations=True)

    cam = setup_human_studio(bg_hex="#1E222B", samples=32)

    # 512x512 studio preview
    set_clip_frame(arm_s, "idle", 1)
    point_human_cam(cam, (0.40, -2.12, 0.54), (0.0, 0.0, 0.460), lens=62.0)
    render_to_path(os.path.join(PREVIEWS_DIR, "base_human_form_soft.png"), width=512, height=512)

    # Tile 5: Soft face + sleek bob close-up 3/4
    point_human_cam(cam, (0.25, -0.56, 0.865), (0.0, -0.01, 0.830), lens=75.0)
    qa_tiles.append(capture_tile_to_array(tmp_tile))

    # Stitch 3x2 contact sheet
    sheet_path = os.path.join(BLENDER_DIR, "human_form_base_check.png")
    save_contact_sheet(qa_tiles, cols=3, rows=2, out_path=sheet_path)

    # ------------------------------------------------------------------
    # 3. Verify both GLBs
    # ------------------------------------------------------------------
    ok_c = check_glb(out_c, ref_bones, ref_ibms)
    ok_s = check_glb(out_s, ref_bones, ref_ibms)
    if not (ok_c and ok_s):
        sys.exit(1)
    print("\nALL HUMAN FORM BASES PASSED QA.")


if __name__ == "__main__":
    main()
