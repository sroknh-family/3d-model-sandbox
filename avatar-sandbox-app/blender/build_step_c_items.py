"""
Blender 5.1 builder for Step C — Full 8-Slot Modular Avatar Pack!
Reuses the EXACT 22-bone SharedRig skeleton, bone order, inverse bind matrices,
and 5 animations from build_step_a.py so every item mixes cleanly on Human, Cat,
and Shiba AND bakes into 1 single Lambert draw call in Three.js!

Generates:
  - public/avatars/bases/base_shiba.glb
  - public/avatars/previews/base_shiba.png
  - public/avatars/hair/{hair_bob,hair_spiky,hair_pigtails}.glb
  - public/avatars/face/{face_blush,face_stars,face_bandaid}.glb
  - public/avatars/glasses/{glasses_round,glasses_shades}.glb
  - public/avatars/clothes/{shirt_hoodie,pants_shorts}.glb
  - public/avatars/shoes/{shoes_sneakers,shoes_loafers}.glb
  - public/avatars/hat/{hat_cap,hat_grad,hat_crown}.glb
  - blender/step_c_proof.png  (front + back QA sheet across Human, Cat, Shiba)
"""

import math
import os
import sys
import numpy as np

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

import build_step_a as A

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


def build_extra_materials():
    m = A.build_materials()
    m.update({
        "shiba_tan": A._mat("M_ShibaTan", "#E29E4A", roughness=0.48),
        "shiba_cream": A._mat("M_ShibaCream", "#FFF6E5", roughness=0.52),
        "shiba_ear_in": A._mat("M_ShibaEarIn", "#F2BE9C", roughness=0.52),
        "hair_brown": A._mat("M_HairBrown", "#5A3825", roughness=0.38, coat=0.10),
        "hair_blueblack": A._mat("M_HairBlueBlack", "#1D2640", roughness=0.34, coat=0.14),
        "ribbon_coral": A._mat("M_RibbonCoral", "#EC4859", roughness=0.42),
        "blush_pink": A._mat("M_BlushPink", "#FF7F9E", roughness=0.55, coat=0.0),
        "star_gold": A._mat("M_StarGold", "#FFD166", roughness=0.28, spec=0.65, coat=0.15),
        "bandaid_tan": A._mat("M_BandaidTan", "#E6B98C", roughness=0.65, coat=0.0),
        "bandaid_pad": A._mat("M_BandaidPad", "#FAF3E8", roughness=0.72, coat=0.0),
        "frame_dark": A._mat("M_FrameDark", "#1F2430", roughness=0.28, spec=0.55, coat=0.20),
        "frame_purple": A._mat("M_FramePurple", "#5B2CE0", roughness=0.30, spec=0.55, coat=0.18),
        "lens_dark": A._mat("M_LensDark", "#1A2238", roughness=0.10, spec=0.80, coat=0.50),
        "shoe_white": A._mat("M_ShoeWhite", "#F6F8FC", roughness=0.52, coat=0.0),
        "shoe_sky": A._mat("M_ShoeSky", "#2589F5", roughness=0.44, coat=0.08),
        "shoe_leather": A._mat("M_ShoeLeather", "#2B211E", roughness=0.36, coat=0.12),
        "hat_red": A._mat("M_HatRed", "#EC4859", roughness=0.50, coat=0.0),
        "hat_white": A._mat("M_HatWhite", "#F7F8FC", roughness=0.54, coat=0.0),
        "hat_navy": A._mat("M_HatNavy", "#1E2942", roughness=0.52, coat=0.0),
        "crown_gold": A._mat("M_CrownGold", "#F5B82E", roughness=0.22, spec=0.72, coat=0.22),
        "crown_gem": A._mat("M_CrownGem", "#EC4859", roughness=0.15, spec=0.80, coat=0.35),
        "hoodie_string": A._mat("M_HoodieString", "#F2EAD8", roughness=0.65, coat=0.0),
    })
    return m


def _make_box(name, center, size, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    A._link(obj, col)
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
    A._smooth_and_mat(obj, mat)
    return obj


def _make_torus(name, center, r_maj, r_min, u_seg, v_seg, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    A._link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rings = []
    for iu in range(u_seg):
        u = (iu / float(u_seg)) * 2.0 * math.pi
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for iv in range(v_seg):
            v = (iv / float(v_seg)) * 2.0 * math.pi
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
    A._smooth_and_mat(obj, mat)
    return obj


def _make_hair_cap(name, head_ctr, radii, front_min_z, back_min_z, mat, col, seg_u=20, seg_v=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    ctr = Vector(head_ctr)
    rx, ry, rz = radii
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        front_fac = max(0.0, min(1.0, (-ny + 0.35) / 1.15))
        min_z = back_min_z * (1.0 - front_fac) + front_min_z * front_fac
        if nz < min_z:
            d = Vector((nx, ny, min_z)).normalized()
            v.co = Vector((d.x * rx * 0.90, d.y * ry * 0.90, d.z * rz * 0.90)) + ctr
        else:
            v.co = Vector((nx * rx, ny * ry, nz * rz)) + ctr
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    A._link(obj, col)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    A._smooth_and_mat(obj, mat)
    return obj


# ---------------------------------------------------------------------------
# 1. EXTRA FREE BASE: base_shiba.glb
# ---------------------------------------------------------------------------
def build_base_shiba(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    A.build_shared_body_regions(arm, col, mats["shiba_tan"], mats["shiba_cream"], is_cat=True)

    head_ctr = (0.0, 0.0, 0.880)
    head_r = (0.134, 0.125, 0.118)
    head_main = [
        A._make_sphere("region_head_main", head_ctr, head_r, 20, 14, mats["shiba_tan"], col),
        # Soft cream cheek/muzzle mask
        A._make_sphere("region_head_cheeks", (0.0, -0.072, 0.848), (0.110, 0.068, 0.056), 16, 10, mats["shiba_cream"], col),
        A._make_sphere("region_head_muzzle", (0.0, -0.118, 0.854), (0.052, 0.036, 0.030), 14, 10, mats["shiba_cream"], col),
        A._make_sphere("region_head_nose", (0.0, -0.150, 0.865), (0.015, 0.011, 0.010), 10, 8, mats["eye_dark"], col),
        # Iconic tiny cream Shiba brow dots
        A._make_sphere("region_head_brow_l", (0.044, -0.104, 0.922), (0.015, 0.008, 0.010), 8, 6, mats["shiba_cream"], col),
        A._make_sphere("region_head_brow_r", (-0.044, -0.104, 0.922), (0.015, 0.008, 0.010), 8, 6, mats["shiba_cream"], col),
    ]
    for p in head_main:
        A._bind_rigid(p, arm, "Head")

    # Perky Shiba ears
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ear_out = A._make_tube_seg(
            f"_shiba_ear_{side}",
            (sx * 0.076, 0.004, 0.946), (sx * 0.120, -0.010, 1.048),
            0.050, 0.014, 10, mats["shiba_tan"], col,
        )
        ear_in = A._make_tube_seg(
            f"_shiba_ear_in_{side}",
            (sx * 0.078, -0.020, 0.952), (sx * 0.114, -0.020, 1.026),
            0.028, 0.008, 8, mats["shiba_ear_in"], col,
        )
        A._bind_rigid(ear_out, arm, f"Ear.{side}")
        A._bind_rigid(ear_in, arm, f"Ear.{side}")
        head_main.extend([ear_out, ear_in])

    face_parts = A._add_kahoot_eyes_and_smile("shiba", head_ctr, head_r, 0.35, 0.06, -0.32, mats, col, arm)
    A._join_objs(head_main + face_parts, "region_head", col)

    # Fluffy curled Shiba tail (exits rear pants opening cleanly!)
    tail_pts = [
        (0.0, 0.072, 0.445, 0.036),
        (0.0, 0.132, 0.455, 0.039),
        (0.0, 0.190, 0.505, 0.042),
        (0.0, 0.212, 0.578, 0.040),
        (0.0, 0.175, 0.635, 0.033),
        (0.0, 0.120, 0.640, 0.026),
    ]
    tail_segs = []
    for i in range(len(tail_pts) - 1):
        p0, p1 = tail_pts[i], tail_pts[i + 1]
        tmat = mats["shiba_cream"] if i >= len(tail_pts) - 3 else mats["shiba_tan"]
        tail_segs.append(A._make_tube_seg(f"_st_{i}", p0[:3], p1[:3], p0[3], p1[3], 10, tmat, col))
    tail_obj = A._join_objs(tail_segs, "region_tail", col)

    def _tail_w(co):
        d = math.hypot(co.y - 0.082, co.z - 0.445)
        if d < 0.07:
            return {"Tail_01": 1.0}
        if d < 0.14:
            t = (d - 0.07) / 0.07
            return {"Tail_01": 1.0 - t, "Tail_02": t}
        t = max(0.0, min(1.0, (d - 0.14) / 0.08))
        return {"Tail_02": 1.0 - t, "Tail_03": t}

    A._bind_multi(tail_obj, arm, _tail_w)
    A.add_shared_animations(arm)
    return arm


# ---------------------------------------------------------------------------
# 2. HAIR SLOT (3 styles)
# ---------------------------------------------------------------------------
def build_hair_bob(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    hc = (0.0, 0.0, 0.880)
    parts = [
        _make_hair_cap("bob_cap", hc, (0.144, 0.138, 0.134), 0.34, -0.32, mats["hair_brown"], col),
        A._make_sphere("bob_side_l", (0.124, 0.004, 0.878), (0.034, 0.064, 0.072), 10, 8, mats["hair_brown"], col),
        A._make_sphere("bob_side_r", (-0.124, 0.004, 0.878), (0.034, 0.064, 0.072), 10, 8, mats["hair_brown"], col),
        A._make_sphere("bob_back", (0.0, 0.088, 0.862), (0.122, 0.056, 0.076), 12, 8, mats["hair_brown"], col),
    ]
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "hair_bob", col)
    return arm


def build_hair_spiky(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    hc = (0.0, 0.0, 0.880)
    parts = [_make_hair_cap("spiky_cap", hc, (0.142, 0.136, 0.132), 0.38, -0.34, mats["hair_blueblack"], col)]
    spikes = [
        ((0.0, -0.02, 0.990), (0.0, -0.08, 1.078), 0.044),
        ((0.055, -0.01, 0.978), (0.118, -0.05, 1.056), 0.038),
        ((-0.055, -0.01, 0.978), (-0.118, -0.05, 1.056), 0.038),
        ((0.085, 0.035, 0.945), (0.165, 0.065, 0.995), 0.034),
        ((-0.085, 0.035, 0.945), (-0.165, 0.065, 0.995), 0.034),
        ((0.0, 0.06, 0.978), (0.0, 0.13, 1.046), 0.040),
    ]
    for i, (p0, p1, r0) in enumerate(spikes):
        parts.append(A._make_tube_seg(f"spike_{i}", p0, p1, r0, 0.005, 8, mats["hair_blueblack"], col))
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "hair_spiky", col)
    return arm


def build_hair_pigtails(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    hc = (0.0, 0.0, 0.880)
    parts = [_make_hair_cap("pig_cap", hc, (0.143, 0.137, 0.133), 0.36, -0.36, mats["hair_dark"], col)]
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(A._make_sphere(f"puff_{side}", (sx * 0.168, 0.018, 0.905), (0.064, 0.064, 0.064), 12, 10, mats["hair_dark"], col))
        parts.append(_make_torus(f"ribbon_{side}", (sx * 0.132, 0.012, 0.905), 0.034, 0.010, 12, 6, mats["ribbon_coral"], col, rot_xyz=(0, math.pi / 2, 0)))
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "hair_pigtails", col)
    return arm


# ---------------------------------------------------------------------------
# 3. FACE SLOT (3 accessories, proud of cheeks/bridge for Human/Cat/Shiba)
# ---------------------------------------------------------------------------
def build_face_blush(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        b = A._make_sphere(f"blush_{side}", (sx * 0.072, -0.109, 0.854), (0.022, 0.006, 0.012), 10, 8, mats["blush_pink"], col, rot_xyz=(0, 0, sx * 0.50))
        A._bind_rigid(b, arm, "Head")
        parts.append(b)
    A._join_objs(parts, "face_blush", col)
    return arm


def build_face_stars(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = []
    # Cute shiny star stickers on cheeks
    for side, sx, sz, sc in [("L", 1.0, 0.860, 1.0), ("R", -1.0, 0.858, 0.82)]:
        for rot in (0.0, math.pi / 4):
            s = _make_box(
                f"star_{side}_{rot:.2f}",
                (sx * 0.073, -0.111, sz),
                (0.022 * sc, 0.006, 0.022 * sc),
                mats["star_gold"], col, rot_xyz=(0, rot, sx * 0.50),
            )
            A._bind_rigid(s, arm, "Head")
            parts.append(s)
    A._join_objs(parts, "face_stars", col)
    return arm


def build_face_bandaid(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    strip = _make_box("ba_strip", (0.0, -0.129, 0.872), (0.056, 0.006, 0.016), mats["bandaid_tan"], col, rot_xyz=(0, 0.14, 0))
    pad = _make_box("ba_pad", (0.0, -0.132, 0.872), (0.020, 0.004, 0.014), mats["bandaid_pad"], col, rot_xyz=(0, 0.14, 0))
    A._bind_rigid(strip, arm, "Head")
    A._bind_rigid(pad, arm, "Head")
    A._join_objs([strip, pad], "face_bandaid", col)
    return arm


# ---------------------------------------------------------------------------
# 4. GLASSES SLOT (2 styles)
# ---------------------------------------------------------------------------
def build_glasses_round(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = [
        _make_torus("gl_l", (0.046, -0.132, 0.886), 0.031, 0.005, 18, 6, mats["frame_dark"], col),
        _make_torus("gl_r", (-0.046, -0.132, 0.886), 0.031, 0.005, 18, 6, mats["frame_dark"], col),
        A._make_tube_seg("gl_br", (-0.016, -0.134, 0.888), (0.016, -0.134, 0.888), 0.0045, 0.0045, 6, mats["frame_dark"], col),
        A._make_tube_seg("gl_tl", (0.076, -0.130, 0.888), (0.132, -0.018, 0.888), 0.004, 0.004, 6, mats["frame_dark"], col),
        A._make_tube_seg("gl_tr", (-0.076, -0.130, 0.888), (-0.132, -0.018, 0.888), 0.004, 0.004, 6, mats["frame_dark"], col),
    ]
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "glasses_round", col)
    return arm


def build_glasses_shades(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = [
        _make_box("sh_fl", (0.047, -0.138, 0.886), (0.068, 0.010, 0.042), mats["frame_purple"], col),
        _make_box("sh_fr", (-0.047, -0.138, 0.886), (0.068, 0.010, 0.042), mats["frame_purple"], col),
        _make_box("sh_ll", (0.047, -0.142, 0.885), (0.056, 0.006, 0.030), mats["lens_dark"], col),
        _make_box("sh_lr", (-0.047, -0.142, 0.885), (0.056, 0.006, 0.030), mats["lens_dark"], col),
        _make_box("sh_br", (0.0, -0.138, 0.897), (0.034, 0.010, 0.010), mats["frame_purple"], col),
        A._make_tube_seg("sh_tl", (0.080, -0.135, 0.892), (0.134, -0.018, 0.892), 0.006, 0.005, 6, mats["frame_purple"], col),
        A._make_tube_seg("sh_tr", (-0.080, -0.135, 0.892), (-0.134, -0.018, 0.892), 0.006, 0.005, 6, mats["frame_purple"], col),
    ]
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "glasses_shades", col)
    return arm


# ---------------------------------------------------------------------------
# 5. EXTRA SHIRT & PANTS (tintable via M_ShirtWhite & M_PantsNavy!)
# ---------------------------------------------------------------------------
def build_shirt_hoodie(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = []
    body = A._make_lathe(
        "hd_body",
        [
            (0.478, 0.136, 0.112),
            (0.545, 0.136, 0.111),
            (0.625, 0.139, 0.111),
            (0.695, 0.132, 0.102),
            (0.734, 0.078, 0.070),
        ],
        segs=16, mat=mats["shirt_white"], col=col,
    )
    A._bind_multi(body, arm, lambda p: (
        {"Neck": 0.4, "Chest": 0.6} if p.z >= 0.715
        else {"Chest": A._smoothstep(0.55, 0.62, p.z), "Spine": 1.0 - A._smoothstep(0.55, 0.62, p.z)}
    ))
    parts.append(body)

    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = A._make_tube_seg(
            f"hd_sl_{side}",
            (sx * 0.116, 0.0, 0.686), (sx * 0.194, 0.0, 0.578),
            0.056, 0.049, segs=12, mat=mats["shirt_white"], col=col,
        )
        cap = A._make_sphere(f"hd_cap_{side}", (sx * 0.116, 0.0, 0.686), (0.056, 0.056, 0.056), 12, 8, mats["shirt_white"], col)
        A._bind_rigid(sl, arm, f"UpperArm.{side}")
        A._bind_rigid(cap, arm, f"UpperArm.{side}")
        parts.extend([sl, cap])

    # Cozy hood resting behind neck + front kangaroo pocket + cream drawstrings
    hood = A._make_sphere("hd_hood", (0.0, 0.068, 0.728), (0.095, 0.060, 0.046), 12, 8, mats["shirt_white"], col)
    pocket = _make_box("hd_pocket", (0.0, -0.104, 0.535), (0.140, 0.022, 0.072), mats["shirt_trim"], col)
    ds_l = A._make_tube_seg("hd_ds_l", (0.032, -0.098, 0.706), (0.036, -0.110, 0.618), 0.006, 0.005, 6, mats["hoodie_string"], col)
    ds_r = A._make_tube_seg("hd_ds_r", (-0.032, -0.098, 0.706), (-0.036, -0.110, 0.618), 0.006, 0.005, 6, mats["hoodie_string"], col)
    for p in (hood, pocket, ds_l, ds_r):
        A._bind_rigid(p, arm, "Chest")
        parts.append(p)

    A._join_objs(parts, "clothes_shirt_hoodie", col)
    return arm


def build_pants_shorts(mats, col):
    """Sport shorts with REAL rear tail opening! Hides region_pelvis, region_thighs (keeps shins bare!)."""
    arm = A.create_shared_rig("SharedRig", col)
    parts = []

    p_mesh = bpy.data.meshes.new("sh_pelvis")
    p_obj = bpy.data.objects.new("sh_pelvis", p_mesh)
    A._link(p_obj, col)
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
        ring = [bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)) for a in [(s / float(segs)) * 2.0 * math.pi for s in range(segs)]]
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            if fc.y > 0.045 and math.hypot(fc.x, fc.z - 0.448) < 0.042:
                bm.faces.remove(f)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(p_mesh)
    bm.free()
    A._smooth_and_mat(p_obj, mats["pants_navy"])
    A._bind_rigid(p_obj, arm, "Hips")
    parts.append(p_obj)

    waist = A._make_lathe("sh_waist", [(0.480, 0.129, 0.104), (0.510, 0.127, 0.102)], segs=24, mat=mats["pants_waist"], col=col, cap_bot=False, cap_top=True)
    A._bind_rigid(waist, arm, "Hips")
    parts.append(waist)

    # Tail-opening reinforced ring
    tail_trim = _make_torus("sh_tail_trim", (0.0, 0.098, 0.448), 0.036, 0.007, 14, 8, mats["pants_waist"], col)
    A._bind_rigid(tail_trim, arm, "Hips")
    parts.append(tail_trim)

    # Short leg cuffs covering Thigh.L/R only (leaving Shin.L/R skin/fur visible!)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        leg = A._make_tube_seg(
            f"sh_leg_{side}",
            (sx * 0.064, 0.0, 0.425), (sx * 0.064, 0.0, 0.228),
            0.068, 0.062, segs=14, mat=mats["pants_navy"], col=col,
        )
        A._bind_rigid(leg, arm, f"Thigh.{side}")
        parts.append(leg)

    A._join_objs(parts, "clothes_pants_shorts", col)
    return arm


# ---------------------------------------------------------------------------
# 6. SHOES SLOT (2 styles, flattened flush at Z = 0.000, hides region_feet)
# ---------------------------------------------------------------------------
def build_shoes_sneakers(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sole = A._make_sphere(f"sn_sole_{side}", (sx * 0.064, -0.028, 0.014), (0.056, 0.082, 0.020), 14, 8, mats["shoe_white"], col, flatten_bottom_z=0.0)
        upper = A._make_sphere(f"sn_up_{side}", (sx * 0.064, -0.022, 0.042), (0.052, 0.072, 0.038), 14, 8, mats["shoe_sky"], col, flatten_bottom_z=0.016)
        tongue = A._make_sphere(f"sn_tg_{side}", (sx * 0.064, -0.048, 0.062), (0.030, 0.018, 0.018), 8, 6, mats["shoe_white"], col)
        for p in (sole, upper, tongue):
            A._bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)
    A._join_objs(parts, "shoes_sneakers", col)
    return arm


def build_shoes_loafers(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        body = A._make_sphere(f"lf_body_{side}", (sx * 0.064, -0.028, 0.032), (0.052, 0.076, 0.034), 14, 8, mats["shoe_leather"], col, flatten_bottom_z=0.0)
        sock = A._make_lathe(
            f"lf_sock_{side}",
            [(0.048, 0.046, 0.046), (0.095, 0.046, 0.046)],
            segs=12, mat=mats["shoe_white"], col=col, center_xy=(sx * 0.064, 0.0),
        )
        A._bind_rigid(body, arm, f"Foot.{side}")
        A._bind_rigid(sock, arm, f"Shin.{side}")
        parts.extend([body, sock])
    A._join_objs(parts, "shoes_loafers", col)
    return arm


# ---------------------------------------------------------------------------
# 7. HAT SLOT (3 styles, designed on human crown — animalEarOffset applied in Three.js!)
# ---------------------------------------------------------------------------
def build_hat_cap(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    crown = _make_hair_cap("cap_dome", (0.0, 0.0, 0.916), (0.146, 0.142, 0.114), 0.34, 0.34, mats["hat_red"], col)
    panel = A._make_sphere("cap_front", (0.0, -0.064, 0.984), (0.088, 0.066, 0.046), 12, 8, mats["hat_white"], col)
    visor = A._make_sphere("cap_visor", (0.0, -0.142, 0.962), (0.112, 0.082, 0.014), 14, 6, mats["hat_red"], col, rot_xyz=(0.14, 0, 0))
    btn = A._make_sphere("cap_btn", (0.0, 0.0, 1.031), (0.018, 0.018, 0.014), 8, 6, mats["hat_white"], col)
    for p in (crown, panel, visor, btn):
        A._bind_rigid(p, arm, "Head")
    A._join_objs([crown, panel, visor, btn], "hat_cap", col)
    return arm


def build_hat_grad(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    band = A._make_lathe("gr_band", [(0.955, 0.132, 0.126), (1.005, 0.132, 0.126)], segs=18, mat=mats["hat_navy"], col=col)
    board = _make_box("gr_board", (0.0, 0.0, 1.015), (0.285, 0.285, 0.018), mats["hat_navy"], col, rot_xyz=(0, 0, math.pi / 4))
    btn = A._make_sphere("gr_btn", (0.0, 0.0, 1.028), (0.016, 0.016, 0.010), 8, 6, mats["crown_gold"], col)
    cord = A._make_tube_seg("gr_cord", (0.0, 0.0, 1.028), (0.145, -0.075, 1.010), 0.005, 0.005, 6, mats["crown_gold"], col)
    drop = A._make_tube_seg("gr_drop", (0.145, -0.075, 1.010), (0.155, -0.080, 0.925), 0.005, 0.005, 6, mats["crown_gold"], col)
    tassel = A._make_tube_seg("gr_tas", (0.155, -0.080, 0.935), (0.158, -0.082, 0.892), 0.010, 0.018, 8, mats["crown_gold"], col)
    for p in (band, board, btn, cord, drop, tassel):
        A._bind_rigid(p, arm, "Head")
    A._join_objs([band, board, btn, cord, drop, tassel], "hat_grad", col)
    return arm


def build_hat_crown(mats, col):
    arm = A.create_shared_rig("SharedRig", col)
    parts = [A._make_lathe("cr_band", [(0.978, 0.078, 0.078), (1.026, 0.084, 0.084)], segs=18, mat=mats["crown_gold"], col=col, cap_bot=False, cap_top=False)]
    for i in range(5):
        a = (i / 5.0) * 2.0 * math.pi - math.pi / 2
        px, py = 0.080 * math.cos(a), 0.080 * math.sin(a)
        parts.append(A._make_tube_seg(f"cr_pt_{i}", (px, py, 1.022), (px * 1.08, py * 1.08, 1.072), 0.022, 0.004, 6, mats["crown_gold"], col))
        parts.append(A._make_sphere(f"cr_tip_{i}", (px * 1.08, py * 1.08, 1.074), (0.009, 0.009, 0.009), 6, 6, mats["crown_gem"] if i == 0 else mats["star_gold"], col))
    for p in parts:
        A._bind_rigid(p, arm, "Head")
    A._join_objs(parts, "hat_crown", col)
    return arm


def _rebind_preview(cloth_col, base_arm, offset_xyz=(0.0, 0.0, 0.0)):
    ox, oy, oz = offset_xyz
    for o in list(cloth_col.objects):
        if o.type == 'MESH':
            if ox != 0.0 or oy != 0.0 or oz != 0.0:
                for v in o.data.vertices:
                    v.co.x += ox
                    v.co.y += oy
                    v.co.z += oz
                o.data.update()
            o.parent = base_arm
            for m in o.modifiers:
                if m.type == 'ARMATURE':
                    m.object = base_arm


def render_previews_and_proof():
    os.makedirs(PREVIEWS_DIR, exist_ok=True)
    hide_full = {"region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"}
    hide_shorts = {"region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"}

    # 1. base_shiba.png preview portrait
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats = build_extra_materials()
    cam = A._setup_studio()
    col = A.get_col("PrevShiba")
    arm = build_base_shiba(mats, col)
    sh_c = A.get_col("PSh")
    pa_c = A.get_col("PPa")
    fe_c = A.get_col("PFe")
    A.build_shared_shirt(mats, sh_c)
    build_pants_shorts(mats, pa_c)
    build_shoes_sneakers(mats, fe_c)
    _rebind_preview(sh_c, arm)
    _rebind_preview(pa_c, arm)
    _rebind_preview(fe_c, arm)
    A.set_clip_frame(arm, "idle", 1)
    A._hide_covered(col, hide_shorts)
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    A._point(cam, (0.38, -2.05, 0.72), (0.0, 0.0, 0.56))
    scene.render.filepath = os.path.join(PREVIEWS_DIR, "base_shiba.png")
    bpy.ops.render.render(write_still=True)

    # 2. Step C Proof Sheet: Front + Back across 4 styled combos!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats = build_extra_materials()
    cam = A._setup_studio()

    def _spawn_styled(x, base_fn, is_animal, hair_fn, face_fn, gl_fn, shirt_fn, pants_fn, shoes_fn, hat_fn, hat_off, hide_set):
        c = A.get_col(f"_C_{x}")
        arm = base_fn(mats, c)
        A.set_clip_frame(arm, "idle", 1)
        extras = [
            (hair_fn, (0, 0, 0)),
            (face_fn, (0, 0, 0)),
            (gl_fn, (0, 0, 0)),
            (shirt_fn, (0, 0, 0)),
            (pants_fn, (0, 0, 0)),
            (shoes_fn, (0, 0, 0)),
            (hat_fn, hat_off if is_animal else (0, 0, 0)),
        ]
        for idx, (fn, off) in enumerate(extras):
            if fn is None:
                continue
            ec = A.get_col(f"_E_{x}_{idx}")
            fn(mats, ec)
            _rebind_preview(ec, arm, off)
        A._hide_covered(c, hide_set)
        arm.location = Vector((x, 0.0, 0.0))

    # Human Scholar | Human Sporty | Cat Cap | Shiba Crown
    # NOTE: Blender Z is up, -Y is front (Three.js [0, y, z] -> Blender [0, -z, y])
    _spawn_styled(-1.14, A.build_base_human, False, build_hair_bob, build_face_blush, build_glasses_round, A.build_shared_shirt, A.build_shared_pants, build_shoes_loafers, build_hat_grad, (0, 0, 0), hide_full)
    _spawn_styled(-0.38, A.build_base_human, False, build_hair_spiky, build_face_bandaid, build_glasses_shades, build_shirt_hoodie, build_pants_shorts, build_shoes_sneakers, build_hat_cap, (0, 0, 0), hide_shorts)
    _spawn_styled( 0.38, A.build_base_cat, True, None, build_face_stars, build_glasses_round, build_shirt_hoodie, build_pants_shorts, build_shoes_sneakers, build_hat_cap, (0, -0.015, 0.040), hide_shorts)
    _spawn_styled( 1.14, build_base_shiba, True, None, build_face_blush, None, A.build_shared_shirt, build_pants_shorts, build_shoes_loafers, build_hat_crown, (0, 0, 0.028), hide_shorts)

    scene.render.resolution_x = 1600
    scene.render.resolution_y = 700
    A._point(cam, (0.0, -3.65, 1.05), (0.0, 0.0, 0.54))
    fp = os.path.join(BLENDER_DIR, "_step_c_front.png")
    scene.render.filepath = fp
    bpy.ops.render.render(write_still=True)

    A._point(cam, (0.0, 3.45, 1.05), (0.0, 0.0, 0.54))
    bp = os.path.join(BLENDER_DIR, "_step_c_back.png")
    scene.render.filepath = bp
    bpy.ops.render.render(write_still=True)

    fi = bpy.data.images.load(fp)
    bi = bpy.data.images.load(bp)
    fa = np.array(fi.pixels[:], dtype=np.float32).reshape(700, 1600, 4)
    ba = np.array(bi.pixels[:], dtype=np.float32).reshape(700, 1600, 4)
    bpy.data.images.remove(fi)
    bpy.data.images.remove(bi)
    bar = np.full((12, 1600, 4), [0.36, 0.17, 0.88, 1.0], dtype=np.float32)
    comp = np.concatenate([ba, bar, fa], axis=0)
    out = bpy.data.images.new("step_c_proof", width=1600, height=1412, alpha=True)
    out.colorspace_settings.name = 'Non-Color'
    out.pixels.foreach_set(comp.ravel())
    out.filepath_raw = os.path.join(BLENDER_DIR, "step_c_proof.png")
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    print(f"[PROOF] Saved {os.path.join(BLENDER_DIR, 'step_c_proof.png')}")


def main():
    jobs = [
        ("BaseShiba", BASES_DIR, "base_shiba.glb", build_base_shiba, True),
        ("HairBob", HAIR_DIR, "hair_bob.glb", build_hair_bob, False),
        ("HairSpiky", HAIR_DIR, "hair_spiky.glb", build_hair_spiky, False),
        ("HairPigtails", HAIR_DIR, "hair_pigtails.glb", build_hair_pigtails, False),
        ("FaceBlush", FACE_DIR, "face_blush.glb", build_face_blush, False),
        ("FaceStars", FACE_DIR, "face_stars.glb", build_face_stars, False),
        ("FaceBandaid", FACE_DIR, "face_bandaid.glb", build_face_bandaid, False),
        ("GlassesRound", GLASSES_DIR, "glasses_round.glb", build_glasses_round, False),
        ("GlassesShades", GLASSES_DIR, "glasses_shades.glb", build_glasses_shades, False),
        ("ShirtHoodie", CLOTHES_DIR, "shirt_hoodie.glb", build_shirt_hoodie, False),
        ("PantsShorts", CLOTHES_DIR, "pants_shorts.glb", build_pants_shorts, False),
        ("ShoesSneakers", SHOES_DIR, "shoes_sneakers.glb", build_shoes_sneakers, False),
        ("ShoesLoafers", SHOES_DIR, "shoes_loafers.glb", build_shoes_loafers, False),
        ("HatCap", HAT_DIR, "hat_cap.glb", build_hat_cap, False),
        ("HatGrad", HAT_DIR, "hat_grad.glb", build_hat_grad, False),
        ("HatCrown", HAT_DIR, "hat_crown.glb", build_hat_crown, False),
    ]
    for cname, out_dir, fname, fn, with_anim in jobs:
        os.makedirs(out_dir, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        col = A.get_col(cname)
        fn(build_extra_materials(), col)
        A.export_glb(col, os.path.join(out_dir, fname), with_animations=with_anim)

    render_previews_and_proof()
    print("[DONE] All 16 Step C GLBs + Shiba preview + proof sheet exported cleanly!")


if __name__ == "__main__":
    main()
