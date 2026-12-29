"""
8 modular 3D school & classroom chair builders for Blender 5.1+:
  - 3 authentic Cambodian school & classroom chairs/bench (region='cambodia')
  - 5 modern & specialized international classroom chairs/stools (region='international')

Reuses shared helpers and base PBR materials from classroom_builders.py
and _strut_between from table_builders.py.

Coordinate conventions (Meters, Z-up in Blender -> Y-up in GLB):
  - Floor-placed, centered horizontally around (X=0, Y=0).
  - Lowest contact point rests flush at Z=0.000.
  - Primary seated-user front faces -Y (+Z in glTF/GLB), backrest on +Y.
"""

import math

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from classroom_builders import (
    _simple_mat,
    link_to_collection,
    apply_box_uv,
    set_sharp_edges_and_smooth,
    assign_single_mat,
    create_beveled_box,
    create_rounded_slab,
    create_cylinder,
    create_curve_tube,
    create_sphere,
    create_curved_panel,
)
from table_builders import _strut_between


# ---------------------------------------------------------------------------
# Chair Catalog Metadata (8 chairs)
# ---------------------------------------------------------------------------
CHAIR_SPECS = [
    # --- Authentic Cambodian Classroom Seating (3) ---
    {
        "id": "cambodia_wooden_chair",
        "name": "Cambodia Hardwood Classroom Chair",
        "nameKm": "កៅអីឈើសិស្ស",
        "category": "chairs",
        "region": "cambodia",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_wooden_bench",
        "name": "Cambodia Hardwood Double Bench",
        "nameKm": "បង់អង្គុយឈើ២នាក់",
        "category": "chairs",
        "region": "cambodia",
        "seats": 2,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_plastic_chair",
        "name": "Cambodia Blue Plastic School Chair",
        "nameKm": "កៅអីជ័រសាលា",
        "category": "chairs",
        "region": "cambodia",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    # --- Modern & Specialized International Seating (5) ---
    {
        "id": "lab_stool",
        "name": "Science Lab Stool",
        "category": "chairs",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "drafting_stool",
        "name": "Rolling Drafting Stool",
        "category": "chairs",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "folding_chair",
        "name": "Tubular Folding Chair",
        "category": "chairs",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "stackable_modern_chair",
        "name": "Modern Stackable Chair",
        "category": "chairs",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "reading_armchair",
        "name": "Library Reading Armchair",
        "category": "chairs",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
]


# ---------------------------------------------------------------------------
# Extra Chair Materials
# ---------------------------------------------------------------------------
def add_chair_materials(mats, tex_dir=None):
    mats["plastic_royal_blue"] = _simple_mat(
        "Plastic_RoyalBlue", (0.032, 0.165, 0.620), metallic=0.0, roughness=0.34, spec=0.45
    )
    mats["plastic_sage_teal"] = _simple_mat(
        "Plastic_SageTeal", (0.085, 0.340, 0.375), metallic=0.0, roughness=0.36, spec=0.42
    )
    mat_slate = _simple_mat(
        "Fabric_WarmSlate", (0.18, 0.21, 0.25), metallic=0.0, roughness=0.90, spec=0.15
    )
    bsdf_slate = mat_slate.node_tree.nodes.get("Principled BSDF")
    if bsdf_slate is not None and "Sheen Weight" in bsdf_slate.inputs:
        bsdf_slate.inputs["Sheen Weight"].default_value = 0.35
        bsdf_slate.inputs["Sheen Roughness"].default_value = 0.65
    mats["fabric_warm_slate"] = mat_slate
    mats["plastic_dark_grey"] = _simple_mat(
        "Plastic_DarkGrey", (0.14, 0.15, 0.17), metallic=0.0, roughness=0.45, spec=0.30
    )
    return mats


# ---------------------------------------------------------------------------
# Local Geometry Helpers
# ---------------------------------------------------------------------------
def _box_between(name, p0, p1, size_x, size_y, mat, col, parent,
                 bevel_w=0.0025, segments=2, only_vertical=False, uv_scale=(0.85, 1.15)):
    """Create a beveled rectangular member spanning accurately from p0 to p1."""
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    return create_beveled_box(
        name, (size_x, size_y, length), mid, bevel_w, segments, mat, col, parent,
        only_vertical=only_vertical, rot_xyz=quat.to_euler('XYZ'), uv_scale=uv_scale,
    )


def _tapered_strut_between(name, p0, p1, r0, r1, mat, col, parent, segs=18, bevel_w=0.0005):
    """Create a tapered circular strut spanning from p0 (radius r0) to p1 (radius r1)."""
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    return create_cylinder(
        name, r0, -length * 0.5, length * 0.5, (0, 0), segs, bevel_w, mat, col, parent,
        radius_top=r1, rot_xyz=quat.to_euler('XYZ'), loc_override=mid,
    )


def _create_torus_ring(name, major_r, minor_r, center_xyz, mat, col, parent,
                       major_segs=36, minor_segs=14):
    """Create a clean smooth manifold circular footrest ring."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.parent = parent

    bm = bmesh.new()
    rings = []
    for i in range(major_segs):
        theta = (2.0 * math.pi * i) / major_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_segs):
            phi = (2.0 * math.pi * j) / minor_segs
            r = major_r + minor_r * math.cos(phi)
            z = minor_r * math.sin(phi)
            ring.append(bm.verts.new((r * ct, r * st, z)))
        rings.append(ring)

    for i in range(major_segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % major_segs]
        for j in range(minor_segs):
            jn = (j + 1) % minor_segs
            bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=2.0, scale_v=2.0)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _create_contoured_seat(name, width, depth, thickness, center_xyz, mat, col, parent,
                           dip=0.012, lip_drop=0.024, corner_r=0.048, segs_x=18, segs_y=16,
                           rot_x_rad=0.0):
    """Create a smooth molded ergonomic seat pan with rounded corners, subtle dip, and waterfall -Y lip."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler((rot_x_rad, 0.0, 0.0), 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    hw = width * 0.5
    hd = depth * 0.5
    ht = thickness * 0.5
    cr = min(corner_r, hw * 0.45, hd * 0.45)

    def _xy_round(ix, iy):
        u = -1.0 + 2.0 * (ix / segs_x)
        v = -1.0 + 2.0 * (iy / segs_y)
        x = u * hw
        y = v * hd
        # Soft squircle-style rounding near corners
        dx = max(abs(x) - (hw - cr), 0.0)
        dy = max(abs(y) - (hd - cr), 0.0)
        if dx > 0.0 and dy > 0.0:
            dist = math.hypot(dx, dy)
            if dist > cr:
                scale = cr / dist
                x = math.copysign((hw - cr) + dx * scale, x)
                y = math.copysign((hd - cr) + dy * scale, y)
        return x, y, u, v

    top_grid = []
    bot_grid = []
    for iy in range(segs_y + 1):
        row_t = []
        row_b = []
        for ix in range(segs_x + 1):
            x, y, u, v = _xy_round(ix, iy)
            # Subtle thigh/sit-well contour + downward waterfall lip on front (-Y, v < -0.55)
            side_raise = 0.006 * (u * u)
            well_dip = -dip * (1.0 - min(1.0, (u * u) * 0.85)) * math.exp(-((v - 0.12) / 0.58) ** 2)
            lip_t = max(0.0, (-v - 0.52) / 0.48)
            waterfall = -lip_drop * (lip_t ** 1.85)
            rear_kick = 0.008 * (max(0.0, (v - 0.62) / 0.38) ** 1.6)
            zc = side_raise + well_dip + waterfall + rear_kick
            row_t.append(bm.verts.new((x, y, zc + ht)))
            row_b.append(bm.verts.new((x, y, zc - ht)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for iy in range(segs_y):
        for ix in range(segs_x):
            bm.faces.new((
                top_grid[iy][ix], top_grid[iy][ix + 1],
                top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix],
            ))
            bm.faces.new((
                bot_grid[iy][ix + 1], bot_grid[iy][ix],
                bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1],
            ))

    # Stitch outer perimeter wall cleanly
    for ix in range(segs_x):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        bm.faces.new((bot_grid[segs_y][ix + 1], bot_grid[segs_y][ix], top_grid[segs_y][ix], top_grid[segs_y][ix + 1]))
    for iy in range(segs_y):
        bm.faces.new((bot_grid[iy + 1][0], bot_grid[iy][0], top_grid[iy][0], top_grid[iy + 1][0]))
        bm.faces.new((bot_grid[iy][segs_x], bot_grid[iy + 1][segs_x], top_grid[iy + 1][segs_x], top_grid[iy][segs_x]))

    # Gentle rim bevel for realistic molded edge highlights
    perim_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40.0)
    ]
    if perim_edges:
        bmesh.ops.bevel(
            bm, geom=perim_edges, offset=min(thickness * 0.28, 0.0045),
            segments=2, profile=0.5, affect='EDGES', clamp_overlap=True,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=1.2, scale_v=1.2)
    set_sharp_edges_and_smooth(obj, angle_deg=42.0, add_edge_split=True)
    return obj


def _create_curved_slat(name, width, height, thickness, curve_depth, center_xyz, tilt_x_rad,
                        mat, col, parent, arch_z=0.0, segs_u=18, bevel_w=0.0025):
    """Create a horizontal backrest slat curving concave toward -Y, with optional vertical arch."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler((tilt_x_rad, 0.0, 0.0), 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    hw = width * 0.5
    hh = height * 0.5
    ht = thickness * 0.5

    front_bot, front_top, back_bot, back_top = [], [], [], []
    for i in range(segs_u + 1):
        t = i / segs_u
        u = 2.0 * t - 1.0  # -1..+1
        x = u * hw
        # Concave toward -Y: center bows backward (+Y) relative to outer ends
        y_off = curve_depth * (1.0 - u * u)
        z_off = arch_z * (1.0 - u * u)
        front_bot.append(bm.verts.new((x, y_off - ht, z_off - hh)))
        front_top.append(bm.verts.new((x, y_off - ht, z_off + hh)))
        back_bot.append(bm.verts.new((x,  y_off + ht, z_off - hh)))
        back_top.append(bm.verts.new((x,  y_off + ht, z_off + hh)))

    for i in range(segs_u):
        bm.faces.new((front_bot[i], front_bot[i + 1], front_top[i + 1], front_top[i]))
        bm.faces.new((back_bot[i + 1], back_bot[i], back_top[i], back_top[i + 1]))
        bm.faces.new((front_top[i], front_top[i + 1], back_top[i + 1], back_top[i]))
        bm.faces.new((back_bot[i], back_bot[i + 1], front_bot[i + 1], front_bot[i]))

    bm.faces.new((back_bot[0], front_bot[0], front_top[0], back_top[0]))
    bm.faces.new((front_bot[-1], back_bot[-1], back_top[-1], front_top[-1]))

    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=min(bevel_w, thickness * 0.35),
            segments=2, profile=0.5, affect='EDGES', clamp_overlap=True,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=1.0, scale_v=1.3, wood_axis="X")
    set_sharp_edges_and_smooth(obj, angle_deg=38.0, add_edge_split=True)
    return obj


def _create_caster(name, wheel_r, x, y, socket_z, mats, col, parent, yaw=0.0):
    """Twin-wheel rubber caster resting flush at Z=0.000, stem reaching socket_z."""
    cz = wheel_r
    c_off = 0.011
    nx, ny = -math.sin(yaw), math.cos(yaw)
    tx, ty = math.cos(yaw), math.sin(yaw)

    # Slight swivel offset behind stem pivot for realism
    wx = x + tx * 0.008
    wy = y + ty * 0.008
    for wtag, side in [("L", -1.0), ("R", 1.0)]:
        lx = wx + nx * (side * c_off)
        ly = wy + ny * (side * c_off)
        create_cylinder(
            f"{name}_Wheel_{wtag}", wheel_r, -0.0055, 0.0055, (0, 0), 20, 0.0018,
            mats["rubber"], col, parent,
            rot_xyz=(math.pi * 0.5, 0.0, yaw), loc_override=(lx, ly, cz),
        )
        create_cylinder(
            f"{name}_Hub_{wtag}", wheel_r * 0.44, -0.0065, 0.0065, (0, 0), 14, 0.0005,
            mats["chrome"], col, parent,
            rot_xyz=(math.pi * 0.5, 0.0, yaw), loc_override=(lx, ly, cz),
        )

    # Axle + steel fork hood + chrome vertical stem
    create_cylinder(
        f"{name}_Axle", 0.0045, -c_off - 0.006, c_off + 0.006, (0, 0), 12, 0.0,
        mats["chrome"], col, parent,
        rot_xyz=(math.pi * 0.5, 0.0, yaw), loc_override=(wx, wy, cz),
    )
    create_beveled_box(
        f"{name}_Hood", (0.028, 0.028, wheel_r * 0.95),
        (0.5 * (x + wx), 0.5 * (y + wy), cz + wheel_r * 0.55),
        0.003, 2, mats["steel"], col, parent, rot_xyz=(0.0, 0.0, yaw),
    )
    create_cylinder(
        f"{name}_Stem", 0.0055, cz + wheel_r * 0.72, socket_z, (x, y), 14, 0.0005,
        mats["chrome"], col, parent,
    )


# ---------------------------------------------------------------------------
# 1. Cambodia Hardwood Classroom Chair (~0.42 x 0.44 x 0.80 m, seat 0.45 m)
# ---------------------------------------------------------------------------
def build_cambodia_wooden_chair(mats, col, prefix="KH_WC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    rb = mats["rubber"]

    lx = 0.175
    y_f = -0.170
    y_b_bot = 0.180
    y_b_seat = 0.155
    y_b_top = 0.202
    z_glide_top = 0.008
    z_seat_bot = 0.426
    z_seat_top = 0.450
    z_top = 0.800

    for tag, sx in [("L", -lx), ("R", lx)]:
        # Dark rubber floor glides flush at Z=0.000..0.008
        create_cylinder(f"{prefix}_GlideF_{tag}", 0.017, 0.000, z_glide_top, (sx, y_f), 18, 0.0015, rb, col, root)
        create_cylinder(f"{prefix}_GlideB_{tag}", 0.017, 0.000, z_glide_top, (sx, y_b_bot), 18, 0.0015, rb, col, root)

        # Front vertical hardwood leg
        create_beveled_box(
            f"{prefix}_LegF_{tag}", (0.034, 0.034, z_seat_bot - z_glide_top),
            (sx, y_f, 0.5 * (z_glide_top + z_seat_bot)), 0.003, 2, tk, col, root, only_vertical=True,
        )
        # Rear lower leg (slightly raked forward to seat joint)
        _box_between(
            f"{prefix}_LegB_{tag}", (sx, y_b_bot, z_glide_top), (sx, y_b_seat, z_seat_bot),
            0.034, 0.034, tk, col, root, bevel_w=0.003, segments=2,
        )
        # Rear upper backrest upright (angled back toward +Y)
        _box_between(
            f"{prefix}_BackPost_{tag}", (sx, y_b_seat, z_seat_bot - 0.004), (sx, y_b_top, z_top),
            0.034, 0.032, tk, col, root, bevel_w=0.003,
        )

        # Side upper apron rail & lower side stretcher
        y_str_b = y_b_bot + (y_b_seat - y_b_bot) * ((0.140 - z_glide_top) / (z_seat_bot - z_glide_top))
        _box_between(
            f"{prefix}_ApronSide_{tag}", (sx, y_f, 0.400), (sx, y_b_seat, 0.400),
            0.022, 0.050, tk, col, root, bevel_w=0.002,
        )
        _box_between(
            f"{prefix}_StretchSide_{tag}", (sx, y_f, 0.140), (sx, y_str_b, 0.140),
            0.020, 0.028, tk, col, root, bevel_w=0.002,
        )

    # Perimeter upper aprons (front & rear) + lower stretchers
    span_x = lx * 2.0 - 0.030
    create_beveled_box(f"{prefix}_ApronF", (span_x, 0.022, 0.050), (0.0, y_f, 0.400), 0.002, 2, tk, col, root)
    create_beveled_box(f"{prefix}_ApronB", (span_x, 0.022, 0.050), (0.0, y_b_seat, 0.400), 0.002, 2, tk, col, root)
    create_beveled_box(f"{prefix}_StretchF", (span_x, 0.022, 0.026), (0.0, y_f, 0.175), 0.002, 2, tk, col, root)
    y_str_b_low = y_b_bot + (y_b_seat - y_b_bot) * ((0.125 - z_glide_top) / (z_seat_bot - z_glide_top))
    create_beveled_box(f"{prefix}_StretchB", (span_x, 0.022, 0.026), (0.0, y_str_b_low, 0.125), 0.002, 2, tk, col, root)

    # Beveled solid teak seat (0.42 x 0.40 x 0.024, top at Z=0.450)
    create_rounded_slab(
        f"{prefix}_Seat", (0.420, 0.400, z_seat_top - z_seat_bot),
        (0.0, -0.005, 0.5 * (z_seat_bot + z_seat_top)),
        0.018, 0.004, tk, col, root, corner_segs=6, bevel_segs=3,
    )

    # 2 horizontal slatted teak backrest rails seated cleanly across rear uprights
    tilt = math.atan2(y_b_top - y_b_seat, z_top - z_seat_bot)
    for rtag, rz, rh in [("Low", 0.605, 0.072), ("High", 0.742, 0.092)]:
        ry = y_b_seat + (rz - z_seat_bot) * math.tan(tilt) - 0.012
        _create_curved_slat(
            f"{prefix}_BackSlat_{rtag}", lx * 2.0 + 0.024, rh, 0.020, 0.014,
            (0.0, ry, rz), -tilt, tk, col, root, arch_z=0.0, segs_u=16, bevel_w=0.003,
        )
    return root


# ---------------------------------------------------------------------------
# 2. Cambodia Hardwood Double Bench (~1.16 x 0.32 x 0.45 m)
# ---------------------------------------------------------------------------
def build_cambodia_wooden_bench(mats, col, prefix="KH_WB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    rb = mats["rubber"]

    # Thick beveled plank seat (1.16 x 0.32 x 0.032, top at Z=0.450)
    create_rounded_slab(
        f"{prefix}_SeatPlank", (1.160, 0.320, 0.032), (0.0, 0.0, 0.434),
        0.016, 0.004, tk, col, root, corner_segs=6, bevel_segs=3,
    )

    z_glide_top = 0.008
    z_cleat_bot = 0.388
    z_seat_bot = 0.422
    leg_x = 0.460
    y_bot = 0.130
    y_top = 0.096

    for tag, sx in [("L", -leg_x), ("R", leg_x)]:
        # Dark rubber glides flush at Z=0.000..0.008
        create_cylinder(f"{prefix}_GlideF_{tag}", 0.019, 0.000, z_glide_top, (sx, -y_bot), 18, 0.0015, rb, col, root)
        create_cylinder(f"{prefix}_GlideB_{tag}", 0.019, 0.000, z_glide_top, (sx,  y_bot), 18, 0.0015, rb, col, root)

        # Slightly splayed A-frame hardwood legs
        _box_between(
            f"{prefix}_LegF_{tag}", (sx, -y_bot, z_glide_top), (sx, -y_top, z_seat_bot),
            0.042, 0.042, tk, col, root, bevel_w=0.003,
        )
        _box_between(
            f"{prefix}_LegB_{tag}", (sx,  y_bot, z_glide_top), (sx,  y_top, z_seat_bot),
            0.042, 0.042, tk, col, root, bevel_w=0.003,
        )

        # Lower H/A-frame cross-brace at Z=0.145
        t_low = (0.145 - z_glide_top) / (z_seat_bot - z_glide_top)
        y_low = y_bot + (y_top - y_bot) * t_low
        create_beveled_box(
            f"{prefix}_SideBrace_{tag}", (0.036, y_low * 2.0 + 0.010, 0.044),
            (sx, 0.0, 0.145), 0.003, 2, tk, col, root,
        )
        # Upper cross-cleat flush under seat plank
        create_beveled_box(
            f"{prefix}_TopCleat_{tag}", (0.044, 0.256, z_seat_bot - z_cleat_bot),
            (sx, 0.0, 0.5 * (z_cleat_bot + z_seat_bot)), 0.003, 2, tk, col, root,
        )

    # Lower longitudinal footrest / stretcher rail
    create_beveled_box(
        f"{prefix}_FootStretcher", (leg_x * 2.0 - 0.020, 0.036, 0.044),
        (0.0, 0.0, 0.145), 0.003, 2, tk, col, root,
    )
    # Upper central apron spine under seat plank + diagonal carpentry knee braces
    create_beveled_box(
        f"{prefix}_ApronSpine", (leg_x * 2.0 - 0.020, 0.028, 0.068),
        (0.0, 0.0, 0.386), 0.002, 2, tk, col, root,
    )
    for tag, sign in [("L", -1.0), ("R", 1.0)]:
        _box_between(
            f"{prefix}_KneeBrace_{tag}",
            (sign * (leg_x - 0.012), 0.0, 0.270),
            (sign * (leg_x - 0.155), 0.0, 0.388),
            0.026, 0.028, tk, col, root, bevel_w=0.002,
        )
    return root


# ---------------------------------------------------------------------------
# 3. Cambodia Blue Plastic School Chair (~0.46 x 0.48 x 0.80 m, seat 0.45 m)
# ---------------------------------------------------------------------------
def build_cambodia_plastic_chair(mats, col, prefix="KH_PC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    pb = mats["plastic_royal_blue"]

    # Slightly splayed molded tubular tapered legs with rounded molded feet flush at Z=0.000
    legs = [
        ("FL", (-0.212, -0.212, 0.008), (-0.175, -0.168, 0.432)),
        ("FR", ( 0.212, -0.212, 0.008), ( 0.175, -0.168, 0.432)),
        ("BL", (-0.208,  0.218, 0.008), (-0.172,  0.155, 0.432)),
        ("BR", ( 0.208,  0.218, 0.008), ( 0.172,  0.155, 0.432)),
    ]
    for tag, p_bot, p_top in legs:
        create_cylinder(
            f"{prefix}_Foot_{tag}", 0.0155, 0.000, 0.012, (p_bot[0], p_bot[1]), 18, 0.002,
            pb, col, root, radius_top=0.0145,
        )
        _tapered_strut_between(
            f"{prefix}_Leg_{tag}", p_bot, p_top, 0.014, 0.022, pb, col, root, segs=20, bevel_w=0.0008,
        )

    # Molded arched front apron lip & side/rear stiffening ribs under seat
    _create_curved_slat(
        f"{prefix}_ApronF", 0.356, 0.036, 0.016, -0.012,
        (0.0, -0.170, 0.415), 0.0, pb, col, root, arch_z=0.008, segs_u=16, bevel_w=0.003,
    )
    for tag, sign in [("L", -1.0), ("R", 1.0)]:
        _box_between(
            f"{prefix}_ApronSide_{tag}", (sign * 0.174, -0.165, 0.416), (sign * 0.172, 0.152, 0.416),
            0.014, 0.034, pb, col, root, bevel_w=0.003,
        )
    create_beveled_box(
        f"{prefix}_ApronB", (0.344, 0.014, 0.034), (0.0, 0.154, 0.416), 0.003, 2, pb, col, root,
    )

    # Contoured royal-blue polypropylene seat pan (top ~0.450, waterfall lip on -Y)
    _create_contoured_seat(
        f"{prefix}_Seat", 0.432, 0.416, 0.016, (0.0, -0.010, 0.442),
        pb, col, root, dip=0.010, lip_drop=0.024, corner_r=0.052, segs_x=20, segs_y=18,
    )

    # Sweeping molded backrest side ribs curving up into continuous top arch
    create_curve_tube(
        f"{prefix}_BackFrame",
        [
            ((-0.172, 0.155, 0.428), (-0.172, 0.145, 0.405), (-0.178, 0.172, 0.510)),
            ((-0.184, 0.205, 0.650), (-0.183, 0.194, 0.575), (-0.186, 0.214, 0.720)),
            ((-0.174, 0.222, 0.774), (-0.184, 0.221, 0.755), (-0.145, 0.232, 0.794)),
            (( 0.000, 0.238, 0.796), (-0.085, 0.238, 0.796), ( 0.085, 0.238, 0.796)),
            (( 0.174, 0.222, 0.774), ( 0.145, 0.232, 0.794), ( 0.184, 0.221, 0.755)),
            (( 0.184, 0.205, 0.650), ( 0.186, 0.214, 0.720), ( 0.183, 0.194, 0.575)),
            (( 0.172, 0.155, 0.428), ( 0.178, 0.172, 0.510), ( 0.172, 0.145, 0.405)),
        ],
        0.015, pb, col, root, bevel_res=10, res_u=20,
    )

    # 3 curved horizontal vented/arched slats hugging the backrest frame
    slats = [
        ("Low", 0.182, 0.555, 0.056, 0.014),
        ("Mid", 0.202, 0.652, 0.056, 0.016),
        ("Top", 0.216, 0.746, 0.062, 0.018),
    ]
    for stag, sy, sz, sh, arch in slats:
        _create_curved_slat(
            f"{prefix}_BackSlat_{stag}", 0.362, sh, 0.013, 0.028,
            (0.0, sy, sz), -math.radians(9.5), pb, col, root,
            arch_z=arch, segs_u=20, bevel_w=0.003,
        )
    return root


# ---------------------------------------------------------------------------
# 4. Science Lab Stool (~0.38 x 0.38 x 0.64 m)
# ---------------------------------------------------------------------------
def build_lab_stool(mats, col, prefix="LAB_ST"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Round beveled honey-oak seat (Ø 0.34 m, Z = 0.614..0.640)
    create_cylinder(
        f"{prefix}_Seat", 0.170, 0.614, 0.640, (0.0, 0.0), 40, 0.006, mats["wood"], col, root,
    )
    # Steel under-seat mounting flange plate + rim ring
    create_cylinder(
        f"{prefix}_MountPlate", 0.122, 0.602, 0.614, (0.0, 0.0), 32, 0.002, mats["steel"], col, root,
    )

    r_bot = 0.175
    r_top = 0.110
    z_bot = 0.014
    z_top = 0.614
    z_ring = 0.220
    # Exact leg radial distance at footrest height Z = 0.220
    r_ring = r_bot + (r_top - r_bot) * ((z_ring - z_bot) / (z_top - z_bot))

    for i in range(4):
        ang = math.radians(45.0 + 90.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        p_bot = (ca * r_bot, sa * r_bot, z_bot)
        p_top = (ca * r_top, sa * r_top, z_top)

        # Splayed steel leg
        _strut_between(f"{prefix}_Leg_{i}", p_bot, p_top, 0.012, mats["steel"], col, root, segs=18)
        # Rubber foot flush at Z=0.000
        create_cylinder(
            f"{prefix}_Foot_{i}", 0.017, 0.000, 0.022, (p_bot[0], p_bot[1]), 20, 0.0025,
            mats["rubber"], col, root, radius_top=0.0145,
        )
        # Subtle chrome weld collar where footrest ring meets leg
        create_sphere(
            f"{prefix}_RingWeld_{i}", 0.0145, (ca * r_ring, sa * r_ring, z_ring),
            mats["chrome"], col, root, u_seg=12, v_seg=8,
        )
        # Under-seat mounting rivet cap
        create_cylinder(
            f"{prefix}_MountCap_{i}", 0.014, 0.596, 0.604, (ca * r_top, sa * r_top), 14, 0.001,
            mats["chrome"], col, root,
        )

    # Circular chrome footrest ring at Z = 0.220 m
    _create_torus_ring(
        f"{prefix}_FootRing", r_ring, 0.0095, (0.0, 0.0, z_ring),
        mats["chrome"], col, root, major_segs=40, minor_segs=14,
    )
    return root


# ---------------------------------------------------------------------------
# 5. Rolling Drafting Stool (~0.54 x 0.54 x 0.90 m, seat 0.62 m)
# ---------------------------------------------------------------------------
def build_drafting_stool(mats, col, prefix="DRF_ST"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    steel = mats["steel"]
    chrome = mats["chrome"]
    fab = mats["fabric"]

    # Central 5-star hub
    create_cylinder(f"{prefix}_BaseHub", 0.036, 0.088, 0.152, (0.0, 0.0), 28, 0.004, steel, col, root)

    # 5-star steel base arms + twin-wheel rubber casters flush at Z=0.000
    arm_r = 0.242
    wheel_r = 0.025
    for i in range(5):
        ang = math.radians(90.0 + 72.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        tip_x, tip_y = ca * arm_r, sa * arm_r
        _tapered_strut_between(
            f"{prefix}_BaseArm_{i}",
            (ca * 0.026, sa * 0.026, 0.128), (tip_x, tip_y, 0.068),
            0.017, 0.0125, steel, col, root, segs=16, bevel_w=0.001,
        )
        create_cylinder(
            f"{prefix}_CasterSocket_{i}", 0.015, 0.052, 0.082, (tip_x, tip_y), 16, 0.002,
            steel, col, root,
        )
        _create_caster(
            f"{prefix}_Caster_{i}", wheel_r, tip_x, tip_y, 0.058, mats, col, root, yaw=ang + math.pi * 0.35,
        )

    # Tall chrome gas lift column (outer housing + chrome inner piston)
    create_cylinder(f"{prefix}_ColOuter", 0.025, 0.115, 0.365, (0.0, 0.0), 28, 0.003, chrome, col, root)
    create_cylinder(f"{prefix}_ColCollar", 0.029, 0.355, 0.376, (0.0, 0.0), 28, 0.002, steel, col, root)
    create_cylinder(f"{prefix}_ColInner", 0.015, 0.370, 0.564, (0.0, 0.0), 24, 0.001, chrome, col, root)

    # Circular chrome footrest ring (R=0.21 m at Z=0.25 m) + clamp collar + 4 radial spokes
    ring_z = 0.250
    ring_r = 0.210
    create_cylinder(f"{prefix}_RingClamp", 0.032, ring_z - 0.018, ring_z + 0.018, (0.0, 0.0), 24, 0.002, chrome, col, root)
    _create_torus_ring(
        f"{prefix}_FootRing", ring_r, 0.010, (0.0, 0.0, ring_z), chrome, col, root, major_segs=40, minor_segs=14,
    )
    for i in range(4):
        ang = math.radians(45.0 + 90.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        _strut_between(
            f"{prefix}_RingSpoke_{i}",
            (ca * 0.028, sa * 0.028, ring_z), (ca * ring_r, sa * ring_r, ring_z),
            0.007, chrome, col, root, segs=12,
        )

    # Under-seat mechanism box + height adjustment lever (+X side)
    create_beveled_box(f"{prefix}_MechBox", (0.145, 0.165, 0.034), (0.0, 0.006, 0.571), 0.004, 2, steel, col, root)
    _strut_between(f"{prefix}_LeverRod", (0.068, -0.020, 0.568), (0.195, -0.020, 0.556), 0.0045, chrome, col, root, segs=10)
    create_beveled_box(f"{prefix}_LeverPaddle", (0.048, 0.026, 0.008), (0.206, -0.020, 0.555), 0.002, 2, mats["rubber"], col, root)

    # Steel under-pan & plush round fabric seat cushion (Ø 0.38 m, Z = 0.59..0.65)
    create_cylinder(f"{prefix}_SeatPan", 0.184, 0.580, 0.594, (0.0, 0.0), 40, 0.004, steel, col, root)
    create_cylinder(f"{prefix}_SeatCushion", 0.190, 0.590, 0.650, (0.0, 0.0), 44, 0.020, fab, col, root)

    # Curved steel spine emerging from rear of mechanism box up to backrest
    create_curve_tube(
        f"{prefix}_BackSpine",
        [
            ((0.0, 0.072, 0.572), (0.0, 0.045, 0.572), (0.0, 0.145, 0.572)),
            ((0.0, 0.228, 0.608), (0.0, 0.214, 0.576), (0.0, 0.236, 0.655)),
            ((0.0, 0.242, 0.838), (0.0, 0.240, 0.770), (0.0, 0.242, 0.855)),
        ],
        0.014, steel, col, root, bevel_res=8, res_u=20,
    )
    # Lumbar mount bracket cap
    create_beveled_box(f"{prefix}_BackMount", (0.110, 0.024, 0.058), (0.0, 0.236, 0.840), 0.004, 2, steel, col, root)

    # Low padded fabric lumbar backrest (Z = 0.78..0.90 m, concave toward -Y)
    _create_curved_slat(
        f"{prefix}_BackCushion", 0.360, 0.120, 0.048, 0.032,
        (0.0, 0.188, 0.840), -math.radians(5.0), fab, col, root,
        arch_z=0.006, segs_u=22, bevel_w=0.014,
    )
    _create_curved_slat(
        f"{prefix}_BackShell", 0.352, 0.114, 0.010, 0.032,
        (0.0, 0.212, 0.840), -math.radians(5.0), steel, col, root,
        arch_z=0.006, segs_u=20, bevel_w=0.003,
    )
    return root


# ---------------------------------------------------------------------------
# 6. Tubular Folding Chair (~0.45 x 0.48 x 0.79 m, seat 0.45 m)
# ---------------------------------------------------------------------------
def build_folding_chair(mats, col, prefix="FLD_CH"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    steel = mats["steel"]
    chrome = mats["chrome"]
    rb = mats["rubber"]
    pdg = mats["plastic_dark_grey"]

    x_main = 0.212
    x_rear = 0.190
    y_f_bot, z_f_bot = -0.205, 0.012
    y_mid, z_mid = 0.065, 0.445
    y_top, z_top = 0.155, 0.772
    y_b_bot, z_b_bot = 0.215, 0.012
    y_r_top, z_r_top = -0.135, 0.426

    # Main continuous inverted-U steel frame (front feet -> seat hinge -> backrest top arch)
    create_curve_tube(
        f"{prefix}_MainFrame",
        [
            ((-x_main, y_f_bot, z_f_bot), (-x_main, y_f_bot - 0.005, 0.0), (-x_main, y_f_bot + 0.045, 0.084)),
            ((-x_main, y_mid,   z_mid),   (-x_main, y_mid - 0.042, z_mid - 0.068), (-x_main, y_mid + 0.020, z_mid + 0.072)),
            ((-x_main, y_top,   z_top),   (-x_main, y_top - 0.014, z_top - 0.052), (-x_main + 0.028, y_top + 0.004, z_top + 0.012)),
            (( 0.0,    y_top + 0.006, 0.782), (-0.095, y_top + 0.006, 0.782), (0.095, y_top + 0.006, 0.782)),
            (( x_main, y_top,   z_top),   ( x_main - 0.028, y_top + 0.004, z_top + 0.012), ( x_main, y_top - 0.014, z_top - 0.052)),
            (( x_main, y_mid,   z_mid),   ( x_main, y_mid + 0.020, z_mid + 0.072), ( x_main, y_mid - 0.042, z_mid - 0.068)),
            (( x_main, y_f_bot, z_f_bot), ( x_main, y_f_bot + 0.045, 0.084), ( x_main, y_f_bot - 0.005, 0.0)),
        ],
        0.011, steel, col, root, bevel_res=8, res_u=20,
    )

    # Exact X-crossing point between lower main tube and rear hinged leg in Y-Z plane
    m_main = (y_mid - y_f_bot) / (z_mid - z_f_bot)
    m_rear = (y_r_top - y_b_bot) / (z_r_top - z_b_bot)
    z_cross = z_f_bot + (y_b_bot - y_f_bot) / (m_main - m_rear)
    y_cross = y_f_bot + m_main * (z_cross - z_f_bot)

    for tag, sign in [("L", -1.0), ("R", 1.0)]:
        xm = sign * x_main
        xr = sign * x_rear

        # Rubber foot caps flush at Z=0.000
        create_cylinder(f"{prefix}_FootF_{tag}", 0.0135, 0.000, 0.024, (xm, y_f_bot), 18, 0.002, rb, col, root)
        create_cylinder(f"{prefix}_FootB_{tag}", 0.0135, 0.000, 0.024, (xr, y_b_bot), 18, 0.002, rb, col, root)

        # Hinged cross/rear leg rising from rear foot to under seat front
        _strut_between(
            f"{prefix}_RearLeg_{tag}", (xr, y_b_bot, z_b_bot), (xr, y_r_top, z_r_top),
            0.0105, steel, col, root, segs=16,
        )
        # Under-seat support rail joining rear leg top to main frame at seat height
        _strut_between(
            f"{prefix}_SeatRail_{tag}", (xr, y_r_top - 0.010, z_r_top), (xm, y_mid + 0.045, 0.426),
            0.0095, steel, col, root, segs=14,
        )
        # Chrome pivot hinge rivet connecting main frame & cross leg at exact X-crossing
        create_cylinder(
            f"{prefix}_PivotPin_{tag}", 0.007, -0.020, 0.020, (0, 0), 14, 0.001, chrome, col, root,
            rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.5 * (xm + xr), y_cross, z_cross),
        )
        # Upper seat-hinge rivet at main frame
        create_cylinder(
            f"{prefix}_SeatPin_{tag}", 0.006, -0.016, 0.016, (0, 0), 12, 0.001, chrome, col, root,
            rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.5 * (xm + xr), y_mid, 0.432),
        )

    # Lower horizontal steel cross-braces
    t_fc = (0.145 - z_f_bot) / (z_mid - z_f_bot)
    _strut_between(
        f"{prefix}_BraceF",
        (-x_main, y_f_bot + (y_mid - y_f_bot) * t_fc, 0.145),
        ( x_main, y_f_bot + (y_mid - y_f_bot) * t_fc, 0.145),
        0.008, steel, col, root, segs=14,
    )
    t_bc = (0.125 - z_b_bot) / (z_r_top - z_b_bot)
    _strut_between(
        f"{prefix}_BraceB",
        (-x_rear, y_b_bot + (y_r_top - y_b_bot) * t_bc, 0.125),
        ( x_rear, y_b_bot + (y_r_top - y_b_bot) * t_bc, 0.125),
        0.008, steel, col, root, segs=14,
    )
    # Front under-seat cross tube connecting rear leg tops
    _strut_between(
        f"{prefix}_SeatCrossF", (-x_rear, y_r_top, z_r_top), (x_rear, y_r_top, z_r_top),
        0.009, steel, col, root, segs=14,
    )

    # Contoured dark grey plastic seat pan (Z = 0.440)
    _create_contoured_seat(
        f"{prefix}_Seat", 0.398, 0.388, 0.015, (0.0, -0.012, 0.441),
        pdg, col, root, dip=0.009, lip_drop=0.016, corner_r=0.036, segs_x=18, segs_y=16,
    )

    # Curved dark grey plastic backrest panel aligned with upper main tube angle
    back_tilt = math.atan2(y_top - y_mid, z_top - z_mid)
    back_z = 0.695
    back_y = y_mid + (back_z - z_mid) * math.tan(back_tilt) - 0.014
    _create_curved_slat(
        f"{prefix}_Backrest", 0.408, 0.168, 0.014, 0.024,
        (0.0, back_y, back_z), -back_tilt, pdg, col, root,
        arch_z=0.0, segs_u=20, bevel_w=0.003,
    )
    return root


# ---------------------------------------------------------------------------
# 7. Modern Stackable Chair (~0.48 x 0.50 x 0.81 m, seat 0.45 m)
# ---------------------------------------------------------------------------
def build_stackable_modern_chair(mats, col, prefix="STK_CH"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    chrome = mats["chrome"]
    rb = mats["rubber"]
    teal = mats["plastic_sage_teal"]

    sx_val = 0.228
    # Sleek chrome U-sled runners, front uprights, under-seat rails, and angled backrest supports
    for tag, sign in [("L", -1.0), ("R", 1.0)]:
        sx = sign * sx_val
        create_curve_tube(
            f"{prefix}_SledFrame_{tag}",
            [
                # Rear backrest support top -> seat rear corner -> rear sled leg -> floor runner -> front leg -> seat front
                ((sx,  0.208, 0.692), (sx,  0.214, 0.720), (sx,  0.194, 0.625)),
                ((sx,  0.150, 0.420), (sx,  0.164, 0.480), (sx,  0.168, 0.365)),
                ((sx,  0.222, 0.015), (sx,  0.220, 0.068), (sx,  0.170, 0.015)),
                ((sx, -0.215, 0.015), (sx, -0.155, 0.015), (sx, -0.228, 0.025)),
                ((sx, -0.208, 0.418), (sx, -0.220, 0.370), (sx, -0.180, 0.420)),
                ((sx,  0.150, 0.420), (sx,  0.090, 0.420), (sx,  0.165, 0.420)),
            ],
            0.010, chrome, col, root, bevel_res=10, res_u=18,
        )
        # Floor runner rubber sled glides flush at Z=0.000
        for gtag, gy in [("F", -0.165), ("B", 0.165)]:
            create_beveled_box(
                f"{prefix}_Glide_{tag}_{gtag}", (0.024, 0.044, 0.022),
                (sx, gy, 0.011), 0.004, 2, rb, col, root,
            )
        # Chrome mount cap behind backrest where sled tube joins
        create_cylinder(
            f"{prefix}_BackCap_{tag}", 0.014, -0.008, 0.008, (0, 0), 16, 0.002, chrome, col, root,
            rot_xyz=(math.pi * 0.5 - math.radians(11.0), 0.0, 0.0), loc_override=(sx, 0.212, 0.692),
        )

    # Under-seat transverse chrome tie bars
    _strut_between(f"{prefix}_CrossF", (-sx_val, -0.165, 0.420), (sx_val, -0.165, 0.420), 0.009, chrome, col, root, segs=14)
    _strut_between(f"{prefix}_CrossB", (-sx_val,  0.125, 0.420), (sx_val,  0.125, 0.420), 0.009, chrome, col, root, segs=14)

    # Molded sage-teal rounded seat pan (top ~0.450, waterfall lip)
    _create_contoured_seat(
        f"{prefix}_Seat", 0.452, 0.426, 0.016, (0.0, -0.018, 0.440),
        teal, col, root, dip=0.011, lip_drop=0.024, corner_r=0.056, segs_x=20, segs_y=18,
    )

    # Molded sage-teal curved ergonomic backrest (Z = 0.590..0.810)
    _create_curved_slat(
        f"{prefix}_Backrest", 0.464, 0.222, 0.016, 0.036,
        (0.0, 0.200, 0.700), -math.radians(11.0), teal, col, root,
        arch_z=0.008, segs_u=24, bevel_w=0.004,
    )
    return root


# ---------------------------------------------------------------------------
# 8. Library Reading Armchair (~0.68 x 0.68 x 0.78 m, seat 0.43 m)
# ---------------------------------------------------------------------------
def build_reading_armchair(mats, col, prefix="LIB_AC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    wood = mats["wood"]
    rb = mats["rubber"]
    fab = mats["fabric_warm_slate"]

    arm_x = 0.312
    z_glide_top = 0.010

    for tag, sx in [("L", -arm_x), ("R", arm_x)]:
        # Dark rubber glides flush at Z=0.000
        create_cylinder(f"{prefix}_GlideF_{tag}", 0.022, 0.000, z_glide_top, (sx, -0.265), 18, 0.002, rb, col, root)
        create_cylinder(f"{prefix}_GlideB_{tag}", 0.022, 0.000, z_glide_top, (sx,  0.290), 18, 0.002, rb, col, root)

        # Angled hardwood front & rear leg frame posts
        _box_between(
            f"{prefix}_LegF_{tag}", (sx, -0.265, z_glide_top), (sx, -0.220, 0.576),
            0.052, 0.046, wood, col, root, bevel_w=0.005, segments=3,
        )
        _box_between(
            f"{prefix}_LegB_{tag}", (sx,  0.290, z_glide_top), (sx,  0.212, 0.556),
            0.052, 0.046, wood, col, root, bevel_w=0.005, segments=3,
        )
        # Wide sculpted wooden armrest capping both legs
        create_rounded_slab(
            f"{prefix}_Armrest_{tag}", (0.058, 0.535, 0.032), (sx, -0.002, 0.574),
            0.018, 0.006, wood, col, root, corner_segs=6, bevel_segs=3,
            rot_xyz=(-math.radians(2.8), 0.0, 0.0), wood_axis="Y",
        )
        # Side structural seat rail sloping gently back
        _box_between(
            f"{prefix}_SeatRailSide_{tag}", (sx, -0.242, 0.285), (sx, 0.242, 0.230),
            0.040, 0.058, wood, col, root, bevel_w=0.004,
        )

    # Sloped wood seat deck supporting seat cushion cleanly
    seat_tilt = math.radians(6.5)
    create_beveled_box(
        f"{prefix}_SeatDeck", (0.576, 0.490, 0.028), (0.0, 0.000, 0.266),
        0.004, 2, wood, col, root, rot_xyz=(-seat_tilt, 0.0, 0.0),
    )
    # Front & rear hardwood apron rails between side frames
    create_beveled_box(f"{prefix}_ApronF", (0.576, 0.032, 0.056), (0.0, -0.228, 0.282), 0.004, 2, wood, col, root)
    create_beveled_box(f"{prefix}_ApronB", (0.576, 0.032, 0.056), (0.0,  0.232, 0.230), 0.004, 2, wood, col, root)
    # Upper rear wood tie rail behind backrest cushion
    create_beveled_box(
        f"{prefix}_BackRailTop", (0.576, 0.030, 0.058), (0.0, 0.222, 0.525),
        0.004, 2, wood, col, root, rot_xyz=(-math.radians(15.0), 0.0, 0.0),
    )

    # Plush fabric_warm_slate beveled seat cushion (Z ~ 0.28..0.43, tilted slightly back)
    create_beveled_box(
        f"{prefix}_SeatCushion", (0.572, 0.556, 0.140), (0.0, -0.022, 0.354),
        0.028, 4, fab, col, root, rot_xyz=(-seat_tilt, 0.0, 0.0), uv_scale=(1.6, 1.6),
    )

    # Thick angled fabric_warm_slate back cushion (Z ~ 0.41..0.78)
    back_tilt = math.radians(17.5)
    create_beveled_box(
        f"{prefix}_BackCushion", (0.570, 0.140, 0.390), (0.0, 0.194, 0.592),
        0.030, 4, fab, col, root, rot_xyz=(-back_tilt, 0.0, 0.0), uv_scale=(1.6, 1.6),
    )
    return root


# ---------------------------------------------------------------------------
# Builder Registry
# ---------------------------------------------------------------------------
CHAIR_BUILDERS = {
    "cambodia_wooden_chair": build_cambodia_wooden_chair,
    "cambodia_wooden_bench": build_cambodia_wooden_bench,
    "cambodia_plastic_chair": build_cambodia_plastic_chair,
    "lab_stool": build_lab_stool,
    "drafting_stool": build_drafting_stool,
    "folding_chair": build_folding_chair,
    "stackable_modern_chair": build_stackable_modern_chair,
    "reading_armchair": build_reading_armchair,
}
