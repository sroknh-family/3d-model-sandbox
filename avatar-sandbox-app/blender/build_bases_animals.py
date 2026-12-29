"""
Build & export the 3 redesigned chibi cartoon animal base avatars + 512x512 studio previews:
  1. base_shiba.glb  + previews/base_shiba.png
  2. base_bunny.glb  + previews/base_bunny.png
  3. base_frog.glb   + previews/base_frog.png

Imports shared rig, materials, face helpers, and studio renderer from cartoon_rig_core.py
without modifying it.
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import cartoon_rig_core as C


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_conformal_mask(name, mat, col, radii=C.HEAD_RADII, ctr=C.HEAD_CTR, offset=0.0025):
    """Build a smooth flush Shiba cream cheek/muzzle fur mask that hugs the chibi head surface."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rx, ry, rz = radii
    cx, cy, cz = ctr

    u_segs = 18
    v_segs = 10
    rings = []
    for iv in range(v_segs + 1):
        # Vertical span from lower chin up past muzzle bridge
        tv = iv / v_segs
        nz = -0.88 + tv * 0.90  # -0.88 .. +0.02
        ring = []
        for iu in range(u_segs + 1):
            tu = iu / u_segs
            ang = -1.08 + tu * 2.16  # wide across front cheeks (-Y)
            # Rounded M-shaped Shiba mask upper border (higher over cheeks, soft peak between eyes)
            top_dip = -0.18 * math.cos(ang * 2.2) - 0.14 * (ang * ang)
            max_nz = 0.02 + top_dip
            cur_nz = -0.88 + tv * max(0.22, (max_nz + 0.88))
            sx_ch = C._cheek_scale_x(cur_nz)
            sy_ch = 1.0 + 0.04 * math.exp(-((cur_nz + 0.20) / 0.35) ** 2)
            r_horiz = math.sqrt(max(0.02, 1.0 - cur_nz * cur_nz))
            nx = r_horiz * math.sin(ang)
            ny = -r_horiz * math.cos(ang)
            # Gentle snout puff strictly near lower center so the face reads plush
            muzzle_bump = 0.009 * math.exp(-(ang / 0.36) ** 2) * math.exp(-((cur_nz + 0.28) / 0.26) ** 2)
            cheek_bump = 0.006 * math.exp(-((abs(ang) - 0.72) / 0.34) ** 2) * math.exp(-((cur_nz + 0.32) / 0.30) ** 2)
            # Taper mask edge smoothly back into head shell along boundary
            edge_u = math.sin(tu * math.pi) ** 0.45
            edge_v = (1.0 - tv ** 3) * (0.25 + 0.75 * min(1.0, tv * 3.0))
            disp = (offset + muzzle_bump + cheek_bump) * edge_u * edge_v
            px = cx + nx * (rx * sx_ch + disp)
            py = cy + ny * (ry * sy_ch + disp)
            pz = cz + cur_nz * (rz + disp * 0.4)
            ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)

    for iv in range(v_segs):
        for iu in range(u_segs):
            a = rings[iv][iu]
            b = rings[iv][iu + 1]
            c = rings[iv + 1][iu + 1]
            d = rings[iv + 1][iu]
            bm.faces.new((a, b, c, d))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def make_plush_shiba_ear(side, sx, mats, col, arm):
    """Sculpted rounded triangular Shiba ear with plush outer gold shell and recessed peach inner."""
    base_x = sx * 0.088
    outer_pts = [
        (base_x,               0.006, 0.968, 0.046, 0.036),
        (base_x + sx * 0.016,  0.002, 1.015, 0.043, 0.030),
        (base_x + sx * 0.034, -0.004, 1.062, 0.033, 0.021),
        (base_x + sx * 0.046, -0.009, 1.096, 0.018, 0.012),
        (base_x + sx * 0.050, -0.011, 1.110, 0.007, 0.005),
    ]
    ear_out = C.make_sculpted_strand(f"_sh_ear_{side}", outer_pts, 12, mats["shiba_gold"], col)

    inner_pts = [
        (base_x + sx * 0.002, -0.020, 0.980, 0.030, 0.012),
        (base_x + sx * 0.018, -0.022, 1.022, 0.027, 0.010),
        (base_x + sx * 0.033, -0.021, 1.058, 0.019, 0.008),
        (base_x + sx * 0.043, -0.019, 1.084, 0.009, 0.004),
    ]
    ear_in = C.make_sculpted_strand(f"_sh_ear_in_{side}", inner_pts, 10, mats["shiba_ear_in"], col)

    # Small soft cream ear-base fluff tuft peeking near inner bottom corner
    fluff = C.make_sphere(
        f"_sh_ear_fluff_{side}",
        (base_x - sx * 0.010, -0.022, 0.990),
        (0.016, 0.010, 0.013),
        8, 6, mats["shiba_cream"], col,
        rot_xyz=(0.0, sx * 0.35, 0.0),
    )

    for p in (ear_out, ear_in, fluff):
        C.bind_rigid(p, arm, f"Ear.{side}")
    return [ear_out, ear_in, fluff]


def make_ear_ribbon(name, pts_r, segs, mat, col):
    """Build a smooth twist-free sculpted ear using a consistent lateral X axis (no tangent.y flip)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rings = []
    n = len(pts_r)
    prev_u = Vector((1.0, 0.0, 0.0))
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
        # Parallel-transport lateral axis so curved bunny ears never pinch/twist
        side_u = prev_u - tangent * prev_u.dot(tangent)
        if side_u.length < 1e-5:
            side_u = Vector((1.0, 0.0, 0.0))
        side_u.normalize()
        prev_u = side_u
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
    C.smooth_and_mat(obj, mat)
    return obj


def make_plush_bunny_ear(side, sx, mats, col, arm):
    """Tall plush sculpted bunny ear reaching z≈1.24; Ear.R playfully curves forward-outward."""
    if side == "L":
        outer_pts = [
            (0.072,  0.008, 0.978, 0.038, 0.024),
            (0.086,  0.012, 1.045, 0.042, 0.023),
            (0.098,  0.010, 1.125, 0.045, 0.021),
            (0.104,  0.002, 1.192, 0.039, 0.018),
            (0.104, -0.006, 1.230, 0.024, 0.012),
            (0.102, -0.010, 1.245, 0.010, 0.007),
        ]
        inner_pts = [
            (0.073, -0.011, 0.995, 0.024, 0.009),
            (0.087, -0.009, 1.055, 0.027, 0.009),
            (0.098, -0.009, 1.128, 0.028, 0.008),
            (0.103, -0.013, 1.188, 0.022, 0.007),
            (0.103, -0.016, 1.218, 0.011, 0.005),
        ]
    else:
        # Ear.R playfully bent/tipped forward and slightly outward!
        outer_pts = [
            (-0.072,  0.008, 0.978, 0.038, 0.024),
            (-0.092,  0.002, 1.045, 0.042, 0.023),
            (-0.120, -0.026, 1.118, 0.045, 0.021),
            (-0.146, -0.072, 1.170, 0.039, 0.018),
            (-0.162, -0.114, 1.192, 0.025, 0.013),
            (-0.168, -0.132, 1.194, 0.010, 0.007),
        ]
        inner_pts = [
            (-0.073, -0.011, 0.995, 0.024, 0.009),
            (-0.093, -0.018, 1.052, 0.027, 0.009),
            (-0.119, -0.045, 1.113, 0.028, 0.008),
            (-0.143, -0.084, 1.160, 0.022, 0.007),
            (-0.158, -0.118, 1.179, 0.011, 0.005),
        ]

    ear_out = make_ear_ribbon(f"_bn_ear_{side}", outer_pts, 12, mats["bunny_ivory"], col)
    ear_in = make_ear_ribbon(f"_bn_ear_in_{side}", inner_pts, 10, mats["bunny_peach"], col)

    for p in (ear_out, ear_in):
        C.bind_rigid(p, arm, f"Ear.{side}")
    return [ear_out, ear_in]


def shift_mouth_parts(face_parts, dy=0.0, dz=0.0):
    """Nudge mouth parts forward/up so :3 smile sits crisply on top of plush animal muzzle."""
    for p in face_parts:
        if "_sm_" in p.name or p.name.endswith("_sm"):
            for v in p.data.vertices:
                v.co.y += dy
                v.co.z += dz


def build_base_shiba(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)
    C.build_redesigned_body_regions(
        arm, col,
        skin_mat=mats["shiba_gold"],
        paw_mat=mats["shiba_cream"],
        belly_mat=mats["shiba_cream"],
    )

    hx, hy, hz = C.HEAD_CTR
    rx, ry, rz = C.HEAD_RADII
    head_main = [
        C.sculpt_chibi_head("region_head_main", mats["shiba_gold"], col),
        make_conformal_mask("region_head_mask", mats["shiba_cream"], col),
    ]

    # Soft plush cream lower cheek pads wrapping smoothly on sides
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        # Sculpted fluffy side cheek tufts (3 cute layered tufts flaring out)
        t1 = C.make_sculpted_strand(
            f"_sh_tuft1_{side}",
            [
                (sx * 0.132, -0.025, 0.870, 0.026, 0.022),
                (sx * 0.168, -0.022, 0.862, 0.020, 0.016),
                (sx * 0.194, -0.018, 0.858, 0.007, 0.006),
            ],
            8, mats["shiba_cream"], col,
        )
        t2 = C.make_sculpted_strand(
            f"_sh_tuft2_{side}",
            [
                (sx * 0.128, -0.018, 0.892, 0.022, 0.018),
                (sx * 0.160, -0.015, 0.888, 0.016, 0.013),
                (sx * 0.180, -0.010, 0.889, 0.006, 0.005),
            ],
            8, mats["shiba_gold"], col,
        )
        t3 = C.make_sculpted_strand(
            f"_sh_tuft3_{side}",
            [
                (sx * 0.118, -0.032, 0.844, 0.022, 0.018),
                (sx * 0.148, -0.030, 0.834, 0.015, 0.012),
                (sx * 0.168, -0.026, 0.826, 0.006, 0.005),
            ],
            8, mats["shiba_cream"], col,
        )
        head_main.extend([t1, t2, t3])

        # Iconic cute cream Shiba marshmallow brow dots right above eyes
        bx = hx + sx * rx * 0.30
        bz = hz + rz * 0.42  # z ≈ 0.959 (sits cleanly above dark brow arc)
        by = C.face_surface_y(bx, bz) - 0.002
        brow_dot = C.make_sphere(
            f"_sh_bdot_{side}",
            (bx, by, bz),
            (0.017, 0.0075, 0.0115),
            10, 6, mats["shiba_cream"], col,
            rot_xyz=(0.0, sx * 0.22, sx * 0.26),
        )
        head_main.append(brow_dot)

    # Dark rounded glossy Shiba button nose sitting cleanly on top of cream snout
    nose_z = hz - rz * 0.20  # 0.872
    nose_y = C.face_surface_y(0.0, nose_z) - 0.012
    nose = C.make_sphere(
        "_sh_nose",
        (0.0, nose_y, nose_z),
        (0.016, 0.012, 0.011),
        12, 8, mats["eye_dark"], col,
    )
    # Tiny crisp white highlight on nose tip
    nose_glint = C.make_sphere(
        "_sh_nose_glint",
        (-0.005, nose_y - 0.010, nose_z + 0.004),
        (0.0042, 0.0025, 0.0032),
        6, 4, mats["eye_glint"], col,
    )
    # Cute tiny peeking pink tongue tucked under the :3 smile
    tongue_z = hz - rz * 0.405  # 0.843
    tongue_y = C.face_surface_y(0.0, tongue_z) - 0.010
    tongue = C.make_sphere(
        "_sh_tongue",
        (0.003, tongue_y, tongue_z),
        (0.0125, 0.0075, 0.0135),
        10, 6, mats["tongue_pink"], col,
        rot_xyz=(-0.38, -0.08, 0.12),
    )
    head_main.extend([nose, nose_glint, tongue])

    for p in head_main:
        C.bind_rigid(p, arm, "Head")

    # Expressive cartoon face with amber irises + animal :3 smile + rosy blush
    face_parts = C.add_expressive_cartoon_face(
        "sh", mats, col, arm, mats["iris_amber"],
        eye_sep=0.33, eye_z=0.06, mouth_style='animal', cheek_blush=True,
    )
    # Push :3 smile cleanly forward past the conformal cream snout puff
    shift_mouth_parts(face_parts, dy=-0.0105, dz=0.004)

    # Plush rounded Shiba ears bound to Ear.L / Ear.R
    ear_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ear_parts.extend(make_plush_shiba_ear(side, sx, mats, col, arm))

    C.join_objs(head_main + face_parts + ear_parts, "region_head", col)

    # Fluffy continuous twist-free cinnamon-roll curled Shiba tail exiting TAIL_OPENING_CTR=(0,0.102,0.448)
    tail_pts = [
        (0.000, 0.072, 0.445, 0.036, 0.034),
        (0.000, 0.108, 0.446, 0.040, 0.038),
        (0.000, 0.148, 0.458, 0.044, 0.042),
        (0.000, 0.186, 0.484, 0.047, 0.045),
        (0.000, 0.214, 0.520, 0.049, 0.047),
        (0.000, 0.224, 0.562, 0.049, 0.047),
        (0.000, 0.218, 0.602, 0.047, 0.045),
        (0.000, 0.196, 0.634, 0.043, 0.042),
        (0.000, 0.162, 0.650, 0.039, 0.038),
        (0.000, 0.128, 0.642, 0.033, 0.032),
        (0.000, 0.106, 0.618, 0.025, 0.025),
        (0.000, 0.104, 0.594, 0.015, 0.015),
    ]
    tail_obj = make_ear_ribbon("region_tail", tail_pts, 12, mats["shiba_gold"], col)
    tail_obj.data.materials.append(mats["shiba_cream"])
    for poly in tail_obj.data.polygons:
        # Transition seamlessly from honey-gold base to fluffy cream curl tip
        c = poly.center
        if c.z >= 0.585 or (c.z >= 0.565 and c.y < 0.195):
            poly.material_index = 1
        else:
            poly.material_index = 0
        poly.use_smooth = True

    def _shiba_tail_w(co):
        # Arc-length proxy along tail curl from (0,0.072,0.445) -> Tail_01 -> Tail_02 -> Tail_03
        d = math.hypot(co.y - 0.072, co.z - 0.445)
        if co.z > 0.56 and co.y < 0.19:
            return {"Tail_03": 1.0}
        if d < 0.085:
            return {"Tail_01": 1.0}
        if d < 0.155:
            t = C.smoothstep(0.085, 0.155, d)
            return {"Tail_01": 1.0 - t, "Tail_02": t}
        if d < 0.220:
            t = C.smoothstep(0.155, 0.220, d)
            return {"Tail_02": 1.0 - t, "Tail_03": t}
        return {"Tail_03": 1.0}

    C.bind_multi(tail_obj, arm, _shiba_tail_w)
    return arm


def build_base_bunny(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)
    C.build_redesigned_body_regions(
        arm, col,
        skin_mat=mats["bunny_ivory"],
        paw_mat=mats["bunny_tail"],
        belly_mat=mats["bunny_tail"],
    )

    hx, hy, hz = C.HEAD_CTR
    rx, ry, rz = C.HEAD_RADII
    head_main = [
        C.sculpt_chibi_head("region_head_main", mats["bunny_ivory"], col),
    ]

    # Soft tiny plush white cheek/muzzle cushion (subtle & rounded)
    muzzle_z = hz - rz * 0.28
    muzzle_y = C.face_surface_y(0.0, muzzle_z) + 0.010
    muzzle_pad = C.make_sphere(
        "_bn_muzzle",
        (0.0, muzzle_y, muzzle_z),
        (0.044, 0.020, 0.026),
        12, 8, mats["bunny_tail"], col,
    )
    # Cute pink button nose
    nose_z = hz - rz * 0.19
    nose_y = C.face_surface_y(0.0, nose_z) - 0.010
    nose = C.make_sphere(
        "_bn_nose",
        (0.0, nose_y, nose_z),
        (0.0135, 0.010, 0.0098),
        10, 8, mats["cat_pink"], col,
    )
    # Soft white forehead fluff tuft between tall bunny ears
    fore_tuft = C.make_sphere(
        "_bn_ftuft",
        (0.0, -0.048, 1.028),
        (0.026, 0.022, 0.020),
        10, 8, mats["bunny_tail"], col,
    )
    fore_tuft2 = C.make_sphere(
        "_bn_ftuft2",
        (0.016, -0.042, 1.035),
        (0.016, 0.015, 0.016),
        8, 6, mats["bunny_ivory"], col,
    )
    head_main.extend([muzzle_pad, nose, fore_tuft, fore_tuft2])

    for p in head_main:
        C.bind_rigid(p, arm, "Head")

    # Expressive cartoon face with pink irises + animal :3 smile + rosy blush
    face_parts = C.add_expressive_cartoon_face(
        "bn", mats, col, arm, mats["iris_pink"],
        eye_sep=0.33, eye_z=0.05, mouth_style='animal', cheek_blush=True,
    )
    # Nudge :3 smile forward past the soft white muzzle cushion
    shift_mouth_parts(face_parts, dy=-0.010, dz=0.003)

    # Tall plush sculpted bunny ears (Ear.R playfully tipped forward-outward!)
    ear_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ear_parts.extend(make_plush_bunny_ear(side, sx, mats, col, arm))

    C.join_objs(head_main + face_parts + ear_parts, "region_head", col)

    # Fluffy round cotton-ball tail weighted to Tail_01 at (0, 0.125, 0.455)
    t_parts = [
        C.make_sphere("_bn_t_main", (0.0, 0.125, 0.455), (0.056, 0.054, 0.054), 12, 10, mats["bunny_tail"], col),
        C.make_sphere("_bn_t_p1", (0.028, 0.148, 0.474), (0.030, 0.028, 0.028), 8, 6, mats["bunny_tail"], col),
        C.make_sphere("_bn_t_p2", (-0.028, 0.148, 0.470), (0.030, 0.028, 0.028), 8, 6, mats["bunny_tail"], col),
        C.make_sphere("_bn_t_p3", (0.0, 0.156, 0.436), (0.031, 0.028, 0.026), 8, 6, mats["bunny_tail"], col),
        C.make_sphere("_bn_t_p4", (0.0, 0.146, 0.490), (0.028, 0.026, 0.026), 8, 6, mats["bunny_tail"], col),
    ]
    tail_obj = C.join_objs(t_parts, "region_tail", col)
    C.bind_rigid(tail_obj, arm, "Tail_01")
    return arm


def build_base_frog(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)
    C.build_redesigned_body_regions(
        arm, col,
        skin_mat=mats["frog_mint"],
        paw_mat=mats["frog_mint"],
        belly_mat=mats["frog_belly"],
    )

    frog_r = (0.156, 0.140, 0.132)
    frog_ctr = (0.0, 0.0, 0.896)
    hx, hy, hz = frog_ctr
    rx, ry, rz = frog_r

    head_parts = [
        C.sculpt_chibi_head("region_head_main", mats["frog_mint"], col, radii=frog_r, ctr=frog_ctr),
    ]

    # Soft slightly lighter cream-yellow chin underside warmth (subtle)
    # Big cheerful domed eye bumps perched ON TOP of the head (NO flat front eyes!)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        dx = sx * 0.086
        dy = -0.026
        dz = 1.012
        dome = C.make_sphere(
            f"_fr_dome_{side}",
            (dx, dy, dz),
            (0.056, 0.052, 0.054),
            16, 12, mats["frog_mint"], col,
        )
        head_parts.append(dome)

        # Glossy eyes mounted cleanly on the front face of each eye dome
        yaw = sx * 0.18
        pitch = -0.10
        ex = dx + sx * 0.004
        ez = dz + 0.002
        ey = dy - 0.049

        eye_base = C.make_sphere(
            f"_fr_eye_{side}",
            (ex, ey, ez),
            (0.029, 0.011, 0.031),
            14, 10, mats["eye_dark"], col,
            rot_xyz=(pitch, 0.0, yaw),
        )
        iris = C.make_sphere(
            f"_fr_iris_{side}",
            (ex, ey - 0.006, ez - 0.011),
            (0.020, 0.007, 0.013),
            10, 6, mats["iris_lime"], col,
            rot_xyz=(pitch, 0.0, yaw),
        )
        gl1 = C.make_sphere(
            f"_fr_gl1_{side}",
            (ex - 0.0085, ey - 0.010, ez + 0.011),
            (0.0092, 0.004, 0.0092),
            8, 6, mats["eye_glint"], col,
            rot_xyz=(pitch, 0.0, yaw),
        )
        gl2 = C.make_sphere(
            f"_fr_gl2_{side}",
            (ex + 0.0085, ey - 0.0095, ez - 0.007),
            (0.0044, 0.003, 0.0044),
            6, 4, mats["eye_glint"], col,
            rot_xyz=(pitch, 0.0, yaw),
        )
        head_parts.extend([eye_base, iris, gl1, gl2])

        # Subtle cute nostril dots on front snout ridge
        nx = hx + sx * 0.020
        nz = hz + rz * 0.09
        ny = C.face_surface_y(nx, nz, frog_r, frog_ctr) - 0.0032
        nostril = C.make_sphere(
            f"_fr_nostril_{side}",
            (nx, ny, nz),
            (0.0062, 0.0040, 0.0050),
            8, 6, mats["frog_deep"], col,
            rot_xyz=(0.0, 0.0, sx * 0.16),
        )
        head_parts.append(nostril)

        # Soft rosy cheek blush ovals wide on the squishy cheeks (clear of smile corners!)
        cx = hx + sx * rx * 0.63
        cz = hz - rz * 0.10
        cy = C.face_surface_y(cx, cz, frog_r, frog_ctr) - 0.0025
        blush = C.make_sphere(
            f"_fr_chk_{side}",
            (cx, cy, cz),
            (0.024, 0.0045, 0.013),
            10, 6, mats["cheek_blush"], col,
            rot_xyz=(0.0, 0.0, sx * 0.58),
        )
        head_parts.append(blush)

    # Wide happy cartoon frog smile conforming smoothly across the front face
    smile_pts = []
    sw = 0.056
    mz = hz - rz * 0.25
    for i in range(9):
        t = (i / 8.0) * 2.0 - 1.0  # -1 .. +1
        mx = hx + t * sw
        mz_p = mz + 0.020 * (t * t - 0.42)
        my_p = C.face_surface_y(mx, mz_p, frog_r, frog_ctr) - 0.0045
        smile_pts.append((mx, my_p, mz_p, 0.0042))
    smile = C.make_sculpted_strand("_fr_smile", smile_pts, 8, mats["mouth_dark"], col)
    head_parts.append(smile)

    # Cute tiny stubbed frog back-of-head freckle spots (frog_deep, subtle Animal Crossing touch)
    spot_specs = [
        (0.048, 0.118, 0.935, 0.020, 0.009, 0.017),
        (-0.044, 0.114, 0.958, 0.015, 0.008, 0.014),
        (0.012, 0.128, 0.892, 0.013, 0.007, 0.011),
    ]
    for i, (sx_p, sy_p, sz_p, srx, sry, srz) in enumerate(spot_specs):
        head_parts.append(C.make_sphere(
            f"_fr_spot_{i}", (sx_p, sy_p, sz_p), (srx, sry, srz), 8, 6, mats["frog_deep"], col,
        ))

    for p in head_parts:
        C.bind_rigid(p, arm, "Head")

    C.join_objs(head_parts, "region_head", col)
    # NOTE: region_tail intentionally omitted so frog wears pants cleanly!
    return arm


def render_preview(out_path):
    cam = C.setup_studio()
    C.point_cam(cam, (0.42, -2.35, 0.84), (0.0, 0.0, 0.58))
    scene = bpy.context.scene
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] {out_path} ({os.path.getsize(out_path):,} bytes)")


def build_and_export(name, builder_fn):
    reset_scene()
    col = C.get_col(name)
    mats = C.build_cartoon_materials()
    arm = builder_fn(mats, col)
    glb_path = os.path.join(C.BASES_DIR, f"{name}.glb")
    png_path = os.path.join(C.PREVIEWS_DIR, f"{name}.png")
    C.export_glb(col, glb_path, with_animations=True)
    # Match swarm preview convention: idle frame 1 keeps face unobstructed
    C.set_clip_frame(arm, "idle", 1)
    render_preview(png_path)
    return glb_path, png_path


def main():
    results = []
    for name, fn in [
        ("base_shiba", build_base_shiba),
        ("base_bunny", build_base_bunny),
        ("base_frog", build_base_frog),
    ]:
        glb_p, png_p = build_and_export(name, fn)
        results.append((name, os.path.getsize(glb_p), os.path.getsize(png_p)))

    print("\n=== ANIMAL BASES SUMMARY ===")
    for name, gsz, psz in results:
        status = "OK" if gsz < 340_000 else "OVER_BUDGET"
        print(f"  {name}: GLB {gsz:,} bytes ({gsz/1024:.1f} KB) [{status}] | PNG {psz:,} bytes")


if __name__ == "__main__":
    main()
