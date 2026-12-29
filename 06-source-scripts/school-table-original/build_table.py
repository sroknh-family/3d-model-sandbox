"""
Parametric 3D School Desk / Table generator for Blender 5.1+

Generates:
  - textures/oak_albedo.png & textures/oak_roughness.png (1024x1024 procedural oak)
  - school_table.blend (packed textures, SchoolTable + Studio collections)
  - school_table.glb, school_table.usdz, school_table.obj/.mtl, school_table.stl
  - renders/hero_3quarter.png, renders/front_elevation.png, renders/rear_3quarter.png

Units: meters, Z-up, floor at Z = 0.000. Front (student side) faces -Y.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_table.py
"""

import math
import os
import sys
import numpy as np

import bpy
import bmesh
from mathutils import Vector, Matrix


# ---------------------------------------------------------------------------
# Parametric Dimensions (meters)
# ---------------------------------------------------------------------------
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(OUT_DIR, "textures")
RENDER_DIR = os.path.join(OUT_DIR, "renders")

TABLE_W = 1.200          # Total width (X)
TABLE_D = 0.650          # Total depth (Y)
TABLE_H = 0.750          # Total height (Z)

TOP_THICK = 0.032        # Solid oak tabletop thickness
TOP_CORNER_R = 0.022     # Tabletop XY corner radius
TOP_BEVEL = 0.003        # Top/bottom perimeter chamfer bevel

GROOVE_X = 0.320         # Pen groove center X
GROOVE_Y = 0.235         # Pen groove center Y
GROOVE_LEN = 0.240       # Pen groove total length (along X)
GROOVE_W = 0.020         # Pen groove width (along Y)
GROOVE_DEPTH = 0.005     # Pen groove depth into top surface

LEG_X = 0.520            # Leg center |X|
LEG_Y = 0.245            # Leg center |Y|
LEG_SIZE = 0.038         # Square tubular steel leg width
LEG_BEVEL = 0.005        # Rounded vertical corner bevel on legs

FOOT_PAD_R = 0.022       # Rubber leveling foot radius
FOOT_PAD_H = 0.014       # Rubber pad height (Z = 0.000..0.014)
STEM_R = 0.009           # Chrome threaded stem radius
STEM_Z0 = 0.012
STEM_Z1 = 0.024
ENDCAP_H = 0.006         # Plastic end-cap plug (Z = 0.020..0.026)

APRON_H = 0.040          # Upper steel apron rail height
APRON_T = 0.026          # Upper steel apron rail thickness
APRON_Z0 = TABLE_H - TOP_THICK - APRON_H  # 0.678
APRON_Z1 = TABLE_H - TOP_THICK            # 0.718
APRON_ZC = 0.5 * (APRON_Z0 + APRON_Z1)    # 0.698

STRETCHER_SIZE = 0.024   # Lower stretcher bar cross-section
STRETCHER_Z = 0.140      # Center height of lower stretchers

INNER_X = LEG_X - LEG_SIZE * 0.5          # 0.501 (half clear span between legs in X)
INNER_Y = LEG_Y - LEG_SIZE * 0.5          # 0.226 (half clear span between legs in Y)

SHELF_THICK = 0.014      # Oak book shelf bottom thickness
SHELF_Z0 = 0.578
SHELF_Z1 = SHELF_Z0 + SHELF_THICK         # 0.592
SHELF_Y0 = -0.215
SHELF_Y1 = 0.231
SIDE_PANEL_T = 0.012     # Steel cheek panel thickness
BACK_PANEL_T = 0.012     # Steel back stop thickness

HOOK_Y = -0.040          # Bag hook Y position along right apron


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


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


def apply_box_uv(obj, scale_u=1.0, scale_v=1.0, wood_axis="X"):
    """Assign clean cubic/box UV projection in object local meters.
    wood_axis='X' aligns horizontal grain lines along the X axis."""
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
                # Top / bottom faces: grain runs along X -> U = X, V = Y
                u, v = (co.x, co.y) if wood_axis == "X" else (co.y, co.x)
            elif ay >= ax:
                # Front / back edge faces: grain runs along X -> U = X, V = Z
                u, v = co.x, co.z
            else:
                # Left / right end faces: U = Y, V = Z
                u, v = co.y, co.z
            loop[uv_layer].uv = (u * scale_u + 0.5, v * scale_v + 0.5)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def set_sharp_edges_and_smooth(obj, angle_deg=32.0, add_edge_split=True):
    """Smooth curved surfaces cleanly while keeping planar faces razor-flat."""
    mesh = obj.data
    angle_rad = math.radians(angle_deg)

    # Mark all polygons smooth first
    for p in mesh.polygons:
        p.use_smooth = True

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces
            if f0.normal.length > 1e-6 and f1.normal.length > 1e-6:
                ang = f0.normal.angle(f1.normal)
                e.smooth = (ang < angle_rad)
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


def srgb_to_linear(arr):
    """Convert sRGB array [0,1] to scene-linear."""
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)


def generate_oak_textures(tex_dir, size=1024):
    """Generate tileable warm honey-oak wood albedo and roughness maps."""
    os.makedirs(tex_dir, exist_ok=True)
    albedo_path = os.path.join(tex_dir, "oak_albedo.png")
    rough_path = os.path.join(tex_dir, "oak_roughness.png")

    rng = np.random.default_rng(42)

    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    # Multi-plank layout (5 horizontal staves across V for realistic butcher-block oak)
    n_planks = 5
    plank_id = np.floor(V * n_planks).astype(np.int32)
    plank_v = (V * n_planks) % 1.0

    # Per-plank subtle tone & phase offsets
    plank_tone = np.array([1.00, 0.91, 1.05, 0.87, 0.96], dtype=np.float32)[plank_id]
    plank_shift = np.array([0.00, 0.37, 0.71, 0.19, 0.53], dtype=np.float32)[plank_id]
    plank_freq = np.array([0.90, 1.15, 0.78, 1.08, 0.95], dtype=np.float32)[plank_id]

    Us = (U + plank_shift) % 1.0

    # Organic cathedral/ring distortion along X (irregular multi-harmonic waves)
    warp = (
        0.130 * np.sin(2.0 * np.pi * Us * 1.0 + plank_id * 1.7)
        + 0.065 * np.sin(2.0 * np.pi * Us * 2.0 + plank_id * 3.1 + 0.8)
        + 0.032 * np.sin(2.0 * np.pi * Us * 3.0 + plank_v * 1.8 * np.pi)
        + 0.015 * np.sin(2.0 * np.pi * Us * 6.0 + plank_id * 0.9)
    )
    rings_coord = (plank_v + warp) * 3.8 * plank_freq

    # Layered growth ring pattern (softer, wider, less repetitive)
    ring_a = 0.5 + 0.5 * np.sin(2.0 * np.pi * rings_coord)
    ring_b = 0.5 + 0.5 * np.sin(2.0 * np.pi * (rings_coord * 1.9 + 0.42))
    rings = np.clip(0.72 * (ring_a ** 1.6) + 0.28 * (ring_b ** 1.2), 0.0, 1.0)

    # Fine elongated wood fibers along X (tileable via smoothed noise)
    raw = rng.standard_normal((size // 2, size)).astype(np.float32)
    fiber = (
        raw
        + np.roll(raw, 1, axis=1)
        + np.roll(raw, 2, axis=1)
        + np.roll(raw, 3, axis=1)
        + np.roll(raw, -1, axis=1)
        + np.roll(raw, -2, axis=1)
        + np.roll(raw, -3, axis=1)
    ) / 7.0
    fiber_full = np.repeat(fiber, 2, axis=0)
    fiber_full = (fiber_full - fiber_full.min()) / (fiber_full.max() - fiber_full.min() + 1e-6)

    # Subtle micro-pores
    pore_raw = rng.random((size, size), dtype=np.float32)
    pore_streak = (pore_raw + np.roll(pore_raw, 1, axis=1) + np.roll(pore_raw, 2, axis=1)) / 3.0
    pores = np.where(pore_streak < 0.20, 0.07, 0.0).astype(np.float32)

    # Subtle plank seam darkening
    seam_dist = np.minimum(plank_v, 1.0 - plank_v)
    seam_mask = np.clip(seam_dist / 0.010, 0.0, 1.0)
    seam_dark = 0.88 + 0.12 * seam_mask

    # Rich natural honey-oak palette in sRGB (reads warm under AgX studio lights)
    light_oak = np.array([0.785, 0.595, 0.375], dtype=np.float32)  # #C89860
    mid_oak = np.array([0.665, 0.470, 0.275], dtype=np.float32)    # #AA7846
    dark_oak = np.array([0.465, 0.305, 0.165], dtype=np.float32)   # #774E2A

    t = np.clip(0.58 * rings + 0.32 * fiber_full + 0.10 * (1.0 - seam_mask), 0.0, 1.0)
    albedo = np.where(
        t[..., None] < 0.5,
        dark_oak + (mid_oak - dark_oak) * (t[..., None] * 2.0),
        mid_oak + (light_oak - mid_oak) * ((t[..., None] - 0.5) * 2.0),
    )
    albedo = albedo * plank_tone[..., None] * seam_dark[..., None]
    albedo = albedo * (1.0 - pores[..., None])
    albedo = np.clip(albedo, 0.0, 1.0)

    # Satin matte-lacquered school oak (0.38..0.54) so grain reads richly without glare
    rough = 0.38 + 0.12 * (1.0 - rings) + 0.05 * (1.0 - fiber_full) + 0.08 * pores
    rough = np.where(seam_mask < 0.5, rough + 0.08, rough)
    rough = np.clip(rough, 0.34, 0.64).astype(np.float32)

    # Save albedo directly as sRGB values (Blender PNG save writes float buffer directly without re-encoding sRGB)
    img_a = bpy.data.images.new("oak_albedo", width=size, height=size, alpha=True)
    img_a.colorspace_settings.name = 'Non-Color'
    rgba_a = np.ones((size, size, 4), dtype=np.float32)
    rgba_a[..., :3] = albedo
    img_a.pixels.foreach_set(rgba_a.ravel())
    img_a.filepath_raw = albedo_path
    img_a.file_format = 'PNG'
    img_a.save()
    # Reload cleanly tagged as sRGB so shading, .blend packing, GLB, and USDZ treat it properly
    bpy.data.images.remove(img_a)
    img_a = bpy.data.images.load(albedo_path)
    img_a.name = "oak_albedo"
    img_a.colorspace_settings.name = 'sRGB'

    # Save roughness as Non-Color
    img_r = bpy.data.images.new("oak_roughness", width=size, height=size, alpha=True)
    img_r.colorspace_settings.name = 'Non-Color'
    rgba_r = np.ones((size, size, 4), dtype=np.float32)
    rgba_r[..., 0] = rough
    rgba_r[..., 1] = rough
    rgba_r[..., 2] = rough
    img_r.pixels.foreach_set(rgba_r.ravel())
    img_r.filepath_raw = rough_path
    img_r.file_format = 'PNG'
    img_r.save()
    bpy.data.images.remove(img_r)
    img_r = bpy.data.images.load(rough_path)
    img_r.name = "oak_roughness"
    img_r.colorspace_settings.name = 'Non-Color'

    return img_a, img_r


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def build_materials(oak_albedo_img, oak_rough_img):
    mats = {}

    # 1. Oak Wood
    mat_wood = bpy.data.materials.new("Wood_Oak")
    nt = mat_wood.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    bsdf.inputs["Coat Weight"].default_value = 0.08
    bsdf.inputs["Coat Roughness"].default_value = 0.28

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)

    tex_a = nt.nodes.new("ShaderNodeTexImage")
    tex_a.image = oak_albedo_img
    tex_a.extension = 'REPEAT'

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = oak_rough_img
    tex_r.extension = 'REPEAT'

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.002

    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
    nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tex_r.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["wood"] = mat_wood

    # 2. Powder-coated charcoal steel
    mat_steel = bpy.data.materials.new("Steel_Charcoal")
    bsdf_s = mat_steel.node_tree.nodes.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.09, 0.095, 0.105, 1.0)
    bsdf_s.inputs["Metallic"].default_value = 0.72
    bsdf_s.inputs["Roughness"].default_value = 0.38
    mats["steel"] = mat_steel

    # 3. Chrome hardware (hook rod, stems, screws, bolts)
    mat_chrome = bpy.data.materials.new("Chrome_Hardware")
    bsdf_c = mat_chrome.node_tree.nodes.get("Principled BSDF")
    bsdf_c.inputs["Base Color"].default_value = (0.78, 0.80, 0.82, 1.0)
    bsdf_c.inputs["Metallic"].default_value = 0.94
    bsdf_c.inputs["Roughness"].default_value = 0.22
    mats["chrome"] = mat_chrome

    # 4. Matte black rubber pads & plastic end-caps
    mat_rubber = bpy.data.materials.new("Rubber_Pad")
    bsdf_r = mat_rubber.node_tree.nodes.get("Principled BSDF")
    bsdf_r.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1.0)
    bsdf_r.inputs["Metallic"].default_value = 0.0
    bsdf_r.inputs["Roughness"].default_value = 0.82
    mats["rubber"] = mat_rubber

    return mats


# ---------------------------------------------------------------------------
# Geometry Builders
# ---------------------------------------------------------------------------
def create_beveled_box(name, size_xyz, center_xyz, bevel_width, segments, mat, col, parent,
                       only_vertical=False):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector(center_xyz)
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0)))

    if bevel_width > 0.0:
        if only_vertical:
            edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
        else:
            edges = list(bm.edges)
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_width,
            segments=segments,
            profile=0.5,
            affect='EDGES',
            clamp_overlap=True,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)
    apply_box_uv(obj, scale_u=0.85, scale_v=1.10, wood_axis="X")
    set_sharp_edges_and_smooth(obj, angle_deg=34.0, add_edge_split=True)
    return obj


def create_cylinder(name, radius, z0, z1, xy, segments, bevel_w, mat, col, parent):
    height = z1 - z0
    zc = 0.5 * (z0 + z1)
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector((xy[0], xy[1], zc))
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    if bevel_w > 0.0:
        cap_edges = [
            e for e in bm.edges
            if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
        ]
        bmesh.ops.bevel(
            bm,
            geom=cap_edges,
            offset=bevel_w,
            segments=2,
            profile=0.5,
            affect='EDGES',
            clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)
    set_sharp_edges_and_smooth(obj, angle_deg=40.0, add_edge_split=True)
    return obj


def create_capsule_cutter(name, length, width, depth, center_xyz, segs=24):
    """Create a smooth pill/capsule cutter centered at center_xyz extending slightly upward."""
    r = width * 0.5
    half_straight = max(0.0, (length - width) * 0.5)
    h_above = 0.020
    z_bot = center_xyz[2] - depth
    z_top = center_xyz[2] + h_above

    # Build 2D pill profile points (CCW)
    pts_2d = []
    # Right semicircle (-pi/2 to +pi/2)
    for i in range(segs + 1):
        ang = -math.pi * 0.5 + math.pi * (i / segs)
        pts_2d.append((half_straight + r * math.cos(ang), r * math.sin(ang)))
    # Left semicircle (+pi/2 to +3*pi/2)
    for i in range(segs + 1):
        ang = math.pi * 0.5 + math.pi * (i / segs)
        pts_2d.append((-half_straight + r * math.cos(ang), r * math.sin(ang)))

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector((center_xyz[0], center_xyz[1], 0.0))

    bm = bmesh.new()
    # Slight tapered bottom bevel for crisp, realistic recessed groove walls
    taper = 0.0020
    rings_spec = [
        (z_bot, 0.72),                  # bottom inner floor
        (z_bot + taper * 0.65, 0.94),   # rounded trough curve
        (center_xyz[2], 1.00),          # tabletop surface rim
        (z_top, 1.00),                  # above surface
    ]
    ring_verts = []
    for z, scale_r in rings_spec:
        rv = []
        for px, py in pts_2d:
            # Shrink perpendicular to pill centerline slightly at bottom
            sx = px
            sy = py * scale_r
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


def create_tabletop(mat_wood, col, parent):
    """Build rounded-rectangle oak tabletop with chamfered edges and recessed pen groove."""
    w, d, h = TABLE_W, TABLE_D, TABLE_H
    t = TOP_THICK
    z0 = h - t      # 0.718
    z1 = h          # 0.750
    zc = 0.5 * (z0 + z1)

    mesh = bpy.data.meshes.new("Tabletop")
    obj = bpy.data.objects.new("Tabletop", mesh)
    link_to_collection(obj, col)
    obj.parent = parent

    bm = bmesh.new()
    # Create rounded rectangle slab by beveling vertical edges of cube first, then top/bottom
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0.0, 0.0, zc)) @ Matrix.Diagonal((w, d, t, 1.0)),
    )
    v_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
    bmesh.ops.bevel(
        bm,
        geom=v_edges,
        offset=TOP_CORNER_R,
        segments=10,
        profile=0.5,
        affect='EDGES',
        clamp_overlap=True,
    )
    # Bevel top & bottom perimeter edges
    tb_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
    bmesh.ops.bevel(
        bm,
        geom=tb_edges,
        offset=TOP_BEVEL,
        segments=3,
        profile=0.5,
        affect='EDGES',
        clamp_overlap=True,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Cut recessed pill-shaped pen groove using exact boolean, then apply immediately
    cutter = create_capsule_cutter(
        "PenGroove_Cutter",
        length=GROOVE_LEN,
        width=GROOVE_W,
        depth=GROOVE_DEPTH,
        center_xyz=(GROOVE_X, GROOVE_Y, z1),
        segs=24,
    )
    mod_bool = obj.modifiers.new(name="PenGroove_Bool", type='BOOLEAN')
    mod_bool.operation = 'DIFFERENCE'
    mod_bool.solver = 'EXACT'
    mod_bool.object = cutter

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod_bool.name)

    # Remove temporary cutter object cleanly from scene memory
    cutter_mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cutter_mesh)

    # Clear any empty material slot created by the boolean cutter and assign Wood_Oak to all faces
    obj.data.materials.clear()
    obj.data.materials.append(mat_wood)
    for p in obj.data.polygons:
        p.material_index = 0
    apply_box_uv(obj, scale_u=0.80, scale_v=1.40, wood_axis="X")
    # Flat-shade horizontal/vertical planar faces, smooth-shade curved corners & trough
    set_sharp_edges_and_smooth(obj, angle_deg=26.0, add_edge_split=True)
    return obj


def create_bag_hook(mat_steel, mat_chrome, col, parent):
    """Build side backpack hook mounted flush on outer face of Apron_Right."""
    apron_outer_x = LEG_X + APRON_T * 0.5  # 0.533

    # Mounting plate (0.006 x 0.032 x 0.036)
    plate = create_beveled_box(
        "BagHook_Plate",
        (0.006, 0.032, 0.036),
        (apron_outer_x + 0.003, HOOK_Y, APRON_ZC),
        0.001, 2,
        mat_steel, col, parent,
    )

    # Two small chrome mounting bolt heads
    for idx, dy in enumerate((-0.009, 0.009)):
        mesh = bpy.data.meshes.new(f"BagHook_Bolt_{idx + 1}")
        bolt = bpy.data.objects.new(f"BagHook_Bolt_{idx + 1}", mesh)
        link_to_collection(bolt, col)
        bolt.location = Vector((apron_outer_x + 0.0065, HOOK_Y + dy, APRON_ZC + 0.010))
        bolt.parent = parent
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0028)
        for v in bm.verts:
            v.co.x *= 0.55
        bm.to_mesh(mesh)
        bm.free()
        bolt.data.materials.append(mat_chrome)
        for p in bolt.data.polygons:
            p.use_smooth = True

    # Curved chrome rod built from Bezier curve and converted to mesh
    curve_data = bpy.data.curves.new("BagHook_Rod_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.004
    curve_data.bevel_resolution = 8
    curve_data.resolution_u = 16
    curve_data.fill_mode = 'FULL'

    spline = curve_data.splines.new('BEZIER')
    pts = [
        # (co, handle_left, handle_right)
        ((apron_outer_x + 0.004, HOOK_Y, 0.692),
         (apron_outer_x + 0.001, HOOK_Y, 0.692),
         (apron_outer_x + 0.014, HOOK_Y, 0.692)),
        ((apron_outer_x + 0.016, HOOK_Y, 0.674),
         (apron_outer_x + 0.016, HOOK_Y, 0.686),
         (apron_outer_x + 0.016, HOOK_Y, 0.654)),
        ((apron_outer_x + 0.020, HOOK_Y, 0.640),
         (apron_outer_x + 0.016, HOOK_Y, 0.647),
         (apron_outer_x + 0.026, HOOK_Y, 0.634)),
        ((0.572, HOOK_Y, 0.635),
         (0.562, HOOK_Y, 0.633),
         (0.578, HOOK_Y, 0.638)),
        ((0.578, HOOK_Y, 0.650),
         (0.579, HOOK_Y, 0.644),
         (0.578, HOOK_Y, 0.656)),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, (co, hl, hr) in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = Vector(co)
        bp.handle_left_type = 'FREE'
        bp.handle_right_type = 'FREE'
        bp.handle_left = Vector(hl)
        bp.handle_right = Vector(hr)

    rod_curve_obj = bpy.data.objects.new("BagHook_Rod", curve_data)
    link_to_collection(rod_curve_obj, col)
    bpy.ops.object.select_all(action='DESELECT')
    rod_curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = rod_curve_obj
    bpy.ops.object.convert(target='MESH')
    rod_obj = bpy.context.view_layer.objects.active
    rod_obj.name = "BagHook_Rod"
    rod_obj.parent = parent
    rod_obj.data.materials.append(mat_chrome)
    for p in rod_obj.data.polygons:
        p.use_smooth = True

    # Rounded ball tip at end of hook rod
    mesh_tip = bpy.data.meshes.new("BagHook_Tip")
    tip = bpy.data.objects.new("BagHook_Tip", mesh_tip)
    link_to_collection(tip, col)
    tip.location = Vector((0.578, HOOK_Y, 0.650))
    tip.parent = parent
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.0065)
    bm.to_mesh(mesh_tip)
    bm.free()
    tip.data.materials.append(mat_chrome)
    for p in tip.data.polygons:
        p.use_smooth = True

    return plate, rod_obj, tip


def build_school_table(mats):
    col = get_or_create_collection("SchoolTable")

    root = bpy.data.objects.new("SchoolTable_Root", None)
    root.location = Vector((0.0, 0.0, 0.0))
    link_to_collection(root, col)

    # 1. Oak tabletop with recessed pen groove
    create_tabletop(mats["wood"], col, root)

    # 2. Four square tubular steel legs + end-caps + leveling rubber feet
    corners = [
        ("FL", -LEG_X, -LEG_Y),
        ("FR",  LEG_X, -LEG_Y),
        ("BL", -LEG_X,  LEG_Y),
        ("BR",  LEG_X,  LEG_Y),
    ]
    leg_z0 = ENDCAP_H + 0.020  # 0.026
    leg_z1 = TABLE_H - TOP_THICK  # 0.718
    leg_h = leg_z1 - leg_z0
    leg_zc = 0.5 * (leg_z0 + leg_z1)

    for tag, lx, ly in corners:
        create_beveled_box(
            f"Leg_{tag}",
            (LEG_SIZE, LEG_SIZE, leg_h),
            (lx, ly, leg_zc),
            LEG_BEVEL, 3,
            mats["steel"], col, root,
            only_vertical=True,
        )
        # Bottom plastic end-cap plug
        create_beveled_box(
            f"EndCap_{tag}",
            (LEG_SIZE, LEG_SIZE, ENDCAP_H),
            (lx, ly, 0.020 + ENDCAP_H * 0.5),
            0.002, 2,
            mats["rubber"], col, root,
            only_vertical=False,
        )
        # Chrome threaded leveling stem
        create_cylinder(
            f"Stem_{tag}",
            STEM_R, STEM_Z0, STEM_Z1, (lx, ly),
            20, 0.0005,
            mats["chrome"], col, root,
        )
        # Matte black rubber leveling foot resting flush on Z = 0.000
        create_cylinder(
            f"Foot_{tag}",
            FOOT_PAD_R, 0.000, FOOT_PAD_H, (lx, ly),
            28, 0.002,
            mats["rubber"], col, root,
        )

    # 3. Upper steel apron frame
    span_x = INNER_X * 2.0  # 1.002
    span_y = INNER_Y * 2.0  # 0.452
    create_beveled_box("Apron_Front", (span_x, APRON_T, APRON_H), (0.0, -LEG_Y, APRON_ZC), 0.002, 2, mats["steel"], col, root)
    create_beveled_box("Apron_Rear",  (span_x, APRON_T, APRON_H), (0.0,  LEG_Y, APRON_ZC), 0.002, 2, mats["steel"], col, root)
    create_beveled_box("Apron_Left",  (APRON_T, span_y, APRON_H), (-LEG_X, 0.0, APRON_ZC), 0.002, 2, mats["steel"], col, root)
    create_beveled_box("Apron_Right", (APRON_T, span_y, APRON_H), ( LEG_X, 0.0, APRON_ZC), 0.002, 2, mats["steel"], col, root)

    # 4. Corner mounting brackets + chrome screw heads under tabletop
    for tag, lx, ly in corners:
        bx = math.copysign(0.485, lx)
        by = math.copysign(0.210, ly)
        create_beveled_box(
            f"Bracket_{tag}",
            (0.036, 0.036, 0.006),
            (bx, by, 0.715),
            0.001, 2,
            mats["steel"], col, root,
        )
        mesh_s = bpy.data.meshes.new(f"Screw_{tag}")
        screw = bpy.data.objects.new(f"Screw_{tag}", mesh_s)
        link_to_collection(screw, col)
        screw.location = Vector((bx, by, 0.7115))
        screw.parent = root
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.0045, radius2=0.0025, depth=0.003)
        bm.to_mesh(mesh_s)
        bm.free()
        screw.data.materials.append(mats["chrome"])
        for p in screw.data.polygons:
            p.use_smooth = True

    # 5. Lower stretcher bars (left, right, rear only -> open front for student knees)
    create_beveled_box("Stretcher_Left",  (STRETCHER_SIZE, span_y, STRETCHER_SIZE), (-LEG_X, 0.0, STRETCHER_Z), 0.003, 2, mats["steel"], col, root)
    create_beveled_box("Stretcher_Right", (STRETCHER_SIZE, span_y, STRETCHER_SIZE), ( LEG_X, 0.0, STRETCHER_Z), 0.003, 2, mats["steel"], col, root)
    create_beveled_box("Crossbar_Rear",   (span_x, STRETCHER_SIZE, STRETCHER_SIZE), (0.0,  LEG_Y, STRETCHER_Z), 0.003, 2, mats["steel"], col, root)

    # 6. Under-desk book storage cubby / shelf (zero Z-fighting, flush joints)
    shelf_w = span_x - 2.0 * SIDE_PANEL_T       # 0.978 (cradled cleanly between side panels)
    shelf_d = SHELF_Y1 - SHELF_Y0               # 0.446
    shelf_yc = 0.5 * (SHELF_Y0 + SHELF_Y1)      # 0.008
    shelf_zc = 0.5 * (SHELF_Z0 + SHELF_Z1)      # 0.585

    create_beveled_box(
        "Shelf_Bottom",
        (shelf_w, shelf_d, SHELF_THICK),
        (0.0, shelf_yc, shelf_zc),
        0.002, 2,
        mats["wood"], col, root,
    )

    side_h = 0.112
    side_zc = SHELF_Z0 + side_h * 0.5           # 0.634 (0.578..0.690, tucks into apron)
    side_x = INNER_X - SIDE_PANEL_T * 0.5       # 0.495 (outer face flush at +-0.501)
    create_beveled_box("Shelf_Side_Left",  (SIDE_PANEL_T, 0.440, side_h), (-side_x, 0.005, side_zc), 0.0015, 2, mats["steel"], col, root)
    create_beveled_box("Shelf_Side_Right", (SIDE_PANEL_T, 0.440, side_h), ( side_x, 0.005, side_zc), 0.0015, 2, mats["steel"], col, root)

    # Rear stop panel resting on top of Shelf_Bottom (Z = 0.592..0.682) so no coplanar overlap
    back_h = 0.090
    back_zc = SHELF_Z1 + back_h * 0.5           # 0.637
    create_beveled_box("Shelf_Back", (shelf_w, BACK_PANEL_T, back_h), (0.0, 0.225, back_zc), 0.0015, 2, mats["steel"], col, root)

    # 7. Side backpack / bag hook on right apron
    create_bag_hook(mats["steel"], mats["chrome"], col, root)

    return col, root


# ---------------------------------------------------------------------------
# Studio Lighting, Floor & Camera
# ---------------------------------------------------------------------------
def point_at(obj, target):
    direction = Vector(target) - obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    obj.rotation_euler = rot_quat.to_euler()


def setup_studio():
    col = get_or_create_collection("Studio")

    # Large seamless studio floor disc at Z = 0.000 (works cleanly for 360-degree shots)
    mesh_f = bpy.data.meshes.new("Studio_Floor")
    floor = bpy.data.objects.new("Studio_Floor", mesh_f)
    link_to_collection(floor, col)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=64, radius=48.0)
    bm.to_mesh(mesh_f)
    bm.free()

    mat_floor = bpy.data.materials.new("Studio_Floor_Mat")
    bsdf_f = mat_floor.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.82, 0.83, 0.85, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.90
    bsdf_f.inputs["Specular IOR Level"].default_value = 0.18
    floor.data.materials.append(mat_floor)

    # Soft neutral studio world background matched closely to floor horizon
    world = bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.80, 0.82, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.60

    # 3-point area lighting
    def add_area_light(name, loc, target, energy, color, size, shape='RECTANGLE', size_y=None):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.shape = shape
        ld.size = size
        if shape == 'RECTANGLE' and size_y is not None:
            ld.size_y = size_y
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        link_to_collection(lo, col)
        point_at(lo, target)
        return lo

    # Warm key light (front-right high)
    add_area_light("Light_Key",  (2.8, -2.5, 2.7), (0.0, 0.0, 0.40), 175.0, (1.00, 0.96, 0.90), 2.2, size_y=1.6)
    # Soft cool fill light (front-left)
    add_area_light("Light_Fill", (-3.0, -2.0, 1.8), (0.0, 0.0, 0.40), 95.0,  (0.90, 0.94, 1.00), 2.8, size_y=2.0)
    # Low gentle front bounce so inside of under-desk book cubby reads cleanly
    add_area_light("Light_Cubby", (0.0, -2.4, 0.62), (0.0, 0.15, 0.63), 38.0, (0.96, 0.97, 1.00), 1.8, size_y=0.8)
    # Crisp back rim light (rear-left high) to separate charcoal steel & oak edge
    add_area_light("Light_Rim",  (-1.8,  2.8, 2.5), (0.0, 0.0, 0.45), 135.0, (0.98, 0.99, 1.00), 2.4, size_y=1.2)
    # Gentle overhead fill so tabletop pen groove & grain read cleanly
    add_area_light("Light_Top",  (0.2,  -0.3, 3.2), (0.0, 0.0, 0.72), 20.0,  (1.00, 0.98, 0.95), 2.2, size_y=1.4)

    # Main camera
    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 45.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("Studio_Camera", cam_data)
    cam_obj.location = Vector((1.55, -1.65, 1.15))
    link_to_collection(cam_obj, col)
    point_at(cam_obj, (0.0, 0.0, 0.39))
    bpy.context.scene.camera = cam_obj

    return col, cam_obj


# ---------------------------------------------------------------------------
# Export & Render
# ---------------------------------------------------------------------------
def select_table_meshes(table_col):
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in table_col.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    return objs


def export_models(table_col):
    objs = select_table_meshes(table_col)
    print(f"[EXPORT] Exporting {len(objs)} mesh objects from SchoolTable collection...")

    # GLB
    glb_path = os.path.join(OUT_DIR, "school_table.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_apply=True,
        export_materials='EXPORT',
        export_lights=False,
        export_cameras=False,
        export_yup=True,
    )
    print(f"[EXPORT] Saved {glb_path}")

    # USDZ (macOS Quick Look native 3D file)
    usdz_path = os.path.join(OUT_DIR, "school_table.usdz")
    bpy.ops.wm.usd_export(
        filepath=usdz_path,
        selected_objects_only=True,
        export_materials=True,
        export_textures_mode='NEW',
        overwrite_textures=True,
        export_lights=False,
        export_cameras=False,
        export_uvmaps=True,
        export_normals=True,
    )
    print(f"[EXPORT] Saved {usdz_path}")

    # OBJ + MTL
    obj_path = os.path.join(OUT_DIR, "school_table.obj")
    bpy.ops.wm.obj_export(
        filepath=obj_path,
        export_selected_objects=True,
        export_materials=True,
        export_uv=True,
        export_normals=True,
        export_pbr_extensions=False,
    )
    print(f"[EXPORT] Saved {obj_path}")

    # STL (3D printing / CAD)
    stl_path = os.path.join(OUT_DIR, "school_table.stl")
    bpy.ops.wm.stl_export(
        filepath=stl_path,
        export_selected_objects=True,
    )
    print(f"[EXPORT] Saved {stl_path}")


def configure_cycles():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4

    # Try Metal GPU on Apple Silicon
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        gpu_found = False
        for d in prefs.devices:
            if d.type == 'METAL':
                d.use = True
                gpu_found = True
            else:
                d.use = False
        if gpu_found:
            scene.cycles.device = 'GPU'
            print("[RENDER] Using Cycles METAL GPU")
        else:
            scene.cycles.device = 'CPU'
            print("[RENDER] METAL GPU not found, falling back to CPU")
    except Exception as exc:
        scene.cycles.device = 'CPU'
        print(f"[RENDER] GPU setup failed ({exc}), using CPU")

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'

    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        scene.view_settings.look = 'None'
    scene.view_settings.exposure = -0.15


def render_views(cam_obj):
    os.makedirs(RENDER_DIR, exist_ok=True)
    scene = bpy.context.scene

    views = [
        ("hero_3quarter.png",   (1.55, -1.65, 1.15), (0.0, 0.0, 0.39), 42.0),
        ("front_elevation.png", (0.00, -2.20, 0.50), (0.0, 0.0, 0.38), 45.0),
        ("rear_3quarter.png",   (-1.55, 1.65, 1.08), (0.0, 0.0, 0.39), 42.0),
    ]
    for fname, loc, target, lens in views:
        cam_obj.location = Vector(loc)
        cam_obj.data.lens = lens
        point_at(cam_obj, target)
        out_path = os.path.join(RENDER_DIR, fname)
        scene.render.filepath = out_path
        print(f"[RENDER] Rendering {fname}...")
        bpy.ops.render.render(write_still=True)
        print(f"[RENDER] Saved {out_path}")

    # Restore hero camera as default in saved .blend
    cam_obj.location = Vector(views[0][1])
    cam_obj.data.lens = views[0][3]
    point_at(cam_obj, views[0][2])


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)

    clear_scene()

    print("[TEX] Generating procedural honey-oak textures...")
    oak_a, oak_r = generate_oak_textures(TEX_DIR, size=1024)

    print("[MAT] Building PBR materials...")
    mats = build_materials(oak_a, oak_r)

    print("[GEO] Building 3D school table geometry...")
    table_col, _ = build_school_table(mats)

    print("[STUDIO] Setting up studio floor, lights & camera...")
    _, cam_obj = setup_studio()

    # Export clean 3D formats (only SchoolTable meshes)
    export_models(table_col)

    # Configure Cycles and render preview images
    configure_cycles()
    render_views(cam_obj)

    # Pack textures & save .blend file
    bpy.ops.file.pack_all()
    blend_path = os.path.join(OUT_DIR, "school_table.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[BLEND] Saved {blend_path}")
    print("[DONE] School table build complete.")


if __name__ == "__main__":
    main()
