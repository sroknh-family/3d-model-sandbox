"""
Studio-Grade Form 1 Youthful Modern Anime / VRoid / Zepeto Teen Human Core
built from Official Blender Studio CC0 Human Base Meshes v1.4.1 (`GEO-body_female_stylized`).

Single source of truth shared between:
  - `blender/build_studio_human_bases.py` (Step 1: Youthful Teen Boy & Girl Master Bases)
  - Future wardrobe builders reading `studio_form1_master.blend` & `studio_landmarks.json`

Read-only import of canonical 22-bone `SHARED_BONES` from `cartoon_rig_core.py` ensures
`max_IBM_diff == 0.00000000` against `base_human.glb` and exact `sit_dz = -0.175` fit
for `CHAIR_SEAT_HEIGHT = 0.23`.
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

# Read-only reuse of canonical 22-bone skeleton, binding & paths (NEVER modify cartoon_rig_core.py)
from cartoon_rig_core import (  # noqa: E402,F401
    SHARED_BONES,
    create_shared_rig,
    bind_rigid,
    srgb_hex,
    APP_DIR,
    PUBLIC_AVATARS,
    BASES_DIR,
    PREVIEWS_DIR,
    get_col,
    link,
    smooth_and_mat,
    smoothstep,
    join_objs,
    set_clip_frame,
    _apply_pose,
    _author_clip,
)

SOURCES_DIR = os.path.join(BLENDER_DIR, "sources")
SOURCE_BLEND_PATH = os.path.join(
    SOURCES_DIR,
    "human-base-meshes-v1.4.1",
    "human-base-meshes-bundle-v1.4.1",
    "human_base_meshes_bundle.blend",
)
MASTER_BLEND_PATH = os.path.join(SOURCES_DIR, "studio_form1_master.blend")
LANDMARKS_JSON_PATH = os.path.join(SOURCES_DIR, "studio_landmarks.json")

SIT_DZ = -0.175

# BOTH youthful teen bases derive from `GEO-body_female_stylized` (the cleaner anime-friendly CC0 quad mesh)
# so Teen Boy & Teen Girl share identical appealing face landmarks & clean limb alignment (<= 3mm diff)!
VARIANT_CONFIG = {
    "classic": {
        "source_obj": "GEO-body_female_stylized",
        "target_height": 0.9545,
        "master_name": "MasterBody_Classic",
        "ear_tuck": 0.78,
        "soft": False,
    },
    "soft": {
        "source_obj": "GEO-body_female_stylized",
        "target_height": 0.9522,
        "master_name": "MasterBody_Soft",
        "ear_tuck": 0.76,
        "soft": True,
    },
}

# Verified `.sculpt_face_set` mapping after UNSUBDIV(2)
FACE_SET_REGIONS = {
    "region_head": {44, 29, 27, 28, 37, 45, 46, 47, 48, 49},
    "region_neck": {6},
    "region_torso": {259},
    "region_pelvis": {258},
    "region_upper_arms": {260, 263},
    "region_forearms": {262},
    "region_hands": {273, 359, 285, 284, 281, 278, 280, 277, 286, 283, 276, 274, 279, 282, 275, 272},
    "region_thighs": {256},
    "region_shins": {257},
    "region_feet": {288, 316, 317, 318, 319, 320, 321, 322},
}

FS_TO_REGION = {}
for _rname, _fids in FACE_SET_REGIONS.items():
    for _fid in _fids:
        FS_TO_REGION[_fid] = _rname

REGION_ORDER = [
    "region_head",
    "region_neck",
    "region_torso",
    "region_pelvis",
    "region_upper_arms",
    "region_forearms",
    "region_hands",
    "region_thighs",
    "region_shins",
    "region_feet",
]

NON_DEFORM_BONES = ("Ear.L", "Ear.R", "Tail_01", "Tail_02", "Tail_03")
FRONT_FACE_PROXY_FS = {44, 45, 46, 27, 28, 37, 47, 48}


# ---------------------------------------------------------------------------
# Studio PBR Materials (All 11 Required Form 1 Materials + Wardrobe Targets)
# ---------------------------------------------------------------------------
def make_studio_mat(name, hex_color, roughness=0.56, spec=0.22, coat=0.0, metallic=0.0, emission_strength=0.0):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    rgb = srgb_hex(hex_color)
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.16 if coat > 0.25 else 0.28
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


def build_studio_materials():
    """Canonical VRoid / Zepeto Form 1 PBR material set (all 11 required materials + wardrobe targets)."""
    return {
        "skin": make_studio_mat("M_HumanSkin", "#F2C2A2", roughness=0.56, spec=0.20, coat=0.0),
        "lip": make_studio_mat("M_HumanLip", "#DC8980", roughness=0.46, spec=0.22, coat=0.03),
        "mouth_line": make_studio_mat("M_HumanMouthLine", "#A25C56", roughness=0.60, spec=0.08, coat=0.0),
        "hair": make_studio_mat("M_HumanHair", "#261F26", roughness=0.56, spec=0.25, coat=0.02),
        "eye": make_studio_mat("M_HumanEye", "#233C7A", roughness=0.10, spec=0.62, coat=0.25),
        "eye_light": make_studio_mat("M_HumanEyeLight", "#6CB4FF", roughness=0.08, spec=0.65, coat=0.25, emission_strength=0.16),
        "sclera": make_studio_mat("M_HumanSclera", "#FFFFFF", roughness=0.14, spec=0.55, coat=0.18),
        "pupil": make_studio_mat("M_HumanPupil", "#110E1A", roughness=0.24, spec=0.18, coat=0.0),
        "glint": make_studio_mat("M_HumanGlint", "#FFFFFF", roughness=0.04, spec=0.90, coat=0.20, emission_strength=0.55),
        "blush": make_studio_mat("M_FaceBlush", "#EE9E93", roughness=0.66, spec=0.12, coat=0.0),
        "under": make_studio_mat("M_HumanUnder", "#2A313D", roughness=0.74, spec=0.18, coat=0.0),
        "shirt_white": make_studio_mat("M_ShirtWhite", "#F4F6F9", roughness=0.74, spec=0.18, coat=0.0),
        "pants_navy": make_studio_mat("M_PantsNavy", "#273A5D", roughness=0.74, spec=0.18, coat=0.0),
        "pants_waist": make_studio_mat("M_PantsWaist", "#1B2944", roughness=0.74, spec=0.18, coat=0.0),
    }


# ---------------------------------------------------------------------------
# Face-Set Helpers
# ---------------------------------------------------------------------------
def get_face_set_array(mesh):
    """Return list of `.sculpt_face_set` integer IDs per polygon, repairing any unknown IDs."""
    fs_attr = mesh.attributes.get(".sculpt_face_set")
    if fs_attr is None:
        raise RuntimeError(f"Mesh '{mesh.name}' is missing '.sculpt_face_set' attribute!")
    vals = [d.value for d in fs_attr.data]

    unknown_idx = [i for i, v in enumerate(vals) if v not in FS_TO_REGION]
    if unknown_idx:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        for _ in range(8):
            still = []
            for fi in unknown_idx:
                f = bm.faces[fi]
                nbrs = [vals[nf.index] for e in f.edges for nf in e.link_faces if vals[nf.index] in FS_TO_REGION]
                if nbrs:
                    vals[fi] = max(set(nbrs), key=nbrs.count)
                else:
                    still.append(fi)
            unknown_idx = still
            if not unknown_idx:
                break
        bm.free()
        known = [(i, mesh.polygons[i].center) for i in range(len(vals)) if vals[i] in FS_TO_REGION]
        for fi in unknown_idx:
            c = mesh.polygons[fi].center
            best_i = min(known, key=lambda kv: (kv[1] - c).length_squared)[0]
            vals[fi] = vals[best_i]
        for i, v in enumerate(vals):
            fs_attr.data[i].value = v
    return vals


def build_vert_face_sets(mesh, fs_vals):
    """Map vertex index -> set of `.sculpt_face_set` IDs touching that vertex."""
    vfs = [set() for _ in range(len(mesh.vertices))]
    for pi, p in enumerate(mesh.polygons):
        fv = fs_vals[pi]
        for vi in p.vertices:
            vfs[vi].add(fv)
    return vfs


def boundary_centroid(mesh, vfs, set_a, set_b, side=None):
    """Return average position of vertices touching BOTH `set_a` and `set_b`."""
    pts = []
    for vi, s in enumerate(vfs):
        if (s & set_a) and (s & set_b):
            co = mesh.vertices[vi].co
            if side == "L" and co.x < 0.0:
                continue
            if side == "R" and co.x > 0.0:
                continue
            pts.append(co.copy())
    if not pts:
        return Vector((0.0, 0.0, 0.0))
    return sum(pts, Vector()) / len(pts)


def face_set_bbox(mesh, fs_vals, fids, side=None):
    pts = []
    for pi, p in enumerate(mesh.polygons):
        if fs_vals[pi] in fids:
            c = p.center
            if side == "L" and c.x < 0.0:
                continue
            if side == "R" and c.x > 0.0:
                continue
            for vi in p.vertices:
                pts.append(mesh.vertices[vi].co)
    if not pts:
        return Vector(), Vector(), Vector()
    vmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    vmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return vmin, vmax, 0.5 * (vmin + vmax)


# ---------------------------------------------------------------------------
# Stage 1: Import, Center, Scale, Ear Tuck, & UNSUBDIV
# ---------------------------------------------------------------------------
def import_and_prepare_artist_mesh(variant, col):
    """Append official CC0 artist body + eyeballs, center/scale, UNSUBDIV(2), tuck ears."""
    cfg = VARIANT_CONFIG[variant]
    src_body_name = cfg["source_obj"]
    src_el_name = f"{src_body_name}.eye.L"
    src_er_name = f"{src_body_name}.eye.R"

    with bpy.data.libraries.load(SOURCE_BLEND_PATH, link=False) as (data_from, data_to):
        data_to.objects = [src_body_name, src_el_name, src_er_name]

    body = bpy.data.objects[src_body_name]
    eye_l = bpy.data.objects[src_el_name]
    eye_r = bpy.data.objects[src_er_name]

    for obj in (body, eye_l, eye_r):
        link(obj, col)
        for m in list(obj.modifiers):
            obj.modifiers.remove(m)
        if obj.animation_data:
            obj.animation_data_clear()

    bpy.context.view_layer.update()

    mw_body = body.matrix_world.copy()
    mw_el = eye_l.matrix_world.copy()
    mw_er = eye_r.matrix_world.copy()
    eye_l.parent = None
    eye_r.parent = None
    body.matrix_world = mw_body
    eye_l.matrix_world = mw_el
    eye_r.matrix_world = mw_er

    verts_w = [mw_body @ v.co for v in body.data.vertices]
    cx = 0.5 * (min(v.x for v in verts_w) + max(v.x for v in verts_w))
    min_z = min(v.z for v in verts_w)
    max_z = max(v.z for v in verts_w)
    sc = cfg["target_height"] / (max_z - min_z)

    for obj in (body, eye_l, eye_r):
        mw = obj.matrix_world.copy()
        for v in obj.data.vertices:
            pw = mw @ v.co
            v.co = Vector(((pw.x - cx) * sc, pw.y * sc, (pw.z - min_z) * sc))
        obj.matrix_world.identity()
        obj.data.update()

    # Mobile optimization: UNSUBDIV(2) on body (12,502 -> 3,513 verts, 100% preserves .sculpt_face_set!)
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    dm = body.modifiers.new("Unsubdiv", type='DECIMATE')
    dm.decimate_type = 'UNSUBDIV'
    dm.iterations = 2
    bpy.ops.object.modifier_apply(modifier=dm.name)

    for p in body.data.polygons:
        p.use_smooth = True
    fs_vals = get_face_set_array(body.data)
    fs_attr = body.data.attributes[".sculpt_face_set"]
    waist_259_min_z = min(body.data.polygons[i].center.z for i, v in enumerate(fs_vals) if v == 259)
    for pi, p in enumerate(body.data.polygons):
        if fs_vals[pi] == 258 and p.center.z >= waist_259_min_z - 0.003:
            fs_vals[pi] = 259
            fs_attr.data[pi].value = 259
    vfs = build_vert_face_sets(body.data, fs_vals)

    cur_min_z = min(v.co.z for v in body.data.vertices)
    if abs(cur_min_z) > 1e-7:
        for obj in (body, eye_l, eye_r):
            for v in obj.data.vertices:
                v.co.z -= cur_min_z
            obj.data.update()

    # Subtle natural ear tuck (fs == 29) smoothly around ear root
    ear_tuck = cfg["ear_tuck"]
    for sx in (1.0, -1.0):
        root_pts = [
            body.data.vertices[vi].co.copy()
            for vi, s in enumerate(vfs)
            if (29 in s) and (len(s) > 1) and (body.data.vertices[vi].co.x * sx > 0.0)
        ]
        if not root_pts:
            continue
        for vi, s in enumerate(vfs):
            if (29 in s) and (len(s) == 1):
                v = body.data.vertices[vi]
                if v.co.x * sx <= 0.0:
                    continue
                nearest = min(root_pts, key=lambda rp: (rp - v.co).length_squared)
                d_root = (v.co - nearest).length
                w = smoothstep(0.0, 0.012, d_root)
                root_ax = abs(nearest.x)
                cur_ax = abs(v.co.x)
                if cur_ax > root_ax:
                    target_ax = root_ax + (cur_ax - root_ax) * ear_tuck
                    new_ax = cur_ax + w * (target_ax - cur_ax)
                    v.co.x = sx * new_ax
    body.data.update()

    eye_specs = {}
    for tag, eo in (("L", eye_l), ("R", eye_r)):
        ev = [v.co.copy() for v in eo.data.vertices]
        ec = Vector((
            0.5 * (min(v.x for v in ev) + max(v.x for v in ev)),
            0.5 * (min(v.y for v in ev) + max(v.y for v in ev)),
            0.5 * (min(v.z for v in ev) + max(v.z for v in ev)),
        ))
        er = 0.5 * (max(v.z for v in ev) - min(v.z for v in ev))
        eye_specs[tag] = {"center": ec, "radius": er, "front_y": min(v.y for v in ev)}

    for eo in (eye_l, eye_r):
        bpy.ops.object.select_all(action='DESELECT')
        eo.select_set(True)
        bpy.context.view_layer.objects.active = eo
        dm_e = eo.modifiers.new("UnsubdivEye", type='DECIMATE')
        dm_e.decimate_type = 'UNSUBDIV'
        dm_e.iterations = 3
        bpy.ops.object.modifier_apply(modifier=dm_e.name)

    body.name = cfg["master_name"]
    body.data.name = f"{cfg['master_name']}_Mesh"
    return body, {"L": eye_l, "R": eye_r}, eye_specs


# ---------------------------------------------------------------------------
# Stage 2: Measure Anatomical Joints, Zero-Distortion Pose Alignment & Sculpting
# ---------------------------------------------------------------------------
def measure_anatomical_joints(body):
    """Measure exact anatomical joint centers from `.sculpt_face_set` boundary loops."""
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)

    waist = boundary_centroid(me, vfs, {258}, {259})
    torso_neck = boundary_centroid(me, vfs, {259}, {6})
    neck_head = boundary_centroid(me, vfs, {6}, {44, 46})
    _, head_max, head_mid = face_set_bbox(me, fs_vals, {44, 29, 27, 28, 37, 45, 46, 47, 48, 49})

    joints = {
        "waist": waist,
        "torso_neck": torso_neck,
        "neck_head": neck_head,
        "crown_z": head_max.z,
        "head_mid": head_mid,
    }
    for side in ("L", "R"):
        sh_in = boundary_centroid(me, vfs, {259}, {260}, side=side)
        sh_out = boundary_centroid(me, vfs, {260}, {263}, side=side)
        shoulder = sh_in.lerp(sh_out, 0.58)
        elbow = boundary_centroid(me, vfs, {263}, {262}, side=side)
        wrist = boundary_centroid(me, vfs, {262}, {273}, side=side)
        h_min, h_max, h_mid = face_set_bbox(me, fs_vals, FACE_SET_REGIONS["region_hands"], side=side)
        hand_tip = Vector((h_mid.x, h_mid.y, h_min.z + 0.015))

        hip = boundary_centroid(me, vfs, {258}, {256}, side=side)
        knee = boundary_centroid(me, vfs, {256}, {257}, side=side)
        ankle = boundary_centroid(me, vfs, {257}, {288}, side=side)
        f_min, f_max, f_mid = face_set_bbox(me, fs_vals, FACE_SET_REGIONS["region_feet"], side=side)
        toe = Vector((ankle.x, f_min.y + 0.015, 0.015))

        joints[f"shoulder_{side}"] = shoulder
        joints[f"elbow_{side}"] = elbow
        joints[f"wrist_{side}"] = wrist
        joints[f"hand_tip_{side}"] = hand_tip
        joints[f"hip_{side}"] = hip
        joints[f"knee_{side}"] = knee
        joints[f"ankle_{side}"] = ankle
        joints[f"toe_{side}"] = toe

    hip_ctr = 0.5 * (joints["hip_L"] + joints["hip_R"])
    joints["hips"] = Vector((0.0, hip_ctr.y, hip_ctr.z))
    joints["chest"] = waist.lerp(torso_neck, 0.45)
    return joints


def _create_anatomical_rig(name, joints, col):
    """Build a temporary 22-bone armature matching the mesh's exact anatomical joints."""
    arm_d = bpy.data.armatures.new(f"{name}_Data")
    arm = bpy.data.objects.new(name, arm_d)
    link(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')

    j = joints
    specs = [
        ("Hips",       j["hips"],             j["waist"],          None,         (0, -1, 0)),
        ("Spine",      j["waist"],            j["chest"],          "Hips",       (0, -1, 0)),
        ("Chest",      j["chest"],            j["torso_neck"],     "Spine",      (0, -1, 0)),
        ("Neck",       j["torso_neck"],       j["neck_head"],      "Chest",      (0, -1, 0)),
        ("Head",       j["neck_head"],        Vector((0, j["neck_head"].y, j["crown_z"])), "Neck", (0, -1, 0)),
        ("Ear.L",      (0.085, 0.0, 0.955),   (0.115, 0.0, 1.045), "Head",       (0, -1, 0)),
        ("Ear.R",      (-0.085, 0.0, 0.955),  (-0.115, 0.0, 1.045),"Head",       (0, -1, 0)),
        ("Tail_01",    (0.0, 0.082, 0.445),   (0.0, 0.165, 0.455), "Hips",       (0, 0, -1)),
        ("Tail_02",    (0.0, 0.165, 0.455),   (0.0, 0.245, 0.515), "Tail_01",    (0, 0, -1)),
        ("Tail_03",    (0.0, 0.245, 0.515),   (0.0, 0.275, 0.605), "Tail_02",    (0, 0, -1)),
        ("UpperArm.L", j["shoulder_L"],       j["elbow_L"],        "Chest",      (0, 1, 0)),
        ("LowerArm.L", j["elbow_L"],          j["wrist_L"],        "UpperArm.L", (0, 1, 0)),
        ("Hand.L",     j["wrist_L"],          j["hand_tip_L"],     "LowerArm.L", (0, 1, 0)),
        ("UpperArm.R", j["shoulder_R"],       j["elbow_R"],        "Chest",      (0, 1, 0)),
        ("LowerArm.R", j["elbow_R"],          j["wrist_R"],        "UpperArm.R", (0, 1, 0)),
        ("Hand.R",     j["wrist_R"],          j["hand_tip_R"],     "LowerArm.R", (0, 1, 0)),
        ("Thigh.L",    j["hip_L"],            j["knee_L"],         "Hips",       (0, 1, 0)),
        ("Shin.L",     j["knee_L"],           j["ankle_L"],        "Thigh.L",    (0, 1, 0)),
        ("Foot.L",     j["ankle_L"],          j["toe_L"],          "Shin.L",     (0, 1, 0)),
        ("Thigh.R",    j["hip_R"],            j["knee_R"],         "Hips",       (0, 1, 0)),
        ("Shin.R",     j["knee_R"],           j["ankle_R"],        "Thigh.R",    (0, 1, 0)),
        ("Foot.R",     j["ankle_R"],          j["toe_R"],          "Shin.R",     (0, 1, 0)),
    ]
    for bname, head, tail, parent, roll in specs:
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
        b.align_roll(Vector(roll))
        if bname in NON_DEFORM_BONES:
            b.use_deform = False

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def pose_align_to_shared_bones(body, eyes, eye_specs, variant, col):
    """Zero-distortion rest-pose alignment of BOTH teen bases to canonical SHARED_BONES."""
    joints = measure_anatomical_joints(body)
    temp_arm = _create_anatomical_rig(f"_TempFit_{variant}", joints, col)

    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    temp_arm.select_set(True)
    bpy.context.view_layer.objects.active = temp_arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    for side in ("L", "R"):
        temp_arm.pose.bones[f"Thigh.{side}"].scale = Vector((1.0, 0.945, 1.0))
        temp_arm.pose.bones[f"Shin.{side}"].scale = Vector((1.0, 0.960, 1.0))
        temp_arm.data.bones[f"Foot.{side}"].inherit_scale = 'NONE'
    temp_arm.pose.bones["Spine"].scale = Vector((1.0, 1.132, 1.0))
    temp_arm.pose.bones["Chest"].scale = Vector((1.0, 1.112, 1.0))
    temp_arm.data.bones["Neck"].inherit_scale = 'NONE'
    temp_arm.data.bones["UpperArm.L"].inherit_scale = 'NONE'
    temp_arm.data.bones["UpperArm.R"].inherit_scale = 'NONE'

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ua = temp_arm.pose.bones[f"UpperArm.{side}"]
        la = temp_arm.pose.bones[f"LowerArm.{side}"]
        hd = temp_arm.pose.bones[f"Hand.{side}"]
        la.bone.inherit_scale = 'NONE'
        hd.bone.inherit_scale = 'NONE'
        m_inv = ua.bone.matrix_local.to_3x3().inverted()
        ua.location = m_inv @ Vector((sx * 0.011, 0.001, -0.011))
        ua.rotation_euler = Euler((math.radians(3.0), 0.0, math.radians(-sx * 8.0)), 'XYZ')
        ua.scale = Vector((1.0, 1.09, 1.0))
        la.rotation_euler = Euler((math.radians(-6.5), 0.0, math.radians(sx * 22.0)), 'XYZ')
        la.scale = Vector((1.0, 1.04, 1.0))

    bpy.context.view_layer.update()

    head_mat = temp_arm.pose.bones["Head"].matrix @ temp_arm.data.bones["Head"].matrix_local.inverted()

    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    arm_mod = next((m for m in body.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod is not None:
        bpy.ops.object.modifier_apply(modifier=arm_mod.name)

    body.parent = None
    body.matrix_world.identity()
    body.vertex_groups.clear()

    for tag in ("L", "R"):
        eo = eyes[tag]
        for v in eo.data.vertices:
            v.co = head_mat @ v.co
        eo.data.update()
        eye_specs[tag]["center"] = head_mat @ eye_specs[tag]["center"]
        eye_specs[tag]["front_y"] = float(eye_specs[tag]["center"].y - eye_specs[tag]["radius"])

    arm_data = temp_arm.data
    bpy.data.objects.remove(temp_arm, do_unlink=True)
    bpy.data.armatures.remove(arm_data, do_unlink=True)

    min_z = min(v.co.z for v in body.data.vertices)
    if abs(min_z) > 1e-7:
        for obj in (body, eyes["L"], eyes["R"]):
            for v in obj.data.vertices:
                v.co.z -= min_z
            obj.data.update()
        for tag in ("L", "R"):
            eye_specs[tag]["center"].z -= min_z

    return measure_anatomical_joints(body)


def sculpt_youthful_teen_anatomy(body, variant):
    """Surgical anatomical sculpting transforming `GEO-body_female_stylized` into BOTH:
      - Teen Boy (`classic`): sleek K-pop/VRoid athletic teen chest, broader shoulders (+10.5% X),
        straight athletic waist (+12.5% X), slimmer outer hips/upper thighs (-10.5% X), subtle
        crisp youthful male jaw (+4%), warm friendly upturned smile, dainty nose.
      - Teen Girl (`soft`): graceful youthful high-school silhouette (~22% softer chest for clean
        shirt draping), soft cute oval jaw, dainty nose, warm friendly upturned smile.
    Preserves shared landmarks (`head_center`, `eye_z`, `brow_z`, `ear_z`, `crown_z`, `elbow_L`, `wrist_L`)
    strictly within <= 3mm between Classic and Soft!
    """
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)
    joints = measure_anatomical_joints(body)
    is_boy = (variant == "classic")

    waist_z = joints["waist"].z
    torso_neck_z = joints["torso_neck"].z
    torso_h = max(0.08, torso_neck_z - waist_z)
    hip_z = joints["hips"].z

    seam_pts = [
        v.co for vi, v in enumerate(me.vertices)
        if ((44 in vfs[vi] and 47 in vfs[vi]) or (46 in vfs[vi] and 48 in vfs[vi])) and v.co.y < -0.065
    ]
    mouth_z = sum(p.z for p in seam_pts) / len(seam_pts) if seam_pts else 0.814
    mouth_hw = max(abs(p.x) for p in seam_pts) if seam_pts else 0.018
    corner_pts = [p for p in seam_pts if abs(p.x) >= mouth_hw * 0.85]
    mouth_cy = sum(p.y for p in corner_pts) / len(corner_pts) if corner_pts else -0.074
    jaw_min, _, _ = face_set_bbox(me, fs_vals, {46})
    chin_z = jaw_min.z
    nose_min, nose_max, _ = face_set_bbox(me, fs_vals, {45})

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    nbrs = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    bm.free()

    upper_chest_ys = [
        v.co.y for vi, v in enumerate(me.vertices)
        if 259 in vfs[vi] and abs(v.co.x) < 0.025 and v.co.y < -0.020
        and (waist_z + 0.72 * torso_h <= v.co.z <= waist_z + 0.88 * torso_h)
    ]
    lower_rib_ys = [
        v.co.y for vi, v in enumerate(me.vertices)
        if 259 in vfs[vi] and abs(v.co.x) < 0.025 and v.co.y < -0.020
        and (waist_z + 0.05 * torso_h <= v.co.z <= waist_z + 0.24 * torso_h)
    ]
    y_upper_ref = (sum(upper_chest_ys) / len(upper_chest_ys)) if upper_chest_ys else -0.045
    y_lower_ref = (sum(lower_rib_ys) / len(lower_rib_ys)) if lower_rib_ys else -0.064

    for vi, v in enumerate(me.vertices):
        co = v.co
        s = vfs[vi]

        # A. BOTH BOY & GIRL: Warm Friendly Youthful Upturned Smile + Dainty Lips & Nose
        if (s & {44, 46, 47, 48}) and co.y < -0.045:
            ax = abs(co.x)
            dx_c = (ax - mouth_hw * 1.02) / 0.0085
            dy_c = (co.y - mouth_cy) / 0.016
            dz_c = (co.z - mouth_z) / 0.0095
            g_corner = math.exp(-(dx_c * dx_c + dy_c * dy_c + dz_c * dz_c))
            w_side = smoothstep(0.0055, 0.0145, ax)
            w_smile = g_corner * w_side
            co.z += 0.0022 * w_smile
            co.y += 0.0010 * w_smile

            if (46 in s or 48 in s) and (44 not in s) and (47 not in s):
                w_ll = math.exp(-((ax / 0.014) ** 2)) * math.exp(-(((co.z - (mouth_z - 0.0045)) / 0.0055) ** 2))
                w_ll *= smoothstep(-0.070, -0.080, co.y)
                co.y += 0.0013 * w_ll
                co.z += 0.0005 * w_ll

        if 45 in s and co.y < -0.072:
            w_tip = smoothstep(nose_min.z - 0.002, nose_min.z + 0.010, co.z) * (1.0 - smoothstep(nose_min.z + 0.012, nose_max.z, co.z))
            co.x *= (1.0 - 0.045 * w_tip)
            co.z += 0.00045 * w_tip

        # B. CHEST SCULPT (fs == 259)
        if (259 in s) and co.y < -0.022:
            z_rel = (co.z - waist_z) / torso_h
            if 0.12 <= z_rel <= 0.90:
                t_z = max(0.0, min(1.0, (z_rel - 0.18) / 0.68))
                y_center_plane = y_lower_ref * (1.0 - t_z) + y_upper_ref * t_z
                pec_arch = -0.0024 * math.sin(t_z * math.pi) if is_boy else -0.0015 * math.sin(t_z * math.pi)
                y_target = y_center_plane + pec_arch + 0.0185 * ((co.x / 0.056) ** 2)
                if co.y < y_target:
                    w_z = smoothstep(0.14, 0.30, z_rel) * (1.0 - smoothstep(0.72, 0.88, z_rel))
                    w_y = smoothstep(-0.026, -0.048, co.y)
                    strength = 0.94 if is_boy else 0.22
                    co.y += (y_target - co.y) * strength * w_z * w_y

        # C. BOY-SPECIFIC ATHLETIC TEEN PROPORTIONS (Sleek K-Pop / VRoid High-School Boy!)
        if is_boy:
            ax = abs(co.x)

            # 1. Broaden shoulders & upper chest (+10.5% X), fading cleanly to 0 before elbow_L!
            if s & {259, 260, 263}:
                w_sh_z = smoothstep(waist_z + 0.30 * torso_h, torso_neck_z - 0.018, co.z)
                w_sh_x = 1.0 - smoothstep(0.100, 0.144, ax)
                co.x *= (1.0 + 0.105 * w_sh_z * w_sh_x)

            # 2. Straighten waist cleanly (+12.5% X right across feminine hourglass pinch)
            if s & {258, 259}:
                w_waist = math.exp(-(((co.z - (waist_z + 0.014)) / 0.052) ** 2))
                co.x *= (1.0 + 0.125 * w_waist)

            # 3. Slim outer hip & upper-thigh curve (-10.5% X on 258/256) + flatten glute flare
            if s & {258, 256}:
                w_hip_z = math.exp(-(((co.z - (hip_z + 0.002)) / 0.078) ** 2))
                w_hip_x = smoothstep(0.018, 0.052, ax)
                co.x *= (1.0 - 0.105 * w_hip_z * w_hip_x)
                if co.y > 0.012:
                    w_back = smoothstep(0.012, 0.034, co.y) * w_hip_z
                    co.y -= 0.0052 * w_back

            # 4. Subtle youthful male jaw crispness (+4.0% lower jaw width + crisp 0.85mm chin angle)
            if (46 in s) and (6 not in s) and co.z < mouth_z - 0.001:
                w_jaw_z = smoothstep(mouth_z - 0.001, chin_z + 0.005, co.z)
                w_jaw_lat = smoothstep(0.012, 0.030, ax) * (1.0 - smoothstep(0.044, 0.055, ax))
                co.x *= (1.0 + 0.040 * w_jaw_z * w_jaw_lat)
                w_chin = math.exp(-((ax / 0.017) ** 2)) * smoothstep(chin_z + 0.015, chin_z + 0.001, co.z)
                co.z -= 0.00085 * w_chin
                co.y -= 0.00055 * w_chin

    chest_front_vs = [
        vi for vi, v in enumerate(me.vertices)
        if vfs[vi] == {259} and v.co.y < -0.030
        and (waist_z + 0.16 * torso_h <= v.co.z <= waist_z + 0.84 * torso_h)
    ]
    smooth_passes = 3 if is_boy else 1
    smooth_fac = 0.42 if is_boy else 0.22
    for _ in range(smooth_passes):
        new_ys = {}
        for vi in chest_front_vs:
            ns = [ni for ni in nbrs[vi] if 259 in vfs[ni]]
            if ns:
                avg_y = sum(me.vertices[ni].co.y for ni in ns) / len(ns)
                new_ys[vi] = me.vertices[vi].co.y * (1.0 - smooth_fac) + avg_y * smooth_fac
        for vi, ny in new_ys.items():
            me.vertices[vi].co.y = ny

    me.update()
    return measure_anatomical_joints(body)


# ---------------------------------------------------------------------------
# THE #1 VRoid / Genshin / Zepeto Secret: Smooth Ellipsoidal Proxy Face Normals
# ---------------------------------------------------------------------------
def compute_head_ellipsoid_params(body, landmarks=None):
    """Return canonical smooth egg/ellipsoid proxy center & semi-axes inside the head."""
    me = body.data
    fs_vals = get_face_set_array(me)
    _, c_max, c_mid = face_set_bbox(me, fs_vals, {44})
    jaw_min, _, _ = face_set_bbox(me, fs_vals, {46})
    hc = Vector((0.0, c_mid.y, 0.5 * (jaw_min.z + c_max.z)))
    e_ctr = Vector((0.0, hc.y - 0.006, hc.z - 0.004))
    e_rad = Vector((0.058, 0.072, 0.080))
    return e_ctr, e_rad, jaw_min.z


def eval_ellipsoid_normal(pt, e_ctr, e_rad):
    d = pt - e_ctr
    n = Vector((d.x / (e_rad.x ** 2), d.y / (e_rad.y ** 2), d.z / (e_rad.z ** 2)))
    return n.normalized() if n.length > 1e-6 else Vector((0.0, -1.0, 0.0))


def apply_ellipsoidal_face_normals(body, blend_strength=0.82):
    """Blend front-face vertex custom normals ~80% toward smooth outward egg/ellipsoid proxy normals!"""
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)
    e_ctr, e_rad, chin_z = compute_head_ellipsoid_params(body)

    for p in me.polygons:
        p.use_smooth = True
    me.update()

    vert_normals = []
    for vi, v in enumerate(me.vertices):
        n_orig = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0))
        s = vfs[vi]
        co = v.co
        if (s & FRONT_FACE_PROXY_FS) and (29 not in s) and (49 not in s) and (6 not in s) and (co.y < 0.015):
            w_front = smoothstep(0.015, -0.022, co.y)
            w_under = 1.0 if co.y < -0.052 else smoothstep(chin_z - 0.004, chin_z + 0.018, co.z)
            base_w = (blend_strength - 0.06) if (45 in s) else blend_strength
            w = base_w * w_front * w_under
            n_proxy = eval_ellipsoid_normal(co, e_ctr, e_rad)
            n_blend = n_orig.lerp(n_proxy, w)
            n_final = n_blend.normalized() if n_blend.length > 1e-6 else n_proxy
            vert_normals.append(tuple(n_final))
        else:
            vert_normals.append(tuple(n_orig))

    me.normals_split_custom_set_from_vertices(vert_normals)
    me.update()


# ---------------------------------------------------------------------------
# Stage 2B: Rigging & Weight Hygiene (Exact 22-Bone SHARED_BONES, 0.00000000 IBM diff)
# ---------------------------------------------------------------------------
def _clean_anatomical_weights(body, arm, joints, variant):
    """Refine Bone Heat weights using `.sculpt_face_set` anatomy for AAA zero-spike deformation."""
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)
    head_fs = FACE_SET_REGIONS["region_head"]
    hands_fs = FACE_SET_REGIONS["region_hands"]
    feet_fs = FACE_SET_REGIONS["region_feet"]

    vg_names = [vg.name for vg in body.vertex_groups]
    raw_weights = []
    for v in me.vertices:
        d = {}
        for g in v.groups:
            bn = vg_names[g.group]
            if bn not in NON_DEFORM_BONES and g.weight > 1e-4:
                d[bn] = g.weight
        raw_weights.append(d)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    nbrs = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    bm.free()

    bone_knee_z = 0.235
    bone_ankle_z = 0.055
    elbow_L = joints["elbow_L"]
    wrist_L = joints["wrist_L"]
    shoulder_L = joints["shoulder_L"]
    neck_head_z = joints["neck_head"].z
    torso_neck_z = joints["torso_neck"].z

    cleaned = []
    for vi, v in enumerate(me.vertices):
        co = v.co
        s = vfs[vi]
        side = "L" if co.x >= 0.0 else "R"
        opp = "R" if side == "L" else "L"
        wd = dict(raw_weights[vi])

        for k in list(wd.keys()):
            if k.endswith(f".{opp}"):
                del wd[k]

        if (s & head_fs) and (6 not in s):
            wd = {"Head": 1.0}
        elif (6 in s) and (s & head_fs):
            t = smoothstep(neck_head_z - 0.018, neck_head_z + 0.012, co.z)
            wd = {"Head": max(0.65, t), "Neck": min(0.35, 1.0 - t)}
        elif s == {6} or ((6 in s) and (259 in s)):
            wd = {k: val for k, val in wd.items() if k in ("Head", "Neck", "Chest")}
            if not wd:
                t_up = smoothstep(torso_neck_z, neck_head_z, co.z)
                wd = {"Neck": 0.65 * t_up + 0.25, "Chest": 1.0 - (0.65 * t_up + 0.25)}
        elif (s & hands_fs) and (262 not in s):
            wd = {f"Hand.{side}": 1.0}
        elif (s & hands_fs) and (262 in s):
            wd = {f"Hand.{side}": 0.68, f"LowerArm.{side}": 0.32}
        elif (s & feet_fs) and (257 not in s):
            if 288 in s and co.z > bone_ankle_z - 0.012:
                w_sh = smoothstep(bone_ankle_z - 0.012, bone_ankle_z + 0.014, co.z) * 0.45
                wd = {f"Foot.{side}": 1.0 - w_sh, f"Shin.{side}": w_sh}
            else:
                wd = {f"Foot.{side}": 1.0}
        elif (288 in s) and (257 in s):
            wd = {f"Foot.{side}": 0.45, f"Shin.{side}": 0.55}
        elif (259 in s) and (260 not in s) and (263 not in s):
            wd = {k: val for k, val in wd.items() if k in ("Hips", "Spine", "Chest", "Neck")}
            if not wd:
                wd = {"Chest": 1.0}
        elif (259 in s) and (260 in s):
            w_ua = smoothstep(0.076, 0.128, abs(co.x)) * 0.55
            wd = {"Chest": 1.0 - w_ua, f"UpperArm.{side}": w_ua}
        elif (260 in s) or (263 in s):
            allowed = {"Chest", f"UpperArm.{side}", f"LowerArm.{side}"}
            wd = {k: val for k, val in wd.items() if k in allowed}
            sh_x_in = 0.072 if variant == "soft" else 0.080
            sh_x_out = 0.122 if variant == "soft" else 0.132
            if 260 in s and abs(co.x) < sh_x_out:
                w_ua = smoothstep(sh_x_in, sh_x_out, abs(co.x))
                wd = {"Chest": 1.0 - w_ua, f"UpperArm.{side}": w_ua}
            else:
                if 263 in s and 260 not in s and "Chest" in wd:
                    del wd["Chest"]
                el_ref = Vector((abs(elbow_L.x), elbow_L.y, elbow_L.z))
                sh_ref = Vector((abs(shoulder_L.x), shoulder_L.y, shoulder_L.z))
                p_abs = Vector((abs(co.x), co.y, co.z))
                u_dir = (el_ref - sh_ref).normalized()
                d_el = (p_abs - el_ref).dot(u_dir)
                if d_el > -0.025:
                    w_lo = smoothstep(-0.025, 0.022, d_el)
                    wd = {f"UpperArm.{side}": 1.0 - w_lo, f"LowerArm.{side}": w_lo}
                elif not wd:
                    wd = {f"UpperArm.{side}": 1.0}
        elif 262 in s:
            el_ref = Vector((abs(elbow_L.x), elbow_L.y, elbow_L.z))
            wr_ref = Vector((abs(wrist_L.x), wrist_L.y, wrist_L.z))
            p_abs = Vector((abs(co.x), co.y, co.z))
            l_dir = (wr_ref - el_ref).normalized()
            d_el = (p_abs - el_ref).dot(l_dir)
            d_wr = (p_abs - wr_ref).dot(l_dir)
            if d_el < 0.022:
                w_lo = smoothstep(-0.025, 0.022, d_el)
                wd = {f"UpperArm.{side}": 1.0 - w_lo, f"LowerArm.{side}": w_lo}
            elif d_wr > -0.018:
                w_hd = smoothstep(-0.018, 0.014, d_wr)
                wd = {f"LowerArm.{side}": 1.0 - w_hd, f"Hand.{side}": w_hd}
            else:
                wd = {f"LowerArm.{side}": 1.0}
        elif (258 in s) and (256 not in s):
            allowed = {"Hips", "Spine", f"Thigh.{side}"}
            wd = {k: val for k, val in wd.items() if k in allowed}
            if abs(co.x) < 0.018 or co.z > joints["hips"].z + 0.045:
                wd.pop(f"Thigh.{side}", None)
            else:
                if f"Thigh.{side}" in wd:
                    wd[f"Thigh.{side}"] = min(wd[f"Thigh.{side}"], 0.35)
            if not wd:
                wd = {"Hips": 1.0}
        elif (258 in s) and (256 in s):
            w_th = 0.55 if abs(co.x) > 0.015 else 0.25
            wd = {f"Thigh.{side}": w_th, "Hips": 1.0 - w_th}
        elif (256 in s) or (257 in s):
            anat_knee_z = joints["knee_L"].z
            knee_ctr_z = 0.72 * bone_knee_z + 0.28 * anat_knee_z
            if co.z > knee_ctr_z + 0.045:
                w_hip = smoothstep(joints["hips"].z - 0.045, joints["hips"].z + 0.025, co.z) * 0.45
                if abs(co.x) < 0.018 and co.z > joints["hips"].z - 0.030:
                    w_hip = max(w_hip, 0.55)
                wd = {f"Thigh.{side}": 1.0 - w_hip, "Hips": w_hip}
            elif co.z < bone_ankle_z + 0.024:
                w_sh = smoothstep(bone_ankle_z - 0.012, bone_ankle_z + 0.024, co.z)
                wd = {f"Shin.{side}": w_sh, f"Foot.{side}": 1.0 - w_sh}
            else:
                w_th = smoothstep(knee_ctr_z - 0.042, knee_ctr_z + 0.042, co.z)
                wd = {f"Thigh.{side}": w_th, f"Shin.{side}": 1.0 - w_th}

        tot = sum(wd.values())
        if tot <= 1e-6:
            wd = {"Hips": 1.0}
        else:
            wd = {k: val / tot for k, val in wd.items() if val > 1e-4}
        cleaned.append(wd)

    for _ in range(2):
        nxt = []
        for vi, wd in enumerate(cleaned):
            s = vfs[vi]
            if ((s & head_fs) and (6 not in s)) or ((s & hands_fs) and (262 not in s)) or ((s & feet_fs) and (257 not in s) and (288 not in s)):
                nxt.append(wd)
                continue
            acc = {}
            for k, val in wd.items():
                acc[k] = acc.get(k, 0.0) + val * 0.65
            ns = nbrs[vi]
            if ns:
                inv_n = 0.35 / len(ns)
                side = "L" if me.vertices[vi].co.x >= 0.0 else "R"
                opp = "R" if side == "L" else "L"
                for ni in ns:
                    for k, val in cleaned[ni].items():
                        if k.endswith(f".{opp}"):
                            continue
                        acc[k] = acc.get(k, 0.0) + val * inv_n
            top4 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(val for _, val in top4)
            nxt.append({k: val / tot for k, val in top4 if val / tot > 1e-4})
        cleaned = nxt

    body.vertex_groups.clear()
    vg_map = {}
    for bname, _, _, _, _ in SHARED_BONES:
        vg_map[bname] = body.vertex_groups.new(name=bname)
    for vi, wd in enumerate(cleaned):
        for bn, w in wd.items():
            vg_map[bn].add([vi], w, 'REPLACE')


def rig_uncut_body_to_shared_bones(body, arm, joints, variant, col):
    """Bind uncut whole-body mesh to canonical 22-bone SHARED_BONES using Bone Heat + hygiene."""
    fit_arm = _create_anatomical_rig(f"_HeatFit_{variant}", joints, col)
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    fit_arm.select_set(True)
    bpy.context.view_layer.objects.active = fit_arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    for m in list(body.modifiers):
        if m.type == 'ARMATURE':
            body.modifiers.remove(m)
    body.parent = None
    body.matrix_world.identity()
    fit_data = fit_arm.data
    bpy.data.objects.remove(fit_arm, do_unlink=True)
    bpy.data.armatures.remove(fit_data, do_unlink=True)

    _clean_anatomical_weights(body, arm, joints, variant)

    for b in arm.data.bones:
        b.use_deform = True
    body.parent = arm
    mod = body.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm


# ---------------------------------------------------------------------------
# Stage 3: Live-Tintable Studio Materials (Lips + Razor-Clean Modest Athletic Tank & Shorts)
# ---------------------------------------------------------------------------
def assign_body_materials(body, mats, soft=False):
    """Assign M_HumanSkin, sculpted M_HumanLip / M_HumanMouthLine, and razor-clean symmetric
    athletic compression tank & shorts (M_HumanUnder) with ZERO jagged triangles or shoulder horns!"""
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)

    me.materials.clear()
    mat_list = [mats["skin"], mats["lip"], mats["mouth_line"], mats["under"]]
    for m in mat_list:
        me.materials.append(m)
    IDX_SKIN, IDX_LIP, IDX_MOUTH_LINE, IDX_UNDER = 0, 1, 2, 3

    waist_z = boundary_centroid(me, vfs, {258}, {259}).z
    torso_neck_z = boundary_centroid(me, vfs, {259}, {6}).z
    torso_h = max(0.08, torso_neck_z - waist_z)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    ring0 = {i for i, v in enumerate(fs_vals) if v in (47, 48)}
    mouth_interior = {i for i, v in enumerate(fs_vals) if v == 49}

    ring1 = set()
    for fi in ring0:
        for e in bm.faces[fi].edges:
            for nf in e.link_faces:
                if nf.index not in ring0 and fs_vals[nf.index] in (44, 46):
                    ring1.add(nf.index)

    ring2 = set()
    for fi in ring1:
        for e in bm.faces[fi].edges:
            for nf in e.link_faces:
                if nf.index not in ring0 and nf.index not in ring1 and fs_vals[nf.index] in (44, 46):
                    ring2.add(nf.index)

    # RAZOR-CLEAN athletic singlet/tank top on Torso259:
    # Select cleanly up to exact upper-chest/armpit horizontal quad row (`z <= waist_z + 0.695 * torso_h`),
    # strictly mirrored left-to-right so the top hem runs straight across from armpit to armpit!
    torso_faces = [f.index for f in bm.faces if fs_vals[f.index] == 259]
    z_top_cut = waist_z + 0.695 * torso_h
    tank_raw = {fi for fi in torso_faces if me.polygons[fi].center.z <= z_top_cut}
    # Close any internal 1-face notch where >=3 edges touch tank_raw, and prune any dangling spike (<=1 edge)
    for _ in range(2):
        add_f = {
            fi for fi in torso_faces if fi not in tank_raw
            and sum(1 for e in bm.faces[fi].edges for nf in e.link_faces if nf.index in tank_raw) >= 3
        }
        tank_raw |= add_f
        rem_f = {
            fi for fi in tank_raw
            if sum(1 for e in bm.faces[fi].edges for nf in e.link_faces if nf.index in tank_raw) <= 1
        }
        tank_raw -= rem_f
    # Exact left-right mirror symmetry (keep only mirrored pairs so top rim is 100% razor-straight!)
    torso_tank = set()
    for fi in tank_raw:
        c = me.polygons[fi].center
        if abs(c.x) < 0.004:
            torso_tank.add(fi)
        else:
            mir = Vector((-c.x, c.y, c.z))
            best = min(torso_faces, key=lambda idx: (me.polygons[idx].center - mir).length_squared)
            if best in tank_raw:
                torso_tank.add(fi)
                torso_tank.add(best)

    # Clean athletic shorts: ALL of pelvis (258) + top 2 pure-quad rings of thighs (256) (`tris = 0`)
    shorts_thigh = set()
    cur_th = {
        f.index for f in bm.faces
        if fs_vals[f.index] == 256
        and any(fs_vals[nf.index] == 258 for e in f.edges for nf in e.link_faces)
    }
    for _ in range(2):
        shorts_thigh |= cur_th
        nxt_th = {
            nf.index for fi in cur_th for e in bm.faces[fi].edges for nf in e.link_faces
            if fs_vals[nf.index] == 256 and nf.index not in shorts_thigh
        }
        cur_th = nxt_th

    bm.free()

    r1_zs = [me.polygons[i].center.z for i in ring1]
    mouth_z = 0.5 * (min(r1_zs) + max(r1_zs)) if r1_zs else 0.814
    r1_max_x = max(abs(me.polygons[i].center.x) for i in ring1) if ring1 else 0.018

    for pi, p in enumerate(me.polygons):
        p.use_smooth = True
        fv = fs_vals[pi]
        c = p.center
        n = p.normal

        if pi in mouth_interior or pi in ring0:
            p.material_index = IDX_MOUTH_LINE
        elif pi in ring1:
            p.material_index = IDX_LIP
        elif pi in ring2:
            # Continuous smooth youthful lip contour on BOTH Boy & Girl (zero split center quad!)
            is_upper_v = (fv == 44) and (n.z < -0.06) and (abs(c.x) < r1_max_x * (0.76 if soft else 0.70))
            is_lower_v = (fv == 46) and (n.z > -0.06) and (c.z > mouth_z - 0.0080) and (abs(c.x) < r1_max_x * (0.78 if soft else 0.72))
            p.material_index = IDX_LIP if (is_upper_v or is_lower_v) else IDX_SKIN
        elif fv == 259:
            p.material_index = IDX_UNDER if pi in torso_tank else IDX_SKIN
        elif fv == 258:
            p.material_index = IDX_UNDER
        elif fv == 256:
            p.material_index = IDX_UNDER if pi in shorts_thigh else IDX_SKIN
        else:
            p.material_index = IDX_SKIN


# ---------------------------------------------------------------------------
# Stage 3B: Jewel-Like Luminous Multi-Layer Anime Eyes, Twin Catchlights,
#           Silky Winged Eyeliner/Lashes, Arched Brows & Soft Cheek Blush
# ---------------------------------------------------------------------------
def _lock_smooth_normals(obj):
    """Explicitly store smooth vertex normals as custom split normals so `join()` preserves them."""
    me = obj.data
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    me.normals_split_custom_set_from_vertices([
        tuple(v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0)))
        for v in me.vertices
    ])
    me.update()


def _build_luminous_anime_eyeball(name, center, radius, mats, col, soft=False):
    """Jewel-like multi-layered VRoid / Zepeto anime eyeball:
      - Bright pure white M_HumanSclera
      - Enlarged rich vibrant M_HumanEye iris (~1.12x angular radius, live-tintable!)
      - Sparkling lower iris glow crescent M_HumanEyeLight
      - Crisp dark M_HumanPupil center + upper iris depth shadow + full crisp outer limbal ring!
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    segs = 16
    pupil_deg = 12.0 if soft else 11.2
    depth_deg = 18.2 if soft else 17.4
    glow_out_deg = 26.8 if soft else 25.4
    iris_deg = 31.0 if soft else 29.5
    ring_angles_deg = [pupil_deg, depth_deg, glow_out_deg, iris_deg, 58.0, 118.0]

    pitch = math.radians(1.6 if soft else 1.2)
    gaze_fwd = Vector((0.0, -math.cos(pitch), math.sin(pitch))).normalized()
    gaze_right = Vector((1.0, 0.0, 0.0))
    gaze_up = gaze_fwd.cross(gaze_right).normalized()

    front_pole = bm.verts.new(center + gaze_fwd * radius)
    back_pole = bm.verts.new(center - gaze_fwd * radius)

    rings = []
    for deg in ring_angles_deg:
        rad = math.radians(deg)
        s_a, c_a = math.sin(rad), math.cos(rad)
        ring = []
        for i in range(segs):
            phi = (i / segs) * 2.0 * math.pi
            d = (gaze_fwd * c_a + gaze_right * (s_a * math.cos(phi)) + gaze_up * (s_a * math.sin(phi))).normalized()
            ring.append(bm.verts.new(center + d * radius))
        rings.append(ring)

    for i in range(segs):
        inext = (i + 1) % segs
        bm.faces.new((front_pole, rings[0][i], rings[0][inext]))

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for i in range(segs):
            inext = (i + 1) % segs
            bm.faces.new((ra[i], rb[i], rb[inext], ra[inext]))

    last_r = rings[-1]
    for i in range(segs):
        inext = (i + 1) % segs
        bm.faces.new((last_r[i], back_pole, last_r[inext]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.clear()
    mesh.materials.append(mats["sclera"])     # 0
    mesh.materials.append(mats["eye"])        # 1
    mesh.materials.append(mats["eye_light"])  # 2
    mesh.materials.append(mats["pupil"])      # 3

    for p in mesh.polygons:
        p.use_smooth = True
        d = (p.center - center).normalized()
        ang = math.degrees(math.acos(max(-1.0, min(1.0, d.dot(gaze_fwd)))))
        up_proj = d.dot(gaze_up)
        right_proj = d.dot(gaze_right)
        sin_phi = up_proj / max(math.hypot(up_proj, right_proj), 1e-6)

        if ang < pupil_deg:
            p.material_index = 3  # Rich velvet dark center pupil
        elif ang < depth_deg:
            # Upper iris depth shadow crescent -> rich anime eye depth!
            p.material_index = 3 if sin_phi > 0.16 else 1
        elif ang < glow_out_deg:
            # Luminous lower iris glow crescent (M_HumanEyeLight)!
            p.material_index = 2 if sin_phi < -0.26 else 1
        elif ang < iris_deg:
            # Full crisp dark outer limbal ring (gives jewel-like VRoid/Genshin definition at ALL distances!)
            p.material_index = 3
        else:
            p.material_index = 0  # Pure white sclera

    _lock_smooth_normals(obj)
    return obj


def _catmull_rom_3d(pts, n_samples):
    """Smooth Catmull-Rom interpolation of 3D Vector points."""
    m = len(pts)
    if m < 2:
        return [Vector(p) for p in pts]
    p0 = pts[0] * 2.0 - pts[1]
    pn = pts[-1] * 2.0 - pts[-2]
    ext = [p0] + list(pts) + [pn]
    segs = m - 1
    out = []
    for i in range(n_samples):
        ug = (i / (n_samples - 1)) * segs
        si = min(segs - 1, int(ug))
        t = ug - si
        t2, t3 = t * t, t * t * t
        a, b, c, d = ext[si], ext[si + 1], ext[si + 2], ext[si + 3]
        p = 0.5 * ((2.0 * b) + (-a + c) * t + (2.0 * a - 5.0 * b + 4.0 * c - d) * t2 + (-a + 3.0 * b - 3.0 * c + d) * t3)
        out.append(p)
    return out


def _make_ribbon_along_pts(name, pts, half_widths, thick, mat, col, segs=4):
    """Build a smooth closed oval-section sculpted ribbon (lashes / eyebrows) along 3D curve."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    n = len(pts)
    rings = []
    for i in range(n):
        p = Vector(pts[i])
        hw = half_widths[i]
        if i == 0:
            tang = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts[-2])).normalized()
        else:
            tang = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        fwd = Vector((0.0, -1.0, 0.0))
        up = fwd.cross(tang)
        if up.length < 1e-5:
            up = Vector((0.0, 0.0, 1.0))
        else:
            up.normalize()
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            ring.append(bm.verts.new(p + up * (hw * math.cos(a)) + fwd * (thick * math.sin(a))))
        rings.append(ring)
    for i in range(n - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    _lock_smooth_normals(obj)
    return obj


def _make_catchlight_dot(name, center, radius_x, radius_z, mat, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=5, v_segments=3, radius=1.0)
    for v in bm.verts:
        v.co = Vector((
            center.x + v.co.x * radius_x,
            center.y + v.co.y * (radius_x * 0.42),
            center.z + v.co.z * radius_z,
        ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    _lock_smooth_normals(obj)
    return obj


def _make_cheek_blush_decal(name, bvh_face, center_x, center_z, rx, rz, e_ctr, e_rad, mat, col):
    """Build a compact, cheek-hugging soft rosy blush oval with smooth ellipsoidal face normals."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    segs = 8
    sx = 1.0 if center_x >= 0.0 else -1.0
    tilt = math.radians(8.0 * sx)
    ct, st = math.cos(tilt), math.sin(tilt)

    def proj_cheek(x, z, offset):
        ray_dir = Vector((-sx * 0.22, 0.975, 0.0)).normalized()
        orig = Vector((x, 0.0, z)) - ray_dir * 0.16
        loc, norm, _, _ = bvh_face.ray_cast(orig, ray_dir, 0.26)
        if loc is not None:
            return loc + norm.normalized() * offset
        loc2, norm2, _, _ = bvh_face.ray_cast(Vector((x, -0.18, z)), Vector((0.0, 1.0, 0.0)), 0.25)
        if loc2 is not None:
            return loc2 + norm2.normalized() * offset
        return Vector((x, -0.072, z))

    c_vert = bm.verts.new(proj_cheek(center_x, center_z, 0.00095))
    outer_ring = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        lx, lz = rx * math.cos(a), rz * math.sin(a)
        dx = lx * ct - lz * st
        dz = lx * st + lz * ct
        outer_ring.append(bm.verts.new(proj_cheek(center_x + dx, center_z + dz, 0.00052)))

    for i in range(segs):
        inext = (i + 1) % segs
        bm.faces.new((c_vert, outer_ring[i], outer_ring[inext]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.y > 0.0:
            f.normal_flip()
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)

    c_norms = [tuple(eval_ellipsoid_normal(v.co, e_ctr, e_rad)) for v in mesh.vertices]
    mesh.normals_split_custom_set_from_vertices(c_norms)
    mesh.update()
    return obj


def _build_body_bvh(body, exclude_fs=None):
    """Build a BVHTree from `body` in object/world space, optionally skipping face sets (e.g. ears)."""
    me = body.data
    fs_vals = get_face_set_array(me) if exclude_fs else None
    bm = bmesh.new()
    bm.from_mesh(me)
    if exclude_fs:
        bm.faces.ensure_lookup_table()
        del_faces = [bm.faces[i] for i, v in enumerate(fs_vals) if v in exclude_fs]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def build_studio_eyes_and_brows(body, eye_specs, mats, col, soft=False):
    """Build jewel-like anime eyeballs, twin catchlights, silky curved winged upper eyelashes,
    gently arched eyebrows, and subtle warm rosy cheek blush decals."""
    me = body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)
    bvh_face = _build_body_bvh(body, exclude_fs={29})
    e_ctr, e_rad, _ = compute_head_ellipsoid_params(body)

    parts = []
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        ec = eye_specs[tag]["center"].copy()
        er = eye_specs[tag]["radius"]

        # 1. Jewel-like luminous multi-layer anime eyeball right inside real artist socket
        eye_obj = _build_luminous_anime_eyeball(f"_eye_{tag}", ec, er, mats, col, soft=soft)
        parts.append(eye_obj)

        # 2. Twin crisp pure-white catchlights (upper-left sparkle + tiny lower-right secondary glint!)
        glint_big_dir = Vector((-0.26, -0.940, 0.21)).normalized()
        glint_big_pos = ec + glint_big_dir * (er + 0.00055)
        gr_big = 0.00240 if soft else 0.00210
        parts.append(_make_catchlight_dot(f"_glint_big_{tag}", glint_big_pos, gr_big, gr_big * 1.05, mats["glint"], col))

        glint_sm_dir = Vector((0.23, -0.950, -0.22)).normalized()
        glint_sm_pos = ec + glint_sm_dir * (er + 0.00055)
        gr_sm = 0.00110 if soft else 0.00095
        parts.append(_make_catchlight_dot(f"_glint_sm_{tag}", glint_sm_pos, gr_sm, gr_sm, mats["glint"], col))

        # 3. Silky curved dark upper eyelashes / eyeliner hugging the EXACT visible PURE-28 eyelid margin!
        pure_28_upper = [
            me.vertices[vi].co.copy()
            for vi, s in enumerate(vfs)
            if (28 in s) and (27 not in s) and (37 not in s)
            and (me.vertices[vi].co.x * sx > 0.0)
            and (me.vertices[vi].co.z >= ec.z - 0.0002)
            and (abs(me.vertices[vi].co.x) <= abs(ec.x) + 0.0185)
        ]
        pure_28_upper.sort(key=lambda p: p.x * sx)
        if len(pure_28_upper) >= 4:
            # Project forward onto visible outer upper eyelid lip so lash NEVER buries in lid skin!
            ctrl = []
            n_u = len(pure_28_upper)
            for idx, p in enumerate(pure_28_upper):
                u = idx / (n_u - 1)
                arch = math.sin(u * math.pi)
                ctrl.append(p + Vector((0.0, -0.0033 - 0.0004 * arch, 0.0004 + (0.0005 if soft else 0.0002) * u)))
            # Smooth stylized outer wing flick right from outer eye corner!
            p_end = ctrl[-1]
            wing_x = 0.0036 if soft else 0.0020
            wing_z = 0.0022 if soft else 0.0008
            ctrl.append(p_end + Vector((sx * wing_x, 0.0016, wing_z)))

            smooth_pts = _catmull_rom_3d(ctrl, 9)
            lash_hws = []
            for i in range(len(smooth_pts)):
                u = i / (len(smooth_pts) - 1)
                if u > 0.85:
                    t_w = (u - 0.85) / 0.15
                    hw = (0.00185 if soft else 0.00130) * (1.0 - 0.72 * t_w)
                else:
                    u_a = u / 0.85
                    base_hw = 0.00205 if soft else 0.00145
                    hw = base_hw * (0.38 + 0.72 * math.sin((u_a ** 0.82) * math.pi))
                lash_hws.append(hw)
            parts.append(_make_ribbon_along_pts(f"_lash_{tag}", smooth_pts, lash_hws, 0.00115, mats["pupil"], col, segs=4))

        # 4. Clean soft gently-arched anime eyebrows projected cleanly over brow ridge (M_HumanHair!)
        outer_27 = [
            me.vertices[vi].co.copy()
            for vi, s in enumerate(vfs)
            if (44 in s) and (27 in s) and (me.vertices[vi].co.x * sx > 0.0)
        ]
        if outer_27:
            x_in = min(abs(p.x) for p in outer_27) + (0.0040 if soft else 0.0028)
            x_out = max(abs(p.x) for p in outer_27) + (0.0020 if soft else 0.0024)
            z_top = max(p.z for p in outer_27)
        else:
            x_in, x_out, z_top = 0.010, 0.044, ec.z + 0.020

        brow_pts = []
        brow_hws = []
        n_b = 7
        for i in range(n_b):
            t = i / (n_b - 1)
            bx = sx * (x_in + t * (x_out - x_in))
            arch = math.sin((t ** 0.78) * math.pi)
            bz = z_top + (0.0005 if soft else -0.0003) + (0.0038 if soft else 0.0026) * arch - 0.0010 * (t ** 2)
            loc, norm, _, _ = bvh_face.ray_cast(Vector((bx, -0.18, bz)), Vector((0.0, 1.0, 0.0)), 0.25)
            if loc is not None:
                bp = loc + norm.normalized() * 0.00065
            else:
                bp = Vector((bx, ec.y - er - 0.001, bz))
            brow_pts.append(bp)
            base_w = 0.00125 if soft else 0.00180
            brow_hws.append(base_w * (0.94 - 0.58 * (t ** 1.45)))
        parts.append(_make_ribbon_along_pts(f"_brow_{tag}", brow_pts, brow_hws, 0.00080, mats["hair"], col, segs=4))

        # 5. Subtle warm rosy cheek blush decal softly beneath mid-outer eye (M_FaceBlush!)
        blush_x = sx * (abs(ec.x) + (0.0022 if soft else 0.0026))
        blush_z = ec.z - (0.0175 if soft else 0.0180)
        blush_rx = 0.0085 if soft else 0.0068
        blush_rz = 0.0040 if soft else 0.0030
        parts.append(_make_cheek_blush_decal(
            f"_blush_{tag}", bvh_face, blush_x, blush_z, blush_rx, blush_rz, e_ctr, e_rad, mats["blush"], col
        ))

    return parts


# ---------------------------------------------------------------------------
# Stage 4: Seamless Region Splitting (DATA_TRANSFER Custom Normals)
# ---------------------------------------------------------------------------
def split_body_into_regions_with_custom_normals(uncut_body, face_extras, arm, col):
    """Split uncut_body into 10 modular region_* meshes preserving BOTH smooth ellipsoidal
    anime face normals AND 100% invisible inter-region body seam normals via DATA_TRANSFER!"""
    fs_vals = get_face_set_array(uncut_body.data)
    region_objs = {}

    for rname in REGION_ORDER:
        fids = FACE_SET_REGIONS[rname]
        dup = uncut_body.copy()
        dup.data = uncut_body.data.copy()
        dup.name = rname
        dup.data.name = f"{rname}_Mesh"
        link(dup, col)

        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bm.faces.ensure_lookup_table()
        del_faces = []
        for i, fv in enumerate(fs_vals):
            if fv not in fids:
                del_faces.append(bm.faces[i])
            elif rname == "region_head":
                if fv == 49:
                    del_faces.append(bm.faces[i])
                elif fv in (47, 48) and bm.faces[i].calc_center_median().y > -0.068:
                    del_faces.append(bm.faces[i])
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()

        orig_mat_idx = [p.material_index for p in dup.data.polygons]
        used_idx = sorted(set(orig_mat_idx))
        if used_idx:
            old_mats = list(dup.data.materials)
            remap = {old_i: new_i for new_i, old_i in enumerate(used_idx)}
            dup.data.materials.clear()
            for old_i in used_idx:
                dup.data.materials.append(old_mats[old_i])
            for p, old_i in zip(dup.data.polygons, orig_mat_idx):
                p.material_index = remap[old_i]

        arm_mod = next((m for m in dup.modifiers if m.type == 'ARMATURE'), None)
        if arm_mod:
            arm_mod.show_viewport = False
        dt = dup.modifiers.new("TransferNormals", type='DATA_TRANSFER')
        dt.object = uncut_body
        dt.use_loop_data = True
        dt.data_types_loops = {'CUSTOM_NORMAL'}
        dt.loop_mapping = 'POLYINTERP_NEAREST'

        bpy.ops.object.select_all(action='DESELECT')
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_move_to_index(modifier=dt.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dt.name)
        if arm_mod:
            arm_mod.show_viewport = True

        region_objs[rname] = dup

    if face_extras:
        for ex in face_extras:
            ex.vertex_groups.clear()
            vg = ex.vertex_groups.new(name="Head")
            vg.add(list(range(len(ex.data.vertices))), 1.0, 'REPLACE')
            ex.parent = arm
            m = ex.modifiers.new("Armature", type='ARMATURE')
            m.object = arm
        head_obj = region_objs["region_head"]
        bpy.ops.object.select_all(action='DESELECT')
        head_obj.select_set(True)
        for ex in face_extras:
            ex.select_set(True)
        bpy.context.view_layer.objects.active = head_obj
        bpy.ops.object.join()
        head_obj.name = "region_head"
        head_obj.data.name = "region_head_Mesh"
        region_objs["region_head"] = head_obj

    return region_objs


# ---------------------------------------------------------------------------
# Stage 4B: Stylish Silky Multi-Lock Sculpted Anime / VRoid / Zepeto Hair Builders
# ---------------------------------------------------------------------------
def _catmull_rom_eval(ctrl_pts, n_samples):
    """Evaluate a silky-smooth Catmull-Rom spline through 3D control tuples (x, y, z, w, t)."""
    m = len(ctrl_pts)
    if m < 2:
        return list(ctrl_pts)
    p0 = [2.0 * ctrl_pts[0][k] - ctrl_pts[1][k] for k in range(5)]
    pn = [2.0 * ctrl_pts[-1][k] - ctrl_pts[-2][k] for k in range(5)]
    ext = [p0] + [list(c) for c in ctrl_pts] + [pn]

    out = []
    segs = m - 1
    for i in range(n_samples):
        u_glob = (i / (n_samples - 1)) * segs
        si = min(segs - 1, int(u_glob))
        t = u_glob - si
        t2, t3 = t * t, t * t * t
        a, b, c, d = ext[si], ext[si + 1], ext[si + 2], ext[si + 3]
        row = []
        for k in range(5):
            val = 0.5 * (
                (2.0 * b[k])
                + (-a[k] + c[k]) * t
                + (2.0 * a[k] - 5.0 * b[k] + 4.0 * c[k] - d[k]) * t2
                + (-a[k] + 3.0 * b[k] - 3.0 * c[k] + d[k]) * t3
            )
            row.append(val)
        out.append((row[0], row[1], row[2], max(0.0004, row[3]), max(0.0004, row[4])))
    return out


def _make_anime_hair_lock(name, ctrl_pts, head_ctr, mat, col, n_samples=7):
    """Build a silky smooth, rounded-ribbon VRoid/Zepeto sculpted anime hair lock!

    Uses a 5-vertex smooth arched-crescent cross-section (rounded silky outer dome catching
    smooth highlights, feathered edges tucking gracefully toward skull, zero angular roof crease!)
    with a seamlessly tapered buried root (ZERO blocky crown squares!) and a crisp pointed anime tip!
    """
    samples = _catmull_rom_eval(ctrl_pts, n_samples)
    hc = Vector(head_ctr)
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    rings = []
    n = len(samples)
    for i in range(n - 1):
        p = Vector(samples[i][:3])
        hw = samples[i][3]
        th = samples[i][4]
        if i == 0:
            tang = (Vector(samples[1][:3]) - p).normalized()
            # Taper & cleanly bury root inside crown dome so locks emerge seamlessly with ZERO bumps!
            hw *= 0.46
            th *= 0.45
        else:
            tang = (Vector(samples[i + 1][:3]) - Vector(samples[i - 1][:3])).normalized()
        if tang.length < 1e-5:
            tang = Vector((0.0, 0.0, -1.0))

        out_n = p - hc
        if out_n.length < 1e-5:
            out_n = Vector((0.0, -1.0, 0.0))
        else:
            out_n.normalize()

        wide_u = out_n.cross(tang)
        if wide_u.length < 1e-5:
            wide_u = Vector((1.0, 0.0, 0.0))
        else:
            wide_u.normalize()
        norm_v = tang.cross(wide_u).normalized()
        if norm_v.dot(out_n) < 0.0:
            norm_v = -norm_v
            wide_u = -wide_u

        # 5-vert silky arched-crescent cross-section:
        #   0: smooth outer center crest
        #   1: outer +mid shoulder (creates silky rounded highlight band instead of sharp ridge!)
        #   2: feathered +edge tucked gently toward skull
        #   3: feathered -edge tucked gently toward skull
        #   4: outer -mid shoulder
        v0 = bm.verts.new(p + norm_v * (th * 0.90))
        v1 = bm.verts.new(p + wide_u * (hw * 0.62) + norm_v * (th * 0.52))
        v2 = bm.verts.new(p + wide_u * hw - norm_v * (th * 0.30))
        v3 = bm.verts.new(p - wide_u * hw - norm_v * (th * 0.30))
        v4 = bm.verts.new(p - wide_u * (hw * 0.62) + norm_v * (th * 0.52))
        rings.append([v0, v1, v2, v3, v4])

    tip_v = bm.verts.new(Vector(samples[-1][:3]))

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(5):
            sn = (s + 1) % 5
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))

    bm.faces.new(list(reversed(rings[0])))
    last_r = rings[-1]
    for s in range(5):
        sn = (s + 1) % 5
        bm.faces.new((last_r[s], last_r[sn], tip_v))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_skull_sampler(uncut_body, hc):
    """Return BVH-backed skull surface sampler & helper that places lock points cleanly above skull."""
    bvh_skull = _build_body_bvh(uncut_body, exclude_fs={29})

    def sample_skull(direction):
        d = direction.normalized()
        loc, _, _, _ = bvh_skull.ray_cast(hc + d * 0.26, -d, 0.25)
        if loc is not None:
            return loc
        loc2, _, _, _ = bvh_skull.ray_cast(hc, d, 0.22)
        return loc2 if loc2 is not None else hc + d * 0.062

    def lock_pt(az_deg, z, clearance, hw, th, pull_xy=1.0):
        az = math.radians(az_deg)
        dx = math.sin(az) * 0.062
        dy = -math.cos(az) * 0.068
        dz = (z - hc.z)
        d = Vector((dx, dy, dz)).normalized()
        surf = sample_skull(d)
        if z >= hc.z - 0.018:
            p = surf + d * clearance
            p.z = z
            d2 = (p - hc).normalized()
            s2 = sample_skull(d2)
            if (p - hc).length < (s2 - hc).length + clearance * 0.88:
                p = s2 + d2 * clearance
        else:
            d_mid = Vector((math.sin(az) * 0.062, -math.cos(az) * 0.068, -0.008)).normalized()
            s_mid = sample_skull(d_mid)
            rad_xy = math.hypot(s_mid.x, s_mid.y - hc.y) * pull_xy + clearance
            p = Vector((math.sin(az) * rad_xy, hc.y - math.cos(az) * rad_xy, z))
            d_chk = (p - hc).normalized()
            s_chk = sample_skull(d_chk)
            min_safe = (s_chk - hc).length + max(0.007, clearance * 0.72)
            if (p - hc).length < min_safe:
                p = hc + d_chk * min_safe
        return (p.x, p.y, p.z, hw, th)

    return bvh_skull, sample_skull, lock_pt


def _make_boy_volume_cap(name, sample_skull, hc, mat, col, front_z, side_z, back_z, crown_thick=0.0125):
    """Silky soft airy volume crown base for Teen Boy's Two-Block Curtain Hair.
    Front hairline sits HIGH (`front_z ~ brow_z + 0.036`) so bright forehead skin peeks cleanly
    through the breezy off-center curtain bang V-part — ZERO dark cap shelf behind bangs!"""
    top_pt = sample_skull(Vector((0.0, 0.0, 1.0)))
    skull_rz = max(0.055, top_pt.z - hc.z)
    segs_u, rings_v = 20, 7

    mesh = bpy.data.meshes.new(name)
    cap = bpy.data.objects.new(name, mesh)
    link(cap, col)
    bm = bmesh.new()

    rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi  # 0=+X(L), pi/2=+Y(back), -pi/2=-Y(front)
            c_phi, s_phi = math.cos(phi), math.sin(phi)
            front_w = max(0.0, -s_phi)
            back_w = max(0.0, s_phi)
            side_w = abs(c_phi)
            ang_front = math.atan2(c_phi, -s_phi)

            rim_z = (front_z * front_w + back_z * back_w + side_z * side_w) / max(front_w + back_w + side_w, 1e-4)
            # Subtle V-notch opening at the off-center part (`ang ~ -0.28`) so bright forehead shows cleanly!
            if front_w > 0.10:
                rim_z += 0.008 * math.exp(-(((ang_front + 0.28) / 0.24) ** 2)) * front_w

            nz_rim = max(-0.85, min(0.85, (rim_z - hc.z) / skull_rz))
            theta_rim = math.asin(nz_rim)
            theta = theta_rim + t * (math.pi * 0.475 - theta_rim)
            d = Vector((math.cos(theta) * c_phi, math.cos(theta) * s_phi, math.sin(theta))).normalized()
            surf = sample_skull(d)

            # Soft rounded K-pop volume crown with subtle longitudinal sculpted hair-flow ripples!
            ripple = 0.0014 * math.sin(phi * 10.0) * math.sin(t * math.pi)
            thick = 0.0040 + crown_thick * math.sin(t * math.pi * 0.78) + 0.0030 * back_w * (1.0 - 0.35 * t) + 0.0032 * (t ** 1.2) + ripple
            ring.append(bm.verts.new(surf + d * thick))
        rings.append(ring)

    crown_v = bm.verts.new(Vector((0.0, hc.y + 0.002, top_pt.z + crown_thick + 0.0045)))
    for iv in range(rings_v - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((rings[-1][iu], rings[-1][iun], crown_v))

    in_rim = []
    for v in rings[0]:
        d = (v.co - hc).normalized()
        s = sample_skull(d)
        in_rim.append(bm.verts.new(s - d * 0.002))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((in_rim[iu], in_rim[iun], rings[0][iun], rings[0][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(cap, mat)
    return cap


def build_studio_hair_classic(uncut_body, landmarks, mats, col, arm):
    """Teen Boy: Modern K-Pop / VRoid Two-Block Curtain Hair!
      - Silky soft airy volume crown (high open forehead beneath bangs -> ZERO dark shelf!)
      - 6 sleek sculpted curved comma/curtain bang locks parting cleanly off-center above eyes
      - 4 crisp tapered two-block temple & upper-side locks cleanly in front of / over ears
      - 6 layered airy back/nape locks giving lively anime 3/4 silhouette!
    """
    hc = Vector(landmarks["head_center"])
    brow_z = landmarks["brow_z"]
    eye_z = landmarks["eye_L"][2]
    crown_z = landmarks["crown_z"]
    chin_z = landmarks["chin_z"]
    ear_z = landmarks["ear_L"][2]

    _, sample_skull, lpt = _make_skull_sampler(uncut_body, hc)
    parts = []

    # 1. Soft airy volume crown base (front hairline tucked HIGH at brow_z + 0.036 so real forehead shows!)
    cap = _make_boy_volume_cap(
        "_boy_cap", sample_skull, hc, mats["hair"], col,
        front_z=brow_z + 0.036,
        side_z=ear_z + 0.016,
        back_z=chin_z + 0.036,
        crown_thick=0.0125,
    )
    parts.append(cap)

    # 2. 6 Sleek Sculpted Curved Comma / Curtain Bang Locks (buried roots -> silky crown flow!)
    #    Off-center part at az ~ -16 deg leaves a breezy forehead peek showcasing BOTH brows & eyes!
    bang_specs = [
        # Left hero comma bang: emerges smoothly from crown, arches right-to-left, curls gently above left brow
        [
            lpt(-12, crown_z + 0.004, 0.005, 0.010, 0.0045),
            lpt(  0, crown_z - 0.016, 0.014, 0.013, 0.0052),
            lpt( 12, brow_z + 0.022,  0.013, 0.012, 0.0048),
            lpt( 16, brow_z + 0.006,  0.010, 0.008, 0.0036),
            lpt( 10, brow_z - 0.002,  0.008, 0.0022, 0.0016),
        ],
        # Mid-left curtain sweep framing gracefully over left brow
        [
            lpt( -4, crown_z + 0.005, 0.005, 0.011, 0.0045),
            lpt( 16, crown_z - 0.018, 0.014, 0.014, 0.0054),
            lpt( 30, brow_z + 0.018,  0.013, 0.013, 0.0048),
            lpt( 36, brow_z + 0.001,  0.010, 0.008, 0.0035),
            lpt( 31, eye_z + 0.012,   0.008, 0.0022, 0.0016),
        ],
        # Outer-left curtain wing sweeping to temple
        [
            lpt( 10, crown_z + 0.002, 0.005, 0.011, 0.0045),
            lpt( 32, crown_z - 0.020, 0.014, 0.014, 0.0052),
            lpt( 46, brow_z + 0.014,  0.012, 0.012, 0.0045),
            lpt( 54, brow_z - 0.004,  0.010, 0.007, 0.0032),
            lpt( 51, eye_z + 0.004,   0.008, 0.0022, 0.0016),
        ],
        # Right hero comma bang: opens breezy V-part rightwards and curves above right brow!
        [
            lpt(-18, crown_z + 0.004, 0.005, 0.010, 0.0045),
            lpt(-28, crown_z - 0.018, 0.014, 0.013, 0.0052),
            lpt(-36, brow_z + 0.020,  0.013, 0.012, 0.0046),
            lpt(-38, brow_z + 0.003,  0.010, 0.008, 0.0034),
            lpt(-31, brow_z - 0.003,  0.008, 0.0022, 0.0016),
        ],
        # Mid-right framing curtain sweep
        [
            lpt(-24, crown_z + 0.002, 0.005, 0.011, 0.0045),
            lpt(-40, crown_z - 0.020, 0.014, 0.014, 0.0052),
            lpt(-50, brow_z + 0.014,  0.012, 0.012, 0.0044),
            lpt(-55, brow_z - 0.005,  0.010, 0.007, 0.0032),
            lpt(-51, eye_z + 0.004,   0.008, 0.0022, 0.0016),
        ],
        # Soft airy top-left layered volume lock (adds modern K-pop tousled flow!)
        [
            lpt( -8, crown_z + 0.005, 0.003, 0.010, 0.0042),
            lpt(  8, crown_z - 0.011, 0.015, 0.012, 0.0046),
            lpt( 24, brow_z + 0.026,  0.014, 0.010, 0.0040),
            lpt( 34, brow_z + 0.012,  0.012, 0.0024, 0.0016),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_boy_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 3. 4 Crisp Tapered Two-Block Temple & Upper-Side Locks
    for sx_i, sgn in enumerate((1.0, -1.0)):
        temple = [
            lpt(sgn * 54, crown_z - 0.016, 0.006, 0.010, 0.0042),
            lpt(sgn * 64, brow_z + 0.006,  0.010, 0.009, 0.0040),
            lpt(sgn * 66, eye_z - 0.005,   0.008, 0.006, 0.0030),
            lpt(sgn * 63, eye_z - 0.019,   0.006, 0.0020, 0.0015),
        ]
        parts.append(_make_anime_hair_lock(f"_boy_temple_{sx_i}", temple, hc, mats["hair"], col, n_samples=5))

        side_up = [
            lpt(sgn * 56, crown_z - 0.004, 0.006, 0.014, 0.0052),
            lpt(sgn * 78, crown_z - 0.026, 0.014, 0.015, 0.0056),
            lpt(sgn * 94, brow_z + 0.002,  0.013, 0.013, 0.0048),
            lpt(sgn * 97, ear_z + 0.006,   0.011, 0.008, 0.0034),
            lpt(sgn * 92, ear_z - 0.005,   0.009, 0.0024, 0.0016),
        ]
        parts.append(_make_anime_hair_lock(f"_boy_side_{sx_i}", side_up, hc, mats["hair"], col, n_samples=6))

    # 4. 6 Layered Airy Back Crown & Nape Tufts (tucked smoothly at nape!)
    back_azs = [118, 144, 168, -168, -144, -118]
    for idx, az in enumerate(back_azs):
        is_alt = (idx % 2 == 0)
        z_tip = (chin_z + 0.024) if is_alt else (chin_z + 0.032)
        tw = 0.0195
        spec = [
            lpt(az * 0.94, crown_z - 0.002, 0.006, tw * 0.80, 0.0050),
            lpt(az,        crown_z - 0.028, 0.015, tw, 0.0058),
            lpt(az,        eye_z + 0.000,   0.014, tw * 0.90, 0.0052),
            lpt(az,        ear_z - 0.018,   0.012, tw * 0.62, 0.0038),
            lpt(az,        z_tip,           0.007, 0.0028, 0.0018, pull_xy=0.90),
        ]
        parts.append(_make_anime_hair_lock(f"_boy_back_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    hair = join_objs(parts, "region_default_hair", col)
    bind_rigid(hair, arm, "Head")
    return hair


def _make_zepeto_layered_bob_shell(name, sample_skull, hc, landmarks, mat, col):
    """Cohesive, plush, strand-ribbed inward-curling Zepeto chin-length bob dome!

    - Open HIGH at the forehead (`brow_z + 0.034`) so bright forehead peeks through airy bangs!
    - Smooth rounded crown volume -> soft breezy cheek bounce -> crisp inward curl right at
      chin/jawline (`chin_z + 0.005`), ZERO dangling neck spikes and ZERO gaps!
    - Subtle sculpted longitudinal strand-flutes around sides & back catch silky vertical highlights!
    """
    brow_z = landmarks["brow_z"]
    crown_z = landmarks["crown_z"]
    chin_z = landmarks["chin_z"]
    head_rx = max(0.056, abs(landmarks["ear_L"][0]) * 0.88)
    head_ry = 0.065

    mesh = bpy.data.meshes.new(name)
    bob = bpy.data.objects.new(name, mesh)
    link(bob, col)
    bm = bmesh.new()

    segs_u = 28
    rings_v = 10
    z_top = crown_z + 0.015
    z_hem_base = chin_z + 0.004

    v_rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)  # 0 = chin hem / high forehead hairline, 1 = crown ring
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi  # 0=+X(L), pi/2=+Y(back), -pi/2=-Y(front)
            c_phi, s_phi = math.cos(phi), math.sin(phi)
            ang_front = math.atan2(c_phi, -s_phi)  # 0 = front (-Y)

            # Wide open face window curving cleanly behind cheek locks & HIGH above eyebrows!
            face_open = math.exp(-((ang_front / 0.96) ** 4))
            # Subtle airy feathered scallops along bottom bob hem (gives layered Zepeto tips!)
            hem_scallop = 0.0045 * math.sin(phi * 9.0) * (1.0 - face_open)
            hem_z = (z_hem_base + hem_scallop) * (1.0 - face_open) + (brow_z + 0.040) * face_open

            u_z = 0.5 - 0.5 * math.cos(t * math.pi * 0.94)
            z = hem_z + u_z * (z_top - hem_z)

            h_norm = max(0.0, min(1.0, (z - z_hem_base) / max(z_top - z_hem_base, 1e-4)))
            if h_norm >= 0.38:
                u_dom = (h_norm - 0.38) / 0.62
                r_env = math.sqrt(max(0.02, 1.0 - (u_dom ** 2)))
            else:
                u_bot = h_norm / 0.38
                # Bouncy inward curl hugging gracefully around jawline!
                r_env = 0.78 + 0.22 * math.sin(u_bot * math.pi * 0.5)

            # Sculpted vertical hair-strand fluting around sides & back (catches silky anime highlights!)
            strand_wave = 0.0022 * math.sin(phi * 14.0) * math.sin(t * math.pi) * (1.0 - 0.7 * face_open)
            rx_b = head_rx * 1.24 * r_env + strand_wave
            ry_b = head_ry * 1.20 * r_env + strand_wave
            p_env = Vector((c_phi * rx_b, hc.y + 0.005 + s_phi * ry_b, z))

            d_rad = p_env - hc
            if d_rad.length > 1e-5:
                d_dir = d_rad.normalized()
                surf = sample_skull(d_dir)
                min_r = (surf - hc).length + (0.0065 if face_open > 0.25 else 0.0115)
                if d_rad.length < min_r:
                    p_env = hc + d_dir * min_r

            if face_open > 0.02 and t < 0.45:
                d_f = Vector((c_phi, s_phi, (z - hc.z) / 0.08)).normalized()
                s_f = sample_skull(d_f)
                p_front = s_f + d_f * (0.0065 + 0.005 * t)
                w_f = face_open * (1.0 - smoothstep(0.0, 0.45, t))
                p_env = p_env.lerp(p_front, w_f)

            ring.append(bm.verts.new(p_env))
        v_rings.append(ring)

    crown_vert = bm.verts.new(Vector((0.0, hc.y + 0.004, z_top + 0.0025)))
    for iv in range(rings_v - 1):
        ra, rb = v_rings[iv], v_rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    last_r = v_rings[-1]
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((last_r[iu], last_r[iun], crown_vert))

    # Clean thick tucked-under bottom hem curling smoothly inward toward jaw/nape
    in_rim = []
    for v in v_rings[0]:
        toward = Vector((0.0, hc.y, v.co.z)) - v.co
        if toward.length > 1e-4:
            toward.normalize()
        in_rim.append(bm.verts.new(v.co + toward * 0.011 + Vector((0.0, 0.0, 0.005))))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((in_rim[iu], in_rim[iun], v_rings[0][iun], v_rings[0][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(bob, mat)
    return bob


def build_studio_hair_soft(uncut_body, landmarks, mats, col, arm):
    """Teen Girl: Zepeto Airy Layered Chin-Length Bob!
      - Cohesive plush strand-ribbed inward-curling bob body (ZERO dangling spikes, ZERO bald gaps!)
      - 6 light sculpted wispy/curtain front bang locks clearing BOTH brows & eyes (bright forehead peek!)
      - 4 graceful cheek-framing inward-curved side locks hugging cheeks down to chin
      - 2 soft side-bob layered accent strands adding breezy Zepeto layered tips!
    """
    hc = Vector(landmarks["head_center"])
    brow_z = landmarks["brow_z"]
    eye_z = landmarks["eye_L"][2]
    crown_z = landmarks["crown_z"]
    chin_z = landmarks["chin_z"]

    _, sample_skull, lpt = _make_skull_sampler(uncut_body, hc)
    parts = []

    # 1. Plush strand-ribbed bouncy chin-length bob dome (high forehead opening beneath bangs!)
    bob_shell = _make_zepeto_layered_bob_shell("_girl_bob_shell", sample_skull, hc, landmarks, mats["hair"], col)
    parts.append(bob_shell)

    # 2. 6 Light Airy Wispy Sculpted Front Bangs (buried roots -> silky crown, tips strictly clear of eyes!)
    bang_specs = [
        # Center-left airy wispy strand curving softly right above inner left brow
        [
            lpt( -5, crown_z + 0.006, 0.005, 0.0085, 0.0040),
            lpt(  4, crown_z - 0.018, 0.013, 0.0105, 0.0045),
            lpt(  9, brow_z + 0.018,  0.011, 0.0090, 0.0038),
            lpt(  7, brow_z + 0.004,  0.009, 0.0055, 0.0026),
            lpt(  3, brow_z - 0.003,  0.008, 0.0018, 0.0014),
        ],
        # Mid-left light curtain bang sweeping gently above left brow
        [
            lpt(  2, crown_z + 0.006, 0.005, 0.0095, 0.0042),
            lpt( 17, crown_z - 0.018, 0.014, 0.0115, 0.0046),
            lpt( 27, brow_z + 0.016,  0.012, 0.0105, 0.0042),
            lpt( 30, brow_z + 0.001,  0.010, 0.0065, 0.0028),
            lpt( 26, eye_z + 0.012,   0.008, 0.0020, 0.0014),
        ],
        # Outer-left temple curtain sweeping gracefully into cheek lock (strictly clears eye & cheek!)
        [
            lpt( 16, crown_z + 0.002, 0.002, 0.0100, 0.0042),
            lpt( 34, crown_z - 0.020, 0.013, 0.0120, 0.0046),
            lpt( 46, brow_z + 0.012,  0.012, 0.0110, 0.0042),
            lpt( 52, brow_z - 0.005,  0.010, 0.0070, 0.0030),
            lpt( 50, eye_z + 0.005,   0.009, 0.0022, 0.0015),
        ],
        # Center-right wispy strand parting gently rightwards (-X)
        [
            lpt(-11, crown_z + 0.006, 0.005, 0.0085, 0.0040),
            lpt(-19, crown_z - 0.018, 0.013, 0.0105, 0.0045),
            lpt(-24, brow_z + 0.016,  0.011, 0.0090, 0.0038),
            lpt(-25, brow_z + 0.002,  0.009, 0.0055, 0.0026),
            lpt(-20, brow_z - 0.004,  0.008, 0.0018, 0.0014),
        ],
        # Mid-right light curtain bang
        [
            lpt(-16, crown_z + 0.005, 0.005, 0.0095, 0.0042),
            lpt(-32, crown_z - 0.020, 0.014, 0.0115, 0.0046),
            lpt(-40, brow_z + 0.014,  0.012, 0.0100, 0.0040),
            lpt(-42, brow_z - 0.001,  0.010, 0.0065, 0.0028),
            lpt(-37, eye_z + 0.011,   0.008, 0.0020, 0.0014),
        ],
        # Outer-right temple curtain
        [
            lpt(-24, crown_z + 0.002, 0.005, 0.0105, 0.0044),
            lpt(-42, crown_z - 0.022, 0.014, 0.0120, 0.0046),
            lpt(-51, brow_z + 0.010,  0.012, 0.0105, 0.0040),
            lpt(-55, brow_z - 0.006,  0.010, 0.0068, 0.0028),
            lpt(-52, eye_z + 0.004,   0.009, 0.0022, 0.0015),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_girl_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 3. 4 Graceful Cheek-Framing Inward-Curved Side Locks + 2 Soft Layered Bob Accent Locks
    for sx_i, sgn in enumerate((1.0, -1.0)):
        # Silky cheek-framing lock sweeping gracefully down beside outer cheek & curling INWARD at chin!
        cheek_main = [
            lpt(sgn * 48, crown_z - 0.006, 0.006, 0.012, 0.0048),
            lpt(sgn * 62, brow_z + 0.002,  0.013, 0.013, 0.0052),
            lpt(sgn * 64, eye_z - 0.018,   0.013, 0.012, 0.0048, pull_xy=1.06),
            lpt(sgn * 58, chin_z + 0.022,  0.012, 0.009, 0.0038, pull_xy=1.00),
            lpt(sgn * 44, chin_z + 0.004,  0.011, 0.0024, 0.0016, pull_xy=0.88),
        ]
        parts.append(_make_anime_hair_lock(f"_girl_cheek_{sx_i}", cheek_main, hc, mats["hair"], col, n_samples=7))

        # Delicate layered inner wisp hugging cleanly outside outer cheek
        cheek_inner = [
            lpt(sgn * 54, crown_z - 0.014, 0.006, 0.009, 0.0040),
            lpt(sgn * 66, eye_z - 0.002,   0.012, 0.009, 0.0040),
            lpt(sgn * 63, eye_z - 0.026,   0.012, 0.007, 0.0032, pull_xy=1.02),
            lpt(sgn * 52, chin_z + 0.016,  0.010, 0.0022, 0.0015, pull_xy=0.92),
        ]
        parts.append(_make_anime_hair_lock(f"_girl_inner_{sx_i}", cheek_inner, hc, mats["hair"], col, n_samples=6))

        # Soft layered outer bob feather curling right into the bob's bouncy chin curve
        bob_feather = [
            lpt(sgn * 70, crown_z - 0.012, 0.002, 0.012, 0.0046),
            lpt(sgn * 82, eye_z - 0.004,   0.016, 0.014, 0.0052, pull_xy=1.08),
            lpt(sgn * 80, chin_z + 0.024,  0.016, 0.012, 0.0044, pull_xy=1.04),
            lpt(sgn * 70, chin_z + 0.002,  0.011, 0.0028, 0.0018, pull_xy=0.88),
        ]
        parts.append(_make_anime_hair_lock(f"_girl_feather_{sx_i}", bob_feather, hc, mats["hair"], col, n_samples=6))

    hair = join_objs(parts, "region_default_hair", col)
    bind_rigid(hair, arm, "Head")
    return hair


# ---------------------------------------------------------------------------
# Stage 5: Exact Landmarks Measurement (JSON for Wardrobe Builders!)
# ---------------------------------------------------------------------------
def measure_landmarks(uncut_body, eye_specs, joints):
    """Measure exact calibrated 3D landmarks for hair/glasses/hat/wardrobe fitting."""
    me = uncut_body.data
    fs_vals = get_face_set_array(me)
    vfs = build_vert_face_sets(me, fs_vals)

    h_min, h_max, h_mid = face_set_bbox(me, fs_vals, FACE_SET_REGIONS["region_head"])
    c_min, c_max, c_mid = face_set_bbox(me, fs_vals, {44})
    nose_min, nose_max, nose_mid = face_set_bbox(me, fs_vals, {45})
    ear_l_min, ear_l_max, ear_l_mid = face_set_bbox(me, fs_vals, {29}, side="L")
    ear_r_min, ear_r_max, ear_r_mid = face_set_bbox(me, fs_vals, {29}, side="R")
    jaw_min, _, _ = face_set_bbox(me, fs_vals, {46})

    outer_27 = [me.vertices[vi].co for vi, s in enumerate(vfs) if (44 in s) and (27 in s)]
    brow_z = max(p.z for p in outer_27) if outer_27 else eye_specs["L"]["center"].z + 0.018

    eye_l_c = eye_specs["L"]["center"]
    eye_r_c = eye_specs["R"]["center"]
    bvh_face = _build_body_bvh(uncut_body, exclude_fs={29})
    nb_z = 0.5 * (eye_l_c.z + eye_r_c.z)
    loc, _, _, _ = bvh_face.ray_cast(Vector((0.0, -0.18, nb_z)), Vector((0.0, 1.0, 0.0)), 0.25)
    nose_bridge = loc if loc is not None else Vector((0.0, nose_min.y, nb_z))

    def _r3(v):
        return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]

    return {
        "eye_L": _r3(eye_l_c),
        "eye_R": _r3(eye_r_c),
        "eye_radius": round(float(eye_specs["L"]["radius"]), 5),
        "brow_z": round(float(brow_z), 5),
        "nose_bridge": _r3(nose_bridge),
        "nose_tip": [round(float(nose_mid.x), 5), round(float(nose_min.y), 5), round(float(nose_mid.z), 5)],
        "ear_L": _r3(ear_l_mid),
        "ear_R": _r3(ear_r_mid),
        "head_center": _r3(Vector((0.0, c_mid.y, 0.5 * (jaw_min.z + c_max.z)))),
        "cranium_bbox_min": _r3(c_min),
        "cranium_bbox_max": _r3(c_max),
        "crown_z": round(float(h_max.z), 5),
        "chin_z": round(float(jaw_min.z), 5),
        "neck_base": _r3(joints["torso_neck"]),
        "neck_head": _r3(joints["neck_head"]),
        "shoulder_L": _r3(joints["shoulder_L"]),
        "elbow_L": _r3(joints["elbow_L"]),
        "wrist_L": _r3(joints["wrist_L"]),
        "waist_z": round(float(joints["waist"].z), 5),
        "hip_z": round(float(joints["hips"].z), 5),
        "knee_z": round(float(joints["knee_L"].z), 5),
        "ankle_z": round(float(joints["ankle_L"].z), 5),
        "total_height": round(float(max(v.co.z for v in me.vertices)), 5),
    }


# ---------------------------------------------------------------------------
# Stage 6: 5 Smooth Youthful Natural Human Animations (exact sit_dz = -0.175)
# ---------------------------------------------------------------------------
def add_studio_animations(arm, soft=False):
    """Author 5 grounded, lively youthful teen human clips calibrated to canonical SHARED_BONES."""
    arm.animation_data_create()
    arm_relax = 23.0 if soft else 20.5
    la_relax = -10.0 if soft else -8.5

    i_a = {
        "Spine": (0.8, 0, 0), "Chest": (1.0, 0, 0), "Neck": (-0.4, 0, 0), "Head": (-0.8, 0, -1.8),
        "UpperArm.L": (2.2, 0,  arm_relax),       "LowerArm.L": (-8.0, 0,  la_relax), "Hand.L": (0, 0, -2.0),
        "UpperArm.R": (2.2, 0, -arm_relax),       "LowerArm.R": (-8.0, 0, -la_relax), "Hand.R": (0, 0,  2.0),
        "Thigh.L": (-0.5, 0, 0.5), "Shin.L": (1.0, 0, 0), "Foot.L": (-0.5, 0, 0),
        "Thigh.R": (-0.5, 0, -0.5), "Shin.R": (1.0, 0, 0), "Foot.R": (-0.5, 0, 0),
    }
    i_b = {
        "Spine": (-0.8, 0, 0), "Chest": (-1.0, 0, 0), "Neck": (0.4, 0, 0), "Head": (0.8, 0, 1.8),
        "UpperArm.L": (0.4, 0,  arm_relax + 1.4), "LowerArm.L": (-10.0, 0,  la_relax), "Hand.L": (0, 0, -1.0),
        "UpperArm.R": (0.4, 0, -(arm_relax + 1.4)), "LowerArm.R": (-10.0, 0, -la_relax), "Hand.R": (0, 0,  1.0),
        "Thigh.L": (-0.5, 0, 0.5), "Shin.L": (1.0, 0, 0), "Foot.L": (-0.5, 0, 0),
        "Thigh.R": (-0.5, 0, -0.5), "Shin.R": (1.0, 0, 0), "Foot.R": (-0.5, 0, 0),
    }
    _author_clip(arm, "idle", [(1, i_a, 0.0, 0.0), (25, i_b, 0.004, 0.0), (49, i_a, 0.0, 0.0)])

    w_cl = {
        "Spine": (2.0, 0, 3.5), "Chest": (2.0, 0, 4.5), "Head": (-2.8, 0, -4.5),
        "UpperArm.L": (18.0, 0,  arm_relax), "LowerArm.L": (-22.0, 0,  la_relax + 1.0),
        "UpperArm.R": (-22.0, 0, -arm_relax), "LowerArm.R": (-16.0, 0, -(la_relax + 1.0)),
        "Thigh.L": (-25.0, 0, 0), "Shin.L": (10.0, 0, 0), "Foot.L": (9.0, 0, 0),
        "Thigh.R": (20.0, 0, 0), "Shin.R": (15.0, 0, 0), "Foot.R": (-16.0, 0, 0),
    }
    w_pl = {
        "Spine": (1.5, 0, 0.0), "Chest": (1.5, 0, 0.0), "Head": (-1.8, 0, 0.0),
        "UpperArm.L": (0.0, 0,  arm_relax), "LowerArm.L": (-14.0, 0,  la_relax + 1.0),
        "UpperArm.R": (0.0, 0, -arm_relax), "LowerArm.R": (-14.0, 0, -(la_relax + 1.0)),
        "Thigh.L": (-2.0, 0, 0), "Shin.L": (4.0, 0, 0), "Foot.L": (-2.0, 0, 0),
        "Thigh.R": (-17.0, 0, 0), "Shin.R": (38.0, 0, 0), "Foot.R": (-10.0, 0, 0),
    }
    w_cr = {
        "Spine": (2.0, 0, -3.5), "Chest": (2.0, 0, -4.5), "Head": (-2.8, 0, 4.5),
        "UpperArm.R": (18.0, 0, -arm_relax), "LowerArm.R": (-22.0, 0, -(la_relax + 1.0)),
        "UpperArm.L": (-22.0, 0,  arm_relax), "LowerArm.L": (-16.0, 0,  la_relax + 1.0),
        "Thigh.R": (-25.0, 0, 0), "Shin.R": (10.0, 0, 0), "Foot.R": (9.0, 0, 0),
        "Thigh.L": (20.0, 0, 0), "Shin.L": (15.0, 0, 0), "Foot.L": (-16.0, 0, 0),
    }
    w_pr = {
        "Spine": (1.5, 0, 0.0), "Chest": (1.5, 0, 0.0), "Head": (-1.8, 0, 0.0),
        "UpperArm.R": (0.0, 0, -arm_relax), "LowerArm.R": (-14.0, 0, -(la_relax + 1.0)),
        "UpperArm.L": (0.0, 0,  arm_relax), "LowerArm.L": (-14.0, 0,  la_relax + 1.0),
        "Thigh.R": (-2.0, 0, 0), "Shin.R": (4.0, 0, 0), "Foot.R": (-2.0, 0, 0),
        "Thigh.L": (-17.0, 0, 0), "Shin.L": (38.0, 0, 0), "Foot.L": (-10.0, 0, 0),
    }
    _author_clip(arm, "walk", [
        (1,  w_cl, -0.018, 0.0),
        (7,  w_pl,  0.004, 0.0),
        (13, w_cr, -0.018, 0.0),
        (19, w_pr,  0.004, 0.0),
        (25, w_cl, -0.018, 0.0),
    ])

    sit_pose = {
        "Spine": (-2.0, 0, 0), "Chest": (1.5, 0, 0), "Neck": (0.5, 0, 0), "Head": (1.2, 0, 0),
        "Thigh.L": (-86.0, 0, 2.5), "Shin.L": (86.0, 0, 0), "Foot.L": (0.0, 0, 0),
        "Thigh.R": (-86.0, 0, -2.5), "Shin.R": (86.0, 0, 0), "Foot.R": (0.0, 0, 0),
        "UpperArm.L": (-24.0, 0,  arm_relax + 3.0), "LowerArm.L": (-36.0, 0, -5.0), "Hand.L": (0, 0, -6.0),
        "UpperArm.R": (-24.0, 0, -(arm_relax + 3.0)), "LowerArm.R": (-36.0, 0,  5.0), "Hand.R": (0, 0,  6.0),
    }
    mid_sit = {
        "Spine": (12.0, 0, 0), "Chest": (7.0, 0, 0), "Head": (-12.0, 0, 0),
        "Thigh.L": (-48.0, 0, 2.0), "Shin.L": (50.0, 0, 0), "Foot.L": (-3.0, 0, 0),
        "Thigh.R": (-48.0, 0, -2.0), "Shin.R": (50.0, 0, 0), "Foot.R": (-3.0, 0, 0),
        "UpperArm.L": (-16.0, 0,  arm_relax + 2.0), "LowerArm.L": (-24.0, 0, -3.0),
        "UpperArm.R": (-16.0, 0, -(arm_relax + 2.0)), "LowerArm.R": (-24.0, 0,  3.0),
    }
    _author_clip(arm, "sit_down", [
        (1,  i_a,      0.0,    0.0),
        (13, mid_sit, -0.090,  0.0),
        (25, sit_pose, SIT_DZ, 0.0),
    ])

    sit_b = dict(sit_pose)
    sit_b["Chest"] = (-0.5, 0, 0)
    sit_b["Head"] = (0.5, 0, 3.5)
    _author_clip(arm, "sitting", [
        (1,  sit_pose, SIT_DZ, 0.0),
        (25, sit_b,    SIT_DZ, 0.0),
        (49, sit_pose, SIT_DZ, 0.0),
    ])

    wv_a = {
        "Spine": (0.0, 0, -1.5), "Chest": (0.0, 0, -2.5), "Head": (-1.5, 0, 3.5),
        "UpperArm.L": (2.0, 0, arm_relax), "LowerArm.L": (-10.0, 0, la_relax),
        "UpperArm.R": (-34.0, 0.0, 62.0), "LowerArm.R": (-14.0, 0.0, 88.0), "Hand.R": (0, 0, 14.0),
        "Thigh.L": (-0.5, 0, 0.5), "Shin.L": (1.0, 0, 0), "Foot.L": (-0.5, 0, 0),
        "Thigh.R": (-0.5, 0, -0.5), "Shin.R": (1.0, 0, 0), "Foot.R": (-0.5, 0, 0),
    }
    wv_b = {
        "Spine": (0.0, 0, 1.5), "Chest": (0.0, 0, 2.5), "Head": (-1.5, 0, -3.0),
        "UpperArm.L": (2.0, 0, arm_relax + 1.0), "LowerArm.L": (-10.0, 0, la_relax),
        "UpperArm.R": (-38.0, 0.0, 54.0), "LowerArm.R": (-14.0, 0.0, 102.0), "Hand.R": (0, 0, -14.0),
        "Thigh.L": (-0.5, 0, 0.5), "Shin.L": (1.0, 0, 0), "Foot.L": (-0.5, 0, 0),
        "Thigh.R": (-0.5, 0, -0.5), "Shin.R": (1.0, 0, 0), "Foot.R": (-0.5, 0, 0),
    }
    _author_clip(arm, "wave", [
        (1,  wv_a, 0.0,   0.0),
        (9,  wv_b, 0.004, 0.0),
        (17, wv_a, 0.0,   0.0),
        (25, wv_b, 0.004, 0.0),
        (33, wv_a, 0.0,   0.0),
    ])

    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Export & Bright Clean Studio Renderer
# ---------------------------------------------------------------------------
def export_studio_glb(col, out_path, with_animations=True):
    """Export collection meshes + SharedRig with explicit custom normals and compact mobile size."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
    for o in col.objects:
        if o.type in ('ARMATURE', 'MESH'):
            o.select_set(True)
    if arm:
        bpy.context.view_layer.objects.active = arm
    kwargs = dict(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_normals=True,
        export_texcoords=False,
        export_skins=True,
        export_animations=with_animations,
        export_animation_mode='NLA_TRACKS',
        export_materials='EXPORT',
        export_lights=False,
        export_cameras=False,
        export_yup=True,
    )
    if with_animations:
        kwargs["export_frame_step"] = 2
    bpy.ops.export_scene.gltf(**kwargs)
    sz = os.path.getsize(out_path)
    print(f"[EXPORT] {out_path} ({sz:,} bytes)")
    return sz


def setup_studio_scene(bg_hex="#252C3A", samples=36):
    """Bright clean VRoid / Zepeto studio lighting with rich color fidelity."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'METAL')
        scene.cycles.device = 'GPU'
    except Exception:
        scene.cycles.device = 'CPU'

    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        pass
    scene.view_settings.exposure = 0.16

    col = get_col("StudioRender")
    if bpy.data.objects.get("StudioFloor") is None:
        mesh_f = bpy.data.meshes.new("StudioFloor")
        fl = bpy.data.objects.new("StudioFloor", mesh_f)
        col.objects.link(fl)
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=10.0)
        bm.to_mesh(mesh_f)
        bm.free()
        smooth_and_mat(fl, make_studio_mat("StudioFloorMat", bg_hex, roughness=0.90, spec=0.06, coat=0.0))

    world = bpy.data.worlds.get("StudioWorld") or bpy.data.worlds.new("StudioWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*srgb_hex(bg_hex), 1.0)
        bg.inputs["Strength"].default_value = 1.15

    def _area(name, loc, tgt, energy, size, color=(1.0, 1.0, 1.0)):
        if bpy.data.objects.get(name):
            return
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    _area("SKey",   ( 1.7, -2.5, 2.0), (0, 0, 0.56), 220.0, 2.8, (1.00, 0.97, 0.93))
    _area("SFill",  (-2.1, -2.1, 1.6), (0, 0, 0.56), 145.0, 3.2, (0.93, 0.96, 1.00))
    _area("SFront", ( 0.0, -2.6, 0.9), (0, 0, 0.72),  58.0, 2.4, (1.00, 0.98, 0.96))
    _area("SRim",   ( 0.0,  2.2, 2.2), (0, 0, 0.62), 140.0, 2.8, (0.95, 0.98, 1.00))

    cam = bpy.data.objects.get("SCam")
    if cam is None:
        cd = bpy.data.cameras.new("SCam")
        cam = bpy.data.objects.new("SCam", cd)
        col.objects.link(cam)
    scene.camera = cam
    return cam


def point_studio_cam(cam, loc, tgt, lens=60.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.02
    cam.data.clip_end = 50.0


def render_studio(out_path, width=512, height=512):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out_path
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[RENDER] {out_path} ({width}x{height})")
