"""
Cambodian school Kahoot!-style human classroom avatars (4 characters):
  1. kahoot_human_student_boy_kh    — Cambodian Schoolboy (សិស្សប្រុស)
  2. kahoot_human_student_girl_kh   — Cambodian Schoolgirl (សិស្សស្រី)
  3. kahoot_human_teacher_man_kh    — Cambodian Male Teacher (គ្រូប្រុស)
  4. kahoot_human_teacher_woman_kh  — Cambodian Female Teacher (គ្រូស្រី)

Clean v3.0 Kahoot! chibi-bean aesthetic (~0.48–0.51 m tall, grounded at Z=0.000,
facing -Y, ZERO hair blocking eyes, ZERO sclera rings/lashes/eyebrows/blush).
"""

import math
from human_core import (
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


CAMBODIA_SPECS = [
    {
        "id": "kahoot_human_student_boy_kh",
        "name": "Cambodian Schoolboy",
        "nameKm": "សិស្សប្រុស",
        "category": "cambodia",
    },
    {
        "id": "kahoot_human_student_girl_kh",
        "name": "Cambodian Schoolgirl",
        "nameKm": "សិស្សស្រី",
        "category": "cambodia",
    },
    {
        "id": "kahoot_human_teacher_man_kh",
        "name": "Cambodian Male Teacher",
        "nameKm": "គ្រូប្រុស",
        "category": "cambodia",
    },
    {
        "id": "kahoot_human_teacher_woman_kh",
        "name": "Cambodian Female Teacher",
        "nameKm": "គ្រូស្រី",
        "category": "cambodia",
    },
]


# ---------------------------------------------------------------------------
# Torso Surface Helpers (matches build_human_base torso ellipsoid)
#   center = (0, 0, 0.178), radii = (0.098, 0.078, 0.078)
# ---------------------------------------------------------------------------
def _torso_front_y(x, z, pad=0.002):
    nx = max(-0.92, min(0.92, x / 0.098))
    nz = max(-0.92, min(0.92, (z - 0.178) / 0.078))
    return -0.078 * math.sqrt(max(0.04, 1.0 - nx * nx - nz * nz)) - pad


def _torso_back_y(x, z, pad=0.002):
    nx = max(-0.92, min(0.92, x / 0.098))
    nz = max(-0.92, min(0.92, (z - 0.178) / 0.078))
    return 0.078 * math.sqrt(max(0.04, 1.0 - nx * nx - nz * nz)) + pad


def _add_folded_collar(prefix, arm, col, mats, mat_key="shirt_white"):
    """Crisp neat school/teacher folded collar hugging the neck and upper chest."""
    mat = mats[mat_key]
    part_ring_torus(
        f"{prefix}_CollarBand",
        (0.0, 0.0, 0.242),
        major_rx=0.049, major_ry=0.045, minor_r=0.010, minor_rz=0.010,
        seg_u=28, seg_v=12, mat=mat, bone="Body", arm=arm, col=col,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        fx = sx * 0.029
        fz = 0.233
        fy = _torso_front_y(fx, fz, pad=0.004)
        part_box(
            f"{prefix}_CollarFlap_{tag}",
            size_xyz=(0.036, 0.010, 0.020),
            center_xyz=(fx, fy, fz),
            bevel_w=0.003, segs=2, mat=mat, bone="Body", arm=arm, col=col,
            rot_xyz=(0.48, sx * -0.34, sx * 0.30),
        )


def _add_front_buttons(prefix, arm, col, mats, mat_key="cream", zs=(0.205, 0.180, 0.156)):
    for idx, z in enumerate(zs):
        part_ellipsoid(
            f"{prefix}_Btn_{idx}",
            (0.0, _torso_front_y(0.0, z, pad=0.0015), z),
            (0.0042, 0.0028, 0.0042),
            10, 8, mats[mat_key], "Body", arm, col,
        )


# ---------------------------------------------------------------------------
# 1. Cambodian Schoolboy (សិស្សប្រុស)
# ---------------------------------------------------------------------------
def build_student_boy_kh(mats, col, prefix="kahoot_human_student_boy_kh"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_kh_light",
        shirt_key="shirt_white",
        pants_key="navy_uniform",
        shoe_key="shoe_white",
        skirt_mode=False,
    )
    add_human_kahoot_face(
        prefix, arm, col, mats, head_ctr, head_r,
        skin_key="skin_kh_light",
        eye_sep=0.35, eye_z_off=0.01, eye_scale=1.0,
        smile_width=0.17, smile_curve=0.028,
    )

    hair = mats["hair_black"]
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, hair, "Head", arm, col,
        back_drop=0.34, front_lift=0.36, pad=0.013,
    )
    # Neat side-swept top bangs strictly ABOVE z=0.39 (zero obstruction of eyes)
    part_lofted_tube(
        f"{prefix}_HairSweepMain",
        [
            (-0.072, -0.076, 0.422, 0.020),
            (-0.022, -0.095, 0.434, 0.025),
            (0.036, -0.088, 0.436, 0.022),
            (0.084, -0.062, 0.424, 0.015),
        ],
        segs=14, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
    )
    part_lofted_tube(
        f"{prefix}_HairSweepTop",
        [
            (-0.045, -0.042, 0.462, 0.022),
            (0.008, -0.070, 0.468, 0.024),
            (0.056, -0.056, 0.452, 0.016),
        ],
        segs=12, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
    )
    part_lofted_tube(
        f"{prefix}_HairSideWave",
        [
            (-0.088, -0.056, 0.412, 0.016),
            (-0.114, -0.032, 0.402, 0.015),
            (-0.122, -0.004, 0.392, 0.011),
        ],
        segs=12, mat=hair, bone="Head", arm=arm, col=col, subdiv=2,
    )
    # Tidy sideburns tucked cleanly above the ears
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Sideburn_{tag}",
            (sx * 0.121, 0.006, 0.382), (0.013, 0.020, 0.026),
            12, 10, hair, "Head", arm, col,
        )

    # Crisp folded white collar + subtle shirt buttons
    _add_folded_collar(prefix, arm, col, mats, mat_key="shirt_white")
    _add_front_buttons(prefix, arm, col, mats, mat_key="cream")

    # Neat navy school pocket badge + tiny red lapel pin dot (character's left = +X)
    px, pz = 0.040, 0.198
    py = _torso_front_y(px, pz, pad=0.002)
    part_box(
        f"{prefix}_PocketBadge",
        size_xyz=(0.030, 0.009, 0.028),
        center_xyz=(px, py, pz),
        bevel_w=0.003, segs=2, mat=mats["navy_uniform"], bone="Body", arm=arm, col=col,
        rot_xyz=(-0.22, 0.0, 0.32),
    )
    part_ellipsoid(
        f"{prefix}_LapelDot",
        (px + 0.002, py - 0.0055, pz + 0.005),
        (0.0058, 0.0034, 0.0058),
        12, 10, mats["accent_red"], "Body", arm, col,
    )

    # Neat navy waist belt + small gold buckle
    part_ring_torus(
        f"{prefix}_WaistBelt",
        (0.0, 0.0, 0.145),
        major_rx=0.088, major_ry=0.072, minor_r=0.0075, minor_rz=0.0085,
        seg_u=32, seg_v=10, mat=mats["navy_uniform"], bone="Body", arm=arm, col=col,
    )
    part_box(
        f"{prefix}_BeltBuckle",
        size_xyz=(0.022, 0.009, 0.015),
        center_xyz=(0.0, -0.078, 0.145),
        bevel_w=0.002, segs=2, mat=mats["gold"], bone="Body", arm=arm, col=col,
    )

    # Cute slim rounded backpack + curved shoulder straps hugging torso
    bp_mat = mats["backpack_brown"]
    part_box(
        f"{prefix}_BackpackBody",
        size_xyz=(0.118, 0.056, 0.118),
        center_xyz=(0.0, 0.092, 0.184),
        bevel_w=0.018, segs=4, mat=bp_mat, bone="Body", arm=arm, col=col,
        rot_xyz=(-0.08, 0.0, 0.0),
    )
    part_box(
        f"{prefix}_BackpackPocket",
        size_xyz=(0.088, 0.028, 0.058),
        center_xyz=(0.0, 0.118, 0.166),
        bevel_w=0.010, segs=3, mat=bp_mat, bone="Body", arm=arm, col=col,
        rot_xyz=(-0.08, 0.0, 0.0),
    )
    part_box(
        f"{prefix}_BackpackZip",
        size_xyz=(0.068, 0.007, 0.007),
        center_xyz=(0.0, 0.130, 0.188),
        bevel_w=0.002, segs=2, mat=mats["gold"], bone="Body", arm=arm, col=col,
    )
    part_lofted_tube(
        f"{prefix}_BackpackHandle",
        [
            (-0.024, 0.082, 0.236, 0.006),
            (-0.014, 0.082, 0.258, 0.006),
            (0.014, 0.082, 0.258, 0.006),
            (0.024, 0.082, 0.236, 0.006),
        ],
        segs=10, mat=bp_mat, bone="Body", arm=arm, col=col, subdiv=2,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_BackpackStrap_{tag}",
            [
                (sx * 0.044, 0.072, 0.228, 0.0085),
                (sx * 0.054, 0.022, 0.238, 0.0085),
                (sx * 0.058, _torso_front_y(sx * 0.058, 0.214, pad=0.004), 0.214, 0.0085),
                (sx * 0.060, _torso_front_y(sx * 0.060, 0.172, pad=0.005), 0.172, 0.0080),
                (sx * 0.056, _torso_back_y(sx * 0.056, 0.146, pad=0.003), 0.146, 0.0080),
            ],
            segs=10, mat=bp_mat, bone="Body", arm=arm, col=col,
            scale_x=1.25, scale_y=0.58, subdiv=3,
        )

    animate_human(arm, sit_drop=0.056)
    return arm


# ---------------------------------------------------------------------------
# 2. Cambodian Schoolgirl (សិស្សស្រី)
# ---------------------------------------------------------------------------
def build_student_girl_kh(mats, col, prefix="kahoot_human_student_girl_kh"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_kh_light",
        shirt_key="shirt_white",
        pants_key="navy_uniform",
        shoe_key="shoe_dark",
        skirt_mode=True,
        skirt_mat_key="navy_uniform",
        skirt_pleats=0.04,
    )
    add_human_kahoot_face(
        prefix, arm, col, mats, head_ctr, head_r,
        skin_key="skin_kh_light",
        eye_sep=0.35, eye_z_off=0.01, eye_scale=1.02,
        smile_width=0.16, smile_curve=0.030,
    )

    hair = mats["hair_black"]
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, hair, "Head", arm, col,
        back_drop=0.48, front_lift=0.38, pad=0.013,
    )
    # High neat bob bangs strictly ABOVE z=0.395 (never touches eyes)
    part_lofted_tube(
        f"{prefix}_BobBangs",
        [
            (-0.088, -0.072, 0.416, 0.018),
            (-0.034, -0.098, 0.422, 0.022),
            (0.034, -0.098, 0.422, 0.022),
            (0.088, -0.072, 0.416, 0.018),
        ],
        segs=14, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
    )
    # Smooth side bob curves hugging cheeks cleanly outside eyes
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_BobSide_{tag}",
            [
                (sx * 0.118, 0.026, 0.402, 0.026),
                (sx * 0.136, 0.012, 0.350, 0.028),
                (sx * 0.132, 0.000, 0.306, 0.026),
                (sx * 0.114, -0.008, 0.284, 0.020),
            ],
            segs=14, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
        )
    # Smooth rounded bob back hem volume
    part_lofted_tube(
        f"{prefix}_BobBackHem",
        [
            (-0.114, 0.036, 0.288, 0.024),
            (-0.068, 0.104, 0.286, 0.028),
            (0.000, 0.122, 0.284, 0.030),
            (0.068, 0.104, 0.286, 0.028),
            (0.114, 0.036, 0.288, 0.024),
        ],
        segs=14, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
    )

    # Cute navy hair ribbon bow on upper-left crown (character's left = +X)
    navy = mats["navy_uniform"]
    bx, by, bz = 0.072, -0.030, 0.452
    part_ellipsoid(
        f"{prefix}_BowCenter", (bx, by, bz), (0.012, 0.011, 0.011),
        14, 10, navy, "Head", arm, col, rot_xyz=(0.20, 0.45, -0.25),
    )
    for tag, sx in [("A", -1.0), ("B", 1.0)]:
        part_ellipsoid(
            f"{prefix}_BowLoop_{tag}",
            (bx + sx * 0.024, by + sx * 0.008, bz + sx * -0.010),
            (0.022, 0.011, 0.014),
            16, 12, navy, "Head", arm, col,
            rot_xyz=(0.22, 0.42 + sx * -0.24, -0.24),
        )
        part_lofted_tube(
            f"{prefix}_BowTail_{tag}",
            [
                (bx + sx * 0.005, by + 0.004, bz - 0.006, 0.0055),
                (bx + sx * 0.015, by + 0.012, bz - 0.028, 0.0048),
            ],
            segs=8, mat=navy, bone="Head", arm=arm, col=col,
            scale_x=1.45, scale_y=0.42, subdiv=2,
        )

    # Neat folded collar + tiny navy sailor bow tie on chest
    _add_folded_collar(prefix, arm, col, mats, mat_key="shirt_white")
    tz = 0.220
    ty = _torso_front_y(0.0, tz, pad=0.006)
    part_ellipsoid(
        f"{prefix}_TieKnot", (0.0, ty, tz), (0.009, 0.007, 0.008),
        12, 10, navy, "Body", arm, col,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_TieWing_{tag}",
            (sx * 0.018, ty + 0.003, tz - 0.001),
            (0.015, 0.0055, 0.0085),
            14, 10, navy, "Body", arm, col,
            rot_xyz=(-0.22, sx * 0.14, sx * 0.22),
        )
        part_lofted_tube(
            f"{prefix}_TieRibbon_{tag}",
            [
                (sx * 0.004, ty + 0.002, tz - 0.006, 0.0052),
                (sx * 0.012, _torso_front_y(sx * 0.012, tz - 0.030, pad=0.004), tz - 0.030, 0.0060),
            ],
            segs=8, mat=navy, bone="Body", arm=arm, col=col,
            scale_x=1.35, scale_y=0.42, subdiv=2,
        )

    # Clean navy skirt waistband
    part_ring_torus(
        f"{prefix}_SkirtBand",
        (0.0, 0.0, 0.142),
        major_rx=0.087, major_ry=0.071, minor_r=0.008, minor_rz=0.009,
        seg_u=32, seg_v=10, mat=navy, bone="Body", arm=arm, col=col,
    )

    # Cute white ankle socks + cuff bands above dark shoes
    white = mats["shirt_white"]
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Sock_{tag}",
            [
                (sx * 0.048, 0.0, 0.048, 0.0305),
                (sx * 0.048, 0.0, 0.024, 0.0285),
            ],
            segs=16, mat=white, bone=f"Leg.{tag}", arm=arm, col=col, subdiv=2,
        )
        part_ring_torus(
            f"{prefix}_SockBand_{tag}",
            (sx * 0.048, 0.0, 0.050),
            major_rx=0.0295, major_ry=0.0295, minor_r=0.0058, minor_rz=0.0065,
            seg_u=24, seg_v=10, mat=white, bone=f"Leg.{tag}", arm=arm, col=col,
        )

    animate_human(arm, sit_drop=0.056)
    return arm


# ---------------------------------------------------------------------------
# 3. Cambodian Male Teacher (គ្រូប្រុស)
# ---------------------------------------------------------------------------
def build_teacher_man_kh(mats, col, prefix="kahoot_human_teacher_man_kh"):
    arm = create_human_rig(prefix, col)
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_kh_warm",
        shirt_key="shirt_sky",
        pants_key="charcoal_pants",
        shoe_key="shoe_dark",
        skirt_mode=False,
    )
    add_human_kahoot_face(
        prefix, arm, col, mats, head_ctr, head_r,
        skin_key="skin_kh_warm",
        eye_sep=0.35, eye_z_off=0.01, eye_scale=0.98,
        smile_width=0.17, smile_curve=0.026,
    )
    # Sleek slim rectangular glasses cleanly framing eyes
    part_glasses(
        prefix, arm, col, mats, head_ctr, head_r,
        eye_sep=0.35, eye_z_off=0.01, shape="rect",
    )

    hair = mats["hair_black"]
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, hair, "Head", arm, col,
        back_drop=0.34, front_lift=0.38, pad=0.013,
    )
    # Clean side-part wave strictly above forehead (z >= 0.402)
    part_lofted_tube(
        f"{prefix}_HairPartWaveMain",
        [
            (0.052, -0.082, 0.424, 0.017),
            (0.010, -0.095, 0.436, 0.024),
            (-0.046, -0.088, 0.432, 0.023),
            (-0.090, -0.062, 0.418, 0.016),
        ],
        segs=14, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
    )
    part_lofted_tube(
        f"{prefix}_HairPartWaveSide",
        [
            (0.066, -0.072, 0.420, 0.015),
            (0.098, -0.050, 0.412, 0.014),
            (0.118, -0.020, 0.400, 0.012),
        ],
        segs=12, mat=hair, bone="Head", arm=arm, col=col, subdiv=2,
    )
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Sideburn_{tag}",
            (sx * 0.121, 0.006, 0.382), (0.013, 0.020, 0.026),
            12, 10, hair, "Head", arm, col,
        )

    # Crisp sky-blue folded shirt collar + neat kahoot_blue tie
    _add_folded_collar(prefix, arm, col, mats, mat_key="shirt_sky")
    tie_mat = mats["kahoot_blue"]
    part_ellipsoid(
        f"{prefix}_TieKnot",
        (0.0, _torso_front_y(0.0, 0.228, pad=0.008), 0.228),
        (0.012, 0.009, 0.010), 14, 10, tie_mat, "Body", arm, col,
    )
    part_lofted_tube(
        f"{prefix}_TieBlade",
        [
            (0.0, _torso_front_y(0.0, 0.218, pad=0.006), 0.218, 0.0085),
            (0.0, _torso_front_y(0.0, 0.188, pad=0.006), 0.188, 0.0110),
            (0.0, _torso_front_y(0.0, 0.158, pad=0.006), 0.158, 0.0130),
            (0.0, _torso_front_y(0.0, 0.145, pad=0.005), 0.145, 0.0040),
        ],
        segs=12, mat=tie_mat, bone="Body", arm=arm, col=col,
        scale_x=1.55, scale_y=0.45, subdiv=3,
    )

    # Dark belt + subtle gold buckle
    part_ring_torus(
        f"{prefix}_WaistBelt",
        (0.0, 0.0, 0.144),
        major_rx=0.088, major_ry=0.072, minor_r=0.0075, minor_rz=0.0085,
        seg_u=32, seg_v=10, mat=mats["shoe_dark"], bone="Body", arm=arm, col=col,
    )
    part_box(
        f"{prefix}_BeltBuckle",
        size_xyz=(0.022, 0.009, 0.015),
        center_xyz=(0.0, -0.078, 0.144),
        bevel_w=0.002, segs=2, mat=mats["gold"], bone="Body", arm=arm, col=col,
    )

    # Left shirt pocket + tiny gold pen & badge
    px, pz = 0.043, 0.194
    py = _torso_front_y(px, pz, pad=0.002)
    part_box(
        f"{prefix}_ShirtPocket",
        size_xyz=(0.030, 0.007, 0.026),
        center_xyz=(px, py, pz),
        bevel_w=0.002, segs=2, mat=mats["shirt_sky"], bone="Body", arm=arm, col=col,
        rot_xyz=(-0.18, 0.0, 0.34),
    )
    part_lofted_tube(
        f"{prefix}_PocketPen",
        [
            (px + 0.006, py - 0.002, pz + 0.006, 0.0032),
            (px + 0.007, _torso_front_y(px + 0.007, pz + 0.024, pad=0.005), pz + 0.024, 0.0032),
        ],
        segs=8, mat=mats["gold"], bone="Body", arm=arm, col=col, subdiv=2,
    )
    part_ellipsoid(
        f"{prefix}_PocketBadge",
        (px - 0.006, py - 0.0045, pz + 0.003),
        (0.0048, 0.0028, 0.0048),
        10, 8, mats["gold"], "Body", arm, col,
    )

    animate_human(arm, sit_drop=0.056)
    return arm


# ---------------------------------------------------------------------------
# 4. Cambodian Female Teacher (គ្រូស្រី)
# ---------------------------------------------------------------------------
def build_teacher_woman_kh(mats, col, prefix="kahoot_human_teacher_woman_kh"):
    arm = create_human_rig(
        prefix, col, has_hair_tail=True, tail_pos=(0.0, 0.125, 0.345),
    )
    head_ctr, head_r = build_human_base(
        prefix, arm, col, mats,
        skin_key="skin_kh_warm",
        shirt_key="kh_blouse_gold",
        pants_key="sampot_maroon",
        shoe_key="shoe_dark",
        skirt_mode=True,
        skirt_mat_key="sampot_maroon",
        skirt_pleats=0.015,
    )
    add_human_kahoot_face(
        prefix, arm, col, mats, head_ctr, head_r,
        skin_key="skin_kh_warm",
        eye_sep=0.35, eye_z_off=0.01, eye_scale=1.0,
        smile_width=0.16, smile_curve=0.030,
    )

    hair = mats["hair_black"]
    gold = mats["gold"]
    part_hair_cap(
        f"{prefix}_HairCap", head_ctr, head_r, hair, "Head", arm, col,
        back_drop=0.40, front_lift=0.39, pad=0.013,
    )
    # Sleek center-parted temple sweeps strictly above forehead/eyes
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_HairSweep_{tag}",
            [
                (sx * 0.012, -0.095, 0.436, 0.016),
                (sx * 0.068, -0.082, 0.422, 0.019),
                (sx * 0.114, -0.036, 0.398, 0.018),
                (sx * 0.124, 0.022, 0.376, 0.016),
            ],
            segs=12, mat=hair, bone="Head", arm=arm, col=col, subdiv=3,
        )

    # Plump round low hair bun bound to HairTail + gold hairband + hairpin & pearl
    part_ellipsoid(
        f"{prefix}_HairBun",
        (0.0, 0.150, 0.345), (0.056, 0.048, 0.052),
        24, 18, hair, "HairTail", arm, col,
    )
    part_ring_torus(
        f"{prefix}_HairBunBand",
        (0.0, 0.124, 0.345),
        major_rx=0.044, major_ry=0.042, minor_r=0.0055, minor_rz=0.0055,
        seg_u=28, seg_v=10, mat=gold, bone="HairTail", arm=arm, col=col,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0),
    )
    # Sleek diagonal gold hairpin rod + pearl end peeking cleanly at upper-left
    part_lofted_tube(
        f"{prefix}_HairPinRod",
        [
            (-0.058, 0.146, 0.312, 0.0038),
            (0.000, 0.156, 0.348, 0.0040),
            (0.064, 0.150, 0.392, 0.0042),
        ],
        segs=10, mat=gold, bone="HairTail", arm=arm, col=col, subdiv=2,
    )
    part_ellipsoid(
        f"{prefix}_HairPinPearl",
        (0.068, 0.149, 0.395), (0.011, 0.011, 0.011),
        14, 10, mats["cream"], "HairTail", arm, col,
    )

    # Tiny refined gold stud earrings
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Earring_{tag}",
            (sx * 0.138, 0.0, 0.324), (0.006, 0.006, 0.006),
            10, 8, gold, "Head", arm, col,
        )

    # Traditional Khmer blouse Mandarin collar + delicate gold neckline clasp
    part_ring_torus(
        f"{prefix}_MandarinCollar",
        (0.0, 0.0, 0.244),
        major_rx=0.048, major_ry=0.045, minor_r=0.009, minor_rz=0.010,
        seg_u=28, seg_v=12, mat=mats["kh_blouse_gold"], bone="Body", arm=arm, col=col,
    )
    part_ring_torus(
        f"{prefix}_CollarGoldTrim",
        (0.0, 0.0, 0.236),
        major_rx=0.052, major_ry=0.048, minor_r=0.0035, minor_rz=0.0038,
        seg_u=28, seg_v=10, mat=gold, bone="Body", arm=arm, col=col,
    )
    part_ellipsoid(
        f"{prefix}_BlouseBrooch",
        (0.0, _torso_front_y(0.0, 0.228, pad=0.004), 0.228),
        (0.0075, 0.0045, 0.0075), 12, 10, gold, "Body", arm, col,
    )

    # Gold sash waist trim (z=0.140) + front clasp accent
    part_ring_torus(
        f"{prefix}_SampotWaistTrim",
        (0.0, 0.0, 0.140),
        major_rx=0.089, major_ry=0.072, minor_r=0.0075, minor_rz=0.0095,
        seg_u=36, seg_v=12, mat=gold, bone="Body", arm=arm, col=col,
    )
    part_box(
        f"{prefix}_SashClasp",
        size_xyz=(0.022, 0.010, 0.015),
        center_xyz=(0.0, -0.078, 0.140),
        bevel_w=0.003, segs=2, mat=gold, bone="Body", arm=arm, col=col,
    )

    # Subtle gold hem torus trim along bottom of sampot skirt (z=0.062)
    part_ring_torus(
        f"{prefix}_SampotHemTrim",
        (0.0, 0.0, 0.062),
        major_rx=0.1165, major_ry=0.093, minor_r=0.0055, minor_rz=0.0075,
        seg_u=40, seg_v=10, mat=gold, bone="Body", arm=arm, col=col,
    )

    animate_human(arm, sit_drop=0.056)
    return arm


CAMBODIA_BUILDERS = {
    "kahoot_human_student_boy_kh": build_student_boy_kh,
    "kahoot_human_student_girl_kh": build_student_girl_kh,
    "kahoot_human_teacher_man_kh": build_teacher_man_kh,
    "kahoot_human_teacher_woman_kh": build_teacher_woman_kh,
}
