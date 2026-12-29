"""
Blender 5.x builder for the 7 redesigned stylized cartoon outfits & shoes!
Follows Animal Crossing / Brawl Stars / Splatoon chibi appeal on SharedRig (22 bones, identical IBMs).

Exports ONLY these 7 GLBs (with_animations=False):
  1. public/avatars/clothes/shirt_school_white.glb
  2. public/avatars/clothes/shirt_hoodie.glb
  3. public/avatars/clothes/shirt_jacket.glb
  4. public/avatars/clothes/pants_school_navy.glb
  5. public/avatars/clothes/pants_shorts.glb
  6. public/avatars/shoes/shoes_sneakers.glb
  7. public/avatars/shoes/shoes_loafers.glb

CRITICAL runtime tint material names preserved:
  - M_ShirtWhite  (primary tintable shirt torso / sleeves)
  - M_PantsNavy   (primary tintable pants / shorts body)
  - M_PantsWaist  (waistband / tail-opening ring / varsity ribbed trim)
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


# ---------------------------------------------------------------------------
# Local Sculpting Helpers (clean outward normals, rounded forms, smooth cuffs)
# ---------------------------------------------------------------------------
def _make_open_collar_arc(name, z_bot, z_top, rx_in, ry_in, rx_out, ry_out,
                          gap_half_rad, segs, mat, col):
    """Horseshoe stand collar open at front (-Y, angle = -pi/2)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    start_a = -math.pi / 2.0 + gap_half_rad
    end_a = 1.5 * math.pi - gap_half_rad
    slices = []
    for i in range(segs + 1):
        t = i / float(segs)
        a = start_a + (end_a - start_a) * t
        ca, sa = math.cos(a), math.sin(a)
        # Taper height slightly down at front ends
        end_fade = min(1.0, min(t, 1.0 - t) / 0.14)
        zt = z_bot + (z_top - z_bot) * (0.55 + 0.45 * end_fade)
        v_ib = bm.verts.new((rx_in * ca, ry_in * sa, z_bot))
        v_ob = bm.verts.new((rx_out * ca, ry_out * sa, z_bot))
        v_ot = bm.verts.new((rx_out * ca, ry_out * sa, zt))
        v_it = bm.verts.new((rx_in * ca, ry_in * sa, zt))
        slices.append((v_ib, v_ob, v_ot, v_it))

    for i in range(segs):
        a0, a1, a2, a3 = slices[i]
        b0, b1, b2, b3 = slices[i + 1]
        bm.faces.new((a0, b0, b1, a1))  # bottom
        bm.faces.new((a1, b1, b2, a2))  # outer
        bm.faces.new((a2, b2, b3, a3))  # top
        bm.faces.new((a3, b3, b0, a0))  # inner

    bm.faces.new((slices[0][0], slices[0][1], slices[0][2], slices[0][3]))
    bm.faces.new((slices[-1][3], slices[-1][2], slices[-1][1], slices[-1][0]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_rounded_arch_hood(name, mat, col, rx=0.098, ry_back=0.106, z_base=0.735,
                            tube_r=0.036, arc_u=14, tube_v=10, offset_y=0.0):
    """Plump sculpted tube-arch hood draped behind the neck."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    rings = []
    # Curve runs from right front (-X, -Y*0.15) around back (+Y) to left front (+X, -Y*0.15)
    for iu in range(arc_u + 1):
        t = iu / float(arc_u)
        ang = math.pi * (0.08 + 0.84 * t)  # 0=right(+X), pi/2=back(+Y), pi=left(-X)
        # Keep slight forward wrap near collar edges
        px = rx * math.cos(ang)
        py = offset_y + ry_back * math.sin(ang) - 0.016
        # Cozy puffed lift in the back center
        lift = math.sin(t * math.pi)
        pz = z_base + 0.022 * lift
        # Slightly fuller tube in the center back
        ru = tube_r * (0.72 + 0.42 * lift)
        rv = tube_r * (0.68 + 0.36 * lift)

        # Local frame along curve
        rad = Vector((math.cos(ang), math.sin(ang), 0.18 * lift)).normalized()
        up = Vector((0.0, 0.25 * lift, 1.0)).normalized()
        # Ensure perpendicularity
        up = (up - rad * up.dot(rad)).normalized()

        ring = []
        for iv in range(tube_v):
            v = (iv / float(tube_v)) * 2.0 * math.pi
            pt = Vector((px, py, pz)) + rad * (ru * math.cos(v)) + up * (rv * math.sin(v))
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for iu in range(arc_u):
        ra, rb = rings[iu], rings[iu + 1]
        for iv in range(tube_v):
            ivn = (iv + 1) % tube_v
            bm.faces.new((ra[iv], rb[iv], rb[ivn], ra[ivn]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_curved_panel(name, x_half_bot, x_half_top, z_bot, z_top,
                       r_body_x, r_body_y, bulge, thick, seg_x, seg_z, mat, col):
    """Curved front (-Y) panel (kangaroo pocket, crest, etc.) hugging an elliptical torso."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    front_grid = []
    back_grid = []
    for iz in range(seg_z + 1):
        tz = iz / float(seg_z)
        z = z_bot + (z_top - z_bot) * tz
        xh = x_half_bot + (x_half_top - x_half_bot) * tz
        # Soft corner rounding along top/bottom
        row_f = []
        row_b = []
        for ix in range(seg_x + 1):
            tx = (ix / float(seg_x)) * 2.0 - 1.0
            x = tx * xh
            # Elliptical surface Y at front (-Y)
            ratio = min(0.95, abs(x) / max(r_body_x, 1e-4))
            y_surf = -r_body_y * math.sqrt(max(0.05, 1.0 - ratio * ratio))
            puff = bulge * (1.0 - 0.38 * tx * tx) * (0.65 + 0.35 * math.sin(tz * math.pi))
            row_f.append(bm.verts.new((x, y_surf - puff, z)))
            row_b.append(bm.verts.new((x, y_surf + thick, z)))
        front_grid.append(row_f)
        back_grid.append(row_b)

    for iz in range(seg_z):
        for ix in range(seg_x):
            bm.faces.new((front_grid[iz][ix], front_grid[iz][ix + 1],
                          front_grid[iz + 1][ix + 1], front_grid[iz + 1][ix]))
            bm.faces.new((back_grid[iz][ix + 1], back_grid[iz][ix],
                          back_grid[iz + 1][ix], back_grid[iz + 1][ix + 1]))
    # Rim faces
    for ix in range(seg_x):
        bm.faces.new((back_grid[0][ix], back_grid[0][ix + 1],
                      front_grid[0][ix + 1], front_grid[0][ix]))
        bm.faces.new((front_grid[-1][ix], front_grid[-1][ix + 1],
                      back_grid[-1][ix + 1], back_grid[-1][ix]))
    for iz in range(seg_z):
        bm.faces.new((front_grid[iz][0], front_grid[iz + 1][0],
                      back_grid[iz + 1][0], back_grid[iz][0]))
        bm.faces.new((back_grid[iz][-1], back_grid[iz + 1][-1],
                      front_grid[iz + 1][-1], front_grid[iz][-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_star_patch(name, center, r_outer, r_inner, thick, mat, col, rot_xyz=(0, 0, 0)):
    """Chunky 5-pointed cartoon star patch lying flat on the front (-Y) chest."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)

    front_ring = []
    back_ring = []
    n_pts = 10
    for i in range(n_pts):
        a = math.pi / 2.0 + (i / float(n_pts)) * 2.0 * math.pi
        r = r_outer if (i % 2 == 0) else r_inner
        px = r * math.cos(a)
        pz = r * math.sin(a)
        front_ring.append(bm.verts.new(rot_m @ Vector((px, -thick * 0.5, pz)) + ctr))
        back_ring.append(bm.verts.new(rot_m @ Vector((px, thick * 0.5, pz)) + ctr))

    c_front = bm.verts.new(rot_m @ Vector((0.0, -thick * 0.72, 0.0)) + ctr)
    c_back = bm.verts.new(rot_m @ Vector((0.0, thick * 0.5, 0.0)) + ctr)
    for i in range(n_pts):
        inext = (i + 1) % n_pts
        bm.faces.new((c_front, front_ring[i], front_ring[inext]))
        bm.faces.new((c_back, back_ring[inext], back_ring[i]))
        bm.faces.new((front_ring[i], back_ring[i], back_ring[inext], front_ring[inext]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_beveled_ring(name, p0, p1, r_outer, r_mid, segs, mat, col):
    """Oriented plump cuff ring along axis p0 -> p1."""
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    rot_m = diff.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    profile = [
        (-length * 0.5, r_mid),
        (-length * 0.25, r_outer),
        (length * 0.25, r_outer),
        (length * 0.5, r_mid),
    ]
    rings = []
    for z, r in profile:
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            p = rot_m @ Vector((r * math.cos(a), r * math.sin(a), z)) + mid
            ring.append(bm.verts.new(p))
        rings.append(ring)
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


def _make_pelvis_with_tail_hole(name, rings_zr, segs, mat, col, hole_radius=0.042):
    """Build pelvis shell with a REAL clean circular cutout centered at C.TAIL_OPENING_CTR."""
    tx, ty, tz = C.TAIL_OPENING_CTR
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    rings = []
    for z, rx, ry in rings_zr:
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        rings.append(ring)

    side_faces = []
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            # Carve real rear (+Y) tail opening around C.TAIL_OPENING_CTR
            if fc.y > 0.040 and math.hypot(fc.x - tx, fc.z - tz) < hole_radius:
                bm.faces.remove(f)
            else:
                side_faces.append(f)

    bot_f = bm.faces.new(list(reversed(rings[0])))
    top_f = bm.faces.new(rings[-1])

    bm.normal_update()
    # Explicitly verify outward winding on open shell (avoid recalc flipping inward)
    for f in side_faces:
        fc = f.calc_center_median()
        radial = Vector((fc.x, fc.y, 0.0))
        if f.normal.dot(radial) < 0.0:
            f.normal_flip()
    if bot_f.normal.z > 0.0:
        bot_f.normal_flip()
    if top_f.normal.z < 0.0:
        top_f.normal_flip()

    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_chest_weight_fn(blend_low=0.555, blend_high=0.630):
    def _w(p):
        if p.z >= 0.718:
            return {"Neck": 0.35, "Chest": 0.65}
        c = C.smoothstep(blend_low, blend_high, p.z)
        return {"Chest": c, "Spine": 1.0 - c}
    return _w


def _make_sleeve_weight_fn(side):
    def _w(p):
        ax = abs(p.x)
        # Smooth organic shoulder blend into torso (no tear, no detached ball!)
        if ax <= 0.128:
            u = C.smoothstep(0.088, 0.128, ax)
            return {f"UpperArm.{side}": 0.25 + 0.75 * u, "Chest": 0.75 * (1.0 - u)}
        return {f"UpperArm.{side}": 1.0}
    return _w


# ---------------------------------------------------------------------------
# 1. SHIRT: School White (Tailored Collar + Coral Tie + Crest)
# ---------------------------------------------------------------------------
def build_shirt_school_white(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    # Tailored pear-shaped shirt body, bottom hem cleanly proud (+0.008m+) of waistband!
    body = C.make_lathe(
        "sw_body",
        [
            (0.478, 0.137, 0.113),
            (0.506, 0.138, 0.113),
            (0.556, 0.136, 0.111),
            (0.618, 0.131, 0.106),
            (0.674, 0.120, 0.097),
            (0.708, 0.092, 0.077),
            (0.728, 0.068, 0.059),
        ],
        segs=20, mat=mats["shirt_white"], col=col,
    )
    C.bind_multi(body, arm, _make_chest_weight_fn())
    parts.append(body)

    # Crisp subtle hem edge lip (clears tucked pants buckle cleanly!)
    hem = C.make_lathe(
        "sw_hem",
        [(0.476, 0.138, 0.114), (0.490, 0.140, 0.115)],
        segs=20, mat=mats["shirt_trim"], col=col, cap_bot=False, cap_top=False,
    )
    C.bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Smooth tapered short sleeves (NO bulky detached spheres!) + neat cuff rings
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = C.make_sculpted_strand(
            f"sw_sl_{side}",
            [
                (sx * 0.090, 0.0, 0.684, 0.050, 0.047),
                (sx * 0.122, 0.0, 0.676, 0.049, 0.046),
                (sx * 0.156, 0.0, 0.630, 0.046, 0.044),
                (sx * 0.178, 0.0, 0.598, 0.044, 0.043),
            ],
            segs=12, mat=mats["shirt_white"], col=col,
        )
        C.bind_multi(sl, arm, _make_sleeve_weight_fn(side))
        parts.append(sl)

        cuff = _make_beveled_ring(
            f"sw_cuff_{side}",
            (sx * 0.169, 0.0, 0.611), (sx * 0.180, 0.0, 0.595),
            0.0475, 0.0445, segs=12, mat=mats["shirt_trim"], col=col,
        )
        C.bind_rigid(cuff, arm, f"UpperArm.{side}")
        parts.append(cuff)

    # Layered crisp fold-over V-collar
    collar_stand = _make_open_collar_arc(
        "sw_collar_stand",
        z_bot=0.714, z_top=0.746,
        rx_in=0.056, ry_in=0.050, rx_out=0.078, ry_out=0.070,
        gap_half_rad=0.40, segs=14, mat=mats["shirt_trim"], col=col,
    )
    C.bind_rigid(collar_stand, arm, "Chest")
    parts.append(collar_stand)

    # Left & right crisp folded lapel flaps forming a neat V in front
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        flap = C.make_box(
            f"sw_lapel_{side}",
            (sx * 0.036, -0.072, 0.708),
            (0.050, 0.016, 0.038),
            mats["shirt_trim"], col,
            rot_xyz=(0.42, sx * 0.52, -sx * 0.28),
        )
        C.bind_rigid(flap, arm, "Chest")
        parts.append(flap)

    # Front center button placket (subtle trim)
    placket = _make_curved_panel(
        "sw_placket",
        x_half_bot=0.011, x_half_top=0.011,
        z_bot=0.486, z_top=0.692,
        r_body_x=0.130, r_body_y=0.106, bulge=0.004, thick=0.004,
        seg_x=2, seg_z=4, mat=mats["shirt_trim"], col=col,
    )
    C.bind_multi(placket, arm, _make_chest_weight_fn())
    parts.append(placket)

    # Cute coral tie/ribbon (plump knot + sculpted tapered diamond blade!)
    tie_knot = C.make_sphere(
        "sw_tie_knot", (0.0, -0.088, 0.694), (0.018, 0.015, 0.016),
        10, 8, mats["tie_coral"], col,
    )
    tie_blade = C.make_sculpted_strand(
        "sw_tie_blade",
        [
            (0.0, -0.095, 0.684, 0.012, 0.007),
            (0.0, -0.106, 0.642, 0.019, 0.0075),
            (0.0, -0.112, 0.588, 0.023, 0.0075),
            (0.0, -0.114, 0.562, 0.004, 0.004),
        ],
        segs=8, mat=mats["tie_coral"], col=col,
    )
    C.bind_rigid(tie_knot, arm, "Chest")
    C.bind_multi(tie_blade, arm, _make_chest_weight_fn())
    parts.extend([tie_knot, tie_blade])

    # Navy/gold pocket crest on left chest (+X, front -Y)
    pocket = _make_curved_panel(
        "sw_pocket",
        x_half_bot=0.018, x_half_top=0.020,
        z_bot=0.610, z_top=0.652,
        r_body_x=0.128, r_body_y=0.103, bulge=0.005, thick=0.004,
        seg_x=3, seg_z=2, mat=mats["shirt_trim"], col=col,
    )
    # Offset pocket to left chest (+X)
    for v in pocket.data.vertices:
        v.co.x += 0.056
        # Re-hug ellipse radius for shifted X
        ratio = min(0.92, abs(v.co.x) / 0.128)
        y_surf = -0.103 * math.sqrt(max(0.05, 1.0 - ratio * ratio))
        v.co.y = y_surf - 0.0045
    pocket.data.update()

    crest_base = C.make_sphere(
        "sw_crest_navy", (0.056, -0.097, 0.632), (0.016, 0.007, 0.019),
        10, 6, mats["badge_navy"], col, rot_xyz=(0.0, 0.0, 0.42),
    )
    crest_gold = C.make_sphere(
        "sw_crest_gold", (0.058, -0.102, 0.633), (0.0085, 0.005, 0.010),
        8, 6, mats["badge_gold"], col, rot_xyz=(0.0, 0.0, 0.42),
    )
    for p in (pocket, crest_base, crest_gold):
        C.bind_rigid(p, arm, "Chest")
        parts.append(p)

    C.join_objs(parts, "clothes_shirt_school_white", col)
    return arm


# ---------------------------------------------------------------------------
# 2. SHIRT: Cozy Cartoon Hoodie (Plush Hood + Pouch + Ribbed Hem + Drawstrings)
# ---------------------------------------------------------------------------
def build_shirt_hoodie(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    # Chunky ribbed bottom hem proudly at r=(0.136, 0.112) starting z=0.478
    hem = C.make_lathe(
        "hd_hem",
        [
            (0.478, 0.136, 0.112),
            (0.489, 0.140, 0.115),
            (0.502, 0.137, 0.113),
            (0.514, 0.141, 0.116),
        ],
        segs=20, mat=mats["shirt_white"], col=col,
    )
    C.bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Cozy bloused torso body above hem
    body = C.make_lathe(
        "hd_body",
        [
            (0.508, 0.143, 0.117),
            (0.560, 0.145, 0.119),
            (0.624, 0.141, 0.115),
            (0.680, 0.128, 0.104),
            (0.716, 0.095, 0.080),
            (0.735, 0.072, 0.064),
        ],
        segs=20, mat=mats["shirt_white"], col=col,
    )
    C.bind_multi(body, arm, _make_chest_weight_fn())
    parts.append(body)

    # Smooth cozy tapered sleeves + rounded cuffs (NO detached shoulder spheres!)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = C.make_sculpted_strand(
            f"hd_sl_{side}",
            [
                (sx * 0.094, 0.0, 0.682, 0.056, 0.052),
                (sx * 0.128, 0.0, 0.670, 0.054, 0.051),
                (sx * 0.168, 0.0, 0.618, 0.050, 0.049),
                (sx * 0.193, 0.0, 0.578, 0.047, 0.046),
            ],
            segs=12, mat=mats["shirt_white"], col=col,
        )
        C.bind_multi(sl, arm, _make_sleeve_weight_fn(side))
        parts.append(sl)

        cuff = _make_beveled_ring(
            f"hd_cuff_{side}",
            (sx * 0.183, 0.0, 0.594), (sx * 0.196, 0.0, 0.574),
            0.050, 0.046, segs=12, mat=mats["shirt_trim"], col=col,
        )
        C.bind_rigid(cuff, arm, f"UpperArm.{side}")
        parts.append(cuff)

    # Sculpted plush hood behind neck (z=0.735) + inner cream hood lining
    hood_outer = _make_rounded_arch_hood(
        "hd_hood_out", mats["shirt_white"], col,
        rx=0.094, ry_back=0.100, z_base=0.735, tube_r=0.042, arc_u=14, tube_v=10, offset_y=0.008,
    )
    hood_lining = _make_rounded_arch_hood(
        "hd_hood_in", mats["hoodie_string"], col,
        rx=0.082, ry_back=0.076, z_base=0.736, tube_r=0.025, arc_u=12, tube_v=8, offset_y=-0.004,
    )
    C.bind_rigid(hood_outer, arm, "Chest")
    C.bind_rigid(hood_lining, arm, "Chest")
    parts.extend([hood_outer, hood_lining])

    # Soft front hood collar wrap joining hood ends cleanly across chest neckline
    neck_wrap = C.make_lathe(
        "hd_neck_wrap",
        [(0.706, 0.084, 0.074), (0.738, 0.080, 0.070)],
        segs=16, mat=mats["shirt_white"], col=col, cap_bot=False, cap_top=False,
    )
    C.bind_rigid(neck_wrap, arm, "Chest")
    parts.append(neck_wrap)

    # Rounded kangaroo pouch pocket hugging belly curve
    pocket = _make_curved_panel(
        "hd_pocket",
        x_half_bot=0.074, x_half_top=0.056,
        z_bot=0.516, z_top=0.592,
        r_body_x=0.144, r_body_y=0.118, bulge=0.011, thick=0.005,
        seg_x=6, seg_z=4, mat=mats["shirt_trim"], col=col,
    )
    C.bind_multi(pocket, arm, _make_chest_weight_fn())
    parts.append(pocket)

    # Knotted cream drawstrings with slight playful asymmetry
    for side, sx, end_z in [("L", 1.0, 0.612), ("R", -1.0, 0.626)]:
        cord = C.make_sculpted_strand(
            f"hd_ds_{side}",
            [
                (sx * 0.030, -0.086, 0.708, 0.0055),
                (sx * 0.034, -0.108, 0.674, 0.0055),
                (sx * 0.038, -0.120, end_z, 0.0050),
            ],
            segs=6, mat=mats["hoodie_string"], col=col,
        )
        knot = C.make_sphere(
            f"hd_knot_{side}", (sx * 0.038, -0.121, end_z - 0.005),
            (0.0085, 0.0085, 0.009), 8, 6, mats["hoodie_string"], col,
        )
        C.bind_rigid(cord, arm, "Chest")
        C.bind_rigid(knot, arm, "Chest")
        parts.extend([cord, knot])

    C.join_objs(parts, "clothes_shirt_hoodie", col)
    return arm


# ---------------------------------------------------------------------------
# 3. SHIRT: Varsity / Letterman School Jacket (NEW!)
# ---------------------------------------------------------------------------
def build_shirt_jacket(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    # Dark navy ribbed bottom hem (M_PantsWaist), proudly at r=(0.136, 0.112) starting z=0.478
    hem = C.make_lathe(
        "jk_hem",
        [
            (0.478, 0.137, 0.113),
            (0.490, 0.141, 0.116),
            (0.502, 0.139, 0.114),
            (0.514, 0.142, 0.116),
        ],
        segs=20, mat=mats["pants_waist"], col=col,
    )
    C.bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Boxy-cozy rounded varsity torso (M_ShirtWhite primary tintable!)
    body = C.make_lathe(
        "jk_body",
        [
            (0.508, 0.143, 0.117),
            (0.562, 0.145, 0.119),
            (0.624, 0.141, 0.115),
            (0.682, 0.127, 0.103),
            (0.718, 0.094, 0.079),
            (0.734, 0.068, 0.059),
        ],
        segs=20, mat=mats["shirt_white"], col=col,
    )
    C.bind_multi(body, arm, _make_chest_weight_fn())
    parts.append(body)

    # Cream contrast sleeves (M_SleeveCream) + dark navy ribbed cuffs (M_PantsWaist)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = C.make_sculpted_strand(
            f"jk_sl_{side}",
            [
                (sx * 0.092, 0.0, 0.684, 0.055, 0.051),
                (sx * 0.126, 0.0, 0.672, 0.053, 0.050),
                (sx * 0.166, 0.0, 0.620, 0.049, 0.048),
                (sx * 0.193, 0.0, 0.578, 0.046, 0.045),
            ],
            segs=12, mat=mats["sleeve_cream"], col=col,
        )
        C.bind_multi(sl, arm, _make_sleeve_weight_fn(side))
        parts.append(sl)

        cuff = _make_beveled_ring(
            f"jk_cuff_{side}",
            (sx * 0.181, 0.0, 0.595), (sx * 0.196, 0.0, 0.573),
            0.050, 0.0455, segs=12, mat=mats["pants_waist"], col=col,
        )
        stripe = _make_beveled_ring(
            f"jk_cuff_st_{side}",
            (sx * 0.187, 0.0, 0.586), (sx * 0.191, 0.0, 0.580),
            0.0515, 0.0495, segs=12, mat=mats["sleeve_cream"], col=col,
        )
        C.bind_rigid(cuff, arm, f"UpperArm.{side}")
        C.bind_rigid(stripe, arm, f"UpperArm.{side}")
        parts.extend([cuff, stripe])

    # Dark navy ribbed baseball collar (M_PantsWaist)
    collar = _make_open_collar_arc(
        "jk_collar",
        z_bot=0.714, z_top=0.744,
        rx_in=0.056, ry_in=0.050, rx_out=0.080, ry_out=0.072,
        gap_half_rad=0.32, segs=16, mat=mats["pants_waist"], col=col,
    )
    C.bind_rigid(collar, arm, "Chest")
    parts.append(collar)

    # Center placket seam (subtle navy line) + 4 neat cream/gold button snaps down front
    seam = _make_curved_panel(
        "jk_seam",
        x_half_bot=0.008, x_half_top=0.008,
        z_bot=0.484, z_top=0.714,
        r_body_x=0.142, r_body_y=0.116, bulge=0.005, thick=0.004,
        seg_x=2, seg_z=5, mat=mats["pants_waist"], col=col,
    )
    C.bind_multi(seam, arm, _make_chest_weight_fn())
    parts.append(seam)

    for idx, (bz, by) in enumerate([
        (0.680, -0.107),
        (0.630, -0.120),
        (0.578, -0.125),
        (0.526, -0.124),
    ]):
        snap = C.make_sphere(
            f"jk_snap_{idx}", (0.0, by, bz), (0.0085, 0.006, 0.0085),
            8, 6, mats["sleeve_cream"], col,
        )
        C.bind_multi(snap, arm, _make_chest_weight_fn())
        parts.append(snap)

    # Slanted cream welt pockets on lower sides for varsity detail
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        welt = C.make_box(
            f"jk_welt_{side}",
            (sx * 0.068, -0.106, 0.548),
            (0.044, 0.012, 0.012),
            mats["sleeve_cream"], col,
            rot_xyz=(0.0, sx * 0.42, sx * 0.52),
        )
        C.bind_multi(welt, arm, _make_chest_weight_fn())
        parts.append(welt)

    # Golden star chest patch (M_BadgeGold) on left chest (+X, front -Y)
    star = _make_star_patch(
        "jk_star", (0.060, -0.110, 0.638),
        r_outer=0.025, r_inner=0.011, thick=0.009,
        mat=mats["badge_gold"], col=col,
        rot_xyz=(0.0, 0.0, 0.42),
    )
    C.bind_rigid(star, arm, "Chest")
    parts.append(star)

    C.join_objs(parts, "clothes_shirt_jacket", col)
    return arm


# ---------------------------------------------------------------------------
# 4. PANTS: Navy School Trousers (Real Rear Tail Opening + Gold Buckle + Cuffs)
# ---------------------------------------------------------------------------
def build_pants_school_navy(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    # Pelvis shell with REAL circular rear tail opening centered at C.TAIL_OPENING_CTR
    p_obj = _make_pelvis_with_tail_hole(
        "pn_pelvis",
        rings_zr=[
            (0.388, 0.118, 0.095),
            (0.408, 0.123, 0.099),
            (0.428, 0.126, 0.102),
            (0.448, 0.127, 0.103),
            (0.468, 0.126, 0.102),
            (0.488, 0.123, 0.099),
            (0.506, 0.120, 0.096),
        ],
        segs=28, mat=mats["pants_navy"], col=col, hole_radius=0.042,
    )
    C.bind_rigid(p_obj, arm, "Hips")
    parts.append(p_obj)

    # Reinforced dark waistband ring (shirt hems sit >= +0.007m proud of this!)
    waist = C.make_lathe(
        "pn_waist",
        [(0.478, 0.128, 0.103), (0.494, 0.129, 0.104), (0.510, 0.126, 0.101)],
        segs=24, mat=mats["pants_waist"], col=col, cap_bot=False, cap_top=True,
    )
    C.bind_rigid(waist, arm, "Hips")
    parts.append(waist)

    # Chunky gold belt buckle (rounded frame + inner bar, sits neatly flush on waistband!)
    bk_l = C.make_box("pn_bk_l", (-0.017, -0.1025, 0.494), (0.007, 0.006, 0.026), mats["belt_gold"], col)
    bk_r = C.make_box("pn_bk_r", ( 0.017, -0.1025, 0.494), (0.007, 0.006, 0.026), mats["belt_gold"], col)
    bk_t = C.make_box("pn_bk_t", ( 0.000, -0.1025, 0.504), (0.040, 0.006, 0.007), mats["belt_gold"], col)
    bk_b = C.make_box("pn_bk_b", ( 0.000, -0.1025, 0.484), (0.040, 0.006, 0.007), mats["belt_gold"], col)
    bk_pin = C.make_box("pn_bk_pin", (0.000, -0.104, 0.494), (0.005, 0.005, 0.018), mats["belt_gold"], col)
    for b in (bk_l, bk_r, bk_t, bk_b, bk_pin):
        C.bind_rigid(b, arm, "Hips")
        parts.append(b)

    # Reinforced tail-opening torus trim ring at exact C.TAIL_OPENING_CTR
    tail_trim = C.make_torus(
        "pn_tail_trim", C.TAIL_OPENING_CTR,
        r_maj=0.040, r_min=0.0085, u_seg=18, v_seg=8,
        mat=mats["pants_waist"], col=col,
    )
    C.bind_rigid(tail_trim, arm, "Hips")
    parts.append(tail_trim)

    # Tapered legs with smooth knee blend & turned-up cuffed ankle hems
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        leg_th = C.make_sculpted_strand(
            f"pn_th_{side}",
            [
                (sx * 0.064, 0.0, 0.432, 0.066),
                (sx * 0.064, 0.0, 0.330, 0.061),
                (sx * 0.064, 0.0, 0.232, 0.056),
            ],
            segs=14, mat=mats["pants_navy"], col=col,
        )
        knee = C.make_sphere(
            f"pn_kn_{side}", (sx * 0.064, 0.0, 0.234), (0.0555, 0.0555, 0.032),
            12, 8, mats["pants_navy"], col,
        )
        C.bind_rigid(leg_th, arm, f"Thigh.{side}")
        C.bind_rigid(knee, arm, f"Shin.{side}")

        leg_sh = C.make_sculpted_strand(
            f"pn_sh_{side}",
            [
                (sx * 0.064, 0.0, 0.238, 0.0555),
                (sx * 0.064, 0.0, 0.140, 0.052),
                (sx * 0.064, 0.0, 0.062, 0.048),
            ],
            segs=14, mat=mats["pants_navy"], col=col,
        )
        cuff = _make_beveled_ring(
            f"pn_cuff_{side}",
            (sx * 0.064, 0.0, 0.058), (sx * 0.064, 0.0, 0.088),
            0.054, 0.049, segs=14, mat=mats["pants_navy"], col=col,
        )
        cuff_lip = _make_beveled_ring(
            f"pn_cuff_lip_{side}",
            (sx * 0.064, 0.0, 0.084), (sx * 0.064, 0.0, 0.092),
            0.0545, 0.050, segs=14, mat=mats["pants_waist"], col=col,
        )
        for p in (leg_sh, cuff, cuff_lip):
            C.bind_rigid(p, arm, f"Shin.{side}")
        parts.extend([leg_th, knee, leg_sh, cuff, cuff_lip])

    C.join_objs(parts, "clothes_pants_school_navy", col)
    return arm


# ---------------------------------------------------------------------------
# 5. PANTS: Sporty Cartoon Shorts (Cream Side Stripes + Cuffs + Tail Opening)
# ---------------------------------------------------------------------------
def build_pants_shorts(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    p_obj = _make_pelvis_with_tail_hole(
        "sh_pelvis",
        rings_zr=[
            (0.388, 0.118, 0.095),
            (0.408, 0.123, 0.099),
            (0.428, 0.126, 0.102),
            (0.448, 0.127, 0.103),
            (0.468, 0.126, 0.102),
            (0.488, 0.123, 0.099),
            (0.506, 0.120, 0.096),
        ],
        segs=28, mat=mats["pants_navy"], col=col, hole_radius=0.042,
    )
    C.bind_rigid(p_obj, arm, "Hips")
    parts.append(p_obj)

    waist = C.make_lathe(
        "sh_waist",
        [(0.478, 0.128, 0.103), (0.494, 0.129, 0.104), (0.510, 0.126, 0.101)],
        segs=24, mat=mats["pants_waist"], col=col, cap_bot=False, cap_top=True,
    )
    C.bind_rigid(waist, arm, "Hips")
    parts.append(waist)

    # Reinforced tail-opening torus trim ring
    tail_trim = C.make_torus(
        "sh_tail_trim", C.TAIL_OPENING_CTR,
        r_maj=0.040, r_min=0.0085, u_seg=18, v_seg=8,
        mat=mats["pants_waist"], col=col,
    )
    C.bind_rigid(tail_trim, arm, "Hips")
    parts.append(tail_trim)

    # Cute tiny athletic waist tie dots/strings at front
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        st = C.make_sculpted_strand(
            f"sh_tie_{side}",
            [(sx * 0.010, -0.105, 0.494, 0.0045), (sx * 0.018, -0.107, 0.462, 0.004)],
            segs=6, mat=mats["shoe_white"], col=col,
        )
        C.bind_rigid(st, arm, "Hips")
        parts.append(st)

    # Sporty shorts legs down to z=0.228 with rounded cuffs & cream side stripes
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        leg = C.make_sculpted_strand(
            f"sh_leg_{side}",
            [
                (sx * 0.064, 0.0, 0.428, 0.067),
                (sx * 0.064, 0.0, 0.330, 0.064),
                (sx * 0.064, 0.0, 0.242, 0.063),
            ],
            segs=14, mat=mats["pants_navy"], col=col,
        )
        cuff = _make_beveled_ring(
            f"sh_cuff_{side}",
            (sx * 0.064, 0.0, 0.228), (sx * 0.064, 0.0, 0.252),
            0.067, 0.063, segs=14, mat=mats["pants_navy"], col=col,
        )
        cuff_trim = _make_beveled_ring(
            f"sh_cuff_tr_{side}",
            (sx * 0.064, 0.0, 0.228), (sx * 0.064, 0.0, 0.236),
            0.0675, 0.064, segs=14, mat=mats["shoe_white"], col=col,
        )
        # Crisp cream side stripe along outer hip (bound to Hips) & outer leg (bound to Thigh)
        hip_stripe = C.make_box(
            f"sh_st_hip_{side}", (sx * 0.125, 0.0, 0.452),
            (0.010, 0.022, 0.088), mats["shoe_white"], col,
        )
        leg_stripe = C.make_box(
            f"sh_st_leg_{side}", (sx * 0.128, 0.0, 0.332),
            (0.010, 0.020, 0.194), mats["shoe_white"], col,
        )
        C.bind_rigid(hip_stripe, arm, "Hips")
        for p in (leg, cuff, cuff_trim, leg_stripe):
            C.bind_rigid(p, arm, f"Thigh.{side}")
        parts.extend([leg, cuff, cuff_trim, hip_stripe, leg_stripe])

    C.join_objs(parts, "clothes_pants_shorts", col)
    return arm


# ---------------------------------------------------------------------------
# 6. SHOES: Chunky High-Top Sneakers (Flush at Z = 0.000)
# ---------------------------------------------------------------------------
def build_shoes_sneakers(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * 0.064
        # Thick chunky cream midsole flattened flush at Z = 0.000
        sole = C.make_sphere(
            f"sn_sole_{side}", (cx, -0.028, 0.014), (0.056, 0.088, 0.022),
            16, 8, mats["shoe_sole"], col, flatten_bottom_z=0.0,
        )
        # Rounded white rubber toe cap
        toecap = C.make_sphere(
            f"sn_toe_{side}", (cx, -0.072, 0.032), (0.049, 0.043, 0.027),
            14, 8, mats["shoe_white"], col, flatten_bottom_z=0.018,
        )
        # Chunky sky-blue upper body
        upper = C.make_sphere(
            f"sn_up_{side}", (cx, -0.018, 0.046), (0.051, 0.070, 0.036),
            14, 8, mats["shoe_sky"], col, flatten_bottom_z=0.018,
        )
        # High-top ankle collar (sky-blue) + crisp white top rim
        collar = C.make_lathe(
            f"sn_col_{side}",
            [(0.048, 0.049, 0.050), (0.092, 0.047, 0.048)],
            segs=14, mat=mats["shoe_sky"], col=col, center_xy=(cx, 0.004),
        )
        collar_lip = _make_beveled_ring(
            f"sn_lip_{side}", (cx, 0.004, 0.088), (cx, 0.004, 0.102),
            0.051, 0.046, segs=14, mat=mats["shoe_white"], col=col,
        )
        # Sculpted white tongue rising smoothly behind laces
        tongue = C.make_sphere(
            f"sn_tg_{side}", (cx, -0.038, 0.074), (0.025, 0.015, 0.024),
            10, 6, mats["shoe_white"], col, rot_xyz=(-0.18, 0.0, 0.0),
        )
        # 3 crisp horizontal white lace bars tucked neatly across vamp
        laces = []
        for idx, (ly, lz) in enumerate([(-0.072, 0.056), (-0.062, 0.068), (-0.052, 0.080)]):
            laces.append(C.make_box(
                f"sn_lace_{side}_{idx}", (cx, ly, lz), (0.036, 0.009, 0.0065),
                mats["shoe_white"], col, rot_xyz=(0.30, 0.0, 0.0),
            ))
        # Cute side athletic accent stripe on outer side
        stripe = C.make_box(
            f"sn_st_{side}", (cx + sx * 0.050, -0.016, 0.046),
            (0.008, 0.056, 0.013), mats["shoe_white"], col, rot_xyz=(-0.18, 0.0, 0.0),
        )
        for p in [sole, toecap, upper, collar, collar_lip, tongue, stripe] + laces:
            C.bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)

    C.join_objs(parts, "shoes_sneakers", col)
    return arm


# ---------------------------------------------------------------------------
# 7. SHOES: Cute Glossy School Loafers + Ribbed Crew Socks (Flush at Z = 0.000)
# ---------------------------------------------------------------------------
def build_shoes_loafers(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * 0.064
        # Chunky flattened glossy loafer sole + slight heel step at Z = 0.000
        sole = C.make_sphere(
            f"lf_sole_{side}", (cx, -0.028, 0.012), (0.053, 0.080, 0.018),
            14, 8, mats["shoe_leather"], col, flatten_bottom_z=0.0,
        )
        heel = C.make_box(
            f"lf_heel_{side}", (cx, 0.020, 0.008), (0.068, 0.044, 0.016),
            mats["shoe_leather"], col,
        )
        # Ensure heel bottom is exact 0.000
        for v in heel.data.vertices:
            if v.co.z < 0.0:
                v.co.z = 0.0
        heel.data.update()

        # Rounded glossy leather upper
        upper = C.make_sphere(
            f"lf_up_{side}", (cx, -0.028, 0.036), (0.050, 0.075, 0.032),
            16, 8, mats["shoe_leather"], col, flatten_bottom_z=0.012,
        )
        # Cute top penny-loafer strap + raised rim detail
        strap = C.make_box(
            f"lf_strap_{side}", (cx, -0.036, 0.061), (0.076, 0.024, 0.012),
            mats["shoe_leather"], col, rot_xyz=(0.18, 0.0, 0.0),
        )
        # Chunky ribbed white crew sock bound to Shin.L/R
        sock = C.make_lathe(
            f"lf_sock_{side}",
            [(0.044, 0.045, 0.045), (0.084, 0.044, 0.044), (0.118, 0.046, 0.046)],
            segs=14, mat=mats["shoe_white"], col=col, center_xy=(cx, 0.0),
        )
        rib1 = _make_beveled_ring(
            f"lf_rib1_{side}", (cx, 0.0, 0.092), (cx, 0.0, 0.104),
            0.049, 0.045, segs=14, mat=mats["shoe_white"], col=col,
        )
        rib2 = _make_beveled_ring(
            f"lf_rib2_{side}", (cx, 0.0, 0.106), (cx, 0.0, 0.118),
            0.0495, 0.0455, segs=14, mat=mats["shoe_white"], col=col,
        )
        for p in (sole, heel, upper, strap):
            C.bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)
        for p in (sock, rib1, rib2):
            C.bind_rigid(p, arm, f"Shin.{side}")
            parts.append(p)

    C.join_objs(parts, "shoes_loafers", col)
    return arm


def main():
    jobs = [
        ("ShirtSchoolWhite", C.CLOTHES_DIR, "shirt_school_white.glb", build_shirt_school_white),
        ("ShirtHoodie",      C.CLOTHES_DIR, "shirt_hoodie.glb",       build_shirt_hoodie),
        ("ShirtJacket",      C.CLOTHES_DIR, "shirt_jacket.glb",       build_shirt_jacket),
        ("PantsSchoolNavy",  C.CLOTHES_DIR, "pants_school_navy.glb",  build_pants_school_navy),
        ("PantsShorts",      C.CLOTHES_DIR, "pants_shorts.glb",       build_pants_shorts),
        ("ShoesSneakers",    C.SHOES_DIR,   "shoes_sneakers.glb",     build_shoes_sneakers),
        ("ShoesLoafers",     C.SHOES_DIR,   "shoes_loafers.glb",      build_shoes_loafers),
    ]
    for cname, out_dir, fname, fn in jobs:
        os.makedirs(out_dir, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        col = C.get_col(cname)
        mats = C.build_cartoon_materials()
        fn(mats, col)
        C.export_glb(col, os.path.join(out_dir, fname), with_animations=False)
    print("[DONE] All 7 redesigned clothes & shoes GLBs exported!")


if __name__ == "__main__":
    main()
