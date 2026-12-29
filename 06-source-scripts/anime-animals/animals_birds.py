"""
3 Cute Chibi Anime Birds for the 12-Animal 3D Rigged & Animated Pack (Blender 5.1.2).

Exports:
  - BIRDS_SPECS:    list of 3 metadata dicts (id, name, nameKm, category, heightM)
  - BIRDS_BUILDERS: dict mapping id -> builder(mats, col, prefix=...)

Conventions (inherited from animal_core.py):
  - Meters, Z-up, birds face -Y (exports to +Z in glTF/GLB)
  - Bird's LEFT  = +X
  - Bird's RIGHT = -X
  - Lowest webbed foot sole rests FLUSH at Z = 0.000 in Idle
  - 100% bone-weighted, smooth shaded, zero empty materials
  - All 3 use create_biped_rig + animate_biped(..., is_bird=True)
"""

import math
import bpy
import bmesh
from mathutils import Vector, Euler

from animal_core import (
    _link,
    _bind,
    _assign_mat,
    part_ellipsoid,
    part_capsule,
    part_cone,
    add_anime_face,
    create_biped_rig,
    animate_biped,
)


BIRDS_SPECS = [
    {
        "id": "anime_penguin",
        "name": "Cute Anime Baby Penguin",
        "nameKm": "ភេនឃ្វីនតូច",
        "category": "birds",
        "heightM": 0.46,
    },
    {
        "id": "anime_duck",
        "name": "Cute Anime Yellow Duckling",
        "nameKm": "ទាតូច",
        "category": "birds",
        "heightM": 0.40,
    },
    {
        "id": "anime_owl",
        "name": "Cute Anime Forest Owl",
        "nameKm": "ទីទុយតូច",
        "category": "birds",
        "heightM": 0.46,
    },
]


# ---------------------------------------------------------------------------
# Local Geometry Helpers (100% bone-weighted, smooth shaded)
# ---------------------------------------------------------------------------
def _ellipsoid_front_y(ctr, radii, x, z):
    """Return the frontmost (-Y) surface Y of an axis-aligned ellipsoid at (x, z)."""
    cx, cy, cz = ctr
    rx, ry, rz = radii
    nx = max(-0.95, min(0.95, (x - cx) / max(rx, 1e-4)))
    nz = max(-0.95, min(0.95, (z - cz) / max(rz, 1e-4)))
    rem = max(0.02, 1.0 - nx * nx - nz * nz)
    return cy - ry * math.sqrt(rem)


def _part_torus(name, center, major_r, minor_rx, minor_rz, seg_u, seg_v, mat, bone, arm, col,
                rot_xyz=(0.0, 0.0, 0.0), wave_amp=0.0, wave_freq=2):
    """Build a smooth closed torus ring (used for cozy knit penguin scarf)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)

    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rings = []
    for i in range(seg_u):
        u = 2.0 * math.pi * i / seg_u
        cu, su = math.cos(u), math.sin(u)
        dz_wave = wave_amp * math.sin(u * wave_freq)
        ring = []
        for j in range(seg_v):
            v = 2.0 * math.pi * j / seg_v
            cv, sv = math.cos(v), math.sin(v)
            r = major_r + minor_rx * cv
            p = Vector((r * cu, r * su, minor_rz * sv + dz_wave))
            ring.append(bm.verts.new(rot_m @ p + ctr))
        rings.append(ring)

    for i in range(seg_u):
        inext = (i + 1) % seg_u
        for j in range(seg_v):
            jnext = (j + 1) % seg_v
            bm.faces.new((
                rings[i][j],
                rings[inext][j],
                rings[inext][jnext],
                rings[i][jnext],
            ))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def _part_teardrop(name, center, radii, taper, seg_u, seg_v, mat, bone, arm, col,
                   rot_xyz=(0.0, 0.0, 0.0)):
    """Soft rounded teardrop scallop (narrower at top +Z, rounder at bottom -Z)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        zn = v.co.z
        scale_xy = 1.0 - taper * max(0.0, zn) + 0.14 * max(0.0, -zn)
        p = Vector((v.co.x * radii[0] * scale_xy, v.co.y * radii[1], v.co.z * radii[2]))
        v.co = rot_m @ p + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def _add_webbed_foot(prefix, tag, sx, leg_x, mat, arm, col,
                     pad_len=0.064, pad_w=0.044, pad_h=0.022,
                     toe_len=0.056, ankle_top_z=0.088, ankle_r=0.024):
    """Chunky plush webbed bird foot with sole flattened flush at Z = 0.000."""
    bone = f"Leg.{tag}"
    fx = sx * leg_x

    # Short sturdy ankle tucked solidly up into lower belly
    part_capsule(
        f"{prefix}_Ankle_{tag}",
        (fx, 0.004, 0.014),
        (fx, 0.006, ankle_top_z),
        ankle_r * 1.08,
        ankle_r * 0.94,
        14,
        mat,
        bone,
        arm,
        col,
    )

    # Main flattened webbed sole pad
    part_ellipsoid(
        f"{prefix}_FootPad_{tag}",
        (fx, -0.026, 0.014),
        (pad_w, pad_len, pad_h),
        16,
        10,
        mat,
        bone,
        arm,
        col,
        flatten_bottom_z=0.0,
    )

    # 3 cute splayed webbed toes fanned gently forward (-Y)
    toe_specs = [
        ("Inner", -sx * 0.024, -0.062, -sx * 0.24, toe_len * 0.90),
        ("Mid",    0.0,        -0.072,  0.0,       toe_len),
        ("Outer",  sx * 0.026, -0.060,  sx * 0.30, toe_len * 0.92),
    ]
    for tname, dx, ty, yaw, tlen in toe_specs:
        part_ellipsoid(
            f"{prefix}_Toe{tname}_{tag}",
            (fx + dx, ty, 0.012),
            (0.017, tlen * 0.54, 0.017),
            12,
            8,
            mat,
            bone,
            arm,
            col,
            rot_xyz=(0.0, 0.0, yaw),
            flatten_bottom_z=0.0,
        )


def _part_face_mask_disc(name, head_ctr, head_radii, arch_specs, pride, seg_u, seg_v,
                         mat, arm, col):
    """Build a single-side curved front plush face patch conforming tightly to
    head_ctr/head_radii so eyes, blush, and beak never clip or get buried.

    arch_specs: list of (cx_off, cz_off, rx_a, rz_a) lobes in head-local XZ.
    pride: exact outward (-Y) offset in meters past the head ellipsoid surface.
    """
    hx, hy, hz = head_ctr
    rx, ry, rz = head_radii
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)

    bm = bmesh.new()
    for idx, (ox, oz, ax, az) in enumerate(arch_specs):
        sub = bmesh.new()
        bmesh.ops.create_uvsphere(sub, u_segments=seg_u, v_segments=seg_v, radius=1.0)
        for v in sub.verts:
            lx = ox + v.co.x * ax
            lz = oz + v.co.z * az
            nx = max(-0.92, min(0.92, lx / max(rx, 1e-4)))
            nz = max(-0.92, min(0.92, lz / max(rz, 1e-4)))
            surf_y = hy - ry * math.sqrt(max(0.04, 1.0 - nx * nx - nz * nz))
            # v.co.y < 0 is front face; v.co.y > 0 nests cleanly inside head
            if v.co.y < 0.0:
                ly = surf_y + pride * v.co.y
            else:
                ly = surf_y + 0.020 * v.co.y
            v.co = Vector((hx + lx, ly, hz + lz))
        # Transfer lobe into main bmesh
        sub.verts.index_update()
        vert_map = [bm.verts.new(v.co) for v in sub.verts]
        for f in sub.faces:
            bm.faces.new([vert_map[v.index] for v in f.verts])
        sub.free()

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, "Head")
    return obj


# ---------------------------------------------------------------------------
# 1. Cute Anime Baby Penguin
# ---------------------------------------------------------------------------
def build_anime_penguin(mats, col, prefix="AnimePenguin"):
    body_z = 0.205
    head_ctr = (0.0, -0.005, 0.344)
    head_radii = (0.126, 0.114, 0.116)  # Crown reaches Z = 0.460 m
    arm_pos_l = (0.126, 0.0, 0.258)
    leg_x = 0.068
    leg_top_z = 0.092
    tail_pos = (0.0, 0.118, 0.104)

    arm = create_biped_rig(
        prefix, col,
        body_z=body_z,
        head_pos=(0.0, -0.004, 0.305),
        arm_pos_l=arm_pos_l,
        leg_x=leg_x,
        leg_top_z=leg_top_z,
        ear_pos_l=None,
        tail_pos=tail_pos,
    )

    # Plump egg-shaped penguin body
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.006, 0.194),
        (0.144, 0.132, 0.158),
        26, 18,
        mats["fur_penguin_blue"], "Body", arm, col,
    )
    # Soft chubby lower-pear fullness for unmistakable baby penguin silhouette
    part_ellipsoid(
        f"{prefix}_BodyLower",
        (0.0, 0.008, 0.148),
        (0.150, 0.135, 0.112),
        24, 16,
        mats["fur_penguin_blue"], "Body", arm, col,
    )
    # Bright white rounded belly patch
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, -0.056, 0.162),
        (0.112, 0.088, 0.124),
        24, 16,
        mats["fur_white"], "Body", arm, col,
    )
    # Cute white chest crest peeking softly below the red scarf
    part_ellipsoid(
        f"{prefix}_Chest",
        (0.0, -0.048, 0.236),
        (0.092, 0.086, 0.058),
        20, 14,
        mats["fur_white"], "Body", arm, col,
    )

    # Oversized chibi head
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr,
        head_radii,
        26, 18,
        mats["fur_penguin_blue"], "Head", arm, col,
    )

    # Cute white heart / double-arch face patch hugging head cleanly (4.5 mm proud)
    _part_face_mask_disc(
        f"{prefix}_FacePatch",
        head_ctr,
        head_radii,
        arch_specs=[
            ( 0.044,  0.002, 0.060, 0.068),  # Left arch
            (-0.044,  0.002, 0.060, 0.068),  # Right arch
            ( 0.0,   -0.036, 0.086, 0.048),  # Smooth lower chin/cheek bridge
        ],
        pride=0.0045,
        seg_u=20,
        seg_v=14,
        mat=mats["fur_white"],
        arm=arm,
        col=col,
    )

    # Big sparkling blue anime eyes + rosy blush
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr=head_ctr,
        head_radii=head_radii,
        iris_key="iris_blue",
        eye_sep=0.40,
        eye_z_off=0.04,
        eye_scale=1.18,
        nose_mat_key=None,
        has_mouth=False,
        has_blush=True,
        face_y_pad=0.012,
    )

    # Cute rounded orange baby penguin bill projecting from -Y center
    beak_z = head_ctr[2] - 0.022
    beak_y = _ellipsoid_front_y(head_ctr, head_radii, 0.0, beak_z)
    part_ellipsoid(
        f"{prefix}_BeakUpper",
        (0.0, beak_y - 0.022, beak_z + 0.002),
        (0.028, 0.034, 0.016),
        16, 12,
        mats["beak_orange"], "Head", arm, col,
        rot_xyz=(0.20, 0.0, 0.0),
    )
    part_ellipsoid(
        f"{prefix}_BeakLower",
        (0.0, beak_y - 0.016, beak_z - 0.008),
        (0.022, 0.024, 0.011),
        14, 10,
        mats["beak_orange"], "Head", arm, col,
        rot_xyz=(0.06, 0.0, 0.0),
    )

    # Cozy red knit scarf wrapped snugly around neck + trailing front-left tail
    _part_torus(
        f"{prefix}_ScarfRing",
        center=(0.0, -0.002, 0.270),
        major_r=0.114,
        minor_rx=0.026,
        minor_rz=0.022,
        seg_u=32,
        seg_v=14,
        mat=mats["collar_red"],
        bone="Body",
        arm=arm,
        col=col,
        rot_xyz=(0.06, 0.0, 0.0),
        wave_amp=0.004,
        wave_freq=2,
    )
    # Soft knot fold on front-left (+X, -Y)
    part_ellipsoid(
        f"{prefix}_ScarfKnot",
        (0.064, -0.106, 0.262),
        (0.028, 0.022, 0.024),
        14, 10,
        mats["collar_red"], "Body", arm, col,
        rot_xyz=(0.1, 0.2, -0.45),
    )
    # Short trailing red scarf tail draping smoothly down front-left chest
    part_capsule(
        f"{prefix}_ScarfTailTop",
        (0.064, -0.112, 0.256),
        (0.072, -0.130, 0.208),
        0.023, 0.025,
        14,
        mats["collar_red"], "Body", arm, col,
        scale_xy=(1.15, 0.52),
    )
    part_ellipsoid(
        f"{prefix}_ScarfTailTip",
        (0.076, -0.132, 0.194),
        (0.028, 0.013, 0.026),
        14, 10,
        mats["collar_red"], "Body", arm, col,
        rot_xyz=(-0.12, -0.12, -0.20),
    )

    # Flat paddle penguin flippers (ready to flap!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Flipper_{tag}",
            (sx * 0.156, 0.004, 0.204),
            (0.024, 0.056, 0.098),
            16, 12,
            mats["fur_penguin_blue"], f"Arm.{tag}", arm, col,
            rot_xyz=(0.08, -sx * 0.42, 0.0),
        )
        # Soft shoulder join pad so no gap appears when flapping high
        part_ellipsoid(
            f"{prefix}_Shoulder_{tag}",
            (sx * 0.128, 0.002, 0.256),
            (0.032, 0.044, 0.038),
            12, 10,
            mats["fur_penguin_blue"], f"Arm.{tag}", arm, col,
        )

    # Tiny blue stub tail
    part_cone(
        f"{prefix}_Tail",
        (0.0, 0.112, 0.106),
        (0.0, 0.168, 0.122),
        0.042, 0.016,
        12,
        mats["fur_penguin_blue"], "Tail", arm, col,
        scale_xy=(1.25, 0.65),
    )

    # Chunky orange webbed feet flattened flush at Z = 0.000
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        _add_webbed_foot(
            prefix, tag, sx, leg_x, mats["beak_orange"], arm, col,
            pad_len=0.064, pad_w=0.044, pad_h=0.022,
            toe_len=0.054, ankle_top_z=leg_top_z, ankle_r=0.026,
        )

    animate_biped(arm, sit_drop=0.045, is_bird=True)
    return arm


# ---------------------------------------------------------------------------
# 2. Cute Anime Yellow Duckling
# ---------------------------------------------------------------------------
def build_anime_duck(mats, col, prefix="AnimeDuck"):
    body_z = 0.175
    head_ctr = (0.0, -0.018, 0.284)
    head_radii = (0.110, 0.104, 0.095)  # Head crown Z = 0.379; tuft tops ~0.410 m
    arm_pos_l = (0.112, 0.008, 0.200)
    leg_x = 0.062
    leg_top_z = 0.082
    tail_pos = (0.0, 0.118, 0.136)

    arm = create_biped_rig(
        prefix, col,
        body_z=body_z,
        head_pos=(0.0, -0.012, 0.246),
        arm_pos_l=arm_pos_l,
        leg_x=leg_x,
        leg_top_z=leg_top_z,
        ear_pos_l=None,
        tail_pos=tail_pos,
    )

    # Plump sunny yellow duckling body (slightly fuller back-to-front)
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.014, 0.160),
        (0.128, 0.138, 0.116),
        26, 18,
        mats["fur_duck_yellow"], "Body", arm, col,
    )
    # Soft rounded chest / tummy puff
    part_ellipsoid(
        f"{prefix}_Belly",
        (0.0, -0.018, 0.146),
        (0.112, 0.110, 0.096),
        22, 14,
        mats["fur_duck_yellow"], "Body", arm, col,
    )

    # Oversized adorable round head
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr,
        head_radii,
        26, 18,
        mats["fur_duck_yellow"], "Head", arm, col,
    )

    # Cute bouncy head feather tuft (2 tiny curved yellow cones on top of head!)
    # Tuft 1 (slightly taller, curving gently right/back)
    part_cone(
        f"{prefix}_TuftA_Base",
        (0.006, -0.016, 0.368),
        (0.014, -0.004, 0.396),
        0.019, 0.013,
        12,
        mats["fur_duck_yellow"], "Head", arm, col,
    )
    part_cone(
        f"{prefix}_TuftA_Tip",
        (0.014, -0.004, 0.393),
        (0.022,  0.018, 0.414),
        0.013, 0.004,
        10,
        mats["fur_duck_yellow"], "Head", arm, col,
    )
    # Tuft 2 (smaller companion curl curving slightly left/back)
    part_cone(
        f"{prefix}_TuftB_Base",
        (-0.012, -0.010, 0.364),
        (-0.020,  0.002, 0.388),
        0.016, 0.011,
        12,
        mats["fur_duck_yellow"], "Head", arm, col,
    )
    part_cone(
        f"{prefix}_TuftB_Tip",
        (-0.020, 0.002, 0.386),
        (-0.028, 0.022, 0.402),
        0.011, 0.0035,
        10,
        mats["fur_duck_yellow"], "Head", arm, col,
    )

    # Big sparkling brown anime eyes + rosy blush
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr=head_ctr,
        head_radii=head_radii,
        iris_key="iris_brown",
        eye_sep=0.40,
        eye_z_off=0.06,
        eye_scale=1.16,
        nose_mat_key=None,
        has_mouth=False,
        has_blush=True,
        face_y_pad=0.010,
    )

    # Cute wide flat rounded orange duck bill!
    bill_z = head_ctr[2] - 0.028
    bill_y = _ellipsoid_front_y(head_ctr, head_radii, 0.0, bill_z)
    part_ellipsoid(
        f"{prefix}_BillUpper",
        (0.0, bill_y - 0.022, bill_z + 0.003),
        (0.048, 0.036, 0.015),
        20, 12,
        mats["beak_orange"], "Head", arm, col,
        rot_xyz=(0.08, 0.0, 0.0),
    )
    # Soft rounded lip crest at base of upper bill
    part_ellipsoid(
        f"{prefix}_BillLip",
        (0.0, bill_y - 0.008, bill_z + 0.010),
        (0.038, 0.024, 0.012),
        16, 10,
        mats["beak_orange"], "Head", arm, col,
    )
    # Smaller happy lower bill nestled underneath
    part_ellipsoid(
        f"{prefix}_BillLower",
        (0.0, bill_y - 0.016, bill_z - 0.009),
        (0.039, 0.028, 0.011),
        18, 10,
        mats["beak_orange"], "Head", arm, col,
        rot_xyz=(-0.05, 0.0, 0.0),
    )

    # Cute flapping yellow duckling wings with layered tip feathers
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Wing_{tag}",
            (sx * 0.138, 0.014, 0.168),
            (0.026, 0.068, 0.056),
            16, 12,
            mats["fur_duck_yellow"], f"Arm.{tag}", arm, col,
            rot_xyz=(0.24, -sx * 0.34, sx * 0.12),
        )
        part_ellipsoid(
            f"{prefix}_WingTip_{tag}",
            (sx * 0.146, 0.060, 0.172),
            (0.018, 0.042, 0.030),
            12, 10,
            mats["fur_duck_yellow"], f"Arm.{tag}", arm, col,
            rot_xyz=(0.42, -sx * 0.28, sx * 0.18),
        )
        part_ellipsoid(
            f"{prefix}_WingShoulder_{tag}",
            (sx * 0.114, 0.006, 0.198),
            (0.028, 0.040, 0.034),
            12, 10,
            mats["fur_duck_yellow"], f"Arm.{tag}", arm, col,
        )

    # Tiny cute upturned duck tail
    part_cone(
        f"{prefix}_Tail",
        (0.0, 0.112, 0.138),
        (0.0, 0.184, 0.194),
        0.052, 0.016,
        14,
        mats["fur_duck_yellow"], "Tail", arm, col,
        scale_xy=(1.22, 0.72),
    )
    part_ellipsoid(
        f"{prefix}_TailBase",
        (0.0, 0.120, 0.146),
        (0.056, 0.044, 0.040),
        14, 10,
        mats["fur_duck_yellow"], "Tail", arm, col,
    )

    # Chunky orange webbed feet flattened flush at Z = 0.000
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        _add_webbed_foot(
            prefix, tag, sx, leg_x, mats["beak_orange"], arm, col,
            pad_len=0.062, pad_w=0.044, pad_h=0.020,
            toe_len=0.054, ankle_top_z=leg_top_z, ankle_r=0.023,
        )

    animate_biped(arm, sit_drop=0.040, is_bird=True)
    return arm


# ---------------------------------------------------------------------------
# 3. Cute Anime Forest Owl
# ---------------------------------------------------------------------------
def build_anime_owl(mats, col, prefix="AnimeOwl"):
    body_z = 0.205
    head_ctr = (0.0, -0.004, 0.326)
    head_radii = (0.140, 0.122, 0.112)  # Head crown Z = 0.438; ear tufts ~0.468 m
    arm_pos_l = (0.134, 0.006, 0.244)
    leg_x = 0.064
    leg_top_z = 0.090
    ear_pos_l = (0.088, -0.006, 0.402)
    tail_pos = (0.0, 0.118, 0.106)

    arm = create_biped_rig(
        prefix, col,
        body_z=body_z,
        head_pos=(0.0, -0.004, 0.292),
        arm_pos_l=arm_pos_l,
        leg_x=leg_x,
        leg_top_z=leg_top_z,
        ear_pos_l=ear_pos_l,
        tail_pos=tail_pos,
    )

    # Chubby round cocoa feathered body
    part_ellipsoid(
        f"{prefix}_Body",
        (0.0, 0.008, 0.188),
        (0.148, 0.134, 0.148),
        26, 18,
        mats["fur_cocoa"], "Body", arm, col,
    )
    # Soft cream belly oval
    belly_ctr = (0.0, -0.062, 0.168)
    belly_radii = (0.114, 0.084, 0.114)
    part_ellipsoid(
        f"{prefix}_Belly",
        belly_ctr,
        belly_radii,
        24, 16,
        mats["fur_cream"], "Body", arm, col,
    )

    # 5 subtle caramel feather teardrop scallops across the cream belly
    scallop_positions = [
        (-0.048, 0.194,  0.22),
        ( 0.0,   0.198,  0.0),
        ( 0.048, 0.194, -0.22),
        (-0.028, 0.144,  0.14),
        ( 0.028, 0.144, -0.14),
    ]
    for idx, (sx_pos, sz_pos, roll_y) in enumerate(scallop_positions, start=1):
        sy_pos = _ellipsoid_front_y(belly_ctr, belly_radii, sx_pos, sz_pos)
        _part_teardrop(
            f"{prefix}_BellyFeather_{idx}",
            (sx_pos, sy_pos + 0.003, sz_pos),
            (0.017, 0.009, 0.024),
            taper=0.38,
            seg_u=14,
            seg_v=10,
            mat=mats["fur_caramel"],
            bone="Body",
            arm=arm,
            col=col,
            rot_xyz=(0.12, roll_y, 0.0),
        )

    # Wide round adorable cocoa owl head
    part_ellipsoid(
        f"{prefix}_Head",
        head_ctr,
        head_radii,
        26, 18,
        mats["fur_cocoa"], "Head", arm, col,
    )

    # Large round cream facial disc framing the giant amber anime eyes (4.5 mm proud)
    _part_face_mask_disc(
        f"{prefix}_FacialDisc",
        head_ctr,
        head_radii,
        arch_specs=[
            ( 0.050,  0.002, 0.072, 0.074),  # Left eye disc
            (-0.050,  0.002, 0.072, 0.074),  # Right eye disc
            ( 0.0,   -0.024, 0.088, 0.056),  # Center cheek/chin merge
        ],
        pride=0.0045,
        seg_u=22,
        seg_v=14,
        mat=mats["fur_cream"],
        arm=arm,
        col=col,
    )

    # Giant sparkling amber anime eyes + rosy blush
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr=head_ctr,
        head_radii=head_radii,
        iris_key="iris_amber",
        eye_sep=0.40,
        eye_z_off=0.04,
        eye_scale=1.32,
        nose_mat_key=None,
        has_mouth=False,
        has_blush=True,
        face_y_pad=0.014,
    )

    # Crisp little downward-pointing orange owl beak
    beak_z = head_ctr[2] - 0.018
    beak_y = _ellipsoid_front_y(head_ctr, head_radii, 0.0, beak_z)
    part_cone(
        f"{prefix}_Beak",
        (0.0, beak_y - 0.004, beak_z + 0.014),
        (0.0, beak_y - 0.032, beak_z - 0.024),
        0.020, 0.0045,
        14,
        mats["beak_orange"], "Head", arm, col,
        scale_xy=(0.95, 1.05),
    )
    # Soft rounded bridge blending beak cleanly into cream face disc
    part_ellipsoid(
        f"{prefix}_BeakBase",
        (0.0, beak_y - 0.009, beak_z + 0.008),
        (0.019, 0.015, 0.015),
        12, 10,
        mats["beak_orange"], "Head", arm, col,
    )

    # Cute angled cocoa ear tufts perched on top corners of head
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Ear.{tag}"
        part_cone(
            f"{prefix}_EarTuft_{tag}",
            (sx * 0.084, -0.008, 0.398),
            (sx * 0.146,  0.006, 0.466),
            0.036, 0.008,
            14,
            mats["fur_cocoa"], bone, arm, col,
            scale_xy=(1.08, 0.72),
        )
        # Cute smaller secondary fluff feather nested slightly behind the main tuft
        part_cone(
            f"{prefix}_EarTuftFluff_{tag}",
            (sx * 0.068,  0.004, 0.402),
            (sx * 0.108,  0.018, 0.448),
            0.026, 0.007,
            12,
            mats["fur_caramel"], bone, arm, col,
            scale_xy=(1.0, 0.68),
        )

    # Round feathered cocoa wings (with subtle caramel scalloped inner tips)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Arm.{tag}"
        part_ellipsoid(
            f"{prefix}_Wing_{tag}",
            (sx * 0.156, 0.012, 0.194),
            (0.032, 0.072, 0.088),
            18, 12,
            mats["fur_cocoa"], bone, arm, col,
            rot_xyz=(0.14, -sx * 0.30, sx * 0.08),
        )
        part_ellipsoid(
            f"{prefix}_WingShoulder_{tag}",
            (sx * 0.132, 0.006, 0.242),
            (0.034, 0.046, 0.040),
            12, 10,
            mats["fur_cocoa"], bone, arm, col,
        )
        # Subtle caramel wing feather accent tips
        for f_idx, (fy, fz) in enumerate([(0.048, 0.168), (0.028, 0.136), (0.004, 0.122)], start=1):
            part_ellipsoid(
                f"{prefix}_WingTip{f_idx}_{tag}",
                (sx * 0.162, fy, fz),
                (0.020, 0.028, 0.022),
                12, 8,
                mats["fur_caramel"], bone, arm, col,
                rot_xyz=(0.24, -sx * 0.26, 0.0),
            )

    # Tiny rounded cocoa tail fan (3 subtle feathers)
    for t_tag, tx, tz, yaw in [("L", 0.028, 0.114, 0.28), ("C", 0.0, 0.110, 0.0), ("R", -0.028, 0.114, -0.28)]:
        part_ellipsoid(
            f"{prefix}_Tail_{t_tag}",
            (tx, 0.136, tz),
            (0.026, 0.044, 0.020),
            12, 8,
            mats["fur_cocoa"], "Tail", arm, col,
            rot_xyz=(-0.22, 0.0, yaw),
        )

    # Cute little orange 3-toed bird feet flattened flush at Z = 0.000
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Leg.{tag}"
        fx = sx * leg_x
        part_capsule(
            f"{prefix}_LegStem_{tag}",
            (fx, 0.004, 0.016),
            (fx, 0.006, leg_top_z),
            0.022, 0.020,
            12,
            mats["beak_orange"], bone, arm, col,
        )
        # Small rounded foot heel pad
        part_ellipsoid(
            f"{prefix}_FootBase_{tag}",
            (fx, -0.004, 0.015),
            (0.028, 0.032, 0.018),
            14, 10,
            mats["beak_orange"], bone, arm, col,
            flatten_bottom_z=0.0,
        )
        # 3 distinct chunky rounded owl toes fanned forward
        for tname, dx, ty, yaw in [
            ("In",  -sx * 0.022, -0.044, -sx * 0.34),
            ("Mid",  0.0,        -0.054,  0.0),
            ("Out",  sx * 0.024, -0.044,  sx * 0.36),
        ]:
            part_ellipsoid(
                f"{prefix}_Toe{tname}_{tag}",
                (fx + dx, ty, 0.013),
                (0.013, 0.030, 0.015),
                12, 8,
                mats["beak_orange"], bone, arm, col,
                rot_xyz=(0.0, 0.0, yaw),
                flatten_bottom_z=0.0,
            )

    animate_biped(arm, sit_drop=0.042, is_bird=True)
    return arm


BIRDS_BUILDERS = {
    "anime_penguin": build_anime_penguin,
    "anime_duck": build_anime_duck,
    "anime_owl": build_anime_owl,
}
