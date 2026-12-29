"""
12 additional modular 3D school & classroom table builders for Blender 5.1+:
  - 6 authentic Cambodian school / university tables (region='cambodia')
  - 6 modern & specialized international classroom tables (region='international')

Reuses shared helpers, honey-oak / cork textures, and base PBR materials
from classroom_builders.py.

Coordinate conventions (Meters, Z-up in Blender -> Y-up in GLB):
  - Floor-placed, centered horizontally around (X=0, Y=0).
  - Lowest contact point rests flush at Z=0.000.
  - Primary student/user front faces -Y (+Z in glTF/GLB).
"""

import math
import os
import numpy as np

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from classroom_builders import (
    _save_png_raw_and_reload,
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
    create_handle_bar,
    _create_capsule_cutter,
)


# ---------------------------------------------------------------------------
# Table Catalog Metadata (12 new tables)
# ---------------------------------------------------------------------------
TABLE_SPECS = [
    # --- Authentic Cambodian School & University Tables (6) ---
    {
        "id": "cambodia_double_desk",
        "name": "Cambodia Hardwood Double Desk & Bench",
        "nameKm": "តុសិស្ស២នាក់ឈើ",
        "category": "tables",
        "region": "cambodia",
        "seats": 2,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_steel_double_desk",
        "name": "Cambodia MoEYS Steel Double Desk",
        "nameKm": "តុសិស្សដែក២នាក់",
        "category": "tables",
        "region": "cambodia",
        "seats": 2,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_lecture_bench",
        "name": "Cambodia University Lecture Bench",
        "nameKm": "តុសាលប្រជុំ/សាកលវិទ្យាល័យ",
        "category": "tables",
        "region": "cambodia",
        "seats": 4,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_teacher_desk",
        "name": "Cambodia Hardwood Teacher Desk",
        "nameKm": "តុគ្រូឈើប្រណិត",
        "category": "tables",
        "region": "cambodia",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_tablet_arm_chair",
        "name": "Cambodia Tablet-Arm Lecture Chair",
        "nameKm": "កៅអីមានតុសរសេរ",
        "category": "tables",
        "region": "cambodia",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "cambodia_folding_table",
        "name": "Cambodia Folding Study Table",
        "nameKm": "តុបត់សិក្សា",
        "category": "tables",
        "region": "cambodia",
        "seats": 2,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    # --- Modern & Specialized Classroom Tables (6) ---
    {
        "id": "single_student_desk",
        "name": "Single Student / Exam Desk",
        "category": "tables",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "round_group_table",
        "name": "Round Collaborative Group Table",
        "category": "tables",
        "region": "international",
        "seats": 4,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "trapezoid_table",
        "name": "Modular 60° Trapezoid Table",
        "category": "tables",
        "region": "international",
        "seats": 2,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "computer_lab_desk",
        "name": "Computer / IT Lab Desk",
        "category": "tables",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "science_lab_table",
        "name": "Science Lab Bench (with Sink)",
        "category": "tables",
        "region": "international",
        "seats": 4,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "drafting_art_table",
        "name": "Drafting / Art Studio Table",
        "category": "tables",
        "region": "international",
        "seats": 1,
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
]


# ---------------------------------------------------------------------------
# Extra Procedural Cambodian Hardwood Texture & Extended Materials
# ---------------------------------------------------------------------------
def generate_teak_texture(tex_dir):
    os.makedirs(tex_dir, exist_ok=True)
    rng = np.random.default_rng(108)
    size = 1024
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    n_planks = 4
    plank_id = np.floor(V * n_planks).astype(np.int32)
    plank_v = (V * n_planks) % 1.0
    plank_tone = np.array([1.00, 0.90, 1.06, 0.88], dtype=np.float32)[plank_id]
    plank_shift = np.array([0.00, 0.41, 0.68, 0.23], dtype=np.float32)[plank_id]
    plank_freq = np.array([0.92, 1.12, 0.84, 1.04], dtype=np.float32)[plank_id]
    Us = (U + plank_shift) % 1.0

    warp = (
        0.115 * np.sin(2.0 * np.pi * Us * 1.0 + plank_id * 2.1)
        + 0.055 * np.sin(2.0 * np.pi * Us * 2.0 + plank_id * 1.3 + 0.5)
        + 0.025 * np.sin(2.0 * np.pi * Us * 4.0 + plank_v * 2.0 * np.pi)
    )
    rings_coord = (plank_v + warp) * 4.2 * plank_freq
    ring_a = 0.5 + 0.5 * np.sin(2.0 * np.pi * rings_coord)
    ring_b = 0.5 + 0.5 * np.sin(2.0 * np.pi * (rings_coord * 2.0 + 0.28))
    rings = np.clip(0.70 * (ring_a ** 1.5) + 0.30 * (ring_b ** 1.3), 0.0, 1.0)

    raw = rng.standard_normal((size // 2, size)).astype(np.float32)
    fiber = sum(np.roll(raw, k, axis=1) for k in range(-3, 4)) / 7.0
    fiber_full = np.repeat(fiber, 2, axis=0)
    fiber_full = (fiber_full - fiber_full.min()) / (fiber_full.max() - fiber_full.min() + 1e-6)

    seam_dist = np.minimum(plank_v, 1.0 - plank_v)
    seam_mask = np.clip(seam_dist / 0.010, 0.0, 1.0)
    seam_dark = 0.84 + 0.16 * seam_mask

    # Rich Cambodian Beng / Teak tropical hardwood palette (warm reddish-amber)
    light_tk = np.array([0.615, 0.360, 0.175], dtype=np.float32)
    mid_tk = np.array([0.485, 0.255, 0.115], dtype=np.float32)
    dark_tk = np.array([0.310, 0.150, 0.068], dtype=np.float32)

    t = np.clip(0.60 * rings + 0.30 * fiber_full + 0.10 * (1.0 - seam_mask), 0.0, 1.0)
    albedo = np.where(
        t[..., None] < 0.5,
        dark_tk + (mid_tk - dark_tk) * (t[..., None] * 2.0),
        mid_tk + (light_tk - mid_tk) * ((t[..., None] - 0.5) * 2.0),
    )
    albedo = np.clip(albedo * plank_tone[..., None] * seam_dark[..., None], 0.0, 1.0)
    return _save_png_raw_and_reload("teak_kh_albedo", os.path.join(tex_dir, "teak_kh_albedo.png"), albedo, 'sRGB')


def add_extended_table_materials(mats, teak_img, oak_rough_img):
    # Rich Cambodian Beng / Teak hardwood (lacquered school-desk sheen)
    mat_tk = bpy.data.materials.new("Wood_Teak_KH")
    nt = mat_tk.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.14
    bsdf.inputs["Coat Roughness"].default_value = 0.24
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = teak_img
    ta.extension = 'REPEAT'
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = oak_rough_img
    tr.extension = 'REPEAT'
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.045
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(tc.outputs["UV"], ta.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], tr.inputs["Vector"])
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tr.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["teak"] = mat_tk

    mats["school_blue"] = _simple_mat("Steel_SchoolBlue", (0.095, 0.245, 0.445), metallic=0.62, roughness=0.42)
    mats["brass"] = _simple_mat("Brass_Knob", (0.78, 0.59, 0.24), metallic=0.92, roughness=0.26)
    mats["hdpe_white"] = _simple_mat("HDPE_White", (0.91, 0.91, 0.89), metallic=0.0, roughness=0.48, spec=0.32)
    mats["epoxy_black"] = _simple_mat("Epoxy_LabBlack", (0.042, 0.046, 0.052), metallic=0.0, roughness=0.28, coat=0.18, coat_rough=0.20)
    mats["seat_navy"] = _simple_mat("Seat_Navy", (0.09, 0.16, 0.31), metallic=0.0, roughness=0.42, spec=0.35)
    return mats


# Helper for angled cylinder strut between two 3D points
def _strut_between(name, p0, p1, radius, mat, col, parent, segs=16):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    return create_cylinder(
        name, radius, -length * 0.5, length * 0.5, (0, 0), segs, 0.0005, mat, col, parent,
        rot_xyz=quat.to_euler(), loc_override=mid,
    )


def _create_trapezoid_prism(name, back_w, front_w, depth, height, center_xyz, bevel_w, mat, col, parent):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.parent = parent

    bm = bmesh.new()
    hd = depth * 0.5
    hh = height * 0.5
    pts = [
        (-front_w * 0.5, -hd),
        ( front_w * 0.5, -hd),
        ( back_w * 0.5,   hd),
        (-back_w * 0.5,   hd),
    ]
    bot = [bm.verts.new((px, py, -hh)) for px, py in pts]
    top = [bm.verts.new((px, py,  hh)) for px, py in pts]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bot[i], bot[j], top[j], top[i]))

    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=0.80, scale_v=1.35, wood_axis="X")
    set_sharp_edges_and_smooth(obj, angle_deg=30.0, add_edge_split=True)
    return obj


# ---------------------------------------------------------------------------
# 1. Cambodia Hardwood Double Desk & Attached Bench (1.20 x 0.86 x 0.74 m)
# ---------------------------------------------------------------------------
def build_cambodia_double_desk(mats, col, prefix="KH_DD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    # Heavy hardwood floor runners connecting desk & bench rigidly (Z = 0.000..0.050)
    for tag, sx in [("L", -0.52), ("R", 0.52)]:
        create_beveled_box(f"{prefix}_Runner_{tag}", (0.046, 0.820, 0.050), (sx, 0.020, 0.025), 0.004, 2, tk, col, root)
        # Desk rear legs (Y = +0.39) & front legs (Y = +0.06)
        create_beveled_box(f"{prefix}_DeskLegF_{tag}", (0.044, 0.044, 0.662), (sx, 0.060, 0.381), 0.003, 2, tk, col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_DeskLegB_{tag}", (0.044, 0.044, 0.662), (sx, 0.390, 0.381), 0.003, 2, tk, col, root, only_vertical=True)
        # Desk side upper apron
        create_beveled_box(f"{prefix}_SideRail_{tag}", (0.026, 0.286, 0.142), (sx, 0.225, 0.641), 0.002, 2, tk, col, root)
        # Bench legs (front Y = -0.11, rear Y = -0.34)
        create_beveled_box(f"{prefix}_BenchLegF_{tag}", (0.042, 0.042, 0.368), (sx, -0.115, 0.234), 0.003, 2, tk, col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_BenchLegB_{tag}", (0.042, 0.042, 0.368), (sx, -0.340, 0.234), 0.003, 2, tk, col, root, only_vertical=True)
        # Backrest uprights rising cleanly from rear bench leg
        create_beveled_box(f"{prefix}_BackPost_{tag}", (0.040, 0.036, 0.345), (sx, -0.365, 0.585), 0.003, 2, tk, col, root, rot_xyz=(math.radians(6.0), 0, 0))

    # Footrest rail & front modesty panel
    create_beveled_box(f"{prefix}_Footrest", (1.000, 0.036, 0.034), (0.0, 0.060, 0.140), 0.003, 2, tk, col, root)
    create_beveled_box(f"{prefix}_Modesty", (1.000, 0.022, 0.372), (0.0, 0.405, 0.526), 0.002, 2, tk, col, root)

    # Full-width under-desk wooden book shelf (Z = 0.570..0.590)
    create_beveled_box(f"{prefix}_Shelf", (1.000, 0.330, 0.020), (0.0, 0.225, 0.580), 0.002, 2, tk, col, root)
    # Center divider inside book cubby (2 students!)
    create_beveled_box(f"{prefix}_Divider", (0.018, 0.310, 0.122), (0.0, 0.225, 0.651), 0.002, 1, tk, col, root)

    # Hardwood desktop (1.20 x 0.41 x 0.028, Y = +0.02..+0.43, Z = 0.712..0.740) with twin pen grooves
    top = create_rounded_slab(f"{prefix}_Desktop", (1.200, 0.410, 0.028), (0.0, 0.225, 0.726), 0.014, 0.003, tk, col, root, corner_segs=6, bevel_segs=2)
    for gx, gtag in [(-0.30, "L"), (0.30, "R")]:
        cutter = _create_capsule_cutter(f"{prefix}_Cut_{gtag}", 0.200, 0.018, 0.005, (gx, 0.360, 0.740))
        mod = top.modifiers.new(f"Groove_{gtag}", 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.solver = 'EXACT'
        mod.object = cutter
        bpy.ops.object.select_all(action='DESELECT')
        top.select_set(True)
        bpy.context.view_layer.objects.active = top
        bpy.ops.object.modifier_apply(modifier=mod.name)
        cm = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(cm)
    assign_single_mat(top, tk)
    apply_box_uv(top, scale_u=0.80, scale_v=1.40, wood_axis="X")
    top.modifiers.clear()
    set_sharp_edges_and_smooth(top, angle_deg=26.0, add_edge_split=True)

    # Integrated 2-student hardwood bench (Y = -0.35..-0.09, Z = 0.418..0.440)
    create_rounded_slab(f"{prefix}_BenchSeat", (1.200, 0.260, 0.024), (0.0, -0.220, 0.428), 0.012, 0.003, tk, col, root, corner_segs=6, bevel_segs=2)
    # Two horizontal slatted backrest rails behind students (Y = -0.355)
    for rz, rtag in [(0.615, "Low"), (0.715, "High")]:
        create_beveled_box(f"{prefix}_BackSlat_{rtag}", (1.180, 0.020, 0.068), (0.0, -0.356, rz), 0.003, 2, tk, col, root, rot_xyz=(math.radians(6.0), 0, 0))
    return root


# ---------------------------------------------------------------------------
# 2. Cambodia MoEYS Steel-Frame Double Desk (1.20 x 0.50 x 0.75 m)
# ---------------------------------------------------------------------------
def build_cambodia_steel_double_desk(mats, col, prefix="KH_SD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    blue = mats["school_blue"]
    lx, ly, ls = 0.530, 0.195, 0.035

    # Laminated honey-oak tabletop (1.20 x 0.50 x 0.028)
    create_rounded_slab(f"{prefix}_Top", (1.200, 0.500, 0.028), (0.0, 0.0, 0.736), 0.016, 0.003, mats["wood"], col, root, corner_segs=8, bevel_segs=2)

    # Welded blue steel legs + rubber feet
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.708), (x, y, 0.368), 0.004, 2, blue, col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.020, 0.000, 0.014, (x, y), 20, 0.002, mats["rubber"], col, root)

    span_x = (lx - ls * 0.5) * 2.0
    span_y = (ly - ls * 0.5) * 2.0
    create_beveled_box(f"{prefix}_Apron_F", (span_x, 0.024, 0.034), (0.0, -ly, 0.705), 0.002, 2, blue, col, root)
    create_beveled_box(f"{prefix}_Apron_B", (span_x, 0.024, 0.034), (0.0,  ly, 0.705), 0.002, 2, blue, col, root)
    create_beveled_box(f"{prefix}_Stretch_L", (0.024, span_y, 0.024), (-lx, 0.0, 0.140), 0.002, 2, blue, col, root)
    create_beveled_box(f"{prefix}_Stretch_R", (0.024, span_y, 0.024), ( lx, 0.0, 0.140), 0.002, 2, blue, col, root)
    create_beveled_box(f"{prefix}_CrossB", (span_x, 0.024, 0.024), (0.0, ly, 0.140), 0.002, 2, blue, col, root)

    # Blue steel modesty panel (+Y) + steel under-desk book shelf
    create_beveled_box(f"{prefix}_Modesty", (span_x, 0.012, 0.340), (0.0, ly, 0.520), 0.002, 1, blue, col, root)
    create_beveled_box(f"{prefix}_Shelf", (span_x, 0.360, 0.012), (0.0, 0.015, 0.575), 0.002, 1, blue, col, root)
    create_beveled_box(f"{prefix}_ShelfSide_L", (0.012, 0.355, 0.130), (-lx + ls * 0.5 + 0.006, 0.015, 0.640), 0.001, 1, blue, col, root)
    create_beveled_box(f"{prefix}_ShelfSide_R", (0.012, 0.355, 0.130), ( lx - ls * 0.5 - 0.006, 0.015, 0.640), 0.001, 1, blue, col, root)

    # Twin chrome side bag hooks (left & right)
    for stag, sign in [("L", -1.0), ("R", 1.0)]:
        hx = sign * (lx + ls * 0.5 + 0.002)
        create_curve_tube(
            f"{prefix}_Hook_{stag}",
            [
                ((hx, 0.0, 0.695), (hx, 0.0, 0.695), (hx + sign * 0.014, 0.0, 0.695)),
                ((hx + sign * 0.018, 0.0, 0.652), (hx + sign * 0.018, 0.0, 0.675), (hx + sign * 0.022, 0.0, 0.638)),
                ((hx + sign * 0.038, 0.0, 0.648), (hx + sign * 0.036, 0.0, 0.636), (hx + sign * 0.040, 0.0, 0.655)),
            ],
            0.004, mats["chrome"], col, root,
        )
        create_sphere(f"{prefix}_HookTip_{stag}", 0.006, (hx + sign * 0.038, 0.0, 0.648), mats["chrome"], col, root)
    return root


# ---------------------------------------------------------------------------
# 3. Cambodia University Lecture Hall Long Bench (2.00 x 0.52 x 0.76 m)
# ---------------------------------------------------------------------------
def build_cambodia_lecture_bench(mats, col, prefix="KH_LB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # 2.00 m long honey-oak tabletop
    create_rounded_slab(f"{prefix}_Top", (2.000, 0.520, 0.030), (0.0, 0.0, 0.745), 0.016, 0.003, mats["wood"], col, root, corner_segs=8, bevel_segs=2)

    # 3 twin-T charcoal steel leg columns with floor runners & rubber feet
    for tag, cx in [("L", -0.86), ("C", 0.00), ("R", 0.86)]:
        create_beveled_box(f"{prefix}_Col_{tag}", (0.040, 0.040, 0.678), (cx, 0.020, 0.391), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_FootBar_{tag}", (0.044, 0.480, 0.038), (cx, 0.0, 0.033), 0.004, 2, mats["steel"], col, root)
        create_beveled_box(f"{prefix}_TopBar_{tag}", (0.040, 0.440, 0.032), (cx, 0.0, 0.714), 0.003, 2, mats["steel"], col, root)
        for fy, ftag in [(-0.20, "F"), (0.20, "B")]:
            create_cylinder(f"{prefix}_Pad_{tag}_{ftag}", 0.020, 0.000, 0.014, (cx, fy), 20, 0.002, mats["rubber"], col, root)

    # Full-length front modesty panel (+Y) and under-desk book/bag shelf
    create_beveled_box(f"{prefix}_Modesty", (1.880, 0.014, 0.380), (0.0, 0.220, 0.520), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Shelf", (1.880, 0.360, 0.016), (0.0, 0.035, 0.585), 0.002, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Stretch", (1.720, 0.028, 0.028), (0.0, 0.020, 0.145), 0.003, 2, mats["steel"], col, root)
    return root


# ---------------------------------------------------------------------------
# 4. Cambodia Hardwood Teacher Desk (1.40 x 0.70 x 0.76 m)
# ---------------------------------------------------------------------------
def build_cambodia_teacher_desk(mats, col, prefix="KH_TD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    lx, ly, ls = 0.610, 0.270, 0.052

    # Overhanging solid beveled hardwood top (1.40 x 0.70 x 0.038)
    create_rounded_slab(f"{prefix}_Top", (1.400, 0.700, 0.038), (0.0, 0.0, 0.741), 0.014, 0.004, tk, col, root, corner_segs=6, bevel_segs=3)

    # 4 heavy square beveled hardwood legs on dark glides
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.712), (x, y, 0.366), 0.004, 2, tk, col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_Glide_{tag}", (ls - 0.006, ls - 0.006, 0.010), (x, y, 0.005), 0.001, 1, mats["rubber"], col, root)

    # Left wooden side panel & framed front modesty panel (+Y)
    create_beveled_box(f"{prefix}_SideL", (0.022, 0.488, 0.420), (-lx, 0.0, 0.512), 0.002, 1, tk, col, root)
    create_beveled_box(f"{prefix}_Modesty", (1.168, 0.022, 0.460), (0.0, ly, 0.492), 0.002, 1, tk, col, root)
    # Recessed decorative molding frame on front modesty panel (+Y)
    create_beveled_box(f"{prefix}_ModestyTrim", (1.020, 0.010, 0.320), (0.0, ly + 0.014, 0.492), 0.002, 2, tk, col, root)

    # Shallow center pencil drawer facing -Y
    create_beveled_box(f"{prefix}_CenterBox", (0.640, 0.490, 0.105), (-0.210, 0.0, 0.670), 0.002, 1, tk, col, root)
    create_beveled_box(f"{prefix}_CenterFront", (0.625, 0.020, 0.092), (-0.210, -0.255, 0.670), 0.003, 2, tk, col, root)
    create_sphere(f"{prefix}_CenterKnob", 0.013, (-0.210, -0.278, 0.670), mats["brass"], col, root)

    # Right-side 3-drawer hardwood pedestal facing -Y
    ped_xc = 0.375
    create_beveled_box(f"{prefix}_Pedestal", (0.440, 0.520, 0.620), (ped_xc, 0.0, 0.412), 0.003, 2, tk, col, root)
    for dtag, z0, dh in [("Top", 0.562, 0.140), ("Mid", 0.392, 0.160), ("Bot", 0.120, 0.262)]:
        dzc = z0 + dh * 0.5
        create_beveled_box(f"{prefix}_Draw_{dtag}", (0.416, 0.020, dh), (ped_xc, -0.270, dzc), 0.003, 2, tk, col, root)
        create_sphere(f"{prefix}_Knob_{dtag}", 0.014, (ped_xc, -0.292, dzc), mats["brass"], col, root)
    # Brass lock escutcheon on top drawer
    create_cylinder(f"{prefix}_Lock", 0.010, -0.003, 0.003, (0, 0), 16, 0.001, mats["brass"], col, root,
                    rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(ped_xc + 0.155, -0.282, 0.655))
    return root


# ---------------------------------------------------------------------------
# 5. Cambodia Tablet-Arm Lecture Chair (0.64 x 0.72 x 0.80 m, right-hand=-X)
# ---------------------------------------------------------------------------
def build_cambodia_tablet_arm_chair(mats, col, prefix="KH_TA"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    chr_m = mats["chrome"]
    # 4 legs (seat shifted slightly +X so overall chair + tablet centers cleanly at X=0)
    ox = 0.06
    lx_f, ly_f, lx_b, ly_b = 0.195, -0.175, 0.195, 0.195
    for tag, x, y in [("FL", ox - lx_f, ly_f), ("FR", ox + lx_f, ly_f), ("BL", ox - lx_b, ly_b), ("BR", ox + lx_b, ly_b)]:
        create_cylinder(f"{prefix}_Leg_{tag}", 0.012, 0.014, 0.432, (x, y), 18, 0.001, chr_m, col, root)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.015, 0.000, 0.014, (x, y), 18, 0.002, mats["rubber"], col, root)

    # Under-seat frame + lower wire book rack (Z = 0.16)
    create_beveled_box(f"{prefix}_FrameL", (0.020, 0.370, 0.020), (ox - lx_f, 0.010, 0.425), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_FrameR", (0.020, 0.370, 0.020), (ox + lx_f, 0.010, 0.425), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_RackSideL", (0.010, 0.360, 0.010), (ox - lx_f, 0.010, 0.165), 0.001, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_RackSideR", (0.010, 0.360, 0.010), (ox + lx_f, 0.010, 0.165), 0.001, 1, mats["steel"], col, root)
    for ry in (-0.12, -0.02, 0.08, 0.16):
        create_cylinder(f"{prefix}_RackWire_{ry:.2f}", 0.004, -0.195, 0.195, (0, 0), 10, 0.0, chr_m, col, root,
                        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(ox, ry, 0.165))

    # Molded navy seat & curved backrest (student faces -Y)
    create_rounded_slab(f"{prefix}_Seat", (0.420, 0.410, 0.028), (ox, 0.005, 0.448), 0.036, 0.010, mats["seat_navy"], col, root, corner_segs=8, bevel_segs=3)
    tilt = math.radians(8.0)
    for stag, sx in [("L", ox - 0.17), ("R", ox + 0.17)]:
        _strut_between(f"{prefix}_BackTube_{stag}", (sx, ly_b, 0.425), (sx, 0.240, 0.720), 0.011, chr_m, col, root)
    create_rounded_slab(
        f"{prefix}_Backrest", (0.410, 0.024, 0.240), (ox, 0.228, 0.680),
        0.020, 0.010, mats["seat_navy"], col, root, corner_segs=6, bevel_segs=2, rot_xyz=(-tilt, 0, 0),
    )

    # Right-handed writing tablet arm on student's RIGHT (-X side since facing -Y)
    tx = ox - 0.285  # -0.225
    create_rounded_slab(
        f"{prefix}_Tablet", (0.280, 0.540, 0.020), (tx, -0.130, 0.708),
        0.032, 0.004, mats["wood"], col, root, corner_segs=8, bevel_segs=2,
    )
    # Curved chrome support struts connecting right-hand frame to underside of tablet
    _strut_between(f"{prefix}_ArmStrut_F", (ox - lx_f, ly_f, 0.420), (tx + 0.04, -0.280, 0.698), 0.011, chr_m, col, root)
    _strut_between(f"{prefix}_ArmStrut_B", (ox - lx_f, 0.095, 0.425), (tx + 0.06, 0.060, 0.698), 0.011, chr_m, col, root)
    return root


# ---------------------------------------------------------------------------
# 6. Cambodia Blow-Molded Folding Study Table (1.22 x 0.61 x 0.74 m)
# ---------------------------------------------------------------------------
def build_cambodia_folding_table(mats, col, prefix="KH_FT"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Thick rounded HDPE white top (1.22 x 0.61 x 0.040)
    create_rounded_slab(f"{prefix}_Top", (1.220, 0.610, 0.040), (0.0, 0.0, 0.720), 0.032, 0.008, mats["hdpe_white"], col, root, corner_segs=8, bevel_segs=3)
    # Under-top steel perimeter rail & center hinge brace
    create_beveled_box(f"{prefix}_RailF", (1.100, 0.024, 0.026), (0.0, -0.245, 0.687), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_RailB", (1.100, 0.024, 0.026), (0.0,  0.245, 0.687), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CenterBar", (0.980, 0.022, 0.022), (0.0, 0.0, 0.682), 0.002, 1, mats["steel"], col, root)

    # Two tubular steel wishbone folding leg frames + diagonal lock struts
    for tag, sx in [("L", -0.48), ("R", 0.48)]:
        for ftag, fy in [("F", -0.23), ("B", 0.23)]:
            _strut_between(f"{prefix}_Leg_{tag}_{ftag}", (sx, fy, 0.014), (sx, fy * 0.76, 0.688), 0.013, mats["steel"], col, root)
            create_cylinder(f"{prefix}_Cap_{tag}_{ftag}", 0.016, 0.000, 0.014, (sx, fy), 18, 0.002, mats["rubber"], col, root)
        # Crossbar linking wishbone legs
        create_cylinder(f"{prefix}_Tie_{tag}", 0.010, -0.21, 0.21, (0, 0), 14, 0.0, mats["steel"], col, root,
                        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(sx, 0.0, 0.280))
        # Diagonal folding lock strut up to center bar
        sign = -1.0 if sx < 0 else 1.0
        _strut_between(f"{prefix}_LockStrut_{tag}", (sx, 0.0, 0.280), (sign * 0.22, 0.0, 0.680), 0.008, mats["steel"], col, root)
    return root


# ---------------------------------------------------------------------------
# 7. Single Student / Exam Desk (0.70 x 0.50 x 0.75 m)
# ---------------------------------------------------------------------------
def build_single_student_desk(mats, col, prefix="SSD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    create_rounded_slab(f"{prefix}_Top", (0.700, 0.500, 0.028), (0.0, 0.0, 0.736), 0.018, 0.003, mats["wood"], col, root, corner_segs=8, bevel_segs=2)

    lx, ly, ls = 0.290, 0.195, 0.032
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.708), (x, y, 0.368), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.018, 0.000, 0.014, (x, y), 18, 0.002, mats["rubber"], col, root)

    span_x = (lx - ls * 0.5) * 2.0
    span_y = (ly - ls * 0.5) * 2.0
    create_beveled_box(f"{prefix}_StretchL", (0.020, span_y, 0.020), (-lx, 0.0, 0.140), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_StretchR", (0.020, span_y, 0.020), ( lx, 0.0, 0.140), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CrossB", (span_x, 0.020, 0.020), (0.0, ly, 0.140), 0.002, 1, mats["steel"], col, root)

    # Open steel book box underneath (Z = 0.585..0.722)
    create_beveled_box(f"{prefix}_BoxBot", (span_x, 0.380, 0.012), (0.0, 0.015, 0.591), 0.0015, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_BoxL", (0.012, 0.380, 0.130), (-lx + ls * 0.5 + 0.006, 0.015, 0.657), 0.001, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_BoxR", (0.012, 0.380, 0.130), ( lx - ls * 0.5 - 0.006, 0.015, 0.657), 0.001, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_BoxBack", (span_x, 0.012, 0.130), (0.0, 0.199, 0.657), 0.001, 1, mats["steel"], col, root)
    return root


# ---------------------------------------------------------------------------
# 8. Round Collaborative Group Table (Ø 1.20 x 0.74 m)
# ---------------------------------------------------------------------------
def build_round_group_table(mats, col, prefix="RGT"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Circular beveled honey-oak tabletop
    top = create_cylinder(f"{prefix}_Top", 0.600, 0.708, 0.740, (0, 0), 48, 0.004, mats["wood"], col, root)
    apply_box_uv(top, scale_u=0.80, scale_v=0.80, wood_axis="X")

    # Under-top cross spider frame
    create_beveled_box(f"{prefix}_SpiderX", (0.760, 0.036, 0.032), (0.0, 0.0, 0.692), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_SpiderY", (0.036, 0.760, 0.032), (0.0, 0.0, 0.692), 0.002, 2, mats["steel"], col, root)

    # 4 splayed tubular steel legs + rubber feet
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        p_bot = (0.44 * ca, 0.44 * sa, 0.014)
        p_top = (0.34 * ca, 0.34 * sa, 0.696)
        _strut_between(f"{prefix}_Leg_{i}", p_bot, p_top, 0.019, mats["steel"], col, root, segs=20)
        create_cylinder(f"{prefix}_Foot_{i}", 0.022, 0.000, 0.014, (0.44 * ca, 0.44 * sa), 20, 0.002, mats["rubber"], col, root)

    # Inner ring stretcher at Z = 0.24
    r_ring = 0.406
    segs = 36
    pts = []
    for i in range(segs):
        a0 = 2.0 * math.pi * (i / segs)
        a1 = 2.0 * math.pi * ((i + 1) / segs)
        _strut_between(f"{prefix}_Ring_{i}", (r_ring * math.cos(a0), r_ring * math.sin(a0), 0.24),
                       (r_ring * math.cos(a1), r_ring * math.sin(a1), 0.24), 0.011, mats["steel"], col, root, segs=10)
    return root


# ---------------------------------------------------------------------------
# 9. Modular 60° Trapezoid Table (1.30 x 0.563 x 0.74 m)
# ---------------------------------------------------------------------------
def build_trapezoid_table(mats, col, prefix="TRP"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    _create_trapezoid_prism(f"{prefix}_Top", 1.300, 0.650, 0.562, 0.030, (0.0, 0.0, 0.725), 0.004, mats["wood"], col, root)
    _create_trapezoid_prism(f"{prefix}_Frame", 1.120, 0.540, 0.450, 0.032, (0.0, 0.0, 0.694), 0.002, mats["steel"], col, root)

    leg_coords = [("FL", -0.250, -0.195), ("FR", 0.250, -0.195), ("BL", -0.515, 0.195), ("BR", 0.515, 0.195)]
    for tag, x, y in leg_coords:
        create_beveled_box(f"{prefix}_Leg_{tag}", (0.034, 0.034, 0.680), (x, y, 0.354), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.020, 0.000, 0.014, (x, y), 20, 0.002, mats["rubber"], col, root)
    return root


# ---------------------------------------------------------------------------
# 10. Computer / IT Lab Desk (1.40 x 0.70 x 0.75 m)
# ---------------------------------------------------------------------------
def build_computer_lab_desk(mats, col, prefix="CLD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    create_rounded_slab(f"{prefix}_Top", (1.400, 0.700, 0.032), (0.0, 0.0, 0.734), 0.018, 0.003, mats["wood"], col, root, corner_segs=8, bevel_segs=2)

    # Twin rear circular cable grommets
    for tag, gx in [("L", -0.44), ("R", 0.34)]:
        create_cylinder(f"{prefix}_Grom_{tag}", 0.030, 0.747, 0.752, (gx, 0.245), 22, 0.001, mats["rubber"], col, root)

    # Legs + side frames
    lx, ly, ls = 0.620, 0.270, 0.038
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.704), (x, y, 0.366), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.021, 0.000, 0.014, (x, y), 20, 0.002, mats["rubber"], col, root)
    create_beveled_box(f"{prefix}_StretchL", (0.024, 0.502, 0.024), (-lx, 0.0, 0.145), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_StretchR", (0.024, 0.502, 0.024), ( lx, 0.0, 0.145), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CrossB", (1.202, 0.024, 0.024), (0.0, ly, 0.145), 0.002, 2, mats["steel"], col, root)

    # Upper apron + rear cable management tray
    create_beveled_box(f"{prefix}_ApronB", (1.202, 0.024, 0.042), (0.0, ly, 0.697), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CableTray", (0.980, 0.120, 0.060), (-0.08, 0.235, 0.638), 0.002, 1, mats["steel"], col, root)

    # Slide-out oak keyboard tray (slightly pulled forward toward -Y)
    create_beveled_box(f"{prefix}_KbTray", (0.640, 0.280, 0.016), (-0.12, -0.260, 0.645), 0.002, 2, mats["wood"], col, root)
    for stag, sx in [("L", -0.43), ("R", 0.19)]:
        create_beveled_box(f"{prefix}_KbSlide_{stag}", (0.014, 0.340, 0.030), (sx, -0.140, 0.678), 0.001, 1, mats["steel"], col, root)

    # Right-side steel CPU tower cradle
    cx = 0.455
    create_beveled_box(f"{prefix}_CpuBot", (0.240, 0.460, 0.016), (cx, 0.0, 0.148), 0.002, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CpuSideL", (0.014, 0.440, 0.420), (cx - 0.113, 0.0, 0.360), 0.0015, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CpuSideR", (0.014, 0.440, 0.420), (cx + 0.113, 0.0, 0.360), 0.0015, 1, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CpuTop", (0.240, 0.440, 0.016), (cx, 0.0, 0.568), 0.002, 1, mats["steel"], col, root)
    return root


# ---------------------------------------------------------------------------
# 11. Science Lab Bench with Sink & Faucet (1.60 x 0.80 x 0.88 m)
# ---------------------------------------------------------------------------
def build_science_lab_table(mats, col, prefix="SLT"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Chemical-resistant matte black epoxy top (Z = 0.842..0.880)
    create_rounded_slab(f"{prefix}_Top", (1.600, 0.800, 0.038), (0.0, 0.0, 0.861), 0.012, 0.003, mats["epoxy_black"], col, root, corner_segs=6, bevel_segs=2)
    # Rear reagent backsplash curb
    create_beveled_box(f"{prefix}_Curb", (1.580, 0.032, 0.052), (0.0, 0.376, 0.906), 0.003, 2, mats["epoxy_black"], col, root)

    # Heavy 48 mm charcoal steel H-frame legs + footrest stretcher
    lx, ly, ls = 0.700, 0.305, 0.048
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.826), (x, y, 0.429), 0.005, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.028, 0.000, 0.016, (x, y), 22, 0.002, mats["rubber"], col, root)

    span_x = (lx - ls * 0.5) * 2.0
    span_y = (ly - ls * 0.5) * 2.0
    create_beveled_box(f"{prefix}_ApronF", (span_x, 0.036, 0.068), (0.0, -ly, 0.808), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_ApronB", (span_x, 0.036, 0.068), (0.0,  ly, 0.808), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_HStretchL", (0.034, span_y, 0.034), (-lx, 0.0, 0.210), 0.003, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_HStretchR", (0.034, span_y, 0.034), ( lx, 0.0, 0.210), 0.003, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_HStretchC", (span_x, 0.034, 0.034), (0.0, 0.0, 0.210), 0.003, 2, mats["steel"], col, root)

    # Stainless cup sink rim & dark interior well
    sx, sy = 0.52, 0.22
    create_cylinder(f"{prefix}_SinkRim", 0.088, 0.878, 0.884, (sx, sy), 28, 0.001, mats["aluminum"], col, root)
    create_cylinder(f"{prefix}_SinkWell", 0.074, 0.881, 0.885, (sx, sy), 28, 0.0, mats["rubber"], col, root)

    # Curved chrome gooseneck lab faucet + valve handle
    create_cylinder(f"{prefix}_FaucetBase", 0.018, 0.880, 0.915, (sx, sy + 0.11), 18, 0.002, mats["chrome"], col, root)
    create_curve_tube(
        f"{prefix}_Gooseneck",
        [
            ((sx, sy + 0.11, 0.912), (sx, sy + 0.11, 0.895), (sx, sy + 0.11, 1.030)),
            ((sx, sy + 0.08, 1.130), (sx, sy + 0.11, 1.130), (sx, sy + 0.01, 1.130)),
            ((sx, sy, 1.065), (sx, sy, 1.105), (sx, sy, 1.045)),
        ],
        0.0085, mats["chrome"], col, root,
    )
    create_cylinder(f"{prefix}_Valve", 0.005, -0.022, 0.022, (0, 0), 12, 0.001, mats["marker_red"], col, root,
                    rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(sx + 0.032, sy + 0.11, 0.915))
    return root


# ---------------------------------------------------------------------------
# 12. Drafting / Art Studio Table (1.18 x 0.70 x 0.82 m)
# ---------------------------------------------------------------------------
def build_drafting_art_table(mats, col, prefix="DAT"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Charcoal steel A-frame legs on horizontal floor runners + rubber glides
    for tag, sx in [("L", -0.44), ("R", 0.44)]:
        create_beveled_box(f"{prefix}_Runner_{tag}", (0.036, 0.620, 0.034), (sx, 0.0, 0.031), 0.004, 2, mats["steel"], col, root)
        for fy, ftag in [(-0.26, "F"), (0.26, "B")]:
            create_cylinder(f"{prefix}_Foot_{tag}_{ftag}", 0.020, 0.000, 0.014, (sx, fy), 20, 0.002, mats["rubber"], col, root)
        _strut_between(f"{prefix}_AF_{tag}", (sx, -0.25, 0.046), (sx, -0.05, 0.680), 0.016, mats["steel"], col, root, segs=16)
        _strut_between(f"{prefix}_AB_{tag}", (sx,  0.25, 0.046), (sx,  0.05, 0.720), 0.016, mats["steel"], col, root, segs=16)
        create_beveled_box(f"{prefix}_Cradle_{tag}", (0.032, 0.460, 0.026), (sx, 0.0, 0.700), 0.003, 2, mats["steel"], col, root)

    # Footrest bar & rear cross brace
    create_cylinder(f"{prefix}_Footrest", 0.014, -0.44, 0.44, (0, 0), 16, 0.0, mats["steel"], col, root,
                    rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.0, -0.18, 0.185))
    create_beveled_box(f"{prefix}_Brace", (0.86, 0.024, 0.032), (0.0, 0.0, 0.540), 0.002, 2, mats["steel"], col, root)

    # Tilted honey-oak drawing board (+16° around +X sloping down toward artist at -Y)
    tilt = math.radians(16.0)
    bx, bz = -0.07, 0.785
    create_rounded_slab(
        f"{prefix}_Board", (1.040, 0.680, 0.024), (bx, 0.0, bz),
        0.014, 0.003, mats["wood"], col, root, corner_segs=6, bevel_segs=2, rot_xyz=(tilt, 0.0, 0.0),
    )
    # Brushed aluminum pencil / T-square ledge along lower (-Y) edge
    ly_loc, lz_loc = -0.330, 0.020
    ly = ly_loc * math.cos(tilt) - lz_loc * math.sin(tilt)
    lz = bz + ly_loc * math.sin(tilt) + lz_loc * math.cos(tilt)
    create_beveled_box(
        f"{prefix}_PencilLedge", (1.020, 0.020, 0.024), (bx, ly, lz),
        0.002, 2, mats["aluminum"], col, root, rot_xyz=(tilt, 0.0, 0.0),
    )

    # Flat side supply tray on right (+X) holding a small chrome pen cup
    create_beveled_box(f"{prefix}_Tray", (0.180, 0.360, 0.018), (0.500, 0.020, 0.685), 0.003, 2, mats["steel"], col, root)
    _strut_between(f"{prefix}_TrayArm", (0.440, 0.020, 0.685), (0.500, 0.020, 0.685), 0.010, mats["steel"], col, root)
    create_cylinder(f"{prefix}_PenCup", 0.032, 0.694, 0.780, (0.505, -0.045), 24, 0.002, mats["chrome"], col, root)
    create_cylinder(f"{prefix}_CupIn", 0.027, 0.775, 0.781, (0.505, -0.045), 24, 0.0, mats["rubber"], col, root)
    return root


TABLE_BUILDERS = {
    "cambodia_double_desk": build_cambodia_double_desk,
    "cambodia_steel_double_desk": build_cambodia_steel_double_desk,
    "cambodia_lecture_bench": build_cambodia_lecture_bench,
    "cambodia_teacher_desk": build_cambodia_teacher_desk,
    "cambodia_tablet_arm_chair": build_cambodia_tablet_arm_chair,
    "cambodia_folding_table": build_cambodia_folding_table,
    "single_student_desk": build_single_student_desk,
    "round_group_table": build_round_group_table,
    "trapezoid_table": build_trapezoid_table,
    "computer_lab_desk": build_computer_lab_desk,
    "science_lab_table": build_science_lab_table,
    "drafting_art_table": build_drafting_art_table,
}
