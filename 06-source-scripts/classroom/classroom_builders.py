"""
Shared Blender 5.1 builders, procedural PBR materials, and asset specs
for the 12-object modular 3D Classroom Sandbox Asset Pack.

Coordinate conventions (Meters, Z-up in Blender -> Y-up in GLB):
  - Primary front direction: -Y in Blender (+Z in glTF/GLB).
  - Floor assets: centered at (X=0, Y=0), lowest contact point flush at Z=0.000.
  - Wall assets:  centered at X=0, back mounting plane flush at Y=0.000
                  (extending forward into -Y), bottom edge resting at Z=0.000.
"""

import math
import os
import numpy as np

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


# ---------------------------------------------------------------------------
# Asset Catalog Metadata
# ---------------------------------------------------------------------------
ASSET_SPECS = [
    {
        "id": "student_table",
        "name": "Student Table",
        "category": "seating",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "student_chair",
        "name": "Student Chair",
        "category": "seating",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "teacher_desk",
        "name": "Teacher Desk",
        "category": "teaching",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "teacher_chair",
        "name": "Teacher Swivel Chair",
        "category": "teaching",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "whiteboard",
        "name": "Whiteboard",
        "category": "boards",
        "placement": "wall",
        "defaultMountHeightM": 0.95,
    },
    {
        "id": "chalkboard",
        "name": "Chalkboard",
        "category": "boards",
        "placement": "wall",
        "defaultMountHeightM": 0.95,
    },
    {
        "id": "bulletin_board",
        "name": "Cork Bulletin Board",
        "category": "boards",
        "placement": "wall",
        "defaultMountHeightM": 1.05,
    },
    {
        "id": "wall_clock",
        "name": "Wall Clock",
        "category": "decor",
        "placement": "wall",
        "defaultMountHeightM": 2.35,
    },
    {
        "id": "bookshelf",
        "name": "Classroom Bookshelf",
        "category": "storage",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "storage_cabinet",
        "name": "Tall Storage Cabinet",
        "category": "storage",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "podium",
        "name": "Speaker Podium",
        "category": "teaching",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "trash_bin",
        "name": "Trash Bin",
        "category": "decor",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
    },
]


# ---------------------------------------------------------------------------
# Collection & Mesh Helpers
# ---------------------------------------------------------------------------
def get_or_create_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target = parent if parent is not None else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def apply_box_uv(obj, scale_u=0.85, scale_v=1.10, wood_axis="X", front_vertical=False):
    """Assign clean cubic/box UV projection in object local meters."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()

    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = (co.x, co.y) if wood_axis == "X" else (co.y, co.x)
            elif ay >= ax:
                u, v = (co.z, co.x) if front_vertical else (co.x, co.z)
            else:
                u, v = (co.z, co.y) if front_vertical else (co.y, co.z)
            loop[uv_layer].uv = (u * scale_u + 0.5, v * scale_v + 0.5)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def set_sharp_edges_and_smooth(obj, angle_deg=32.0, add_edge_split=True):
    """Smooth curved surfaces cleanly while keeping planar faces razor-flat."""
    mesh = obj.data
    angle_rad = math.radians(angle_deg)
    for p in mesh.polygons:
        p.use_smooth = True

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces
            if f0.normal.length > 1e-6 and f1.normal.length > 1e-6:
                e.smooth = (f0.normal.angle(f1.normal) < angle_rad)
        else:
            e.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    if add_edge_split:
        mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
        mod.use_edge_angle = True
        mod.split_angle = angle_rad
        mod.use_edge_sharp = True


def assign_single_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0


def create_beveled_box(name, size_xyz, center_xyz, bevel_w, segments, mat, col, parent,
                       only_vertical=False, rot_xyz=(0.0, 0.0, 0.0), wood_axis="X",
                       uv_scale=(0.85, 1.10), angle_deg=34.0, front_vertical=False):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler(rot_xyz, 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0)),
    )
    if bevel_w > 0.0:
        if only_vertical:
            edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
        else:
            edges = list(bm.edges)
        bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_w, segments=segments,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=uv_scale[0], scale_v=uv_scale[1], wood_axis=wood_axis, front_vertical=front_vertical)
    set_sharp_edges_and_smooth(obj, angle_deg=angle_deg, add_edge_split=True)
    return obj


def create_rounded_slab(name, size_xyz, center_xyz, corner_r, edge_bevel, mat, col, parent,
                        corner_segs=8, bevel_segs=3, rot_xyz=(0.0, 0.0, 0.0),
                        uv_scale=(0.80, 1.40), wood_axis="X"):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.rotation_euler = Euler(rot_xyz, 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0)),
    )
    if corner_r > 0.0:
        v_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
        bmesh.ops.bevel(
            bm, geom=v_edges, offset=corner_r, segments=corner_segs,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    if edge_bevel > 0.0:
        tb_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        bmesh.ops.bevel(
            bm, geom=tb_edges, offset=edge_bevel, segments=bevel_segs,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=uv_scale[0], scale_v=uv_scale[1], wood_axis=wood_axis)
    set_sharp_edges_and_smooth(obj, angle_deg=26.0, add_edge_split=True)
    return obj


def create_cylinder(name, radius, z0, z1, xy, segments, bevel_w, mat, col, parent,
                    radius_top=None, rot_xyz=None, loc_override=None):
    height = z1 - z0
    r2 = radius if radius_top is None else radius_top
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    if loc_override is not None:
        obj.location = Vector(loc_override)
    else:
        obj.location = Vector((xy[0], xy[1], 0.5 * (z0 + z1)))
    if rot_xyz is not None:
        obj.rotation_euler = Euler(rot_xyz, 'XYZ')
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments,
        radius1=radius, radius2=r2, depth=height,
    )
    if bevel_w > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        bmesh.ops.bevel(
            bm, geom=cap_edges, offset=bevel_w, segments=2,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    set_sharp_edges_and_smooth(obj, angle_deg=40.0, add_edge_split=True)
    return obj


def create_curve_tube(name, pts_bezier, bevel_depth, mat, col, parent, bevel_res=8, res_u=16):
    curve_data = bpy.data.curves.new(f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = bevel_depth
    curve_data.bevel_resolution = bevel_res
    curve_data.resolution_u = res_u
    curve_data.fill_mode = 'FULL'

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(pts_bezier) - 1)
    for i, (co, hl, hr) in enumerate(pts_bezier):
        bp = spline.bezier_points[i]
        bp.co = Vector(co)
        bp.handle_left_type = 'FREE'
        bp.handle_right_type = 'FREE'
        bp.handle_left = Vector(hl)
        bp.handle_right = Vector(hr)

    obj_c = bpy.data.objects.new(name, curve_data)
    link_to_collection(obj_c, col)
    bpy.ops.object.select_all(action='DESELECT')
    obj_c.select_set(True)
    bpy.context.view_layer.objects.active = obj_c
    bpy.ops.object.convert(target='MESH')
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.parent = parent
    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def create_sphere(name, radius, loc, mat, col, parent, u_seg=14, v_seg=10, scale_xyz=(1, 1, 1)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(loc)
    obj.parent = parent
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=radius)
    for v in bm.verts:
        v.co.x *= scale_xyz[0]
        v.co.y *= scale_xyz[1]
        v.co.z *= scale_xyz[2]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def create_curved_panel(name, width, height, thickness, curve_depth, center_xyz, tilt_x_rad,
                        mat, col, parent, segs_u=18):
    """Create a gently curved rectangular panel (concave toward -Y)."""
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

    # Vertical corner strips (front/back x bottom/top)
    front_bot, front_top, back_bot, back_top = [], [], [], []
    for i in range(segs_u + 1):
        t = i / segs_u
        x = -hw + width * t
        u = 2.0 * t - 1.0  # -1..+1
        # Concave toward -Y: center bows backward (+Y) relative to outer wings
        y_off = curve_depth * (u * u - 1.0) * -1.0  # 0 at edges, +curve_depth at center
        front_bot.append(bm.verts.new((x, y_off - ht, -hh)))
        front_top.append(bm.verts.new((x, y_off - ht,  hh)))
        back_bot.append(bm.verts.new((x,  y_off + ht, -hh)))
        back_top.append(bm.verts.new((x,  y_off + ht,  hh)))

    for i in range(segs_u):
        bm.faces.new((front_bot[i], front_bot[i + 1], front_top[i + 1], front_top[i]))
        bm.faces.new((back_bot[i + 1], back_bot[i], back_top[i], back_top[i + 1]))
        bm.faces.new((front_top[i], front_top[i + 1], back_top[i + 1], back_top[i]))
        bm.faces.new((back_bot[i], back_bot[i + 1], front_bot[i + 1], front_bot[i]))

    bm.faces.new((back_bot[0], front_bot[0], front_top[0], back_top[0]))
    bm.faces.new((front_bot[-1], back_bot[-1], back_top[-1], front_top[-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    apply_box_uv(obj, scale_u=0.95, scale_v=1.20, wood_axis="X")
    set_sharp_edges_and_smooth(obj, angle_deg=35.0, add_edge_split=True)
    return obj


def create_handle_bar(name, axis, length, radius, center_xyz, mount_dir_y, offset_y, mat, col, parent):
    """Minimal horizontal or vertical chrome bar pull handle with two standoffs."""
    # mount_dir_y: -1 means bar projects toward -Y from face at center_xyz[1]
    bar_y = center_xyz[1] + mount_dir_y * offset_y
    stand_z_pairs = []
    if axis == "X":
        bar = create_cylinder(
            f"{name}_Bar", radius, -length * 0.5, length * 0.5, (0, 0), 14, 0.0005, mat, col, parent,
            rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(center_xyz[0], bar_y, center_xyz[2]),
        )
        for sx in (-length * 0.36, length * 0.36):
            create_cylinder(
                f"{name}_Post_{'L' if sx < 0 else 'R'}",
                radius * 0.85, 0.0, offset_y, (0, 0), 12, 0.0, mat, col, parent,
                rot_xyz=(math.pi * 0.5, 0.0, 0.0),
                loc_override=(center_xyz[0] + sx, center_xyz[1] + mount_dir_y * offset_y * 0.5, center_xyz[2]),
            )
    else:
        bar = create_cylinder(
            f"{name}_Bar", radius, -length * 0.5, length * 0.5, (0, 0), 14, 0.0005, mat, col, parent,
            loc_override=(center_xyz[0], bar_y, center_xyz[2]),
        )
        for sz in (-length * 0.36, length * 0.36):
            create_cylinder(
                f"{name}_Post_{'B' if sz < 0 else 'T'}",
                radius * 0.85, 0.0, offset_y, (0, 0), 12, 0.0, mat, col, parent,
                rot_xyz=(math.pi * 0.5, 0.0, 0.0),
                loc_override=(center_xyz[0], center_xyz[1] + mount_dir_y * offset_y * 0.5, center_xyz[2] + sz),
            )
    return bar


# ---------------------------------------------------------------------------
# Procedural Textures & Shared Material Library
# ---------------------------------------------------------------------------
def _save_png_raw_and_reload(name, path, rgb_arr, colorspace='sRGB'):
    h, w, _ = rgb_arr.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    img.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb_arr, 0.0, 1.0)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    img_loaded = bpy.data.images.load(path)
    img_loaded.name = name
    img_loaded.colorspace_settings.name = colorspace
    return img_loaded


def generate_textures(tex_dir):
    os.makedirs(tex_dir, exist_ok=True)
    rng = np.random.default_rng(42)

    # 1. Honey-oak albedo & roughness (1024x1024)
    size = 1024
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    n_planks = 5
    plank_id = np.floor(V * n_planks).astype(np.int32)
    plank_v = (V * n_planks) % 1.0
    plank_tone = np.array([1.00, 0.91, 1.05, 0.87, 0.96], dtype=np.float32)[plank_id]
    plank_shift = np.array([0.00, 0.37, 0.71, 0.19, 0.53], dtype=np.float32)[plank_id]
    plank_freq = np.array([0.90, 1.15, 0.78, 1.08, 0.95], dtype=np.float32)[plank_id]
    Us = (U + plank_shift) % 1.0

    warp = (
        0.130 * np.sin(2.0 * np.pi * Us * 1.0 + plank_id * 1.7)
        + 0.065 * np.sin(2.0 * np.pi * Us * 2.0 + plank_id * 3.1 + 0.8)
        + 0.032 * np.sin(2.0 * np.pi * Us * 3.0 + plank_v * 1.8 * np.pi)
        + 0.015 * np.sin(2.0 * np.pi * Us * 6.0 + plank_id * 0.9)
    )
    rings_coord = (plank_v + warp) * 3.8 * plank_freq
    ring_a = 0.5 + 0.5 * np.sin(2.0 * np.pi * rings_coord)
    ring_b = 0.5 + 0.5 * np.sin(2.0 * np.pi * (rings_coord * 1.9 + 0.42))
    rings = np.clip(0.72 * (ring_a ** 1.6) + 0.28 * (ring_b ** 1.2), 0.0, 1.0)

    raw = rng.standard_normal((size // 2, size)).astype(np.float32)
    fiber = sum(np.roll(raw, k, axis=1) for k in range(-3, 4)) / 7.0
    fiber_full = np.repeat(fiber, 2, axis=0)
    fiber_full = (fiber_full - fiber_full.min()) / (fiber_full.max() - fiber_full.min() + 1e-6)

    pore_raw = rng.random((size, size), dtype=np.float32)
    pore_streak = (pore_raw + np.roll(pore_raw, 1, axis=1) + np.roll(pore_raw, 2, axis=1)) / 3.0
    pores = np.where(pore_streak < 0.20, 0.07, 0.0).astype(np.float32)

    seam_dist = np.minimum(plank_v, 1.0 - plank_v)
    seam_mask = np.clip(seam_dist / 0.010, 0.0, 1.0)
    seam_dark = 0.88 + 0.12 * seam_mask

    light_oak = np.array([0.785, 0.595, 0.375], dtype=np.float32)
    mid_oak = np.array([0.665, 0.470, 0.275], dtype=np.float32)
    dark_oak = np.array([0.465, 0.305, 0.165], dtype=np.float32)

    t = np.clip(0.58 * rings + 0.32 * fiber_full + 0.10 * (1.0 - seam_mask), 0.0, 1.0)
    albedo = np.where(
        t[..., None] < 0.5,
        dark_oak + (mid_oak - dark_oak) * (t[..., None] * 2.0),
        mid_oak + (light_oak - mid_oak) * ((t[..., None] - 0.5) * 2.0),
    )
    albedo = np.clip(albedo * plank_tone[..., None] * seam_dark[..., None] * (1.0 - pores[..., None]), 0.0, 1.0)

    rough = 0.38 + 0.12 * (1.0 - rings) + 0.05 * (1.0 - fiber_full) + 0.08 * pores
    rough = np.where(seam_mask < 0.5, rough + 0.08, rough)
    rough = np.clip(rough, 0.34, 0.64).astype(np.float32)
    rough_rgb = np.repeat(rough[..., None], 3, axis=2)

    oak_a = _save_png_raw_and_reload("oak_albedo", os.path.join(tex_dir, "oak_albedo.png"), albedo, 'sRGB')
    oak_r = _save_png_raw_and_reload("oak_roughness", os.path.join(tex_dir, "oak_roughness.png"), rough_rgb, 'Non-Color')

    # 2. Cork board speckled texture (512x512)
    csize = 512
    base_cork = np.array([0.66, 0.49, 0.31], dtype=np.float32)
    speck_fine = rng.normal(0.0, 0.06, (csize, csize)).astype(np.float32)
    # Coarser granule blocks (4x4 repeated + jittered)
    coarse_low = rng.normal(0.0, 0.08, (csize // 4, csize // 4)).astype(np.float32)
    coarse = np.repeat(np.repeat(coarse_low, 4, axis=0), 4, axis=1)
    # Dark cork pores
    dark_spots = (rng.random((csize // 2, csize // 2)) < 0.09).astype(np.float32)
    dark_spots = np.repeat(np.repeat(dark_spots, 2, axis=0), 2, axis=1)
    # Warm tan flecks
    light_spots = (rng.random((csize // 4, csize // 4)) < 0.14).astype(np.float32)
    light_spots = np.repeat(np.repeat(light_spots, 4, axis=0), 4, axis=1)

    cork_rgb = base_cork[None, None, :] + (speck_fine + coarse)[..., None] * np.array([1.0, 0.85, 0.65], dtype=np.float32)
    cork_rgb = cork_rgb - dark_spots[..., None] * np.array([0.20, 0.16, 0.11], dtype=np.float32)
    cork_rgb = cork_rgb + light_spots[..., None] * np.array([0.11, 0.09, 0.05], dtype=np.float32)
    cork_a = _save_png_raw_and_reload("cork_albedo", os.path.join(tex_dir, "cork_albedo.png"), cork_rgb, 'sRGB')

    return {"oak_albedo": oak_a, "oak_roughness": oak_r, "cork_albedo": cork_a}


def _simple_mat(name, color, metallic=0.0, roughness=0.5, coat=0.0, coat_rough=0.2, spec=0.5):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    return mat


def build_materials(tex):
    mats = {}

    # Textured Wood_Oak
    mat_wood = bpy.data.materials.new("Wood_Oak")
    nt = mat_wood.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    bsdf.inputs["Coat Weight"].default_value = 0.08
    bsdf.inputs["Coat Roughness"].default_value = 0.28

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = tex["oak_albedo"]
    ta.extension = 'REPEAT'
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = tex["oak_roughness"]
    tr.extension = 'REPEAT'
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.002

    nt.links.new(tc.outputs["UV"], ta.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], tr.inputs["Vector"])
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tr.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["wood"] = mat_wood

    # Textured Cork_Board
    mat_cork = bpy.data.materials.new("Cork_Board")
    ntc = mat_cork.node_tree
    ntc.nodes.clear()
    outc = ntc.nodes.new("ShaderNodeOutputMaterial")
    bsdfc = ntc.nodes.new("ShaderNodeBsdfPrincipled")
    bsdfc.inputs["Roughness"].default_value = 0.88
    bsdfc.inputs["Specular IOR Level"].default_value = 0.22
    tcc = ntc.nodes.new("ShaderNodeTexCoord")
    tca = ntc.nodes.new("ShaderNodeTexImage")
    tca.image = tex["cork_albedo"]
    tca.extension = 'REPEAT'
    bumpc = ntc.nodes.new("ShaderNodeBump")
    bumpc.inputs["Strength"].default_value = 0.14
    bumpc.inputs["Distance"].default_value = 0.002
    ntc.links.new(tcc.outputs["UV"], tca.inputs["Vector"])
    ntc.links.new(tca.outputs["Color"], bsdfc.inputs["Base Color"])
    ntc.links.new(tca.outputs["Color"], bumpc.inputs["Height"])
    ntc.links.new(bumpc.outputs["Normal"], bsdfc.inputs["Normal"])
    ntc.links.new(bsdfc.outputs["BSDF"], outc.inputs["Surface"])
    mats["cork"] = mat_cork

    # Core shared materials
    mats["steel"] = _simple_mat("Steel_Charcoal", (0.09, 0.095, 0.105), metallic=0.70, roughness=0.44)
    mats["chrome"] = _simple_mat("Chrome_Hardware", (0.78, 0.80, 0.82), metallic=0.94, roughness=0.22)
    mats["aluminum"] = _simple_mat("Aluminum_Brushed", (0.58, 0.61, 0.65), metallic=0.88, roughness=0.30)
    mats["rubber"] = _simple_mat("Rubber_Pad", (0.03, 0.03, 0.035), metallic=0.0, roughness=0.82, spec=0.25)
    mat_fab = _simple_mat("Fabric_Charcoal", (0.075, 0.088, 0.110), metallic=0.0, roughness=0.92, spec=0.14)
    bsdf_fab = mat_fab.node_tree.nodes.get("Principled BSDF")
    if "Sheen Weight" in bsdf_fab.inputs:
        bsdf_fab.inputs["Sheen Weight"].default_value = 0.35
        bsdf_fab.inputs["Sheen Roughness"].default_value = 0.65
    mats["fabric"] = mat_fab
    mats["whiteboard"] = _simple_mat("Whiteboard_Gloss", (0.93, 0.94, 0.95), metallic=0.0, roughness=0.10, coat=0.40, coat_rough=0.06)
    mats["chalkboard"] = _simple_mat("Chalkboard_Green", (0.055, 0.145, 0.095), metallic=0.0, roughness=0.85, spec=0.20)

    # Accent prop materials
    mats["marker_red"] = _simple_mat("Marker_Red", (0.78, 0.10, 0.10), roughness=0.28)
    mats["marker_blue"] = _simple_mat("Marker_Blue", (0.10, 0.30, 0.76), roughness=0.28)
    mats["marker_black"] = _simple_mat("Marker_Black", (0.04, 0.04, 0.045), roughness=0.30)
    mats["marker_white"] = _simple_mat("Marker_White", (0.90, 0.90, 0.92), roughness=0.30)
    mats["chalk_white"] = _simple_mat("Chalk_White", (0.92, 0.92, 0.89), roughness=0.92, spec=0.15)
    mats["chalk_yellow"] = _simple_mat("Chalk_Yellow", (0.92, 0.82, 0.30), roughness=0.92, spec=0.15)
    mats["felt_dark"] = _simple_mat("Eraser_Felt", (0.14, 0.14, 0.15), roughness=0.95, spec=0.10)
    mats["note_white"] = _simple_mat("Note_White", (0.94, 0.93, 0.90), roughness=0.78, spec=0.15)
    mats["note_yellow"] = _simple_mat("Note_Yellow", (0.95, 0.86, 0.44), roughness=0.78, spec=0.15)
    mats["note_blue"] = _simple_mat("Note_Blue", (0.62, 0.80, 0.94), roughness=0.78, spec=0.15)
    mats["note_coral"] = _simple_mat("Note_Coral", (0.94, 0.60, 0.52), roughness=0.78, spec=0.15)
    mats["clock_dial"] = _simple_mat("Clock_Dial", (0.96, 0.96, 0.95), roughness=0.28)
    mats["clock_red"] = _simple_mat("Clock_Red", (0.82, 0.12, 0.10), roughness=0.25)

    return mats


# ---------------------------------------------------------------------------
# 1. Student Table (1.20 x 0.65 x 0.75 m, floor)
# ---------------------------------------------------------------------------
def _create_capsule_cutter(name, length, width, depth, center_xyz, segs=24):
    r = width * 0.5
    half_straight = max(0.0, (length - width) * 0.5)
    z_bot = center_xyz[2] - depth
    z_top = center_xyz[2] + 0.020
    pts_2d = []
    for i in range(segs + 1):
        ang = -math.pi * 0.5 + math.pi * (i / segs)
        pts_2d.append((half_straight + r * math.cos(ang), r * math.sin(ang)))
    for i in range(segs + 1):
        ang = math.pi * 0.5 + math.pi * (i / segs)
        pts_2d.append((-half_straight + r * math.cos(ang), r * math.sin(ang)))

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector((center_xyz[0], center_xyz[1], 0.0))

    bm = bmesh.new()
    rings_spec = [(z_bot, 0.72), (z_bot + 0.0013, 0.94), (center_xyz[2], 1.00), (z_top, 1.00)]
    ring_verts = []
    for z, scale_r in rings_spec:
        rv = []
        for px, py in pts_2d:
            sx, sy = px, py * scale_r
            if abs(px) > half_straight:
                dx = px - math.copysign(half_straight, px)
                sx = math.copysign(half_straight, px) + dx * scale_r
            rv.append(bm.verts.new((sx, sy, z)))
        ring_verts.append(rv)

    n = len(pts_2d)
    for ri in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[ri], ring_verts[ri + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return obj


def build_student_table(mats, col, prefix="ST"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    table_w, table_d, table_h = 1.200, 0.650, 0.750
    top_t = 0.032
    leg_x, leg_y, leg_s = 0.520, 0.245, 0.038
    apron_h, apron_t = 0.040, 0.026
    apron_zc = table_h - top_t - apron_h * 0.5
    inner_x = leg_x - leg_s * 0.5
    inner_y = leg_y - leg_s * 0.5
    span_x = inner_x * 2.0
    span_y = inner_y * 2.0

    # Oak tabletop + exact boolean pen groove
    top = create_rounded_slab(
        f"{prefix}_Tabletop", (table_w, table_d, top_t), (0.0, 0.0, table_h - top_t * 0.5),
        0.022, 0.003, mats["wood"], col, root, corner_segs=10, bevel_segs=3,
    )
    cutter = _create_capsule_cutter(f"{prefix}_Cutter", 0.240, 0.020, 0.005, (0.320, 0.235, table_h))
    mod = top.modifiers.new("GrooveBool", 'BOOLEAN')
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
    # Remove any empty slot left by boolean and reassign Wood_Oak to all faces
    assign_single_mat(top, mats["wood"])
    apply_box_uv(top, scale_u=0.80, scale_v=1.40, wood_axis="X")
    top.modifiers.clear()
    set_sharp_edges_and_smooth(top, angle_deg=26.0, add_edge_split=True)

    # Four legs + end-caps + chrome stems + rubber feet
    for tag, lx, ly in [("FL", -leg_x, -leg_y), ("FR", leg_x, -leg_y), ("BL", -leg_x, leg_y), ("BR", leg_x, leg_y)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (leg_s, leg_s, 0.692), (lx, ly, 0.372), 0.005, 3, mats["steel"], col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_EndCap_{tag}", (leg_s, leg_s, 0.006), (lx, ly, 0.023), 0.002, 2, mats["rubber"], col, root)
        create_cylinder(f"{prefix}_Stem_{tag}", 0.009, 0.012, 0.024, (lx, ly), 18, 0.0005, mats["chrome"], col, root)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.022, 0.000, 0.014, (lx, ly), 24, 0.002, mats["rubber"], col, root)
        bx, by = math.copysign(0.485, lx), math.copysign(0.210, ly)
        create_beveled_box(f"{prefix}_Bracket_{tag}", (0.036, 0.036, 0.006), (bx, by, 0.715), 0.001, 2, mats["steel"], col, root)
        create_cylinder(f"{prefix}_Screw_{tag}", 0.0045, 0.710, 0.713, (bx, by), 12, 0.0, mats["chrome"], col, root, radius_top=0.0025)

    # Upper apron rails & lower stretchers
    create_beveled_box(f"{prefix}_Apron_F", (span_x, apron_t, apron_h), (0.0, -leg_y, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_B", (span_x, apron_t, apron_h), (0.0,  leg_y, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_L", (apron_t, span_y, apron_h), (-leg_x, 0.0, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_R", (apron_t, span_y, apron_h), ( leg_x, 0.0, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Stretch_L", (0.024, span_y, 0.024), (-leg_x, 0.0, 0.140), 0.003, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Stretch_R", (0.024, span_y, 0.024), ( leg_x, 0.0, 0.140), 0.003, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Crossbar_B", (span_x, 0.024, 0.024), (0.0, leg_y, 0.140), 0.003, 2, mats["steel"], col, root)

    # Under-desk book cubby
    shelf_w = span_x - 2 * 0.012
    create_beveled_box(f"{prefix}_Shelf_Bot", (shelf_w, 0.446, 0.014), (0.0, 0.008, 0.585), 0.002, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Shelf_L", (0.012, 0.440, 0.112), (-0.495, 0.005, 0.634), 0.0015, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Shelf_R", (0.012, 0.440, 0.112), ( 0.495, 0.005, 0.634), 0.0015, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Shelf_Back", (shelf_w, 0.012, 0.090), (0.0, 0.225, 0.637), 0.0015, 2, mats["steel"], col, root)

    # Right-side backpack hook
    ax = leg_x + apron_t * 0.5
    create_beveled_box(f"{prefix}_HookPlate", (0.006, 0.032, 0.036), (ax + 0.003, -0.040, apron_zc), 0.001, 2, mats["steel"], col, root)
    for i, dy in enumerate((-0.009, 0.009)):
        create_sphere(f"{prefix}_HookBolt_{i}", 0.0028, (ax + 0.0065, -0.040 + dy, apron_zc + 0.010), mats["chrome"], col, root, scale_xyz=(0.55, 1, 1))
    create_curve_tube(
        f"{prefix}_HookRod",
        [
            ((ax + 0.004, -0.040, 0.692), (ax + 0.001, -0.040, 0.692), (ax + 0.014, -0.040, 0.692)),
            ((ax + 0.016, -0.040, 0.674), (ax + 0.016, -0.040, 0.686), (ax + 0.016, -0.040, 0.654)),
            ((ax + 0.020, -0.040, 0.640), (ax + 0.016, -0.040, 0.647), (ax + 0.026, -0.040, 0.634)),
            ((0.572, -0.040, 0.635), (0.562, -0.040, 0.633), (0.578, -0.040, 0.638)),
            ((0.578, -0.040, 0.650), (0.579, -0.040, 0.644), (0.578, -0.040, 0.656)),
        ],
        0.004, mats["chrome"], col, root,
    )
    create_sphere(f"{prefix}_HookTip", 0.0065, (0.578, -0.040, 0.650), mats["chrome"], col, root)
    return root


# ---------------------------------------------------------------------------
# 2. Student Chair (0.46 x 0.50 x 0.80 m, floor, seat height 0.45 m)
# ---------------------------------------------------------------------------
def build_student_chair(mats, col, prefix="SC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    lx, ly_f, ly_b = 0.195, -0.185, 0.185
    ts = 0.022
    tilt = math.radians(8.2)

    for tag, sx in [("L", -lx), ("R", lx)]:
        # Front leg
        create_beveled_box(f"{prefix}_LegF_{tag}", (ts, ts, 0.422), (sx, ly_f, 0.225), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_GlideF_{tag}", 0.013, 0.000, 0.014, (sx, ly_f), 18, 0.002, mats["rubber"], col, root)
        # Rear leg (floor to seat frame)
        create_beveled_box(f"{prefix}_LegB_{tag}", (ts, ts, 0.422), (sx, ly_b, 0.225), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_GlideB_{tag}", 0.013, 0.000, 0.014, (sx, ly_b), 18, 0.002, mats["rubber"], col, root)
        # Angled backrest upright rising from (sx, 0.185, 0.430) to ~0.755
        up_h = 0.335
        up_cy = ly_b + 0.5 * up_h * math.sin(tilt)
        up_cz = 0.430 + 0.5 * up_h * math.cos(tilt)
        create_beveled_box(
            f"{prefix}_Upright_{tag}", (ts, ts, up_h), (sx, up_cy, up_cz),
            0.004, 2, mats["steel"], col, root, only_vertical=True, rot_xyz=(-tilt, 0.0, 0.0),
        )
        # Under-seat side rail
        create_beveled_box(f"{prefix}_SeatRail_{tag}", (0.020, 0.370, 0.022), (sx, 0.0, 0.425), 0.002, 2, mats["steel"], col, root)
        # Lower side stretcher
        create_beveled_box(f"{prefix}_Stretch_{tag}", (0.018, 0.350, 0.018), (sx, 0.0, 0.140), 0.002, 2, mats["steel"], col, root)

    # Front & rear under-seat cross rails + rear lower crossbar
    create_beveled_box(f"{prefix}_RailF", (lx * 2 - ts, 0.020, 0.022), (0.0, ly_f, 0.425), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_RailB", (lx * 2 - ts, 0.020, 0.022), (0.0, ly_b, 0.425), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_CrossB", (lx * 2 - ts, 0.018, 0.018), (0.0, ly_b, 0.140), 0.002, 2, mats["steel"], col, root)

    # Honey-oak seat pan (0.42 x 0.40 x 0.018, top at Z = 0.454)
    create_rounded_slab(
        f"{prefix}_Seat", (0.420, 0.400, 0.018), (0.0, -0.008, 0.445),
        0.028, 0.004, mats["wood"], col, root, corner_segs=8, bevel_segs=3,
    )

    # Curved ergonomic honey-oak backrest resting cleanly in front of uprights
    back_z = 0.690
    back_y = ly_b + (back_z - 0.430) * math.tan(tilt) - 0.018
    create_curved_panel(
        f"{prefix}_Backrest", 0.420, 0.195, 0.014, 0.018,
        (0.0, back_y, back_z), -tilt, mats["wood"], col, root, segs_u=18,
    )
    # 4 chrome rivet domes on back of uprights
    for tag_x, sx in [("L", -lx), ("R", lx)]:
        for tag_z, dz in [("B", -0.055), ("T", 0.055)]:
            rz = back_z + dz * math.cos(tilt)
            ry = ly_b + (rz - 0.430) * math.tan(tilt) + ts * 0.52
            create_sphere(f"{prefix}_Rivet_{tag_x}_{tag_z}", 0.005, (sx, ry, rz), mats["chrome"], col, root, scale_xyz=(1, 0.55, 1))
    return root


# ---------------------------------------------------------------------------
# 3. Teacher Desk (1.50 x 0.75 x 0.75 m, floor)
# ---------------------------------------------------------------------------
def build_teacher_desk(mats, col, prefix="TD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, d, h = 1.500, 0.750, 0.750
    top_t = 0.036
    lx, ly, ls = 0.670, 0.295, 0.042
    apron_h, apron_t = 0.040, 0.028
    apron_zc = h - top_t - apron_h * 0.5  # 0.694
    inner_x = lx - ls * 0.5  # 0.649
    inner_y = ly - ls * 0.5  # 0.274

    # Oak tabletop
    create_rounded_slab(
        f"{prefix}_Tabletop", (w, d, top_t), (0.0, 0.0, h - top_t * 0.5),
        0.020, 0.003, mats["wood"], col, root, corner_segs=10, bevel_segs=3,
    )
    # Recessed circular cable grommet (rear-left)
    create_cylinder(f"{prefix}_Grommet", 0.032, h - 0.004, h + 0.002, (-0.560, 0.260), 24, 0.001, mats["rubber"], col, root)
    create_cylinder(f"{prefix}_GrommetRing", 0.026, h - 0.002, h + 0.0025, (-0.560, 0.260), 24, 0.0005, mats["steel"], col, root)

    # 4 legs + feet
    for tag, x, y in [("FL", -lx, -ly), ("FR", lx, -ly), ("BL", -lx, ly), ("BR", lx, ly)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (ls, ls, 0.690), (x, y, 0.369), 0.005, 3, mats["steel"], col, root, only_vertical=True)
        create_beveled_box(f"{prefix}_EndCap_{tag}", (ls, ls, 0.006), (x, y, 0.021), 0.002, 2, mats["rubber"], col, root)
        create_cylinder(f"{prefix}_Stem_{tag}", 0.010, 0.012, 0.022, (x, y), 18, 0.0005, mats["chrome"], col, root)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.024, 0.000, 0.014, (x, y), 24, 0.002, mats["rubber"], col, root)

    # Upper apron frame
    span_x = inner_x * 2.0
    span_y = inner_y * 2.0
    create_beveled_box(f"{prefix}_Apron_F", (span_x, apron_t, apron_h), (0.0, -ly, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_B", (span_x, apron_t, apron_h), (0.0,  ly, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_L", (apron_t, span_y, apron_h), (-lx, 0.0, apron_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Apron_R", (apron_t, span_y, apron_h), ( lx, 0.0, apron_zc), 0.002, 2, mats["steel"], col, root)

    # Left lower side stretcher
    create_beveled_box(f"{prefix}_Stretch_L", (0.026, span_y, 0.026), (-lx, 0.0, 0.140), 0.003, 2, mats["steel"], col, root)

    # Full rear modesty/privacy panel (+Y)
    create_beveled_box(f"{prefix}_Modesty", (span_x, 0.016, 0.394), (0.0, ly, 0.477), 0.002, 2, mats["steel"], col, root)

    # Right-side 3-drawer pedestal
    ped_x0, ped_x1 = 0.210, 0.649
    ped_w = ped_x1 - ped_x0
    ped_xc = 0.5 * (ped_x0 + ped_x1)
    ped_y0, ped_y1 = -0.275, 0.282
    ped_d = ped_y1 - ped_y0
    ped_yc = 0.5 * (ped_y0 + ped_y1)
    ped_z0, ped_z1 = 0.060, 0.674
    ped_h = ped_z1 - ped_z0
    ped_zc = 0.5 * (ped_z0 + ped_z1)
    create_beveled_box(f"{prefix}_Pedestal", (ped_w, ped_d, ped_h), (ped_xc, ped_yc, ped_zc), 0.003, 2, mats["steel"], col, root)

    # 3 beveled honey-oak drawer fronts facing -Y
    draw_w = ped_w - 0.016
    draw_y = ped_y0 - 0.010
    draw_specs = [
        ("Top", 0.524, 0.130),
        ("Mid", 0.350, 0.170),
        ("Bot", 0.076, 0.270),
    ]
    for dtag, z0, dh in draw_specs:
        dzc = z0 + dh * 0.5
        create_beveled_box(f"{prefix}_Drawer_{dtag}", (draw_w, 0.018, dh), (ped_xc, draw_y, dzc), 0.003, 2, mats["wood"], col, root)
        hy = draw_y - 0.009
        hz = dzc + (0.025 if dtag == "Bot" else 0.0)
        create_handle_bar(f"{prefix}_Handle_{dtag}", "X", 0.145, 0.005, (ped_xc, hy, hz), -1, 0.024, mats["chrome"], col, root)
    # Lock cylinder on top drawer
    create_cylinder(
        f"{prefix}_Lock", 0.009, 0.0, 0.006, (0, 0), 16, 0.001, mats["chrome"], col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(ped_x1 - 0.055, draw_y - 0.010, 0.524 + 0.095),
    )
    return root


# ---------------------------------------------------------------------------
# 4. Teacher Swivel Chair (0.60 x 0.58 x 0.96 m, floor, seat height 0.47 m)
# ---------------------------------------------------------------------------
def build_teacher_chair(mats, col, prefix="TC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Center hub & gas lift
    create_cylinder(f"{prefix}_Hub", 0.038, 0.072, 0.145, (0, 0), 24, 0.004, mats["steel"], col, root)
    create_cylinder(f"{prefix}_GasOuter", 0.024, 0.140, 0.305, (0, 0), 20, 0.002, mats["steel"], col, root)
    create_cylinder(f"{prefix}_Piston", 0.015, 0.295, 0.422, (0, 0), 20, 0.001, mats["chrome"], col, root)

    # 5-star radial base + twin-wheel casters resting flush at Z = 0.000
    for i in range(5):
        ang = math.radians(i * 72.0 + 18.0)
        ca, sa = math.cos(ang), math.sin(ang)
        arm_len = 0.265
        ax = 0.5 * arm_len * ca
        ay = 0.5 * arm_len * sa
        create_beveled_box(
            f"{prefix}_StarArm_{i}", (arm_len, 0.032, 0.026), (ax, ay, 0.092),
            0.005, 2, mats["steel"], col, root, rot_xyz=(0.0, 0.08, ang),
        )
        cx, cy = 0.265 * ca, 0.265 * sa
        create_cylinder(f"{prefix}_CasterStem_{i}", 0.008, 0.052, 0.082, (cx, cy), 12, 0.0, mats["steel"], col, root)
        # Twin wheels (R = 0.026, center at Z = 0.026 -> bottom flush at 0.000)
        for side, off in [("A", -0.013), ("B", 0.013)]:
            wx = cx - sa * off
            wy = cy + ca * off
            create_cylinder(
                f"{prefix}_Wheel_{i}_{side}", 0.026, -0.007, 0.007, (0, 0), 20, 0.002,
                mats["rubber"], col, root, rot_xyz=(math.pi * 0.5, 0.0, ang),
                loc_override=(wx, wy, 0.026),
            )
        create_cylinder(
            f"{prefix}_Axle_{i}", 0.007, -0.018, 0.018, (0, 0), 12, 0.0,
            mats["steel"], col, root, rot_xyz=(math.pi * 0.5, 0.0, ang),
            loc_override=(cx, cy, 0.026),
        )

    # Under-seat mechanism + lever
    create_beveled_box(f"{prefix}_TiltBox", (0.180, 0.210, 0.044), (0.0, 0.015, 0.422), 0.004, 2, mats["steel"], col, root)
    create_cylinder(
        f"{prefix}_LeverRod", 0.005, 0.0, 0.145, (0, 0), 10, 0.0, mats["steel"], col, root,
        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.155, -0.030, 0.415),
    )
    create_beveled_box(f"{prefix}_LeverGrip", (0.055, 0.022, 0.010), (0.235, -0.030, 0.415), 0.003, 2, mats["rubber"], col, root)

    # Plush fabric seat cushion (Z = 0.440..0.502)
    create_rounded_slab(
        f"{prefix}_Seat", (0.480, 0.460, 0.062), (0.0, -0.010, 0.471),
        0.045, 0.018, mats["fabric"], col, root, corner_segs=10, bevel_segs=4,
    )

    # Curved steel spine supporting ergonomic backrest
    create_curve_tube(
        f"{prefix}_Spine",
        [
            ((0.0, 0.095, 0.422), (0.0, 0.060, 0.422), (0.0, 0.190, 0.422)),
            ((0.0, 0.245, 0.485), (0.0, 0.235, 0.435), (0.0, 0.258, 0.560)),
            ((0.0, 0.258, 0.695), (0.0, 0.258, 0.625), (0.0, 0.258, 0.740)),
        ],
        0.018, mats["steel"], col, root,
    )

    # Contoured backrest cushion + rear dark shell
    tilt = math.radians(6.0)
    create_rounded_slab(
        f"{prefix}_BackCushion", (0.450, 0.044, 0.400), (0.0, 0.226, 0.755),
        0.016, 0.016, mats["fabric"], col, root, corner_segs=6, bevel_segs=3,
        rot_xyz=(-tilt, 0.0, 0.0),
    )
    create_rounded_slab(
        f"{prefix}_BackShell", (0.420, 0.016, 0.365), (0.0, 0.252, 0.755),
        0.008, 0.006, mats["steel"], col, root, corner_segs=4, bevel_segs=2,
        rot_xyz=(-tilt, 0.0, 0.0),
    )

    # T-shaped armrests
    for tag, sx in [("L", -0.275), ("R", 0.275)]:
        create_beveled_box(f"{prefix}_ArmBar_{tag}", (0.085, 0.032, 0.018), (math.copysign(0.220, sx), -0.005, 0.430), 0.003, 2, mats["steel"], col, root)
        create_beveled_box(f"{prefix}_ArmPost_{tag}", (0.028, 0.042, 0.215), (sx, -0.005, 0.535), 0.004, 2, mats["steel"], col, root)
        create_rounded_slab(f"{prefix}_ArmPad_{tag}", (0.062, 0.240, 0.022), (sx, -0.025, 0.651), 0.014, 0.006, mats["rubber"], col, root, corner_segs=6, bevel_segs=2)
    return root


# ---------------------------------------------------------------------------
# 5. Whiteboard (2.40 x 0.08 x 1.20 m, wall, back at Y=0, bot at Z=0)
# ---------------------------------------------------------------------------
def build_whiteboard(mats, col, prefix="WB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, h, ft, depth = 2.400, 1.200, 0.030, 0.026
    yc = -depth * 0.5
    # Aluminum perimeter frame
    create_beveled_box(f"{prefix}_Frame_Top", (w - 0.016, depth, ft), (0.0, yc, h - ft * 0.5), 0.002, 2, mats["aluminum"], col, root)
    create_beveled_box(f"{prefix}_Frame_Bot", (w - 0.016, depth, ft), (0.0, yc, ft * 0.5), 0.002, 2, mats["aluminum"], col, root)
    create_beveled_box(f"{prefix}_Frame_L", (ft, depth, h - 0.016), (-w * 0.5 + ft * 0.5, yc, h * 0.5), 0.002, 2, mats["aluminum"], col, root)
    create_beveled_box(f"{prefix}_Frame_R", (ft, depth, h - 0.016), ( w * 0.5 - ft * 0.5, yc, h * 0.5), 0.002, 2, mats["aluminum"], col, root)
    # Dark corner caps
    for tag, cx, cz in [("TL", -w * 0.5 + 0.016, h - 0.016), ("TR", w * 0.5 - 0.016, h - 0.016),
                        ("BL", -w * 0.5 + 0.016, 0.016), ("BR", w * 0.5 - 0.016, 0.016)]:
        create_beveled_box(f"{prefix}_Cap_{tag}", (0.034, depth + 0.002, 0.034), (cx, yc - 0.0005, cz), 0.004, 2, mats["steel"], col, root)

    # Glossy white writing surface
    create_beveled_box(f"{prefix}_Surface", (w - ft * 2 + 0.006, 0.016, h - ft * 2 + 0.006), (0.0, -0.008, h * 0.5), 0.0, 1, mats["whiteboard"], col, root)

    # Centered aluminum marker tray projecting out to Y = -0.080
    tray_w = 1.600
    create_beveled_box(f"{prefix}_TrayBase", (tray_w, 0.078, 0.010), (0.0, -0.041, 0.005), 0.002, 2, mats["aluminum"], col, root)
    create_beveled_box(f"{prefix}_TrayLip", (tray_w, 0.008, 0.018), (0.0, -0.076, 0.013), 0.0015, 2, mats["aluminum"], col, root)
    # End caps on tray
    for tag, sx in [("L", -tray_w * 0.5), ("R", tray_w * 0.5)]:
        create_beveled_box(f"{prefix}_TrayCap_{tag}", (0.012, 0.078, 0.022), (sx, -0.041, 0.011), 0.002, 2, mats["steel"], col, root)

    # 3 dry-erase markers (red, blue, black)
    for idx, (mtag, mx, cap_mat) in enumerate([("Red", -0.22, mats["marker_red"]),
                                              ("Blue", -0.05, mats["marker_blue"]),
                                              ("Black", 0.12, mats["marker_black"])]):
        create_cylinder(f"{prefix}_MarkerBody_{mtag}", 0.0075, -0.046, 0.046, (0, 0), 14, 0.001, mats["marker_white"], col, root,
                        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(mx, -0.046, 0.0175))
        create_cylinder(f"{prefix}_MarkerCap_{mtag}", 0.0080, -0.018, 0.018, (0, 0), 14, 0.001, cap_mat, col, root,
                        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(mx + 0.050, -0.046, 0.0175))

    # Magnetic board eraser
    create_beveled_box(f"{prefix}_EraserTop", (0.125, 0.042, 0.022), (0.42, -0.044, 0.026), 0.003, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_EraserFelt", (0.122, 0.040, 0.010), (0.42, -0.044, 0.015), 0.001, 1, mats["felt_dark"], col, root)
    return root


# ---------------------------------------------------------------------------
# 6. Chalkboard (2.40 x 0.09 x 1.20 m, wall, back at Y=0, bot at Z=0)
# ---------------------------------------------------------------------------
def build_chalkboard(mats, col, prefix="CB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, h, ft, depth = 2.400, 1.200, 0.045, 0.032
    yc = -depth * 0.5
    # Honey-oak perimeter frame
    create_beveled_box(f"{prefix}_Frame_Top", (w, depth, ft), (0.0, yc, h - ft * 0.5), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Frame_Bot", (w, depth, ft), (0.0, yc, ft * 0.5), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Frame_L", (ft, depth, h - ft * 2), (-w * 0.5 + ft * 0.5, yc, h * 0.5), 0.003, 2, mats["wood"], col, root, wood_axis="Z")
    create_beveled_box(f"{prefix}_Frame_R", (ft, depth, h - ft * 2), ( w * 0.5 - ft * 0.5, yc, h * 0.5), 0.003, 2, mats["wood"], col, root, wood_axis="Z")

    # Matte green chalkboard surface
    create_beveled_box(f"{prefix}_Surface", (w - ft * 2 + 0.004, 0.018, h - ft * 2 + 0.004), (0.0, -0.009, h * 0.5), 0.0, 1, mats["chalkboard"], col, root)

    # Full-width oak chalk ledge projecting out to Y = -0.090
    create_beveled_box(f"{prefix}_LedgeBase", (w, 0.088, 0.014), (0.0, -0.046, 0.007), 0.002, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_LedgeLip", (w, 0.012, 0.022), (0.0, -0.084, 0.016), 0.002, 2, mats["wood"], col, root)

    # 4 chalk sticks (3 white, 1 yellow)
    for i, (cx, cmat, ang) in enumerate([
        (-0.45, mats["chalk_white"], 0.05),
        (-0.33, mats["chalk_white"], -0.08),
        (-0.18, mats["chalk_yellow"], 0.03),
        (-0.04, mats["chalk_white"], -0.04),
    ]):
        create_cylinder(f"{prefix}_Chalk_{i}", 0.0055, -0.038, 0.038, (0, 0), 12, 0.0005, cmat, col, root,
                        rot_xyz=(0.0, math.pi * 0.5, ang), loc_override=(cx, -0.054, 0.0195))

    # Classic wooden-handle felt eraser
    create_beveled_box(f"{prefix}_EraserWood", (0.140, 0.046, 0.022), (0.48, -0.053, 0.031), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_EraserFelt", (0.138, 0.044, 0.014), (0.48, -0.053, 0.021), 0.001, 1, mats["felt_dark"], col, root)
    return root


# ---------------------------------------------------------------------------
# 7. Cork Bulletin Board (1.20 x 0.04 x 0.90 m, wall, back at Y=0, bot at Z=0)
# ---------------------------------------------------------------------------
def build_bulletin_board(mats, col, prefix="BB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, h, ft, depth = 1.200, 0.900, 0.035, 0.028
    yc = -depth * 0.5
    create_beveled_box(f"{prefix}_Frame_Top", (w, depth, ft), (0.0, yc, h - ft * 0.5), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Frame_Bot", (w, depth, ft), (0.0, yc, ft * 0.5), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Frame_L", (ft, depth, h - ft * 2), (-w * 0.5 + ft * 0.5, yc, h * 0.5), 0.003, 2, mats["wood"], col, root)
    create_beveled_box(f"{prefix}_Frame_R", (ft, depth, h - ft * 2), ( w * 0.5 - ft * 0.5, yc, h * 0.5), 0.003, 2, mats["wood"], col, root)

    # Cork surface
    create_beveled_box(
        f"{prefix}_Cork", (w - ft * 2 + 0.004, 0.018, h - ft * 2 + 0.004), (0.0, -0.009, h * 0.5),
        0.0, 1, mats["cork"], col, root, uv_scale=(1.8, 1.8),
    )

    # 4 pinned classroom notices with push pins
    notes = [
        ("White",  0.220, 0.285, -0.32, 0.58,  0.04, mats["note_white"],  mats["marker_red"]),
        ("Yellow", 0.165, 0.165,  0.02, 0.62, -0.05, mats["note_yellow"], mats["marker_blue"]),
        ("Blue",   0.200, 0.250,  0.34, 0.52,  0.03, mats["note_blue"],   mats["marker_red"]),
        ("Coral",  0.175, 0.185, -0.02, 0.28, -0.04, mats["note_coral"],  mats["marker_black"]),
    ]
    for ntag, nw, nh, nx, nz, rot_y, nmat, pmat in notes:
        create_beveled_box(
            f"{prefix}_Note_{ntag}", (nw, 0.003, nh), (nx, -0.020, nz),
            0.0005, 1, nmat, col, root, rot_xyz=(0.0, rot_y, 0.0),
        )
        # Push pin near top center of each note
        px = nx + (nh * 0.40) * math.sin(rot_y)
        pz = nz + (nh * 0.40) * math.cos(rot_y)
        create_cylinder(f"{prefix}_PinBase_{ntag}", 0.0045, 0.0, 0.007, (0, 0), 12, 0.0, pmat, col, root,
                        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(px, -0.024, pz))
        create_sphere(f"{prefix}_PinHead_{ntag}", 0.0068, (px, -0.029, pz), pmat, col, root)
    return root


# ---------------------------------------------------------------------------
# 8. Wall Clock (0.32 x 0.048 x 0.32 m, wall, back at Y=0, bot at Z=0)
# ---------------------------------------------------------------------------
def build_wall_clock(mats, col, prefix="WC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    r = 0.160
    zc = r  # 0.160 -> bottom at Z = 0.000
    # Circular bezel body (back flush at Y = 0.000, front at Y = -0.040)
    create_cylinder(
        f"{prefix}_Body", r, -0.020, 0.020, (0, 0), 48, 0.004, mats["steel"], col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.020, zc),
    )
    # Crisp white dial face clearly visible in front of bezel body (-0.040..-0.043)
    create_cylinder(
        f"{prefix}_Dial", r - 0.016, -0.002, 0.002, (0, 0), 48, 0.0, mats["clock_dial"], col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.041, zc),
    )
    # Thin proud outer bezel rim ring around dial perimeter
    mesh_rim = bpy.data.meshes.new(f"{prefix}_Rim")
    rim_obj = bpy.data.objects.new(f"{prefix}_Rim", mesh_rim)
    link_to_collection(rim_obj, col)
    rim_obj.parent = root
    bm_rim = bmesh.new()
    segs = 48
    r_out, r_in = r, r - 0.016
    y_back, y_front = -0.038, -0.046
    vo_b, vo_f, vi_b, vi_f = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * (i / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        vo_b.append(bm_rim.verts.new((r_out * ca, y_back, zc + r_out * sa)))
        vo_f.append(bm_rim.verts.new((r_out * ca, y_front, zc + r_out * sa)))
        vi_b.append(bm_rim.verts.new((r_in * ca, y_back, zc + r_in * sa)))
        vi_f.append(bm_rim.verts.new((r_in * ca, y_front, zc + r_in * sa)))
    for i in range(segs):
        j = (i + 1) % segs
        bm_rim.faces.new((vo_b[i], vo_b[j], vo_f[j], vo_f[i]))
        bm_rim.faces.new((vi_f[i], vi_f[j], vi_b[j], vi_b[i]))
        bm_rim.faces.new((vo_f[i], vo_f[j], vi_f[j], vi_f[i]))
        bm_rim.faces.new((vi_b[i], vi_b[j], vo_b[j], vo_b[i]))
    bmesh.ops.recalc_face_normals(bm_rim, faces=bm_rim.faces)
    bm_rim.to_mesh(mesh_rim)
    bm_rim.free()
    assign_single_mat(rim_obj, mats["steel"])
    set_sharp_edges_and_smooth(rim_obj, angle_deg=45.0, add_edge_split=True)

    # 12 raised black hour markers on front of dial
    for i in range(12):
        ang = math.radians(i * 30.0)
        is_major = (i % 3 == 0)
        tick_h = 0.024 if is_major else 0.014
        tick_w = 0.0075 if is_major else 0.004
        tr = r - 0.036
        tx = tr * math.sin(ang)
        tz = zc + tr * math.cos(ang)
        create_beveled_box(
            f"{prefix}_Tick_{i}", (tick_w, 0.003, tick_h), (tx, -0.044, tz),
            0.0, 1, mats["marker_black"], col, root, rot_xyz=(0.0, ang, 0.0),
        )
    # Hour hand (~10:00), Minute hand (~10 min), Second hand (~32 sec)
    def _hand(htag, length, width, y_pos, deg_cw, hmat):
        rad = math.radians(deg_cw)
        hx = 0.36 * length * math.sin(rad)
        hz = zc + 0.36 * length * math.cos(rad)
        create_beveled_box(
            f"{prefix}_Hand_{htag}", (width, 0.0025, length), (hx, y_pos, hz),
            0.0, 1, hmat, col, root, rot_xyz=(0.0, rad, 0.0),
        )
    _hand("Hour", 0.088, 0.009, -0.0455, 305.0, mats["marker_black"])
    _hand("Min",  0.120, 0.006, -0.0470, 60.0, mats["marker_black"])
    _hand("Sec",  0.128, 0.0025, -0.0485, 195.0, mats["clock_red"])
    create_cylinder(
        f"{prefix}_CenterPin", 0.0085, -0.003, 0.003, (0, 0), 16, 0.001, mats["chrome"], col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.0, -0.049, zc),
    )
    return root


# ---------------------------------------------------------------------------
# 9. Classroom Bookshelf (0.90 x 0.34 x 1.65 m, floor)
# ---------------------------------------------------------------------------
def build_bookshelf(mats, col, prefix="BS"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, d, h = 0.900, 0.340, 1.650
    ps = 0.026
    px = w * 0.5 - ps * 0.5  # 0.437
    py = d * 0.5 - ps * 0.5  # 0.157

    # 4 uprights + rubber leveling feet
    for tag, x, y in [("FL", -px, -py), ("FR", px, -py), ("BL", -px, py), ("BR", px, py)]:
        create_beveled_box(f"{prefix}_Post_{tag}", (ps, ps, h - 0.014), (x, y, 0.014 + (h - 0.014) * 0.5), 0.003, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.016, 0.000, 0.014, (x, y), 18, 0.002, mats["rubber"], col, root)

    # 5 honey-oak shelves + top oak cap
    shelf_w = w - ps * 2
    shelf_d = d - 0.026
    for idx, sz in enumerate([0.08, 0.45, 0.82, 1.19, 1.56]):
        create_beveled_box(f"{prefix}_Shelf_{idx}", (shelf_w, shelf_d, 0.022), (0.0, 0.0, sz), 0.002, 2, mats["wood"], col, root)
        # Side steel retention bars on open sides
        for stag, sx in [("L", -px), ("R", px)]:
            create_beveled_box(f"{prefix}_SideBar_{idx}_{stag}", (0.014, shelf_d - 0.02, 0.016), (sx, 0.0, sz), 0.001, 1, mats["steel"], col, root)

    # Solid top oak cap flush at Z = 1.650
    create_beveled_box(f"{prefix}_TopCap", (w, d, 0.022), (0.0, 0.0, h - 0.011), 0.003, 2, mats["wood"], col, root)

    # Rear steel X-brace (+Y)
    diag_len = math.hypot(w - ps * 2, 1.48)
    ang = math.atan2(1.48, w - ps * 2)
    for tag, sign in [("A", 1.0), ("B", -1.0)]:
        create_beveled_box(
            f"{prefix}_XBrace_{tag}", (diag_len, 0.006, 0.014), (0.0, py, 0.82),
            0.001, 1, mats["steel"], col, root, rot_xyz=(0.0, sign * ang, 0.0),
        )
    return root


# ---------------------------------------------------------------------------
# 10. Tall Storage Cabinet (0.90 x 0.45 x 1.80 m, floor)
# ---------------------------------------------------------------------------
def build_storage_cabinet(mats, col, prefix="CAB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    w, d, h = 0.900, 0.450, 1.800
    body_d = 0.430
    body_y = 0.010  # Carcass spans Y = -0.205..+0.225; oak doors sit at Y = -0.215..-0.205
    body_h = 1.720
    body_zc = 0.080 + body_h * 0.5  # 0.940

    # 4 short steel legs + rubber feet (Z = 0.000..0.080)
    for tag, x, y in [("FL", -0.39, -0.155), ("FR", 0.39, -0.155), ("BL", -0.39, 0.175), ("BR", 0.39, 0.175)]:
        create_beveled_box(f"{prefix}_Leg_{tag}", (0.036, 0.036, 0.066), (x, y, 0.047), 0.004, 2, mats["steel"], col, root, only_vertical=True)
        create_cylinder(f"{prefix}_Foot_{tag}", 0.020, 0.000, 0.014, (x, y), 18, 0.002, mats["rubber"], col, root)

    # Charcoal steel cabinet carcass
    create_beveled_box(f"{prefix}_Carcass", (w, body_d, body_h), (0.0, body_y, body_zc), 0.004, 2, mats["steel"], col, root)

    # 2 full-height honey-oak front doors facing -Y
    door_w = 0.428
    door_h = 1.670
    door_y = body_y - body_d * 0.5 - 0.010  # -0.215 (front face at -0.225)
    for tag, dx in [("L", -0.216), ("R", 0.216)]:
        create_beveled_box(f"{prefix}_Door_{tag}", (door_w, 0.020, door_h), (dx, door_y, body_zc), 0.003, 2, mats["wood"], col, root, front_vertical=True, uv_scale=(0.65, 1.35))
    # Vertical chrome bar handles
    create_handle_bar(f"{prefix}_Handle_L", "Z", 0.180, 0.006, (-0.042, door_y - 0.010, 0.970), -1, 0.028, mats["chrome"], col, root)
    create_handle_bar(f"{prefix}_Handle_R", "Z", 0.180, 0.006, ( 0.042, door_y - 0.010, 0.970), -1, 0.028, mats["chrome"], col, root)
    # Lock cylinder
    create_cylinder(
        f"{prefix}_Lock", 0.010, 0.0, 0.006, (0, 0), 16, 0.001, mats["chrome"], col, root,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(0.042, door_y - 0.011, 1.115),
    )
    return root


# ---------------------------------------------------------------------------
# 11. Speaker Podium (0.65 x 0.50 x 1.15 m, floor, speaker faces +Y / stands at -Y)
# ---------------------------------------------------------------------------
def build_podium(mats, col, prefix="POD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Rubber glides + heavy charcoal base plinth (Z = 0.000..0.040)
    for tag, x, y in [("FL", -0.25, -0.18), ("FR", 0.25, -0.18), ("BL", -0.25, 0.18), ("BR", 0.25, 0.18)]:
        create_cylinder(f"{prefix}_Foot_{tag}", 0.020, 0.000, 0.010, (x, y), 18, 0.0015, mats["rubber"], col, root)
    create_beveled_box(f"{prefix}_Base", (0.580, 0.440, 0.030), (0.0, 0.0, 0.025), 0.004, 2, mats["steel"], col, root)

    # Vertical walls (open toward speaker at -Y, modesty wall at audience side +Y)
    wall_h = 1.030
    wall_zc = 0.040 + wall_h * 0.5  # 0.555 -> top at 1.070
    create_beveled_box(f"{prefix}_Side_L", (0.024, 0.380, wall_h), (-0.238, 0.005, wall_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_Side_R", (0.024, 0.380, wall_h), ( 0.238, 0.005, wall_zc), 0.002, 2, mats["steel"], col, root)
    create_beveled_box(f"{prefix}_FrontWall", (0.452, 0.024, wall_h), (0.0, 0.183, wall_zc), 0.002, 2, mats["steel"], col, root)

    # Inset honey-oak front accent panel facing audience (+Y)
    create_beveled_box(f"{prefix}_AccentOak", (0.340, 0.014, 0.860), (0.0, 0.197, 0.555), 0.003, 2, mats["wood"], col, root, front_vertical=True, uv_scale=(0.85, 1.40))

    # Interior speaker storage shelf at Z = 0.720
    create_beveled_box(f"{prefix}_InnerShelf", (0.452, 0.350, 0.018), (0.0, -0.004, 0.720), 0.002, 2, mats["wood"], col, root)

    # Slanted honey-oak reading top (+14 deg around X so lower edge faces speaker at -Y)
    slant = math.radians(14.0)
    top_zc = 1.092
    create_rounded_slab(
        f"{prefix}_ReadingTop", (0.650, 0.480, 0.024), (0.0, 0.0, top_zc),
        0.016, 0.003, mats["wood"], col, root, corner_segs=8, bevel_segs=2,
        rot_xyz=(slant, 0.0, 0.0),
    )
    # Raised book-stop lip along lower speaker-side edge (-Y)
    lip_local_y = -0.226
    lip_local_z = 0.022
    ly = lip_local_y * math.cos(slant) - lip_local_z * math.sin(slant)
    lz = top_zc + lip_local_y * math.sin(slant) + lip_local_z * math.cos(slant)
    create_beveled_box(
        f"{prefix}_BookLip", (0.580, 0.016, 0.022), (0.0, ly, lz),
        0.002, 2, mats["steel"], col, root, rot_xyz=(slant, 0.0, 0.0),
    )
    return root


# ---------------------------------------------------------------------------
# 12. Trash Bin (0.30 x 0.30 x 0.38 m, floor)
# ---------------------------------------------------------------------------
def build_trash_bin(mats, col, prefix="TB"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    r_bot = 0.115
    r_top = 0.150
    h = 0.380
    wall_t = 0.005
    segs = 36

    # Build hollow tapered cylindrical bin body via bmesh
    mesh = bpy.data.meshes.new(f"{prefix}_Body")
    obj = bpy.data.objects.new(f"{prefix}_Body", mesh)
    link_to_collection(obj, col)
    obj.parent = root
    bm = bmesh.new()

    z_levels = [
        (0.010, r_bot, r_bot - wall_t),
        (h - 0.010, r_top, r_top - wall_t),
    ]
    outer_bot, outer_top, inner_bot, inner_top = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * (i / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        outer_bot.append(bm.verts.new((r_bot * ca, r_bot * sa, z_levels[0][0])))
        outer_top.append(bm.verts.new((r_top * ca, r_top * sa, z_levels[1][0])))
        inner_bot.append(bm.verts.new(((r_bot - wall_t) * ca, (r_bot - wall_t) * sa, 0.018)))
        inner_top.append(bm.verts.new(((r_top - wall_t) * ca, (r_top - wall_t) * sa, z_levels[1][0])))

    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((outer_bot[i], outer_bot[j], outer_top[j], outer_top[i]))
        bm.faces.new((inner_bot[j], inner_bot[i], inner_top[i], inner_top[j]))
        bm.faces.new((outer_top[i], outer_top[j], inner_top[j], inner_top[i]))
    bm.faces.new(inner_bot)
    bm.faces.new(list(reversed(outer_bot)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    assign_single_mat(obj, mats["steel"])
    set_sharp_edges_and_smooth(obj, angle_deg=45.0, add_edge_split=True)

    # Matte black rubber base ring flush at Z = 0.000
    create_cylinder(f"{prefix}_BaseRing", r_bot + 0.004, 0.000, 0.014, (0, 0), segs, 0.002, mats["rubber"], col, root)

    # Brushed aluminum top rim ring (Z = 0.366..0.380)
    mesh_r = bpy.data.meshes.new(f"{prefix}_TopRim")
    rim = bpy.data.objects.new(f"{prefix}_TopRim", mesh_r)
    link_to_collection(rim, col)
    rim.parent = root
    bm_r = bmesh.new()
    ro_b, ro_t, ri_b, ri_t = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * (i / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        ro_b.append(bm_r.verts.new(((r_top + 0.004) * ca, (r_top + 0.004) * sa, h - 0.016)))
        ro_t.append(bm_r.verts.new(((r_top + 0.004) * ca, (r_top + 0.004) * sa, h)))
        ri_b.append(bm_r.verts.new(((r_top - 0.011) * ca, (r_top - 0.011) * sa, h - 0.016)))
        ri_t.append(bm_r.verts.new(((r_top - 0.011) * ca, (r_top - 0.011) * sa, h)))
    for i in range(segs):
        j = (i + 1) % segs
        bm_r.faces.new((ro_b[i], ro_b[j], ro_t[j], ro_t[i]))
        bm_r.faces.new((ri_b[j], ri_b[i], ri_t[i], ri_t[j]))
        bm_r.faces.new((ro_t[i], ro_t[j], ri_t[j], ri_t[i]))
        bm_r.faces.new((ri_b[i], ri_b[j], ro_b[j], ro_b[i]))
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    bm_r.to_mesh(mesh_r)
    bm_r.free()
    assign_single_mat(rim, mats["aluminum"])
    set_sharp_edges_and_smooth(rim, angle_deg=45.0, add_edge_split=True)
    return root


BUILDERS = {
    "student_table": build_student_table,
    "student_chair": build_student_chair,
    "teacher_desk": build_teacher_desk,
    "teacher_chair": build_teacher_chair,
    "whiteboard": build_whiteboard,
    "chalkboard": build_chalkboard,
    "bulletin_board": build_bulletin_board,
    "wall_clock": build_wall_clock,
    "bookshelf": build_bookshelf,
    "storage_cabinet": build_storage_cabinet,
    "podium": build_podium,
    "trash_bin": build_trash_bin,
}
