"""
4 Modern Kahoot!-Style Classroom Human Avatars (Blender 5.1):
  1. kahoot_human_hoodie_boy    ("Kahoot Hoodie Student")
  2. kahoot_human_sporty_girl   ("Sporty Cap Student")
  3. kahoot_human_stem_student  ("STEM Glasses Student")
  4. kahoot_human_art_student   ("Art Beret Student")

All characters share the unified ~0.48–0.51 m vinyl-toy chibi-bean base from
human_core.py, grounded flush at Z = 0.000, facing -Y (+Z in glTF/GLB), with
clean high hairlines/brims keeping eyes 100% unobstructed and zero sclera rings,
irises, lashes, eyebrows, or blush.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Euler

from human_core import (
    _assign_mat,
    _bind,
    _link,
    add_human_kahoot_face,
    animate_human,
    build_human_base,
    create_human_rig,
    part_box,
    part_ellipsoid,
    part_glasses,
    part_hair_cap,
    part_lofted_tube,
    part_ring_torus,
)


MODERN_SPECS = [
    {"id": "kahoot_human_hoodie_boy",   "name": "Kahoot Hoodie Student", "category": "modern"},
    {"id": "kahoot_human_sporty_girl",  "name": "Sporty Cap Student",    "category": "modern"},
    {"id": "kahoot_human_stem_student", "name": "STEM Glasses Student",  "category": "modern"},
    {"id": "kahoot_human_art_student",  "name": "Art Beret Student",     "category": "modern"},
]


# ---------------------------------------------------------------------------
# Local Sculpted Detail Helpers
# ---------------------------------------------------------------------------
def _part_cap_brim(name, mat, bone, arm, col,
                   y_back=-0.068, y_front=-0.188, z_base=0.410, z_lift=0.014,
                   half_w=0.088, arch_drop=0.010, thick=0.0085,
                   nx=18, ny=10):
    """Smooth curved forward baseball-cap visor sitting cleanly above Z=0.395."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    top_grid = []
    bot_grid = []
    for iy in range(ny + 1):
        v = iy / float(ny)  # 0 back (inside cap) .. 1 front tip
        y = y_back * (1.0 - v) + y_front * v
        # Rounded bill width taper toward front edge
        w_fac = math.sqrt(max(0.08, 1.0 - 0.72 * (v ** 2.4)))
        row_t = []
        row_b = []
        for ix in range(nx + 1):
            u = (ix / float(nx)) * 2.0 - 1.0  # -1 .. +1
            x = u * half_w * w_fac
            # Gentle downward athletic curve across width + subtle forward rise
            z_mid = z_base + z_lift * (v ** 0.9) - arch_drop * (u * u)
            edge_taper = math.sqrt(max(0.22, 1.0 - 0.70 * (u * u))) * math.sqrt(max(0.35, 1.0 - 0.55 * (v ** 4)))
            ht = thick * 0.5 * edge_taper
            row_t.append(bm.verts.new((x, y, z_mid + ht)))
            row_b.append(bm.verts.new((x, y, z_mid - ht)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
            bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))

    # Stitch closed rim edges
    for ix in range(nx):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        bm.faces.new((top_grid[ny][ix], top_grid[ny][ix + 1], bot_grid[ny][ix + 1], bot_grid[ny][ix]))
    for iy in range(ny):
        bm.faces.new((top_grid[iy][0], bot_grid[iy][0], bot_grid[iy + 1][0], top_grid[iy + 1][0]))
        bm.faces.new((bot_grid[iy][nx], top_grid[iy][nx], top_grid[iy + 1][nx], bot_grid[iy + 1][nx]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def _part_shirt_v_insert(name, mat, bone, arm, col,
                         z_top=0.242, z_bot=0.200, half_w_top=0.028,
                         y_top=-0.056, y_mid=-0.077, y_bot=-0.079, depth=0.008):
    """Crisp tiny rounded shirt V-triangle peeking above a sweater-vest neckline."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    # Tapered front-facing rounded prism hugging the upper torso contour
    rows = 5
    segs = 10
    rings = []
    for ir in range(rows):
        t = ir / float(rows - 1)  # 0 top .. 1 bottom tip
        z = z_top * (1.0 - t) + z_bot * t
        hw = half_w_top * (1.0 - t) + 0.004 * t
        # Quadratic front curve matching torso ellipsoid bulge
        yc = ((1.0 - t) ** 2) * y_top + 2.0 * (1.0 - t) * t * y_mid + (t ** 2) * y_bot
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            px = math.cos(a) * hw
            py = yc + math.sin(a) * depth - 0.003
            ring.append(bm.verts.new((px, py, z)))
        rings.append(ring)

    for ir in range(rows - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


# ---------------------------------------------------------------------------
# 1. Kahoot Hoodie Student
# ---------------------------------------------------------------------------
def build_hoodie_boy(mats, col, prefix="kahoot_human_hoodie_boy"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_peach",
        shirt_key="hoodie_purple",
        pants_key="charcoal_pants",
        shoe_key="shoe_white",
    )
    add_human_kahoot_face(prefix, arm, col, mats, head_ctr, head_r, skin_key="skin_peach")

    # Tousled dark brown hair cap + 3 cute swept crown tufts strictly ABOVE z=0.395
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, mats["hair_dark_brown"], "Head", arm, col,
        back_drop=0.34, front_lift=0.38, pad=0.013,
    )
    tufts = [
        # Center swept crown tuft
        [
            (0.000, -0.028, 0.456, 0.028),
            (-0.016, -0.054, 0.478, 0.020),
            (-0.040, -0.068, 0.472, 0.011),
        ],
        # Left (+X) swept tuft
        [
            (0.026, -0.016, 0.452, 0.025),
            (0.056, -0.036, 0.468, 0.018),
            (0.084, -0.046, 0.452, 0.010),
        ],
        # Right (-X) swept tuft
        [
            (-0.026, -0.014, 0.452, 0.024),
            (-0.056, -0.032, 0.464, 0.017),
            (-0.082, -0.040, 0.448, 0.010),
        ],
    ]
    for i, pts in enumerate(tufts):
        part_lofted_tube(
            f"{prefix}_HairTuft_{i}", pts, segs=14,
            mat=mats["hair_dark_brown"], bone="Head", arm=arm, col=col, subdiv=3,
        )

    # Plump sculpted hoodie collar torus + rounded hood resting at back of neck
    part_ring_torus(
        f"{prefix}_HoodCollar", (0.0, -0.002, 0.244),
        major_rx=0.064, major_ry=0.058, minor_r=0.020, minor_rz=0.022,
        seg_u=32, seg_v=14, mat=mats["hoodie_purple"], bone="Body", arm=arm, col=col,
    )
    part_ellipsoid(
        f"{prefix}_HoodBack", (0.0, 0.072, 0.248), (0.078, 0.046, 0.040),
        26, 18, mats["hoodie_purple"], "Body", arm, col, rot_xyz=(0.28, 0.0, 0.0),
    )

    # Ribbed hoodie hem torus & neat front kangaroo pocket
    part_ring_torus(
        f"{prefix}_HoodHem", (0.0, 0.0, 0.126),
        major_rx=0.087, major_ry=0.072, minor_r=0.011, minor_rz=0.013,
        seg_u=32, seg_v=12, mat=mats["hoodie_purple"], bone="Body", arm=arm, col=col,
    )
    part_box(
        f"{prefix}_Pocket", (0.094, 0.018, 0.036), (0.0, -0.070, 0.138),
        bevel_w=0.008, segs=3, mat=mats["hoodie_purple"], bone="Body", arm=arm, col=col,
    )

    # Twin crisp white drawstrings hanging cleanly down front of torso
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Drawstring_{tag}",
            [
                (sx * 0.024, -0.066, 0.234, 0.0046),
                (sx * 0.025, -0.078, 0.204, 0.0044),
                (sx * 0.026, -0.082, 0.174, 0.0042),
            ],
            segs=10, mat=mats["shirt_white"], bone="Body", arm=arm, col=col, subdiv=3,
        )
        part_ellipsoid(
            f"{prefix}_DrawstringTip_{tag}", (sx * 0.026, -0.082, 0.170), (0.0056, 0.0056, 0.0072),
            12, 10, mats["shirt_white"], "Body", arm=arm, col=col,
        )

    # Purple shoe accent toe-caps (grounded above Z=0.000)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_ShoeCap_{tag}", (sx * 0.048, -0.042, 0.019), (0.026, 0.025, 0.015),
            18, 12, mats["hoodie_purple"], f"Leg.{tag}", arm, col, flatten_bottom_z=0.002,
        )

    animate_human(arm)
    return arm


# ---------------------------------------------------------------------------
# 2. Sporty Cap Student
# ---------------------------------------------------------------------------
def build_sporty_girl(mats, col, prefix="kahoot_human_sporty_girl"):
    arm = create_human_rig(prefix, col, has_hair_tail=True, tail_pos=(0.0, 0.125, 0.375))
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_tan",
        shirt_key="teal_sport",
        pants_key="navy_uniform",
        shoe_key="shoe_white",
    )
    add_human_kahoot_face(prefix, arm, col, mats, head_ctr, head_r, skin_key="skin_tan")

    # Sleek black hair cap
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, mats["hair_black"], "Head", arm, col,
        back_drop=0.30, front_lift=0.38, pad=0.011,
    )

    # Sporty curved lofted ponytail bound to HairTail peeking out back of cap
    part_lofted_tube(
        f"{prefix}_Ponytail",
        [
            (0.0, 0.112, 0.376, 0.022),
            (0.0, 0.156, 0.368, 0.027),
            (0.0, 0.184, 0.332, 0.024),
            (0.0, 0.188, 0.286, 0.018),
            (0.0, 0.174, 0.248, 0.009),
        ],
        segs=16, mat=mats["hair_black"], bone="HairTail", arm=arm, col=col, subdiv=4,
    )
    part_ring_torus(
        f"{prefix}_HairTie", (0.0, 0.128, 0.376),
        major_rx=0.022, major_ry=0.022, minor_r=0.0068, minor_rz=0.0068,
        seg_u=24, seg_v=10, mat=mats["accent_yellow"], bone="HairTail", arm=arm, col=col,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0),
    )

    # Vibrant yellow baseball cap (dome + curved forward brim strictly above z=0.395 + button dot)
    part_hair_cap(
        f"{prefix}_CapDome", (0.0, 0.004, 0.352), (0.132, 0.126, 0.118),
        mats["accent_yellow"], "Head", arm, col,
        back_drop=-0.12, front_lift=0.40, pad=0.015,
    )
    _part_cap_brim(
        f"{prefix}_CapBrim", mats["accent_yellow"], "Head", arm, col,
        y_back=-0.068, y_front=-0.192, z_base=0.412, z_lift=0.016,
        half_w=0.088, arch_drop=0.010, thick=0.009,
    )
    part_ellipsoid(
        f"{prefix}_CapButton", (0.0, 0.006, 0.487), (0.014, 0.014, 0.008),
        16, 10, mats["accent_yellow"], "Head", arm, col,
    )

    # Sporty white crew collar + sleeve edge stripe bands
    part_ring_torus(
        f"{prefix}_Collar", (0.0, -0.002, 0.242),
        major_rx=0.056, major_ry=0.050, minor_r=0.012, minor_rz=0.013,
        seg_u=28, seg_v=12, mat=mats["shirt_white"], bone="Body", arm=arm, col=col,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ring_torus(
            f"{prefix}_SleeveStripe_{tag}", (sx * 0.133, -0.009, 0.152),
            major_rx=0.023, major_ry=0.023, minor_r=0.0045, minor_rz=0.0055,
            seg_u=22, seg_v=10, mat=mats["shirt_white"], bone=f"Arm.{tag}", arm=arm, col=col,
            rot_xyz=(-0.16, -sx * 0.44, 0.0),
        )
        part_ellipsoid(
            f"{prefix}_ShoeAccent_{tag}", (sx * 0.048, -0.042, 0.019), (0.026, 0.025, 0.015),
            18, 12, mats["teal_sport"], f"Leg.{tag}", arm, col, flatten_bottom_z=0.002,
        )

    animate_human(arm)
    return arm


# ---------------------------------------------------------------------------
# 3. STEM Glasses Student
# ---------------------------------------------------------------------------
def build_stem_student(mats, col, prefix="kahoot_human_stem_student"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_peach",
        shirt_key="vest_mustard",
        pants_key="navy_uniform",
        shoe_key="shoe_dark",
    )
    add_human_kahoot_face(prefix, arm, col, mats, head_ctr, head_r, skin_key="skin_peach")

    # Fluffy curly dark brown hair cap studded neatly with rounded curl puffs above eyes
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, mats["hair_dark_brown"], "Head", arm, col,
        back_drop=0.34, front_lift=0.39, pad=0.013,
    )
    curls = [
        # Top crown curls
        (0.000, -0.010, 0.468, 0.036),
        (0.056, -0.006, 0.456, 0.034),
        (-0.056, -0.006, 0.456, 0.034),
        (0.000, 0.054, 0.456, 0.035),
        # High front-crown curls (lowest z >= 0.408 > 0.395)
        (0.028, -0.058, 0.452, 0.030),
        (-0.028, -0.058, 0.452, 0.030),
        (0.076, -0.042, 0.436, 0.028),
        (-0.076, -0.042, 0.436, 0.028),
        # Upper side temple curls (lowest z >= 0.398 > 0.395)
        (0.106, 0.010, 0.426, 0.028),
        (-0.106, 0.010, 0.426, 0.028),
        # Back crown curls
        (0.068, 0.078, 0.424, 0.032),
        (-0.068, 0.078, 0.424, 0.032),
        (0.000, 0.102, 0.412, 0.034),
        (0.086, 0.068, 0.376, 0.030),
        (-0.086, 0.068, 0.376, 0.030),
    ]
    for i, (cx, cy, cz, cr) in enumerate(curls):
        part_ellipsoid(
            f"{prefix}_Curl_{i}", (cx, cy, cz), (cr, cr * 0.96, cr * 0.92),
            18, 14, mats["hair_dark_brown"], "Head", arm, col,
        )

    # Crisp white shirt collar torus + tiny white shirt triangle peeking out vest neckline
    part_ring_torus(
        f"{prefix}_ShirtCollar", (0.0, -0.002, 0.244),
        major_rx=0.057, major_ry=0.051, minor_r=0.014, minor_rz=0.015,
        seg_u=28, seg_v=12, mat=mats["shirt_white"], bone="Body", arm=arm, col=col,
    )
    _part_shirt_v_insert(f"{prefix}_ShirtTriangle", mats["shirt_white"], "Body", arm, col)

    # Snug white lower forearm sleeves/cuffs peeking out beneath mustard vest
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_WhiteSleeve_{tag}",
            [
                (sx * 0.108, -0.002, 0.189, 0.0285),
                (sx * 0.124, -0.005, 0.172, 0.0265),
                (sx * 0.138, -0.010, 0.144, 0.0230),
            ],
            segs=16, mat=mats["shirt_white"], bone=f"Arm.{tag}", arm=arm, col=col, subdiv=3,
        )
        part_ring_torus(
            f"{prefix}_Cuff_{tag}", (sx * 0.137, -0.010, 0.146),
            major_rx=0.0225, major_ry=0.0225, minor_r=0.0040, minor_rz=0.0048,
            seg_u=20, seg_v=10, mat=mats["shirt_white"], bone=f"Arm.{tag}", arm=arm, col=col,
            rot_xyz=(-0.16, -sx * 0.44, 0.0),
        )

    # Sleek open round wireframe glasses framing eyes cleanly
    part_glasses(
        prefix, arm, col, mats, head_ctr, head_r,
        eye_sep=0.35, eye_z_off=0.01, shape="round",
    )

    animate_human(arm)
    return arm


# ---------------------------------------------------------------------------
# 4. Art Beret Student
# ---------------------------------------------------------------------------
def build_art_student(mats, col, prefix="kahoot_human_art_student"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_kh_light",
        shirt_key="sweater_coral",
        pants_key="denim_blue",
        shoe_key="shoe_white",
    )
    add_human_kahoot_face(prefix, arm, col, mats, head_ctr, head_r, skin_key="skin_kh_light")

    # Smooth wavy chestnut hair cap + gentle side wave curves framing cheeks without touching eyes
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, mats["hair_chestnut"], "Head", arm, col,
        back_drop=0.42, front_lift=0.38, pad=0.012,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_HairWave_{tag}",
            [
                (sx * 0.098, -0.036, 0.398, 0.021),
                (sx * 0.124, -0.026, 0.362, 0.023),
                (sx * 0.120, -0.012, 0.320, 0.021),
                (sx * 0.106, 0.004, 0.286, 0.015),
            ],
            segs=14, mat=mats["hair_chestnut"], bone="Head", arm=arm, col=col, subdiv=4,
        )
        part_lofted_tube(
            f"{prefix}_HairBackWave_{tag}",
            [
                (sx * 0.086, 0.066, 0.356, 0.030),
                (sx * 0.096, 0.072, 0.312, 0.028),
                (sx * 0.080, 0.062, 0.278, 0.020),
            ],
            segs=14, mat=mats["hair_chestnut"], bone="Head", arm=arm, col=col, subdiv=3,
        )
    part_ellipsoid(
        f"{prefix}_HairBackBob", (0.0, 0.086, 0.296), (0.094, 0.048, 0.036),
        24, 16, mats["hair_chestnut"], "Head", arm, col,
    )

    # Jaunty tilted red artist beret sitting cleanly above z=0.42 + tiny stem dot
    beret_rot = (-0.05, 0.19, 0.0)
    beret_ctr = (0.018, 0.006, 0.474)
    part_ring_torus(
        f"{prefix}_BeretBand", (0.012, 0.004, 0.456),
        major_rx=0.078, major_ry=0.074, minor_r=0.010, minor_rz=0.010,
        seg_u=28, seg_v=12, mat=mats["accent_red"], bone="Head", arm=arm, col=col,
        rot_xyz=beret_rot,
    )
    part_ellipsoid(
        f"{prefix}_BeretDisc", beret_ctr, (0.124, 0.120, 0.026),
        34, 20, mats["accent_red"], "Head", arm, col, rot_xyz=beret_rot,
    )
    part_ellipsoid(
        f"{prefix}_BeretStem",
        (beret_ctr[0] + 0.026 * math.sin(beret_rot[1]), beret_ctr[1] + 0.002, beret_ctr[2] + 0.026 * math.cos(beret_rot[1])),
        (0.0085, 0.0085, 0.013),
        12, 10, mats["accent_red"], "Head", arm, col, rot_xyz=beret_rot,
    )

    # Cozy cream collar rib, hem stripe torus & neat wrist cuffs on sweater
    part_ring_torus(
        f"{prefix}_SweaterCollar", (0.0, -0.001, 0.242),
        major_rx=0.058, major_ry=0.052, minor_r=0.016, minor_rz=0.017,
        seg_u=30, seg_v=14, mat=mats["cream"], bone="Body", arm=arm, col=col,
    )
    part_ring_torus(
        f"{prefix}_SweaterHem", (0.0, 0.0, 0.128),
        major_rx=0.086, major_ry=0.072, minor_r=0.012, minor_rz=0.013,
        seg_u=32, seg_v=12, mat=mats["cream"], bone="Body", arm=arm, col=col,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ring_torus(
            f"{prefix}_SweaterCuff_{tag}", (sx * 0.133, -0.009, 0.152),
            major_rx=0.023, major_ry=0.023, minor_r=0.0052, minor_rz=0.0062,
            seg_u=22, seg_v=10, mat=mats["cream"], bone=f"Arm.{tag}", arm=arm, col=col,
            rot_xyz=(-0.16, -sx * 0.44, 0.0),
        )
        part_ellipsoid(
            f"{prefix}_ShoeAccent_{tag}", (sx * 0.048, -0.042, 0.019), (0.026, 0.025, 0.015),
            18, 12, mats["sweater_coral"], f"Leg.{tag}", arm, col, flatten_bottom_z=0.002,
        )

    animate_human(arm)
    return arm


MODERN_BUILDERS = {
    "kahoot_human_hoodie_boy":   build_hoodie_boy,
    "kahoot_human_sporty_girl":  build_sporty_girl,
    "kahoot_human_stem_student": build_stem_student,
    "kahoot_human_art_student":  build_art_student,
}
