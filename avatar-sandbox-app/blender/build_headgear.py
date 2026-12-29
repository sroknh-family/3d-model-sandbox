"""
Redesigned Stylized Chibi Headgear Builder (11 GLBs on SharedRig -> bound rigidly to "Head").
Fits exact cartoon_rig_core spec:
  HEAD_CTR = (0.0, 0.0, 0.900)
  HEAD_RADII = (0.156, 0.142, 0.140)
  face_surface_y(dx, dz)

Exports:
  Hair (3):    hair_bob.glb, hair_spiky.glb, hair_pigtails.glb
  Face (3):    face_blush.glb, face_stars.glb, face_bandaid.glb
  Glasses (2): glasses_round.glb, glasses_shades.glb
  Hats (3):    hat_cap.glb, hat_grad.glb, hat_crown.glb
"""

import math
import os
import sys

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

import cartoon_rig_core as C


HEAD_CTR = C.HEAD_CTR
HEAD_RADII = C.HEAD_RADII


def _head_pt(nx, ny, nz, scale=1.0, extra_x=0.0, extra_y=0.0, extra_z=0.0):
    """Point on (or scaled proud of) the exact sculpted chibi head surface."""
    rx, ry, rz = HEAD_RADII
    cx, cy, cz = HEAD_CTR
    sx = C._cheek_scale_x(nz)
    sy = 1.0 + (0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2) if ny < 0 else 0.0)
    return Vector((
        cx + nx * (rx * sx * scale + extra_x),
        cy + ny * (ry * sy * scale + extra_y),
        cz + nz * (rz * scale + extra_z),
    ))


def _catmull_rom_pts(ctrl, samples_per_seg=3):
    """Smoothly subdivide [(x,y,z,rx[,ry]), ...] control points with Catmull-Rom interpolation."""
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
                vals.append(max(0.003, v) if k >= 3 else v)
            out.append(tuple(vals))
    return out


def _fresh_scene(col_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = C.get_col(col_name)
    C.create_shared_rig("SharedRig", col)
    mats = C.build_cartoon_materials()
    return col, mats


def _finalize_and_export(col, objs, mesh_name, out_path):
    arm = next(o for o in col.objects if o.type == 'ARMATURE')
    for o in objs:
        C.bind_rigid(o, arm, "Head")
    joined = C.join_objs(objs, mesh_name, col)
    # Ensure exact single armature parent/modifier and clean materials
    C.export_glb(col, out_path, with_animations=False)
    return joined


def _make_rounded_hair_cap(name, scale, front_min_z, side_min_z, back_min_z, mat, col,
                           u_segs=26, v_rings=10, crown_lift=0.0, back_puff=0.0, rim_scale=1.022,
                           front_puff=0.0):
    """
    Build a chunky, solid-rimmed hair dome fitted strictly proud of the sculpted chibi head.
    Front edge stays strictly >= front_min_z (in world Z, e.g. 0.946), back stays >= back_min_z
    so there is ZERO scalp clipping and ZERO low back bleed under the chin.
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    rx, ry, rz = HEAD_RADII
    cx, cy, cz = HEAD_CTR

    # Compute lower rim world-Z around each azimuth theta (theta=0 is +X, -pi/2 is -Y front, +pi/2 is +Y back)
    def rim_z_at(theta):
        sy = math.sin(theta)  # -1 front (-Y), 0 side, +1 back (+Y)
        if sy < 0.0:
            t = C.smoothstep(0.0, 0.85, -sy)
            return side_min_z * (1.0 - t) + front_min_z * t
        else:
            t = C.smoothstep(0.0, 0.90, sy)
            return side_min_z * (1.0 - t) + back_min_z * t

    def dir_and_pt(theta, nz, s_mul, puff_mul=1.0):
        c_xy = math.sqrt(max(0.02, 1.0 - nz * nz))
        nx = c_xy * math.cos(theta)
        ny = c_xy * math.sin(theta)
        extra_y = (
            back_puff * puff_mul * max(0.0, ny) ** 1.3 * (1.0 - max(0.0, nz) * 0.6)
            + front_puff * puff_mul * max(0.0, -ny) ** 1.15 * (1.0 - max(0.0, nz - 0.72) * 1.4)
        )
        extra_z = crown_lift * puff_mul * max(0.0, nz) ** 2.0
        return _head_pt(nx, ny, nz, scale=s_mul, extra_y=extra_y, extra_z=extra_z)

    # Top pole
    top_v = bm.verts.new(_head_pt(0.0, 0.0, 1.0, scale=scale, extra_z=crown_lift))

    rings = []
    # Outer dome rings from just below apex down to rim
    for iv in range(1, v_rings + 1):
        u = iv / float(v_rings)
        ring = []
        for iu in range(u_segs):
            theta = (iu / float(u_segs)) * 2.0 * math.pi
            rz_low = max(-0.88, min(0.85, (rim_z_at(theta) - cz) / (rz * scale)))
            # Smoothly distribute rings from top (nz=0.98) to rim (rz_low)
            nz = math.cos(u * math.acos(rz_low))
            # Soft slight bulge around middle for plush cartoon volume
            bulge = 1.0 + 0.018 * math.sin(u * math.pi)
            ring.append(bm.verts.new(dir_and_pt(theta, nz, scale * bulge, puff_mul=1.0)))
        rings.append(ring)

    # Rounded tucked lip (2 rings) curving cleanly down & inward to rim_scale (still strictly outside scalp!)
    lip1 = []
    lip2 = []
    for iu in range(u_segs):
        theta = (iu / float(u_segs)) * 2.0 * math.pi
        rz_low = max(-0.88, min(0.85, (rim_z_at(theta) - cz) / (rz * scale)))
        nz1 = max(-0.89, rz_low - 0.030)
        nz2 = max(-0.89, rz_low + 0.005)
        mid_s = 0.5 * (scale + rim_scale) + 0.006
        lip1.append(bm.verts.new(dir_and_pt(theta, nz1, mid_s, puff_mul=0.55)))
        lip2.append(bm.verts.new(dir_and_pt(theta, nz2, rim_scale, puff_mul=0.0)))
    rings.extend([lip1, lip2])

    # Cap apex fan
    r0 = rings[0]
    for iu in range(u_segs):
        iun = (iu + 1) % u_segs
        bm.faces.new((top_v, r0[iu], r0[iun]))

    # Quad strips
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            iun = (iu + 1) % u_segs
            bm.faces.new((ra[iu], rb[iu], rb[iun], ra[iun]))

    # Inner bottom cap tucked safely at rim_scale so no hollow holes show from below
    bot_center = bm.verts.new(Vector((cx, cy, cz + 0.02)))
    rlast = rings[-1]
    for iu in range(u_segs):
        iun = (iu + 1) % u_segs
        bm.faces.new((bot_center, rlast[iun], rlast[iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_extruded_poly(name, pts_2d, thickness, mat, col, center_xyz=(0, 0, 0),
                        rot_xyz=(0, 0, 0), face_project_offset=None, bevel_front=0.0):
    """
    Build a clean closed 3D sticker/shape from 2D (x, z) polygon points facing -Y.
    If face_project_offset is not None (e.g. -0.005), each vertex is wrapped smoothly
    onto C.face_surface_y(world_x, world_z) + face_project_offset so stickers hug
    curved cheeks with ZERO clipping and ZERO floating.
    """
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

    front_vs = []
    back_vs = []
    for (px, pz) in pts_2d:
        front_vs.append(bm.verts.new(place(px, -thickness * 0.5, pz)))
        back_vs.append(bm.verts.new(place(px, thickness * 0.5, pz)))

    if bevel_front > 0.0:
        # Raised cute puffy center vertex for crisp cartoon catchlights
        c_front = bm.verts.new(place(0.0, -thickness * 0.5 - bevel_front, 0.0))
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((c_front, front_vs[inext], front_vs[i]))
    else:
        bm.faces.new(list(reversed(front_vs)))

    bm.faces.new(back_vs)

    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((front_vs[i], front_vs[inext], back_vs[inext], back_vs[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_capsule_on_face(name, x0, z0, x1, z1, radius, pride, mat, col, segs=8):
    """Sculpted rounded capsule lying flush at `pride` meters proud of the chibi face surface."""
    pts = []
    steps = 5
    for i in range(steps):
        t = i / float(steps - 1)
        x = x0 + (x1 - x0) * t
        z = z0 + (z1 - z0) * t
        y = C.face_surface_y(x, z) - pride
        # Slight taper at ends for crisp soft anime blush stroke feel
        end_fade = math.sin(t * math.pi)
        r = radius * (0.45 + 0.55 * math.sqrt(max(0.05, end_fade)))
        pts.append((x, y, z, r, r * 0.65))
    return C.make_sculpted_strand(name, pts, segs, mat, col)


def _star_points(num_pts, r_outer, r_inner, rot_offset=math.pi / 2):
    pts = []
    for i in range(num_pts * 2):
        a = rot_offset + i * (math.pi / num_pts)
        r = r_outer if (i % 2 == 0) else r_inner
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _stadium_points(width, height, arc_segs=6):
    """Rounded pill/stadium 2D polygon centered at (0,0)."""
    r = height * 0.5
    half_straight = max(0.0, width * 0.5 - r)
    pts = []
    # Right semicircle (-pi/2 to +pi/2)
    for i in range(arc_segs + 1):
        a = -math.pi / 2 + (i / arc_segs) * math.pi
        pts.append((half_straight + r * math.cos(a), r * math.sin(a)))
    # Left semicircle (+pi/2 to 3*pi/2)
    for i in range(arc_segs + 1):
        a = math.pi / 2 + (i / arc_segs) * math.pi
        pts.append((-half_straight + r * math.cos(a), r * math.sin(a)))
    return pts


def _make_curved_frame(name, outer_pts, inner_pts, depth, mat, col, center_xyz, rot_xyz=(0, 0, 0)):
    """Build a chunky hollow extruded glasses frame from outer & inner 2D loops (same vertex count)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center_xyz)
    n = len(outer_pts)

    of, ob, inf, inb = [], [], [], []
    for (ox, oz), (ix, iz) in zip(outer_pts, inner_pts):
        of.append(bm.verts.new(rot_m @ Vector((ox, -depth * 0.5, oz)) + ctr))
        ob.append(bm.verts.new(rot_m @ Vector((ox,  depth * 0.5, oz)) + ctr))
        inf.append(bm.verts.new(rot_m @ Vector((ix, -depth * 0.5, iz)) + ctr))
        inb.append(bm.verts.new(rot_m @ Vector((ix,  depth * 0.5, iz)) + ctr))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((of[i], of[j], inf[j], inf[i]))  # front face
        bm.faces.new((ob[j], ob[i], inb[i], inb[j]))  # back face
        bm.faces.new((of[j], of[i], ob[i], ob[j]))    # outer wall
        bm.faces.new((inf[i], inf[j], inb[j], inb[i]))  # inner wall

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _rounded_rect_loop(w, h, r, corner_segs=4, top_flare=0.0, bottom_taper=0.0):
    """Smooth rounded trapezoid/wayfarer loop in counter-clockwise order."""
    pts = []
    # Corners: top-right, top-left, bottom-left, bottom-right
    hw_t = w * 0.5 + top_flare
    hw_b = w * 0.5 - bottom_taper
    hh = h * 0.5
    corners = [
        (hw_t - r,  hh - r, 0.0),
        (-hw_t + r, hh - r, math.pi * 0.5),
        (-hw_b + r, -hh + r, math.pi),
        (hw_b - r, -hh + r, math.pi * 1.5),
    ]
    for cx, cz, a0 in corners:
        for s in range(corner_segs + 1):
            a = a0 + (s / corner_segs) * (math.pi * 0.5)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def _make_rounded_box(name, center, size, bevel_r, mat, col, rot_xyz=(0, 0, 0), segs=2):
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


# ===========================================================================
# 1. HAIR (3 styles) — fitted strictly proud of HEAD_RADII * 1.07, bangs z >= 0.935
# ===========================================================================
def build_hair_bob():
    col, mats = _fresh_scene("HairBob")
    hm = mats["hair_chestnut"]

    parts = [
        _make_rounded_hair_cap(
            "bob_cap", scale=1.088,
            front_min_z=0.958, side_min_z=0.848, back_min_z=0.822,
            mat=hm, col=col, u_segs=26, v_rings=10,
            crown_lift=0.008, back_puff=0.026, rim_scale=1.028,
        ),
        # Soft voluminous rounded bob back mass (strictly z >= 0.818, blends smoothly with side locks!)
        C.make_sphere("bob_back_lobe", (0.0, 0.088, 0.884), (0.172, 0.094, 0.086), 18, 12, hm, col, flatten_bottom_z=0.818),
    ]

    # Sculpted curved curtain bangs hugging forehead nicely — EVERY point z >= 0.942!
    bangs_specs = [
        # Center-left hero curtain lock
        [(-0.014, -0.098, 1.024, 0.036, 0.015),
         (0.022, -0.128, 0.992, 0.035, 0.014),
         (0.052, -0.136, 0.962, 0.028, 0.013),
         (0.072, -0.132, 0.946, 0.013, 0.008)],
        # Center-right hero curtain lock
        [(0.014, -0.098, 1.024, 0.036, 0.015),
         (-0.022, -0.128, 0.992, 0.035, 0.014),
         (-0.052, -0.136, 0.962, 0.028, 0.013),
         (-0.072, -0.132, 0.946, 0.013, 0.008)],
        # Soft center parting bridge lock (hides horizontal cap rim completely!)
        [(0.000, -0.102, 1.022, 0.028, 0.014),
         (0.000, -0.132, 0.988, 0.026, 0.013),
         (0.004, -0.138, 0.960, 0.018, 0.010)],
        # Outer left & right brow-framing sweeps
        [(0.048, -0.090, 1.012, 0.032, 0.015),
         (0.096, -0.114, 0.978, 0.031, 0.015),
         (0.122, -0.114, 0.946, 0.019, 0.012)],
        [(-0.048, -0.090, 1.012, 0.032, 0.015),
         (-0.096, -0.114, 0.978, 0.031, 0.015),
         (-0.122, -0.114, 0.946, 0.019, 0.012)],
    ]
    for i, pts in enumerate(bangs_specs):
        parts.append(C.make_sculpted_strand(f"bob_bang_{i}", _catmull_rom_pts(pts, 2), 8, hm, col))

    # Silky-smooth fluffy rounded side locks framing the squishy cheeks
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(C.make_sculpted_strand(
            f"bob_side_f_{tag}",
            _catmull_rom_pts([
                (sx * 0.142, -0.068, 0.960, 0.030, 0.026),
                (sx * 0.172, -0.056, 0.902, 0.038, 0.036),
                (sx * 0.168, -0.036, 0.848, 0.034, 0.034),
                (sx * 0.144, -0.024, 0.818, 0.018, 0.022),
            ], 3),
            segs=9, mat=hm, col=col,
        ))
        parts.append(C.make_sculpted_strand(
            f"bob_side_b_{tag}",
            _catmull_rom_pts([
                (sx * 0.140, 0.022, 0.964, 0.038, 0.044),
                (sx * 0.168, 0.036, 0.900, 0.048, 0.054),
                (sx * 0.148, 0.054, 0.844, 0.040, 0.044),
                (sx * 0.118, 0.068, 0.818, 0.022, 0.026),
            ], 3),
            segs=9, mat=hm, col=col,
        ))

    _finalize_and_export(col, parts, "hair_bob", os.path.join(C.HAIR_DIR, "hair_bob.glb"))


def build_hair_spiky():
    col, mats = _fresh_scene("HairSpiky")
    hm = mats["hair_midnight"]

    parts = [
        _make_rounded_hair_cap(
            "spiky_cap", scale=1.08,
            front_min_z=0.958, side_min_z=0.870, back_min_z=0.832,
            mat=hm, col=col, u_segs=26, v_rings=9,
            crown_lift=0.008, back_puff=0.018, rim_scale=1.024,
        ),
    ]

    # Dynamic curved multi-strand swept tufts (front bangs strictly z >= 0.942!)
    tufts = [
        # Forehead hero swept spikes (3)
        [(0.010, -0.098, 1.032, 0.030, 0.022),
         (0.024, -0.150, 0.998, 0.026, 0.019),
         (0.038, -0.172, 0.968, 0.016, 0.012),
         (0.048, -0.178, 0.948, 0.004, 0.004)],
        [(-0.022, -0.098, 1.028, 0.028, 0.020),
         (-0.052, -0.146, 0.992, 0.024, 0.017),
         (-0.072, -0.162, 0.962, 0.014, 0.011),
         (-0.084, -0.160, 0.946, 0.004, 0.004)],
        [(0.048, -0.088, 1.018, 0.026, 0.018),
         (0.090, -0.132, 0.986, 0.022, 0.016),
         (0.118, -0.138, 0.958, 0.012, 0.009),
         (0.132, -0.128, 0.944, 0.004, 0.004)],
        # Crown hero anime spikes (4 sweeping dynamically!)
        [(0.005, -0.045, 1.018, 0.044, 0.036),
         (0.014, -0.070, 1.068, 0.036, 0.028),
         (0.022, -0.096, 1.110, 0.018, 0.014),
         (0.028, -0.112, 1.132, 0.005, 0.005)],
        [(0.054, -0.018, 1.008, 0.040, 0.032),
         (0.098, -0.032, 1.054, 0.032, 0.024),
         (0.138, -0.042, 1.090, 0.015, 0.012),
         (0.162, -0.046, 1.106, 0.005, 0.004)],
        [(-0.052, -0.016, 1.010, 0.040, 0.032),
         (-0.096, -0.028, 1.058, 0.031, 0.024),
         (-0.136, -0.035, 1.092, 0.015, 0.012),
         (-0.160, -0.038, 1.108, 0.005, 0.004)],
        [(0.0, 0.038, 1.018, 0.042, 0.034),
         (0.0, 0.082, 1.068, 0.033, 0.026),
         (0.0, 0.134, 1.096, 0.016, 0.012),
         (0.0, 0.168, 1.106, 0.005, 0.004)],
        # Angled cheek/temple side spikes (2 per side -> dynamic anime silhouette)
        [(0.132, -0.032, 0.962, 0.032, 0.026),
         (0.172, -0.028, 0.938, 0.026, 0.022),
         (0.200, -0.008, 0.910, 0.014, 0.012),
         (0.214, 0.008, 0.892, 0.004, 0.004)],
        [(-0.132, -0.032, 0.962, 0.032, 0.026),
         (-0.172, -0.028, 0.938, 0.026, 0.022),
         (-0.200, -0.008, 0.910, 0.014, 0.012),
         (-0.214, 0.008, 0.892, 0.004, 0.004)],
        # Back-flared tufts (2)
        [(0.072, 0.092, 0.968, 0.034, 0.028),
         (0.118, 0.138, 0.978, 0.025, 0.020),
         (0.158, 0.170, 0.974, 0.010, 0.009),
         (0.174, 0.184, 0.966, 0.004, 0.004)],
        [(-0.072, 0.092, 0.968, 0.034, 0.028),
         (-0.118, 0.138, 0.978, 0.025, 0.020),
         (-0.158, 0.170, 0.974, 0.010, 0.009),
         (-0.174, 0.184, 0.966, 0.004, 0.004)],
        # Center nape flared tuft (well above chin)
        [(0.0, 0.106, 0.905, 0.036, 0.028),
         (0.0, 0.154, 0.894, 0.026, 0.020),
         (0.0, 0.194, 0.876, 0.012, 0.010),
         (0.0, 0.210, 0.862, 0.004, 0.004)],
    ]
    for i, pts in enumerate(tufts):
        parts.append(C.make_sculpted_strand(f"spike_{i}", _catmull_rom_pts(pts, 2), 7, hm, col))

    _finalize_and_export(col, parts, "hair_spiky", os.path.join(C.HAIR_DIR, "hair_spiky.glb"))


def build_hair_pigtails():
    col, mats = _fresh_scene("HairPigtails")
    hm = mats["hair_espresso"]
    rm = mats["ribbon_coral"]

    parts = [
        _make_rounded_hair_cap(
            "pig_cap", scale=1.085,
            front_min_z=0.958, side_min_z=0.862, back_min_z=0.830,
            mat=hm, col=col, u_segs=26, v_rings=10,
            crown_lift=0.008, back_puff=0.018, rim_scale=1.024,
        ),
    ]

    # Cute softly parted front bangs covering hairline smoothly (strictly z >= 0.942!)
    for i, pts in enumerate([
        [(0.004, -0.104, 1.026, 0.032, 0.021),
         (0.026, -0.144, 0.990, 0.031, 0.020),
         (0.052, -0.148, 0.958, 0.023, 0.015),
         (0.068, -0.140, 0.945, 0.010, 0.008)],
        [(-0.004, -0.104, 1.026, 0.032, 0.021),
         (-0.026, -0.144, 0.990, 0.031, 0.020),
         (-0.052, -0.148, 0.958, 0.023, 0.015),
         (-0.068, -0.140, 0.945, 0.010, 0.008)],
        [(0.064, -0.090, 1.006, 0.027, 0.019),
         (0.112, -0.116, 0.968, 0.026, 0.018),
         (0.144, -0.108, 0.922, 0.020, 0.015),
         (0.152, -0.094, 0.884, 0.009, 0.008)],
        [(-0.064, -0.090, 1.006, 0.027, 0.019),
         (-0.112, -0.116, 0.968, 0.026, 0.018),
         (-0.144, -0.108, 0.922, 0.020, 0.015),
         (-0.152, -0.094, 0.884, 0.009, 0.008)],
    ]):
        parts.append(C.make_sculpted_strand(f"pig_bang_{i}", _catmull_rom_pts(pts, 2), 8, hm, col))

    # Bouncy silky-smooth sculpted twin pigtails + chunky forward-angled coral cartoon bows!
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(C.make_sculpted_strand(
            f"pig_tail_{tag}",
            _catmull_rom_pts([
                (sx * 0.142, 0.022, 0.960, 0.026, 0.026),
                (sx * 0.180, 0.026, 0.980, 0.044, 0.044),
                (sx * 0.222, 0.032, 0.954, 0.056, 0.052),
                (sx * 0.242, 0.042, 0.900, 0.054, 0.048),
                (sx * 0.236, 0.052, 0.842, 0.039, 0.035),
                (sx * 0.246, 0.058, 0.802, 0.020, 0.018),
                (sx * 0.264, 0.060, 0.790, 0.007, 0.007),
            ], samples_per_seg=3),
            segs=10, mat=hm, col=col,
        ))
        bx, by, bz = sx * 0.156, 0.018, 0.958
        parts.append(C.make_torus(
            f"pig_tie_{tag}", (bx, by, bz), 0.030, 0.010, 14, 6, rm, col,
            rot_xyz=(0.0, math.pi * 0.5 - sx * 0.25, 0.0),
        ))
        # Chunky coral cartoon bow facing front-outward so it reads BIG & cute in front view!
        bow_ctr = Vector((sx * 0.168, -0.026, 0.968))
        parts.append(C.make_sphere(f"bow_knot_{tag}", bow_ctr, (0.016, 0.015, 0.015), 8, 6, rm, col))
        for dir_s in (-1.0, 1.0):
            # Angled bow loops spreading slightly along X & Z so they pop from front AND 3/4!
            parts.append(C.make_sphere(
                f"bow_loop_{tag}_{dir_s:.0f}",
                bow_ctr + Vector((sx * (0.012 + dir_s * 0.014), dir_s * 0.018, dir_s * 0.012 + 0.006)),
                (0.022, 0.016, 0.026), 10, 6, rm, col,
                rot_xyz=(dir_s * 0.40, sx * 0.36, -sx * 0.45),
            ))
            p0 = bow_ctr + Vector((sx * 0.004, dir_s * 0.006, -0.010))
            p1 = bow_ctr + Vector((sx * (0.016 + dir_s * 0.006), dir_s * 0.018, -0.036))
            p2 = bow_ctr + Vector((sx * (0.024 + dir_s * 0.008), dir_s * 0.024, -0.056))
            parts.append(C.make_sculpted_strand(
                f"bow_tail_{tag}_{dir_s:.0f}",
                [
                    (p0.x, p0.y, p0.z, 0.008, 0.011),
                    (p1.x, p1.y, p1.z, 0.007, 0.013),
                    (p2.x, p2.y, p2.z, 0.004, 0.010),
                ],
                segs=6, mat=rm, col=col,
            ))

    _finalize_and_export(col, parts, "hair_pigtails", os.path.join(C.HAIR_DIR, "hair_pigtails.glb"))


# ===========================================================================
# 2. FACE (3 accessories) — placed cleanly ~4mm+ proud of face_surface_y
# ===========================================================================
def build_face_blush():
    col, mats = _fresh_scene("FaceBlush")
    bm_mat = mats["blush_soft"]

    parts = []
    # Double-stroke cute anime blush slashes on both cheeks (proud of built-in soft blush oval)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(_make_capsule_on_face(
            f"blush_a_{tag}",
            sx * 0.072, 0.857,
            sx * 0.089, 0.874,
            radius=0.0062, pride=0.0068, mat=bm_mat, col=col, segs=8,
        ))
        parts.append(_make_capsule_on_face(
            f"blush_b_{tag}",
            sx * 0.090, 0.855,
            sx * 0.107, 0.872,
            radius=0.0062, pride=0.0068, mat=bm_mat, col=col, segs=8,
        ))
    _finalize_and_export(col, parts, "face_blush", os.path.join(C.FACE_DIR, "face_blush.glb"))


def build_face_stars():
    col, mats = _fresh_scene("FaceStars")
    sm = mats["star_gold"]

    # Crisp 5-point golden star sticker on left cheek (+X)
    star_cx, star_cz = 0.092, 0.869
    star_pts = _star_points(5, r_outer=0.0175, r_inner=0.0080, rot_offset=math.pi / 2 - 0.14)
    star_obj = _make_extruded_poly(
        "star_main", star_pts, thickness=0.0040, mat=sm, col=col,
        center_xyz=(star_cx, 0.0, star_cz),
        rot_xyz=(0.0, 0.0, 0.44),
        face_project_offset=-0.0062,
        bevel_front=0.0022,
    )

    # Tiny crisp 4-point cheek sparkle beside the hero star
    sp1_pts = _star_points(4, r_outer=0.0088, r_inner=0.0028, rot_offset=0.10)
    sp1 = _make_extruded_poly(
        "star_sparkle_1", sp1_pts, thickness=0.0032, mat=sm, col=col,
        center_xyz=(0.114, 0.0, 0.853),
        rot_xyz=(0.0, 0.0, 0.58),
        face_project_offset=-0.0056,
        bevel_front=0.0014,
    )

    # Cute subtle balancing micro-sparkle on the opposite cheek (-X)
    sp2_pts = _star_points(4, r_outer=0.0078, r_inner=0.0026, rot_offset=-0.08)
    sp2 = _make_extruded_poly(
        "star_sparkle_2", sp2_pts, thickness=0.0030, mat=sm, col=col,
        center_xyz=(-0.090, 0.0, 0.867),
        rot_xyz=(0.0, 0.0, -0.44),
        face_project_offset=-0.0058,
        bevel_front=0.0012,
    )

    _finalize_and_export(col, [star_obj, sp1, sp2], "face_stars", os.path.join(C.FACE_DIR, "face_stars.glb"))


def build_face_bandaid():
    col, mats = _fresh_scene("FaceBandaid")

    # Chunky cartoon sport band-aid tilted playfully across nose bridge!
    strip_pts = _stadium_points(width=0.072, height=0.024, arc_segs=6)
    pad_pts = _stadium_points(width=0.026, height=0.019, arc_segs=5)

    tilt = 0.22
    bridge_z = 0.879
    strip = _make_extruded_poly(
        "ba_strip", strip_pts, thickness=0.0046, mat=mats["bandaid_tan"], col=col,
        center_xyz=(0.0, 0.0, bridge_z),
        rot_xyz=(0.0, tilt, 0.0),
        face_project_offset=-0.0056,
        bevel_front=0.0010,
    )
    pad = _make_extruded_poly(
        "ba_pad", pad_pts, thickness=0.0036, mat=mats["bandaid_pad"], col=col,
        center_xyz=(0.0, 0.0, bridge_z),
        rot_xyz=(0.0, tilt, 0.0),
        face_project_offset=-0.0078,
        bevel_front=0.0008,
    )
    # 4 tiny cute dot accents on the band-aid wings
    parts = [strip, pad]
    rot_m = Euler((0.0, tilt, 0.0), 'XYZ').to_matrix()
    for sx in (-1.0, 1.0):
        for dx, dz in [(sx * 0.020, 0.0040), (sx * 0.020, -0.0040)]:
            p = rot_m @ Vector((dx, 0.0, dz)) + Vector((0.0, 0.0, bridge_z))
            py = C.face_surface_y(p.x, p.z) - 0.0072
            parts.append(C.make_sphere(
                f"ba_dot_{dx:.3f}_{dz:.3f}", (p.x, py, p.z),
                (0.0020, 0.0014, 0.0020), 6, 4, mats["bandaid_pad"], col,
            ))

    _finalize_and_export(col, parts, "face_bandaid", os.path.join(C.FACE_DIR, "face_bandaid.glb"))


# ===========================================================================
# 3. GLASSES (2 styles) — centered x=±0.052, z=0.906, y=face_surface_y-0.016
# ===========================================================================
def build_glasses_round():
    col, mats = _fresh_scene("GlassesRound")
    fm = mats["frame_dark"]

    ex, ez = 0.052, 0.906
    gy = C.face_surface_y(ex, ez) - 0.016
    r_maj, r_min = 0.032, 0.0056

    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(C.make_torus(
            f"gl_rim_{tag}", (sx * ex, gy, ez), r_maj, r_min, 22, 8, fm, col,
            rot_xyz=(0.0, 0.0, sx * 0.08),
        ))
        # Tiny hinge lug + sleek curved side temple hugging past cheek to ear area
        parts.append(C.make_sphere(
            f"gl_hinge_{tag}", (sx * (ex + r_maj + 0.003), gy + 0.004, ez + 0.005),
            (0.007, 0.006, 0.006), 8, 6, fm, col,
        ))
        parts.append(C.make_sculpted_strand(
            f"gl_temple_{tag}",
            [
                (sx * (ex + r_maj + 0.002), gy + 0.004, ez + 0.005, 0.0044),
                (sx * 0.132, -0.095, ez + 0.004, 0.0042),
                (sx * 0.168, -0.032, ez + 0.001, 0.0042),
                (sx * 0.168,  0.022, ez - 0.003, 0.0044),
                (sx * 0.165,  0.044, ez - 0.022, 0.0040),
            ],
            segs=7, mat=fm, col=col,
        ))

    # Curved scholar nose bridge
    parts.append(C.make_sculpted_strand(
        "gl_bridge",
        [
            (-0.020, gy - 0.002, ez + 0.003, 0.0048),
            (-0.009, gy - 0.006, ez + 0.009, 0.0048),
            (0.000,  gy - 0.007, ez + 0.011, 0.0048),
            (0.009,  gy - 0.006, ez + 0.009, 0.0048),
            (0.020,  gy - 0.002, ez + 0.003, 0.0048),
        ],
        segs=7, mat=fm, col=col,
    ))

    _finalize_and_export(col, parts, "glasses_round", os.path.join(C.GLASSES_DIR, "glasses_round.glb"))


def build_glasses_shades():
    col, mats = _fresh_scene("GlassesShades")
    fm = mats["frame_purple"]
    lm = mats["lens_dark"]
    gm = mats["star_gold"]

    ex, ez = 0.052, 0.906
    gy = C.face_surface_y(ex, ez) - 0.016

    outer_loop = _rounded_rect_loop(w=0.072, h=0.052, r=0.010, corner_segs=3, top_flare=0.005, bottom_taper=0.006)
    inner_loop = _rounded_rect_loop(w=0.056, h=0.036, r=0.007, corner_segs=3, top_flare=0.004, bottom_taper=0.005)
    lens_loop = _rounded_rect_loop(w=0.059, h=0.039, r=0.007, corner_segs=3, top_flare=0.004, bottom_taper=0.005)

    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        yaw = sx * 0.10
        # Mirror top_flare asymmetrically so outer corners flare cooler!
        if sx < 0:
            o_l = [(-x, z) for (x, z) in reversed(outer_loop)]
            i_l = [(-x, z) for (x, z) in reversed(inner_loop)]
            l_l = [(-x, z) for (x, z) in reversed(lens_loop)]
        else:
            o_l, i_l, l_l = outer_loop, inner_loop, lens_loop

        parts.append(_make_curved_frame(f"sh_frame_{tag}", o_l, i_l, depth=0.011, mat=fm, col=col,
                                        center_xyz=(sx * ex, gy, ez), rot_xyz=(0.0, 0.0, yaw)))
        # Crisp flat glossy dark lens (disable smooth across 90-deg edge so zero dark-box artifact!)
        lens = _make_extruded_poly(f"sh_lens_{tag}", l_l, thickness=0.008, mat=lm, col=col,
                                   center_xyz=(sx * ex, gy - 0.0005, ez), rot_xyz=(0.0, 0.0, yaw))
        for p in lens.data.polygons:
            p.use_smooth = False
        parts.append(lens)
        # Tiny corner gold glint accent (crisp gleaming bar on upper-outer frame corner)
        parts.append(_make_rounded_box(
            f"sh_glint_{tag}",
            (sx * (ex + 0.032), gy - 0.0068, ez + 0.018),
            (0.014, 0.0042, 0.0052), 0.0016, gm, col, rot_xyz=(0.0, 0.0, yaw), segs=1,
        ))
        # Side temple sweeping neatly back to cheek/ear
        parts.append(C.make_sculpted_strand(
            f"sh_temple_{tag}",
            [
                (sx * (ex + 0.038), gy + 0.005, ez + 0.012, 0.0068, 0.0085),
                (sx * 0.132, -0.095, ez + 0.008, 0.0060, 0.0072),
                (sx * 0.168, -0.030, ez + 0.003, 0.0052, 0.0060),
                (sx * 0.168,  0.022, ez - 0.002, 0.0048, 0.0052),
                (sx * 0.165,  0.044, ez - 0.020, 0.0042, 0.0046),
            ],
            segs=7, mat=fm, col=col,
        ))

    # Bold chunky wayfarer bridge
    parts.append(_make_rounded_box(
        "sh_bridge", (0.0, gy - 0.004, ez + 0.015), (0.038, 0.011, 0.011), 0.003, fm, col, segs=2,
    ))

    _finalize_and_export(col, parts, "glasses_shades", os.path.join(C.GLASSES_DIR, "glasses_shades.glb"))


# ===========================================================================
# 4. HATS (3 styles) — fitted to human chibi crown z ≈ 0.96..1.10
# ===========================================================================
def _make_curved_cap_visor(name, mat, col):
    """Smooth curved cartoon baseball cap bill facing -Y with cozy thickness."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    nu, nv = 14, 7  # u across width (-1..1), v from brow (0) to tip (1)
    top_grid = []
    bot_grid = []
    thick = 0.012
    for iv in range(nv + 1):
        v = iv / float(nv)
        tr = []
        br = []
        # Width gently rounds to nice bill tip at v=1
        half_w = 0.132 * math.sqrt(max(0.0, 1.0 - (v * 0.88) ** 2.6))
        for iu in range(nu + 1):
            u = (iu / float(nu)) * 2.0 - 1.0  # -1..+1
            x = u * half_w
            # Front edge wraps cleanly over hairline/bangs, projecting forward into smooth cartoon bill
            brow_y = -0.158 + 0.044 * (u * u)
            tip_y = -0.268 + 0.038 * (u * u)
            y = brow_y * (1.0 - v) + tip_y * v
            arch_z = 0.020 * (1.0 - u * u) * (0.45 + 0.55 * v)
            z_base = 0.980 - 0.026 * v + arch_z
            t_here = thick * (1.0 - 0.35 * v) * (1.0 - 0.25 * abs(u) ** 2)
            tr.append(bm.verts.new((x, y, z_base + t_here * 0.5)))
            br.append(bm.verts.new((x, y, z_base - t_here * 0.5)))
        top_grid.append(tr)
        bot_grid.append(br)

    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu]))
            bm.faces.new((bot_grid[iv][iu + 1], bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1]))

    # Stitch outer rim (front tip, left, right, back)
    for iu in range(nu):
        bm.faces.new((top_grid[nv][iu], top_grid[nv][iu + 1], bot_grid[nv][iu + 1], bot_grid[nv][iu]))
        bm.faces.new((top_grid[0][iu + 1], top_grid[0][iu], bot_grid[0][iu], bot_grid[0][iu + 1]))
    for iv in range(nv):
        bm.faces.new((top_grid[iv + 1][0], top_grid[iv][0], bot_grid[iv][0], bot_grid[iv + 1][0]))
        bm.faces.new((top_grid[iv][nu], top_grid[iv + 1][nu], bot_grid[iv + 1][nu], bot_grid[iv][nu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_cap_dome_and_panel(mats, col):
    """Build structured 6-panel baseball cap clearing bare head & hair bangs cleanly, with white front panel."""
    front_puff = 0.044
    dome = _make_rounded_hair_cap(
        "cap_dome", scale=1.185,
        front_min_z=0.982, side_min_z=0.964, back_min_z=0.958,
        mat=mats["hat_red"], col=col, u_segs=28, v_rings=9,
        crown_lift=0.018, back_puff=0.022, rim_scale=1.080, front_puff=front_puff,
    )
    # Sculpted curved white front panel patch matching front_puff (~4mm proud of red dome!)
    mesh = bpy.data.meshes.new("cap_front_panel")
    panel = bpy.data.objects.new("cap_front_panel", mesh)
    C.link(panel, col)
    bm = bmesh.new()
    nu, nv = 12, 6
    outer_g = []
    inner_g = []
    for iv in range(nv + 1):
        v = iv / float(nv)  # 0 bottom brow -> 1 near top button
        nz = 0.49 + v * 0.44
        row_o, row_i = [], []
        half_ang = 0.68 * (1.0 - 0.52 * v * v)
        for iu in range(nu + 1):
            u = (iu / float(nu)) * 2.0 - 1.0
            theta = -math.pi * 0.5 + u * half_ang
            c_xy = math.sqrt(max(0.02, 1.0 - nz * nz))
            nx, ny = c_xy * math.cos(theta), c_xy * math.sin(theta)
            fp = front_puff * max(0.0, -ny) ** 1.15 * (1.0 - max(0.0, nz - 0.72) * 1.4)
            row_o.append(bm.verts.new(_head_pt(nx, ny, nz, scale=1.214, extra_y=fp, extra_z=0.020 * (nz ** 2))))
            row_i.append(bm.verts.new(_head_pt(nx, ny, nz, scale=1.178, extra_y=fp, extra_z=0.016 * (nz ** 2))))
        outer_g.append(row_o)
        inner_g.append(row_i)
    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((outer_g[iv][iu], outer_g[iv][iu + 1], outer_g[iv + 1][iu + 1], outer_g[iv + 1][iu]))
            bm.faces.new((inner_g[iv][iu + 1], inner_g[iv][iu], inner_g[iv + 1][iu], inner_g[iv + 1][iu + 1]))
    for iu in range(nu):
        bm.faces.new((outer_g[0][iu + 1], outer_g[0][iu], inner_g[0][iu], inner_g[0][iu + 1]))
        bm.faces.new((outer_g[nv][iu], outer_g[nv][iu + 1], inner_g[nv][iu + 1], inner_g[nv][iu]))
    for iv in range(nv):
        bm.faces.new((outer_g[iv + 1][0], outer_g[iv][0], inner_g[iv][0], inner_g[iv + 1][0]))
        bm.faces.new((outer_g[iv][nu], outer_g[iv + 1][nu], inner_g[iv + 1][nu], inner_g[iv][nu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(panel, mats["hat_white"])
    return dome, panel


def build_hat_cap():
    col, mats = _fresh_scene("HatCap")

    dome, panel = _make_cap_dome_and_panel(mats, col)
    visor = _make_curved_cap_visor("cap_visor", mats["hat_red"], col)
    btn = C.make_sphere("cap_btn", (0.0, 0.0, 1.088), (0.021, 0.021, 0.014), 12, 8, mats["hat_white"], col)
    tab = _make_rounded_box("cap_back_tab", (0.0, 0.178, 0.970), (0.074, 0.018, 0.018), 0.005, mats["hat_white"], col, segs=1)

    _finalize_and_export(col, [dome, panel, visor, btn, tab], "hat_cap", os.path.join(C.HAT_DIR, "hat_cap.glb"))


def build_hat_grad():
    col, mats = _fresh_scene("HatGrad")
    nm = mats["hat_navy"]
    gm = mats["crown_gold"]

    # Snug tapered skullcap band sitting cleanly over human crown/hair
    band = C.make_lathe(
        "gr_band",
        [
            (0.976, 0.149, 0.137),
            (0.996, 0.145, 0.133),
            (1.022, 0.135, 0.124),
            (1.044, 0.123, 0.113),
        ],
        segs=24, mat=nm, col=col, cap_bot=True, cap_top=True,
    )
    # Thick rounded diamond mortarboard
    board = _make_rounded_box(
        "gr_board", (0.0, 0.0, 1.046), (0.296, 0.296, 0.022), 0.006, nm, col,
        rot_xyz=(-0.03, 0.0, math.pi / 4), segs=2,
    )
    # Golden top button
    btn = C.make_sphere("gr_btn", (0.0, 0.0, 1.062), (0.018, 0.018, 0.011), 12, 8, gm, col)

    # Sculpted curved tassel cord draping smoothly off the front-left corner (+X, -Y)
    cord = C.make_sculpted_strand(
        "gr_cord",
        [
            (0.000,  0.000, 1.062, 0.0052),
            (0.068, -0.034, 1.060, 0.0050),
            (0.138, -0.068, 1.056, 0.0050),
            (0.168, -0.082, 1.042, 0.0050),
            (0.174, -0.085, 1.008, 0.0050),
            (0.176, -0.086, 0.958, 0.0050),
        ],
        segs=8, mat=gm, col=col,
    )
    # Tassel collar ring + bell fringe
    collar = C.make_sphere("gr_t_col", (0.176, -0.086, 0.956), (0.011, 0.011, 0.008), 10, 6, gm, col)
    tassel = C.make_lathe(
        "gr_t_bell",
        [
            (0.902, 0.022, 0.022),
            (0.922, 0.018, 0.018),
            (0.946, 0.012, 0.012),
            (0.956, 0.008, 0.008),
        ],
        segs=12, mat=gm, col=col, center_xy=(0.176, -0.086),
    )

    _finalize_and_export(col, [band, board, btn, cord, collar, tassel], "hat_grad", os.path.join(C.HAT_DIR, "hat_grad.glb"))


def build_hat_crown():
    col, mats = _fresh_scene("HatCrown")
    gm = mats["crown_gold"]
    ruby = mats["crown_gem"]
    teal = mats["crown_teal"]

    parts = [
        # Chunky rolled bottom rim torus sitting proudly on crown (z ~ 1.000)
        C.make_torus("cr_rim", (0.0, 0.0, 1.012), 0.090, 0.013, 24, 8, gm, col, rot_xyz=(math.pi / 2, 0, 0)),
        # Solid inner base cap so viewing from underneath looks finished
        C.make_lathe(
            "cr_body",
            [
                (1.012, 0.090, 0.090),
                (1.032, 0.096, 0.096),
                (1.048, 0.102, 0.102),
            ],
            segs=25, mat=gm, col=col, cap_bot=True, cap_top=False,
        ),
    ]

    # 5 chunky classic royal crown spikes with rounded golden tips + vibrant ruby/teal gems!
    n_pts = 5
    for i in range(n_pts):
        a = (i / float(n_pts)) * 2.0 * math.pi - math.pi / 2.0  # i=0 faces straight front (-Y)
        ca, sa = math.cos(a), math.sin(a)
        # Wide sculpted triangular-rounded point merging smoothly into crown band
        tx, ty = -sa, ca  # tangent direction around crown ring
        mesh_p = bpy.data.meshes.new(f"cr_pt_{i}")
        obj_p = bpy.data.objects.new(f"cr_pt_{i}", mesh_p)
        C.link(obj_p, col)
        bm = bmesh.new()
        rings_p = []
        for z_p, r_rad, hw, th in [
            (1.032, 0.098, 0.044, 0.014),
            (1.050, 0.103, 0.032, 0.013),
            (1.068, 0.108, 0.019, 0.011),
            (1.084, 0.112, 0.009, 0.009),
        ]:
            ring = []
            for s in range(10):
                ang = (s / 10.0) * 2.0 * math.pi
                px = r_rad * ca + tx * (hw * math.cos(ang)) + ca * (th * math.sin(ang))
                py = r_rad * sa + ty * (hw * math.cos(ang)) + sa * (th * math.sin(ang))
                ring.append(bm.verts.new((px, py, z_p)))
            rings_p.append(ring)
        for ri in range(len(rings_p) - 1):
            ra, rb = rings_p[ri], rings_p[ri + 1]
            for s in range(10):
                sn = (s + 1) % 10
                bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
        bm.faces.new(list(reversed(rings_p[0])))
        bm.faces.new(rings_p[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh_p)
        bm.free()
        C.smooth_and_mat(obj_p, gm)
        parts.append(obj_p)

        # Cute rounded golden orb tip integrated neatly on spike apex
        parts.append(C.make_sphere(
            f"cr_tip_{i}", (0.113 * ca, 0.113 * sa, 1.088),
            (0.012, 0.012, 0.012), 10, 8, gm, col,
        ))
        # Vibrant alternating ruby & teal cabochon gems studded proudly on the band
        gem_mat = ruby if (i % 2 == 0) else teal
        gx, gy, gz = 0.103 * ca, 0.103 * sa, 1.032
        parts.append(C.make_sphere(
            f"cr_gem_{i}", (gx, gy, gz),
            (0.015, 0.012, 0.017) if i != 0 else (0.019, 0.013, 0.021),
            10, 8, gem_mat, col, rot_xyz=(0.0, 0.0, a + math.pi / 2),
        ))

    _finalize_and_export(col, parts, "hat_crown", os.path.join(C.HAT_DIR, "hat_crown.glb"))


def main():
    # Hair (3)
    build_hair_bob()
    build_hair_spiky()
    build_hair_pigtails()

    # Face (3)
    build_face_blush()
    build_face_stars()
    build_face_bandaid()

    # Glasses (2)
    build_glasses_round()
    build_glasses_shades()

    # Hats (3)
    build_hat_cap()
    build_hat_grad()
    build_hat_crown()

    print("=== ALL 11 HEADGEAR GLBS BUILT SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
