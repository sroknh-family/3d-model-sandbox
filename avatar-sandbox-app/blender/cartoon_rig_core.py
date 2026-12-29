"""
Shared Stylized Chibi Cartoon Character Core for the 4-Way Redesign Swarm!
Animal Crossing / Brawl Stars / Nintendo appeal:
  - Soft squishy-cheeked chibi head (HEAD_CTR=(0,0,0.900), HEAD_RADII=(0.156,0.142,0.140))
  - Expressive eyes with colored lower iris crescent + twin crisp white catchlights + eyebrows
  - Soft pear torso, tapered organic arms/legs (zero bulky sphere joints), mitten hands with thumbs
  - EXACT same 22-bone SharedRig skeleton & canonical order as build_step_a.py so every clip,
    seat anchor, rear tail opening, and single-draw-call Three.js bake stays 100% compatible!
  - Keeps EXACT tint target material names: M_ShirtWhite, M_PantsNavy, M_PantsWaist!
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Euler

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(BLENDER_DIR)
PUBLIC_AVATARS = os.path.join(APP_DIR, "public", "avatars")
BASES_DIR = os.path.join(PUBLIC_AVATARS, "bases")
HAIR_DIR = os.path.join(PUBLIC_AVATARS, "hair")
FACE_DIR = os.path.join(PUBLIC_AVATARS, "face")
GLASSES_DIR = os.path.join(PUBLIC_AVATARS, "glasses")
CLOTHES_DIR = os.path.join(PUBLIC_AVATARS, "clothes")
SHOES_DIR = os.path.join(PUBLIC_AVATARS, "shoes")
HAT_DIR = os.path.join(PUBLIC_AVATARS, "hat")
PREVIEWS_DIR = os.path.join(PUBLIC_AVATARS, "previews")

# Canonical Chibi Cartoon Head Coordinate Spec (Meters, Blender Z-up, front -Y)
HEAD_CTR = (0.0, 0.0, 0.900)
HEAD_RADII = (0.156, 0.142, 0.140)
TAIL_OPENING_CTR = (0.0, 0.102, 0.448)

# Exact 22-bone SharedRig hierarchy (identical to Step A -> IBMs match 0.000 diff!)
SHARED_BONES = [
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


def srgb_hex(hex_str):
    h = hex_str.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def make_mat(name, hex_color, roughness=0.48, spec=0.32, coat=0.04):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_hex(hex_color), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.28
    return m


def build_cartoon_materials():
    """Curated warm cartoon palette. Preserves M_ShirtWhite, M_PantsNavy, M_PantsWaist."""
    return {
        # Human
        "skin": make_mat("M_Skin", "#FAD5B8", roughness=0.48),
        "hair_espresso": make_mat("M_HairEspresso", "#3D2B24", roughness=0.38, coat=0.08),
        "hair_chestnut": make_mat("M_HairChestnut", "#7A482F", roughness=0.38, coat=0.08),
        "hair_midnight": make_mat("M_HairMidnight", "#24304E", roughness=0.36, coat=0.10),
        "hair_plum": make_mat("M_HairPlum", "#49294F", roughness=0.36, coat=0.10),
        # Cat
        "cat_slate": make_mat("M_CatSlate", "#5F7492", roughness=0.50),
        "cat_cream": make_mat("M_CatCream", "#FFF6E6", roughness=0.54),
        "cat_pink": make_mat("M_CatPink", "#F59BAE", roughness=0.50),
        # Shiba
        "shiba_gold": make_mat("M_ShibaGold", "#EEA348", roughness=0.50),
        "shiba_cream": make_mat("M_ShibaCream", "#FFF8EC", roughness=0.54),
        "shiba_ear_in": make_mat("M_ShibaEarIn", "#F4B89B", roughness=0.52),
        # Bunny
        "bunny_ivory": make_mat("M_BunnyIvory", "#FFF5E8", roughness=0.52),
        "bunny_peach": make_mat("M_BunnyPeach", "#F9B8C2", roughness=0.50),
        "bunny_tail": make_mat("M_BunnyTail", "#FFFFFF", roughness=0.58),
        # Frog
        "frog_mint": make_mat("M_FrogMint", "#67C97E", roughness=0.46),
        "frog_deep": make_mat("M_FrogDeep", "#4CA965", roughness=0.48),
        "frog_belly": make_mat("M_FrogBelly", "#FFF4C7", roughness=0.52),
        # Eyes, irises & cheeks
        "eye_dark": make_mat("M_EyeDark", "#1F1829", roughness=0.12, spec=0.72, coat=0.42),
        "eye_glint": make_mat("M_EyeGlint", "#FFFFFF", roughness=0.10, coat=0.10),
        "iris_brown": make_mat("M_IrisBrown", "#8B5436", roughness=0.22),
        "iris_teal": make_mat("M_IrisTeal", "#38C6B9", roughness=0.22),
        "iris_amber": make_mat("M_IrisAmber", "#F4B23A", roughness=0.22),
        "iris_pink": make_mat("M_IrisPink", "#E87FA2", roughness=0.22),
        "iris_lime": make_mat("M_IrisLime", "#A8E05F", roughness=0.22),
        "brow_dark": make_mat("M_BrowDark", "#3B2822", roughness=0.48),
        "mouth_dark": make_mat("M_MouthDark", "#472531", roughness=0.48),
        "tongue_pink": make_mat("M_TonguePink", "#F4768E", roughness=0.46),
        "cheek_blush": make_mat("M_CheekBlush", "#FF95AB", roughness=0.58, coat=0.0),
        # Clothes (EXACT tint targets!)
        "shirt_white": make_mat("M_ShirtWhite", "#FAFBFD", roughness=0.56, coat=0.0),
        "shirt_trim": make_mat("M_ShirtTrim", "#E3E7F0", roughness=0.58, coat=0.0),
        "sleeve_cream": make_mat("M_SleeveCream", "#FFF5E0", roughness=0.54, coat=0.0),
        "tie_coral": make_mat("M_TieCoral", "#F06072", roughness=0.46, coat=0.0),
        "badge_navy": make_mat("M_BadgeNavy", "#273A69", roughness=0.48, coat=0.0),
        "badge_gold": make_mat("M_BadgeGold", "#FFD166", roughness=0.26, spec=0.65, coat=0.12),
        "hoodie_string": make_mat("M_HoodieString", "#FFF4DF", roughness=0.62, coat=0.0),
        "pants_navy": make_mat("M_PantsNavy", "#294170", roughness=0.60, coat=0.0),
        "pants_waist": make_mat("M_PantsWaist", "#1B2C4F", roughness=0.60, coat=0.0),
        "belt_gold": make_mat("M_BeltGold", "#FFD166", roughness=0.25, spec=0.68, coat=0.16),
        # Shoes
        "shoe_white": make_mat("M_ShoeWhite", "#FFFDF8", roughness=0.50, coat=0.0),
        "shoe_sky": make_mat("M_ShoeSky", "#479CEB", roughness=0.42, coat=0.08),
        "shoe_sole": make_mat("M_ShoeSole", "#EDE6D6", roughness=0.62, coat=0.0),
        "shoe_leather": make_mat("M_ShoeLeather", "#422B24", roughness=0.34, coat=0.14),
        # Accessories & Hats
        "ribbon_coral": make_mat("M_RibbonCoral", "#FF6B7F", roughness=0.42),
        "blush_soft": make_mat("M_BlushSoft", "#FF8FA8", roughness=0.56, coat=0.0),
        "star_gold": make_mat("M_StarGold", "#FFD166", roughness=0.26, spec=0.68, coat=0.15),
        "bandaid_tan": make_mat("M_BandaidTan", "#EDC095", roughness=0.62, coat=0.0),
        "bandaid_pad": make_mat("M_BandaidPad", "#FFF7EA", roughness=0.70, coat=0.0),
        "frame_dark": make_mat("M_FrameDark", "#2B2238", roughness=0.28, spec=0.55, coat=0.18),
        "frame_purple": make_mat("M_FramePurple", "#6C47FF", roughness=0.30, spec=0.55, coat=0.18),
        "lens_dark": make_mat("M_LensDark", "#232944", roughness=0.10, spec=0.82, coat=0.48),
        "hat_red": make_mat("M_HatRed", "#F25C6E", roughness=0.48, coat=0.0),
        "hat_white": make_mat("M_HatWhite", "#FFFDF7", roughness=0.52, coat=0.0),
        "hat_navy": make_mat("M_HatNavy", "#273256", roughness=0.50, coat=0.0),
        "crown_gold": make_mat("M_CrownGold", "#FFCA3A", roughness=0.22, spec=0.75, coat=0.22),
        "crown_gem": make_mat("M_CrownGem", "#FF5C77", roughness=0.15, spec=0.80, coat=0.35),
        "crown_teal": make_mat("M_CrownTeal", "#2EC4B6", roughness=0.15, spec=0.80, coat=0.35),
    }


def get_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def smooth_and_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True


def bind_rigid(obj, arm, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm


def bind_multi(obj, arm, weight_fn):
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


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def create_shared_rig(name, col):
    arm_d = bpy.data.armatures.new(f"{name}_Data")
    arm = bpy.data.objects.new(name, arm_d)
    link(arm, col)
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


def _apply_pose(arm, pose_deg, dz=0.0, dy=0.0):
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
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
    """5 bouncier, more expressive cartoon clips keeping exact names & sit_dz=-0.175."""
    arm.animation_data_create()

    i_a = {
        "Spine": (1.5, 0, 0), "Chest": (2.0, 0, 0), "Head": (-2.0, 0, -3.0),
        "Ear.L": (0, 0, 3), "Ear.R": (0, 0, -3),
        "UpperArm.L": (0, 0, 8), "UpperArm.R": (0, 0, -8),
        "Tail_01": (0, 0, -10), "Tail_02": (3, 0, -12), "Tail_03": (5, 0, -10),
    }
    i_b = {
        "Spine": (-1.5, 0, 0), "Chest": (-2.0, 0, 0), "Head": (2.0, 0, 3.0),
        "Ear.L": (0, 0, -3), "Ear.R": (0, 0, 3),
        "UpperArm.L": (0, 0, 12), "UpperArm.R": (0, 0, -12),
        "Tail_01": (0, 0, 10), "Tail_02": (3, 0, 12), "Tail_03": (5, 0, 10),
    }
    _author_clip(arm, "idle", [(1, i_a, 0.0, 0.0), (25, i_b, 0.012, 0.0), (49, i_a, 0.0, 0.0)])

    w_a = {
        "Spine": (3, 0, 5), "Chest": (3, 0, 6), "Head": (-4, 0, -6),
        "Ear.L": (-5, 0, 0), "Ear.R": (5, 0, 0),
        "UpperArm.L": (-30, 0, 10), "LowerArm.L": (-16, 0, 0),
        "UpperArm.R": (28, 0, -10), "LowerArm.R": (-24, 0, 0),
        "Thigh.L": (-32, 0, 0), "Shin.L": (20, 0, 0), "Foot.L": (12, 0, 0),
        "Thigh.R": (28, 0, 0), "Shin.R": (14, 0, 0), "Foot.R": (-16, 0, 0),
        "Tail_01": (-5, 0, -14), "Tail_02": (0, 0, -14), "Tail_03": (5, 0, -10),
    }
    w_b = {
        "Spine": (3, 0, -5), "Chest": (3, 0, -6), "Head": (-4, 0, 6),
        "Ear.L": (5, 0, 0), "Ear.R": (-5, 0, 0),
        "UpperArm.R": (-30, 0, -10), "LowerArm.R": (-16, 0, 0),
        "UpperArm.L": (28, 0, 10), "LowerArm.L": (-24, 0, 0),
        "Thigh.R": (-32, 0, 0), "Shin.R": (20, 0, 0), "Foot.R": (12, 0, 0),
        "Thigh.L": (28, 0, 0), "Shin.L": (14, 0, 0), "Foot.L": (-16, 0, 0),
        "Tail_01": (-5, 0, 14), "Tail_02": (0, 0, 14), "Tail_03": (5, 0, 10),
    }
    _author_clip(arm, "walk", [
        (1, w_a, 0.0, 0.0), (7, {"Spine": (1, 0, 0), "Thigh.L": (-6, 0, 0), "Thigh.R": (6, 0, 0)}, 0.026, 0.0),
        (13, w_b, 0.0, 0.0), (19, {"Spine": (1, 0, 0), "Thigh.R": (-6, 0, 0), "Thigh.L": (6, 0, 0)}, 0.026, 0.0),
        (25, w_a, 0.0, 0.0),
    ])

    sit_pose = {
        "Spine": (-3, 0, 0), "Chest": (2, 0, 0), "Head": (2, 0, 0),
        "Thigh.L": (-86, 0, 6), "Shin.L": (86, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-86, 0, -6), "Shin.R": (86, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-28, 0, 12), "LowerArm.L": (-24, 0, 0),
        "UpperArm.R": (-28, 0, -12), "LowerArm.R": (-24, 0, 0),
        "Tail_01": (22, 0, -8), "Tail_02": (16, 0, -10), "Tail_03": (10, 0, -8),
    }
    sit_dz = -0.175
    mid_pose = {
        "Spine": (12, 0, 0), "Chest": (8, 0, 0), "Head": (-10, 0, 0),
        "Thigh.L": (-48, 0, 4), "Shin.L": (52, 0, 0),
        "Thigh.R": (-48, 0, -4), "Shin.R": (52, 0, 0),
        "UpperArm.L": (-18, 0, 14), "UpperArm.R": (-18, 0, -14),
        "Tail_01": (12, 0, 0), "Tail_02": (12, 0, 0), "Tail_03": (8, 0, 0),
    }
    _author_clip(arm, "sit_down", [(1, i_a, 0.0, 0.0), (13, mid_pose, -0.095, 0.0), (25, sit_pose, sit_dz, 0.0)])

    sit_b = dict(sit_pose)
    sit_b["Chest"] = (0, 0, 0)
    sit_b["Head"] = (1, 0, 4)
    sit_b["Tail_01"] = (22, 0, 12)
    sit_b["Tail_02"] = (16, 0, 14)
    sit_b["Tail_03"] = (10, 0, 10)
    _author_clip(arm, "sitting", [(1, sit_pose, sit_dz, 0.0), (25, sit_b, sit_dz, 0.0), (49, sit_pose, sit_dz, 0.0)])

    wv_a = {
        "Chest": (0, 0, -3), "Head": (-3, 0, 4),
        "UpperArm.L": (0, 0, 12),
        "UpperArm.R": (-128, 0, -28), "LowerArm.R": (-28, 0, 22), "Hand.R": (0, 0, 12),
        "Tail_01": (0, 0, -14), "Tail_02": (2, 0, -12), "Tail_03": (4, 0, -10),
    }
    wv_b = {
        "Chest": (0, 0, 3), "Head": (-3, 0, -5),
        "UpperArm.L": (0, 0, 14),
        "UpperArm.R": (-122, 0, -10), "LowerArm.R": (-28, 0, -26), "Hand.R": (0, 0, -14),
        "Tail_01": (0, 0, 14), "Tail_02": (2, 0, 12), "Tail_03": (4, 0, 10),
    }
    _author_clip(arm, "wave", [
        (1, wv_a, 0.0, 0.0), (9, wv_b, 0.016, 0.0), (17, wv_a, 0.0, 0.0),
        (25, wv_b, 0.016, 0.0), (33, wv_a, 0.0, 0.0),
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


# ---------------------------------------------------------------------------
# Organic Cartoon Geometry Primitives
# ---------------------------------------------------------------------------
def make_lathe(name, rings_zr, segs, mat, col, center_xy=(0.0, 0.0), cap_bot=True, cap_top=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    cx, cy = center_xy
    rings = []
    for z, rx, ry in rings_zr:
        rings.append([bm.verts.new((cx + rx * math.cos((s / segs) * 2 * math.pi),
                                    cy + ry * math.sin((s / segs) * 2 * math.pi), z)) for s in range(segs)])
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
    smooth_and_mat(obj, mat)
    return obj


def make_tube_seg(name, p0, p1, r0, r1, segs, mat, col, cap_bot=True, cap_top=True):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=(cap_bot and cap_top), cap_tris=False, segments=segs,
                          radius1=r0, radius2=r1, depth=length)
    rot_m = quat.to_matrix().to_4x4()
    for v in bm.verts:
        v.co = rot_m @ v.co + mid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def make_sphere(name, center, radii, seg_u, seg_v, mat, col, rot_xyz=(0, 0, 0), flatten_bottom_z=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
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
    smooth_and_mat(obj, mat)
    return obj


def make_box(name, center, size, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    sx, sy, sz = size
    for v in bm.verts:
        v.co = rot_m @ Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz)) + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def make_torus(name, center, r_maj, r_min, u_seg, v_seg, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rings = []
    for iu in range(u_seg):
        u = (iu / u_seg) * 2 * math.pi
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for iv in range(v_seg):
            v = (iv / v_seg) * 2 * math.pi
            cv, sv = math.cos(v), math.sin(v)
            p = Vector(((r_maj + r_min * cv) * cu, r_min * sv, (r_maj + r_min * cv) * su))
            ring.append(bm.verts.new(rot_m @ p + ctr))
        rings.append(ring)
    for iu in range(u_seg):
        iun = (iu + 1) % u_seg
        for iv in range(v_seg):
            ivn = (iv + 1) % v_seg
            bm.faces.new((rings[iu][iv], rings[iun][iv], rings[iun][ivn], rings[iu][ivn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def make_sculpted_strand(name, pts_r, segs, mat, col):
    """Build a smooth tapered curved lock/tuft/tail/ear along control points [(x,y,z,rx,ry), ...] or [(x,y,z,r)]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    rings = []
    n = len(pts_r)
    for i, item in enumerate(pts_r):
        p = Vector(item[:3])
        rx = item[3]
        ry = item[4] if len(item) > 4 else rx
        if i == 0:
            tangent = (Vector(pts_r[1][:3]) - p).normalized()
        elif i == n - 1:
            tangent = (p - Vector(pts_r[-2][:3])).normalized()
        else:
            tangent = (Vector(pts_r[i + 1][:3]) - Vector(pts_r[i - 1][:3])).normalized()
        if tangent.length < 1e-5:
            tangent = Vector((0, 0, 1))
        up = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
        side_u = tangent.cross(up).normalized()
        side_v = tangent.cross(side_u).normalized()
        ring = []
        for s in range(segs):
            a = (s / segs) * 2 * math.pi
            ring.append(bm.verts.new(p + side_u * (rx * math.cos(a)) + side_v * (ry * math.sin(a))))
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
    return obj


def join_objs(objs, target_name, col):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    out = bpy.context.view_layer.objects.active
    out.name = target_name
    out.data.name = f"{target_name}_Mesh"
    link(out, col)
    return out


# ---------------------------------------------------------------------------
# Sculpted Chibi Cartoon Head & Expressive Face
# ---------------------------------------------------------------------------
def _cheek_scale_x(nz):
    """Soft squishy lower-cheek fullness & subtle crown taper (gives Animal Crossing charm!)."""
    cheek = 0.085 * math.exp(-((nz + 0.22) / 0.34) ** 2)
    crown_taper = -0.025 * max(0.0, nz) ** 1.4
    return 1.0 + cheek + crown_taper


def sculpt_chibi_head(name, mat, col, radii=HEAD_RADII, ctr=HEAD_CTR, seg_u=22, seg_v=14):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rx, ry, rz = radii
    cx, cy, cz = ctr
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        sx = _cheek_scale_x(nz)
        # Gently tucked cute chin at bottom
        sy = 1.0 + (0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2) if ny < 0 else 0.0)
        v.co = Vector((cx + nx * rx * sx, cy + ny * ry * sy, cz + nz * rz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def face_surface_y(dx, dz, radii=HEAD_RADII, ctr=HEAD_CTR):
    """Exact front (-Y) surface coordinate on the sculpted chibi head."""
    rx, ry, rz = radii
    cx, cy, cz = ctr
    nz = max(-0.90, min(0.90, (dz - cz) / rz))
    sx = _cheek_scale_x(nz)
    nx = max(-0.92, min(0.92, (dx - cx) / max(rx * sx, 1e-4)))
    sy = 1.0 + 0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2)
    ny = -math.sqrt(max(0.05, 1.0 - nx * nx - nz * nz))
    return cy + ny * ry * sy


def add_expressive_cartoon_face(prefix, mats, col, arm, iris_mat, eye_sep=0.33, eye_z=0.04, mouth_style='human', cheek_blush=True, head_ctr=HEAD_CTR, head_r=HEAD_RADII):
    hx, _, hz = head_ctr
    rx, _, rz = head_r
    parts = []

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z
        ey = face_surface_y(ex, ez, head_r, head_ctr) - 0.002
        yaw = sx * 0.24

        # Large glossy oval cartoon eye base
        parts.append(make_sphere(f"{prefix}_eye_{tag}", (ex, ey, ez), (0.022, 0.007, 0.026), 12, 8, mats["eye_dark"], col, rot_xyz=(0, 0, yaw)))
        # Colored lower iris crescent
        parts.append(make_sphere(f"{prefix}_iris_{tag}", (ex, ey - 0.0032, ez - 0.009), (0.015, 0.005, 0.011), 10, 6, iris_mat, col, rot_xyz=(0, 0, yaw)))
        # Twin crisp white catchlights (big upper-left + sparkle lower-right)
        parts.append(make_sphere(f"{prefix}_gl1_{tag}", (ex - 0.006, ey - 0.0055, ez + 0.009), (0.0068, 0.003, 0.0068), 8, 6, mats["eye_glint"], col, rot_xyz=(0, 0, yaw)))
        parts.append(make_sphere(f"{prefix}_gl2_{tag}", (ex + 0.006, ey - 0.0050, ez - 0.006), (0.0032, 0.0025, 0.0032), 6, 4, mats["eye_glint"], col, rot_xyz=(0, 0, yaw)))

        # Friendly curved cartoon eyebrow
        bx0 = ex - sx * 0.016
        bx1 = ex + sx * 0.018
        bz0 = ez + 0.038
        bz1 = ez + 0.034
        by0 = face_surface_y(bx0, bz0, head_r, head_ctr) - 0.003
        by1 = face_surface_y(bx1, bz1, head_r, head_ctr) - 0.003
        parts.append(make_tube_seg(f"{prefix}_br_{tag}", (bx0, by0, bz0), (bx1, by1, bz1), 0.0046, 0.0038, 6, mats["brow_dark"], col))

        # Built-in soft rosy cheek blush ovals
        if cheek_blush:
            cx = hx + sx * rx * 0.56
            cz = hz - rz * 0.24
            cy = face_surface_y(cx, cz, head_r, head_ctr) - 0.0015
            parts.append(make_sphere(f"{prefix}_chk_{tag}", (cx, cy, cz), (0.020, 0.004, 0.011), 10, 6, mats["cheek_blush"], col, rot_xyz=(0, 0, sx * 0.52)))

    # Cute mouth
    mz = hz - rz * 0.34
    if mouth_style == 'animal':
        # Adorable :3 W-smile
        for side_s in (-1.0, 1.0):
            pts = []
            for i in range(4):
                t = i / 3.0
                mx = hx + side_s * (t * 0.024)
                mz_p = mz - 0.008 * math.sin(t * math.pi)
                my_p = face_surface_y(mx, mz_p, head_r, head_ctr) - 0.004
                pts.append((mx, my_p, mz_p, 0.0034))
            parts.append(make_sculpted_strand(f"{prefix}_sm_{side_s:.0f}", pts, 6, mats["mouth_dark"], col))
    else:
        pts = []
        sw = rx * 0.17
        for i in range(5):
            t = (i / 4.0) * 2.0 - 1.0
            mx = hx + t * sw
            mz_p = mz + 0.009 * (t * t - 0.45)
            my_p = face_surface_y(mx, mz_p, head_r, head_ctr) - 0.004
            pts.append((mx, my_p, mz_p, 0.0036))
        parts.append(make_sculpted_strand(f"{prefix}_sm", pts, 6, mats["mouth_dark"], col))

    for p in parts:
        bind_rigid(p, arm, "Head")
    return parts


# ---------------------------------------------------------------------------
# Organic Redesigned Shared Body Regions
# ---------------------------------------------------------------------------
def build_redesigned_body_regions(arm, col, skin_mat, paw_mat, belly_mat=None):
    # Soft pear-shaped torso (never bulky shoulders, cozy rounded silhouette)
    torso = make_lathe(
        "region_torso",
        [
            (0.490, 0.114, 0.090),
            (0.545, 0.120, 0.095),
            (0.618, 0.118, 0.092),
            (0.685, 0.106, 0.084),
            (0.725, 0.064, 0.056),
        ],
        segs=16, mat=skin_mat, col=col,
    )
    if belly_mat is not None:
        belly = make_sphere("region_torso_belly", (0.0, -0.060, 0.578), (0.078, 0.044, 0.078), 12, 8, belly_mat, col)
        torso = join_objs([torso, belly], "region_torso", col)
    bind_multi(torso, arm, lambda p: (
        {"Neck": 0.4, "Chest": 0.6} if p.z >= 0.715
        else {"Chest": smoothstep(0.56, 0.63, p.z), "Spine": 1.0 - smoothstep(0.56, 0.63, p.z)}
    ))

    # Tapered neck (NEVER hidden by shirt!)
    neck = make_lathe(
        "region_neck",
        [(0.700, 0.054, 0.048), (0.752, 0.048, 0.044), (0.808, 0.046, 0.042)],
        segs=14, mat=skin_mat, col=col,
    )
    bind_rigid(neck, arm, "Neck")

    # Smooth tapered upper arms with rounded shoulder & elbow joints (seamless bare or dressed!)
    ua_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        u = make_sculpted_strand(
            f"_ua_{side}",
            [
                (sx * 0.110, 0.0, 0.684, 0.035),
                (sx * 0.154, 0.0, 0.630, 0.034),
                (sx * 0.194, 0.0, 0.574, 0.031),
            ],
            segs=10, mat=skin_mat, col=col,
        )
        sh_cap = make_sphere(f"_ua_sh_{side}", (sx * 0.106, 0.0, 0.680), (0.038, 0.037, 0.038), 10, 8, skin_mat, col)
        el_cap = make_sphere(f"_ua_el_{side}", (sx * 0.194, 0.0, 0.575), (0.031, 0.031, 0.031), 10, 8, skin_mat, col)
        for part in (u, sh_cap, el_cap):
            bind_rigid(part, arm, f"UpperArm.{side}")
            ua_parts.append(part)
    join_objs(ua_parts, "region_upper_arms", col)

    # Smooth tapered forearms
    fa_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        f = make_sculpted_strand(
            f"_fa_{side}",
            [
                (sx * 0.193, 0.0, 0.578, 0.032),
                (sx * 0.212, -0.006, 0.518, 0.030),
                (sx * 0.225, -0.010, 0.460, 0.028),
            ],
            segs=10, mat=skin_mat, col=col,
        )
        bind_rigid(f, arm, f"LowerArm.{side}")
        fa_parts.append(f)
    join_objs(fa_parts, "region_forearms", col)

    # Cute cartoon mitten hands with sculpted thumb nub!
    h_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        palm = make_sphere(f"_hm_{side}", (sx * 0.233, -0.012, 0.438), (0.034, 0.028, 0.038), 10, 8, paw_mat, col)
        thumb = make_sphere(f"_ht_{side}", (sx * 0.208, -0.028, 0.448), (0.015, 0.014, 0.020), 8, 6, paw_mat, col, rot_xyz=(0.35, sx * 0.5, 0))
        bind_rigid(palm, arm, f"Hand.{side}")
        bind_rigid(thumb, arm, f"Hand.{side}")
        h_parts.extend([palm, thumb])
    join_objs(h_parts, "region_hands", col)

    # Pelvis
    pelvis = make_lathe(
        "region_pelvis",
        [(0.395, 0.106, 0.084), (0.445, 0.116, 0.092), (0.502, 0.112, 0.088)],
        segs=16, mat=skin_mat, col=col,
    )
    bind_rigid(pelvis, arm, "Hips")

    # Thighs
    th_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        t = make_tube_seg(f"_th_{side}", (sx * 0.064, 0.0, 0.435), (sx * 0.064, 0.0, 0.230), 0.056, 0.045, 12, skin_mat, col)
        bind_rigid(t, arm, f"Thigh.{side}")
        th_parts.append(t)
    join_objs(th_parts, "region_thighs", col)

    # Shins
    sh_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        s = make_tube_seg(f"_sh_{side}", (sx * 0.064, 0.0, 0.238), (sx * 0.064, 0.0, 0.050), 0.045, 0.036, 12, skin_mat, col)
        bind_rigid(s, arm, f"Shin.{side}")
        sh_parts.append(s)
    join_objs(sh_parts, "region_shins", col)

    # Chubby rounded cartoon feet flattened flush at Z = 0.000
    ft_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ft = make_sphere(f"_ft_{side}", (sx * 0.064, -0.028, 0.028), (0.048, 0.070, 0.034), 12, 8, paw_mat, col, flatten_bottom_z=0.0)
        bind_rigid(ft, arm, f"Foot.{side}")
        ft_parts.append(ft)
    join_objs(ft_parts, "region_feet", col)


# ---------------------------------------------------------------------------
# Export & Preview Studio Helpers
# ---------------------------------------------------------------------------
def export_glb(col, out_path, with_animations=False):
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


def setup_studio():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 36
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
    smooth_and_mat(fl, make_mat("FloorMat", "#F5EDE0", roughness=0.86, spec=0.10, coat=0.0))

    world = bpy.data.worlds.new("W")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*srgb_hex("#DDEEFF"), 1.0)
        bg.inputs["Strength"].default_value = 0.90

    def _light(name, loc, tgt, energy, sx):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = sx
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    _light("Key", (2.6, -3.2, 3.2), (0, 0, 0.52), 270.0, 3.6)
    _light("Fill", (-2.8, -2.4, 2.2), (0, 0, 0.52), 155.0, 3.6)
    _light("Rim", (0.0, 2.6, 2.6), (0, 0, 0.62), 165.0, 3.6)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 42.0
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    scene.camera = cam
    return cam


def point_cam(cam, loc, tgt):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
