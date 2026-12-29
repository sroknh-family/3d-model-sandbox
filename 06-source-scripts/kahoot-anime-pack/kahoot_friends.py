"""
True Kahoot!-Style Animal Mascots Pack (v3.0) — Friends Group (4 characters):
  1. kahoot_penguin   — Kahoot Cool Penguin (~0.45 m, upright bean biped)
  2. kahoot_duck      — Kahoot Mascot Duck (~0.44 m, upright bean biped)
  3. kahoot_frog      — Kahoot Chill Frog (~0.43 m, upright bean biped, NO headband)
  4. kahoot_elephant  — Kahoot Baby Elephant (Cambodia / ដំរីតូច) (~0.47 m, upright bean biped)

Art Direction v3.0 (True Kahoot! Animal Avatars):
  - Unified upright rounded-bean / pill silhouette (part_kahoot_bean) with NO skinny neck.
  - Shared create_biped_rig + animate_biped for all 4 characters; bean + face/mask/belly/
    collar/scarf/eyes/beak/bill/mouth/tufts/tusks/eye domes are bound to "Body"
    (eye_bone="Body") so zero eyes or masks detach or show seams during animations.
  - Iconic clean Kahoot! eyes: simple glossy solid charcoal-black rounded ovals (#151822)
    with ONE tiny crisp white glint dot (Frog alone has clean round top-mounted eye domes
    with crisp white sclera and large ~72% solid dark pupils; zero eyelids/lashes/brows).
  - Exact analytical surf_y_fn matching part_kahoot_bean's superellipsoid profile.
  - Front faces -Y, centered at X=0, feet flattened flush at Z = 0.000,
    100% single-bone vertex-weighted, zero empty material slots.
"""

import math
import bpy
import bmesh
from mathutils import Vector

from kahoot_core import (
    _link,
    _bind,
    _assign_mat,
    part_ellipsoid,
    part_kahoot_bean,
    part_lofted_tube,
    part_cupped_ear,
    part_ring_torus,
    add_kahoot_eyes,
    create_biped_rig,
    animate_biped,
)


FRIENDS_SPECS = [
    {"id": "kahoot_penguin",  "name": "Kahoot Cool Penguin",             "category": "friends"},
    {"id": "kahoot_duck",     "name": "Kahoot Mascot Duck",              "category": "friends"},
    {"id": "kahoot_frog",     "name": "Kahoot Chill Frog",               "category": "friends"},
    {"id": "kahoot_elephant", "name": "Kahoot Baby Elephant (Cambodia)", "nameKm": "ដំរីតូច", "category": "friends"},
]


# ---------------------------------------------------------------------------
# Exact Analytical Superellipsoid Surface Helpers for part_kahoot_bean
# ---------------------------------------------------------------------------
def _bean_axes_at_z(z, center_z, rx, ry, half_h, top_round, bot_bulge):
    """Exact (ax, ay) horizontal semi-axes of part_kahoot_bean at world height z."""
    dz = z - center_z
    z_pill = max(-0.996, min(0.996, dz / max(half_h, 1e-4)))
    az = abs(z_pill) ** (1.0 / 0.78)
    z_raw = az if z_pill >= 0.0 else -az
    t = 0.5 * (z_raw + 1.0)
    xy_boost = (1.0 - az ** 2.6) ** 0.34 if az < 0.999 else 0.0
    taper = (bot_bulge * (1.0 - t) + top_round * t) + 0.04 * math.sin(math.pi * t)
    return max(rx * xy_boost * taper, 1e-4), max(ry * xy_boost * taper, 1e-4)


def _make_bean_surf_y(cy, center_z, rx, ry, half_h, top_round, bot_bulge, y_pad=0.0):
    """Returns surf_y_fn(dx, dz) relative to (0, cy, center_z) matching part_kahoot_bean."""
    def _surf_y(dx, dz):
        ax, ay = _bean_axes_at_z(center_z + dz, center_z, rx, ry, half_h, top_round, bot_bulge)
        nx = max(-0.96, min(0.96, dx / ax))
        return cy - ay * math.sqrt(max(0.02, 1.0 - nx * nx)) - y_pad
    return _surf_y


def _part_bean_patch(name, cy, center_z, rx, ry, half_h, top_round, bot_bulge,
                     patch_cx, patch_cz, contour_fn, mat, bone, arm, col,
                     thickness=0.0075, tuck=0.006, seg_r=10, seg_a=48):
    """Closed manifold vinyl front-surface patch conforming smoothly to part_kahoot_bean.
    Interior floats forward by `thickness`, rim tucks smoothly inside by `-tuck` for
    clean, crisp, zero-jagged-seam color boundaries."""
    surf_y = _make_bean_surf_y(cy, center_z, rx, ry, half_h, top_round, bot_bulge, y_pad=0.0)

    def _pt(x, z, y_off):
        return Vector((x, surf_y(x, z - center_z) - y_off, z))

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    v_center = bm.verts.new(_pt(patch_cx, patch_cz, thickness))
    rings = []
    for ir in range(1, seg_r + 1):
        u = ir / float(seg_r)
        y_off = thickness * ((max(0.0, 1.0 - u ** 2.6)) ** 0.52) - tuck * (u ** 3.2)
        ring = []
        for ia in range(seg_a):
            theta = (ia / float(seg_a)) * 2.0 * math.pi
            dx, dz = contour_fn(theta)
            ring.append(bm.verts.new(_pt(patch_cx + dx * u, patch_cz + dz * u, y_off)))
        rings.append(ring)

    # Front fan + radial quads
    r0 = rings[0]
    for ia in range(seg_a):
        ian = (ia + 1) % seg_a
        bm.faces.new((v_center, r0[ian], r0[ia]))
    for ir in range(seg_r - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for ia in range(seg_a):
            ian = (ia + 1) % seg_a
            bm.faces.new((ra[ia], ra[ian], rb[ian], rb[ia]))

    # Recessed back cap hidden cleanly inside the bean
    back_ring = []
    for ia in range(seg_a):
        theta = (ia / float(seg_a)) * 2.0 * math.pi
        dx, dz = contour_fn(theta)
        back_ring.append(bm.verts.new(_pt(patch_cx + dx * 0.96, patch_cz + dz * 0.96, -tuck - 0.012)))
    outer_r = rings[-1]
    for ia in range(seg_a):
        ian = (ia + 1) % seg_a
        bm.faces.new((outer_r[ia], outer_r[ian], back_ring[ian], back_ring[ia]))
    bm.faces.new(back_ring)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


# ---------------------------------------------------------------------------
# 1. kahoot_penguin (~0.45 m)
# ---------------------------------------------------------------------------
def build_kahoot_penguin(mats, col, prefix="kahoot_penguin"):
    """Iconic royal-blue Kahoot! penguin bean with smooth curved white heart/widow's-peak
    face-and-belly mask, crisp rounded orange triangular beak, clean dark oval eyes,
    tucked flippers, stubby orange feet (Z=0.0), and bright yellow scarf (~0.45 m)."""
    cz, rx, ry, hh = 0.242, 0.146, 0.136, 0.208
    top_r, bot_b = 0.90, 1.09
    surf_y_bean = _make_bean_surf_y(0.0, cz, rx, ry, hh, top_r, bot_b, y_pad=0.0)

    arm = create_biped_rig(
        f"{prefix}_Arm", col,
        body_z=cz,
        head_pos=(0.0, 0.0, 0.312),
        arm_pos_l=(0.134, 0.0, 0.214),
        leg_x=0.068,
        leg_top_z=0.068,
        tail_pos=(0.0, 0.122, 0.106),
    )

    # Unified upright Kahoot! royal-blue egg-bean
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b, seg_u=40, seg_v=30,
        mat=mats["peng_navy"], bone="Body", arm=arm, col=col,
    )

    # Clean smooth curved white heart/widow's-peak face mask (zero jagged seams!)
    def _face_contour(theta):
        ct, st = math.cos(theta), math.sin(theta)
        # Upper widow's-peak dip at center-top (st > 0, ct ~ 0)
        dip = 0.032 * max(0.0, st) ** 2.2 * math.exp(-((ct / 0.34) ** 2))
        lobe_boost = 0.016 * (ct * ct) * max(0.0, st)
        dx = 0.098 * ct
        dz = 0.086 * st + lobe_boost - dip
        return dx, dz

    _part_bean_patch(
        f"{prefix}_FaceMask", 0.0, cz, rx, ry, hh, top_r, bot_b,
        patch_cx=0.0, patch_cz=0.304, contour_fn=_face_contour,
        mat=mats["white"], bone="Body", arm=arm, col=col,
        thickness=0.0068, tuck=0.006, seg_r=10, seg_a=56,
    )

    # Smooth conforming white belly mask
    def _belly_contour(theta):
        ct, st = math.cos(theta), math.sin(theta)
        widen = 1.0 + 0.08 * max(0.0, -st)
        return 0.098 * ct * widen, 0.104 * st

    _part_bean_patch(
        f"{prefix}_Belly", 0.0, cz, rx, ry, hh, top_r, bot_b,
        patch_cx=0.0, patch_cz=0.146, contour_fn=_belly_contour,
        mat=mats["white"], bone="Body", arm=arm, col=col,
        thickness=0.0072, tuck=0.006, seg_r=10, seg_a=48,
    )

    # Clean Kahoot! yellow scarf wrap snugly hugging the bean waist + knot + short tail
    scarf_z = 0.214
    sax, say = _bean_axes_at_z(scarf_z, cz, rx, ry, hh, top_r, bot_b)
    part_ring_torus(
        f"{prefix}_ScarfRing", (0.0, 0.0, scarf_z),
        sax - 0.001, say - 0.001, 0.022, 0.022, 40, 18,
        mats["accent_yellow"], "Body", arm, col, rot_xyz=(0.04, 0.0, 0.0),
    )
    knot_x = 0.056
    knot_y = surf_y_bean(knot_x, scarf_z - cz) - 0.018
    part_ellipsoid(
        f"{prefix}_ScarfKnot", (knot_x, knot_y, scarf_z - 0.004),
        (0.026, 0.021, 0.023), 18, 12, mats["accent_yellow"], "Body", arm, col,
        rot_xyz=(0.10, -0.08, -0.22),
    )
    part_lofted_tube(
        f"{prefix}_ScarfTail",
        [
            (knot_x, knot_y - 0.004, scarf_z - 0.008, 0.022),
            (knot_x + 0.008, knot_y - 0.022, scarf_z - 0.052, 0.024),
            (knot_x + 0.018, knot_y - 0.020, scarf_z - 0.092, 0.019),
        ],
        segs=16, mat=mats["accent_yellow"], bone="Body", arm=arm, col=col,
        scale_x=0.40, scale_y=1.22, subdiv=4,
    )

    # Exact surface helper sitting right on the white face mask
    mask_surf_y = _make_bean_surf_y(0.0, cz, rx, ry, hh, top_r, bot_b, y_pad=0.0068)

    # Iconic clean glossy dark oval Kahoot! eyes (zero sclera, lashes, brows, blush)
    # Using reference head_radii=(rx, ry, 0.145) while mask_surf_y keeps exact bean curve
    eye_ref_ctr = (0.0, 0.0, 0.304)
    eye_ref_rad = (rx, ry, 0.145)
    add_kahoot_eyes(
        prefix, arm, col, mats, eye_ref_ctr, eye_ref_rad,
        eye_sep=0.33, eye_z_off=0.14, eye_scale=1.08,
        has_nose=False, has_mouth=False, face_y_pad=0.002,
        eye_bone="Body",
        surf_y_fn=lambda dx, dz: mask_surf_y(dx, (eye_ref_ctr[2] + dz) - cz),
    )

    # Crisp bright orange rounded triangular beak (upper & lower smooth curved shells)
    bk_z = 0.284
    bk_y0 = mask_surf_y(0.0, bk_z - cz) + 0.012
    part_lofted_tube(
        f"{prefix}_BeakTop",
        [
            (0.0, bk_y0, bk_z + 0.004, 0.032),
            (0.0, bk_y0 - 0.030, bk_z + 0.001, 0.024),
            (0.0, bk_y0 - 0.056, bk_z - 0.006, 0.011),
        ],
        segs=18, mat=mats["beak_orange"], bone="Body", arm=arm, col=col,
        scale_x=1.24, scale_y=0.58, subdiv=4,
    )
    part_lofted_tube(
        f"{prefix}_BeakLow",
        [
            (0.0, bk_y0 + 0.002, bk_z - 0.009, 0.024),
            (0.0, bk_y0 - 0.026, bk_z - 0.010, 0.017),
            (0.0, bk_y0 - 0.044, bk_z - 0.011, 0.008),
        ],
        segs=16, mat=mats["beak_orange"], bone="Body", arm=arm, col=col,
        scale_x=1.14, scale_y=0.46, subdiv=4,
    )

    # Cute rounded royal-blue flipper arms tucked at sides
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Flipper_{tag}",
            [
                (sx * 0.128, 0.002, 0.214, 0.034),
                (sx * 0.168, -0.004, 0.172, 0.044),
                (sx * 0.176, 0.006, 0.124, 0.032),
                (sx * 0.162, 0.018, 0.096, 0.016),
            ],
            segs=18, mat=mats["peng_navy"], bone=f"Arm.{tag}", arm=arm, col=col,
            scale_x=1.18, scale_y=0.44, subdiv=4,
        )

    # Cute short rounded tail stub on Tail bone
    part_lofted_tube(
        f"{prefix}_Tail",
        [
            (0.0, 0.116, 0.108, 0.040),
            (0.0, 0.156, 0.098, 0.028),
            (0.0, 0.180, 0.092, 0.014),
        ],
        segs=14, mat=mats["peng_navy"], bone="Tail", arm=arm, col=col,
        scale_x=1.15, scale_y=0.60, subdiv=3,
    )

    # Bright orange stubby grounded feet (flattened flush at Z = 0.000)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Ankle_{tag}",
            [
                (sx * 0.068, -0.004, 0.066, 0.028),
                (sx * 0.068, -0.016, 0.036, 0.031),
                (sx * 0.070, -0.030, 0.020, 0.034),
            ],
            segs=16, mat=mats["beak_orange"], bone=f"Leg.{tag}", arm=arm, col=col,
            subdiv=3, flatten_bottom_z=0.0,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (sx * 0.072, -0.040, 0.020), (0.048, 0.068, 0.025),
            20, 14, mats["beak_orange"], f"Leg.{tag}", arm=arm, col=col,
            rot_xyz=(0.0, 0.0, sx * 0.18), flatten_bottom_z=0.0,
        )

    animate_biped(arm, sit_drop=0.042, is_bird=True)
    return arm


# ---------------------------------------------------------------------------
# 2. kahoot_duck (~0.44 m)
# ---------------------------------------------------------------------------
def build_kahoot_duck(mats, col, prefix="kahoot_duck"):
    """Bright sunny yellow Kahoot! duck bean with double rounded crown feather tuft,
    smooth wide orange duck bill with clean gentle smile seam, clean dark oval eyes,
    stubby side wings, webbed orange feet (Z=0.0), and upturned tail stub (~0.44 m)."""
    cz, rx, ry, hh = 0.222, 0.146, 0.138, 0.188
    top_r, bot_b = 0.92, 1.09
    surf_y_bean = _make_bean_surf_y(0.0, cz, rx, ry, hh, top_r, bot_b, y_pad=0.0)

    arm = create_biped_rig(
        f"{prefix}_Arm", col,
        body_z=cz,
        head_pos=(0.0, 0.0, 0.292),
        arm_pos_l=(0.132, 0.0, 0.204),
        leg_x=0.066,
        leg_top_z=0.066,
        tail_pos=(0.0, 0.120, 0.118),
    )

    # Unified sunny yellow rounded egg-bean
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b, seg_u=40, seg_v=30,
        mat=mats["duck_yellow"], bone="Body", arm=arm, col=col,
    )

    # Cute double rounded feather tuft on top crown (~0.44 m peak)
    part_lofted_tube(
        f"{prefix}_TuftMain",
        [
            (0.0, -0.004, 0.396, 0.025),
            (0.004, 0.012, 0.428, 0.021),
            (0.008, 0.046, 0.438, 0.014),
            (0.010, 0.072, 0.428, 0.008),
        ],
        segs=14, mat=mats["duck_yellow"], bone="Body", arm=arm, col=col,
        scale_x=1.08, scale_y=0.86, subdiv=4,
    )
    part_lofted_tube(
        f"{prefix}_TuftSub",
        [
            (-0.012, 0.008, 0.392, 0.020),
            (-0.018, 0.036, 0.416, 0.016),
            (-0.022, 0.064, 0.414, 0.009),
        ],
        segs=14, mat=mats["duck_yellow"], bone="Body", arm=arm, col=col,
        scale_x=1.04, scale_y=0.82, subdiv=4,
    )

    # Iconic clean glossy dark oval Kahoot! eyes
    eye_ref_ctr = (0.0, 0.0, 0.286)
    eye_ref_rad = (rx, ry, 0.142)
    add_kahoot_eyes(
        prefix, arm, col, mats, eye_ref_ctr, eye_ref_rad,
        eye_sep=0.36, eye_z_off=0.14, eye_scale=1.08,
        has_nose=False, has_mouth=False, face_y_pad=0.002,
        eye_bone="Body",
        surf_y_fn=lambda dx, dz: surf_y_bean(dx, (eye_ref_ctr[2] + dz) - cz),
    )

    # Smooth wide rounded orange duck bill with clean gentle smile seam
    bl_z = 0.256
    bl_y0 = surf_y_bean(0.0, bl_z - cz) + 0.016
    part_lofted_tube(
        f"{prefix}_BillTop",
        [
            (0.0, bl_y0, bl_z + 0.003, 0.056),
            (0.0, bl_y0 - 0.034, bl_z + 0.001, 0.058),
            (0.0, bl_y0 - 0.062, bl_z - 0.002, 0.044),
            (0.0, bl_y0 - 0.074, bl_z - 0.002, 0.024),
        ],
        segs=22, mat=mats["beak_orange"], bone="Body", arm=arm, col=col,
        scale_x=1.28, scale_y=0.36, subdiv=4,
    )
    part_lofted_tube(
        f"{prefix}_BillLow",
        [
            (0.0, bl_y0 + 0.002, bl_z - 0.013, 0.046),
            (0.0, bl_y0 - 0.030, bl_z - 0.014, 0.044),
            (0.0, bl_y0 - 0.054, bl_z - 0.013, 0.028),
        ],
        segs=18, mat=mats["beak_orange"], bone="Body", arm=arm, col=col,
        scale_x=1.20, scale_y=0.32, subdiv=4,
    )
    part_lofted_tube(
        f"{prefix}_BillSmile",
        [
            (-0.058, bl_y0 - 0.026, bl_z - 0.004, 0.0038),
            (-0.030, bl_y0 - 0.058, bl_z - 0.009, 0.0040),
            (0.0,    bl_y0 - 0.070, bl_z - 0.010, 0.0042),
            (0.030,  bl_y0 - 0.058, bl_z - 0.009, 0.0040),
            (0.058,  bl_y0 - 0.026, bl_z - 0.004, 0.0038),
        ],
        segs=8, mat=mats["mouth_dark"], bone="Body", arm=arm, col=col, subdiv=3,
    )

    # Cute rounded yellow side wings
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Wing_{tag}",
            [
                (sx * 0.128, 0.002, 0.204, 0.036),
                (sx * 0.164, 0.006, 0.166, 0.046),
                (sx * 0.172, 0.028, 0.132, 0.034),
                (sx * 0.156, 0.054, 0.118, 0.017),
            ],
            segs=18, mat=mats["duck_yellow"], bone=f"Arm.{tag}", arm=arm, col=col,
            scale_x=1.20, scale_y=0.44, subdiv=4,
        )

    # Cute little upturned yellow tail stub
    part_lofted_tube(
        f"{prefix}_Tail",
        [
            (0.0, 0.116, 0.118, 0.044),
            (0.0, 0.162, 0.144, 0.030),
            (0.0, 0.194, 0.174, 0.014),
        ],
        segs=16, mat=mats["duck_yellow"], bone="Tail", arm=arm, col=col,
        scale_x=1.16, scale_y=0.62, subdiv=4,
    )

    # Bright orange stubby grounded webbed feet (flattened flush at Z = 0.000)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Leg_{tag}",
            [
                (sx * 0.066, -0.002, 0.068, 0.028),
                (sx * 0.066, -0.012, 0.036, 0.026),
                (sx * 0.068, -0.028, 0.020, 0.032),
            ],
            segs=16, mat=mats["beak_orange"], bone=f"Leg.{tag}", arm=arm, col=col,
            subdiv=3, flatten_bottom_z=0.0,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (sx * 0.068, -0.042, 0.020), (0.052, 0.072, 0.026),
            20, 14, mats["beak_orange"], f"Leg.{tag}", arm=arm, col=col,
            rot_xyz=(0.0, 0.0, sx * 0.18), flatten_bottom_z=0.0,
        )
        for ti, (tx_off, ty_off, tr) in enumerate((
            (-0.024, -0.090, 0.016),
            (0.0,    -0.098, 0.018),
            (0.024,  -0.090, 0.016),
        )):
            part_ellipsoid(
                f"{prefix}_WebToe_{tag}_{ti}",
                (sx * 0.068 + tx_off, ty_off, 0.013), (tr, tr * 1.15, 0.015),
                12, 8, mats["beak_orange"], f"Leg.{tag}", arm=arm, col=col,
                flatten_bottom_z=0.0,
            )

    animate_biped(arm, sit_drop=0.040, is_bird=True)
    return arm


# ---------------------------------------------------------------------------
# 3. kahoot_frog (~0.43 m, NO headband!)
# ---------------------------------------------------------------------------
def build_kahoot_frog(mats, col, prefix="kahoot_frog"):
    """Pure iconic Kahoot! fresh-green frog bean (NO headband!) with smooth lime-cream
    belly oval, twin top-mounted round eye domes with crisp white sclera and large
    friendly solid dark pupils (~72% fill) + ONE glint dot (NO eyelids/lashes/brows),
    wide clean curved smile, 2 tiny nostril dots, stubby arms & webbed feet (~0.43 m)."""
    cz, rx, ry, hh = 0.208, 0.160, 0.138, 0.172
    top_r, bot_b = 0.94, 1.09
    surf_y_bean = _make_bean_surf_y(0.0, cz, rx, ry, hh, top_r, bot_b, y_pad=0.0)

    arm = create_biped_rig(
        f"{prefix}_Arm", col,
        body_z=cz,
        head_pos=(0.0, 0.0, 0.278),
        arm_pos_l=(0.140, 0.0, 0.184),
        leg_x=0.082,
        leg_top_z=0.068,
    )

    # Pure iconic fresh-green rounded bean
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b, seg_u=40, seg_v=30,
        mat=mats["frog_lime"], bone="Body", arm=arm, col=col,
    )

    # Smooth conforming light lime-cream belly oval
    _part_bean_patch(
        f"{prefix}_Belly", 0.0, cz, rx, ry, hh, top_r, bot_b,
        patch_cx=0.0, patch_cz=0.138,
        contour_fn=lambda theta: (0.102 * math.cos(theta), 0.088 * math.sin(theta)),
        mat=mats["frog_belly"], bone="Body", arm=arm, col=col,
        thickness=0.0068, tuck=0.006, seg_r=10, seg_a=48,
    )

    # Twin clean rounded top-mounted frog eye domes (~0.43 m peak, NO eyelids/lashes/brows!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.082
        ey = -0.014
        ez = 0.372
        dr = 0.056
        yaw = sx * 0.14
        part_ellipsoid(
            f"{prefix}_EyeDome_{tag}", (ex, ey, ez), (dr, dr * 0.94, dr * 1.02),
            26, 20, mats["frog_lime"], "Body", arm, col,
        )

        # Clean round white sclera flush on front of dome
        sw, sd, sh = 0.036, 0.010, 0.034
        sy = ey - dr * 0.94 * 0.90
        part_ellipsoid(
            f"{prefix}_Sclera_{tag}", (ex, sy + sd * 0.30, ez + 0.002),
            (sw, sd, sh), 22, 16, mats["eye_white"], "Body", arm, col,
            rot_xyz=(0.0, 0.0, yaw),
        )

        # Large friendly solid dark pupil filling ~72% of sclera!
        pw, ph = sw * 0.72, sh * 0.72
        part_ellipsoid(
            f"{prefix}_Pupil_{tag}", (ex - sx * sw * 0.04, sy - sd * 0.25, ez + 0.002),
            (pw, sd * 0.85, ph), 20, 14, mats["eye_dark"], "Body", arm, col,
            rot_xyz=(0.0, 0.0, yaw),
        )

        # ONE tiny crisp white glint dot
        part_ellipsoid(
            f"{prefix}_EyeGlint_{tag}",
            (ex - sx * sw * 0.04 - pw * 0.28, sy - sd * 0.95, ez + 0.002 + ph * 0.30),
            (pw * 0.24, sd * 0.36, ph * 0.22), 10, 8, mats["eye_glint"], "Body", arm, col,
            rot_xyz=(0.0, 0.0, yaw),
        )

    # 2 tiny dark nostril dots hugging exact bean curve
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        nx_p, nz_p = sx * 0.020, 0.296
        ny_p = surf_y_bean(nx_p, nz_p - cz) - 0.001
        part_ellipsoid(
            f"{prefix}_Nostril_{tag}", (nx_p, ny_p, nz_p),
            (0.0062, 0.0052, 0.0052), 10, 8, mats["nose_dark"], "Body", arm, col,
        )

    # Wide friendly clean curved smile hugging exact front curve of bean
    smile_pts = []
    for i in range(9):
        t = (i / 8.0) * 2.0 - 1.0
        mx = t * 0.090
        mz = 0.254 + 0.022 * (t * t)
        my = surf_y_bean(mx, mz - cz) - 0.003
        mr = 0.0054 - 0.0012 * abs(t)
        smile_pts.append((mx, my, mz, mr))
    part_lofted_tube(
        f"{prefix}_Smile", smile_pts, segs=10,
        mat=mats["mouth_dark"], bone="Body", arm=arm, col=col, subdiv=3,
    )

    # Cute stubby green arms with rounded little mittens
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Arm_{tag}",
            [
                (sx * 0.136, -0.002, 0.184, 0.032),
                (sx * 0.172, -0.012, 0.146, 0.028),
                (sx * 0.184, -0.026, 0.112, 0.030),
            ],
            segs=16, mat=mats["frog_lime"], bone=f"Arm.{tag}", arm=arm, col=col, subdiv=4,
        )

    # Cute stubby webbed grounded frog feet (flattened flush at Z = 0.000)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Leg_{tag}",
            [
                (sx * 0.080, 0.0, 0.068, 0.038),
                (sx * 0.084, -0.014, 0.036, 0.036),
                (sx * 0.086, -0.030, 0.020, 0.036),
            ],
            segs=16, mat=mats["frog_lime"], bone=f"Leg.{tag}", arm=arm, col=col,
            subdiv=3, flatten_bottom_z=0.0,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (sx * 0.088, -0.042, 0.020), (0.054, 0.070, 0.025),
            20, 14, mats["frog_lime"], f"Leg.{tag}", arm=arm, col=col,
            rot_xyz=(0.0, 0.0, sx * 0.22), flatten_bottom_z=0.0,
        )
        for ti, (tx_off, ty_off, tr) in enumerate((
            (-0.026, -0.088, 0.016),
            (0.0,    -0.096, 0.017),
            (0.026,  -0.088, 0.016),
        )):
            part_ellipsoid(
                f"{prefix}_WebToe_{tag}_{ti}",
                (sx * 0.088 + tx_off, ty_off, 0.013), (tr, tr * 1.15, 0.015),
                12, 8, mats["frog_lime"], f"Leg.{tag}", arm=arm, col=col,
                flatten_bottom_z=0.0,
            )

    animate_biped(arm, sit_drop=0.038)
    return arm


# ---------------------------------------------------------------------------
# 4. kahoot_elephant (~0.47 m, nameKm: "ដំរីតូច")
# ---------------------------------------------------------------------------
def build_kahoot_elephant(mats, col, prefix="kahoot_elephant"):
    """Cheerful Kahoot! periwinkle blue-grey upright baby elephant bean (ដំរីតូច)
    with big iconic rounded cupped ears (Ear.L/Ear.R deeply nested), one short
    silky-smooth upturned curved trunk (Trunk deeply nested), tiny rounded ivory tusks,
    clean dark oval eyes, subtle gold neck collar, stubby arms & grounded feet with
    neat tiny ivory toenails (Z=0.0), and cute small tail (~0.47 m)."""
    cz, rx, ry, hh = 0.252, 0.156, 0.148, 0.218
    top_r, bot_b = 0.94, 1.08
    surf_y_bean = _make_bean_surf_y(0.0, cz, rx, ry, hh, top_r, bot_b, y_pad=0.0)

    trunk_tip = (0.0, -0.268, 0.336)
    arm = create_biped_rig(
        f"{prefix}_Arm", col,
        body_z=cz,
        head_pos=(0.0, 0.0, 0.312),
        arm_pos_l=(0.142, 0.0, 0.218),
        leg_x=0.074,
        leg_top_z=0.068,
        ear_pos_l=(0.114, -0.008, 0.316),
        tail_pos=(0.0, 0.128, 0.122),
        has_trunk=True,
        trunk_end=trunk_tip,
    )

    # Unified upright Kahoot! periwinkle blue-grey bean
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b, seg_u=40, seg_v=30,
        mat=mats["elephant_grey"], bone="Body", arm=arm, col=col,
    )

    # Clean subtle gold neck collar band hugging exact bean waist
    collar_z = 0.210
    cax, cay = _bean_axes_at_z(collar_z, cz, rx, ry, hh, top_r, bot_b)
    part_ring_torus(
        f"{prefix}_GoldCollar", (0.0, 0.0, collar_z),
        cax - 0.002, cay - 0.002, 0.013, 0.014, 40, 16,
        mats["gold"], "Body", arm, col, rot_xyz=(0.03, 0.0, 0.0),
    )

    # Big iconic rounded cupped ears deeply nested into bean sides (zero wiggle gap!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_cupped_ear(
            f"{prefix}_Ear_{tag}",
            (sx * 0.104, -0.008, 0.308),
            (sx * 0.266, 0.012, 0.404),
            width=0.194, depth=0.058,
            mat_outer=mats["elephant_grey"], mat_inner=mats["elephant_inner"],
            bone=f"Ear.{tag}", arm=arm, col=col, roundness=0.92,
        )

    # ONE short super-cute silky-smooth upturned curved trunk deeply rooted inside bean
    trunk_pts = [
        (0.0, -0.088, 0.292, 0.048),
        (0.0, -0.154, 0.284, 0.044),
        (0.0, -0.212, 0.268, 0.037),
        (0.0, -0.256, 0.266, 0.032),
        (0.0, -0.282, 0.288, 0.028),
        (0.0, -0.284, 0.318, 0.024),
        trunk_tip + (0.022,),
    ]
    part_lofted_tube(
        f"{prefix}_Trunk", trunk_pts,
        segs=22, mat=mats["elephant_grey"], bone="Trunk", arm=arm, col=col, subdiv=5,
    )
    # 2 tiny dark nostril dots at upturned trunk tip
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Nostril_{tag}", (sx * 0.0085, -0.262, 0.352),
            (0.0052, 0.0050, 0.0044), 10, 8, mats["nose_dark"], "Trunk", arm, col,
        )

    # Two tiny cute rounded ivory tusks flanking trunk base (bound to Body)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        tusk_x = sx * 0.056
        tusk_y0 = surf_y_bean(tusk_x, 0.264 - cz) + 0.018
        part_lofted_tube(
            f"{prefix}_Tusk_{tag}",
            [
                (tusk_x, tusk_y0, 0.264, 0.018),
                (tusk_x + sx * 0.010, tusk_y0 - 0.034, 0.256, 0.012),
                (tusk_x + sx * 0.016, tusk_y0 - 0.062, 0.262, 0.0055),
            ],
            segs=14, mat=mats["ivory"], bone="Body", arm=arm, col=col, subdiv=4,
        )

    # Iconic clean glossy dark oval Kahoot! eyes
    eye_ref_ctr = (0.0, 0.0, 0.326)
    eye_ref_rad = (rx, ry, 0.148)
    add_kahoot_eyes(
        prefix, arm, col, mats, eye_ref_ctr, eye_ref_rad,
        eye_sep=0.38, eye_z_off=0.14, eye_scale=1.04,
        has_nose=False, has_mouth=False, face_y_pad=0.002,
        eye_bone="Body",
        surf_y_fn=lambda dx, dz: surf_y_bean(dx, (eye_ref_ctr[2] + dz) - cz),
    )

    # Cute stubby side arms
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Arm_{tag}",
            [
                (sx * 0.138, 0.002, 0.218, 0.036),
                (sx * 0.172, -0.004, 0.172, 0.032),
                (sx * 0.178, -0.014, 0.130, 0.033),
            ],
            segs=16, mat=mats["elephant_grey"], bone=f"Arm.{tag}", arm=arm, col=col, subdiv=4,
        )

    # Cute small curved tail + charcoal tuft on Tail bone
    part_lofted_tube(
        f"{prefix}_Tail",
        [
            (0.0, 0.122, 0.124, 0.017),
            (0.0, 0.166, 0.106, 0.013),
            (0.0, 0.188, 0.078, 0.009),
        ],
        segs=12, mat=mats["elephant_grey"], bone="Tail", arm=arm, col=col, subdiv=4,
    )
    part_ellipsoid(
        f"{prefix}_TailTuft", (0.0, 0.192, 0.068), (0.017, 0.016, 0.022),
        14, 10, mats["charcoal"], "Tail", arm=arm, col=col,
    )

    # Cute stubby grounded feet (Z = 0.000) with neat tiny ivory toenails
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        fx = sx * 0.074
        part_lofted_tube(
            f"{prefix}_Leg_{tag}",
            [
                (fx, 0.0, 0.070, 0.044),
                (fx, -0.008, 0.036, 0.042),
                (fx, -0.018, 0.020, 0.044),
            ],
            segs=18, mat=mats["elephant_grey"], bone=f"Leg.{tag}", arm=arm, col=col,
            subdiv=3, flatten_bottom_z=0.0,
        )
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (fx, -0.026, 0.020), (0.048, 0.056, 0.026),
            20, 12, mats["elephant_grey"], f"Leg.{tag}", arm=arm, col=col,
            flatten_bottom_z=0.0,
        )
        for ni, nx_off in enumerate((-0.023, 0.0, 0.023)):
            ny_off = -0.078 if ni == 1 else -0.072
            part_ellipsoid(
                f"{prefix}_Nail_{tag}_{ni}",
                (fx + nx_off, ny_off, 0.013),
                (0.010, 0.0075, 0.009), 10, 8, mats["ivory"], f"Leg.{tag}", arm=arm, col=col,
            )

    animate_biped(arm, sit_drop=0.044, is_elephant=True)
    return arm


FRIENDS_BUILDERS = {
    "kahoot_penguin":  build_kahoot_penguin,
    "kahoot_duck":     build_kahoot_duck,
    "kahoot_frog":     build_kahoot_frog,
    "kahoot_elephant": build_kahoot_elephant,
}
