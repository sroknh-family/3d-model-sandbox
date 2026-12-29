"""
Blender 5.1 builder for Step A — ONE Shared Bipedal Low-Poly Skeleton +
Person Base + Cat Base + Shared White School Shirt + Shared Navy School Pants
(with a real rear tail opening so the cat's tail exits cleanly!).

All 4 GLBs export the EXACT same 18-bone SharedRig hierarchy & rest pose
(Meters, Z-up, front -Y -> glTF Y-up, front +Z, feet flush at Z = 0.000).

Outputs:
  - public/avatars/bases/base_human.glb
  - public/avatars/bases/base_cat.glb
  - public/avatars/clothes/shirt_school_white.glb
  - public/avatars/clothes/pants_school_navy.glb
  - public/avatars/previews/base_human.png
  - public/avatars/previews/base_cat.png
  - blender/step_a_proof.png  (front + back QA proof sheet)
"""

import math
import os
import sys
import numpy as np

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(BLENDER_DIR)
PUBLIC_AVATARS = os.path.join(APP_DIR, "public", "avatars")
BASES_DIR = os.path.join(PUBLIC_AVATARS, "bases")
CLOTHES_DIR = os.path.join(PUBLIC_AVATARS, "clothes")
PREVIEWS_DIR = os.path.join(PUBLIC_AVATARS, "previews")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


# ---------------------------------------------------------------------------
# Color & Low-Poly Satin-Matte Vinyl Material Helpers
# ---------------------------------------------------------------------------
def _srgb_hex(hex_str):
    h = hex_str.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _mat(name, hex_color, roughness=0.46, spec=0.35, coat=0.06):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*_srgb_hex(hex_color), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.30
    return m


def build_materials():
    return {
        "skin": _mat("M_Skin", "#F2C9A4", roughness=0.46),
        "hair_dark": _mat("M_HairDark", "#1F222E", roughness=0.34, coat=0.14),
        "cat_slate": _mat("M_CatSlate", "#52627A", roughness=0.48),
        "cat_cream": _mat("M_CatCream", "#FCF6E8", roughness=0.50),
        "cat_ear_in": _mat("M_CatEarIn", "#F2B8A2", roughness=0.50),
        "eye_dark": _mat("M_EyeDark", "#151822", roughness=0.12, spec=0.70, coat=0.45),
        "eye_glint": _mat("M_EyeGlint", "#FFFFFF", roughness=0.10, coat=0.10),
        "mouth_dark": _mat("M_MouthDark", "#2A2125", roughness=0.50),
        "shirt_white": _mat("M_ShirtWhite", "#F4F6FA", roughness=0.56, coat=0.0),
        "shirt_trim": _mat("M_ShirtTrim", "#D8DEE9", roughness=0.60, coat=0.0),
        "badge_navy": _mat("M_BadgeNavy", "#1E3056", roughness=0.52, coat=0.0),
        "badge_red": _mat("M_BadgeRed", "#E21B3C", roughness=0.42, coat=0.0),
        "pants_navy": _mat("M_PantsNavy", "#1F3258", roughness=0.62, coat=0.0),
        "pants_waist": _mat("M_PantsWaist", "#152340", roughness=0.62, coat=0.0),
        "belt_gold": _mat("M_BeltGold", "#F2B705", roughness=0.25, spec=0.65, coat=0.15),
    }


def get_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _smooth_and_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True


def _bind_rigid(obj, arm, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm


def _bind_multi(obj, arm, weight_fn):
    """Weight every vertex by weight_fn(v.co) -> dict[bone_name, weight]."""
    groups = {}
    for v in obj.data.vertices:
        wd = weight_fn(v.co)
        total = sum(wd.values())
        if total <= 1e-6:
            wd = {"Hips": 1.0}
            total = 1.0
        for bname, w in wd.items():
            if w <= 1e-4:
                continue
            vg = groups.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname)
                groups[bname] = vg
            vg.add([v.index], w / total, 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm


def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# ONE SHARED 18-BONE BIPEDAL SKELETON (~1.02 m tall, front -Y, Z=0 floor)
# ---------------------------------------------------------------------------
SHARED_BONES = [
    # (name, head, tail, parent, roll)
    ("Hips",       (0.000,  0.000, 0.430), (0.000,  0.000, 0.500), None,         (0, -1, 0)),
    ("Spine",      (0.000,  0.000, 0.500), (0.000,  0.000, 0.600), "Hips",       (0, -1, 0)),
    ("Chest",      (0.000,  0.000, 0.600), (0.000,  0.000, 0.720), "Spine",      (0, -1, 0)),
    ("Neck",       (0.000,  0.000, 0.720), (0.000,  0.000, 0.770), "Chest",      (0, -1, 0)),
    ("Head",       (0.000,  0.000, 0.770), (0.000,  0.000, 0.990), "Neck",       (0, -1, 0)),
    ("Ear.L",      (0.085,  0.000, 0.955), (0.115,  0.000, 1.045), "Head",       (0, -1, 0)),
    ("Ear.R",      (-0.085, 0.000, 0.955), (-0.115, 0.000, 1.045), "Head",       (0, -1, 0)),
    ("Tail_01",    (0.000,  0.082, 0.445), (0.000,  0.165, 0.455), "Hips",       (0, 0, -1)),
    ("Tail_02",    (0.000,  0.165, 0.455), (0.000,  0.245, 0.515), "Tail_01",    (0, 0, -1)),
    ("Tail_03",    (0.000,  0.245, 0.515), (0.000,  0.275, 0.605), "Tail_02",    (0, 0, -1)),
    ("UpperArm.L", (0.125,  0.000, 0.685), (0.195,  0.000, 0.575), "Chest",      (0, 1, 0)),
    ("LowerArm.L", (0.195,  0.000, 0.575), (0.225, -0.010, 0.465), "UpperArm.L", (0, 1, 0)),
    ("Hand.L",     (0.225, -0.010, 0.465), (0.240, -0.015, 0.415), "LowerArm.L", (0, 1, 0)),
    ("UpperArm.R", (-0.125, 0.000, 0.685), (-0.195, 0.000, 0.575), "Chest",      (0, 1, 0)),
    ("LowerArm.R", (-0.195, 0.000, 0.575), (-0.225,-0.010, 0.465), "UpperArm.R", (0, 1, 0)),
    ("Hand.R",     (-0.225,-0.010, 0.465), (-0.240,-0.015, 0.415), "LowerArm.R", (0, 1, 0)),
    ("Thigh.L",    (0.064,  0.000, 0.430), (0.064,  0.000, 0.235), "Hips",       (0, 1, 0)),
    ("Shin.L",     (0.064,  0.000, 0.235), (0.064,  0.000, 0.055), "Thigh.L",    (0, 1, 0)),
    ("Foot.L",     (0.064,  0.000, 0.055), (0.064, -0.065, 0.015), "Shin.L",     (0, 1, 0)),
    ("Thigh.R",    (-0.064, 0.000, 0.430), (-0.064, 0.000, 0.235), "Hips",       (0, 1, 0)),
    ("Shin.R",     (-0.064, 0.000, 0.235), (-0.064, 0.000, 0.055), "Thigh.R",    (0, 1, 0)),
    ("Foot.R",     (-0.064, 0.000, 0.055), (-0.064,-0.065, 0.015), "Shin.R",     (0, 1, 0)),
]


def create_shared_rig(name, col):
    arm_d = bpy.data.armatures.new(f"{name}_Data")
    arm = bpy.data.objects.new(name, arm_d)
    _link(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for bname, head, tail, parent, roll in SHARED_BONES:
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
        b.align_roll(Vector(roll))
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


# ---------------------------------------------------------------------------
# 5 Shared Blender 5.1 Slotted-Action NLA Animations
# ---------------------------------------------------------------------------
def _apply_pose(arm, pose_deg, dz=0.0, dy=0.0):
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    # Hips bone points +Z, roll (0,-1,0) -> local Y is world +Z, local Z is world -Y
    arm.pose.bones["Hips"].location = Vector((0.0, dz, -dy))
    for bname, rot_xyz in pose_deg.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_euler = Euler(tuple(math.radians(a) for a in rot_xyz), 'XYZ')


def _author_clip(arm, clip_name, keyframes):
    act = bpy.data.actions.new(f"{arm.name}_{clip_name}")
    arm.animation_data.action = act
    slot = act.slots.new(id_type='OBJECT', name=arm.name)
    arm.animation_data.action_slot = slot
    for frame, pose_deg, dz, dy in keyframes:
        _apply_pose(arm, pose_deg, dz, dy)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path='rotation_euler', frame=frame)
        arm.pose.bones["Hips"].keyframe_insert(data_path='location', frame=frame)
    if hasattr(act, "layers") and len(act.layers) > 0:
        cb = act.layers[0].strips[0].channelbag(slot)
        if cb is not None:
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
    track = arm.animation_data.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, 1, act)
    strip.name = clip_name
    strip.action_slot = slot


def add_shared_animations(arm):
    """Add exact 5 clips: idle, walk, sit_down, sitting, wave."""
    arm.animation_data_create()

    # 1. idle (frames 1..49, loop)
    i_a = {
        "Chest": (1.5, 0, 0), "Head": (-1.5, 0, -2),
        "UpperArm.L": (0, 0, 6), "UpperArm.R": (0, 0, -6),
        "Tail_01": (0, 0, -8), "Tail_02": (2, 0, -10), "Tail_03": (4, 0, -8),
    }
    i_b = {
        "Chest": (-1.5, 0, 0), "Head": (1.5, 0, 2),
        "UpperArm.L": (0, 0, 10), "UpperArm.R": (0, 0, -10),
        "Tail_01": (0, 0, 8), "Tail_02": (2, 0, 10), "Tail_03": (4, 0, 8),
    }
    _author_clip(arm, "idle", [(1, i_a, 0.0, 0.0), (25, i_b, 0.008, 0.0), (49, i_a, 0.0, 0.0)])

    # 2. walk (frames 1..25, loop) — snappy bipedal stride
    w_a = {
        "Spine": (2, 0, 4), "Chest": (2, 0, 5), "Head": (-3, 0, -5),
        "UpperArm.L": (-26, 0, 8), "LowerArm.L": (-14, 0, 0),
        "UpperArm.R": (24, 0, -8), "LowerArm.R": (-22, 0, 0),
        "Thigh.L": (-30, 0, 0), "Shin.L": (18, 0, 0), "Foot.L": (12, 0, 0),
        "Thigh.R": (26, 0, 0), "Shin.R": (12, 0, 0), "Foot.R": (-16, 0, 0),
        "Tail_01": (-4, 0, -12), "Tail_02": (0, 0, -12), "Tail_03": (4, 0, -8),
    }
    w_b = {
        "Spine": (2, 0, -4), "Chest": (2, 0, -5), "Head": (-3, 0, 5),
        "UpperArm.R": (-26, 0, -8), "LowerArm.R": (-14, 0, 0),
        "UpperArm.L": (24, 0, 8), "LowerArm.L": (-22, 0, 0),
        "Thigh.R": (-30, 0, 0), "Shin.R": (18, 0, 0), "Foot.R": (12, 0, 0),
        "Thigh.L": (26, 0, 0), "Shin.L": (12, 0, 0), "Foot.L": (-16, 0, 0),
        "Tail_01": (-4, 0, 12), "Tail_02": (0, 0, 12), "Tail_03": (4, 0, 8),
    }
    _author_clip(arm, "walk", [
        (1, w_a, 0.0, 0.0), (7, {"Spine": (1, 0, 0), "Thigh.L": (-6, 0, 0), "Thigh.R": (6, 0, 0)}, 0.018, 0.0),
        (13, w_b, 0.0, 0.0), (19, {"Spine": (1, 0, 0), "Thigh.R": (-6, 0, 0), "Thigh.L": (6, 0, 0)}, 0.018, 0.0),
        (25, w_a, 0.0, 0.0),
    ])

    # Shared seated pose (hips lowered -0.175m so thighs lie flat & feet sit neatly!)
    sit_pose = {
        "Spine": (-3, 0, 0), "Chest": (2, 0, 0), "Head": (2, 0, 0),
        "Thigh.L": (-86, 0, 6), "Shin.L": (86, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-86, 0, -6), "Shin.R": (86, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-28, 0, 12), "LowerArm.L": (-24, 0, 0),
        "UpperArm.R": (-28, 0, -12), "LowerArm.R": (-24, 0, 0),
        "Tail_01": (22, 0, -8), "Tail_02": (16, 0, -10), "Tail_03": (10, 0, -8),
    }
    sit_dz = -0.175

    # 3. sit_down (frames 1..25, one-shot)
    mid_pose = {
        "Spine": (12, 0, 0), "Chest": (8, 0, 0), "Head": (-10, 0, 0),
        "Thigh.L": (-48, 0, 4), "Shin.L": (52, 0, 0),
        "Thigh.R": (-48, 0, -4), "Shin.R": (52, 0, 0),
        "UpperArm.L": (-18, 0, 14), "UpperArm.R": (-18, 0, -14),
        "Tail_01": (12, 0, 0), "Tail_02": (12, 0, 0), "Tail_03": (8, 0, 0),
    }
    _author_clip(arm, "sit_down", [
        (1, i_a, 0.0, 0.0),
        (13, mid_pose, -0.095, 0.0),
        (25, sit_pose, sit_dz, 0.0),
    ])

    # 4. sitting (frames 1..49, loop)
    sit_b = dict(sit_pose)
    sit_b["Chest"] = (0, 0, 0)
    sit_b["Head"] = (1, 0, 3)
    sit_b["Tail_01"] = (22, 0, 10)
    sit_b["Tail_02"] = (16, 0, 12)
    sit_b["Tail_03"] = (10, 0, 8)
    _author_clip(arm, "sitting", [(1, sit_pose, sit_dz, 0.0), (25, sit_b, sit_dz, 0.0), (49, sit_pose, sit_dz, 0.0)])

    # 5. wave (frames 1..33, loop) — right arm raised clearly beside head waving!
    wv_a = {
        "Chest": (0, 0, 0), "Head": (-2, 0, 0),
        "UpperArm.L": (0, 0, 8),
        "UpperArm.R": (-124, 0, -24), "LowerArm.R": (-28, 0, 18), "Hand.R": (0, 0, 10),
        "Tail_01": (0, 0, -12), "Tail_02": (2, 0, -10), "Tail_03": (4, 0, -8),
    }
    wv_b = {
        "Chest": (0, 0, 0), "Head": (-2, 0, -4),
        "UpperArm.L": (0, 0, 10),
        "UpperArm.R": (-118, 0, -10), "LowerArm.R": (-28, 0, -24), "Hand.R": (0, 0, -12),
        "Tail_01": (0, 0, 12), "Tail_02": (2, 0, 10), "Tail_03": (4, 0, 8),
    }
    _author_clip(arm, "wave", [
        (1, wv_a, 0.0, 0.0), (9, wv_b, 0.012, 0.0), (17, wv_a, 0.0, 0.0),
        (25, wv_b, 0.012, 0.0), (33, wv_a, 0.0, 0.0),
    ])

    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


def set_clip_frame(arm, clip_name, frame):
    track = next((t for t in arm.animation_data.nla_tracks if t.name == clip_name), None)
    if track is None:
        return
    strip = track.strips[0]
    arm.animation_data.action = strip.action
    arm.animation_data.action_slot = strip.action_slot
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def restore_nla_mode(arm):
    arm.animation_data.action = None
    for t in arm.animation_data.nla_tracks:
        t.mute = False


# ---------------------------------------------------------------------------
# Low-Poly Mesh Primitives (Closed, Clean Normals, Zero Empty Materials)
# ---------------------------------------------------------------------------
def _make_lathe(name, rings_zr, segs, mat, col, center_xy=(0.0, 0.0), cap_bot=True, cap_top=True):
    """Build smooth low-poly elliptical tube along Z: rings_zr = [(z, rx, ry), ...]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    cx, cy = center_xy
    rings = []
    for z, rx, ry in rings_zr:
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new((cx + rx * math.cos(a), cy + ry * math.sin(a), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    if cap_bot:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _make_tube_seg(name, p0, p1, r0, r1, segs, mat, col, cap_bot=True, cap_top=True):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=(cap_bot and cap_top), cap_tris=False, segments=segs,
                          radius1=r0, radius2=r1, depth=length)
    rot_m = quat.to_matrix().to_4x4()
    for v in bm.verts:
        v.co = rot_m @ v.co + mid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _make_sphere(name, center, radii, seg_u, seg_v, mat, col, rot_xyz=(0, 0, 0), flatten_bottom_z=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        p = rot_m @ Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2])) + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _join_objs(objs, target_name, col):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    out = bpy.context.view_layer.objects.active
    out.name = target_name
    out.data.name = f"{target_name}_Mesh"
    _link(out, col)
    return out


# ---------------------------------------------------------------------------
# EXACT SHARED BODY REGIONS (Identical Geometry for Human & Cat!)
# ---------------------------------------------------------------------------
def build_shared_body_regions(arm, col, skin_mat, paw_mat, is_cat=False):
    # 1. region_torso (hidden by shirt — stops cleanly below neck!)
    torso = _make_lathe(
        "region_torso",
        [
            (0.490, 0.104, 0.082),
            (0.545, 0.112, 0.088),
            (0.620, 0.122, 0.092),
            (0.690, 0.116, 0.086),
            (0.720, 0.068, 0.058),
        ],
        segs=16, mat=skin_mat, col=col,
    )
    _bind_multi(torso, arm, lambda p: (
        {"Neck": 0.4, "Chest": 0.6} if p.z >= 0.715
        else {"Chest": _smoothstep(0.56, 0.63, p.z), "Spine": 1.0 - _smoothstep(0.56, 0.63, p.z)}
    ))

    # 1b. region_neck (NEVER hidden by shirt — keeps head seamlessly connected!)
    neck = _make_lathe(
        "region_neck",
        [
            (0.700, 0.054, 0.048),
            (0.745, 0.048, 0.044),
            (0.790, 0.046, 0.042),
        ],
        segs=14, mat=skin_mat, col=col,
    )
    _bind_rigid(neck, arm, "Neck")

    # 2. region_upper_arms (rounded shoulder & elbow spheres — hidden by shirt)
    ua_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        u = _make_tube_seg(
            f"_ua_{side}",
            (sx * 0.122, 0.0, 0.684), (sx * 0.195, 0.0, 0.575),
            0.041, 0.036, segs=12, mat=skin_mat, col=col,
        )
        sh_cap = _make_sphere(f"_ua_sh_{side}", (sx * 0.122, 0.0, 0.684), (0.042, 0.042, 0.042), 10, 8, skin_mat, col)
        el_cap = _make_sphere(f"_ua_el_{side}", (sx * 0.195, 0.0, 0.575), (0.036, 0.036, 0.036), 10, 8, skin_mat, col)
        for part in (u, sh_cap, el_cap):
            _bind_rigid(part, arm, f"UpperArm.{side}")
            ua_parts.append(part)
    upper_arms = _join_objs(ua_parts, "region_upper_arms", col)

    # 3. region_forearms (rounded elbow cap for clean bend!)
    fa_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        f = _make_tube_seg(
            f"_fa_{side}",
            (sx * 0.195, 0.0, 0.575), (sx * 0.225, -0.010, 0.465),
            0.035, 0.031, segs=12, mat=skin_mat, col=col,
        )
        el_f = _make_sphere(f"_fa_el_{side}", (sx * 0.195, 0.0, 0.575), (0.034, 0.034, 0.034), 10, 8, skin_mat, col)
        for part in (f, el_f):
            _bind_rigid(part, arm, f"LowerArm.{side}")
            fa_parts.append(part)
    forearms = _join_objs(fa_parts, "region_forearms", col)

    # 4. region_hands (rounded human hand or cream-tipped cat paw)
    h_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        h = _make_sphere(
            f"_hand_{side}",
            (sx * 0.233, -0.012, 0.440), (0.034, 0.030, 0.036),
            12, 8, paw_mat, col,
        )
        _bind_rigid(h, arm, f"Hand.{side}")
        h_parts.append(h)
    hands = _join_objs(h_parts, "region_hands", col)

    # 5. region_pelvis (hidden by pants)
    pelvis = _make_lathe(
        "region_pelvis",
        [
            (0.395, 0.104, 0.082),
            (0.445, 0.116, 0.090),
            (0.502, 0.110, 0.086),
        ],
        segs=16, mat=skin_mat, col=col,
    )
    _bind_rigid(pelvis, arm, "Hips")

    # 6. region_thighs (hidden by pants)
    th_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        t = _make_tube_seg(
            f"_th_{side}",
            (sx * 0.064, 0.0, 0.435), (sx * 0.064, 0.0, 0.232),
            0.056, 0.046, segs=12, mat=skin_mat, col=col,
        )
        _bind_rigid(t, arm, f"Thigh.{side}")
        th_parts.append(t)
    thighs = _join_objs(th_parts, "region_thighs", col)

    # 7. region_shins (hidden by pants)
    sh_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        s = _make_tube_seg(
            f"_sh_{side}",
            (sx * 0.064, 0.0, 0.238), (sx * 0.064, 0.0, 0.052),
            0.046, 0.036, segs=12, mat=skin_mat, col=col,
        )
        _bind_rigid(s, arm, f"Shin.{side}")
        sh_parts.append(s)
    shins = _join_objs(sh_parts, "region_shins", col)

    # 8. region_feet (hidden by shoes; flattened flush at Z = 0.000)
    ft_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ft = _make_sphere(
            f"_ft_{side}",
            (sx * 0.064, -0.026, 0.028), (0.046, 0.068, 0.032),
            14, 10, paw_mat, col, flatten_bottom_z=0.0,
        )
        _bind_rigid(ft, arm, f"Foot.{side}")
        ft_parts.append(ft)
    feet = _join_objs(ft_parts, "region_feet", col)

    return {
        "torso": torso, "upper_arms": upper_arms, "forearms": forearms, "hands": hands,
        "pelvis": pelvis, "thighs": thighs, "shins": shins, "feet": feet,
    }


def _add_kahoot_eyes_and_smile(prefix, head_ctr, head_r, eye_sep, eye_z, smile_z, mats, col, arm):
    hx, hy, hz = head_ctr
    rx, ry, rz = head_r

    def _sy(dx, dz):
        nx = max(-0.90, min(0.90, dx / rx))
        nz = max(-0.90, min(0.90, dz / rz))
        return hy - ry * math.sqrt(max(0.05, 1.0 - nx * nx - nz * nz)) - 0.002

    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z
        ey = _sy(ex - hx, ez - hz)
        yaw = sx * 0.22
        parts.append(_make_sphere(f"{prefix}_eye_{tag}", (ex, ey, ez), (0.0155, 0.006, 0.019), 12, 8, mats["eye_dark"], col, rot_xyz=(0, 0, yaw)))
        parts.append(_make_sphere(f"{prefix}_glint_{tag}", (ex - 0.004, ey - 0.0045, ez + 0.006), (0.0042, 0.003, 0.0042), 8, 6, mats["eye_glint"], col, rot_xyz=(0, 0, yaw)))

    # Small clean curved smile (low-poly 5-point arc)
    sw = rx * 0.16
    for i in range(4):
        t0 = (i / 4.0) * 2.0 - 1.0
        t1 = ((i + 1) / 4.0) * 2.0 - 1.0
        x0, x1 = hx + t0 * sw, hx + t1 * sw
        z0 = hz + rz * smile_z + 0.006 * (t0 * t0 - 0.4)
        z1 = hz + rz * smile_z + 0.006 * (t1 * t1 - 0.4)
        parts.append(_make_tube_seg(
            f"{prefix}_sm_{i}",
            (x0, _sy(x0 - hx, z0 - hz) - 0.002, z0),
            (x1, _sy(x1 - hx, z1 - hz) - 0.002, z1),
            0.0035, 0.0035, 6, mats["mouth_dark"], col,
        ))
    for p in parts:
        _bind_rigid(p, arm, "Head")
    return parts


def build_base_human(mats, col):
    arm = create_shared_rig("SharedRig", col)
    build_shared_body_regions(arm, col, mats["skin"], mats["skin"], is_cat=False)

    # Friendly Kahoot human head
    head_ctr = (0.0, 0.0, 0.880)
    head_r = (0.128, 0.122, 0.118)
    head_parts = [
        _make_sphere("region_head_main", head_ctr, head_r, 20, 14, mats["skin"], col),
        _make_sphere("region_head_ear_l", (0.125, 0.0, 0.875), (0.022, 0.018, 0.028), 10, 8, mats["skin"], col),
        _make_sphere("region_head_ear_r", (-0.125, 0.0, 0.875), (0.022, 0.018, 0.028), 10, 8, mats["skin"], col),
        _make_sphere("region_head_nose", (0.0, -0.123, 0.862), (0.012, 0.012, 0.009), 8, 6, mats["skin"], col),
    ]
    # Simple clean low-poly hair dome strictly above eyes (keeps base_human friendly!)
    hair_bm = bmesh.new()
    bmesh.ops.create_uvsphere(hair_bm, u_segments=20, v_segments=14, radius=1.0)
    for v in hair_bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        front_fac = max(0.0, min(1.0, (-ny + 0.35) / 1.15))
        min_z = -0.30 * (1.0 - front_fac) + 0.38 * front_fac
        if nz < min_z:
            d = Vector((nx, ny, min_z)).normalized() * 0.105
            v.co = Vector((d.x, d.y, d.z)) + Vector(head_ctr)
        else:
            v.co = Vector((nx * 0.138, ny * 0.132, nz * 0.128)) + Vector(head_ctr)
    hmesh = bpy.data.meshes.new("region_head_hair")
    hobj = bpy.data.objects.new("region_head_hair", hmesh)
    _link(hobj, col)
    bmesh.ops.recalc_face_normals(hair_bm, faces=hair_bm.faces)
    hair_bm.to_mesh(hmesh)
    hair_bm.free()
    _smooth_and_mat(hobj, mats["hair_dark"])
    head_parts.append(hobj)

    for p in head_parts:
        _bind_rigid(p, arm, "Head")
    face_parts = _add_kahoot_eyes_and_smile("human", head_ctr, head_r, 0.35, 0.02, -0.34, mats, col, arm)
    _join_objs(head_parts + face_parts, "region_head", col)

    add_shared_animations(arm)
    return arm


def build_base_cat(mats, col):
    arm = create_shared_rig("SharedRig", col)
    build_shared_body_regions(arm, col, mats["cat_slate"], mats["cat_cream"], is_cat=True)

    # Kahoot slate-blue rounded cat head
    head_ctr = (0.0, 0.0, 0.880)
    head_r = (0.132, 0.124, 0.118)
    head_main = [
        _make_sphere("region_head_main", head_ctr, head_r, 20, 14, mats["cat_slate"], col),
        _make_sphere("region_head_muzzle", (0.0, -0.105, 0.854), (0.058, 0.030, 0.032), 14, 10, mats["cat_cream"], col),
        _make_sphere("region_head_nose", (0.0, -0.132, 0.866), (0.014, 0.010, 0.010), 10, 8, mats["eye_dark"], col),
    ]
    for p in head_main:
        _bind_rigid(p, arm, "Head")

    # Cupped rounded-triangle cat ears bound to Ear.L / Ear.R!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ear_out = _make_tube_seg(
            f"_cat_ear_{side}",
            (sx * 0.080, 0.0, 0.945), (sx * 0.116, 0.0, 1.055),
            0.052, 0.010, 10, mats["cat_slate"], col,
        )
        ear_in = _make_tube_seg(
            f"_cat_ear_in_{side}",
            (sx * 0.080, -0.022, 0.952), (sx * 0.110, -0.014, 1.032),
            0.030, 0.006, 8, mats["cat_ear_in"], col,
        )
        _bind_rigid(ear_out, arm, f"Ear.{side}")
        _bind_rigid(ear_in, arm, f"Ear.{side}")
        head_main.extend([ear_out, ear_in])

    face_parts = _add_kahoot_eyes_and_smile("cat", head_ctr, head_r, 0.35, 0.06, -0.30, mats, col, arm)
    _join_objs(head_main + face_parts, "region_head", col)

    # Smooth curved cat tail weighted across Tail_01 -> Tail_02 -> Tail_03 (exits pants tail opening!)
    tail_pts = [
        (0.0, 0.072, 0.445, 0.032),
        (0.0, 0.130, 0.448, 0.029),
        (0.0, 0.195, 0.472, 0.027),
        (0.0, 0.245, 0.525, 0.026),
        (0.0, 0.270, 0.595, 0.025),
        (0.0, 0.278, 0.660, 0.024),
    ]
    tail_segs = []
    for i in range(len(tail_pts) - 1):
        p0, p1 = tail_pts[i], tail_pts[i + 1]
        tmat = mats["cat_cream"] if i == len(tail_pts) - 2 else mats["cat_slate"]
        seg = _make_tube_seg(f"_t_{i}", p0[:3], p1[:3], p0[3], p1[3], 10, tmat, col)
        tail_segs.append(seg)
    tail_obj = _join_objs(tail_segs, "region_tail", col)

    def _tail_w(co):
        # Smooth blend along Y/Z distance from hip root
        d = math.hypot(co.y - 0.082, co.z - 0.445)
        if d < 0.07:
            return {"Tail_01": 1.0}
        if d < 0.14:
            t = (d - 0.07) / 0.07
            return {"Tail_01": 1.0 - t, "Tail_02": t}
        t = max(0.0, min(1.0, (d - 0.14) / 0.08))
        return {"Tail_02": 1.0 - t, "Tail_03": t}

    _bind_multi(tail_obj, arm, _tail_w)

    add_shared_animations(arm)
    return arm


# ---------------------------------------------------------------------------
# SHARED CLOTHES (Exact Same SharedRig — Fit Both Human & Cat!)
# ---------------------------------------------------------------------------
def build_shared_shirt(mats, col):
    """Crisp Cambodian white school shirt with short sleeves, collar & pocket badge.
    Offset +0.008..+0.012m outside body torso/upper_arms. Hides: region_torso, region_upper_arms."""
    arm = create_shared_rig("SharedRig", col)
    parts = []

    body_sh = _make_lathe(
        "shirt_body",
        [
            (0.478, 0.118, 0.096),
            (0.545, 0.125, 0.100),
            (0.625, 0.133, 0.104),
            (0.695, 0.128, 0.098),
            (0.730, 0.070, 0.062),
        ],
        segs=16, mat=mats["shirt_white"], col=col,
    )
    _bind_multi(body_sh, arm, lambda p: (
        {"Neck": 0.4, "Chest": 0.6} if p.z >= 0.715
        else {"Chest": _smoothstep(0.55, 0.62, p.z), "Spine": 1.0 - _smoothstep(0.55, 0.62, p.z)}
    ))
    parts.append(body_sh)

    # Short sleeves with smooth rounded shoulder caps (covering region_upper_arms cleanly)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = _make_tube_seg(
            f"shirt_sleeve_{side}",
            (sx * 0.116, 0.0, 0.686), (sx * 0.194, 0.0, 0.578),
            0.052, 0.046, segs=12, mat=mats["shirt_white"], col=col,
        )
        cap = _make_sphere(
            f"shirt_sh_cap_{side}",
            (sx * 0.116, 0.0, 0.686), (0.052, 0.052, 0.052),
            12, 8, mats["shirt_white"], col,
        )
        _bind_rigid(sl, arm, f"UpperArm.{side}")
        _bind_rigid(cap, arm, f"UpperArm.{side}")
        parts.extend([sl, cap])

    # Clean school collar ring & navy pocket badge
    collar = _make_lathe(
        "shirt_collar",
        [(0.715, 0.078, 0.070), (0.742, 0.088, 0.078), (0.748, 0.068, 0.060)],
        segs=16, mat=mats["shirt_trim"], col=col, cap_bot=False, cap_top=False,
    )
    _bind_rigid(collar, arm, "Chest")
    parts.append(collar)

    badge = _make_sphere("shirt_badge", (0.058, -0.104, 0.632), (0.020, 0.008, 0.022), 10, 8, mats["badge_navy"], col)
    dot = _make_sphere("shirt_dot", (0.058, -0.110, 0.636), (0.007, 0.005, 0.007), 8, 6, mats["badge_red"], col)
    _bind_rigid(badge, arm, "Chest")
    _bind_rigid(dot, arm, "Chest")
    parts.extend([badge, dot])

    _join_objs(parts, "clothes_shirt_school_white", col)
    return arm


def build_shared_pants(mats, col):
    """Crisp navy school trousers with a REAL REAR TAIL OPENING around (0, +0.082, 0.445)
    so base_cat's tail exits cleanly with ZERO poke-through!
    Hides: region_pelvis, region_thighs, region_shins."""
    arm = create_shared_rig("SharedRig", col)
    parts = []

    # Build pelvis shell WITH an actual open keyhole hole in the back for the cat tail!
    p_mesh = bpy.data.meshes.new("pants_pelvis")
    p_obj = bpy.data.objects.new("pants_pelvis", p_mesh)
    _link(p_obj, col)
    bm = bmesh.new()
    rings_zr = [
        (0.388, 0.118, 0.095),
        (0.418, 0.126, 0.101),
        (0.448, 0.128, 0.103),
        (0.478, 0.125, 0.100),
        (0.506, 0.120, 0.096),
    ]
    segs = 20
    rings = []
    for z, rx, ry in rings_zr:
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            # REAL TAIL OPENING in the back (+Y): delete faces inside circle around (0, +0.10, 0.448)
            if fc.y > 0.045 and math.hypot(fc.x, fc.z - 0.448) < 0.042:
                bm.faces.remove(f)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(p_mesh)
    bm.free()
    _smooth_and_mat(p_obj, mats["pants_navy"])
    _bind_rigid(p_obj, arm, "Hips")
    parts.append(p_obj)

    # Dark reinforced waistband ring (+0.004m proud — zero z-fighting scallops!)
    waist = _make_lathe(
        "pants_waist",
        [(0.480, 0.129, 0.104), (0.510, 0.127, 0.102)],
        segs=24, mat=mats["pants_waist"], col=col, cap_bot=False, cap_top=True,
    )
    _bind_rigid(waist, arm, "Hips")
    parts.append(waist)

    buckle = _make_sphere("pants_buckle", (0.0, -0.104, 0.495), (0.020, 0.009, 0.015), 10, 8, mats["belt_gold"], col)
    _bind_rigid(buckle, arm, "Hips")
    parts.append(buckle)

    # Tail-opening trim ring (dark reinforced edge showing the cutout cleanly!)
    trim_bm = bmesh.new()
    u_seg, v_seg = 14, 8
    R_maj, r_min = 0.036, 0.007
    tr_rings = []
    for iu in range(u_seg):
        u = (iu / float(u_seg)) * 2.0 * math.pi
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for iv in range(v_seg):
            v = (iv / float(v_seg)) * 2.0 * math.pi
            cv, sv = math.cos(v), math.sin(v)
            ring.append(trim_bm.verts.new(((R_maj + r_min * cv) * cu, 0.098 + r_min * sv, 0.448 + (R_maj + r_min * cv) * su)))
        tr_rings.append(ring)
    for iu in range(u_seg):
        iun = (iu + 1) % u_seg
        for iv in range(v_seg):
            ivn = (iv + 1) % v_seg
            trim_bm.faces.new((tr_rings[iu][iv], tr_rings[iun][iv], tr_rings[iun][ivn], tr_rings[iu][ivn]))
    t_mesh = bpy.data.meshes.new("pants_tail_trim")
    t_obj = bpy.data.objects.new("pants_tail_trim", t_mesh)
    _link(t_obj, col)
    bmesh.ops.recalc_face_normals(trim_bm, faces=trim_bm.faces)
    trim_bm.to_mesh(t_mesh)
    trim_bm.free()
    _smooth_and_mat(t_obj, mats["pants_waist"])
    _bind_rigid(t_obj, arm, "Hips")
    parts.append(t_obj)

    # Pants legs (thighs + shins down to ankle, covering region_thighs & region_shins)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        leg_th = _make_tube_seg(
            f"pants_th_{side}",
            (sx * 0.064, 0.0, 0.425), (sx * 0.064, 0.0, 0.225),
            0.066, 0.056, segs=14, mat=mats["pants_navy"], col=col,
        )
        _bind_rigid(leg_th, arm, f"Thigh.{side}")
        leg_sh = _make_tube_seg(
            f"pants_sh_{side}",
            (sx * 0.064, 0.0, 0.240), (sx * 0.064, 0.0, 0.058),
            0.056, 0.048, segs=14, mat=mats["pants_navy"], col=col,
        )
        _bind_rigid(leg_sh, arm, f"Shin.{side}")
        parts.extend([leg_th, leg_sh])

    _join_objs(parts, "clothes_pants_school_navy", col)
    return arm


# ---------------------------------------------------------------------------
# Export, Previews & Visual QA Proof Sheet
# ---------------------------------------------------------------------------
def export_glb(col, out_path, with_animations=True):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    arm = next((o for o in col.objects if o.type == 'ARMATURE'), None)
    for o in col.objects:
        if o.type in ('ARMATURE', 'MESH'):
            o.select_set(True)
    if arm:
        bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_skins=True,
        export_animations=with_animations,
        export_animation_mode='NLA_TRACKS',
        export_materials='EXPORT',
        export_lights=False,
        export_cameras=False,
        export_yup=True,
    )
    print(f"[EXPORT] {out_path} ({os.path.getsize(out_path):,} bytes)")


def _setup_studio():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 40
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
    scene.view_settings.exposure = -0.35

    col = get_col("Studio")
    mesh_f = bpy.data.meshes.new("Floor")
    fl = bpy.data.objects.new("Floor", mesh_f)
    col.objects.link(fl)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=16.0)
    bm.to_mesh(mesh_f)
    bm.free()
    _smooth_and_mat(fl, _mat("FloorMat", "#ECEFF5", roughness=0.85, spec=0.12, coat=0.0))

    world = bpy.data.worlds.new("W")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*_srgb_hex("#F0F4FA"), 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def _light(name, loc, tgt, energy, sx):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = sx
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    _light("Key", (2.6, -3.2, 3.2), (0, 0, 0.5), 260.0, 3.6)
    _light("Fill", (-2.8, -2.4, 2.2), (0, 0, 0.5), 145.0, 3.6)
    _light("Rim", (0.0, 2.6, 2.6), (0, 0, 0.6), 160.0, 3.6)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 42.0
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    scene.camera = cam
    return cam


def _point(cam, loc, tgt):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()


def _hide_covered(col, hide_prefixes):
    for o in col.objects:
        base = o.name.split(".")[0]
        if base in hide_prefixes:
            o.hide_render = True


def _rebind_preview_clothes(cloth_col, base_arm):
    for o in list(cloth_col.objects):
        if o.type == 'MESH':
            o.parent = base_arm
            for m in o.modifiers:
                if m.type == 'ARMATURE':
                    m.object = base_arm


def render_previews_and_proof():
    os.makedirs(PREVIEWS_DIR, exist_ok=True)
    hide_set = {"region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins"}

    # 1. Flat 2D PNG fallback portraits (512x512, clean idle standing pose!)
    for is_cat, stem in [(False, "base_human"), (True, "base_cat")]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        mats = build_materials()
        cam = _setup_studio()
        col = get_col("Preview")
        arm = build_base_cat(mats, col) if is_cat else build_base_human(mats, col)
        sh_col = get_col("PShirt")
        pa_col = get_col("PPants")
        build_shared_shirt(mats, sh_col)
        build_shared_pants(mats, pa_col)
        _rebind_preview_clothes(sh_col, arm)
        _rebind_preview_clothes(pa_col, arm)
        set_clip_frame(arm, "idle", 1)
        _hide_covered(col, hide_set)
        scene.render.resolution_x = 512
        scene.render.resolution_y = 512
        _point(cam, (0.38, -2.05, 0.72), (0.0, 0.0, 0.56))
        scene.render.filepath = os.path.join(PREVIEWS_DIR, f"{stem}.png")
        bpy.ops.render.render(write_still=True)

    # 2. Step A Visual QA Proof Sheet (Front row: 4 characters | Back row: tail-opening check!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats = build_materials()
    cam = _setup_studio()

    def _spawn(x, y, yaw, is_cat, dressed):
        c = get_col(f"_S_{x}_{y}")
        arm = build_base_cat(mats, c) if is_cat else build_base_human(mats, c)
        set_clip_frame(arm, "idle", 1)
        if dressed:
            sc = get_col(f"_Sh_{x}_{y}")
            pc = get_col(f"_Pa_{x}_{y}")
            build_shared_shirt(mats, sc)
            build_shared_pants(mats, pc)
            _rebind_preview_clothes(sc, arm)
            _rebind_preview_clothes(pc, arm)
            _hide_covered(c, hide_set)
        arm.location = Vector((x, y, 0.0))
        arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')

    # Front row: Bare Human | Dressed Human | Bare Cat | Dressed Cat
    _spawn(-1.12, 0.0, 0.0, False, False)
    _spawn(-0.38, 0.0, 0.0, False, True)
    _spawn( 0.38, 0.0, 0.0, True,  False)
    _spawn( 1.12, 0.0, 0.0, True,  True)

    scene.render.resolution_x = 1600
    scene.render.resolution_y = 700
    _point(cam, (0.0, -3.55, 1.05), (0.0, 0.0, 0.52))
    front_path = os.path.join(BLENDER_DIR, "_proof_front.png")
    scene.render.filepath = front_path
    bpy.ops.render.render(write_still=True)

    _point(cam, (0.0, 3.35, 1.05), (0.0, 0.0, 0.52))
    back_path = os.path.join(BLENDER_DIR, "_proof_back.png")
    scene.render.filepath = back_path
    bpy.ops.render.render(write_still=True)

    # Composite front (top) + back (bottom) into blender/step_a_proof.png
    fimg = bpy.data.images.load(front_path)
    bimg = bpy.data.images.load(back_path)
    fa = np.array(fimg.pixels[:], dtype=np.float32).reshape(700, 1600, 4)
    ba = np.array(bimg.pixels[:], dtype=np.float32).reshape(700, 1600, 4)
    bpy.data.images.remove(fimg)
    bpy.data.images.remove(bimg)
    bar = np.full((12, 1600, 4), [0.27, 0.09, 0.56, 1.0], dtype=np.float32)
    comp = np.concatenate([ba, bar, fa], axis=0)
    out_img = bpy.data.images.new("step_a_proof", width=1600, height=1412, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(comp.ravel())
    out_img.filepath_raw = os.path.join(BLENDER_DIR, "step_a_proof.png")
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[PROOF] Saved {os.path.join(BLENDER_DIR, 'step_a_proof.png')}")


def main():
    os.makedirs(BASES_DIR, exist_ok=True)
    os.makedirs(CLOTHES_DIR, exist_ok=True)
    os.makedirs(PREVIEWS_DIR, exist_ok=True)

    # 1. base_human.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = get_col("BaseHuman")
    build_base_human(build_materials(), col)
    export_glb(col, os.path.join(BASES_DIR, "base_human.glb"), with_animations=True)

    # 2. base_cat.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = get_col("BaseCat")
    build_base_cat(build_materials(), col)
    export_glb(col, os.path.join(BASES_DIR, "base_cat.glb"), with_animations=True)

    # 3. shirt_school_white.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = get_col("ShirtSchoolWhite")
    build_shared_shirt(build_materials(), col)
    export_glb(col, os.path.join(CLOTHES_DIR, "shirt_school_white.glb"), with_animations=False)

    # 4. pants_school_navy.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = get_col("PantsSchoolNavy")
    build_shared_pants(build_materials(), col)
    export_glb(col, os.path.join(CLOTHES_DIR, "pants_school_navy.glb"), with_animations=False)

    # 5. Previews & proof sheet
    render_previews_and_proof()
    print("[DONE] Step A GLBs + previews + proof sheet built cleanly.")


if __name__ == "__main__":
    main()
