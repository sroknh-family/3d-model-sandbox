"""
Kawaii anime chibi animal builders for Blender 5.1.2:
  - anime_panda     (Cute Anime Baby Panda, biped rig)
  - anime_fox       (Cute Anime Kitsune Fox, quadruped rig)
  - anime_capybara  (Cute Anime Capybara with Yuzu, quadruped rig)

All animals face -Y, centered at X = 0, lowest paw/foot sole FLUSH at Z = 0.000
in Idle, 100% bone-weighted via animal_core helpers, and animated with
Idle / Walk / Sit / Happy slotted-action NLA clips.
"""

import math
from animal_core import (
    add_anime_face,
    animate_biped,
    animate_quadruped,
    create_biped_rig,
    create_quadruped_rig,
    part_box,
    part_capsule,
    part_cone,
    part_ellipsoid,
)


def _surface_y(hy, ry, dx, rx, dz, rz):
    nx = max(-0.92, min(0.92, dx / max(rx, 1e-4)))
    nz = max(-0.92, min(0.92, dz / max(rz, 1e-4)))
    rem = max(0.05, 1.0 - nx * nx - nz * nz)
    return hy - ry * math.sqrt(rem)


# ---------------------------------------------------------------------------
# 1. Cute Anime Baby Panda (~0.48 m tall, biped)
# ---------------------------------------------------------------------------
def build_anime_panda(mats, col, prefix="AnimePanda"):
    arm = create_biped_rig(
        name=prefix,
        col=col,
        body_z=0.145,
        head_pos=(0.0, -0.012, 0.295),
        arm_pos_l=(0.104, -0.008, 0.202),
        leg_x=0.058,
        leg_top_z=0.105,
        ear_pos_l=(0.095, 0.012, 0.402),
        tail_pos=(0.0, 0.095, 0.095),
    )

    # Round plush white body & slightly rounder tummy puff
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.005, 0.148),
        (0.112, 0.100, 0.096),
        28, 20, mats["fur_white"], "Body", arm, col,
    )
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, -0.024, 0.128),
        (0.088, 0.082, 0.072),
        24, 16, mats["fur_white"], "Body", arm, col,
    )

    # Classic panda black shoulder/chest wrap (bolero band)
    part_ellipsoid(
        f"{prefix}_ShoulderWrap",
        (0.0, 0.006, 0.204),
        (0.116, 0.099, 0.044),
        28, 16, mats["fur_dark"], "Body", arm, col,
    )

    # Tiny fluffy white tail
    part_ellipsoid(
        f"{prefix}_Tail",
        (0.0, 0.104, 0.096),
        (0.036, 0.036, 0.034),
        16, 12, mats["fur_white"], "Tail", arm, col,
    )

    # Chunky black arms + cute paws with soft pink palm pads
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Shoulder_{side}",
            (sx * 0.100, -0.008, 0.200),
            (0.042, 0.040, 0.042),
            16, 12, mats["fur_dark"], f"Arm.{side}", arm, col,
        )
        part_capsule(
            f"{prefix}_ArmUpper_{side}",
            (sx * 0.100, -0.008, 0.200),
            (sx * 0.128, -0.032, 0.118),
            0.040, 0.036, 18, mats["fur_dark"], f"Arm.{side}", arm, col, cap_ends=False,
        )
        part_ellipsoid(
            f"{prefix}_Paw_{side}",
            (sx * 0.130, -0.036, 0.112),
            (0.038, 0.040, 0.036),
            18, 12, mats["fur_dark"], f"Arm.{side}", arm, col,
        )
        part_ellipsoid(
            f"{prefix}_PalmPad_{side}",
            (sx * 0.128, -0.068, 0.106),
            (0.014, 0.009, 0.013),
            12, 8, mats["ear_pink"], f"Arm.{side}", arm, col,
        )

    # Chunky black legs + feet flattened flush at Z = 0.000 + toe-pad blush
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_capsule(
            f"{prefix}_LegUpper_{side}",
            (sx * 0.058, 0.002, 0.108),
            (sx * 0.062, -0.008, 0.038),
            0.046, 0.042, 18, mats["fur_dark"], f"Leg.{side}", arm, col,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{side}",
            (sx * 0.064, -0.026, 0.030),
            (0.045, 0.056, 0.034),
            20, 14, mats["fur_dark"], f"Leg.{side}", arm, col,
            flatten_bottom_z=0.000,
        )
        # Main pink sole pad (visible during Sit) + 3 tiny toe beans
        part_ellipsoid(
            f"{prefix}_SolePad_{side}",
            (sx * 0.064, -0.026, 0.005),
            (0.020, 0.018, 0.006),
            12, 8, mats["ear_pink"], f"Leg.{side}", arm, col,
            flatten_bottom_z=0.000,
        )
        for idx, (dx, dy) in enumerate([(-0.017, -0.046), (0.0, -0.052), (0.017, -0.046)]):
            part_ellipsoid(
                f"{prefix}_ToeBean_{side}_{idx}",
                (sx * 0.064 + dx, dy, 0.004),
                (0.008, 0.007, 0.005),
                10, 8, mats["ear_pink"], f"Leg.{side}", arm, col,
                flatten_bottom_z=0.000,
            )

    # Big round chibi white head + soft cheek puffs
    head_ctr = (0.0, -0.016, 0.320)
    head_radii = (0.145, 0.130, 0.125)
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr, head_radii,
        32, 22, mats["fur_white"], "Head", arm, col,
    )
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_CheekPuff_{side}",
            (sx * 0.098, -0.024, 0.278),
            (0.056, 0.052, 0.048),
            18, 12, mats["fur_white"], "Head", arm, col,
        )

    # Round puffy dark ears (top Z ≈ 0.474 m)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Ear_{side}",
            (sx * 0.106, 0.010, 0.428),
            (0.046, 0.032, 0.044),
            20, 14, mats["fur_dark"], f"Ear.{side}", arm, col,
            rot_xyz=(0.06, sx * 0.20, 0.0),
        )

    # Slightly tilted oval dark eye patches positioned BEHIND the sparkling blue eyes
    hx, hy, hz = head_ctr
    rx, ry, rz = head_radii
    eye_sep = 0.40
    eye_z_off = 0.05
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z_off
        head_y = _surface_y(hy, ry, ex - hx, rx, ez - hz, rz)
        # Hug cheek contour: rot_z = sx * 0.37, gentle outer droop: rot_y = sx * 0.24
        part_ellipsoid(
            f"{prefix}_EyePatch_{side}",
            (ex + sx * 0.002, head_y + 0.006, ez + 0.006),
            (0.047, 0.013, 0.042),
            20, 14, mats["fur_dark"], "Head", arm, col,
            rot_xyz=(0.04, sx * 0.24, sx * 0.37),
        )

    # Sparkling blue anime eyes sitting cleanly IN FRONT of the dark patches
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_blue",
        eye_sep=eye_sep,
        eye_z_off=eye_z_off,
        eye_scale=1.08,
        nose_mat_key="nose_dark",
        has_mouth=True,
        has_blush=True,
        face_y_pad=0.015,
        smile_style="cat",
    )

    animate_biped(arm, sit_drop=0.052)
    return arm


# ---------------------------------------------------------------------------
# 2. Cute Anime Kitsune Fox (~0.48 m tall, quadruped)
# ---------------------------------------------------------------------------
def build_anime_fox(mats, col, prefix="AnimeFox"):
    arm = create_quadruped_rig(
        name=prefix,
        col=col,
        body_z=0.145,
        head_pos=(0.0, -0.105, 0.242),
        leg_xy={
            "FL": (0.055, -0.082),
            "FR": (-0.055, -0.082),
            "BL": (0.056, 0.084),
            "BR": (-0.056, 0.084),
        },
        leg_top_z=0.122,
        ear_pos_l=(0.072, -0.102, 0.348),
        tail_pos=(0.0, 0.122, 0.148),
    )

    # Warm vibrant orange slender-plump chibi body
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.0, 0.152),
        (0.092, 0.138, 0.080),
        28, 20, mats["fur_orange"], "Body", arm, col,
    )

    # Soft cream chest fluff bib + downward tuft
    part_ellipsoid(
        f"{prefix}_ChestFluff",
        (0.0, -0.096, 0.158),
        (0.076, 0.068, 0.072),
        22, 16, mats["fur_cream"], "Body", arm, col,
    )
    part_cone(
        f"{prefix}_ChestTuft",
        (0.0, -0.142, 0.172),
        (0.0, -0.156, 0.118),
        0.036, 0.008, 14, mats["fur_cream"], "Body", arm, col,
        scale_xy=(1.15, 0.65),
    )

    # Big round chibi head + cream lower cheek muzzle + fluffy cheek tufts
    head_ctr = (0.0, -0.118, 0.268)
    head_radii = (0.126, 0.114, 0.108)
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr, head_radii,
        32, 22, mats["fur_orange"], "Head", arm, col,
    )
    # Subtle forehead hair tuft
    part_cone(
        f"{prefix}_ForeheadTuft",
        (0.0, -0.150, 0.366),
        (0.008, -0.176, 0.396),
        0.022, 0.004, 12, mats["fur_orange"], "Head", arm, col,
        scale_xy=(0.85, 0.60),
    )
    # Cream lower face / muzzle blend (safely behind face_y_pad=0.012 features)
    part_ellipsoid(
        f"{prefix}_MuzzleCream",
        (0.0, -0.198, 0.232),
        (0.068, 0.032, 0.034),
        20, 12, mats["fur_cream"], "Head", arm, col,
    )
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_CheekFluff_{side}",
            (sx * 0.096, -0.120, 0.236),
            (0.054, 0.062, 0.044),
            18, 12, mats["fur_cream"], "Head", arm, col,
            rot_xyz=(0.0, sx * 0.20, sx * 0.18),
        )
        part_cone(
            f"{prefix}_CheekSpikeHi_{side}",
            (sx * 0.108, -0.122, 0.246),
            (sx * 0.168, -0.104, 0.236),
            0.028, 0.005, 12, mats["fur_cream"], "Head", arm, col,
            scale_xy=(0.85, 1.0),
        )
        part_cone(
            f"{prefix}_CheekSpikeLo_{side}",
            (sx * 0.098, -0.124, 0.222),
            (sx * 0.148, -0.106, 0.208),
            0.024, 0.005, 12, mats["fur_cream"], "Head", arm, col,
            scale_xy=(0.85, 1.0),
        )

    # Tall pointed kitsune ears (orange base, dark tips, pink inner, cream tuft; top Z ≈ 0.478 m)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_cone(
            f"{prefix}_EarBase_{side}",
            (sx * 0.072, -0.102, 0.348),
            (sx * 0.098, -0.094, 0.428),
            0.044, 0.022, 16, mats["fur_orange"], f"Ear.{side}", arm, col,
            scale_xy=(1.0, 0.56),
        )
        part_cone(
            f"{prefix}_EarTip_{side}",
            (sx * 0.095, -0.095, 0.420),
            (sx * 0.112, -0.090, 0.478),
            0.024, 0.004, 14, mats["fur_dark"], f"Ear.{side}", arm, col,
            scale_xy=(1.0, 0.56),
        )
        part_cone(
            f"{prefix}_EarInner_{side}",
            (sx * 0.072, -0.120, 0.354),
            (sx * 0.096, -0.108, 0.422),
            0.026, 0.005, 12, mats["ear_pink"], f"Ear.{side}", arm, col,
            scale_xy=(0.95, 0.32),
        )
        part_ellipsoid(
            f"{prefix}_EarTuft_{side}",
            (sx * 0.068, -0.124, 0.354),
            (0.018, 0.012, 0.014),
            10, 8, mats["fur_cream"], f"Ear.{side}", arm, col,
        )

    # Sparkling gold anime eyes & happy `:3` cat smile
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_gold",
        eye_sep=0.40,
        eye_z_off=0.05,
        eye_scale=1.18,
        nose_mat_key="nose_dark",
        has_mouth=True,
        has_blush=True,
        face_y_pad=0.012,
        smile_style="cat",
    )

    # 4 legs with dark lower paw "socks" flattened flush at Z = 0.000
    leg_coords = {
        "FL": (0.055, -0.082),
        "FR": (-0.055, -0.082),
        "BL": (0.056, 0.084),
        "BR": (-0.056, 0.084),
    }
    for tag, (lx, ly) in leg_coords.items():
        part_capsule(
            f"{prefix}_LegUpper_{tag}",
            (lx, ly, 0.130),
            (lx, ly - 0.004, 0.068),
            0.036, 0.029, 16, mats["fur_orange"], f"Leg.{tag}", arm, col,
        )
        part_capsule(
            f"{prefix}_LegSock_{tag}",
            (lx, ly - 0.003, 0.072),
            (lx, ly - 0.008, 0.026),
            0.030, 0.027, 16, mats["fur_dark"], f"Leg.{tag}", arm, col,
        )
        part_ellipsoid(
            f"{prefix}_Paw_{tag}",
            (lx, ly - 0.020, 0.024),
            (0.029, 0.036, 0.026),
            16, 12, mats["fur_dark"], f"Leg.{tag}", arm, col,
            flatten_bottom_z=0.000,
        )

    # Giant iconic fluffy kitsune tail with crisp snowy cream tip
    part_capsule(
        f"{prefix}_TailBase",
        (0.0, 0.115, 0.145),
        (0.0, 0.185, 0.178),
        0.044, 0.078, 18, mats["fur_orange"], "Tail", arm, col,
    )
    part_ellipsoid(
        f"{prefix}_TailMain",
        (0.0, 0.242, 0.218),
        (0.095, 0.128, 0.092),
        28, 20, mats["fur_orange"], "Tail", arm, col,
        rot_xyz=(0.48, 0.0, 0.0),
    )
    part_ellipsoid(
        f"{prefix}_TailTipPuff",
        (0.0, 0.308, 0.278),
        (0.076, 0.088, 0.072),
        24, 16, mats["fur_cream"], "Tail", arm, col,
        rot_xyz=(0.62, 0.0, 0.0),
    )
    part_cone(
        f"{prefix}_TailTipPoint",
        (0.0, 0.320, 0.292),
        (0.0, 0.382, 0.348),
        0.062, 0.012, 18, mats["fur_cream"], "Tail", arm, col,
    )

    animate_quadruped(arm, sit_drop=0.058)
    return arm


# ---------------------------------------------------------------------------
# 3. Cute Anime Capybara with Yuzu (~0.46 m tall, quadruped)
# ---------------------------------------------------------------------------
def build_anime_capybara(mats, col, prefix="AnimeCapybara"):
    arm = create_quadruped_rig(
        name=prefix,
        col=col,
        body_z=0.145,
        head_pos=(0.0, -0.118, 0.228),
        leg_xy={
            "FL": (0.068, -0.090),
            "FR": (-0.068, -0.090),
            "BL": (0.070, 0.098),
            "BR": (-0.070, 0.098),
        },
        leg_top_z=0.112,
        ear_pos_l=(0.086, -0.104, 0.332),
        tail_pos=(0.0, 0.172, 0.132),
    )

    # Plump loaf-like caramel body & rounded potato rump
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.008, 0.156),
        (0.126, 0.174, 0.108),
        30, 20, mats["fur_caramel"], "Body", arm, col,
    )
    part_ellipsoid(
        f"{prefix}_Rump",
        (0.0, 0.088, 0.148),
        (0.118, 0.106, 0.102),
        24, 16, mats["fur_caramel"], "Body", arm, col,
    )

    # Tiny brown stub tail
    part_ellipsoid(
        f"{prefix}_Tail",
        (0.0, 0.172, 0.132),
        (0.022, 0.026, 0.022),
        14, 10, mats["fur_brown"], "Tail", arm, col,
    )

    # Slightly boxy-rounded cute capybara head + darker brown snout muzzle
    head_ctr = (0.0, -0.130, 0.258)
    head_radii = (0.114, 0.120, 0.098)
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr, head_radii,
        30, 20, mats["fur_caramel"], "Head", arm, col,
    )
    part_box(
        f"{prefix}_HeadBoxCrown",
        (0.198, 0.186, 0.166),
        (0.0, -0.126, 0.258),
        0.056, 4, mats["fur_caramel"], "Head", arm, col,
    )
    # Broad blunt darker brown snout muzzle (front surface at Y ≈ -0.260)
    part_box(
        f"{prefix}_Muzzle",
        (0.104, 0.088, 0.068),
        (0.0, -0.216, 0.224),
        0.028, 4, mats["fur_brown"], "Head", arm, col,
    )

    # Tiny rounded brown ears with subtle pink inner
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Ear_{side}",
            (sx * 0.086, -0.104, 0.340),
            (0.025, 0.016, 0.028),
            16, 12, mats["fur_brown"], f"Ear.{side}", arm, col,
            rot_xyz=(0.15, sx * 0.22, sx * 0.18),
        )
        part_ellipsoid(
            f"{prefix}_EarInner_{side}",
            (sx * 0.085, -0.116, 0.339),
            (0.013, 0.007, 0.015),
            12, 8, mats["ear_pink"], f"Ear.{side}", arm, col,
            rot_xyz=(0.15, sx * 0.22, sx * 0.18),
        )

    # Chill cute sparkling brown anime eyes & prominent rosy blush cheeks
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_brown",
        eye_sep=0.50,
        eye_z_off=0.22,
        eye_scale=0.95,
        nose_mat_key=None,
        has_mouth=False,
        has_blush=True,
        face_y_pad=0.010,
        smile_style="smile",
    )

    # Cute nose & gentle serene smile placed proudly on the front face of the brown muzzle
    part_ellipsoid(
        f"{prefix}_Nose",
        (0.0, -0.262, 0.236),
        (0.015, 0.010, 0.010),
        12, 8, mats["nose_dark"], "Head", arm, col,
    )
    part_capsule(
        f"{prefix}_MouthStem",
        (0.0, -0.261, 0.230),
        (0.0, -0.261, 0.214),
        0.0032, 0.0030, 8, mats["mouth_dark"], "Head", arm, col,
    )
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_capsule(
            f"{prefix}_Smile_{side}",
            (0.0, -0.261, 0.215),
            (sx * 0.022, -0.258, 0.210),
            0.0032, 0.0026, 8, mats["mouth_dark"], "Head", arm, col,
        )

    # Iconic bright yuzu tangerine perched on top of the head (bound to Head; top Z ≈ 0.460 m)
    part_ellipsoid(
        f"{prefix}_Yuzu",
        (0.0, -0.128, 0.398),
        (0.056, 0.056, 0.046),
        24, 16, mats["yuzu_orange"], "Head", arm, col,
    )
    part_ellipsoid(
        f"{prefix}_YuzuCalyx",
        (0.0, -0.128, 0.443),
        (0.013, 0.013, 0.004),
        12, 6, mats["leaf_green"], "Head", arm, col,
    )
    part_capsule(
        f"{prefix}_YuzuStem",
        (0.0, -0.128, 0.440),
        (0.006, -0.122, 0.460),
        0.006, 0.0045, 10, mats["leaf_green"], "Head", arm, col,
    )
    part_ellipsoid(
        f"{prefix}_YuzuLeaf",
        (0.028, -0.122, 0.453),
        (0.028, 0.014, 0.006),
        14, 8, mats["leaf_green"], "Head", arm, col,
        rot_xyz=(0.18, -0.34, 0.25),
    )

    # 4 stubby plump brown paws flattened flush at Z = 0.000
    leg_coords = {
        "FL": (0.068, -0.090),
        "FR": (-0.068, -0.090),
        "BL": (0.070, 0.098),
        "BR": (-0.070, 0.098),
    }
    for tag, (lx, ly) in leg_coords.items():
        part_capsule(
            f"{prefix}_LegUpper_{tag}",
            (lx, ly, 0.115),
            (lx, ly - 0.004, 0.036),
            0.040, 0.034, 16, mats["fur_brown"], f"Leg.{tag}", arm, col,
        )
        part_ellipsoid(
            f"{prefix}_Paw_{tag}",
            (lx, ly - 0.016, 0.028),
            (0.036, 0.044, 0.030),
            18, 12, mats["fur_brown"], f"Leg.{tag}", arm, col,
            flatten_bottom_z=0.000,
        )

    animate_quadruped(arm, sit_drop=0.050)
    return arm


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------
KAWAII_SPECS = [
    {
        "id": "anime_panda",
        "name": "Cute Anime Baby Panda",
        "nameKm": "ខ្លាឃ្មុំផេនដា",
        "category": "kawaii",
        "heightM": 0.48,
    },
    {
        "id": "anime_fox",
        "name": "Cute Anime Kitsune Fox",
        "nameKm": "កញ្ជ្រោងតូច",
        "category": "kawaii",
        "heightM": 0.48,
    },
    {
        "id": "anime_capybara",
        "name": "Cute Anime Capybara (with Yuzu)",
        "nameKm": "កាពីបារ៉ា",
        "category": "kawaii",
        "heightM": 0.46,
    },
]

KAWAII_BUILDERS = {
    "anime_panda": build_anime_panda,
    "anime_fox": build_anime_fox,
    "anime_capybara": build_anime_capybara,
}
