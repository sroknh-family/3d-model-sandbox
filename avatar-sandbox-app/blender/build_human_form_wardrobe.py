"""
Build Step 1B (Form 1 v2): Re-Fit All 13 Modular Wardrobe & Stylized Hair GLBs.

Imports HUMAN_FORM_SPEC & helpers read-only from `human_form_core.py` (which reuses the
canonical 22-bone SharedRig from `cartoon_rig_core.py` -> exact 0.000 IBM match).

Updated for Form 1 v2 proportions:
  - head.center = (0.0, 0.002, 0.834), rx=0.059, ry=0.068, rz=0.079
  - brow_z=0.851, eye_x=0.0218, eye_z=0.835, ear_x=0.058, ear_y=0.008, ear_z=0.829
  - arm: (0.102, 0.004, 0.672) -> (0.128, 0.008, 0.556) -> (0.136, -0.006, 0.446)
  - hip_x=0.058, sleek torso/waist (0.078 Classic / 0.072 Soft)
  - M_HumanHair matte clay: roughness=0.62, spec=0.20, coat=0.0

Exports (all <= 120,000 bytes, 0 animations, 22-bone SharedRig):
  Hair (4, rigid to Head, M_HumanHair):
    1. public/avatars/hair/hair_form_short.glb
    2. public/avatars/hair/hair_form_bob.glb
    3. public/avatars/hair/hair_form_long.glb
    4. public/avatars/hair/hair_form_ponytail.glb
  Shirts (3, hides region_torso & region_upper_arms, M_ShirtWhite):
    5. public/avatars/clothes/shirt_form_tee.glb
    6. public/avatars/clothes/shirt_form_school.glb
    7. public/avatars/clothes/shirt_form_hoodie.glb
  Bottoms (3, M_PantsNavy & M_PantsWaist):
    8. public/avatars/clothes/pants_form_trousers.glb
    9. public/avatars/clothes/pants_form_skirt.glb
   10. public/avatars/clothes/pants_form_shorts.glb
  Shoes & Glasses (3):
   11. public/avatars/shoes/shoes_form_sneakers.glb   (flush Z = 0.0000)
   12. public/avatars/shoes/shoes_form_loafers.glb    (flush Z = 0.0000)
   13. public/avatars/glasses/glasses_form_round.glb  (rigid to Head)

Run:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
    /Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/avatar-sandbox-app/blender/build_human_form_wardrobe.py
"""

import json
import math
import os
import struct
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Euler

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from human_form_core import (  # noqa: E402
    BASES_DIR,
    HAIR_DIR,
    CLOTHES_DIR,
    SHOES_DIR,
    GLASSES_DIR,
    HUMAN_FORM_SPEC,
    create_shared_rig,
    bind_rigid,
    bind_multi,
    export_glb,
    get_col,
    link,
    smooth_and_mat,
    smoothstep,
    join_objs,
    make_human_mat,
    build_human_materials,
    build_loft_shell,
    head_surface_y,
    _head_sculpt_point,
    _make_torso_pelvis_ring,
    _build_arm_segment_ring,
    _human_weight_fn,
    build_human_body,
    setup_human_studio,
    point_human_cam,
    render_to_path,
    _apply_pose,
)

MAX_BYTES = 120_000

EXPECTED_BONES = [
    "Hips", "Spine", "Chest", "Neck", "Head", "Ear.L", "Ear.R",
    "UpperArm.L", "LowerArm.L", "Hand.L",
    "UpperArm.R", "LowerArm.R", "Hand.R",
    "Tail_01", "Tail_02", "Tail_03",
    "Thigh.L", "Shin.L", "Foot.L",
    "Thigh.R", "Shin.R", "Foot.R",
]


# ---------------------------------------------------------------------------
# Scene & Materials Setup
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24


def make_wardrobe_mats():
    base = build_human_materials()

    def _tune(mat, roughness, spec, coat, metallic=0.0):
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = roughness
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        return mat

    # Exact matte clay hair shader requested for Form 1 v2
    _tune(base["hair"], 0.62, 0.20, 0.0)
    _tune(base["shirt_white"], 0.74, 0.18, 0.0)
    _tune(base["pants_navy"], 0.74, 0.18, 0.0)
    _tune(base["pants_waist"], 0.74, 0.18, 0.0)

    # Extra non-primary detail materials
    base["hair_band"] = make_human_mat("M_HairBand", "#262B36", roughness=0.72, spec=0.16, coat=0.0)
    base["shirt_trim"] = make_human_mat("M_ShirtTrim", "#EEF1F6", roughness=0.76, spec=0.16, coat=0.0)
    base["button"] = make_human_mat("M_ShirtButton", "#E9EEF5", roughness=0.34, spec=0.45, coat=0.10)
    base["drawstring"] = make_human_mat("M_Drawstring", "#EFE9DC", roughness=0.80, spec=0.12, coat=0.0)
    base["belt_leather"] = make_human_mat("M_BeltLeather", "#2A201B", roughness=0.46, spec=0.34, coat=0.08)
    base["belt_gold"] = make_human_mat("M_BeltGold", "#D8B458", roughness=0.22, spec=0.78, coat=0.10, metallic=0.88)
    base["safety_shorts"] = make_human_mat("M_SafetyShorts", "#1B222E", roughness=0.78, spec=0.14, coat=0.0)

    # Sneakers
    base["snk_upper"] = make_human_mat("M_SneakerUpper", "#EFF2F6", roughness=0.62, spec=0.22, coat=0.02)
    base["snk_accent"] = make_human_mat("M_SneakerAccent", "#334C7A", roughness=0.58, spec=0.24, coat=0.02)
    base["snk_sole"] = make_human_mat("M_SneakerSole", "#F7F8FA", roughness=0.68, spec=0.18, coat=0.0)
    base["snk_outsole"] = make_human_mat("M_SneakerOutsole", "#343A46", roughness=0.84, spec=0.12, coat=0.0)

    # Loafers
    base["lfr_leather"] = make_human_mat("M_LoaferLeather", "#231A17", roughness=0.30, spec=0.50, coat=0.18)
    base["lfr_sole"] = make_human_mat("M_LoaferSole", "#1A1513", roughness=0.74, spec=0.16, coat=0.0)

    # Glasses
    base["gls_metal"] = make_human_mat("M_GlassMetal", "#2C303A", roughness=0.24, spec=0.78, coat=0.12, metallic=0.88)
    gls_lens = make_human_mat("M_GlassLens", "#DCEBF8", roughness=0.06, spec=0.85, coat=0.45, metallic=0.0)
    bsdf = gls_lens.node_tree.nodes.get("Principled BSDF")
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = 0.14
    if hasattr(gls_lens, "blend_method"):
        gls_lens.blend_method = 'BLEND'
    base["gls_lens"] = gls_lens
    return base


# ---------------------------------------------------------------------------
# Envelope & Geometry Helpers
# ---------------------------------------------------------------------------
def head_env_point(nx, ny, nz, hs=None):
    """Outer envelope across BOTH Classic (soft=False) and Soft (soft=True) heads."""
    hs = hs or HUMAN_FORM_SPEC["head"]
    ctr = Vector(hs["center"])
    p_c = _head_sculpt_point(nx, ny, nz, hs, soft=False)
    p_s = _head_sculpt_point(nx, ny, nz, hs, soft=True)
    return p_c if (p_c - ctr).length_squared >= (p_s - ctr).length_squared else p_s


def head_front_env_y(x, z, hs=None):
    """Frontmost (-Y) surface across both Classic and Soft heads."""
    return min(head_surface_y(x, z, hs, soft=False), head_surface_y(x, z, hs, soft=True))


def interp_torso_params(z):
    """Interpolate HUMAN_FORM_SPEC['torso_pelvis_rings'] smoothly at any Z in [0.422, 0.726]."""
    rings = HUMAN_FORM_SPEC["torso_pelvis_rings"]
    if z <= rings[0][0]:
        return rings[0][1:6]
    if z >= rings[-1][0]:
        return rings[-1][1:6]
    for i in range(len(rings) - 1):
        z0 = rings[i][0]
        z1 = rings[i + 1][0]
        if z0 <= z <= z1:
            t = (z - z0) / max(z1 - z0, 1e-6)
            return tuple(rings[i][k] * (1.0 - t) + rings[i + 1][k] * t for k in range(1, 6))
    return rings[-1][1:6]


def torso_env_ring(z, segs=20, radial_off=0.007, y_front_extra=0.0, y_back_extra=0.0,
                   rx_extra=0.0, ry_extra=0.0):
    """Outer cross-section ring clearing BOTH Classic and Soft torso/pelvis with cloth offset."""
    rx, ry, cy, cf, gb = interp_torso_params(z)
    rc = _make_torso_pelvis_ring(z, rx, ry, cy, cf, gb, segs, soft=False)
    rs = _make_torso_pelvis_ring(z, rx, ry, cy, cf, gb, segs, soft=True)
    out = []
    for s in range(segs):
        pc, ps = rc[s], rs[s]
        dc = (pc[0]) ** 2 + (pc[1] - cy) ** 2
        ds = (ps[0]) ** 2 + (ps[1] - cy) ** 2
        px, py, _ = pc if dc >= ds else ps
        dx, dy = px, py - cy
        ln = math.hypot(dx, dy)
        if ln > 1e-6:
            nx, ny = dx / ln, dy / ln
        else:
            nx, ny = math.cos((s / segs) * 2.0 * math.pi), math.sin((s / segs) * 2.0 * math.pi)
        px += nx * (radial_off + rx_extra * abs(nx))
        py += ny * (radial_off + ry_extra * abs(ny))
        if ny < 0.0:
            py += ny * y_front_extra
        elif ny > 0.0:
            py += ny * y_back_extra
        out.append((px, py, z))
    return out


def interp_arm_radii(t, radii_table):
    if t <= radii_table[0][0]:
        return radii_table[0][1], radii_table[0][2]
    if t >= radii_table[-1][0]:
        return radii_table[-1][1], radii_table[-1][2]
    for i in range(len(radii_table) - 1):
        t0, rx0, ry0 = radii_table[i]
        t1, rx1, ry1 = radii_table[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-6)
            return rx0 * (1.0 - u) + rx1 * u, ry0 * (1.0 - u) + ry1 * u
    return radii_table[-1][1], radii_table[-1][2]


def interp_leg_ring(z, side_sign, segs=14, radial_off=0.0, region="thigh", min_rx=0.0, min_ry=0.0):
    ls = HUMAN_FORM_SPEC["leg"]
    hip_x = ls["hip_x"]
    table = ls["thigh_rings"] if region == "thigh" else ls["shin_rings"]
    if z >= table[0][0]:
        _, rx, ry, cx, cy = table[0]
    elif z <= table[-1][0]:
        _, rx, ry, cx, cy = table[-1]
    else:
        rx, ry, cx, cy = table[-1][1:]
        for i in range(len(table) - 1):
            z0 = table[i][0]
            z1 = table[i + 1][0]
            if z1 <= z <= z0:
                u = (z0 - z) / max(z0 - z1, 1e-6)
                rx = table[i][1] * (1.0 - u) + table[i + 1][1] * u
                ry = table[i][2] * (1.0 - u) + table[i + 1][2] * u
                cx = table[i][3] * (1.0 - u) + table[i + 1][3] * u
                cy = table[i][4] * (1.0 - u) + table[i + 1][4] * u
                break
    rx = max(rx + radial_off, min_rx)
    ry = max(ry + radial_off, min_ry)
    return [
        (side_sign * (hip_x + cx) + rx * math.cos((s / segs) * 2.0 * math.pi),
         cy + ry * math.sin((s / segs) * 2.0 * math.pi),
         z)
        for s in range(segs)
    ]


def _make_tube(name, pts_r, mat, col, segs=10, closed=False, cap_ends=True):
    """Build smooth elliptical or circular tube loft along pts_r = [(x,y,z,rx[,ry]), ...]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    n = len(pts_r)
    rings = []
    for i, item in enumerate(pts_r):
        p = Vector(item[:3])
        rx = item[3]
        ry = item[4] if len(item) > 4 else rx
        if closed:
            p_prev = Vector(pts_r[(i - 1) % n][:3])
            p_next = Vector(pts_r[(i + 1) % n][:3])
            tang = (p_next - p_prev).normalized()
        elif i == 0:
            tang = (Vector(pts_r[1][:3]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts_r[-2][:3])).normalized()
        else:
            tang = (Vector(pts_r[i + 1][:3]) - Vector(pts_r[i - 1][:3])).normalized()
        if tang.length < 1e-6:
            tang = Vector((0, 0, 1))
        ref = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        su = tang.cross(ref).normalized()
        sv = tang.cross(su).normalized()
        rings.append([
            bm.verts.new(p + su * (rx * math.cos((s / segs) * 2.0 * math.pi))
                           + sv * (ry * math.sin((s / segs) * 2.0 * math.pi)))
            for s in range(segs)
        ])
    limit = n if closed else n - 1
    for i in range(limit):
        ra, rb = rings[i], rings[(i + 1) % n]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    if not closed and cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_strand_ribbon(name, pts_wr, mat, col, segs=6):
    """Smooth flat-oval band aligned outward from head center (for straps, plackets, stripes)."""
    hs = HUMAN_FORM_SPEC["head"]
    ctr = Vector(hs["center"])
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    n = len(pts_wr)
    rings = []
    for i, item in enumerate(pts_wr):
        p = Vector(item[:3])
        hw, ht = item[3], item[4]
        if i == 0:
            tang = (Vector(pts_wr[1][:3]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts_wr[-2][:3])).normalized()
        else:
            tang = (Vector(pts_wr[i + 1][:3]) - Vector(pts_wr[i - 1][:3])).normalized()
        rad = Vector((p.x - ctr.x, p.y - ctr.y, (p.z - ctr.z) * 0.45))
        if rad.length < 1e-5:
            rad = Vector((0, -1, 0))
        rad.normalize()
        out = (rad - tang * rad.dot(tang))
        if out.length < 1e-5:
            out = Vector((0, -1, 0))
        out.normalize()
        side = tang.cross(out).normalized()
        rings.append([
            bm.verts.new(p + side * (hw * math.cos((s / segs) * 2.0 * math.pi))
                           + out * (ht * math.sin((s / segs) * 2.0 * math.pi)))
            for s in range(segs)
        ])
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


def _make_smooth_hair_cap(name, mat, col, front_z=0.874, side_z=0.848, back_z=0.784,
                          crown_extra=0.0110, rim_thick=0.0044, segs_u=26, rings_v=9):
    """Smooth bold stylized clay scalp cap hugging outer envelope of BOTH Classic & Soft v2 heads."""
    hs = HUMAN_FORM_SPEC["head"]
    ctr = Vector(hs["center"])
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi  # 0=+X, pi/2=+Y(back), -pi/2=-Y(front)
            front_w = max(0.0, -math.sin(phi))
            back_w = max(0.0, math.sin(phi))
            side_w = abs(math.cos(phi))
            rim_z = (
                front_z * (front_w ** 1.15)
                + back_z * (back_w ** 1.15)
                + side_z * (side_w ** 1.15)
            ) / max(front_w ** 1.15 + back_w ** 1.15 + side_w ** 1.15, 1e-4)

            # Gentle temple framing dip across forehead corners while staying above brows (0.851)
            if front_w > 0.05:
                rim_z -= 0.009 * (side_w ** 1.35) * front_w
            # Ear-top arch when side_z sits near ear top (0.847) so ears remain cleanly uncovered
            if side_z >= 0.842:
                ear_arch = math.exp(-((abs(math.cos(phi)) - 0.96) / 0.20) ** 2)
                rim_z += 0.006 * ear_arch

            nz_rim = max(-0.88, min(0.88, (rim_z - ctr.z) / hs["rz"]))
            theta_rim = math.asin(nz_rim)
            theta = theta_rim + t * (math.pi * 0.485 - theta_rim)
            nz = math.sin(theta)
            r_xy = math.cos(theta)
            nx = r_xy * math.cos(phi)
            ny = r_xy * math.sin(phi)

            p = head_env_point(nx, ny, nz, hs)
            d = (p - ctr).normalized()
            thick = rim_thick + crown_extra * math.sin(t * math.pi * 0.68)
            ring.append(bm.verts.new(p + d * thick))
        rings.append(ring)

    for iv in range(rings_v - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_ellipsoid(name, center, radii, seg_u, seg_v, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rm = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rx, ry, rz = radii
    for v in bm.verts:
        v.co = rm @ Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz)) + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _build_skin_arm_lower(prefix, t_start, mats, col, segs=12):
    """Rebuild bare lower upper-arm skin from sleeve overlap down to EXACT elbow ring."""
    a_spec = HUMAN_FORM_SPEC["arm"]
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sh = Vector((sx * a_spec["shoulder"][0], a_spec["shoulder"][1], a_spec["shoulder"][2]))
        el = Vector((sx * a_spec["elbow"][0], a_spec["elbow"][1], a_spec["elbow"][2]))
        wr = Vector((sx * a_spec["wrist"][0], a_spec["wrist"][1], a_spec["wrist"][2]))
        t_up = (el - sh).normalized()
        t_lo = (wr - el).normalized()
        t_elbow = (t_up + t_lo).normalized()

        ts = [t_start, (t_start + 1.0) * 0.5, 1.0]
        rings = []
        for idx, t in enumerate(ts):
            rx, ry = interp_arm_radii(t, a_spec["upper_radii"])
            p = sh.lerp(el, t)
            tang = t_elbow if idx == len(ts) - 1 else t_up
            rings.append(_build_arm_segment_ring(p, tang, rx, ry, segs))
        parts.append(build_loft_shell(f"{prefix}_arm_skin_{side}", rings, segs, mats["skin"], col,
                                      cap_bot=True, cap_top=False))
    return parts


def _sharpen_edges(obj, angle_deg=52.0):
    """Split sharp fabric edges so solidified collars, pockets & pleats never get dark Gouraud shading."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    thresh = math.radians(angle_deg)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thresh]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)
    bm.to_mesh(me)
    bm.free()


def _set_cylindrical_normals(obj, center_x_fn, z_min, z_max):
    """Smooth radial XY normals on split-boundary rings to minimize shading creases."""
    me = obj.data
    me.update()
    norms = [v.normal.copy() for v in me.vertices]
    for i, v in enumerate(me.vertices):
        if z_min <= v.co.z <= z_max:
            cx = center_x_fn(v.co.x)
            n = Vector((v.co.x - cx, v.co.y, 0.0))
            if n.length > 1e-5:
                norms[i] = n.normalized()
    me.normals_split_custom_set_from_vertices(norms)


def _set_knee_matched_normals(obj, side_sign, z_target=0.235, region="thigh"):
    """Match vertex normals along the split knee/ankle ring to the analytic loft slope."""
    ls = HUMAN_FORM_SPEC["leg"]
    hip_x = ls["hip_x"]
    table = ls["thigh_rings"] if region == "thigh" else ls["shin_rings"]
    # Estimate radial slope dr/dz right at z_target using adjacent table entries
    dz_slope = 0.0
    for i in range(len(table) - 1):
        z0, rx0, ry0, _, _ = table[i]
        z1, rx1, ry1, _, _ = table[i + 1]
        if z1 <= z_target <= z0 and abs(z0 - z1) > 1e-5:
            dz_slope = ((rx0 + ry0) - (rx1 + ry1)) * 0.5 / (z0 - z1)
            break
    # Also blend with adjacent ring on the opposite side of the split if available
    other = ls["shin_rings"] if region == "thigh" else ls["thigh_rings"]
    dz_other = dz_slope
    for i in range(len(other) - 1):
        z0, rx0, ry0, _, _ = other[i]
        z1, rx1, ry1, _, _ = other[i + 1]
        if z1 <= z_target <= z0 and abs(z0 - z1) > 1e-5:
            dz_other = ((rx0 + ry0) - (rx1 + ry1)) * 0.5 / (z0 - z1)
            break
    nz_avg = -0.5 * (dz_slope + dz_other)

    me = obj.data
    me.update()
    norms = [v.normal.copy() for v in me.vertices]
    cx = side_sign * hip_x
    for i, v in enumerate(me.vertices):
        if abs(v.co.z - z_target) <= 0.002:
            n = Vector((v.co.x - cx, v.co.y, 0.0))
            if n.length > 1e-5:
                n.normalize()
                n.z = nz_avg * 0.65
                norms[i] = n.normalized()
    me.normals_split_custom_set_from_vertices(norms)


def _build_skin_thigh_lower(prefix, z_top, mats, col, segs=14):
    """Rebuild bare lower thigh skin from shorts/skirt hem overlap down to EXACT knee ring."""
    parts = []
    zs = [z_top, (z_top + 0.235) * 0.5, 0.235]
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        rings = [interp_leg_ring(z, sx, segs=segs, radial_off=0.0, region="thigh") for z in zs]
        obj = build_loft_shell(f"{prefix}_thigh_skin_{side}", rings, segs, mats["skin"], col,
                               cap_bot=False, cap_top=True)
        _set_knee_matched_normals(obj, sx, z_target=0.235, region="thigh")
        parts.append(obj)
    return parts


def _build_skin_ankle_collar(prefix, z_top, mats, col, segs=14, radial_off=0.0):
    """Short bare ankle skin collar matching EXACT z=0.055 ankle ring."""
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        rings = [
            interp_leg_ring(0.055, sx, segs=segs, radial_off=radial_off, region="shin"),
            interp_leg_ring(z_top, sx, segs=segs, radial_off=radial_off, region="shin"),
        ]
        obj = build_loft_shell(f"{prefix}_ankle_skin_{side}", rings, segs, mats["skin"], col,
                               cap_bot=False, cap_top=True)
        _set_knee_matched_normals(obj, sx, z_target=0.055, region="shin")
        parts.append(obj)
    return parts


def _skirt_weights(co):
    """Smooth directional + vertical weights so A-line skirt lifts cleanly over seated thighs."""
    x, y, z = co.x, co.y, co.z
    if z >= 0.480:
        w_spine = smoothstep(0.478, 0.514, z)
        return {"Spine": w_spine * 0.25, "Hips": 1.0 - w_spine * 0.25}
    side_blend = smoothstep(-0.024, 0.024, x)
    front_t = smoothstep(0.028, -0.044, y)
    max_leg = 0.62 + 0.36 * front_t
    t_leg = smoothstep(0.480, 0.390, z) * max_leg
    w_hip = 1.0 - t_leg
    return {
        "Hips": w_hip,
        "Thigh.L": t_leg * side_blend,
        "Thigh.R": t_leg * (1.0 - side_blend),
    }


def _garment_torso_weights(co):
    return _human_weight_fn(co, role="torso")


def _garment_arm_weights(co):
    """Use EXACT v2 arm coordinates directly from HUMAN_FORM_SPEC['arm']!"""
    a_spec = HUMAN_FORM_SPEC["arm"]
    ax, y, z = abs(co.x), co.y, co.z
    side = "L" if co.x >= 0 else "R"
    sh = Vector(a_spec["shoulder"])
    el = Vector(a_spec["elbow"])
    wr = Vector(a_spec["wrist"])
    p_abs = Vector((ax, y, z))
    u_vec = el - sh
    t_u = (p_abs - sh).dot(u_vec) / max(u_vec.length_squared, 1e-6)
    l_vec = wr - el
    t_l = (p_abs - el).dot(l_vec) / max(l_vec.length_squared, 1e-6)
    if t_u < 0.72:
        if z > 0.624 and ax < 0.124 and t_u < 0.36:
            w_arm = smoothstep(0.084, 0.120, ax)
            return {f"UpperArm.{side}": w_arm, "Chest": 1.0 - w_arm}
        return {f"UpperArm.{side}": 1.0}
    if t_l < 0.32:
        d_el = (p_abs - el).dot((u_vec.normalized() + l_vec.normalized()).normalized())
        w_low = smoothstep(-0.024, 0.024, d_el)
        return {f"LowerArm.{side}": w_low, f"UpperArm.{side}": 1.0 - w_low}
    if t_l > 0.72:
        d_wr = (p_abs - wr).dot(l_vec.normalized())
        w_hand = smoothstep(-0.015, 0.015, d_wr)
        return {f"Hand.{side}": w_hand, f"LowerArm.{side}": 1.0 - w_hand}
    return {f"LowerArm.{side}": 1.0}


# ---------------------------------------------------------------------------
# HAIR BUILDERS (4 Clean Bold Stylized Clay Hairstyles — Rigid to Head, M_HumanHair)
# ---------------------------------------------------------------------------
def build_hair_form_short(mats, col, arm):
    """Bold clean stylized modern short sweep crop clearing brows (brow_z=0.851)."""
    parts = [
        _make_smooth_hair_cap("_hfs_cap", mats["hair"], col,
                              front_z=0.874, side_z=0.848, back_z=0.784,
                              crown_extra=0.0110, rim_thick=0.0044, segs_u=24, rings_v=8)
    ]

    # Clean bold sculpted clay masses sweeping smoothly into scalp cap (zero ridge/spikes!)
    locks = [
        # Main sleek sweeping crown-to-left-temple volume tucked snugly along skull contour
        [(-0.044, -0.015, 0.882, 0.018, 0.009), (-0.014, -0.036, 0.890, 0.024, 0.010),
         ( 0.019, -0.044, 0.886, 0.023, 0.010), ( 0.045, -0.033, 0.873, 0.016, 0.009),
         ( 0.056, -0.018, 0.854, 0.009, 0.007)],
        # Smooth layered front tuft clearing brows cleanly (z >= 0.862 vs brow_z = 0.851!)
        [(-0.028, -0.044, 0.882, 0.016, 0.009), ( 0.000, -0.058, 0.876, 0.020, 0.009),
         ( 0.029, -0.052, 0.870, 0.017, 0.008), ( 0.048, -0.035, 0.860, 0.010, 0.007)],
        # Complementary subtle right-temple tuft balancing the side part
        [(-0.024, -0.043, 0.881, 0.013, 0.008), (-0.046, -0.036, 0.870, 0.012, 0.007),
         (-0.055, -0.018, 0.852, 0.008, 0.006)],
        # Smooth rounded crown fullness hugging cap (no protruding ridge!)
        [(-0.036,  0.016, 0.891, 0.026, 0.010), ( 0.000,  0.008, 0.899, 0.032, 0.011),
         ( 0.036,  0.016, 0.891, 0.026, 0.010)],
        # Clean tapered rounded sideburns sitting just ahead of ears (ear_x=0.058, y=0.008, z=0.829)
        [(-0.056, -0.011, 0.854, 0.008, 0.007), (-0.055, -0.005, 0.836, 0.005, 0.005)],
        [( 0.056, -0.011, 0.854, 0.008, 0.007), ( 0.055, -0.005, 0.836, 0.005, 0.005)],
        # Smooth rounded nape fullness
        [(-0.035,  0.046, 0.846, 0.020, 0.016), ( 0.000,  0.057, 0.820, 0.030, 0.017),
         ( 0.035,  0.046, 0.846, 0.020, 0.016)],
    ]
    for i, pts in enumerate(locks):
        parts.append(_make_tube(f"_hfs_lk_{i}", pts, mats["hair"], col, segs=10))

    hair = join_objs(parts, "hair_form_short", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_form_bob(mats, col, arm):
    """Smooth sculpted stylized chin-length bob with crisp 360° volume & zero under-chin bleed."""
    hs = HUMAN_FORM_SPEC["head"]
    cx, cy, _ = hs["center"]
    parts = [
        _make_smooth_hair_cap("_hfb_cap", mats["hair"], col,
                              front_z=0.876, side_z=0.842, back_z=0.778,
                              crown_extra=0.0118, rim_thick=0.0046, segs_u=24, rings_v=8)
    ]

    # Silky-smooth continuous stylized bob shell curving gently inward above chin bottom (0.755)
    mesh = bpy.data.meshes.new("_hfb_bob")
    bob = bpy.data.objects.new("_hfb_bob", mesh)
    link(bob, col)
    bm = bmesh.new()
    u_segs = 22
    phi_start = math.radians(-26.0)
    phi_end = math.radians(206.0)
    levels = [
        # (z, r_scale_x, r_scale_y, y_shift)
        (0.884, 1.04, 1.06, 0.002),
        (0.860, 1.18, 1.16, 0.004),
        (0.830, 1.24, 1.20, 0.006),  # plush rounded cheek/side volume
        (0.802, 1.20, 1.16, 0.009),
        (0.782, 1.09, 1.06, 0.011),  # smooth inward curl along jaw
        (0.768, 0.96, 0.94, 0.013),  # stays strictly clean outside neck & clear of under-chin
    ]
    v_rings = []
    for z, rx_s, ry_s, ys in levels:
        ring = []
        for iu in range(u_segs):
            t = iu / (u_segs - 1)
            phi = phi_start + t * (phi_end - phi_start)
            edge_round = 1.0 - 0.07 * ((2.0 * t - 1.0) ** 4)
            px = cx + math.cos(phi) * hs["rx"] * rx_s * edge_round
            py = cy + math.sin(phi) * hs["ry"] * ry_s * edge_round + ys
            ring.append(bm.verts.new((px, py, z)))
        v_rings.append(ring)
    for iv in range(len(v_rings) - 1):
        ra, rb = v_rings[iv], v_rings[iv + 1]
        for iu in range(u_segs - 1):
            bm.faces.new((ra[iu], ra[iu + 1], rb[iu + 1], rb[iu]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.014)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(bob, mats["hair"])
    parts.append(bob)

    # Broad smooth S-curved side-parted clay fringe volumes tucked cleanly into bob sides
    bang_l = [
        (-0.004, -0.020, 0.904, 0.020, 0.014),
        ( 0.020, -0.049, 0.888, 0.024, 0.015),
        ( 0.046, -0.042, 0.860, 0.022, 0.015),
        ( 0.062, -0.020, 0.826, 0.020, 0.015),
        ( 0.062, -0.008, 0.794, 0.015, 0.013),
    ]
    bang_r = [
        (-0.004, -0.020, 0.904, 0.020, 0.014),
        (-0.029, -0.047, 0.887, 0.024, 0.015),
        (-0.051, -0.038, 0.858, 0.022, 0.015),
        (-0.062, -0.018, 0.824, 0.020, 0.015),
        (-0.062, -0.008, 0.794, 0.015, 0.013),
    ]
    parts.append(_make_tube("_hfb_bl", bang_l, mats["hair"], col, segs=10))
    parts.append(_make_tube("_hfb_br", bang_r, mats["hair"], col, segs=10))

    hair = join_objs(parts, "hair_form_bob", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_form_long(mats, col, arm):
    """Bold smooth stylized long layered hair draping cleanly behind shoulders & hoodie back hood."""
    hs = HUMAN_FORM_SPEC["head"]
    cx, cy, _ = hs["center"]
    parts = [
        _make_smooth_hair_cap("_hfl_cap", mats["hair"], col,
                              front_z=0.876, side_z=0.842, back_z=0.778,
                              crown_extra=0.0122, rim_thick=0.0046, segs_u=24, rings_v=8)
    ]

    # Smooth bold stylized long back curtain — clears BOTH sloping shoulders AND hoodie hood (y >= 0.095!)
    mesh = bpy.data.meshes.new("_hfl_drape")
    drape = bpy.data.objects.new("_hfl_drape", mesh)
    link(drape, col)
    bm = bmesh.new()
    u_segs = 22
    phi_start = math.radians(-14.0)
    phi_end = math.radians(194.0)
    levels = [
        # (z, rx_s, ry_s, y_shift, wave_amp)
        (0.884, 1.04, 1.06, 0.002, 0.000),
        (0.854, 1.21, 1.18, 0.006, 0.001),
        (0.816, 1.25, 1.20, 0.012, 0.003),
        (0.768, 1.22, 1.16, 0.022, 0.004),
        (0.720, 1.30, 1.12, 0.036, 0.005),
        (0.674, 1.42, 1.08, 0.048, 0.005),
        (0.630, 1.38, 1.00, 0.056, 0.004),
        (0.594, 1.20, 0.88, 0.060, 0.003),
    ]
    v_rings = []
    n_lvl = len(levels)
    for iv, (z, rx_s, ry_s, ys, wamp) in enumerate(levels):
        ring = []
        bot_t = max(0.0, (iv - (n_lvl - 3)) / 2.0)  # smoothly round bottom 3 rows!
        for iu in range(u_segs):
            u = iu / (u_segs - 1)
            phi = phi_start + u * (phi_end - phi_start)
            wave_off = wamp * math.sin(u * math.pi * 3.0 + z * 18.0)
            px = cx + math.cos(phi) * hs["rx"] * rx_s
            py = cy + math.sin(phi) * hs["ry"] * ry_s + ys + wave_off
            # Hard clearance behind upper back AND compact hoodie hood (hood outer back ~ 0.090 at z=0.65..0.71)
            if z < 0.745:
                t_b = smoothstep(0.745, 0.680, z)
                back_min = 0.088 + 0.014 * smoothstep(0.720, 0.640, z)
                py = max(py, py * (1.0 - t_b) + back_min * t_b)
                side_w = abs(math.cos(phi))
                if z < 0.710 and side_w > 0.60:
                    py = max(py, 0.072 + 0.022 * smoothstep(0.710, 0.635, z))
            # Soft rounded U-curve hem at bottom (never a straight ruler cut!)
            pz = z - bot_t * 0.026 * (math.sin(u * math.pi) ** 1.35)
            ring.append(bm.verts.new((px, py, pz)))
        v_rings.append(ring)
    for iv in range(len(v_rings) - 1):
        ra, rb = v_rings[iv], v_rings[iv + 1]
        for iu in range(u_segs - 1):
            bm.faces.new((ra[iu], ra[iu + 1], rb[iu + 1], rb[iu]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.013)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(drape, mats["hair"])
    parts.append(drape)

    # Bold sculpted face-framing front locks curving cleanly forward of shoulders above clavicles
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        face_lock = [
            (sx * 0.005, -0.024, 0.904, 0.016, 0.012),
            (sx * 0.030, -0.048, 0.884, 0.019, 0.013),
            (sx * 0.056, -0.032, 0.848, 0.018, 0.013),
            (sx * 0.068, -0.012, 0.800, 0.017, 0.012),
            (sx * 0.068,  0.004, 0.748, 0.014, 0.010),
            (sx * 0.062,  0.016, 0.708, 0.009, 0.007),
        ]
        parts.append(_make_tube(f"_hfl_fl_{tag}", face_lock, mats["hair"], col, segs=8))

    hair = join_objs(parts, "hair_form_long", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_form_ponytail(mats, col, arm):
    """Sleek stylized pulled-back crown + bold swooping high ponytail + elastic band."""
    parts = [
        _make_smooth_hair_cap("_hfp_cap", mats["hair"], col,
                              front_z=0.874, side_z=0.846, back_z=0.786,
                              crown_extra=0.0090, rim_thick=0.0042, segs_u=24, rings_v=8)
    ]

    gather_y, gather_z = 0.072, 0.872
    # Broad smooth pulled-back clay bands hugging the crown into the elastic
    crown_sweeps = [
        [(-0.024, -0.040, 0.878, 0.014, 0.009), (-0.018,  0.002, 0.916, 0.019, 0.011),
         (-0.010,  0.048, 0.902, 0.016, 0.010), (-0.004, gather_y - 0.006, gather_z + 0.002, 0.011, 0.009)],
        [( 0.024, -0.040, 0.878, 0.014, 0.009), ( 0.018,  0.002, 0.916, 0.019, 0.011),
         ( 0.010,  0.048, 0.902, 0.016, 0.010), ( 0.004, gather_y - 0.006, gather_z + 0.002, 0.011, 0.009)],
        [( 0.000, -0.044, 0.880, 0.016, 0.010), ( 0.000,  0.000, 0.920, 0.021, 0.012),
         ( 0.000,  0.048, 0.904, 0.018, 0.011), ( 0.000, gather_y - 0.004, gather_z + 0.002, 0.012, 0.009)],
    ]
    for i, pts in enumerate(crown_sweeps):
        parts.append(_make_tube(f"_hfp_sw_{i}", pts, mats["hair"], col, segs=8))

    # Clean tapered side locks framing temples smoothly back to ears
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        side = [
            (sx * 0.055, -0.016, 0.860, 0.009, 0.007),
            (sx * 0.057, -0.006, 0.840, 0.006, 0.005),
        ]
        parts.append(_make_tube(f"_hfp_sd_{tag}", side, mats["hair"], col, segs=6))

    # Fabric elastic hair band (closed torus)
    band_pts = []
    segs_b = 14
    tilt = math.radians(-28.0)
    for i in range(segs_b):
        a = (i / segs_b) * 2.0 * math.pi
        lx = 0.0170 * math.cos(a)
        ly = 0.0170 * math.sin(a)
        band_pts.append((lx, gather_y + ly * math.cos(tilt), gather_z + ly * math.sin(tilt), 0.0056))
    parts.append(_make_tube("_hfp_band", band_pts, mats["hair_band"], col, segs=7, closed=True))

    # Bold smooth swooping high ponytail body clearing back & hoodie hood cleanly
    tail_main = [
        (0.0, gather_y - 0.004, gather_z + 0.002, 0.014, 0.014),
        (0.0, 0.098, 0.884, 0.025, 0.022),
        (0.0, 0.128, 0.858, 0.031, 0.025),
        (0.0, 0.145, 0.812, 0.030, 0.023),
        (0.0, 0.150, 0.764, 0.024, 0.018),
        (0.0, 0.142, 0.720, 0.016, 0.012),
        (0.0, 0.128, 0.684, 0.007, 0.005),
    ]
    parts.append(_make_tube("_hfp_tail", tail_main, mats["hair"], col, segs=12))

    # Sculpted secondary outer curl giving bold stylized silhouette
    tail_sub = [
        (0.012, 0.096, 0.880, 0.013, 0.010),
        (0.020, 0.126, 0.844, 0.015, 0.011),
        (0.021, 0.142, 0.790, 0.012, 0.009),
        (0.014, 0.132, 0.738, 0.006, 0.0045),
    ]
    parts.append(_make_tube("_hfp_tail_s", tail_sub, mats["hair"], col, segs=8))

    hair = join_objs(parts, "hair_form_ponytail", col)
    bind_rigid(hair, arm, "Head")
    return hair


# ---------------------------------------------------------------------------
# SHIRT BUILDERS (3 GLBs — smooth sloping human shoulders, relaxed v2 arms, M_ShirtWhite)
# ---------------------------------------------------------------------------
def _build_short_sleeve_with_skin(prefix, t_end, sleeve_off, mat_shirt, mat_trim, mats, col, segs=12):
    """Build smooth sloping short sleeves (NO football pads!) + bare lower upper-arm skin to elbow."""
    a_spec = HUMAN_FORM_SPEC["arm"]
    shirt_parts = []
    trim_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sh = Vector((sx * a_spec["shoulder"][0], a_spec["shoulder"][1], a_spec["shoulder"][2]))
        el = Vector((sx * a_spec["elbow"][0], a_spec["elbow"][1], a_spec["elbow"][2]))
        t_up = (el - sh).normalized()

        # Continuous smooth sloping shoulder-to-sleeve loft (zero square corners, zero pads!)
        t_slope = Vector((sx * 0.72, 0.0, -0.69)).normalized()
        t_blend = (t_slope * 0.50 + t_up * 0.50).normalized()
        rx0, ry0 = interp_arm_radii(0.00, a_spec["upper_radii"])
        rx18, ry18 = interp_arm_radii(0.18, a_spec["upper_radii"])
        s_rings = [
            _build_arm_segment_ring(sh + Vector((-sx * 0.022, 0.0,  0.004)), t_slope, rx0 * 0.86 + sleeve_off * 0.45, ry0 * 0.88 + sleeve_off * 0.45, segs),
            _build_arm_segment_ring(sh + Vector((-sx * 0.009, 0.0,  0.002)), t_blend, rx0 * 0.94 + sleeve_off * 0.75, ry0 * 0.95 + sleeve_off * 0.75, segs),
            _build_arm_segment_ring(sh + Vector(( sx * 0.000, 0.0, -0.003)), (t_blend + t_up).normalized(), rx0 + sleeve_off * 0.95, ry0 + sleeve_off * 0.95, segs),
            _build_arm_segment_ring(sh.lerp(el, 0.18), t_up, rx18 + sleeve_off, ry18 + sleeve_off, segs),
            _build_arm_segment_ring(sh.lerp(el, t_end * 0.60), t_up,
                                    interp_arm_radii(t_end * 0.60, a_spec["upper_radii"])[0] + sleeve_off,
                                    interp_arm_radii(t_end * 0.60, a_spec["upper_radii"])[1] + sleeve_off, segs),
            _build_arm_segment_ring(sh.lerp(el, t_end), t_up,
                                    interp_arm_radii(t_end, a_spec["upper_radii"])[0] + sleeve_off,
                                    interp_arm_radii(t_end, a_spec["upper_radii"])[1] + sleeve_off, segs),
        ]
        shirt_parts.append(build_loft_shell(f"{prefix}_slv_{side}", s_rings, segs, mat_shirt, col,
                                            cap_bot=True, cap_top=False))

        # Crisp hemmed cuff band with clean return edge
        rx_c, ry_c = interp_arm_radii(t_end, a_spec["upper_radii"])
        c_rings = [
            _build_arm_segment_ring(sh.lerp(el, t_end - 0.10), t_up, rx_c + sleeve_off + 0.0016, ry_c + sleeve_off + 0.0016, segs),
            _build_arm_segment_ring(sh.lerp(el, t_end + 0.01), t_up, rx_c + sleeve_off + 0.0016, ry_c + sleeve_off + 0.0016, segs),
            _build_arm_segment_ring(sh.lerp(el, t_end + 0.01), t_up, rx_c + 0.0014, ry_c + 0.0014, segs),
        ]
        trim_parts.append(build_loft_shell(f"{prefix}_cuff_{side}", c_rings, segs, mat_trim, col))

    skin_parts = _build_skin_arm_lower(prefix, max(0.28, t_end - 0.12), mats, col, segs=segs)
    return shirt_parts, trim_parts, skin_parts


def build_shirt_form_tee(mats, col, arm):
    """Clean fitted crew-neck tee with +9mm+ untucked lower hem clearance over belt buckle."""
    rings = [
        torso_env_ring(0.480, segs=20, radial_off=0.0160),
        torso_env_ring(0.502, segs=20, radial_off=0.0166),  # clears recessed belt buckle (0.0074) by +9.2mm!
        torso_env_ring(0.526, segs=20, radial_off=0.0128),
        torso_env_ring(0.562, segs=20, radial_off=0.0078),
        torso_env_ring(0.606, segs=20, radial_off=0.0070),
        torso_env_ring(0.648, segs=20, radial_off=0.0068),
        torso_env_ring(0.678, segs=20, radial_off=0.0068),
        torso_env_ring(0.700, segs=20, radial_off=0.0065),
        torso_env_ring(0.714, segs=20, radial_off=0.0060),
    ]
    torso = build_loft_shell("_sft_torso", rings, 20, mats["shirt_white"], col)

    # Crew-neck ribbed collar ring hugging new neck slope
    c_rings = [
        torso_env_ring(0.706, segs=20, radial_off=0.0076),
        torso_env_ring(0.718, segs=20, radial_off=0.0070),
        torso_env_ring(0.719, segs=20, radial_off=0.0024),
    ]
    collar = build_loft_shell("_sft_collar", c_rings, 20, mats["shirt_trim"], col)

    # Clean untucked hem return lip well clear of belt & waistband
    h_rings = [
        torso_env_ring(0.480, segs=20, radial_off=0.0098),
        torso_env_ring(0.480, segs=20, radial_off=0.0164),
        torso_env_ring(0.492, segs=20, radial_off=0.0166),
    ]
    hem = build_loft_shell("_sft_hem", h_rings, 20, mats["shirt_trim"], col)

    slv_p, trm_p, skn_p = _build_short_sleeve_with_skin(
        "_sft", 0.50, 0.0066, mats["shirt_white"], mats["shirt_trim"], mats, col, segs=12
    )

    body_grp = join_objs([torso, collar, hem], "_sft_body", col)
    bind_multi(body_grp, arm, _garment_torso_weights)
    arm_grp = join_objs(slv_p + trm_p + skn_p, "_sft_arms", col)
    bind_multi(arm_grp, arm, _garment_arm_weights)
    return join_objs([body_grp, arm_grp], "shirt_form_tee", col)


def build_shirt_form_school(mats, col, arm):
    """Tailored tucked button-up school shirt following smooth sloping trapezius & relaxed sleeves."""
    rings = [
        torso_env_ring(0.494, segs=20, radial_off=0.0030),  # tucks cleanly inside waistband (0.0044..0.0054)
        torso_env_ring(0.510, segs=20, radial_off=0.0034),
        torso_env_ring(0.534, segs=20, radial_off=0.0066),
        torso_env_ring(0.574, segs=20, radial_off=0.0068),
        torso_env_ring(0.614, segs=20, radial_off=0.0068),
        torso_env_ring(0.650, segs=20, radial_off=0.0068),
        torso_env_ring(0.678, segs=20, radial_off=0.0066),
        torso_env_ring(0.700, segs=20, radial_off=0.0064),
        torso_env_ring(0.716, segs=20, radial_off=0.0060),
    ]
    torso = build_loft_shell("_sfs_torso", rings, 20, mats["shirt_white"], col)

    # Neck stand collar band aligned to v2 neck (0.710..0.728)
    stand_rings = [
        torso_env_ring(0.708, segs=20, radial_off=0.0070),
        torso_env_ring(0.728, segs=20, radial_off=0.0056),
        torso_env_ring(0.729, segs=20, radial_off=0.0018),
    ]
    stand = build_loft_shell("_sfs_stand", stand_rings, 20, mats["shirt_white"], col)

    # Folded crisp school collar flaps
    mesh_c = bpy.data.meshes.new("_sfs_flap")
    flap = bpy.data.objects.new("_sfs_flap", mesh_c)
    link(flap, col)
    bm = bmesh.new()
    u_n = 18
    top_r, bot_r = [], []
    a0 = -math.pi * 0.5 + 0.24
    a1 = math.pi * 1.5 - 0.24
    for i in range(u_n):
        t = i / (u_n - 1)
        a = a0 + t * (a1 - a0)
        ca, sa = math.cos(a), math.sin(a)
        front_pt = max(0.0, 1.0 - min(t, 1.0 - t) / 0.20)
        rx_t, ry_t, cy_t, _, _ = interp_torso_params(0.726)
        top_r.append(bm.verts.new(((rx_t + 0.005) * ca, cy_t + (ry_t + 0.005) * sa, 0.731)))
        rx_b, ry_b, cy_b, _, _ = interp_torso_params(0.706)
        drop_extra = 0.016 * front_pt
        bot_r.append(bm.verts.new(((rx_b + 0.013 + 0.003 * front_pt) * ca,
                                   cy_b + (ry_b + 0.013 + 0.005 * front_pt) * sa,
                                   0.706 - drop_extra)))
    for i in range(u_n - 1):
        bm.faces.new((top_r[i], top_r[i + 1], bot_r[i + 1], bot_r[i]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0026)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_c)
    bm.free()
    smooth_and_mat(flap, mats["shirt_white"])
    _sharpen_edges(flap, 48.0)

    # Center placket strip hugging torso front (-Y) down to waistband top
    plack_pts = []
    for z in (0.512, 0.546, 0.582, 0.618, 0.654, 0.686, 0.706):
        ring_p = torso_env_ring(z, segs=24, radial_off=0.0086)
        front_y = min(p[1] for p in ring_p if abs(p[0]) < 0.015)
        plack_pts.append((0.0, front_y, z, 0.0098, 0.0018))
    placket = _make_strand_ribbon("_sfs_plack", plack_pts, mats["shirt_trim"], col, segs=6)

    # 5 tiny pearl buttons along placket
    buttons = []
    for i, bz in enumerate((0.530, 0.572, 0.614, 0.656, 0.692)):
        ring_p = torso_env_ring(bz, segs=24, radial_off=0.0102)
        by = min(p[1] for p in ring_p if abs(p[0]) < 0.012)
        buttons.append(_make_ellipsoid(f"_sfs_btn_{i}", (0.0, by, bz), (0.0030, 0.0017, 0.0030), 8, 5, mats["button"], col))

    # Tailored left chest pocket (+X, front -Y)
    pkt_mesh = bpy.data.meshes.new("_sfs_pkt")
    pkt = bpy.data.objects.new("_sfs_pkt", pkt_mesh)
    link(pkt, col)
    bm = bmesh.new()
    px0, px1 = 0.026, 0.062
    pz0, pz1 = 0.598, 0.635
    ring_top = torso_env_ring(pz1, segs=24, radial_off=0.0092)
    ring_bot = torso_env_ring(pz0, segs=24, radial_off=0.0092)

    def _front_y_at(ring, x_target):
        cands = [p for p in ring if p[1] < 0.0]
        return min(cands, key=lambda p: abs(p[0] - x_target))[1]

    v0 = bm.verts.new((px0, _front_y_at(ring_bot, px0), pz0 + 0.003))
    vm = bm.verts.new(((px0 + px1) * 0.5, _front_y_at(ring_bot, (px0 + px1) * 0.5), pz0))
    v1 = bm.verts.new((px1, _front_y_at(ring_bot, px1), pz0 + 0.003))
    v2 = bm.verts.new((px1, _front_y_at(ring_top, px1), pz1))
    v3 = bm.verts.new((px0, _front_y_at(ring_top, px0), pz1))
    bm.faces.new((v0, vm, v1, v2, v3))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0022)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(pkt_mesh)
    bm.free()
    smooth_and_mat(pkt, mats["shirt_trim"])
    _sharpen_edges(pkt, 48.0)

    py_bar = _front_y_at(ring_top, (px0 + px1) * 0.5) - 0.0022
    pkt_bar = _make_tube("_sfs_pkt_bar", [
        (px0, _front_y_at(ring_top, px0) - 0.0020, pz1, 0.0017),
        ((px0 + px1) * 0.5, py_bar, pz1, 0.0017),
        (px1, _front_y_at(ring_top, px1) - 0.0020, pz1, 0.0017),
    ], mats["button"], col, segs=5)

    slv_p, trm_p, skn_p = _build_short_sleeve_with_skin(
        "_sfs", 0.48, 0.0068, mats["shirt_white"], mats["shirt_white"], mats, col, segs=12
    )

    body_grp = join_objs([torso, stand, flap, placket, pkt, pkt_bar] + buttons, "_sfs_body", col)
    bind_multi(body_grp, arm, _garment_torso_weights)
    arm_grp = join_objs(slv_p + trm_p + skn_p, "_sfs_arms", col)
    bind_multi(arm_grp, arm, _garment_arm_weights)
    return join_objs([body_grp, arm_grp], "shirt_form_school", col)


def build_shirt_form_hoodie(mats, col, arm):
    """Relaxed draped hoodie with +10mm+ hem clearance over belt & skirt waistband, compact back hood."""
    torso_rings = [
        torso_env_ring(0.486, segs=20, radial_off=0.0172),  # clears skirt waistband (0.0044) by +12.8mm!
        torso_env_ring(0.506, segs=20, radial_off=0.0176),  # clears recessed belt buckle (0.0074) by +10.2mm!
        torso_env_ring(0.534, segs=20, radial_off=0.0138),
        torso_env_ring(0.576, segs=20, radial_off=0.0108),
        torso_env_ring(0.616, segs=20, radial_off=0.0106),
        torso_env_ring(0.652, segs=20, radial_off=0.0104),
        torso_env_ring(0.682, segs=20, radial_off=0.0100),
        torso_env_ring(0.704, segs=20, radial_off=0.0096),
        torso_env_ring(0.718, segs=20, radial_off=0.0088),
    ]
    torso = build_loft_shell("_sfh_torso", torso_rings, 20, mats["shirt_white"], col)

    # Ribbed waist hem band terminating cleanly at z=0.480 (ZERO z-fighting with skirt waistband/pleats!)
    rib_rings = [
        torso_env_ring(0.480, segs=20, radial_off=0.0132),
        torso_env_ring(0.480, segs=20, radial_off=0.0178),
        torso_env_ring(0.498, segs=20, radial_off=0.0180),
    ]
    rib = build_loft_shell("_sfh_rib", rib_rings, 20, mats["shirt_trim"], col)

    # Compact folded back hood (max y <= ~0.088) so hair_form_long clears cleanly behind it!
    hood_pts = []
    for i in range(13):
        t = i / 12.0
        ang = math.pi * (0.06 + 0.88 * t)
        lift = math.sin(t * math.pi)
        px = 0.052 * math.cos(ang) * (1.0 + 0.22 * lift)
        py = 0.008 + 0.056 * math.sin(ang) + 0.012 * lift
        pz = 0.712 - 0.010 * lift
        hood_pts.append((px, py, pz, 0.017 + 0.009 * lift, 0.012 + 0.008 * lift))
    hood_roll = _make_tube("_sfh_hood_r", hood_pts, mats["shirt_white"], col, segs=10)

    hp_mesh = bpy.data.meshes.new("_sfh_hood_p")
    hood_p = bpy.data.objects.new("_sfh_hood_p", hp_mesh)
    link(hood_p, col)
    bm = bmesh.new()
    h_rows = [
        (0.712, 0.052, 0.060),
        (0.690, 0.060, 0.072),
        (0.662, 0.052, 0.078),
        (0.638, 0.030, 0.076),
    ]
    grid = []
    for hz, hwx, hby in h_rows:
        row = []
        for j in range(9):
            u = (j / 8.0) * 2.0 - 1.0
            row.append(bm.verts.new((u * hwx, hby - 0.010 * (u * u), hz)))
        grid.append(row)
    for r in range(len(grid) - 1):
        for c in range(8):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0065)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(hp_mesh)
    bm.free()
    smooth_and_mat(hood_p, mats["shirt_white"])

    # Kangaroo front pocket sculpted proudly OUTSIDE front torso (-Y, ZERO clipping!)
    def _hoodie_off_at(z):
        pts = [(0.486, 0.0172), (0.506, 0.0176), (0.534, 0.0138), (0.576, 0.0108)]
        for i in range(len(pts) - 1):
            z0, o0 = pts[i]
            z1, o1 = pts[i + 1]
            if z0 <= z <= z1:
                t = (z - z0) / max(z1 - z0, 1e-6)
                return o0 * (1.0 - t) + o1 * t
        return pts[-1][1]

    kp_mesh = bpy.data.meshes.new("_sfh_kanga")
    kanga = bpy.data.objects.new("_sfh_kanga", kp_mesh)
    link(kanga, col)
    bm = bmesh.new()
    k_rows = [
        (0.576, 0.042),
        (0.544, 0.064),
        (0.506, 0.066),
    ]
    k_grid = []
    for kz, kw in k_rows:
        roff_k = _hoodie_off_at(kz) + 0.0046
        ring_k = torso_env_ring(kz, segs=28, radial_off=roff_k)
        row = []
        for j in range(7):
            u = (j / 6.0) * 2.0 - 1.0
            kx = u * kw
            ky = min([p for p in ring_k if p[1] < 0.0], key=lambda p: abs(p[0] - kx))[1]
            row.append(bm.verts.new((kx, ky, kz)))
        k_grid.append(row)
    front_faces = []
    for r in range(len(k_grid) - 1):
        for c in range(6):
            front_faces.append(bm.faces.new((k_grid[r][c], k_grid[r + 1][c], k_grid[r + 1][c + 1], k_grid[r][c + 1])))
    # Guarantee back face pushes INWARD toward torso (+Y), front face stays proudly OUTWARD (-Y)
    bmesh.ops.solidify(bm, geom=front_faces, thickness=-0.0038)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(kp_mesh)
    bm.free()
    smooth_and_mat(kanga, mats["shirt_white"])
    _sharpen_edges(kanga, 48.0)

    # Twin cream drawstrings draping naturally from neckline
    strings = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        s_pts = []
        for z in (0.710, 0.682, 0.652, 0.624, 0.600):
            ring_s = torso_env_ring(z, segs=24, radial_off=0.0138)
            tx = sx * (0.018 + (0.710 - z) * 0.028)
            ty = min([p for p in ring_s if p[1] < 0.0], key=lambda p: abs(p[0] - tx))[1]
            s_pts.append((tx, ty, z, 0.0023))
        strings.append(_make_tube(f"_sfh_str_{tag}", s_pts, mats["drawstring"], col, segs=6))

    # Full long sleeves following relaxed v2 arms with smooth sloping deltoids
    a_spec = HUMAN_FORM_SPEC["arm"]
    slv_parts = []
    cuff_parts = []
    segs = 12
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sh = Vector((sx * a_spec["shoulder"][0], a_spec["shoulder"][1], a_spec["shoulder"][2]))
        el = Vector((sx * a_spec["elbow"][0], a_spec["elbow"][1], a_spec["elbow"][2]))
        wr = Vector((sx * a_spec["wrist"][0], a_spec["wrist"][1], a_spec["wrist"][2]))
        t_up = (el - sh).normalized()
        t_lo = (wr - el).normalized()
        t_el = (t_up + t_lo).normalized()

        slv_off_u = 0.0085
        slv_off_f = 0.0068
        t_slope = Vector((sx * 0.72, 0.0, -0.69)).normalized()
        t_blend = (t_slope * 0.50 + t_up * 0.50).normalized()
        rx0, ry0 = interp_arm_radii(0.00, a_spec["upper_radii"])
        rx18, ry18 = interp_arm_radii(0.18, a_spec["upper_radii"])
        rings = [
            _build_arm_segment_ring(sh + Vector((-sx * 0.022, 0.0,  0.004)), t_slope, rx0 * 0.86 + slv_off_u * 0.45, ry0 * 0.88 + slv_off_u * 0.45, segs),
            _build_arm_segment_ring(sh + Vector((-sx * 0.009, 0.0,  0.002)), t_blend, rx0 * 0.94 + slv_off_u * 0.75, ry0 * 0.95 + slv_off_u * 0.75, segs),
            _build_arm_segment_ring(sh + Vector(( sx * 0.000, 0.0, -0.003)), (t_blend + t_up).normalized(), rx0 + slv_off_u * 0.95, ry0 + slv_off_u * 0.95, segs),
            _build_arm_segment_ring(sh.lerp(el, 0.18), t_up, rx18 + slv_off_u, ry18 + slv_off_u, segs),
        ]
        for t in (0.45, 0.72, 1.0):
            rx, ry = interp_arm_radii(t, a_spec["upper_radii"])
            tang = t_el if t >= 0.999 else t_up
            rings.append(_build_arm_segment_ring(sh.lerp(el, t), tang, rx + slv_off_u, ry + slv_off_u, segs))
        for t in (0.30, 0.62, 0.80):
            rx, ry = interp_arm_radii(t, a_spec["forearm_radii"])
            rings.append(_build_arm_segment_ring(el.lerp(wr, t), t_lo, rx + slv_off_f, ry + slv_off_f, segs))
        slv_parts.append(build_loft_shell(f"_sfh_slv_{side}", rings, segs, mats["shirt_white"], col,
                                          cap_bot=True, cap_top=False))

        rx0, ry0 = interp_arm_radii(0.79, a_spec["forearm_radii"])
        rx1, ry1 = interp_arm_radii(0.91, a_spec["forearm_radii"])
        cf_rings = [
            _build_arm_segment_ring(el.lerp(wr, 0.79), t_lo, rx0 + 0.0064, ry0 + 0.0064, segs),
            _build_arm_segment_ring(el.lerp(wr, 0.91), t_lo, rx1 + 0.0050, ry1 + 0.0050, segs),
            _build_arm_segment_ring(el.lerp(wr, 0.91), t_lo, rx1 + 0.0012, ry1 + 0.0012, segs),
        ]
        cuff_parts.append(build_loft_shell(f"_sfh_cf_{side}", cf_rings, segs, mats["shirt_trim"], col))

    body_grp = join_objs([torso, rib, hood_roll, hood_p, kanga] + strings, "_sfh_body", col)
    bind_multi(body_grp, arm, _garment_torso_weights)
    arm_grp = join_objs(slv_parts + cuff_parts, "_sfh_arms", col)
    bind_multi(arm_grp, arm, _garment_arm_weights)
    return join_objs([body_grp, arm_grp], "shirt_form_hoodie", col)


# ---------------------------------------------------------------------------
# BOTTOMS (3 GLBs — sleek tailored hips, recessed waistband/buckle, M_PantsNavy & M_PantsWaist)
# ---------------------------------------------------------------------------
def _build_waistband_and_loops(prefix, mats, col, with_belt=False, wb_off=0.0044):
    parts = []
    wb_rings = [
        torso_env_ring(0.488, segs=20, radial_off=wb_off),
        torso_env_ring(0.507, segs=20, radial_off=wb_off),
        torso_env_ring(0.509, segs=20, radial_off=0.0012),
    ]
    parts.append(build_loft_shell(f"{prefix}_wb", wb_rings, 20, mats["pants_waist"], col))

    if with_belt:
        # Low-profile sleek belt & recessed gold buckle (outer face <= radial_off=0.0074!)
        bl_rings = [
            torso_env_ring(0.492, segs=20, radial_off=wb_off + 0.0012),
            torso_env_ring(0.504, segs=20, radial_off=wb_off + 0.0012),
        ]
        parts.append(build_loft_shell(f"{prefix}_belt", bl_rings, 20, mats["belt_leather"], col))
        ref_r = torso_env_ring(0.498, segs=20, radial_off=wb_off + 0.0018)
        for li, idx in enumerate((1, 4, 9, 14, 18)):
            p = ref_r[idx]
            parts.append(_make_ellipsoid(f"{prefix}_lp_{li}", (p[0], p[1], 0.498), (0.0026, 0.0022, 0.0095),
                                         6, 4, mats["pants_waist"], col))
        # Recessed slim belt buckle (outer face at skin_y - 0.0074 -> cleanly underneath tee 0.0166 & hoodie 0.0176!)
        skin_by = min(p[1] for p in torso_env_ring(0.498, segs=24, radial_off=0.0) if abs(p[0]) < 0.015)
        b_mesh = bpy.data.meshes.new(f"{prefix}_bkl")
        bkl = bpy.data.objects.new(f"{prefix}_bkl", b_mesh)
        link(bkl, col)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * 0.019, v.co.y * 0.0028 + (skin_by - 0.0060), v.co.z * 0.0125 + 0.498))
        bm.to_mesh(b_mesh)
        bm.free()
        smooth_and_mat(bkl, mats["belt_gold"])
        parts.append(bkl)
    return parts


def build_pants_form_trousers(mats, col, arm):
    """Slim-tailored straight trousers (hip_x=0.058), sleek pelvis & recessed belt buckle."""
    wb_parts = _build_waistband_and_loops("_pft", mats, col, with_belt=True, wb_off=0.0052)
    # Sleek tapered pelvis blended smoothly into upper thighs (no boxy diaper shelf!)
    pel_rings = [
        torso_env_ring(0.422, segs=20, radial_off=0.0018),
        torso_env_ring(0.448, segs=20, radial_off=0.0044),
        torso_env_ring(0.474, segs=20, radial_off=0.0052),
        torso_env_ring(0.492, segs=20, radial_off=0.0052),
    ]
    pelvis = build_loft_shell("_pft_pel", pel_rings, 20, mats["pants_navy"], col, cap_bot=True, cap_top=False)

    leg_parts = []
    segs = 14
    t_zs = [0.456, 0.432, 0.402, 0.355, 0.305, 0.265, 0.235]
    s_zs = [0.235, 0.195, 0.155, 0.112, 0.074, 0.064]
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        rings = []
        for z in t_zs:
            extra = 0.0012 if z >= 0.432 else 0.0
            rings.append(interp_leg_ring(z, sx, segs=segs, radial_off=0.0056 + extra, region="thigh"))
        for z in s_zs[1:]:
            # Sleek tailored straight-leg fall above slender v2 ankle (0.021)
            min_r = 0.029 if z <= 0.12 else 0.0
            rings.append(interp_leg_ring(z, sx, segs=segs, radial_off=0.0056, region="shin",
                                         min_rx=min_r, min_ry=min_r))
        rings.append(interp_leg_ring(0.064, sx, segs=segs, radial_off=0.0018, region="shin"))
        leg_parts.append(build_loft_shell(f"_pft_leg_{side}", rings, segs, mats["pants_navy"], col,
                                          cap_bot=False, cap_top=True))

    ankles = _build_skin_ankle_collar("_pft", 0.076, mats, col, segs=segs)

    pel_grp = join_objs(wb_parts + [pelvis], "_pft_pel_grp", col)
    bind_multi(pel_grp, arm, lambda co: _human_weight_fn(co, role="pelvis"))
    t_grp = join_objs(leg_parts + ankles, "_pft_leg_grp", col)

    def _trouser_leg_w(co):
        if co.z >= 0.235:
            return _human_weight_fn(co, role="thighs")
        return _human_weight_fn(co, role="shins")

    bind_multi(t_grp, arm, _trouser_leg_w)
    return join_objs([pel_grp, t_grp], "pants_form_trousers", col)


def build_pants_form_skirt(mats, col, arm):
    """Crisp A-line pleated school skirt with recessed waistband + fitted M_SafetyShorts underneath."""
    # Recessed waistband (0.0044) so untucked hoodie hem (0.0176) never z-fights!
    wb_parts = _build_waistband_and_loops("_pfs", mats, col, with_belt=False, wb_off=0.0044)

    sk_mesh = bpy.data.meshes.new("_pfs_skirt")
    skirt = bpy.data.objects.new("_pfs_skirt", sk_mesh)
    link(skirt, col)
    bm = bmesh.new()
    pleats = 16
    segs = pleats * 2
    sk_rows = [
        # (z, radial_off, flare_x, flare_y, pleat_amp)
        (0.490, 0.0052, 0.000, 0.000, 0.0010),  # tucked cleanly under hoodie hem (0.0176)!
        (0.456, 0.0095, 0.012, 0.011, 0.0035),
        (0.412, 0.0140, 0.025, 0.022, 0.0055),
        (0.372, 0.0170, 0.037, 0.032, 0.0068),
        (0.336, 0.0190, 0.048, 0.041, 0.0075),
    ]
    bm_rings = []
    for rz, roff, fx, fy, amp in sk_rows:
        base_r = torso_env_ring(max(0.422, rz), segs=segs, radial_off=roff)
        ring = []
        for s in range(segs):
            bx, by, _ = base_r[s]
            a = (s / segs) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            pl = amp if (s % 2 == 0) else -amp
            px = bx + ca * (fx + pl)
            py = by + sa * (fy + pl)
            ring.append(bm.verts.new((px, py, rz)))
        bm_rings.append(ring)
    for r in range(len(bm_rings) - 1):
        ra, rb = bm_rings[r], bm_rings[r + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0034)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(sk_mesh)
    bm.free()
    smooth_and_mat(skirt, mats["pants_navy"])
    _sharpen_edges(skirt, 45.0)

    # Dark fitted safety shorts underneath (zero skin flash in seated pose!)
    ss_pel_rings = [torso_env_ring(z, segs=18, radial_off=0.0034) for z in (0.422, 0.456, 0.490)]
    ss_pel = build_loft_shell("_pfs_ss_pel", ss_pel_rings, 18, mats["safety_shorts"], col,
                              cap_bot=True, cap_top=False)
    ss_legs = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        lr = [interp_leg_ring(z, sx, segs=12, radial_off=0.0034, region="thigh") for z in (0.440, 0.408, 0.382)]
        ss_legs.append(build_loft_shell(f"_pfs_ss_{side}", lr, 12, mats["safety_shorts"], col,
                                        cap_bot=False, cap_top=True))

    # Bare thigh skin continuing down to exact knee ring z=0.235
    skin_thighs = _build_skin_thigh_lower("_pfs", 0.398, mats, col, segs=14)

    wb_grp = join_objs(wb_parts, "_pfs_wb_grp", col)
    bind_multi(wb_grp, arm, lambda co: _human_weight_fn(co, role="pelvis"))
    sk_grp = join_objs([skirt], "_pfs_sk_grp", col)
    bind_multi(sk_grp, arm, _skirt_weights)
    ss_pel_g = join_objs([ss_pel], "_pfs_ssp_grp", col)
    bind_multi(ss_pel_g, arm, lambda co: _human_weight_fn(co, role="pelvis"))
    th_grp = join_objs(ss_legs + skin_thighs, "_pfs_th_grp", col)
    bind_multi(th_grp, arm, lambda co: _human_weight_fn(co, role="thighs"))
    return join_objs([wb_grp, sk_grp, ss_pel_g, th_grp], "pants_form_skirt", col)


def build_pants_form_shorts(mats, col, arm):
    """Clean tailored knee-length shorts following sleek hip_x=0.058 silhouette."""
    wb_parts = _build_waistband_and_loops("_pfsh", mats, col, with_belt=False, wb_off=0.0048)
    pel_rings = [
        torso_env_ring(0.422, segs=20, radial_off=0.0018),
        torso_env_ring(0.448, segs=20, radial_off=0.0044),
        torso_env_ring(0.474, segs=20, radial_off=0.0052),
        torso_env_ring(0.492, segs=20, radial_off=0.0052),
    ]
    pelvis = build_loft_shell("_pfsh_pel", pel_rings, 20, mats["pants_navy"], col, cap_bot=True, cap_top=False)

    sh_legs = []
    cuffs = []
    segs = 14
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        rings = [interp_leg_ring(z, sx, segs=segs, radial_off=0.0068 if z >= 0.432 else 0.0060, region="thigh")
                 for z in (0.456, 0.432, 0.402, 0.356, 0.312, 0.284)]
        sh_legs.append(build_loft_shell(f"_pfsh_lg_{side}", rings, segs, mats["pants_navy"], col,
                                        cap_bot=False, cap_top=True))
        cf_rings = [
            interp_leg_ring(0.282, sx, segs=segs, radial_off=0.0016, region="thigh"),
            interp_leg_ring(0.282, sx, segs=segs, radial_off=0.0078, region="thigh"),
            interp_leg_ring(0.296, sx, segs=segs, radial_off=0.0078, region="thigh"),
        ]
        cuffs.append(build_loft_shell(f"_pfsh_cf_{side}", cf_rings, segs, mats["pants_waist"], col))

    skin_thighs = _build_skin_thigh_lower("_pfsh", 0.296, mats, col, segs=segs)

    pel_grp = join_objs(wb_parts + [pelvis], "_pfsh_pel_grp", col)
    bind_multi(pel_grp, arm, lambda co: _human_weight_fn(co, role="pelvis"))
    th_grp = join_objs(sh_legs + cuffs + skin_thighs, "_pfsh_th_grp", col)
    bind_multi(th_grp, arm, lambda co: _human_weight_fn(co, role="thighs"))
    return join_objs([pel_grp, th_grp], "pants_form_shorts", col)


# ---------------------------------------------------------------------------
# SHOES & GLASSES BUILDERS (3 GLBs — aligned to v2 coordinates)
# ---------------------------------------------------------------------------
def _make_shoe_profile_loft(name, slices, sx, mat, col, segs=12, flatten_z0=False):
    hx = sx * HUMAN_FORM_SPEC["leg"]["hip_x"]
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    rings = []
    for y, hw, zt, zb, xsk in slices:
        zc = 0.5 * (zt + zb)
        hz = 0.5 * (zt - zb)
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            sa = math.sin(a)
            px = hx + sx * xsk + hw * math.cos(a)
            pz = zb if (flatten_z0 and sa < -0.25) else max(zb, zc + hz * sa)
            ring.append(bm.verts.new((px, y, pz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], rb[s], rb[sn], ra[sn]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _clamp_floor(obj):
    for v in obj.data.vertices:
        if v.co.z < 0.0:
            v.co.z = 0.0


def build_shoes_form_sneakers(mats, col, arm):
    """Low-top sneakers aligned to hip_x=0.058, flush flat at Z = 0.0000, ankle skin to z=0.055."""
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        hx = sx * HUMAN_FORM_SPEC["leg"]["hip_x"]
        outsole = _make_shoe_profile_loft(f"_snk_out_{side}", [
            ( 0.036, 0.019, 0.006, 0.000,  0.000),
            ( 0.016, 0.026, 0.006, 0.000,  0.000),
            (-0.020, 0.027, 0.006, 0.000,  0.000),
            (-0.068, 0.031, 0.006, 0.000, -0.001),
            (-0.100, 0.027, 0.006, 0.000, -0.002),
            (-0.115, 0.016, 0.006, 0.000, -0.003),
        ], sx, mats["snk_outsole"], col, segs=12, flatten_z0=True)

        midsole = _make_shoe_profile_loft(f"_snk_mid_{side}", [
            ( 0.036, 0.020, 0.021, 0.004,  0.000),
            ( 0.016, 0.027, 0.020, 0.004,  0.000),
            (-0.020, 0.028, 0.019, 0.004,  0.000),
            (-0.068, 0.032, 0.019, 0.004, -0.001),
            (-0.100, 0.028, 0.019, 0.004, -0.002),
            (-0.115, 0.017, 0.018, 0.004, -0.003),
        ], sx, mats["snk_sole"], col, segs=12, flatten_z0=True)

        upper = _make_shoe_profile_loft(f"_snk_up_{side}", [
            ( 0.034, 0.019, 0.052, 0.010,  0.000),
            ( 0.014, 0.027, 0.056, 0.010,  0.000),
            (-0.016, 0.027, 0.054, 0.010,  0.000),
            (-0.048, 0.028, 0.042, 0.010,  0.000),
            (-0.078, 0.030, 0.032, 0.010, -0.001),
            (-0.102, 0.025, 0.024, 0.010, -0.002),
            (-0.113, 0.015, 0.018, 0.010, -0.003),
        ], sx, mats["snk_upper"], col, segs=12)

        toecap = _make_ellipsoid(f"_snk_toe_{side}", (hx - sx * 0.002, -0.094, 0.021),
                                 (0.027, 0.022, 0.012), 10, 6, mats["snk_sole"], col)
        heel_tab = _make_ellipsoid(f"_snk_hl_{side}", (hx, 0.026, 0.044),
                                   (0.022, 0.011, 0.013), 10, 6, mats["snk_accent"], col)
        stripe_l = _make_strand_ribbon(f"_snk_st1_{side}", [
            (hx + sx * 0.026,  0.010, 0.036, 0.0045, 0.0025),
            (hx + sx * 0.028, -0.022, 0.028, 0.0055, 0.0028),
            (hx + sx * 0.029, -0.056, 0.024, 0.0040, 0.0025),
        ], mats["snk_accent"], col, segs=5)
        stripe_r = _make_strand_ribbon(f"_snk_st2_{side}", [
            (hx - sx * 0.026,  0.010, 0.036, 0.0045, 0.0025),
            (hx - sx * 0.028, -0.022, 0.028, 0.0055, 0.0028),
            (hx - sx * 0.029, -0.056, 0.024, 0.0040, 0.0025),
        ], mats["snk_accent"], col, segs=5)
        tongue = _make_ellipsoid(f"_snk_tng_{side}", (hx, -0.028, 0.052),
                                 (0.015, 0.014, 0.012), 8, 5, mats["snk_upper"], col,
                                 rot_xyz=(math.radians(28.0), 0.0, 0.0))

        laces = []
        for li, (ly, lz, lw) in enumerate([(-0.036, 0.052, 0.015), (-0.048, 0.046, 0.016),
                                            (-0.060, 0.040, 0.017), (-0.072, 0.034, 0.016)]):
            laces.append(_make_tube(f"_snk_lc_{side}_{li}", [
                (hx - lw, ly, lz, 0.0022),
                (hx,      ly - 0.002, lz + 0.0025, 0.0024),
                (hx + lw, ly, lz, 0.0022),
            ], mats["snk_sole"], col, segs=5))

        parts.extend([outsole, midsole, upper, toecap, heel_tab, stripe_l, stripe_r, tongue] + laces)

    for side, sx in [("L", 1.0), ("R", -1.0)]:
        rings = [
            interp_leg_ring(0.038, sx, segs=14, radial_off=-0.001, region="shin"),
            interp_leg_ring(0.055, sx, segs=14, radial_off=0.0, region="shin"),
        ]
        ank = build_loft_shell(f"_snk_ank_{side}", rings, 14, mats["skin"], col, cap_bot=False, cap_top=True)
        _set_cylindrical_normals(ank, lambda _x, hx=sx * HUMAN_FORM_SPEC["leg"]["hip_x"]: hx, 0.054, 0.056)
        parts.append(ank)

    obj = join_objs(parts, "shoes_form_sneakers", col)
    _clamp_floor(obj)
    bind_multi(obj, arm, lambda co: _human_weight_fn(co, role="feet"))
    return obj


def build_shoes_form_loafers(mats, col, arm):
    """Dark-leather dress loafers aligned to hip_x=0.058, flush flat at Z = 0.0000, ankle skin to z=0.055."""
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        hx = sx * HUMAN_FORM_SPEC["leg"]["hip_x"]
        sole = _make_shoe_profile_loft(f"_lfr_sol_{side}", [
            ( 0.032, 0.018, 0.012, 0.000,  0.000),
            ( 0.004, 0.023, 0.011, 0.000,  0.000),
            (-0.018, 0.021, 0.010, 0.003,  0.000),
            (-0.046, 0.026, 0.008, 0.000,  0.000),
            (-0.086, 0.027, 0.008, 0.000, -0.002),
            (-0.112, 0.016, 0.008, 0.000, -0.003),
        ], sx, mats["lfr_sole"], col, segs=12, flatten_z0=True)

        upper = _make_shoe_profile_loft(f"_lfr_up_{side}", [
            ( 0.031, 0.017, 0.047, 0.011,  0.000),
            ( 0.012, 0.025, 0.048, 0.010,  0.000),
            (-0.016, 0.025, 0.045, 0.009,  0.000),
            (-0.046, 0.027, 0.039, 0.007,  0.000),
            (-0.080, 0.027, 0.028, 0.007, -0.002),
            (-0.104, 0.022, 0.020, 0.007, -0.003),
            (-0.114, 0.014, 0.014, 0.007, -0.003),
        ], sx, mats["lfr_leather"], col, segs=12)

        strap = _make_tube(f"_lfr_st_{side}", [
            (hx - 0.025, -0.044, 0.024, 0.0042, 0.0025),
            (hx - 0.016, -0.044, 0.039, 0.0050, 0.0026),
            (hx,         -0.044, 0.042, 0.0052, 0.0026),
            (hx + 0.016, -0.044, 0.039, 0.0050, 0.0026),
            (hx + 0.025, -0.044, 0.024, 0.0042, 0.0025),
        ], mats["lfr_leather"], col, segs=6)

        ank_rings = [
            interp_leg_ring(0.034, sx, segs=14, radial_off=-0.001, region="shin"),
            interp_leg_ring(0.055, sx, segs=14, radial_off=0.0, region="shin"),
        ]
        ank = build_loft_shell(f"_lfr_ank_{side}", ank_rings, 14, mats["skin"], col, cap_bot=False, cap_top=True)
        _set_cylindrical_normals(ank, lambda _x, hx=sx * HUMAN_FORM_SPEC["leg"]["hip_x"]: hx, 0.054, 0.056)
        parts.extend([sole, upper, strap, ank])

    obj = join_objs(parts, "shoes_form_loafers", col)
    _clamp_floor(obj)
    bind_multi(obj, arm, lambda co: _human_weight_fn(co, role="feet"))
    return obj


def build_glasses_form_round(mats, col, arm):
    """Slim metallic round eyeglasses aligned to v2 head (0, 0.002, 0.834), bridge (-0.061, 0.839), ears (0.058, 0.008, 0.829)."""
    hs = HUMAN_FORM_SPEC["head"]
    ex = hs["eye_x"]          # 0.0218
    ez = hs["eye_z"]          # 0.835
    nb_y = hs["nose_bridge"][1]  # -0.061
    nb_z = hs["nose_bridge"][2]  # 0.839
    ey_front = head_front_env_y(ex, ez, hs) - 0.0110
    r_lens = 0.0158
    tube_r = 0.00138

    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * ex
        yaw = sx * math.radians(10.0)
        rm = Euler((0.0, 0.0, yaw), 'XYZ').to_matrix()
        rim_pts = []
        segs_r = 20
        for i in range(segs_r):
            a = (i / segs_r) * 2.0 * math.pi
            local = Vector((r_lens * math.cos(a), 0.0, r_lens * math.sin(a)))
            wp = rm @ local + Vector((cx, ey_front, ez))
            rim_pts.append((wp.x, wp.y, wp.z, tube_r))
        parts.append(_make_tube(f"_gls_rim_{tag}", rim_pts, mats["gls_metal"], col, segs=6, closed=True))

        l_mesh = bpy.data.meshes.new(f"_gls_lens_{tag}")
        l_obj = bpy.data.objects.new(f"_gls_lens_{tag}", l_mesh)
        link(l_obj, col)
        bm = bmesh.new()
        l_verts = []
        for i in range(segs_r):
            a = (i / segs_r) * 2.0 * math.pi
            local = Vector(((r_lens - 0.0005) * math.cos(a), 0.0, (r_lens - 0.0005) * math.sin(a)))
            l_verts.append(bm.verts.new(rm @ local + Vector((cx, ey_front, ez))))
        bm.faces.new(l_verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(l_mesh)
        bm.free()
        smooth_and_mat(l_obj, mats["gls_lens"])
        parts.append(l_obj)

        # Temple arms reaching cleanly over v2 ears (ear_x=0.058, ear_y=0.008, ear_z=0.829)
        hinge = rm @ Vector((sx * r_lens, 0.0, 0.0015)) + Vector((cx, ey_front, ez))
        mid_temple = Vector((sx * (hs["ear_x"] + 0.001), -0.040, ez + 0.003))
        ear_top = Vector((sx * (hs["ear_x"] + 0.002), hs["ear_y"] - 0.005, hs["ear_z"] + 0.016))
        ear_back = Vector((sx * (hs["ear_x"] + 0.001), hs["ear_y"] + 0.013, hs["ear_z"] + 0.009))
        ear_tip = Vector((sx * hs["ear_x"], hs["ear_y"] + 0.016, hs["ear_z"] - 0.007))
        parts.append(_make_tube(f"_gls_tmp_{tag}", [
            (hinge.x, hinge.y, hinge.z, 0.0015),
            (mid_temple.x, mid_temple.y, mid_temple.z, 0.00125),
            (ear_top.x, ear_top.y, ear_top.z, 0.00125),
            (ear_back.x, ear_back.y, ear_back.z, 0.0012),
            (ear_tip.x, ear_tip.y, ear_tip.z, 0.00105),
        ], mats["gls_metal"], col, segs=5))

        # Nose pad resting snugly on nasal bridge flanks
        pad_p = Vector((sx * 0.0062, head_front_env_y(sx * 0.0062, ez + 0.001, hs) - 0.0022, ez + 0.001))
        parts.append(_make_ellipsoid(f"_gls_pad_{tag}", tuple(pad_p), (0.0013, 0.0024, 0.0030),
                                     6, 4, mats["gls_metal"], col))

    # Arched metallic nose bridge aligned to nose_bridge = (0.0, -0.061, 0.839)
    br_y = nb_y - 0.0065
    inner_x = ex - (r_lens * math.cos(math.radians(10.0)))
    parts.append(_make_tube("_gls_brg", [
        (-inner_x, ey_front + 0.0025, ez + 0.002, 0.00125),
        (-inner_x * 0.45, br_y, nb_z + 0.0002, 0.00125),
        (0.0, br_y - 0.0010, nb_z + 0.0010, 0.00130),
        (inner_x * 0.45, br_y, nb_z + 0.0002, 0.00125),
        (inner_x, ey_front + 0.0025, ez + 0.002, 0.00125),
    ], mats["gls_metal"], col, segs=5))

    obj = join_objs(parts, "glasses_form_round", col)
    bind_rigid(obj, arm, "Head")
    return obj


# ---------------------------------------------------------------------------
# Verification & Proof Sheet Helpers
# ---------------------------------------------------------------------------
def inspect_glb(glb_path, ref_bones, expected_mats=(), check_floor=False):
    with open(glb_path, "rb") as f:
        data = f.read()
    sz = len(data)
    jlen = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))

    errs = []
    if sz > MAX_BYTES:
        errs.append(f"size {sz:,} > {MAX_BYTES:,}")

    skins = gltf.get("skins", [])
    if len(skins) != 1:
        errs.append(f"skins={len(skins)}")
    else:
        joints = [gltf["nodes"][j]["name"] for j in skins[0]["joints"]]
        if joints != ref_bones:
            errs.append("bone order mismatch")

    anims = gltf.get("animations", [])
    if len(anims) != 0:
        errs.append(f"animations={len(anims)} (expected 0)")

    mat_names = {m.get("name") for m in gltf.get("materials", [])}
    missing = set(expected_mats) - mat_names
    if missing:
        errs.append(f"missing mats: {sorted(missing)}")

    min_y = 1e9
    max_y = -1e9
    verts = 0
    tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pi = prim.get("attributes", {}).get("POSITION")
            if pi is not None:
                acc = gltf["accessors"][pi]
                verts += acc["count"]
                if "min" in acc:
                    min_y = min(min_y, acc["min"][1])
                if "max" in acc:
                    max_y = max(max_y, acc["max"][1])
            ii = prim.get("indices")
            if ii is not None:
                tris += gltf["accessors"][ii]["count"] // 3

    if check_floor and abs(min_y) > 0.0005:
        errs.append(f"minY={min_y:.5f} (expected 0.0000)")

    tag = "PASS" if not errs else f"FAIL ({'; '.join(errs)})"
    print(f"[QA] {os.path.basename(glb_path):28s} | {tag} | {sz:6,} B | {verts:4,} v / {tris:4,} t | "
          f"minY={min_y:.4f} | mats={sorted(mat_names)}")
    return not errs


def capture_tile(tmp_path, w=384, h=384):
    render_to_path(tmp_path, width=w, height=h)
    img = bpy.data.images.load(tmp_path, check_existing=False)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(img)
    return arr


def save_sheet(tiles, cols, rows, out_path):
    th, tw, _ = tiles[0].shape
    canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
    for idx, tile in enumerate(tiles):
        r, c = divmod(idx, cols)
        y0 = (rows - 1 - r) * th
        x0 = c * tw
        canvas[y0:y0 + th, x0:x0 + tw, :] = tile
    img = bpy.data.images.new("_wd_sheet", width=cols * tw, height=rows * th, alpha=True)
    img.pixels.foreach_set(canvas.ravel())
    img.filepath_raw = out_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    print(f"[SHEET] {out_path} ({cols * tw}x{rows * th})")


def _set_vis(objs, vis):
    for o in objs:
        if o is not None:
            o.hide_render = not vis


def render_proof_sheet():
    """Render 4x2 v2 contact sheet targeting every requested clearance & alignment check."""
    reset_scene()
    col = get_col("WardrobeProof")
    arm = create_shared_rig("SharedRig", col)
    mats = make_wardrobe_mats()

    body_c = build_human_body(arm, mats, col, soft=False, athletic_underlayer=True)
    h_short = build_hair_form_short(mats, col, arm)
    h_bob = build_hair_form_bob(mats, col, arm)
    h_long = build_hair_form_long(mats, col, arm)
    h_pony = build_hair_form_ponytail(mats, col, arm)
    s_tee = build_shirt_form_tee(mats, col, arm)
    s_sch = build_shirt_form_school(mats, col, arm)
    s_hd = build_shirt_form_hoodie(mats, col, arm)
    p_tr = build_pants_form_trousers(mats, col, arm)
    p_sk = build_pants_form_skirt(mats, col, arm)
    p_sh = build_pants_form_shorts(mats, col, arm)
    sh_snk = build_shoes_form_sneakers(mats, col, arm)
    sh_lfr = build_shoes_form_loafers(mats, col, arm)
    gls = build_glasses_form_round(mats, col, arm)

    all_wardrobe = [h_short, h_bob, h_long, h_pony, s_tee, s_sch, s_hd, p_tr, p_sk, p_sh, sh_snk, sh_lfr, gls]
    cam = setup_human_studio(bg_hex="#1E222B", samples=24)
    tmp = os.path.join(BLENDER_DIR, "_wf_tmp.png")
    tiles = []

    def _reset_vis():
        _set_vis(body_c.values(), True)
        _set_vis(all_wardrobe, False)

    # Tile 0: tee + trousers front 3/4 (verify ZERO belt-buckle poke-through!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["shins"], body_c["feet"]], False)
    _set_vis([h_short, s_tee, p_tr, sh_snk], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (0.28, -1.35, 0.56), (0.0, -0.02, 0.49), lens=60.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 1: hoodie + skirt front 3/4 (verify ZERO waistband z-fighting!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["feet"]], False)
    _set_vis([h_bob, s_hd, p_sk, sh_lfr], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (-0.34, -1.38, 0.56), (0.0, -0.02, 0.48), lens=60.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 2: Close-up glasses_form_round + hair_form_short (v2 z=0.835 bridge & ears!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["shins"], body_c["feet"]], False)
    _set_vis([h_short, gls, s_sch, p_tr, sh_lfr], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (0.26, -0.56, 0.855), (0.0, -0.01, 0.832), lens=74.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 3: Full school uniform (bob + school shirt + trousers + loafers) — smooth shoulders & tucked belt!
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["shins"], body_c["feet"]], False)
    _set_vis([h_bob, s_sch, p_tr, sh_lfr], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (0.38, -2.02, 0.52), (0.0, 0.0, 0.46), lens=60.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 4: hair_form_long + hoodie BACK 3/4 (verify ZERO shoulder/hood clipping!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["feet"]], False)
    _set_vis([h_long, s_hd, p_sh, sh_snk], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (0.58, 1.15, 0.78), (0.0, 0.04, 0.70), lens=62.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 5: hair_form_ponytail + tee + skirt SEATED 3/4 (check ponytail, skirt drape, safety shorts!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["feet"]], False)
    _set_vis([h_pony, s_tee, p_sk, sh_snk], True)
    sit_pose = {
        "Spine": (-2.0, 0, 0), "Chest": (1.5, 0, 0), "Head": (1.5, 0, 0),
        "Thigh.L": (-86.0, 0, 4.0), "Shin.L": (86.0, 0, 0),
        "Thigh.R": (-86.0, 0, -4.0), "Shin.R": (86.0, 0, 0),
        "UpperArm.L": (-24.0, 0, 6.0), "LowerArm.L": (-34.0, 0, 0),
        "UpperArm.R": (-24.0, 0, -6.0), "LowerArm.R": (-34.0, 0, 0),
    }
    _apply_pose(arm, sit_pose, HUMAN_FORM_SPEC["sit_dz"], 0.0)
    point_human_cam(cam, (1.18, -1.25, 0.48), (0.0, -0.02, 0.36), lens=56.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 6: Hoodie + shorts + sneakers WAVE (check v2 arm weights, shoulders & waist!)
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["feet"]], False)
    _set_vis([h_pony, s_hd, p_sh, sh_snk], True)
    wv_pose = {
        "UpperArm.R": (-110.0, 0.0, -50.0), "LowerArm.R": (-20.0, 0.0, 15.0),
        "UpperArm.L": (2.0, 0, -2.0), "LowerArm.L": (-10.0, 0, 0),
    }
    _apply_pose(arm, wv_pose, 0.0, 0.0)
    point_human_cam(cam, (-0.78, -1.92, 0.56), (0.0, 0.0, 0.48), lens=60.0)
    tiles.append(capture_tile(tmp, 384, 384))

    # Tile 7: Sneakers close-up floor contact Z = 0.0000
    _reset_vis()
    _set_vis([body_c["torso"], body_c["upper_arms"], body_c["pelvis"], body_c["thighs"], body_c["shins"], body_c["feet"]], False)
    _set_vis([h_short, s_tee, p_tr, sh_snk], True)
    _apply_pose(arm, {}, 0.0, 0.0)
    point_human_cam(cam, (0.36, -0.50, 0.13), (0.0, -0.04, 0.045), lens=60.0)
    tiles.append(capture_tile(tmp, 384, 384))

    sheet_out = os.path.join(BLENDER_DIR, "human_form_wardrobe_check.png")
    save_sheet(tiles, cols=4, rows=2, out_path=sheet_out)


# ---------------------------------------------------------------------------
# Main Export Pipeline
# ---------------------------------------------------------------------------
ASSETS = [
    (HAIR_DIR,    "hair_form_short.glb",      build_hair_form_short,      ("M_HumanHair",),                 False),
    (HAIR_DIR,    "hair_form_bob.glb",        build_hair_form_bob,        ("M_HumanHair",),                 False),
    (HAIR_DIR,    "hair_form_long.glb",       build_hair_form_long,       ("M_HumanHair",),                 False),
    (HAIR_DIR,    "hair_form_ponytail.glb",   build_hair_form_ponytail,   ("M_HumanHair",),                 False),
    (CLOTHES_DIR, "shirt_form_tee.glb",       build_shirt_form_tee,       ("M_ShirtWhite",),                False),
    (CLOTHES_DIR, "shirt_form_school.glb",    build_shirt_form_school,    ("M_ShirtWhite",),                False),
    (CLOTHES_DIR, "shirt_form_hoodie.glb",    build_shirt_form_hoodie,    ("M_ShirtWhite",),                False),
    (CLOTHES_DIR, "pants_form_trousers.glb",  build_pants_form_trousers,  ("M_PantsNavy", "M_PantsWaist"),  False),
    (CLOTHES_DIR, "pants_form_skirt.glb",     build_pants_form_skirt,     ("M_PantsNavy", "M_PantsWaist"),  False),
    (CLOTHES_DIR, "pants_form_shorts.glb",    build_pants_form_shorts,    ("M_PantsNavy", "M_PantsWaist"),  False),
    (SHOES_DIR,   "shoes_form_sneakers.glb",  build_shoes_form_sneakers,  (),                               True),
    (SHOES_DIR,   "shoes_form_loafers.glb",   build_shoes_form_loafers,   (),                               True),
    (GLASSES_DIR, "glasses_form_round.glb",   build_glasses_form_round,   (),                               False),
]


def main():
    for d in (HAIR_DIR, CLOTHES_DIR, SHOES_DIR, GLASSES_DIR):
        os.makedirs(d, exist_ok=True)

    ref_path = os.path.join(BASES_DIR, "base_human.glb")
    with open(ref_path, "rb") as f:
        rdata = f.read()
    rjlen = struct.unpack_from("<I", rdata, 12)[0]
    ref_gltf = json.loads(rdata[20:20 + rjlen].decode("utf-8"))
    ref_bones = [ref_gltf["nodes"][j]["name"] for j in ref_gltf["skins"][0]["joints"]]
    assert ref_bones == EXPECTED_BONES, f"Bone mismatch against base_human.glb: {ref_bones}"

    all_ok = True
    for out_dir, fname, builder_fn, exp_mats, chk_floor in ASSETS:
        reset_scene()
        col = get_col(fname[:-4])
        arm = create_shared_rig("SharedRig", col)
        mats = make_wardrobe_mats()
        builder_fn(mats, col, arm)
        out_path = os.path.join(out_dir, fname)
        export_glb(col, out_path, with_animations=False)
        ok = inspect_glb(out_path, ref_bones, expected_mats=exp_mats, check_floor=chk_floor)
        all_ok = all_ok and ok

    render_proof_sheet()

    if not all_ok:
        print("\nSOME ASSETS FAILED QA!")
        sys.exit(1)
    print("\nALL 13 FORM-1 V2 WARDROBE & HAIR GLBS PASSED QA.")


if __name__ == "__main__":
    main()
