"""
8 modular 3D classroom equipment & prop builders for Blender 5.1+:
  - Ceiling-mounted (3): ceiling_fan, ceiling_projector, ceiling_light_led
  - Wall-mounted (3):    wall_fan, ac_split_unit, projector_screen
  - Floor-placed (1):    water_dispenser
  - Tabletop prop (1):   desktop_computer

Reuses shared helpers and base PBR materials from classroom_builders.py
and _strut_between from table_builders.py.

Coordinate conventions (Meters, Z-up in Blender -> Y-up in GLB):
  - placement="ceiling":  centered at (X=0, Y=0), top mounting canopy flush at
                          Z=0.000, body hangs down into -Z.
  - placement="wall":     centered at X=0, back mounting plane flush at Y=0.000
                          (extending forward into -Y), bottom flush at Z=0.000.
  - placement="floor" / "tabletop": centered at (X=0, Y=0), lowest contact point
                          flush at Z=0.000, primary front faces -Y.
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
    create_sphere,
)
from table_builders import _strut_between


# ---------------------------------------------------------------------------
# Equipment & Prop Catalog Metadata (8 assets)
# ---------------------------------------------------------------------------
EQUIP_SPECS = [
    {
        "id": "ceiling_fan",
        "name": "Tropical Ceiling Fan (3-Blade)",
        "nameKm": "កង្ហារពិដាន",
        "category": "equipment",
        "region": "cambodia",
        "placement": "ceiling",
        "defaultMountHeightM": 3.00,
    },
    {
        "id": "wall_fan",
        "name": "Oscillating Wall Fan",
        "nameKm": "កង្ហារជញ្ជាំង",
        "category": "equipment",
        "region": "cambodia",
        "placement": "wall",
        "defaultMountHeightM": 2.05,
    },
    {
        "id": "ac_split_unit",
        "name": "Split Air Conditioner (Indoor Unit)",
        "category": "equipment",
        "region": "international",
        "placement": "wall",
        "defaultMountHeightM": 2.50,
    },
    {
        "id": "ceiling_projector",
        "name": "Ceiling Classroom Projector",
        "category": "equipment",
        "region": "international",
        "placement": "ceiling",
        "defaultMountHeightM": 3.00,
    },
    {
        "id": "projector_screen",
        "name": "Pull-Down Projector Screen",
        "category": "equipment",
        "region": "international",
        "placement": "wall",
        "defaultMountHeightM": 1.25,
    },
    {
        "id": "ceiling_light_led",
        "name": "Twin-Tube LED Ceiling Light",
        "category": "equipment",
        "region": "international",
        "placement": "ceiling",
        "defaultMountHeightM": 3.00,
    },
    {
        "id": "water_dispenser",
        "name": "Standing Water Dispenser (20L Jug)",
        "nameKm": "ទូទឹកត្រជាក់សាលា",
        "category": "equipment",
        "region": "cambodia",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "desktop_computer",
        "name": "Desktop Computer Set",
        "category": "props",
        "region": "international",
        "placement": "tabletop",
        "defaultMountHeightM": 0.75,
    },
]


# ---------------------------------------------------------------------------
# Equipment PBR Materials
# ---------------------------------------------------------------------------
def add_equipment_materials(mats, tex_dir=None):
    mats["appliance_white"] = _simple_mat(
        "Appliance_White", (0.91, 0.92, 0.92), metallic=0.0, roughness=0.30, spec=0.40
    )
    mats["fan_navy"] = _simple_mat(
        "Fan_Navy", (0.09, 0.19, 0.38), metallic=0.0, roughness=0.36, spec=0.42
    )

    mat_led = _simple_mat(
        "LED_WarmWhite", (0.98, 0.97, 0.94), metallic=0.0, roughness=0.25, spec=0.30
    )
    bsdf_led = mat_led.node_tree.nodes.get("Principled BSDF")
    if bsdf_led is not None:
        bsdf_led.inputs["Emission Color"].default_value = (1.0, 0.98, 0.93, 1.0)
        bsdf_led.inputs["Emission Strength"].default_value = 2.0
    mats["led_emit"] = mat_led

    mat_green = _simple_mat(
        "LED_Green", (0.10, 0.90, 0.30), metallic=0.0, roughness=0.25, spec=0.35
    )
    bsdf_green = mat_green.node_tree.nodes.get("Principled BSDF")
    if bsdf_green is not None:
        bsdf_green.inputs["Emission Color"].default_value = (0.10, 0.95, 0.30, 1.0)
        bsdf_green.inputs["Emission Strength"].default_value = 2.5
    mats["led_green"] = mat_green

    mat_jug = _simple_mat(
        "Water_Jug_Blue", (0.48, 0.78, 0.96), metallic=0.0, roughness=0.12, spec=0.50
    )
    bsdf_jug = mat_jug.node_tree.nodes.get("Principled BSDF")
    if bsdf_jug is not None:
        bsdf_jug.inputs["IOR"].default_value = 1.46
        bsdf_jug.inputs["Transmission Weight"].default_value = 0.72
        bsdf_jug.inputs["Alpha"].default_value = 0.65
    mats["water_jug_blue"] = mat_jug

    mat_scr = _simple_mat(
        "Monitor_Screen", (0.04, 0.07, 0.12), metallic=0.0, roughness=0.18,
        coat=0.50, coat_rough=0.08, spec=0.50,
    )
    bsdf_scr = mat_scr.node_tree.nodes.get("Principled BSDF")
    if bsdf_scr is not None:
        bsdf_scr.inputs["Emission Color"].default_value = (0.08, 0.16, 0.28, 1.0)
        bsdf_scr.inputs["Emission Strength"].default_value = 0.35
    mats["screen_dark"] = mat_scr

    mats["proj_screen"] = _simple_mat(
        "Projector_Screen_Mat", (0.95, 0.95, 0.94), metallic=0.0, roughness=0.85, spec=0.12
    )
    mats["keycap_dark"] = _simple_mat(
        "Keycap_Dark", (0.08, 0.085, 0.095), metallic=0.0, roughness=0.55, spec=0.35
    )
    return mats


# ---------------------------------------------------------------------------
# Local BMesh Geometry Helpers
# ---------------------------------------------------------------------------
def _create_torus(name, major_r, minor_r, center_xyz, mat, col, parent,
                  rot_xyz=(0.0, 0.0, 0.0), major_segs=36, minor_segs=10):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler(rot_xyz, 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    rings = []
    for i in range(major_segs):
        theta = 2.0 * math.pi * (i / major_segs)
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_segs):
            phi = 2.0 * math.pi * (j / minor_segs)
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            ring.append(bm.verts.new((r * ct, r * st, minor_r * sp)))
        rings.append(ring)

    for i in range(major_segs):
        ni = (i + 1) % major_segs
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _create_lathe(name, profile_rz, center_xyz, mat, col, parent, segments=32):
    """Revolve a list of (r, z) points around the local Z axis."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.parent = parent

    bm = bmesh.new()
    rings = []
    bot_pole = None
    top_pole = None

    for idx, (r, z) in enumerate(profile_rz):
        if r <= 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            if idx == 0:
                bot_pole = v
            else:
                top_pole = v
            rings.append([v])
        else:
            ring = []
            for s in range(segments):
                ang = 2.0 * math.pi * (s / segments)
                ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
            rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            pole = r0[0]
            for s in range(segments):
                ns = (s + 1) % segments
                bm.faces.new((pole, r1[ns], r1[s]))
        elif len(r0) > 1 and len(r1) == 1:
            pole = r1[0]
            for s in range(segments):
                ns = (s + 1) % segments
                bm.faces.new((r0[s], r0[ns], pole))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segments):
                ns = (s + 1) % segments
                bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=1.0, scale_v=1.0)
    set_sharp_edges_and_smooth(obj, angle_deg=42.0, add_edge_split=True)
    return obj


def _create_extruded_profile_x(name, pts_yz, x_half, mat, col, parent, bevel_w=0.002, bevel_segs=2):
    """Extrude a 2D (y, z) polygon symmetrically along X in [-x_half, +x_half]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.parent = parent

    bm = bmesh.new()
    left = [bm.verts.new((-x_half, y, z)) for y, z in pts_yz]
    right = [bm.verts.new((x_half, y, z)) for y, z in pts_yz]
    n = len(pts_yz)
    bm.faces.new(list(reversed(left)))
    bm.faces.new(right)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((left[i], left[j], right[j], right[i]))

    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel_w, segments=bevel_segs,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=1.0, scale_v=1.0, wood_axis="X")
    set_sharp_edges_and_smooth(obj, angle_deg=32.0, add_edge_split=True)
    return obj


def _create_rounded_blade(name, r_inner, r_outer, w_inner, w_outer, thickness,
                          center_xyz, rot_xyz, mat, col, parent, tip_segs=6):
    """Flat tapered blade extending along local +X with softly rounded tip."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler(rot_xyz, 'XYZ')
    obj.parent = parent

    ht = thickness * 0.5
    tip_r = w_outer * 0.5
    x_tip_center = r_outer - tip_r

    pts_2d = [(r_inner, -w_inner * 0.5)]
    for i in range(tip_segs + 1):
        ang = -math.pi * 0.5 + math.pi * (i / tip_segs)
        pts_2d.append((x_tip_center + tip_r * math.cos(ang), tip_r * math.sin(ang)))
    pts_2d.append((r_inner, w_inner * 0.5))

    bm = bmesh.new()
    bot = [bm.verts.new((px, py, -ht)) for px, py in pts_2d]
    top = [bm.verts.new((px, py, ht)) for px, py in pts_2d]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))

    bmesh.ops.bevel(
        bm, geom=list(bm.edges), offset=min(0.0015, thickness * 0.25), segments=2,
        profile=0.5, affect='EDGES', clamp_overlap=True,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=1.5, scale_v=1.5)
    set_sharp_edges_and_smooth(obj, angle_deg=35.0, add_edge_split=True)
    return obj


# ---------------------------------------------------------------------------
# 1. Tropical Ceiling Fan (3-Blade) — ceiling, ~1.36 x 1.36 x 0.42 m
# ---------------------------------------------------------------------------
def build_ceiling_fan(mats, col, prefix="CF"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    chrome = mats["chrome"]

    # Top mounting canopy flush at Z = 0.000
    create_cylinder(f"{prefix}_CanopyRim", 0.080, -0.008, 0.000, (0, 0), 32, 0.001, white, col, root)
    create_cylinder(
        f"{prefix}_Canopy", 0.036, -0.055, -0.006, (0, 0), 32, 0.002, white, col, root,
        radius_top=0.076,
    )

    # Chrome downrod
    create_cylinder(f"{prefix}_Downrod", 0.011, -0.340, -0.050, (0, 0), 20, 0.0, chrome, col, root)
    create_cylinder(f"{prefix}_DownrodCollar", 0.016, -0.062, -0.050, (0, 0), 20, 0.001, chrome, col, root)

    # Lower motor canopy bell
    create_cylinder(
        f"{prefix}_MotorBell", 0.056, -0.335, -0.292, (0, 0), 32, 0.002, white, col, root,
        radius_top=0.020,
    )

    # Rounded motor housing (R = 0.115 m, Z = -0.420..-0.320)
    motor_prof = [
        (0.000, -0.420),
        (0.040, -0.419),
        (0.078, -0.414),
        (0.104, -0.402),
        (0.115, -0.382),
        (0.115, -0.352),
        (0.106, -0.334),
        (0.082, -0.324),
        (0.048, -0.320),
        (0.000, -0.320),
    ]
    _create_lathe(f"{prefix}_MotorHousing", motor_prof, (0.0, 0.0, 0.0), white, col, root, segments=40)
    _create_torus(f"{prefix}_MotorTrim", 0.114, 0.0025, (0.0, 0.0, -0.367), chrome, col, root, major_segs=40)
    create_cylinder(f"{prefix}_HubCap", 0.046, -0.420, -0.408, (0, 0), 28, 0.002, white, col, root)

    # 3 pitched appliance_white blades (0.58 m long, 0.11 m wide, 10° pitch, 120° apart)
    pitch = math.radians(10.0)
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        # Blade bracket arm joining motor housing to blade root
        bx, by = 0.145 * ca, 0.145 * sa
        create_beveled_box(
            f"{prefix}_Bracket_{i}", (0.095, 0.042, 0.006), (bx, by, -0.364),
            0.001, 2, white, col, root, rot_xyz=(pitch, 0.0, ang),
        )
        # Twin chrome mounting screws on top/bottom of blade root
        for sx in (0.145, 0.175):
            for sy in (-0.014, 0.014):
                rx = sx * ca - sy * sa
                ry = sx * sa + sy * ca
                sz = -0.360 + sy * math.sin(pitch)
                create_sphere(f"{prefix}_Screw_{i}_{sx:.2f}_{sy:.2f}", 0.0032, (rx, ry, sz), chrome, col, root, scale_xyz=(1, 1, 0.5))

        # Tapered rounded fan blade (r = 0.10..0.68 m -> 0.58 m long, width 0.105..0.115 m)
        _create_rounded_blade(
            f"{prefix}_Blade_{i}",
            r_inner=0.100, r_outer=0.680,
            w_inner=0.096, w_outer=0.114,
            thickness=0.005,
            center_xyz=(0.0, 0.0, -0.368),
            rot_xyz=(pitch, 0.0, ang),
            mat=white, col=col, parent=root, tip_segs=8,
        )
    return root


# ---------------------------------------------------------------------------
# 2. Oscillating Wall Fan — wall, ~0.46 x 0.36 x 0.56 m
# ---------------------------------------------------------------------------
def build_wall_fan(mats, col, prefix="WF"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    navy = mats["fan_navy"]
    chrome = mats["chrome"]
    steel = mats["steel"]

    # Wall mounting plate flush at Y = 0.000 (Z = 0.08..0.28)
    create_rounded_slab(
        f"{prefix}_WallPlateBack", (0.152, 0.010, 0.200), (0.0, -0.005, 0.180),
        0.022, 0.002, white, col, root, corner_segs=6, bevel_segs=2,
    )
    create_rounded_slab(
        f"{prefix}_WallPlateBody", (0.140, 0.026, 0.188), (0.0, -0.019, 0.180),
        0.020, 0.004, white, col, root, corner_segs=6, bevel_segs=2,
    )
    # Rotary switch dial on front of wall plate
    create_cylinder(
        f"{prefix}_Dial", 0.022, -0.042, -0.028, (0, 0), 20, 0.002, navy, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.035, 0.145),
    )

    # 2 dangling pull-cords with small beads reaching Z = 0.000
    for tag, cx, bead_mat in [("Speed", -0.034, navy), ("Swing", 0.034, white)]:
        create_cylinder(f"{prefix}_CordEye_{tag}", 0.006, 0.078, 0.086, (cx, -0.020), 12, 0.001, steel, col, root)
        create_cylinder(f"{prefix}_Cord_{tag}", 0.0018, 0.012, 0.080, (cx, -0.020), 8, 0.0, chrome, col, root)
        create_sphere(f"{prefix}_Bead_{tag}", 0.007, (cx, -0.020, 0.007), bead_mat, col, root, scale_xyz=(1.0, 1.0, 1.0))

    # Angled support arm + pivot knuckle
    _strut_between(f"{prefix}_Arm", (0.0, -0.026, 0.220), (0.0, -0.148, 0.305), 0.018, white, col, root, segs=18)
    create_cylinder(
        f"{prefix}_Pivot", 0.022, -0.026, 0.026, (0, 0), 18, 0.002, white, col, root,
        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.0, -0.148, 0.305),
    )
    _strut_between(f"{prefix}_Neck", (0.0, -0.148, 0.305), (0.0, -0.180, 0.320), 0.018, white, col, root, segs=16)

    # Cylindrical motor housing centered at Z = 0.320, Y = -0.115..-0.250
    motor_z = 0.320
    motor_prof = [
        (0.000, -0.068),
        (0.036, -0.065),
        (0.056, -0.048),
        (0.061, -0.020),
        (0.061, 0.048),
        (0.052, 0.066),
        (0.024, 0.070),
        (0.000, 0.070),
    ]
    motor = _create_lathe(f"{prefix}_Motor", motor_prof, (0.0, -0.180, motor_z), white, col, root, segments=32)
    motor.rotation_euler = Euler((math.pi * 0.5, 0.0, 0.0), 'XYZ')
    # Oscillation clutch knob on top rear of motor
    create_cylinder(f"{prefix}_OscKnob", 0.011, 0.372, 0.402, (0.0, -0.145), 16, 0.002, navy, col, root)

    # Drive shaft & fan blade hub
    create_cylinder(
        f"{prefix}_Shaft", 0.007, -0.308, -0.246, (0, 0), 14, 0.0, chrome, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.277, motor_z),
    )
    hub_y = -0.296
    create_cylinder(
        f"{prefix}_Hub", 0.042, -0.014, 0.014, (0, 0), 28, 0.004, navy, col, root,
        radius_top=0.034, rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, hub_y, motor_z),
    )

    # 3 rounded fan_navy blades (R = 0.175 m) inside wire cage
    for i in range(3):
        ang = math.radians(i * 120.0 + 18.0)
        ca, sa = math.cos(ang), math.sin(ang)
        # Rotate blade from XY plane into XZ plane facing -Y with 20° pitch
        pitch_rot = Euler((math.pi * 0.5, 0.0, 0.0), 'XYZ').to_matrix()
        spin_rot = Matrix.Rotation(ang, 3, 'Y')
        twist_rot = Matrix.Rotation(math.radians(20.0), 3, 'X')
        blade_euler = (spin_rot @ pitch_rot @ twist_rot).to_euler('XYZ')
        _create_rounded_blade(
            f"{prefix}_Blade_{i}",
            r_inner=0.032, r_outer=0.175,
            w_inner=0.044, w_outer=0.102,
            thickness=0.004,
            center_xyz=(0.0, hub_y, motor_z),
            rot_xyz=blade_euler,
            mat=navy, col=col, parent=root, tip_segs=8,
        )

    # Concentric multi-ring chrome wire safety cage (R = 0.220 m)
    cage_rot = (math.pi * 0.5, 0.0, 0.0)
    rear_rings = [(0.062, -0.244), (0.108, -0.252), (0.155, -0.264), (0.195, -0.278)]
    front_rings = [(0.056, -0.348), (0.100, -0.340), (0.145, -0.328), (0.188, -0.314)]
    for idx, (rr, ry) in enumerate(rear_rings):
        _create_torus(f"{prefix}_RearRing_{idx}", rr, 0.0022, (0.0, ry, motor_z), chrome, col, root, rot_xyz=cage_rot, major_segs=36, minor_segs=8)
    for idx, (fr, fy) in enumerate(front_rings):
        _create_torus(f"{prefix}_FrontRing_{idx}", fr, 0.0022, (0.0, fy, motor_z), chrome, col, root, rot_xyz=cage_rot, major_segs=36, minor_segs=8)

    # Outer double snap-rim hoop
    _create_torus(f"{prefix}_OuterRim_B", 0.220, 0.0045, (0.0, -0.288, motor_z), chrome, col, root, rot_xyz=cage_rot, major_segs=44, minor_segs=10)
    _create_torus(f"{prefix}_OuterRim_F", 0.220, 0.0045, (0.0, -0.300, motor_z), chrome, col, root, rot_xyz=cage_rot, major_segs=44, minor_segs=10)

    # 8 radial wire ribs wrapping front & rear
    for k in range(8):
        ang = math.radians(k * 45.0)
        ca, sa = math.cos(ang), math.sin(ang)
        r_pts_rear = [(0.062 * ca, -0.244, motor_z + 0.062 * sa),
                      (0.155 * ca, -0.264, motor_z + 0.155 * sa),
                      (0.220 * ca, -0.288, motor_z + 0.220 * sa)]
        r_pts_front = [(0.220 * ca, -0.300, motor_z + 0.220 * sa),
                       (0.145 * ca, -0.328, motor_z + 0.145 * sa),
                       (0.056 * ca, -0.348, motor_z + 0.056 * sa)]
        for s in range(2):
            _strut_between(f"{prefix}_RibB_{k}_{s}", r_pts_rear[s], r_pts_rear[s + 1], 0.0022, chrome, col, root, segs=8)
            _strut_between(f"{prefix}_RibF_{k}_{s}", r_pts_front[s], r_pts_front[s + 1], 0.0022, chrome, col, root, segs=8)
        _strut_between(f"{prefix}_RimTie_{k}", r_pts_rear[-1], r_pts_front[0], 0.0024, chrome, col, root, segs=8)

    # Front center fan_navy badge cap + chrome bezel
    _create_torus(f"{prefix}_BadgeRing", 0.056, 0.0032, (0.0, -0.349, motor_z), chrome, col, root, rot_xyz=cage_rot, major_segs=32, minor_segs=8)
    create_cylinder(
        f"{prefix}_BadgeCap", 0.054, -0.009, 0.007, (0, 0), 32, 0.003, navy, col, root,
        radius_top=0.050, rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.351, motor_z),
    )
    return root


# ---------------------------------------------------------------------------
# 3. Split Air Conditioner (Indoor Unit) — wall, ~0.96 x 0.24 x 0.30 m
# ---------------------------------------------------------------------------
def build_ac_split_unit(mats, col, prefix="AC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    rubber = mats["rubber"]
    steel = mats["steel"]
    led_g = mats["led_green"]

    # Sleek curved wall-mounted shell extruded along X (back flush at Y = 0.000, Z = 0.000..0.300)
    # Recessed lower front discharge slot carved into profile: Y = -0.230..-0.140, Z = 0.020..0.065
    profile_yz = [
        (0.000, 0.000),
        (-0.140, 0.000),
        (-0.140, 0.065),
        (-0.228, 0.065),
        (-0.236, 0.088),
        (-0.240, 0.135),
        (-0.236, 0.195),
        (-0.226, 0.245),
        (-0.208, 0.282),
        (-0.180, 0.298),
        (-0.130, 0.300),
        (0.000, 0.300),
    ]
    _create_extruded_profile_x(f"{prefix}_Body", profile_yz, 0.480, white, col, root, bevel_w=0.004, bevel_segs=3)

    # Lower discharge front chin lip + dark recessed plenum backing
    create_beveled_box(
        f"{prefix}_LowerChin", (0.952, 0.086, 0.020), (0.0, -0.183, 0.010),
        0.003, 2, white, col, root,
    )
    # End cheeks closing the discharge slot cleanly on left & right
    for tag, sx in [("L", -0.462), ("R", 0.462)]:
        create_beveled_box(f"{prefix}_SlotCheek_{tag}", (0.036, 0.090, 0.048), (sx, -0.182, 0.043), 0.002, 2, white, col, root)

    # Recessed dark discharge plenum cavity
    create_beveled_box(f"{prefix}_PlenumBack", (0.890, 0.016, 0.048), (0.0, -0.148, 0.043), 0.001, 1, rubber, col, root)
    create_beveled_box(f"{prefix}_PlenumFloor", (0.890, 0.072, 0.006), (0.0, -0.184, 0.021), 0.001, 1, rubber, col, root)

    # Tilted white louver vane across discharge slot
    create_beveled_box(
        f"{prefix}_LouverVane", (0.882, 0.046, 0.006), (0.0, -0.204, 0.042),
        0.002, 2, white, col, root, rot_xyz=(math.radians(24.0), 0.0, 0.0),
    )

    # Subtle dark hairline seam along front fascia hinge & top intake grille strips
    create_beveled_box(f"{prefix}_FasciaSeam", (0.946, 0.003, 0.0028), (0.0, -0.233, 0.212), 0.0005, 1, steel, col, root)
    for k, gy in enumerate((-0.035, -0.060, -0.085, -0.110)):
        create_beveled_box(f"{prefix}_TopVent_{k}", (0.860, 0.010, 0.003), (0.0, gy, 0.2995), 0.0005, 1, rubber, col, root)

    # Front-right status panel & green LED indicator dot
    create_beveled_box(f"{prefix}_StatusBar", (0.082, 0.005, 0.026), (0.345, -0.239, 0.135), 0.002, 2, steel, col, root)
    create_sphere(f"{prefix}_LedGreen", 0.0045, (0.362, -0.242, 0.135), led_g, col, root, scale_xyz=(1.0, 0.45, 1.0))
    create_sphere(f"{prefix}_IrEye", 0.004, (0.330, -0.2415, 0.135), rubber, col, root, scale_xyz=(1.0, 0.45, 1.0))
    return root


# ---------------------------------------------------------------------------
# 4. Ceiling Classroom Projector — ceiling, ~0.34 x 0.30 x 0.46 m
# ---------------------------------------------------------------------------
def build_ceiling_projector(mats, col, prefix="CP"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    steel = mats["steel"]
    chrome = mats["chrome"]
    rubber = mats["rubber"]
    scr = mats["screen_dark"]
    led_g = mats["led_green"]

    # Steel ceiling mount plate flush at Z = 0.000
    create_rounded_slab(
        f"{prefix}_MountPlate", (0.155, 0.155, 0.012), (0.0, 0.0, -0.006),
        0.016, 0.002, steel, col, root, corner_segs=6, bevel_segs=2,
    )
    for tag, bx, by in [("FL", -0.058, -0.058), ("FR", 0.058, -0.058), ("BL", -0.058, 0.058), ("BR", 0.058, 0.058)]:
        create_cylinder(f"{prefix}_Bolt_{tag}", 0.006, -0.015, -0.011, (bx, by), 6, 0.0005, chrome, col, root)

    # Collar + chrome drop pole (Z = -0.35..-0.02)
    create_cylinder(f"{prefix}_CollarTop", 0.028, -0.032, -0.010, (0, 0), 20, 0.002, steel, col, root)
    create_cylinder(f"{prefix}_DropPole", 0.014, -0.348, -0.020, (0, 0), 20, 0.0, chrome, col, root)

    # Spider bracket connecting drop pole to top of projector chassis (Z = -0.355)
    create_cylinder(f"{prefix}_SpiderHub", 0.028, -0.356, -0.330, (0, 0), 20, 0.002, steel, col, root)
    for tag, sx, sy in [("FL", -0.095, -0.082), ("FR", 0.095, -0.082), ("BL", -0.095, 0.082), ("BR", 0.095, 0.082)]:
        _strut_between(f"{prefix}_Arm_{tag}", (0.0, 0.0, -0.342), (sx, sy, -0.356), 0.006, steel, col, root, segs=12)
        create_cylinder(f"{prefix}_Pad_{tag}", 0.010, -0.360, -0.352, (sx, sy), 14, 0.001, chrome, col, root)

    # Rounded appliance_white chassis (0.34 x 0.28 x 0.105 m, Z = -0.460..-0.355)
    create_rounded_slab(
        f"{prefix}_Chassis", (0.340, 0.280, 0.105), (0.0, 0.0, -0.4075),
        0.034, 0.012, white, col, root, corner_segs=8, bevel_segs=3,
    )

    # Recessed chrome lens bezel + dark glass lens facing -Y
    lx, lz = 0.068, -0.408
    create_cylinder(
        f"{prefix}_LensWell", 0.044, -0.145, -0.130, (0, 0), 32, 0.002, rubber, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(lx, -0.138, lz),
    )
    create_cylinder(
        f"{prefix}_LensBezel", 0.037, -0.152, -0.138, (0, 0), 32, 0.002, chrome, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(lx, -0.145, lz),
    )
    create_sphere(f"{prefix}_LensGlass", 0.029, (lx, -0.147, lz), scr, col, root, u_seg=24, v_seg=16, scale_xyz=(1.0, 0.30, 1.0))

    # Front IR sensor window & green status LED
    create_rounded_slab(f"{prefix}_IrWin", (0.032, 0.008, 0.016), (-0.095, -0.140, -0.415), 0.004, 0.001, rubber, col, root)
    create_sphere(f"{prefix}_LedGreen", 0.004, (-0.125, -0.141, -0.415), led_g, col, root, scale_xyz=(1.0, 0.45, 1.0))

    # Subtle dark vent strips on left & right sides
    for stag, sign in [("L", -1.0), ("R", 1.0)]:
        for k in range(5):
            vy = -0.072 + k * 0.036
            create_beveled_box(
                f"{prefix}_Vent_{stag}_{k}", (0.006, 0.018, 0.048),
                (sign * 0.170, vy, -0.408), 0.001, 1, steel, col, root,
            )

    # Rear subtle port strip
    create_beveled_box(f"{prefix}_RearIO", (0.160, 0.008, 0.036), (0.0, 0.140, -0.412), 0.002, 1, steel, col, root)
    return root


# ---------------------------------------------------------------------------
# 5. Pull-Down Projector Screen — wall, ~2.20 x 0.10 x 1.50 m
# ---------------------------------------------------------------------------
def build_projector_screen(mats, col, prefix="PS"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    steel = mats["steel"]
    chrome = mats["chrome"]
    scr_mat = mats["proj_screen"]
    black = mats["marker_black"]

    # Hexagonal/chamfered steel cassette housing (2.20 x 0.10 x 0.10 m, back flush Y=0, Z=1.40..1.50)
    cassette_yz = [
        (0.000, 1.418),
        (0.000, 1.482),
        (-0.022, 1.500),
        (-0.078, 1.500),
        (-0.100, 1.478),
        (-0.100, 1.422),
        (-0.078, 1.400),
        (-0.022, 1.400),
    ]
    _create_extruded_profile_x(f"{prefix}_Cassette", cassette_yz, 1.090, white, col, root, bevel_w=0.003, bevel_segs=2)

    # Slightly proud end-caps (total width 2.20 m)
    for tag, sx in [("L", -1.094), ("R", 1.094)]:
        create_beveled_box(f"{prefix}_EndCap_{tag}", (0.012, 0.100, 0.100), (sx, -0.050, 1.450), 0.006, 2, steel, col, root)
        # Wall mount bracket tab flush at Y = 0.000
        create_beveled_box(f"{prefix}_WallTab_{tag}", (0.036, 0.010, 0.088), (sx * 0.90, -0.005, 1.450), 0.001, 1, steel, col, root)

    # Hanging matte white screen canvas (2.08 m wide, Z = 0.05..1.40)
    cy = -0.050
    create_beveled_box(f"{prefix}_Canvas", (2.080, 0.004, 1.350), (0.0, cy, 0.725), 0.0005, 1, scr_mat, col, root)

    # Crisp black masking borders (left, right, bottom, top drop) proud by 0.001 m on both faces
    border_t = 0.006
    create_beveled_box(f"{prefix}_MaskL", (0.050, border_t, 1.350), (-1.015, cy, 0.725), 0.0005, 1, black, col, root)
    create_beveled_box(f"{prefix}_MaskR", (0.050, border_t, 1.350), (1.015, cy, 0.725), 0.0005, 1, black, col, root)
    create_beveled_box(f"{prefix}_MaskB", (2.080, border_t, 0.060), (0.0, cy, 0.080), 0.0005, 1, black, col, root)
    create_beveled_box(f"{prefix}_MaskT", (2.080, border_t, 0.050), (0.0, cy, 1.375), 0.0005, 1, black, col, root)

    # Weighted steel bottom bar (Z = 0.020..0.050)
    create_rounded_slab(f"{prefix}_BottomBar", (2.120, 0.024, 0.030), (0.0, cy, 0.035), 0.006, 0.003, steel, col, root, corner_segs=4, bevel_segs=2)

    # Small chrome pull clip + ring reaching Z = 0.000
    create_cylinder(f"{prefix}_PullStem", 0.004, 0.017, 0.025, (0.0, cy), 12, 0.0005, chrome, col, root)
    _create_torus(
        f"{prefix}_PullRing", 0.009, 0.002, (0.0, cy, 0.011), chrome, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), major_segs=24, minor_segs=8,
    )
    return root


# ---------------------------------------------------------------------------
# 6. Twin-Tube LED Ceiling Light — ceiling, ~1.24 x 0.14 x 0.065 m
# ---------------------------------------------------------------------------
def build_ceiling_light_led(mats, col, prefix="LED"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    chrome = mats["chrome"]
    led_emit = mats["led_emit"]

    # Slim steel spine housing flush at Z = 0.000 (1.24 x 0.14 x 0.030 m)
    create_beveled_box(
        f"{prefix}_Spine", (1.240, 0.140, 0.030), (0.0, 0.0, -0.015),
        0.004, 2, white, col, root,
    )

    # Twin parallel frosted LED tubes (R = 0.015 m, Y = ±0.036 m, bottom at Z = -0.065 m)
    for tag, ty in [("F", -0.036), ("B", 0.036)]:
        create_cylinder(
            f"{prefix}_Tube_{tag}", 0.015, -0.585, 0.585, (0, 0), 24, 0.0, led_emit, col, root,
            rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.0, ty, -0.050),
        )
        # 2 end tombstones + chrome end-cap collars per tube
        for stag, sign in [("L", -1.0), ("R", 1.0)]:
            create_beveled_box(
                f"{prefix}_Socket_{tag}_{stag}", (0.026, 0.030, 0.038),
                (sign * 0.598, ty, -0.046), 0.003, 2, white, col, root,
            )
            create_cylinder(
                f"{prefix}_Cap_{tag}_{stag}", 0.0155, -0.009, 0.009, (0, 0), 24, 0.001, chrome, col, root,
                rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(sign * 0.578, ty, -0.050),
            )
    return root


# ---------------------------------------------------------------------------
# 7. Standing Water Dispenser (20L Jug) — floor, ~0.34 x 0.36 x 1.32 m
# ---------------------------------------------------------------------------
def build_water_dispenser(mats, col, prefix="WD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    white = mats["appliance_white"]
    steel = mats["steel"]
    chrome = mats["chrome"]
    rubber = mats["rubber"]
    red = mats["marker_red"]
    blue = mats["marker_blue"]
    led_g = mats["led_green"]
    jug_blue = mats["water_jug_blue"]

    # 4 rubber base glides flush at Z = 0.000..0.012
    for tag, gx, gy in [("FL", -0.125, -0.130), ("FR", 0.125, -0.130), ("BL", -0.125, 0.130), ("BR", 0.125, 0.130)]:
        create_cylinder(f"{prefix}_Glide_{tag}", 0.018, 0.000, 0.012, (gx, gy), 18, 0.002, rubber, col, root)

    # Appliance white cabinet (0.33 x 0.34 x 0.90 m, Z = 0.012..0.912) with real recessed alcove
    create_rounded_slab(f"{prefix}_CabLower", (0.330, 0.340, 0.548), (0.0, 0.0, 0.286), 0.016, 0.004, white, col, root, corner_segs=6, bevel_segs=2)
    create_beveled_box(f"{prefix}_CabBackMid", (0.330, 0.260, 0.240), (0.0, 0.040, 0.680), 0.006, 2, white, col, root)
    for tag, sx in [("L", -0.1475), ("R", 0.1475)]:
        create_beveled_box(f"{prefix}_AlcoveSide_{tag}", (0.035, 0.080, 0.240), (sx, -0.130, 0.680), 0.004, 2, white, col, root)
    create_rounded_slab(f"{prefix}_CabTop", (0.330, 0.340, 0.112), (0.0, 0.0, 0.856), 0.016, 0.005, white, col, root, corner_segs=6, bevel_segs=2)

    # Lower steel accent door panel + subtle chrome pull strip
    create_rounded_slab(f"{prefix}_DoorPanel", (0.276, 0.014, 0.432), (0.0, -0.172, 0.286), 0.012, 0.003, steel, col, root, corner_segs=6, bevel_segs=2)
    create_beveled_box(f"{prefix}_DoorHandle", (0.072, 0.010, 0.014), (0.0, -0.181, 0.478), 0.003, 2, chrome, col, root)

    # Recessed alcove drip tray & rubber slotted grill
    create_beveled_box(f"{prefix}_DripTray", (0.266, 0.098, 0.022), (0.0, -0.138, 0.562), 0.004, 2, white, col, root)
    create_beveled_box(f"{prefix}_DripGrill", (0.242, 0.082, 0.008), (0.0, -0.138, 0.576), 0.002, 1, rubber, col, root)
    for k in range(5):
        gy = -0.168 + k * 0.015
        create_beveled_box(f"{prefix}_GrillRib_{k}", (0.232, 0.004, 0.004), (0.0, gy, 0.581), 0.0005, 1, steel, col, root)

    # Hot (red) & Cold (blue) dispensing spigots inside alcove
    for tag, sx, tap_mat in [("Hot", -0.062, red), ("Cold", 0.062, blue)]:
        create_beveled_box(f"{prefix}_TapBody_{tag}", (0.036, 0.044, 0.040), (sx, -0.125, 0.780), 0.004, 2, white, col, root)
        create_cylinder(f"{prefix}_Nozzle_{tag}", 0.009, 0.736, 0.764, (sx, -0.132), 14, 0.001, white, col, root)
        create_beveled_box(f"{prefix}_Lever_{tag}", (0.032, 0.009, 0.044), (sx, -0.150, 0.774), 0.002, 2, tap_mat, col, root, rot_xyz=(math.radians(-12.0), 0.0, 0.0))

    # Header indicator LEDs (hot red + ready green)
    create_sphere(f"{prefix}_LedHot", 0.005, (-0.022, -0.171, 0.858), red, col, root, scale_xyz=(1.0, 0.45, 1.0))
    create_sphere(f"{prefix}_LedCold", 0.005, (0.022, -0.171, 0.858), led_g, col, root, scale_xyz=(1.0, 0.45, 1.0))

    # Circular bottle collar neck (Z = 0.912..0.960)
    create_cylinder(f"{prefix}_Collar", 0.098, 0.912, 0.960, (0.0, 0.0), 32, 0.004, white, col, root, radius_top=0.084)

    # Ribbed translucent 20L water jug (R = 0.135 m, Z = 0.94..1.32 m)
    jug_prof = [
        (0.000, 0.940),
        (0.036, 0.940),
        (0.038, 0.965),
        (0.056, 0.985),
        (0.114, 1.016),
        (0.133, 1.042),
        (0.135, 1.066),
        (0.128, 1.084),
        (0.135, 1.102),
        (0.135, 1.132),
        (0.128, 1.150),
        (0.135, 1.168),
        (0.135, 1.198),
        (0.128, 1.216),
        (0.135, 1.234),
        (0.134, 1.268),
        (0.122, 1.294),
        (0.094, 1.312),
        (0.052, 1.319),
        (0.000, 1.320),
    ]
    _create_lathe(f"{prefix}_WaterJug", jug_prof, (0.0, 0.0, 0.0), jug_blue, col, root, segments=36)
    return root


# ---------------------------------------------------------------------------
# 8. Desktop Computer Set — tabletop, ~0.78 x 0.46 x 0.44 m (zero overlap)
# ---------------------------------------------------------------------------
def build_desktop_computer(mats, col, prefix="PC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    steel = mats["steel"]
    alu = mats["aluminum"]
    chrome = mats["chrome"]
    rubber = mats["rubber"]
    scr = mats["screen_dark"]
    key_m = mats["keycap_dark"]
    led_g = mats["led_green"]

    # --- 24" Thin-bezel Monitor (left-center at X=-0.10, Y=0.08, X in [-0.37, +0.17]) ---
    mx, my = -0.10, 0.08
    # Flat aluminum base resting flush on Z = 0.000..0.010
    create_rounded_slab(
        f"{prefix}_MonBase", (0.210, 0.160, 0.010), (mx, my, 0.005),
        0.012, 0.002, alu, col, root, corner_segs=6, bevel_segs=2,
    )
    # Angled stand neck + rear hinge block
    create_beveled_box(
        f"{prefix}_MonNeck", (0.046, 0.014, 0.235), (mx, my + 0.044, 0.122),
        0.003, 2, alu, col, root, rot_xyz=(math.radians(-7.0), 0.0, 0.0),
    )
    create_beveled_box(f"{prefix}_MonMount", (0.068, 0.022, 0.056), (mx, my + 0.018, 0.242), 0.003, 2, steel, col, root)
    # Monitor bezel chassis (0.54 x 0.022 x 0.32 m, Z = 0.12..0.44)
    create_rounded_slab(
        f"{prefix}_MonChassis", (0.540, 0.022, 0.320), (mx, my, 0.280),
        0.008, 0.003, steel, col, root, corner_segs=4, bevel_segs=2,
    )
    # Glowing dark-blue screen panel facing -Y
    create_beveled_box(
        f"{prefix}_Screen", (0.518, 0.004, 0.294), (mx, my - 0.0105, 0.284),
        0.001, 1, scr, col, root,
    )
    create_sphere(f"{prefix}_MonLed", 0.0032, (mx + 0.244, my - 0.012, 0.128), led_g, col, root, scale_xyz=(1.0, 0.4, 1.0))

    # --- Low-profile Keyboard (X=-0.20, Y=-0.14 -> X in [-0.39, -0.01], Y in [-0.2075, -0.0725]) ---
    kx, ky = -0.20, -0.14
    create_rounded_slab(
        f"{prefix}_KbFrame", (0.380, 0.135, 0.013), (kx, ky, 0.0065),
        0.008, 0.002, alu, col, root, corner_segs=4, bevel_segs=2,
    )
    row_specs = [
        ("Fn", 0.048, 0.012, 0.354),
        ("Num", 0.026, 0.016, 0.354),
        ("Qwe", 0.004, 0.016, 0.354),
        ("Asd", -0.018, 0.016, 0.354),
        ("Space", -0.042, 0.018, 0.354),
    ]
    for rtag, dy, rd, rw in row_specs:
        create_beveled_box(
            f"{prefix}_KbRow_{rtag}", (rw, rd, 0.006), (kx, ky + dy, 0.0155),
            0.0012, 1, key_m, col, root,
        )

    # --- Mousepad + Mouse (X=+0.10, Y=-0.135 -> X in [+0.0175, +0.1825], Y in [-0.2275, -0.0425]) ---
    px, py = 0.10, -0.135
    create_rounded_slab(
        f"{prefix}_Mousepad", (0.165, 0.185, 0.004), (px, py, 0.002),
        0.014, 0.001, rubber, col, root, corner_segs=6, bevel_segs=1,
    )
    create_sphere(f"{prefix}_MouseBody", 0.030, (px, py, 0.019), key_m, col, root, u_seg=22, v_seg=14, scale_xyz=(1.0, 1.78, 0.50))
    create_beveled_box(f"{prefix}_MouseWheel", (0.005, 0.014, 0.006), (px, py - 0.026, 0.031), 0.001, 1, chrome, col, root)

    # --- Mini-Tower PC (X=+0.30, Y=+0.05 -> X in [+0.21, +0.39], Y in [-0.13, +0.23], zero overlap!) ---
    tx, ty = 0.30, 0.05
    for tag, fx, fy in [("FL", -0.068, -0.145), ("FR", 0.068, -0.145), ("BL", -0.068, 0.145), ("BR", 0.068, 0.145)]:
        create_cylinder(f"{prefix}_TowerFoot_{tag}", 0.012, 0.000, 0.010, (tx + fx, ty + fy), 14, 0.001, rubber, col, root)
    create_rounded_slab(
        f"{prefix}_Tower", (0.180, 0.360, 0.376), (tx, ty, 0.198),
        0.008, 0.004, steel, col, root, corner_segs=4, bevel_segs=2,
    )
    # Brushed aluminum front bezel strip, intake vent slots, USB ports & glowing power LED
    create_beveled_box(f"{prefix}_TowerFrontTrim", (0.164, 0.006, 0.354), (tx, ty - 0.181, 0.198), 0.002, 2, alu, col, root)
    for k in range(6):
        vz = 0.072 + k * 0.018
        create_beveled_box(f"{prefix}_TowerVent_{k}", (0.124, 0.004, 0.006), (tx, ty - 0.184, vz), 0.0005, 1, rubber, col, root)
    # Power button ring + glowing green LED
    create_cylinder(
        f"{prefix}_PwrBtn", 0.010, -0.004, 0.004, (0, 0), 18, 0.001, chrome, col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(tx, ty - 0.185, 0.330),
    )
    create_sphere(f"{prefix}_TowerLed", 0.005, (tx, ty - 0.187, 0.330), led_g, col, root, scale_xyz=(1.0, 0.4, 1.0))
    # Dual front USB slots
    for ux in (-0.022, 0.022):
        create_beveled_box(f"{prefix}_Usb_{ux:.2f}", (0.014, 0.004, 0.006), (tx + ux, ty - 0.185, 0.285), 0.0005, 1, rubber, col, root)
    return root


EQUIP_BUILDERS = {
    "ceiling_fan": build_ceiling_fan,
    "wall_fan": build_wall_fan,
    "ac_split_unit": build_ac_split_unit,
    "ceiling_projector": build_ceiling_projector,
    "projector_screen": build_projector_screen,
    "ceiling_light_led": build_ceiling_light_led,
    "water_dispenser": build_water_dispenser,
    "desktop_computer": build_desktop_computer,
}
