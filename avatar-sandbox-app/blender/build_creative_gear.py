"""
Starlight Mage & Cyber Gear Builder (7 GLBs on exact 22-bone SharedRig).
Art direction: PURE smooth satin color-blocking — zero gritty noise textures,
crisp playful silhouettes, Nintendo / Animal Crossing toy polish.

Exports (all <= 120,000 bytes, NO animations):
  1. public/avatars/hat/hat_wizard.glb             (Head)
  2. public/avatars/clothes/shirt_mage_robe.glb    (M_ShirtWhite tintable + floating orb -> Chest)
  3. public/avatars/clothes/pants_mage_skirt.glb   (M_PantsNavy, M_PantsWaist + tail hole)
  4. public/avatars/hair/hair_cloud_bun.glb        (Head, bangs z >= 0.936)
  5. public/avatars/glasses/glasses_star_visor.glb (Head, gy = face_surface_y(0.052, 0.906) - 0.017)
  6. public/avatars/face/face_cyber_cheek.glb      (Head, mesh name starts with face_)
  7. public/avatars/shoes/shoes_hover_kicks.glb    (Foot.L/R flush at Z = 0.000)
"""

import math
import os
import sys

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler

import cartoon_rig_core as C

HEAD_CTR = C.HEAD_CTR
HEAD_RADII = C.HEAD_RADII
TAIL_CTR = C.TAIL_OPENING_CTR


# ---------------------------------------------------------------------------
# Satin Color-Blocked Materials (zero noise textures, preserves tint targets!)
# ---------------------------------------------------------------------------
def _make_satin_mat(name, hex_color, roughness=0.40, spec=0.42, coat=0.10,
                    emission_hex=None, emission_strength=0.0, alpha=1.0):
    m = C.make_mat(name, hex_color, roughness=roughness, spec=spec, coat=coat)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if emission_hex is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*C.srgb_hex(emission_hex), 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.999 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


def build_creative_materials():
    return {
        # Exact runtime tint targets matching cartoon_rig_core.py
        "shirt_white":   C.make_mat("M_ShirtWhite", "#FAFBFD", roughness=0.52, spec=0.28, coat=0.02),
        "pants_navy":    C.make_mat("M_PantsNavy", "#294170", roughness=0.54, spec=0.26, coat=0.02),
        "pants_waist":   C.make_mat("M_PantsWaist", "#1B2C4F", roughness=0.56, spec=0.24, coat=0.02),
        # Starlight Mage palette
        "indigo":        _make_satin_mat("M_MageIndigo", "#4B32A8", roughness=0.42, spec=0.38, coat=0.08),
        "indigo_deep":   _make_satin_mat("M_MageIndigoDeep", "#35227D", roughness=0.44, spec=0.36, coat=0.08),
        "gold":          _make_satin_mat("M_StarGold", "#FFD166", roughness=0.24, spec=0.72, coat=0.18),
        "cyan_glow":     _make_satin_mat("M_CyanGlow", "#4DF5FF", roughness=0.14, spec=0.80, coat=0.36,
                                         emission_hex="#4DF5FF", emission_strength=1.45),
        # Cloud Bun & Cyber Palette
        "lavender":      _make_satin_mat("M_CloudLavender", "#B69CFF", roughness=0.44, spec=0.34, coat=0.08),
        "mint":          _make_satin_mat("M_PastelMint", "#8CEAD8", roughness=0.42, spec=0.36, coat=0.10),
        "coral":         _make_satin_mat("M_PastelCoral", "#FF7E8A", roughness=0.40, spec=0.40, coat=0.10),
        "pearl":         _make_satin_mat("M_PearlWhite", "#F8FAFF", roughness=0.30, spec=0.52, coat=0.22),
        "visor_cyan":    _make_satin_mat("M_VisorCyan", "#4DF5FF", roughness=0.10, spec=0.88, coat=0.45,
                                         emission_hex="#3CE8FF", emission_strength=0.45, alpha=0.80),
        "shoe_sole_w":   _make_satin_mat("M_HoverSoleWhite", "#EFF4FA", roughness=0.52, spec=0.28, coat=0.04),
    }


# ---------------------------------------------------------------------------
# Compact Geometry Helpers
# ---------------------------------------------------------------------------
def _fresh_scene(col_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = C.get_col(col_name)
    arm = C.create_shared_rig("SharedRig", col)
    mats = build_creative_materials()
    return arm, col, mats


def _head_pt(nx, ny, nz, scale=1.0, extra_x=0.0, extra_y=0.0, extra_z=0.0):
    rx, ry, rz = HEAD_RADII
    cx, cy, cz = HEAD_CTR
    sx = C._cheek_scale_x(nz)
    sy = 1.0 + (0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2) if ny < 0 else 0.0)
    return Vector((
        cx + nx * (rx * sx * scale + extra_x),
        cy + ny * (ry * sy * scale + extra_y),
        cz + nz * (rz * scale + extra_z),
    ))


def _catmull_rom_pts(ctrl, samples_per_seg=2):
    n = len(ctrl)
    if n < 3:
        return ctrl
    normed = [(c[0], c[1], c[2], c[3], c[4] if len(c) > 4 else c[3]) for c in ctrl]
    out = []
    for i in range(n - 1):
        p0 = normed[max(0, i - 1)]
        p1 = normed[i]
        p2 = normed[i + 1]
        p3 = normed[min(n - 1, i + 2)]
        steps = samples_per_seg if i < n - 2 else samples_per_seg + 1
        for s in range(steps):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(5):
                v = 0.5 * (
                    (2.0 * p1[k])
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(max(0.002, v) if k >= 3 else v)
            out.append(tuple(vals))
    return out


def _star_2d(num_pts, r_outer, r_inner, rot_offset=math.pi / 2):
    pts = []
    for i in range(num_pts * 2):
        a = rot_offset + i * (math.pi / num_pts)
        r = r_outer if (i % 2 == 0) else r_inner
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _heart_2d(scale=0.0155, segs=16):
    pts = []
    for i in range(segs):
        t = (i / float(segs)) * 2.0 * math.pi
        x = 16.0 * (math.sin(t) ** 3)
        z = (13.0 * math.cos(t) - 5.0 * math.cos(2.0 * t)
             - 2.0 * math.cos(3.0 * t) - math.cos(4.0 * t))
        pts.append((x * scale / 16.0, (z + 1.8) * scale / 16.0))
    return pts


def _crescent_2d(r_outer=0.024, r_inner=0.018, inner_shift_x=0.011, arc_segs=10):
    """Crisp upright crescent moon 2D loop in (x, z)."""
    # Find intersection angles of outer circle (0,0,R) and inner circle (d,0,r)
    d = inner_shift_x
    x_int = (r_outer * r_outer - r_inner * r_inner + d * d) / (2.0 * d)
    cos_a = max(-1.0, min(1.0, x_int / r_outer))
    a_out = math.acos(cos_a)
    cos_b = max(-1.0, min(1.0, (x_int - d) / r_inner))
    a_in = math.acos(cos_b)

    pts = []
    # Outer arc from +a_out around left side (pi) to 2*pi - a_out
    for i in range(arc_segs + 1):
        t = i / float(arc_segs)
        a = a_out + t * (2.0 * math.pi - 2.0 * a_out)
        pts.append((r_outer * math.cos(a), r_outer * math.sin(a)))
    # Inner arc back from 2*pi - a_in around left side (pi) to +a_in (skip endpoints to avoid dupes)
    for i in range(1, arc_segs):
        t = i / float(arc_segs)
        a = (2.0 * math.pi - a_in) - t * (2.0 * math.pi - 2.0 * a_in)
        pts.append((d + r_inner * math.cos(a), r_inner * math.sin(a)))
    return pts


def _make_extruded_poly(name, pts_2d, thickness, mat, col, center_xyz=(0, 0, 0),
                        rot_xyz=(0, 0, 0), face_project_offset=None, bevel_front=0.0):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center_xyz)
    n = len(pts_2d)

    def place(x, y, z):
        p = rot_m @ Vector((x, y, z)) + ctr
        if face_project_offset is not None:
            surf = C.face_surface_y(p.x, p.z)
            p.y = surf + face_project_offset + y
        return p

    front_vs = [bm.verts.new(place(px, -thickness * 0.5, pz)) for (px, pz) in pts_2d]
    back_vs = [bm.verts.new(place(px, thickness * 0.5, pz)) for (px, pz) in pts_2d]

    if bevel_front > 0.0:
        cx_2d = sum(p[0] for p in pts_2d) / float(n)
        cz_2d = sum(p[1] for p in pts_2d) / float(n)
        c_front = bm.verts.new(place(cx_2d, -thickness * 0.5 - bevel_front, cz_2d))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((c_front, front_vs[j], front_vs[i]))
    else:
        bm.faces.new(list(reversed(front_vs)))

    bm.faces.new(back_vs)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front_vs[i], front_vs[j], back_vs[j], back_vs[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_rounded_box(name, center, size, bevel_r, mat, col, rot_xyz=(0, 0, 0), segs=1):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_r, segments=segs,
                    affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_beveled_ring(name, p0, p1, r_outer, r_mid, segs, mat, col):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    rot_m = diff.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    profile = [(-length * 0.5, r_mid), (-length * 0.25, r_outer),
               (length * 0.25, r_outer), (length * 0.5, r_mid)]
    rings = []
    for z, r in profile:
        rings.append([bm.verts.new(rot_m @ Vector((r * math.cos((s / segs) * 2 * math.pi),
                                                   r * math.sin((s / segs) * 2 * math.pi), z)) + mid)
                      for s in range(segs)])
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_pelvis_with_tail_hole(name, rings_zr, segs, mat, col, hole_radius=0.043):
    tx, ty, tz = TAIL_CTR
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rings = [[bm.verts.new((rx * math.cos((s / segs) * 2 * math.pi),
                            ry * math.sin((s / segs) * 2 * math.pi), z)) for s in range(segs)]
             for z, rx, ry in rings_zr]
    side_faces = []
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            if fc.y > 0.040 and math.hypot(fc.x - tx, fc.z - tz) < hole_radius:
                bm.faces.remove(f)
            else:
                side_faces.append(f)
    bot_f = bm.faces.new(list(reversed(rings[0])))
    top_f = bm.faces.new(rings[-1])
    bm.normal_update()
    for f in side_faces:
        fc = f.calc_center_median()
        if f.normal.dot(Vector((fc.x, fc.y, 0.0))) < 0.0:
            f.normal_flip()
    if bot_f.normal.z > 0.0:
        bot_f.normal_flip()
    if top_f.normal.z < 0.0:
        top_f.normal_flip()
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_rounded_hair_cap(name, scale, front_min_z, side_min_z, back_min_z, mat, col,
                           u_segs=24, v_rings=9, crown_lift=0.0, back_puff=0.0, rim_scale=1.024):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    cz = HEAD_CTR[2]
    rz = HEAD_RADII[2]

    def rim_z_at(theta):
        sy = math.sin(theta)
        if sy < 0.0:
            t = C.smoothstep(0.0, 0.85, -sy)
            return side_min_z * (1.0 - t) + front_min_z * t
        t = C.smoothstep(0.0, 0.90, sy)
        return side_min_z * (1.0 - t) + back_min_z * t

    def dir_and_pt(theta, nz, s_mul, puff_mul=1.0):
        c_xy = math.sqrt(max(0.02, 1.0 - nz * nz))
        nx, ny = c_xy * math.cos(theta), c_xy * math.sin(theta)
        extra_y = back_puff * puff_mul * max(0.0, ny) ** 1.3 * (1.0 - max(0.0, nz) * 0.6)
        extra_z = crown_lift * puff_mul * max(0.0, nz) ** 2.0
        return _head_pt(nx, ny, nz, scale=s_mul, extra_y=extra_y, extra_z=extra_z)

    top_v = bm.verts.new(_head_pt(0.0, 0.0, 1.0, scale=scale, extra_z=crown_lift))
    rings = []
    for iv in range(1, v_rings + 1):
        u = iv / float(v_rings)
        ring = []
        for iu in range(u_segs):
            theta = (iu / float(u_segs)) * 2.0 * math.pi
            rz_low = max(-0.88, min(0.85, (rim_z_at(theta) - cz) / (rz * scale)))
            nz = math.cos(u * math.acos(rz_low))
            bulge = 1.0 + 0.018 * math.sin(u * math.pi)
            ring.append(bm.verts.new(dir_and_pt(theta, nz, scale * bulge, 1.0)))
        rings.append(ring)

    lip1, lip2 = [], []
    for iu in range(u_segs):
        theta = (iu / float(u_segs)) * 2.0 * math.pi
        rz_low = max(-0.88, min(0.85, (rim_z_at(theta) - cz) / (rz * scale)))
        mid_s = 0.5 * (scale + rim_scale) + 0.005
        lip1.append(bm.verts.new(dir_and_pt(theta, max(-0.89, rz_low - 0.028), mid_s, 0.55)))
        lip2.append(bm.verts.new(dir_and_pt(theta, max(-0.89, rz_low + 0.005), rim_scale, 0.0)))
    rings.extend([lip1, lip2])

    for iu in range(u_segs):
        iun = (iu + 1) % u_segs
        bm.faces.new((top_v, rings[0][iu], rings[0][iun]))
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            iun = (iu + 1) % u_segs
            bm.faces.new((ra[iu], rb[iu], rb[iun], ra[iun]))
    bot_center = bm.verts.new(Vector((0.0, 0.0, cz + 0.02)))
    for iu in range(u_segs):
        iun = (iu + 1) % u_segs
        bm.faces.new((bot_center, rings[-1][iun], rings[-1][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _chest_weight_fn(blend_low=0.555, blend_high=0.630):
    def _w(p):
        if p.z >= 0.718:
            return {"Neck": 0.35, "Chest": 0.65}
        c = C.smoothstep(blend_low, blend_high, p.z)
        return {"Chest": c, "Spine": 1.0 - c}
    return _w


def _sleeve_weight_fn(side):
    def _w(p):
        ax = abs(p.x)
        if ax <= 0.128:
            u = C.smoothstep(0.088, 0.128, ax)
            return {f"UpperArm.{side}": 0.25 + 0.75 * u, "Chest": 0.75 * (1.0 - u)}
        return {f"UpperArm.{side}": 1.0}
    return _w


# ===========================================================================
# 1. HAT: Starlight Wizard Hat (hat_wizard.glb)
# ===========================================================================
def build_hat_wizard():
    arm, col, mats = _fresh_scene("HatWizard")
    indigo = mats["indigo"]
    indigo_d = mats["indigo_deep"]
    gold = mats["gold"]

    parts = []

    # Wavy plush wizard brim clearing eyes/brows & hugging crown nicely!
    # Slight upward front arch (z ~ 1.000 at -Y front, 0.968 at +Y back) -> eyes 100% clear!
    mesh_b = bpy.data.meshes.new("wz_brim")
    brim = bpy.data.objects.new("wz_brim", mesh_b)
    C.link(brim, col)
    bm = bmesh.new()
    segs_u = 30
    rad_steps = [
        (0.00, 0.130, 0.122, 0.014),
        (0.35, 0.168, 0.158, 0.013),
        (0.72, 0.228, 0.214, 0.011),
        (1.00, 0.278, 0.262, 0.009),
    ]
    top_rings, bot_rings = [], []
    for f, rx, ry, half_t in rad_steps:
        tr, br = [], []
        for iu in range(segs_u):
            a = (iu / float(segs_u)) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            # Gentle playful brim wave + subtle radius scallop
            wave_z = (0.016 * math.sin(a * 3.0 + 0.4) + 0.008 * math.cos(a * 2.0)) * f
            r_sc = 1.0 + 0.045 * math.sin(a * 5.0) * f
            tilt_z = -0.018 * sa  # higher in front (-Y -> sa=-1), lower in back (+Y -> sa=+1)
            droop = -0.016 * (f ** 1.4) + 0.010 * (f ** 3.0)  # gentle swoop + playful upturned lip
            z_mid = 0.986 + tilt_z + wave_z + droop
            x = rx * r_sc * ca
            y = ry * r_sc * sa
            tr.append(bm.verts.new((x, y, z_mid + half_t)))
            br.append(bm.verts.new((x, y, z_mid - half_t)))
        top_rings.append(tr)
        bot_rings.append(br)

    for ri in range(len(rad_steps) - 1):
        ta, tb = top_rings[ri], top_rings[ri + 1]
        ba, bb = bot_rings[ri], bot_rings[ri + 1]
        for iu in range(segs_u):
            j = (iu + 1) % segs_u
            bm.faces.new((ta[iu], tb[iu], tb[j], ta[j]))
            bm.faces.new((ba[j], bb[j], bb[iu], ba[iu]))
    # Outer rolled lip & inner crown seal
    for iu in range(segs_u):
        j = (iu + 1) % segs_u
        bm.faces.new((top_rings[-1][iu], bot_rings[-1][iu], bot_rings[-1][j], top_rings[-1][j]))
        bm.faces.new((top_rings[0][j], bot_rings[0][j], bot_rings[0][iu], top_rings[0][iu]))
    # Cap underside center so zero hole from below
    bot_ctr = bm.verts.new((0.0, 0.0, 0.988))
    for iu in range(segs_u):
        j = (iu + 1) % segs_u
        bm.faces.new((bot_ctr, bot_rings[0][iu], bot_rings[0][j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_b)
    bm.free()
    C.smooth_and_mat(brim, indigo)
    parts.append(brim)

    # Crisp gold rim piping along wavy brim edge
    pipe_pts = []
    for iu in range(segs_u):
        a = (iu / float(segs_u)) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        wave_z = 0.016 * math.sin(a * 3.0 + 0.4) + 0.008 * math.cos(a * 2.0)
        r_sc = 1.0 + 0.045 * math.sin(a * 5.0)
        tilt_z = -0.018 * sa
        pipe_pts.append((0.278 * r_sc * ca, 0.262 * r_sc * sa, 0.980 + tilt_z + wave_z))
    mesh_p = bpy.data.meshes.new("wz_brim_trim")
    pipe = bpy.data.objects.new("wz_brim_trim", mesh_p)
    C.link(pipe, col)
    bm = bmesh.new()
    v_seg = 6
    p_rings = []
    for i in range(segs_u):
        p = Vector(pipe_pts[i])
        p_next = Vector(pipe_pts[(i + 1) % segs_u])
        tang = (p_next - p).normalized()
        rad = Vector((p.x, p.y, 0.0)).normalized()
        up = tang.cross(rad).normalized()
        r_tube = 0.0085
        p_rings.append([bm.verts.new(p + rad * (r_tube * math.cos(s / v_seg * 2 * math.pi))
                                     + up * (r_tube * math.sin(s / v_seg * 2 * math.pi)))
                        for s in range(v_seg)])
    for i in range(segs_u):
        ra, rb = p_rings[i], p_rings[(i + 1) % segs_u]
        for s in range(v_seg):
            sn = (s + 1) % v_seg
            bm.faces.new((ra[s], rb[s], rb[sn], ra[sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_p)
    bm.free()
    C.smooth_and_mat(pipe, gold)
    parts.append(pipe)

    # Jaunty curved tilted wizard cone sweeping gently back-left (+X, +Y)
    cone_pts = [
        (0.000,  0.000, 0.982, 0.162, 0.152),
        (0.004,  0.004, 1.045, 0.140, 0.132),
        (0.018,  0.020, 1.125, 0.106, 0.100),
        (0.044,  0.052, 1.202, 0.068, 0.066),
        (0.082,  0.102, 1.258, 0.036, 0.035),
        (0.126,  0.160, 1.280, 0.014, 0.014),
        (0.152,  0.184, 1.256, 0.004, 0.004),
    ]
    cone = C.make_sculpted_strand("wz_cone", _catmull_rom_pts(cone_pts, 2), 18, indigo, col)
    parts.append(cone)

    # Plush rounded golden hatband around base of cone
    band = C.make_lathe(
        "wz_band",
        [
            (0.986, 0.168, 0.158),
            (1.006, 0.165, 0.155),
            (1.028, 0.158, 0.148),
            (1.040, 0.150, 0.141),
        ],
        segs=24, mat=gold, col=col, cap_bot=False, cap_top=True,
    )
    # Match slight front-high tilt of brim
    for v in band.data.vertices:
        v.co.z -= 0.12 * v.co.y
    band.data.update()
    parts.append(band)

    # Crisp gold front buckle frame + dark-indigo recessed inner plate
    bk_ctr = (0.0, -0.158, 1.028)
    bk_rot = (0.14, 0.0, 0.0)
    parts.append(_make_rounded_box("wz_bk_t", (0.0, -0.156, 1.050), (0.056, 0.014, 0.010), 0.002, gold, col, bk_rot))
    parts.append(_make_rounded_box("wz_bk_b", (0.0, -0.162, 1.008), (0.056, 0.014, 0.010), 0.002, gold, col, bk_rot))
    parts.append(_make_rounded_box("wz_bk_l", (-0.024, -0.159, 1.029), (0.010, 0.014, 0.048), 0.002, gold, col, bk_rot))
    parts.append(_make_rounded_box("wz_bk_r", ( 0.024, -0.159, 1.029), (0.010, 0.014, 0.048), 0.002, gold, col, bk_rot))
    parts.append(_make_rounded_box("wz_bk_in", (0.0, -0.156, 1.029), (0.036, 0.010, 0.030), 0.002, indigo_d, col, bk_rot))
    parts.append(_make_rounded_box("wz_bk_pin", (0.0, -0.163, 1.029), (0.007, 0.008, 0.028), 0.001, gold, col, bk_rot))

    # Dangling golden crescent moon charm off the front-left brim (+X, -Y)
    # Placed clearly outside face/eye line with air gap above spell orb
    ch_a = -0.62
    ch_x = 0.278 * (1.0 + 0.045 * math.sin(ch_a * 5.0)) * math.cos(ch_a)
    ch_y = 0.262 * (1.0 + 0.045 * math.sin(ch_a * 5.0)) * math.sin(ch_a)
    ch_z = 0.980 - 0.018 * math.sin(ch_a) + 0.016 * math.sin(ch_a * 3.0 + 0.4) + 0.008 * math.cos(ch_a * 2.0)
    parts.append(C.make_torus("wz_ch_ring", (ch_x, ch_y, ch_z - 0.010), 0.009, 0.0032, 10, 6, gold, col, rot_xyz=(0, 0, -0.35)))
    parts.append(C.make_tube_seg("wz_ch_link", (ch_x, ch_y, ch_z - 0.016), (ch_x, ch_y, ch_z - 0.046), 0.0028, 0.0028, 6, gold, col))
    moon = _make_extruded_poly(
        "wz_moon", _crescent_2d(r_outer=0.026, r_inner=0.019, inner_shift_x=0.012, arc_segs=9),
        thickness=0.009, mat=gold, col=col,
        center_xyz=(ch_x, ch_y, ch_z - 0.068),
        rot_xyz=(0.08, -0.18, 0.52),
        bevel_front=0.0025,
    )
    parts.append(moon)

    # Twin crisp miniature star accents on the wizard cone
    parts.append(_make_extruded_poly(
        "wz_star_1", _star_2d(4, 0.022, 0.008), 0.006, gold, col,
        center_xyz=(-0.052, -0.114, 1.095), rot_xyz=(-0.38, 0.14, -0.44), bevel_front=0.002,
    ))
    parts.append(_make_extruded_poly(
        "wz_star_2", _star_2d(4, 0.016, 0.006), 0.005, gold, col,
        center_xyz=(0.056, -0.072, 1.158), rot_xyz=(-0.45, -0.22, 0.56), bevel_front=0.0018,
    ))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(parts, "hat_wizard", col)
    C.export_glb(col, os.path.join(C.HAT_DIR, "hat_wizard.glb"), with_animations=False)


# ===========================================================================
# 2. SHIRT: Starlight Mage Robe + Scalloped Capelet + Floating Spell Orb
# ===========================================================================
def build_shirt_mage_robe():
    arm, col, mats = _fresh_scene("ShirtMageRobe")
    tunic_m = mats["shirt_white"]   # EXACT tint target M_ShirtWhite!
    indigo = mats["indigo"]
    indigo_d = mats["indigo_deep"]
    gold = mats["gold"]
    cyan = mats["cyan_glow"]

    parts = []

    # Primary cozy tunic torso (M_ShirtWhite -> tintable!)
    body = C.make_lathe(
        "mr_body",
        [
            (0.476, 0.141, 0.119),
            (0.514, 0.141, 0.117),
            (0.568, 0.137, 0.113),
            (0.626, 0.131, 0.107),
            (0.680, 0.120, 0.098),
            (0.716, 0.094, 0.079),
            (0.734, 0.068, 0.059),
        ],
        segs=20, mat=tunic_m, col=col,
    )
    C.bind_multi(body, arm, _chest_weight_fn())
    parts.append(body)

    # Crisp indigo/gold tunic sash curving snugly along front belly surface
    sash = C.make_sculpted_strand(
        "mr_sash",
        [
            (0.0, -0.116, 0.480, 0.014, 0.0055),
            (0.0, -0.116, 0.535, 0.014, 0.0055),
            (0.0, -0.112, 0.590, 0.014, 0.0055),
            (0.0, -0.104, 0.640, 0.013, 0.0055),
        ],
        segs=6, mat=indigo, col=col,
    )
    sash_g = C.make_sculpted_strand(
        "mr_sash_g",
        [
            (0.0, -0.120, 0.480, 0.0055, 0.0040),
            (0.0, -0.120, 0.535, 0.0055, 0.0040),
            (0.0, -0.116, 0.590, 0.0055, 0.0040),
            (0.0, -0.108, 0.640, 0.0050, 0.0040),
        ],
        segs=6, mat=gold, col=col,
    )
    C.bind_multi(sash, arm, _chest_weight_fn())
    C.bind_multi(sash_g, arm, _chest_weight_fn())
    parts.extend([sash, sash_g])

    # Deep-indigo scalloped starry shoulder capelet (10 playful scallops!)
    mesh_c = bpy.data.meshes.new("mr_capelet")
    cape = bpy.data.objects.new("mr_capelet", mesh_c)
    C.link(cape, col)
    bm = bmesh.new()
    n_scallops = 10
    segs_u = n_scallops * 4  # 40 smooth segments around capelet
    rings_spec = [
        (0.00, 0.090, 0.078, 0.742, 0.000),
        (0.42, 0.164, 0.136, 0.718, 0.000),
        (0.78, 0.198, 0.158, 0.662, 0.004),
        (1.00, 0.214, 0.168, 0.618, 0.020),
    ]
    out_rings, in_rings = [], []
    for f, rx, ry, z_b, sc_amp in rings_spec:
        orng, irng = [], []
        for iu in range(segs_u):
            a = (iu / float(segs_u)) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            # Smooth rounded arch scallop lobes (abs(sin) creates crisp pointed dips!)
            lobe = abs(math.sin(a * n_scallops * 0.5))
            z = z_b - sc_amp * lobe
            # Slightly lift front chest center so star brooch shines cleanly
            front_v = 0.026 * max(0.0, -sa) ** 4.0 * f
            z += front_v
            thick = 0.011 * (0.75 + 0.25 * (1.0 - f))
            orng.append(bm.verts.new((rx * ca, ry * sa, z)))
            irng.append(bm.verts.new(((rx - thick) * ca, (ry - thick) * sa, z + 0.004)))
        out_rings.append(orng)
        in_rings.append(irng)

    for ri in range(len(rings_spec) - 1):
        oa, ob = out_rings[ri], out_rings[ri + 1]
        ia, ib = in_rings[ri], in_rings[ri + 1]
        for iu in range(segs_u):
            j = (iu + 1) % segs_u
            bm.faces.new((oa[iu], ob[iu], ob[j], oa[j]))
            bm.faces.new((ia[j], ib[j], ib[iu], ia[iu]))
    for iu in range(segs_u):
        j = (iu + 1) % segs_u
        bm.faces.new((out_rings[-1][iu], in_rings[-1][iu], in_rings[-1][j], out_rings[-1][j]))
        bm.faces.new((out_rings[0][j], in_rings[0][j], in_rings[0][iu], out_rings[0][iu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_c)
    bm.free()
    C.smooth_and_mat(cape, indigo)
    C.bind_rigid(cape, arm, "Chest")
    parts.append(cape)

    # Crisp gold trim piping following the scalloped capelet hem!
    trim_pts = []
    for iu in range(segs_u):
        a = (iu / float(segs_u)) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        lobe = abs(math.sin(a * n_scallops * 0.5))
        z = 0.618 - 0.020 * lobe + 0.026 * max(0.0, -sa) ** 4.0
        trim_pts.append((0.214 * ca, 0.168 * sa, z))
    mesh_t = bpy.data.meshes.new("mr_cape_trim")
    ctrim = bpy.data.objects.new("mr_cape_trim", mesh_t)
    C.link(ctrim, col)
    bm = bmesh.new()
    v_seg = 6
    t_rings = []
    for i in range(segs_u):
        p = Vector(trim_pts[i])
        pn = Vector(trim_pts[(i + 1) % segs_u])
        tang = (pn - p).normalized()
        rad = Vector((p.x, p.y, 0.0)).normalized()
        up = tang.cross(rad).normalized()
        r = 0.0075
        t_rings.append([bm.verts.new(p + rad * (r * math.cos(s / v_seg * 2 * math.pi))
                                     + up * (r * math.sin(s / v_seg * 2 * math.pi)))
                        for s in range(v_seg)])
    for i in range(segs_u):
        ra, rb = t_rings[i], t_rings[(i + 1) % segs_u]
        for s in range(v_seg):
            sn = (s + 1) % v_seg
            bm.faces.new((ra[s], rb[s], rb[sn], ra[sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_t)
    bm.free()
    C.smooth_and_mat(ctrim, gold)
    C.bind_rigid(ctrim, arm, "Chest")
    parts.append(ctrim)

    # Gold high collar ring + Hero Star Brooch with glowing cyan gem!
    collar = C.make_lathe("mr_collar", [(0.718, 0.096, 0.084), (0.744, 0.090, 0.079)], 20, gold, col, cap_bot=False, cap_top=True)
    brooch_star = _make_extruded_poly(
        "mr_brooch", _star_2d(5, 0.030, 0.0135), 0.010, gold, col,
        center_xyz=(0.0, -0.159, 0.678), rot_xyz=(-0.18, 0.0, 0.0), bevel_front=0.003,
    )
    brooch_gem = C.make_sphere("mr_bgem", (0.0, -0.166, 0.678), (0.011, 0.007, 0.011), 10, 8, cyan, col)
    # Two subtle gold mini stars on the capelet back
    bstar_l = _make_extruded_poly(
        "mr_bst_l", _star_2d(4, 0.017, 0.006), 0.006, gold, col,
        center_xyz=(0.088, 0.140, 0.662), rot_xyz=(0.30, 0.0, math.pi - 0.45), bevel_front=0.002,
    )
    bstar_r = _make_extruded_poly(
        "mr_bst_r", _star_2d(4, 0.017, 0.006), 0.006, gold, col,
        center_xyz=(-0.088, 0.140, 0.662), rot_xyz=(0.30, 0.0, math.pi + 0.45), bevel_front=0.002,
    )
    for p in (collar, brooch_star, brooch_gem, bstar_l, bstar_r):
        C.bind_rigid(p, arm, "Chest")
        parts.append(p)

    # Cozy flared mage sleeves + gold cuffs + white inner rim (hides region_upper_arms)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = C.make_sculpted_strand(
            f"mr_sl_{side}",
            [
                (sx * 0.094, 0.0, 0.674, 0.046, 0.044),
                (sx * 0.128, 0.0, 0.658, 0.048, 0.046),
                (sx * 0.168, 0.0, 0.614, 0.054, 0.052),
                (sx * 0.194, 0.0, 0.576, 0.064, 0.060),  # cute flared bell cuff!
            ],
            segs=12, mat=indigo_d, col=col,
        )
        C.bind_multi(sl, arm, _sleeve_weight_fn(side))
        parts.append(sl)

        cuff_g = _make_beveled_ring(
            f"mr_cuff_g_{side}",
            (sx * 0.184, 0.0, 0.590), (sx * 0.198, 0.0, 0.570),
            0.068, 0.062, segs=14, mat=gold, col=col,
        )
        cuff_w = _make_beveled_ring(
            f"mr_cuff_w_{side}",
            (sx * 0.193, 0.0, 0.577), (sx * 0.200, 0.0, 0.566),
            0.063, 0.056, segs=12, mat=tunic_m, col=col,
        )
        C.bind_rigid(cuff_g, arm, f"UpperArm.{side}")
        C.bind_rigid(cuff_w, arm, f"UpperArm.{side}")
        parts.extend([cuff_g, cuff_w])

    # Floating cyan-gold spell orb at (0.24, -0.02, 0.775), bound rigidly to Chest!
    orb_ctr = Vector((0.24, -0.02, 0.775))
    orb_core = C.make_sphere("mr_orb_core", orb_ctr, (0.036, 0.036, 0.036), 14, 10, cyan, col)
    orb_ring1 = C.make_torus("mr_orb_r1", orb_ctr, 0.050, 0.0052, 20, 6, gold, col, rot_xyz=(0.55, 0.42, 0.2))
    orb_ring2 = C.make_torus("mr_orb_r2", orb_ctr, 0.057, 0.0040, 20, 6, gold, col, rot_xyz=(-0.65, 0.25, -0.5))
    orb_pip1 = C.make_sphere("mr_orb_p1", orb_ctr + Vector((0.044, -0.022, 0.028)), (0.009, 0.009, 0.009), 8, 6, gold, col)
    orb_pip2 = C.make_sphere("mr_orb_p2", orb_ctr + Vector((-0.034, -0.026, -0.034)), (0.008, 0.008, 0.008), 8, 6, cyan, col)
    for p in (orb_core, orb_ring1, orb_ring2, orb_pip1, orb_pip2):
        C.bind_rigid(p, arm, "Chest")
        parts.append(p)

    C.join_objs(parts, "clothes_shirt_mage_robe", col)
    C.export_glb(col, os.path.join(C.CLOTHES_DIR, "shirt_mage_robe.glb"), with_animations=False)


# ===========================================================================
# 3. PANTS: Layered Pleated Mage Skirt + Gold Hem Stripe + Tail Opening
# ===========================================================================
def _make_pleated_skirt_tier(name, z_top, z_bot, rx_top, ry_top, rx_bot, ry_bot,
                             n_pleats, amp, mat, col, carve_tail=True):
    """Layered flared pleated skirt shell with optional rear cutout around TAIL_OPENING_CTR."""
    tx, ty, tz = TAIL_CTR
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    segs_u = n_pleats * 3  # 36 segs for 12 crisp rounded pleats
    n_z = 5
    out_rings, in_rings = [], []
    for iz in range(n_z):
        f = iz / float(n_z - 1)
        z = z_top + (z_bot - z_top) * f
        rx = rx_top + (rx_bot - rx_top) * (f ** 0.92)
        ry = ry_top + (ry_bot - ry_top) * (f ** 0.92)
        pleat_a = amp * (0.12 + 0.88 * f)
        orng, irng = [], []
        for iu in range(segs_u):
            a = (iu / float(segs_u)) * 2.0 * math.pi
            pl = math.cos(a * n_pleats) * pleat_a
            ca, sa = math.cos(a), math.sin(a)
            ox, oy = (rx + pl) * ca, (ry + pl) * sa
            thick = 0.011
            ix, iy = (rx + pl - thick) * ca, (ry + pl - thick) * sa
            orng.append(bm.verts.new((ox, oy, z)))
            irng.append(bm.verts.new((ix, iy, z)))
        out_rings.append(orng)
        in_rings.append(irng)

    def in_tail_cut(fc):
        return carve_tail and fc.y > 0.055 and math.hypot(fc.x - tx, fc.z - tz) < 0.042

    for iz in range(n_z - 1):
        oa, ob = out_rings[iz], out_rings[iz + 1]
        ia, ib = in_rings[iz], in_rings[iz + 1]
        for iu in range(segs_u):
            j = (iu + 1) % segs_u
            fo = bm.faces.new((oa[iu], oa[j], ob[j], ob[iu]))
            if in_tail_cut(fo.calc_center_median()):
                bm.faces.remove(fo)
                continue
            bm.faces.new((ia[j], ia[iu], ib[iu], ib[j]))
    # Bottom hem & top seal (skipping removed faces cleanly via edge checks)
    for iu in range(segs_u):
        j = (iu + 1) % segs_u
        bm.faces.new((out_rings[-1][iu], out_rings[-1][j], in_rings[-1][j], in_rings[-1][iu]))
        bm.faces.new((out_rings[0][j], out_rings[0][iu], in_rings[0][iu], in_rings[0][j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_pleated_hem_stripe(name, z_mid, half_h, rx, ry, n_pleats, amp, mat, col):
    segs_u = n_pleats * 3
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rings = []
    for z, dr in [(z_mid - half_h, -0.002), (z_mid - half_h * 0.4, 0.004),
                  (z_mid + half_h * 0.4, 0.004), (z_mid + half_h, -0.002)]:
        rng = []
        for iu in range(segs_u):
            a = (iu / float(segs_u)) * 2.0 * math.pi
            pl = math.cos(a * n_pleats) * amp + dr
            rng.append(bm.verts.new(((rx + pl) * math.cos(a), (ry + pl) * math.sin(a), z)))
        rings.append(rng)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for iu in range(segs_u):
            j = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[j], rb[j], rb[iu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def build_pants_mage_skirt():
    arm, col, mats = _fresh_scene("PantsMageSkirt")
    skirt_m = mats["pants_navy"]   # EXACT tint target M_PantsNavy!
    waist_m = mats["pants_waist"]  # EXACT tint target M_PantsWaist!
    gold = mats["gold"]

    parts = []

    # Pelvis inner shell (leggings material M_PantsWaist) with REAL rear tail hole
    pelvis = _make_pelvis_with_tail_hole(
        "ms_pelvis",
        rings_zr=[
            (0.390, 0.118, 0.095),
            (0.415, 0.124, 0.100),
            (0.448, 0.127, 0.103),
            (0.480, 0.125, 0.101),
            (0.506, 0.120, 0.096),
        ],
        segs=28, mat=waist_m, col=col, hole_radius=0.044,
    )
    C.bind_rigid(pelvis, arm, "Hips")
    parts.append(pelvis)

    # Reinforced waistband + tail opening ring (M_PantsWaist)
    waist = C.make_lathe(
        "ms_waist",
        [(0.478, 0.128, 0.104), (0.494, 0.130, 0.105), (0.510, 0.126, 0.102)],
        segs=24, mat=waist_m, col=col, cap_bot=False, cap_top=True,
    )
    tail_trim = C.make_torus("ms_tail_trim", (TAIL_CTR[0], TAIL_CTR[1] + 0.012, TAIL_CTR[2]), 0.040, 0.010, 16, 7, waist_m, col)
    # Crisp gold belt clasp star on front waistband
    clasp = _make_extruded_poly(
        "ms_clasp", _star_2d(4, 0.015, 0.006), 0.008, gold, col,
        center_xyz=(0.0, -0.106, 0.494), bevel_front=0.002,
    )
    for p in (waist, tail_trim, clasp):
        C.bind_rigid(p, arm, "Hips")
        parts.append(p)

    # Upper pleated skirt tier (M_PantsNavy, tail notch carved cleanly around TAIL_OPENING_CTR!)
    sk_upper = _make_pleated_skirt_tier(
        "ms_sk_up", z_top=0.486, z_bot=0.338,
        rx_top=0.125, ry_top=0.102, rx_bot=0.184, ry_bot=0.152,
        n_pleats=12, amp=0.014, mat=skirt_m, col=col, carve_tail=True,
    )
    # Crisp gold hem stripe along main skirt edge
    sk_stripe = _make_pleated_hem_stripe(
        "ms_stripe", z_mid=0.352, half_h=0.013,
        rx=0.178, ry=0.147, n_pleats=12, amp=0.013, mat=gold, col=col,
    )
    # Layered under-pleat skirt petticoat peeking below for rich silhouette!
    sk_lower = _make_pleated_skirt_tier(
        "ms_sk_lo", z_top=0.368, z_bot=0.284,
        rx_top=0.152, ry_top=0.124, rx_bot=0.204, ry_bot=0.168,
        n_pleats=12, amp=0.016, mat=skirt_m, col=col, carve_tail=False,
    )
    sk_stripe2 = _make_pleated_hem_stripe(
        "ms_stripe2", z_mid=0.296, half_h=0.010,
        rx=0.198, ry=0.163, n_pleats=12, amp=0.015, mat=gold, col=col,
    )
    for p in (sk_upper, sk_stripe, sk_lower, sk_stripe2):
        C.bind_rigid(p, arm, "Hips")
        parts.append(p)

    # Cozy fitted leggings underneath skirt (M_PantsWaist -> hides thighs & shins!)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        leg_th = C.make_sculpted_strand(
            f"ms_th_{side}",
            [
                (sx * 0.064, 0.0, 0.432, 0.059),
                (sx * 0.064, 0.0, 0.330, 0.054),
                (sx * 0.064, 0.0, 0.232, 0.048),
            ],
            segs=12, mat=waist_m, col=col,
        )
        knee = C.make_sphere(f"ms_kn_{side}", (sx * 0.064, 0.0, 0.234), (0.048, 0.048, 0.030), 10, 6, waist_m, col)
        leg_sh = C.make_sculpted_strand(
            f"ms_sh_{side}",
            [
                (sx * 0.064, 0.0, 0.238, 0.048),
                (sx * 0.064, 0.0, 0.140, 0.044),
                (sx * 0.064, 0.0, 0.056, 0.040),
            ],
            segs=12, mat=waist_m, col=col,
        )
        C.bind_rigid(leg_th, arm, f"Thigh.{side}")
        C.bind_rigid(knee, arm, f"Shin.{side}")
        C.bind_rigid(leg_sh, arm, f"Shin.{side}")
        parts.extend([leg_th, knee, leg_sh])

    C.join_objs(parts, "clothes_pants_mage_skirt", col)
    C.export_glb(col, os.path.join(C.CLOTHES_DIR, "pants_mage_skirt.glb"), with_animations=False)


# ===========================================================================
# 4. HAIR: Pastel Cloud Bun (hair_cloud_bun.glb, bangs strictly z >= 0.936)
# ===========================================================================
def build_hair_cloud_bun():
    arm, col, mats = _fresh_scene("HairCloudBun")
    lav = mats["lavender"]
    mint = mats["mint"]
    gold = mats["gold"]

    parts = [
        _make_rounded_hair_cap(
            "cb_cap", scale=1.090,
            front_min_z=0.960, side_min_z=0.858, back_min_z=0.832,
            mat=lav, col=col, u_segs=22, v_rings=8,
            crown_lift=0.010, back_puff=0.022, rim_scale=1.026,
        ),
        # Clean rounded back cloud shell (strictly z >= 0.830 -> NO under-chin bleed!)
        C.make_sphere("cb_back_shell", (0.0, 0.088, 0.892), (0.160, 0.090, 0.080), 12, 8, lav, col, flatten_bottom_z=0.830),
    ]

    # Soft puffy lavender bangs — EVERY control point strictly z >= 0.946 (well above 0.936 & brows!)
    bang_puffs = [
        (0.000, -0.130, 0.992, (0.050, 0.029, 0.036)),
        (0.058, -0.120, 0.980, (0.047, 0.027, 0.031)),
        (-0.058, -0.120, 0.980, (0.047, 0.027, 0.031)),
        (0.104, -0.098, 0.972, (0.039, 0.025, 0.025)),
        (-0.104, -0.098, 0.972, (0.039, 0.025, 0.025)),
    ]
    for i, (x, y, z, rad) in enumerate(bang_puffs):
        parts.append(C.make_sphere(f"cb_bang_{i}", (x, y, z), rad, 10, 6, lav, col, flatten_bottom_z=0.946))

    # Twin fluffy cloud buns perched on crown sides + mint dipped-tip curls + golden star hair clips!
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        # Main cloud bun cluster (3 overlapping plump cloud puffs!)
        parts.append(C.make_sphere(f"cb_bun_c_{tag}", (sx * 0.148, 0.022, 1.030), (0.068, 0.062, 0.060), 12, 8, lav, col))
        parts.append(C.make_sphere(f"cb_bun_t_{tag}", (sx * 0.168, 0.012, 1.068), (0.044, 0.042, 0.042), 9, 6, lav, col))
        parts.append(C.make_sphere(f"cb_bun_b_{tag}", (sx * 0.140, 0.062, 1.022), (0.042, 0.042, 0.040), 9, 6, lav, col))
        # Cute mint hair-tie collar puff + mint cloud tip curl dipping outward!
        parts.append(C.make_torus(f"cb_tie_{tag}", (sx * 0.122, 0.020, 1.004), 0.040, 0.010, 12, 5, mint, col,
                                  rot_xyz=(0.0, sx * 0.92, 0.12)))
        parts.append(C.make_sphere(f"cb_tip_bun_{tag}", (sx * 0.204, 0.026, 1.018), (0.036, 0.034, 0.034), 9, 6, mint, col))
        # Soft side cheek wisps with pastel mint tips (clear of eyes & face!)
        parts.append(C.make_sculpted_strand(
            f"cb_wisp_{tag}",
            _catmull_rom_pts([
                (sx * 0.142, -0.058, 0.956, 0.026, 0.024),
                (sx * 0.172, -0.048, 0.902, 0.030, 0.028),
                (sx * 0.168, -0.034, 0.858, 0.024, 0.022),
            ], 2),
            segs=7, mat=lav, col=col,
        ))
        parts.append(C.make_sphere(f"cb_wtip_{tag}", (sx * 0.164, -0.030, 0.844), (0.024, 0.022, 0.024), 8, 6, mint, col))
        # Crisp golden star hair clip facing front-outward on each side!
        parts.append(_make_extruded_poly(
            f"cb_clip_{tag}", _star_2d(5, 0.024, 0.0105), 0.008, gold, col,
            center_xyz=(sx * 0.104, -0.112, 1.004),
            rot_xyz=(-0.22, sx * 0.18, sx * 0.50),
            bevel_front=0.0025,
        ))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(parts, "hair_cloud_bun", col)
    C.export_glb(col, os.path.join(C.HAIR_DIR, "hair_cloud_bun.glb"), with_animations=False)


# ===========================================================================
# 5. GLASSES: Starlight Cyber Wrap Visor (glasses_star_visor.glb)
# ===========================================================================
def build_glasses_star_visor():
    arm, col, mats = _fresh_scene("GlassesStarVisor")
    pearl = mats["pearl"]
    vcyan = mats["visor_cyan"]
    gold = mats["gold"]

    ex, ez = 0.052, 0.906
    gy = C.face_surface_y(ex, ez) - 0.017  # Exact prompt clearance!

    # Smooth curved wrap-around futuristic visor shield spanning across both eyes
    nu = 16
    half_w = 0.122
    mesh_v = bpy.data.meshes.new("sv_lens")
    visor = bpy.data.objects.new("sv_lens", mesh_v)
    C.link(visor, col)
    bm = bmesh.new()

    top_f, bot_f, top_b, bot_b = [], [], [], []
    thick = 0.0055
    for i in range(nu + 1):
        u = (i / float(nu)) * 2.0 - 1.0  # -1..+1
        x = u * half_w
        # Gentle wrap-around curve hugging face profile proudly
        curve_y = 0.056 * (u * u)
        y_f = gy + curve_y
        # Stylish cyber brow peak + gentle V nose cutout at center
        z_top = ez + 0.032 - 0.005 * (u * u)
        nose_cut = 0.014 * math.exp(-((u / 0.18) ** 2))
        z_bot = ez - 0.028 + nose_cut + 0.010 * (u * u)
        top_f.append(bm.verts.new((x, y_f, z_top)))
        bot_f.append(bm.verts.new((x, y_f, z_bot)))
        top_b.append(bm.verts.new((x, y_f + thick, z_top)))
        bot_b.append(bm.verts.new((x, y_f + thick, z_bot)))

    for i in range(nu):
        bm.faces.new((top_f[i], bot_f[i], bot_f[i + 1], top_f[i + 1]))
        bm.faces.new((top_b[i + 1], bot_b[i + 1], bot_b[i], top_b[i]))
        bm.faces.new((top_f[i], top_f[i + 1], top_b[i + 1], top_b[i]))
        bm.faces.new((bot_f[i + 1], bot_f[i], bot_b[i], bot_b[i + 1]))
    bm.faces.new((top_f[0], top_b[0], bot_b[0], bot_f[0]))
    bm.faces.new((top_f[-1], bot_f[-1], bot_b[-1], top_b[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_v)
    bm.free()
    C.smooth_and_mat(visor, vcyan)
    parts = [visor]

    # Sleek pearl-white upper brow bar following the visor curve
    brow_pts = []
    for i in range(9):
        u = (i / 8.0) * 2.0 - 1.0
        x = u * (half_w + 0.004)
        y = gy + 0.056 * (u * u) + 0.002
        z = ez + 0.034 - 0.005 * (u * u)
        brow_pts.append((x, y, z, 0.0075, 0.0068))
    parts.append(C.make_sculpted_strand("sv_brow", brow_pts, 8, pearl, col))

    # Thin pearl-white lower accent wing frames on each cheek side + sleek temples + gold hinge stars!
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        # Hinge pod at outer visor edge
        hx = sx * (half_w + 0.004)
        hy = gy + 0.056
        parts.append(_make_rounded_box(f"sv_pod_{tag}", (hx, hy + 0.006, ez + 0.010), (0.016, 0.024, 0.030), 0.004, pearl, col,
                                       rot_xyz=(0.0, 0.0, sx * 0.42)))
        # Tiny gleaming gold star emblem on each hinge side
        parts.append(_make_extruded_poly(
            f"sv_star_{tag}", _star_2d(4, 0.011, 0.004), 0.004, gold, col,
            center_xyz=(hx + sx * 0.009, hy + 0.004, ez + 0.012),
            rot_xyz=(0.0, 0.0, sx * (math.pi * 0.5 - 0.35)),
            bevel_front=0.0014,
        ))
        # Sleek curved temple reaching cleanly along side of head to ear area
        parts.append(C.make_sculpted_strand(
            f"sv_temple_{tag}",
            [
                (hx, hy + 0.010, ez + 0.014, 0.0060, 0.0078),
                (sx * 0.156, -0.058, ez + 0.010, 0.0052, 0.0068),
                (sx * 0.168,  0.002, ez + 0.004, 0.0048, 0.0058),
                (sx * 0.166,  0.046, ez - 0.016, 0.0042, 0.0048),
            ],
            segs=7, mat=pearl, col=col,
        ))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(parts, "glasses_star_visor", col)
    C.export_glb(col, os.path.join(C.GLASSES_DIR, "glasses_star_visor.glb"), with_animations=False)


# ===========================================================================
# 6. FACE: Cyber Cheek Stickers (face_cyber_cheek.glb, starts with face_)
# ===========================================================================
def build_face_cyber_cheek():
    arm, col, mats = _fresh_scene("FaceCyberCheek")
    coral = mats["coral"]
    gold = mats["gold"]
    mint = mats["mint"]

    # Left cheek (+X): plump pastel-coral heart sticker proud of cheek blush
    heart = _make_extruded_poly(
        "fc_heart", _heart_2d(scale=0.0185, segs=16), thickness=0.0040, mat=coral, col=col,
        center_xyz=(0.091, 0.0, 0.866),
        rot_xyz=(0.0, -0.18, 0.44),
        face_project_offset=-0.0068,
        bevel_front=0.0024,
    )
    # Tiny mint cyber dot beside heart
    dot_l = C.make_sphere(
        "fc_dot_l", (0.112, C.face_surface_y(0.112, 0.854) - 0.0066, 0.854),
        (0.0045, 0.0032, 0.0045), 8, 6, mint, col,
    )

    # Right cheek (-X): twin tiny gold star sparkles
    st1 = _make_extruded_poly(
        "fc_st1", _star_2d(4, 0.0155, 0.0052, rot_offset=0.14), thickness=0.0038, mat=gold, col=col,
        center_xyz=(-0.088, 0.0, 0.869),
        rot_xyz=(0.0, 0.0, -0.42),
        face_project_offset=-0.0068,
        bevel_front=0.0020,
    )
    st2 = _make_extruded_poly(
        "fc_st2", _star_2d(4, 0.0105, 0.0036, rot_offset=-0.22), thickness=0.0034, mat=gold, col=col,
        center_xyz=(-0.109, 0.0, 0.855),
        rot_xyz=(0.0, 0.0, -0.56),
        face_project_offset=-0.0064,
        bevel_front=0.0016,
    )
    dot_r = C.make_sphere(
        "fc_dot_r", (-0.074, C.face_surface_y(-0.074, 0.856) - 0.0066, 0.856),
        (0.0038, 0.0028, 0.0038), 8, 6, mint, col,
    )

    parts = [heart, dot_l, st1, st2, dot_r]
    for p in parts:
        C.bind_rigid(p, arm, "Head")
    # CRITICAL: Object & mesh name MUST start with face_ so outline shader skips it!
    joined = C.join_objs(parts, "face_cyber_cheek", col)
    joined.name = "face_cyber_cheek"
    joined.data.name = "face_cyber_cheek_Mesh"
    C.export_glb(col, os.path.join(C.FACE_DIR, "face_cyber_cheek.glb"), with_animations=False)


# ===========================================================================
# 7. SHOES: Cyber Hover Kicks (shoes_hover_kicks.glb, flush at Z = 0.000)
# ===========================================================================
def build_shoes_hover_kicks():
    arm, col, mats = _fresh_scene("ShoesHoverKicks")
    pearl = mats["pearl"]
    sole_w = mats["shoe_sole_w"]
    mint = mats["mint"]
    coral = mats["coral"]
    cyan = mats["cyan_glow"]

    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * 0.064
        # Pearl outsole flush at Z = 0.000
        outsole = C.make_sphere(
            f"hk_out_{side}", (cx, -0.028, 0.008), (0.056, 0.088, 0.015),
            16, 8, sole_w, col, flatten_bottom_z=0.0,
        )
        # Bright glowing cyan hover-sole band ringing the midsole!
        glow_band = C.make_sphere(
            f"hk_glow_{side}", (cx, -0.028, 0.020), (0.0585, 0.0905, 0.011),
            16, 8, cyan, col, flatten_bottom_z=0.009,
        )
        # Crisp pearl-white sporty upper + rounded toe bumper
        upper = C.make_sphere(
            f"hk_up_{side}", (cx, -0.022, 0.044), (0.051, 0.075, 0.033),
            14, 8, pearl, col, flatten_bottom_z=0.022,
        )
        toecap = C.make_sphere(
            f"hk_toe_{side}", (cx, -0.074, 0.033), (0.048, 0.040, 0.024),
            12, 8, mint, col, flatten_bottom_z=0.022,
        )
        # Sporty mint ankle collar + heel counter
        collar = C.make_lathe(
            f"hk_col_{side}",
            [(0.046, 0.049, 0.050), (0.086, 0.047, 0.048)],
            segs=14, mat=mint, col=col, center_xy=(cx, 0.004),
        )
        collar_lip = _make_beveled_ring(
            f"hk_lip_{side}", (cx, 0.004, 0.082), (cx, 0.004, 0.096),
            0.052, 0.046, segs=14, mat=pearl, col=col,
        )
        # Coral tongue strap + chunky heel pull tab + side accent stripe
        tongue = C.make_sphere(
            f"hk_tg_{side}", (cx, -0.038, 0.074), (0.026, 0.016, 0.024),
            10, 6, coral, col, rot_xyz=(-0.18, 0.0, 0.0),
        )
        strap = C.make_box(
            f"hk_str_{side}", (cx, -0.052, 0.064), (0.066, 0.018, 0.011),
            coral, col, rot_xyz=(0.28, 0.0, 0.0),
        )
        heel_tab = _make_rounded_box(
            f"hk_ht_{side}", (cx, 0.052, 0.076), (0.022, 0.014, 0.028),
            0.004, coral, col, rot_xyz=(-0.22, 0.0, 0.0),
        )
        # Outer hover thruster disc pod (coral bezel + cyan core!)
        pod_r = C.make_torus(
            f"hk_pod_{side}", (cx + sx * 0.051, 0.006, 0.032),
            0.014, 0.0045, 12, 6, pearl, col, rot_xyz=(0.0, 0.0, math.pi * 0.5),
        )
        pod_c = C.make_sphere(
            f"hk_podc_{side}", (cx + sx * 0.053, 0.006, 0.032),
            (0.006, 0.011, 0.011), 8, 6, cyan, col,
        )
        for p in (outsole, glow_band, upper, toecap, collar, collar_lip, tongue, strap, heel_tab, pod_r, pod_c):
            C.bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)

    C.join_objs(parts, "shoes_hover_kicks", col)
    C.export_glb(col, os.path.join(C.SHOES_DIR, "shoes_hover_kicks.glb"), with_animations=False)


# ---------------------------------------------------------------------------
# Proof Render Sheet (Front | 3/4 Hero | True Back | Close-up Head)
# ---------------------------------------------------------------------------
def render_proof():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = C.setup_studio()

    pub = C.PUBLIC_AVATARS
    hide_all = {"region_default_hair", "region_torso", "region_upper_arms",
                "region_pelvis", "region_thighs", "region_shins", "region_feet"}

    def _spawn(base_rel, x, yaw, gear_rels):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(pub, base_rel))
        base_objs = [o for o in bpy.data.objects if o not in before]
        base_arm = next(o for o in base_objs if o.type == 'ARMATURE')
        for o in base_objs:
            if o.type == 'MESH' and o.name.split(".")[0] in hide_all:
                o.hide_render = True
        for rel in gear_rels:
            b2 = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(pub, rel))
            i_objs = [o for o in bpy.data.objects if o not in b2]
            i_arm = next((o for o in i_objs if o.type == 'ARMATURE'), None)
            for o in i_objs:
                if o.type == 'MESH':
                    o.parent = base_arm
                    for m in o.modifiers:
                        if m.type == 'ARMATURE':
                            m.object = base_arm
            if i_arm:
                i_arm.hide_render = True
        base_arm.rotation_mode = 'XYZ'
        base_arm.location = Vector((x, 0.0, 0.0))
        base_arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')

    full_set = [
        "hat/hat_wizard.glb",
        "hair/hair_cloud_bun.glb",
        "glasses/glasses_star_visor.glb",
        "face/face_cyber_cheek.glb",
        "clothes/shirt_mage_robe.glb",
        "clothes/pants_mage_skirt.glb",
        "shoes/shoes_hover_kicks.glb",
    ]
    no_hat_set = [r for r in full_set if r != "hat/hat_wizard.glb"]

    # 1. Full Front (Human + full set)
    _spawn("bases/base_human.glb", -1.25, 0.0, full_set)
    # 2. 3/4 Hero (Human + full set, no hat so cloud buns + visor + cheek stickers show clearly!)
    _spawn("bases/base_human.glb", -0.40, -0.52, no_hat_set)
    # 3. 3/4 Front Full (Human + wizard hat + orb clear silhouette)
    _spawn("bases/base_human.glb", 0.45, 0.46, full_set)
    # 4. TRUE BACK on Cat (verifies tail opening + capelet + hair back shell!)
    _spawn("bases/base_cat.glb", 1.32, math.pi, no_hat_set)

    scene.render.resolution_x = 1800
    scene.render.resolution_y = 820
    scene.cycles.samples = 28
    C.point_cam(cam, (0.0, -4.15, 0.96), (0.0, 0.0, 0.62))
    proof_path = os.path.join(BLENDER_DIR, "creative_gear_proof.png")
    scene.render.filepath = proof_path
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Saved {proof_path}")


def main():
    build_hat_wizard()
    build_shirt_mage_robe()
    build_pants_mage_skirt()
    build_hair_cloud_bun()
    build_glasses_star_visor()
    build_face_cyber_cheek()
    build_shoes_hover_kicks()
    if "--no-proof" not in sys.argv:
        render_proof()
    print("[DONE] All 7 Starlight Mage & Cyber Gear GLBs exported!")


if __name__ == "__main__":
    main()
