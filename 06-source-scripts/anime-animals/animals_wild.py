"""
Wild & adorable chibi anime animals for the 12-Animal 3D Rigged & Animated Pack.

Exports:
  - WILD_SPECS:    list of 3 metadata dicts
  - WILD_BUILDERS: dict mapping animal id -> fn(mats, col, prefix=...)

All animals face -Y (becomes +Z in glTF/GLB), centered at X=0, lowest
paw/foot sole flush at Z = 0.000 in Idle, 100% bone-weighted, zero empty
materials, and Blender 5.1 Slotted-Action NLA animations (Idle, Walk, Sit, Happy).
"""

import math
from animal_core import (
    part_ellipsoid,
    part_capsule,
    part_cone,
    add_anime_face,
    create_quadruped_rig,
    create_biped_rig,
    animate_quadruped,
    animate_biped,
)


WILD_SPECS = [
    {
        "id": "anime_elephant",
        "name": "Cute Cambodian Baby Elephant",
        "nameKm": "ដំរីតូចកម្ពុជា",
        "category": "wild",
        "heightM": 0.52,
    },
    {
        "id": "anime_bear",
        "name": "Cute Anime Teddy Bear",
        "nameKm": "ខ្លាឃ្មុំតូច",
        "category": "wild",
        "heightM": 0.50,
    },
    {
        "id": "anime_frog",
        "name": "Cute Anime Matcha Frog",
        "nameKm": "កង្កែបតូច",
        "category": "wild",
        "heightM": 0.36,
    },
]


# ---------------------------------------------------------------------------
# 1. Cute Cambodian Baby Elephant (ដំរីតូចកម្ពុជា)
# ---------------------------------------------------------------------------
def build_anime_elephant(mats, col, prefix="Elephant"):
    body_z = 0.205
    head_pos = (0.0, -0.145, 0.360)
    head_radii = (0.160, 0.146, 0.144)
    leg_xy = {
        "FL": (0.076, -0.062),
        "FR": (-0.076, -0.062),
        "BL": (0.076, 0.100),
        "BR": (-0.076, 0.100),
    }
    leg_top_z = 0.160
    ear_pos_l = (0.138, -0.118, 0.388)
    tail_pos = (0.0, 0.160, 0.185)

    arm = create_quadruped_rig(
        prefix,
        col,
        body_z=body_z,
        head_pos=head_pos,
        leg_xy=leg_xy,
        leg_top_z=leg_top_z,
        ear_pos_l=ear_pos_l,
        tail_pos=tail_pos,
        has_trunk=True,
        trunk_end=(0.0, -0.34, 0.25),
    )

    # Plump pastel grey-lavender chibi body + soft neck overlap
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.024, body_z),
        (0.148, 0.168, 0.132),
        24,
        16,
        mats["fur_grey_lav"],
        "Body",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_NeckBridge",
        (0.0, -0.095, 0.270),
        (0.116, 0.096, 0.096),
        18,
        12,
        mats["fur_grey_lav"],
        "Body",
        arm,
        col,
    )
    # Soft subtle cream tummy patch underneath
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, 0.015, 0.140),
        (0.108, 0.125, 0.062),
        18,
        12,
        mats["fur_cream"],
        "Body",
        arm,
        col,
    )

    # Oversized adorable chibi head
    part_ellipsoid(
        f"{prefix}_Head",
        head_pos,
        head_radii,
        28,
        18,
        mats["fur_grey_lav"],
        "Head",
        arm,
        col,
    )

    # Big sparkling blue anime eyes & rosy blush cheeks (no separate nose/mouth)
    add_anime_face(
        prefix,
        arm,
        col,
        mats,
        head_pos,
        head_radii,
        iris_key="iris_blue",
        eye_sep=0.44,
        eye_z_off=0.14,
        eye_scale=1.18,
        nose_mat_key=None,
        has_mouth=False,
    )

    # Big floppy rounded elephant ears with soft pink inner cushions
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Ear.{side}"
        rot_ear = (0.06, sx * -0.12, sx * 0.32)
        # Solid root bridge into skull so ears never gap
        part_capsule(
            f"{prefix}_EarBridge_{side}",
            (sx * 0.122, -0.122, 0.382),
            (sx * 0.178, -0.110, 0.376),
            0.056,
            0.048,
            14,
            mats["fur_grey_lav"],
            bone,
            arm,
            col,
            scale_xy=(1.0, 0.52),
        )
        # Outer floppy ear disc
        part_ellipsoid(
            f"{prefix}_EarOuter_{side}",
            (sx * 0.215, -0.104, 0.378),
            (0.112, 0.028, 0.126),
            24,
            16,
            mats["fur_grey_lav"],
            bone,
            arm,
            col,
            rot_xyz=rot_ear,
        )
        # Soft pink inner ear cushion facing -Y
        part_ellipsoid(
            f"{prefix}_EarInner_{side}",
            (sx * 0.209, -0.119, 0.374),
            (0.084, 0.022, 0.094),
            20,
            14,
            mats["ear_pink"],
            bone,
            arm,
            col,
            rot_xyz=rot_ear,
        )

    # Cute curling upturned trunk (smooth overlapping spheres curving -Y then up!)
    trunk_segs = [
        ((0.0, -0.268, 0.315), (0.042, 0.046, 0.040)),
        ((0.0, -0.308, 0.288), (0.036, 0.038, 0.035)),
        ((0.0, -0.344, 0.262), (0.031, 0.034, 0.030)),
        ((0.0, -0.378, 0.260), (0.027, 0.029, 0.026)),
        ((0.0, -0.398, 0.288), (0.023, 0.024, 0.025)),
    ]
    for i, (ctr, rads) in enumerate(trunk_segs):
        part_ellipsoid(
            f"{prefix}_TrunkSeg_{i}",
            ctr,
            rads,
            18,
            12,
            mats["fur_grey_lav"],
            "Trunk",
            arm,
            col,
        )
    # Tiny soft pink inner nostril dimple at the upturned trunk tip
    part_ellipsoid(
        f"{prefix}_TrunkTipPink",
        (0.0, -0.400, 0.308),
        (0.014, 0.012, 0.008),
        12,
        8,
        mats["ear_pink"],
        "Trunk",
        arm,
        col,
    )

    # Two tiny stubby ivory baby tusks flanking the trunk base
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_cone(
            f"{prefix}_Tusk_{side}",
            (sx * 0.052, -0.262, 0.290),
            (sx * 0.072, -0.318, 0.296),
            0.017,
            0.005,
            14,
            mats["ivory_tusk"],
            "Head",
            arm,
            col,
        )

    # Tiny golden Khmer royal forehead ornament (diamond + subtle crown dots)
    # Surface at (x=0, z=0.448): dz=0.088 -> nz=0.611 -> y=-0.145-0.146*0.792=-0.261
    part_ellipsoid(
        f"{prefix}_ForeheadDiamond",
        (0.0, -0.261, 0.448),
        (0.018, 0.010, 0.024),
        4,
        2,
        mats["bell_gold"],
        "Head",
        arm,
        col,
        rot_xyz=(-0.64, 0.0, 0.0),
    )
    part_ellipsoid(
        f"{prefix}_ForeheadDotCtr",
        (0.0, -0.267, 0.448),
        (0.009, 0.006, 0.010),
        12,
        8,
        mats["bell_gold"],
        "Head",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_ForeheadDotTop",
        (0.0, -0.248, 0.472),
        (0.007, 0.006, 0.008),
        10,
        8,
        mats["bell_gold"],
        "Head",
        arm,
        col,
    )
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_ForeheadDot_{side}",
            (sx * 0.021, -0.258, 0.447),
            (0.006, 0.005, 0.007),
            10,
            8,
            mats["bell_gold"],
            "Head",
            arm,
            col,
        )

    # 4 chubby rounded legs with tiny cream toenail dots flattened at Z = 0.000
    for tag, (lx, ly) in leg_xy.items():
        bone = f"Leg.{tag}"
        part_capsule(
            f"{prefix}_LegCol_{tag}",
            (lx, ly, leg_top_z + 0.010),
            (lx, ly, 0.036),
            0.049,
            0.046,
            18,
            mats["fur_grey_lav"],
            bone,
            arm,
            col,
        )
        foot_y = ly - 0.004
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (lx, foot_y, 0.034),
            (0.050, 0.053, 0.040),
            18,
            12,
            mats["fur_grey_lav"],
            bone,
            arm,
            col,
            flatten_bottom_z=0.0,
        )
        # 3 tiny cream toenail dots around the front (-Y) edge
        for ni, ang_deg in enumerate((-34, 0, 34)):
            rad = math.radians(ang_deg)
            nx = lx + math.sin(rad) * 0.045
            ny = foot_y - math.cos(rad) * 0.048
            part_ellipsoid(
                f"{prefix}_Nail_{tag}_{ni}",
                (nx, ny, 0.018),
                (0.011, 0.009, 0.011),
                12,
                8,
                mats["fur_cream"],
                bone,
                arm,
                col,
            )

    # Cute stubby tufted tail
    part_capsule(
        f"{prefix}_TailShaft",
        (0.0, 0.158, 0.185),
        (0.0, 0.242, 0.136),
        0.016,
        0.011,
        12,
        mats["fur_grey_lav"],
        "Tail",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_TailTuft",
        (0.0, 0.250, 0.128),
        (0.020, 0.025, 0.020),
        14,
        10,
        mats["fur_dark"],
        "Tail",
        arm,
        col,
    )

    animate_quadruped(arm, sit_drop=0.055, is_elephant=True)
    return arm


# ---------------------------------------------------------------------------
# 2. Cute Anime Teddy Bear (ខ្លាឃ្មុំតូច)
# ---------------------------------------------------------------------------
def build_anime_bear(mats, col, prefix="Bear"):
    body_z = 0.172
    head_pos = (0.0, -0.005, 0.356)
    head_radii = (0.142, 0.126, 0.122)
    arm_pos_l = (0.112, -0.005, 0.238)
    leg_x = 0.068
    leg_top_z = 0.125
    ear_pos_l = (0.104, 0.002, 0.448)
    tail_pos = (0.0, 0.095, 0.118)

    arm = create_biped_rig(
        prefix,
        col,
        body_z=body_z,
        head_pos=head_pos,
        arm_pos_l=arm_pos_l,
        leg_x=leg_x,
        leg_top_z=leg_top_z,
        ear_pos_l=ear_pos_l,
        tail_pos=tail_pos,
    )

    # Chubby honey-caramel body + cream belly oval
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.0, body_z),
        (0.128, 0.112, 0.122),
        24,
        16,
        mats["fur_caramel"],
        "Body",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, -0.058, 0.165),
        (0.088, 0.066, 0.088),
        20,
        14,
        mats["fur_cream"],
        "Body",
        arm,
        col,
    )

    # Cute red collar ring & bowtie at neck (left loop + right loop + knot + ribbon tails)
    part_ellipsoid(
        f"{prefix}_CollarBand",
        (0.0, -0.006, 0.252),
        (0.096, 0.088, 0.020),
        22,
        10,
        mats["collar_red"],
        "Body",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_BowKnot",
        (0.0, -0.102, 0.252),
        (0.019, 0.016, 0.017),
        14,
        10,
        mats["collar_red"],
        "Body",
        arm,
        col,
    )
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_BowLoop_{side}",
            (sx * 0.038, -0.099, 0.253),
            (0.032, 0.016, 0.024),
            16,
            12,
            mats["collar_red"],
            "Body",
            arm,
            col,
            rot_xyz=(0.0, sx * -0.18, sx * 0.22),
        )
        part_ellipsoid(
            f"{prefix}_BowTail_{side}",
            (sx * 0.018, -0.100, 0.230),
            (0.011, 0.008, 0.023),
            12,
            8,
            mats["collar_red"],
            "Body",
            arm,
            col,
            rot_xyz=(0.0, sx * -0.34, 0.0),
        )

    # Big round chibi teddy head
    part_ellipsoid(
        f"{prefix}_Head",
        head_pos,
        head_radii,
        28,
        18,
        mats["fur_caramel"],
        "Head",
        arm,
        col,
    )

    # Soft cream muzzle oval sized so nose_dark & :3 smile sit crisply proud
    part_ellipsoid(
        f"{prefix}_Muzzle",
        (0.0, -0.095, 0.321),
        (0.052, 0.038, 0.036),
        20,
        14,
        mats["fur_cream"],
        "Head",
        arm,
        col,
    )

    # Sparkling brown anime eyes, rosy blush, dark nose & cute cat (:3) smile
    add_anime_face(
        prefix,
        arm,
        col,
        mats,
        head_pos,
        head_radii,
        iris_key="iris_brown",
        eye_scale=1.18,
        nose_mat_key="nose_dark",
        smile_style="cat",
        face_y_pad=0.012,
    )

    # Round puffy teddy ears with soft pink inner cushions
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Ear.{side}"
        part_ellipsoid(
            f"{prefix}_EarOuter_{side}",
            (sx * 0.112, 0.004, 0.456),
            (0.052, 0.032, 0.052),
            20,
            14,
            mats["fur_caramel"],
            bone,
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_EarInner_{side}",
            (sx * 0.112, -0.016, 0.455),
            (0.034, 0.020, 0.034),
            16,
            12,
            mats["ear_pink"],
            bone,
            arm,
            col,
        )

    # Plump teddy arms & legs flattened flush at Z = 0.000
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_capsule(
            f"{prefix}_Arm_{side}",
            (sx * 0.105, -0.005, 0.235),
            (sx * 0.142, -0.015, 0.118),
            0.044,
            0.038,
            16,
            mats["fur_caramel"],
            f"Arm.{side}",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_Shoulder_{side}",
            (sx * arm_pos_l[0], -0.005, arm_pos_l[2]),
            (0.044, 0.042, 0.044),
            16,
            12,
            mats["fur_caramel"],
            f"Arm.{side}",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_Hand_{side}",
            (sx * 0.145, -0.016, 0.112),
            (0.038, 0.038, 0.036),
            16,
            12,
            mats["fur_caramel"],
            f"Arm.{side}",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_HandPad_{side}",
            (sx * 0.136, -0.046, 0.108),
            (0.018, 0.010, 0.018),
            12,
            8,
            mats["ear_pink"],
            f"Arm.{side}",
            arm,
            col,
        )

        # Chubby leg + flattened rounded teddy foot at Z = 0.000
        part_capsule(
            f"{prefix}_LegCol_{side}",
            (sx * leg_x, 0.0, leg_top_z + 0.008),
            (sx * (leg_x + 0.002), -0.005, 0.042),
            0.046,
            0.044,
            16,
            mats["fur_caramel"],
            f"Leg.{side}",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{side}",
            (sx * (leg_x + 0.004), -0.022, 0.036),
            (0.048, 0.062, 0.042),
            18,
            12,
            mats["fur_caramel"],
            f"Leg.{side}",
            arm,
            col,
            flatten_bottom_z=0.0,
        )

    # Cute round puffy teddy tail
    part_ellipsoid(
        f"{prefix}_Tail",
        (0.0, 0.125, 0.118),
        (0.040, 0.038, 0.038),
        16,
        12,
        mats["fur_caramel"],
        "Tail",
        arm,
        col,
    )

    animate_biped(arm, sit_drop=0.052)
    return arm


# ---------------------------------------------------------------------------
# 3. Cute Anime Matcha Frog (កង្កែបតូច)
# ---------------------------------------------------------------------------
def build_anime_frog(mats, col, prefix="Frog"):
    body_z = 0.115
    head_pos = (0.0, -0.008, 0.215)
    head_radii = (0.146, 0.114, 0.084)
    arm_pos_l = (0.108, -0.015, 0.145)
    leg_x = 0.095
    leg_top_z = 0.088

    arm = create_biped_rig(
        prefix,
        col,
        body_z=body_z,
        head_pos=head_pos,
        arm_pos_l=arm_pos_l,
        leg_x=leg_x,
        leg_top_z=leg_top_z,
        ear_pos_l=None,
        tail_pos=None,
    )

    # Round plump matcha-green chibi body + big mint tummy oval
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.008, 0.110),
        (0.118, 0.104, 0.088),
        24,
        16,
        mats["fur_frog_green"],
        "Body",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, -0.056, 0.102),
        (0.086, 0.058, 0.070),
        20,
        14,
        mats["fur_mint_belly"],
        "Body",
        arm,
        col,
    )

    # Wide adorable frog head
    part_ellipsoid(
        f"{prefix}_Head",
        head_pos,
        head_radii,
        28,
        18,
        mats["fur_frog_green"],
        "Head",
        arm,
        col,
    )

    # Two big top-mounted dome eye bumps + giant glossy emerald anime eyes
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        dome_x = sx * 0.082
        dome_y = -0.032
        dome_z = 0.288
        part_ellipsoid(
            f"{prefix}_EyeDome_{side}",
            (dome_x, dome_y, dome_z),
            (0.054, 0.050, 0.052),
            20,
            14,
            mats["fur_frog_green"],
            "Head",
            arm,
            col,
        )

        # Giant glossy eye facing -Y on each dome
        ex = sx * 0.084
        ey = -0.083
        ez = 0.290
        ew = 0.035
        eh = 0.037
        ed = 0.011
        part_ellipsoid(
            f"{prefix}_EyeRim_{side}",
            (ex, ey + ed * 0.2, ez),
            (ew * 1.12, ed * 1.15, eh * 1.12),
            18,
            12,
            mats["eye_pupil"],
            "Head",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_Iris_{side}",
            (ex, ey - ed * 0.25, ez - eh * 0.05),
            (ew * 0.90, ed * 0.85, eh * 0.90),
            18,
            12,
            mats["iris_emerald"],
            "Head",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_Pupil_{side}",
            (ex, ey - ed * 0.62, ez - eh * 0.02),
            (ew * 0.56, ed * 0.68, eh * 0.60),
            16,
            10,
            mats["eye_pupil"],
            "Head",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_SparkBig_{side}",
            (ex - ew * 0.24, ey - ed * 1.06, ez + eh * 0.34),
            (ew * 0.32, ed * 0.44, eh * 0.30),
            12,
            8,
            mats["eye_catchlight"],
            "Head",
            arm,
            col,
        )
        part_ellipsoid(
            f"{prefix}_SparkSm_{side}",
            (ex + ew * 0.28, ey - ed * 0.98, ez - eh * 0.28),
            (ew * 0.15, ed * 0.34, eh * 0.14),
            10,
            8,
            mats["eye_catchlight"],
            "Head",
            arm,
            col,
        )

        # Rosy blush cheek ovals wrapping the wide frog cheeks
        part_ellipsoid(
            f"{prefix}_Blush_{side}",
            (sx * 0.095, -0.095, 0.207),
            (0.028, 0.009, 0.014),
            14,
            8,
            mats["blush_pink"],
            "Head",
            arm,
            col,
            rot_xyz=(0.0, 0.0, sx * 0.62),
        )

        # Tiny cute frog nostril dots on upper front snout
        part_ellipsoid(
            f"{prefix}_Nostril_{side}",
            (sx * 0.018, -0.113, 0.247),
            (0.005, 0.004, 0.004),
            10,
            8,
            mats["mouth_dark"],
            "Head",
            arm,
            col,
        )

    # Wide happy curved frog grin hugging the front -Y face
    smile_xs = (-0.088, -0.046, 0.0, 0.046, 0.088)
    smile_pts = []
    hx, hy, hz = head_pos
    rx, ry, rz = head_radii
    for x in smile_xs:
        z = 0.194 + 0.024 * (x / 0.088) ** 2
        nx = x / rx
        nz = (z - hz) / rz
        rem = max(0.05, 1.0 - nx * nx - nz * nz)
        y = hy - ry * math.sqrt(rem) - 0.004
        smile_pts.append((x, y, z))
    for i in range(len(smile_pts) - 1):
        part_capsule(
            f"{prefix}_SmileSeg_{i}",
            smile_pts[i],
            smile_pts[i + 1],
            0.006,
            0.006,
            10,
            mats["mouth_dark"],
            "Head",
            arm,
            col,
        )
    for tag, pt in [("L", smile_pts[-1]), ("R", smile_pts[0])]:
        part_ellipsoid(
            f"{prefix}_SmileCap_{tag}",
            pt,
            (0.006, 0.006, 0.006),
            10,
            8,
            mats["mouth_dark"],
            "Head",
            arm,
            col,
        )

    # Tiny cute leaf_green sprout stem + 2 little leaves perched on top of the head
    part_capsule(
        f"{prefix}_SproutStem",
        (0.0, -0.008, 0.285),
        (0.002, -0.006, 0.342),
        0.008,
        0.006,
        10,
        mats["leaf_green"],
        "Head",
        arm,
        col,
    )
    part_ellipsoid(
        f"{prefix}_SproutLeaf_L",
        (0.032, -0.008, 0.352),
        (0.032, 0.018, 0.007),
        14,
        8,
        mats["leaf_green"],
        "Head",
        arm,
        col,
        rot_xyz=(0.14, -0.42, 0.10),
    )
    part_ellipsoid(
        f"{prefix}_SproutLeaf_R",
        (-0.028, -0.008, 0.354),
        (0.029, 0.017, 0.007),
        14,
        8,
        mats["leaf_green"],
        "Head",
        arm,
        col,
        rot_xyz=(0.12, 0.48, -0.12),
    )

    # Cute stubby green arms + little splayed hands
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        arm_bone = f"Arm.{side}"
        part_capsule(
            f"{prefix}_Arm_{side}",
            (sx * 0.102, -0.012, 0.142),
            (sx * 0.138, -0.042, 0.068),
            0.028,
            0.022,
            14,
            mats["fur_frog_green"],
            arm_bone,
            arm,
            col,
        )
        palm = (sx * 0.142, -0.048, 0.064)
        part_ellipsoid(
            f"{prefix}_Hand_{side}",
            palm,
            (0.026, 0.024, 0.016),
            14,
            10,
            mats["fur_frog_green"],
            arm_bone,
            arm,
            col,
        )
        for fi, (dx, dy) in enumerate([(sx * 0.022, -0.020), (sx * 0.005, -0.028), (sx * -0.014, -0.020)]):
            part_ellipsoid(
                f"{prefix}_Finger_{side}_{fi}",
                (palm[0] + dx, palm[1] + dy, palm[2] - 0.002),
                (0.010, 0.013, 0.009),
                10,
                8,
                mats["fur_frog_green"],
                arm_bone,
                arm,
                col,
            )

        # Wide cute webbed frog haunch + splayed webbed foot flattened at Z = 0.000
        leg_bone = f"Leg.{side}"
        part_ellipsoid(
            f"{prefix}_Haunch_{side}",
            (sx * 0.098, 0.015, 0.068),
            (0.048, 0.064, 0.052),
            16,
            12,
            mats["fur_frog_green"],
            leg_bone,
            arm,
            col,
            rot_xyz=(0.25, 0.0, sx * 0.20),
            flatten_bottom_z=0.008,
        )
        foot_cx = sx * 0.108
        foot_cy = -0.046
        base_yaw = sx * 0.24
        part_ellipsoid(
            f"{prefix}_FootBase_{side}",
            (foot_cx, foot_cy, 0.016),
            (0.048, 0.054, 0.020),
            18,
            12,
            mats["fur_frog_green"],
            leg_bone,
            arm,
            col,
            rot_xyz=(0.0, 0.0, base_yaw),
            flatten_bottom_z=0.0,
        )
        for ti, ang_deg in enumerate((-28, 0, 28)):
            rad = base_yaw + math.radians(ang_deg)
            tx = foot_cx + math.sin(rad) * 0.054
            ty = foot_cy - math.cos(rad) * 0.054
            part_ellipsoid(
                f"{prefix}_Toe_{side}_{ti}",
                (tx, ty, 0.011),
                (0.015, 0.026, 0.013),
                12,
                8,
                mats["fur_frog_green"],
                leg_bone,
                arm,
                col,
                rot_xyz=(0.0, 0.0, rad),
                flatten_bottom_z=0.0,
            )

    animate_biped(arm, sit_drop=0.036, is_hopper=True)
    return arm


WILD_BUILDERS = {
    "anime_elephant": build_anime_elephant,
    "anime_bear": build_anime_bear,
    "anime_frog": build_anime_frog,
}
