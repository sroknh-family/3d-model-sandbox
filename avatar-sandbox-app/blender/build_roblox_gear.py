"""
Roblox UGC & R15 Gear Builder (12 GLBs on exact 22-bone SharedRig).
Art direction: Iconic beveled blocky Roblox R15 / UGC silhouettes with glossy-satin
SmoothPlastic shading (roughness=0.34, spec=0.45, coat=0.14), ZERO noise textures,
crisp low-poly bevels (segments=2), every GLB strictly <= 120,000 bytes, 0 animations.

Exact Roblox R15 Coordinate Spec (Blender Z-up, front -Y, feet flush at Z = 0.000):
  - Head: rounded vertical cylinder r=0.118, Z=0.778..1.006, bevel/dome~=0.032, ctr=(0,0,0.892)
          front surface y = -sqrt(max(0, 0.118^2 - x^2)) (-0.118 at x=0)
  - Torso: W=0.256, D=0.148, bevel=0.016, pelvis Z=0.430..0.512, torso Z=0.506..0.728
  - Arms: W=0.098, D=0.106, bevel=0.013 centered around x=+-0.178 tapering outward
  - Legs: W=0.118, D=0.136, bevel=0.014 centered at x=+-0.064
          thighs Z=0.235..0.434, shins Z=0.060..0.240, feet Z=0.000..0.065
  - Tail anchor: TAIL_OPENING_CTR = (0.0, 0.102, 0.448)

Exports (12 GLBs):
  1.  public/avatars/hair/hair_roblox_bacon.glb
  2.  public/avatars/hair/hair_roblox_messy.glb
  3.  public/avatars/hair/hair_roblox_twin.glb
  4.  public/avatars/hat/hat_roblox_dominus.glb
  5.  public/avatars/hat/hat_roblox_valk.glb
  6.  public/avatars/hat/hat_roblox_cap.glb
  7.  public/avatars/glasses/glasses_roblox_shades.glb
  8.  public/avatars/face/face_roblox_wink.glb         (mesh name starts with face_)
  9.  public/avatars/clothes/shirt_roblox_hoodie.glb   (M_ShirtWhite)
  10. public/avatars/clothes/shirt_roblox_uniform.glb  (M_ShirtWhite)
  11. public/avatars/clothes/pants_roblox_cargo.glb    (M_PantsNavy, M_PantsWaist + tail hole)
  12. public/avatars/shoes/shoes_roblox_kicks.glb      (min Z == 0.000)
"""

import math
import os
import sys

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler

from cartoon_rig_core import (
    SHARED_BONES,
    create_shared_rig,
    bind_rigid,
    bind_multi,
    export_glb,
    srgb_hex,
    TAIL_OPENING_CTR,
    PUBLIC_AVATARS,
    HAIR_DIR,
    HAT_DIR,
    GLASSES_DIR,
    FACE_DIR,
    CLOTHES_DIR,
    SHOES_DIR,
)

# Exact Roblox R15 coordinate constants
HEAD_CTR = (0.0, 0.0, 0.892)
HEAD_R = 0.118
HEAD_Z_BOT = 0.778
HEAD_Z_TOP = 1.006
HEAD_BEVEL = 0.032

TAIL_CTR = TAIL_OPENING_CTR  # (0.0, 0.102, 0.448)

# Bevel quality tuned for crisp SmoothPlastic highlights & <= 120 KB GLB budget
BEVEL_SEGS = 2


# ---------------------------------------------------------------------------
# SmoothPlastic Materials (ZERO noise textures, exact tint targets preserved)
# ---------------------------------------------------------------------------
def make_plastic_mat(name, hex_color, roughness=0.34, spec=0.45, coat=0.14,
                     metallic=0.0, emission_hex=None, emission_strength=0.0):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_hex(hex_color), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.22
    if emission_hex is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*srgb_hex(emission_hex), 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


def build_materials():
    return {
        # Exact runtime tint target names!
        "shirt_white":     make_plastic_mat("M_ShirtWhite", "#FAFBFD"),
        "pants_navy":      make_plastic_mat("M_PantsNavy", "#294170"),
        "pants_waist":     make_plastic_mat("M_PantsWaist", "#1B2C4F"),
        # Hair palettes
        "bacon_main":      make_plastic_mat("M_HairBacon", "#7A482F"),
        "bacon_hi":        make_plastic_mat("M_HairBaconHi", "#9A5B3C"),
        "bacon_dk":        make_plastic_mat("M_HairBaconDk", "#58301E"),
        "messy_main":      make_plastic_mat("M_HairMessy", "#1B2133"),
        "messy_hi":        make_plastic_mat("M_HairMessyHi", "#2F3D5E"),
        "lavender":        make_plastic_mat("M_HairLavender", "#B69CFF"),
        "mint":            make_plastic_mat("M_HairMint", "#8CEAD8"),
        "pearl":           make_plastic_mat("M_PearlWhite", "#F8FAFF"),
        # Hat palettes
        "obsidian":        make_plastic_mat("M_DominusObsidian", "#191C26"),
        "obsidian_in":     make_plastic_mat("M_DominusInner", "#0E1017", roughness=0.52, coat=0.04),
        "gold_trim":       make_plastic_mat("M_RobloxGold", "#F5C542", roughness=0.24, spec=0.68, coat=0.20, metallic=0.68),
        "gold_bright":     make_plastic_mat("M_ValkGold", "#FFD166", roughness=0.22, spec=0.72, coat=0.22, metallic=0.72),
        "cyan_glow":       make_plastic_mat("M_DominusCyan", "#3CE8FF", roughness=0.18, spec=0.72, coat=0.28,
                                            emission_hex="#3CE8FF", emission_strength=1.5),
        "valk_violet":     make_plastic_mat("M_ValkViolet", "#5E35B1"),
        "valk_violet_dk":  make_plastic_mat("M_ValkVioletDk", "#40217F"),
        "valk_white":      make_plastic_mat("M_ValkWhite", "#F8FAFF"),
        "cap_red":         make_plastic_mat("M_CapRed", "#E53935"),
        "cap_white":       make_plastic_mat("M_CapWhite", "#FAFBFD"),
        "cap_under":       make_plastic_mat("M_CapUnder", "#262B36"),
        # Shades & Face decals
        "shades_black":    make_plastic_mat("M_ShadesBlack", "#14161E", roughness=0.18, spec=0.72, coat=0.36),
        "shades_frame":    make_plastic_mat("M_ShadesFrame", "#252936", roughness=0.26, spec=0.55, coat=0.22),
        "shades_shine":    make_plastic_mat("M_ShadesShine", "#FFFFFF", roughness=0.10, spec=0.80, coat=0.40),
        "blush":           make_plastic_mat("M_FaceBlush", "#FF8DA8"),
        "coral":           make_plastic_mat("M_BloxCoral", "#FF667A"),
        "cyan":            make_plastic_mat("M_BloxCyan", "#2ED8F0"),
        "gold_flat":       make_plastic_mat("M_BloxGold", "#FFD166", roughness=0.26, spec=0.62, coat=0.20, metallic=0.45),
        # Hoodie / Uniform / Cargo / Kicks accents
        "hoodie_trim":     make_plastic_mat("M_HoodieTrim", "#DCE2EE"),
        "hoodie_string":   make_plastic_mat("M_HoodieString", "#FFFFFF"),
        "uniform_shirt":   make_plastic_mat("M_UniformShirt", "#FFFFFF"),
        "uniform_navy":    make_plastic_mat("M_UniformNavy", "#1E2D52"),
        "uniform_tie":     make_plastic_mat("M_UniformTie", "#F05D6F"),
        "kicks_white":     make_plastic_mat("M_KicksWhite", "#FAFBFD"),
        "kicks_sole":      make_plastic_mat("M_KicksSole", "#DFE5EE"),
        "cargo_strap":     make_plastic_mat("M_CargoStrap", "#141D33"),
    }


# ---------------------------------------------------------------------------
# Scene & Math Helpers
# ---------------------------------------------------------------------------
def _get_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _fresh_scene(col_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = _get_col(col_name)
    arm = create_shared_rig("SharedRig", col)
    mats = build_materials()
    return arm, col, mats


def _smooth_and_mat(obj, mat, smooth=True):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = smooth


def _join(objs, target_name, col):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    out = bpy.context.view_layer.objects.active
    out.name = target_name
    out.data.name = f"{target_name}_Mesh"
    _link(out, col)
    return out


def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def rbx_face_y(x, r=HEAD_R):
    """Exact front (-Y) surface of the Roblox R15 cylinder head."""
    return -math.sqrt(max(0.0, r * r - x * x))


# ---------------------------------------------------------------------------
# Crisp Beveled Blocky Roblox Primitives
# ---------------------------------------------------------------------------
def make_bevel_box(name, center, size, bevel, mat, col, rot_xyz=(0, 0, 0),
                   segs=BEVEL_SEGS, flatten_bottom_z=None, smooth=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=segs,
            affect='EDGES', clamp_overlap=True,
        )
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center)
    for v in bm.verts:
        p = rot_m @ v.co + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat, smooth=smooth)
    return obj


def make_bevel_cylinder(name, center, radius, height, segs, bevel, mat, col,
                        rot_xyz=(0, 0, 0), bevel_segs=1, cap_ends=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=height,
    )
    if bevel > 0.0 and cap_ends:
        # Bevel top & bottom rim edges only for crisp low-poly Roblox cylinders
        rim_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if rim_edges:
            bmesh.ops.bevel(
                bm, geom=rim_edges, offset=bevel, segments=bevel_segs,
                affect='EDGES', clamp_overlap=True,
            )
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def make_tapered_slab(name, pts_wh, mat, col, bevel=0.0, bevel_segs=1):
    """
    Build a crisp beveled blocky hair spike / wing feather / hood ribbon along
    a list of cross-sections [(Vector(x,y,z), width, thick, Vector(right_axis))],
    with optional end tapering.
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    n = len(pts_wh)
    rings = []
    for i, item in enumerate(pts_wh):
        p = Vector(item[0])
        w = item[1]
        t = item[2]
        if len(item) > 3 and item[3] is not None:
            right = Vector(item[3]).normalized()
        else:
            right = Vector((1, 0, 0))
        if i == 0:
            tang = (Vector(pts_wh[1][0]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts_wh[-2][0])).normalized()
        else:
            tang = (Vector(pts_wh[i + 1][0]) - Vector(pts_wh[i - 1][0])).normalized()
        if tang.length < 1e-5:
            tang = Vector((0, 0, -1))
        out = tang.cross(right)
        if out.length < 1e-4:
            out = Vector((0, 1, 0))
        out.normalize()
        right = out.cross(tang).normalized()
        hw, ht = w * 0.5, t * 0.5
        rings.append([
            bm.verts.new(p - right * hw - out * ht),
            bm.verts.new(p + right * hw - out * ht),
            bm.verts.new(p + right * hw + out * ht),
            bm.verts.new(p - right * hw + out * ht),
        ])
    for i in range(n - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(4):
            sn = (s + 1) % 4
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=bevel_segs,
            affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def make_bevel_poly(name, pts_2d, thickness, mat, col, center_xyz=(0, 0, 0),
                    rot_xyz=(0, 0, 0), bevel=0.0, bevel_segs=1,
                    cyl_project_offset=None, cyl_r=HEAD_R):
    """Extrude a 2D (x, z) polygon along Y, optionally projecting onto the Roblox cylinder head."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center_xyz)
    n = len(pts_2d)

    def place(px, py, pz):
        p = rot_m @ Vector((px, py, pz)) + ctr
        if cyl_project_offset is not None:
            # Wrap smoothly around the vertical cylinder face
            p.y = rbx_face_y(p.x, cyl_r) + cyl_project_offset + py
        return p

    front_vs = [bm.verts.new(place(px, -thickness * 0.5, pz)) for (px, pz) in pts_2d]
    back_vs = [bm.verts.new(place(px, thickness * 0.5, pz)) for (px, pz) in pts_2d]
    bm.faces.new(list(reversed(front_vs)))
    bm.faces.new(back_vs)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front_vs[i], front_vs[j], back_vs[j], back_vs[i]))
    if bevel > 0.0:
        f_edges = [e for e in bm.edges if all(v in front_vs for v in e.verts)]
        bmesh.ops.bevel(bm, geom=f_edges, offset=bevel, segments=bevel_segs,
                        affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _star_2d(num_pts, r_outer, r_inner, rot_offset=math.pi / 2):
    pts = []
    for i in range(num_pts * 2):
        a = rot_offset + i * (math.pi / num_pts)
        r = r_outer if (i % 2 == 0) else r_inner
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _heart_2d(scale=0.017, segs=12):
    pts = []
    for i in range(segs):
        t = (i / float(segs)) * 2.0 * math.pi
        x = 16.0 * (math.sin(t) ** 3)
        z = (13.0 * math.cos(t) - 5.0 * math.cos(2.0 * t)
             - 2.0 * math.cos(3.0 * t) - math.cos(4.0 * t))
        pts.append((x * scale / 16.0, (z + 1.8) * scale / 16.0))
    return pts


def make_head_cap(name, mat, col, r_outer=0.129, z_front=0.946, z_side=0.885,
                  z_back=0.822, z_top=1.026, u_segs=20, crown_rings=4, lip_r=0.116):
    """Chunky beveled rounded-cylinder hair cap hugging the R15 cylinder head."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    def rim_z(theta):
        sy = math.sin(theta)
        if sy < 0.0:
            t = _smoothstep(0.0, 0.80, -sy)
            return z_side * (1.0 - t) + z_front * t
        t = _smoothstep(0.0, 0.85, sy)
        return z_side * (1.0 - t) + z_back * t

    top_v = bm.verts.new((0.0, 0.0, z_top))
    rings = []
    # Top dome bevel rings down to shoulder
    for ir in range(1, crown_rings + 1):
        u = ir / float(crown_rings)
        a_dome = u * (math.pi * 0.5)
        r_ring = r_outer * (0.28 + 0.72 * math.sin(a_dome))
        z_ring_base = (z_top - 0.044) + 0.044 * math.cos(a_dome)
        ring = []
        for iu in range(u_segs):
            th = (iu / float(u_segs)) * 2.0 * math.pi
            rz = rim_z(th)
            z = max(rz + 0.008, z_ring_base) if ir == crown_rings else max(rz + 0.022, z_ring_base)
            ring.append(bm.verts.new((r_ring * math.cos(th), r_ring * math.sin(th), z)))
        rings.append(ring)

    # Vertical cylinder skirt down to rim_z + tucked bottom lip
    skirt_ring = []
    lip_ring = []
    for iu in range(u_segs):
        th = (iu / float(u_segs)) * 2.0 * math.pi
        ca, sa = math.cos(th), math.sin(th)
        rz = rim_z(th)
        skirt_ring.append(bm.verts.new((r_outer * ca, r_outer * sa, rz)))
        lip_ring.append(bm.verts.new((lip_r * ca, lip_r * sa, rz + 0.006)))
    rings.extend([skirt_ring, lip_ring])

    for iu in range(u_segs):
        j = (iu + 1) % u_segs
        bm.faces.new((top_v, rings[0][iu], rings[0][j]))
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            j = (iu + 1) % u_segs
            bm.faces.new((ra[iu], rb[iu], rb[j], ra[j]))
    bot_c = bm.verts.new((0.0, 0.0, 0.905))
    for iu in range(u_segs):
        j = (iu + 1) % u_segs
        bm.faces.new((bot_c, rings[-1][j], rings[-1][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _make_torus_ring(name, center, r_maj, r_min, u_seg, v_seg, mat, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix()
    ctr = Vector(center)
    rings = []
    for iu in range(u_seg):
        u = (iu / float(u_seg)) * 2.0 * math.pi
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for iv in range(v_seg):
            v = (iv / float(v_seg)) * 2.0 * math.pi
            cv, sv = math.cos(v), math.sin(v)
            p = Vector(((r_maj + r_min * cv) * cu, r_min * sv, (r_maj + r_min * cv) * su))
            ring.append(bm.verts.new(rot_m @ p + ctr))
        rings.append(ring)
    for iu in range(u_seg):
        iun = (iu + 1) % u_seg
        for iv in range(v_seg):
            ivn = (iv + 1) % v_seg
            bm.faces.new((rings[iu][iv], rings[iun][iv], rings[iun][ivn], rings[iu][ivn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def _enforce_front_hair_clearance(obj, min_z=0.938, front_y=-0.075, half_x=0.095):
    """Guarantee front bangs/spikes never dip below z=0.938 over the eyes."""
    for v in obj.data.vertices:
        if v.co.y < front_y and abs(v.co.x) < half_x and v.co.z < min_z:
            v.co.z = min_z
    obj.data.update()


def _torso_weight_fn(blend_low=0.555, blend_high=0.630):
    def _w(p):
        if p.z >= 0.718:
            return {"Neck": 0.25, "Chest": 0.75}
        c = _smoothstep(blend_low, blend_high, p.z)
        return {"Chest": c, "Spine": 1.0 - c}
    return _w


def _upper_arm_block(name, side, sx, mat, col, w=0.112, d=0.120, bevel=0.013,
                     z_top=0.716, z_bot=0.562, x_top=0.178, x_bot=0.194):
    """Blocky R15 sleeve matching UpperArm.L/R exact slope."""
    mid_z = 0.5 * (z_top + z_bot)
    mid_x = sx * 0.5 * (x_top + x_bot)
    h = z_top - z_bot
    dx = sx * (x_bot - x_top)
    tilt_y = math.atan2(-dx, h)
    obj = make_bevel_box(
        name, (mid_x, 0.0, mid_z), (w, d, h), bevel, mat, col,
        rot_xyz=(0.0, tilt_y, 0.0), segs=BEVEL_SEGS,
    )
    return obj


def _sleeve_weight_fn(side):
    def _w(p):
        ax = abs(p.x)
        if ax <= 0.130:
            u = _smoothstep(0.114, 0.130, ax)
            return {f"UpperArm.{side}": 0.35 + 0.65 * u, "Chest": 0.65 * (1.0 - u)}
        return {f"UpperArm.{side}": 1.0}
    return _w


# ===========================================================================
# 1. HAIR: Iconic Roblox Bacon Hair (Pal Hair) -> hair_roblox_bacon.glb
# ===========================================================================
def build_hair_roblox_bacon():
    arm, col, mats = _fresh_scene("HairRobloxBacon")
    main_m = mats["bacon_main"]
    hi_m = mats["bacon_hi"]
    dk_m = mats["bacon_dk"]

    parts = []
    # Core blocky-rounded crown cap hugging r=0.118 cylinder
    parts.append(make_head_cap(
        "bc_cap", dk_m, col, r_outer=0.128,
        z_front=0.946, z_side=0.888, z_back=0.822, z_top=1.024,
        u_segs=18, crown_rings=3, lip_r=0.116,
    ))

    # Helper for wavy flat-beveled "bacon strip" spikes radiating off the crown
    def bacon_strip(name, theta_deg, z_start, len_out, drop_z, width, thick, wave_amp,
                    mat, tilt_deg=0.0, z_floor=None, x_push=0.0):
        th = math.radians(theta_deg)
        rad = Vector((math.cos(th), math.sin(th), 0.0))
        tan = Vector((-math.sin(th), math.cos(th), 0.0))
        pts = []
        steps = 4
        for i in range(steps + 1):
            t = i / float(steps)
            r_cur = 0.068 + (0.066 + len_out) * (t ** 0.85)
            # Iconic wavy S-curve along bacon strips
            wave = math.sin(t * math.pi * 1.45) * wave_amp
            z_cur = z_start - drop_z * (t ** 1.35) + math.sin(t * math.pi) * 0.014
            if z_floor is not None and z_cur < z_floor:
                z_cur = z_floor
            p = rad * (r_cur + wave * 0.35) + tan * (wave * 0.75 + x_push * t) + Vector((0, 0, z_cur))
            # Blunt tapered tip (classic Roblox blocky wedge)
            w_cur = width * (1.0 - 0.62 * (t ** 1.5))
            t_cur = thick * (1.0 - 0.55 * (t ** 1.5))
            tilt = math.radians(tilt_deg)
            right = (tan * math.cos(tilt) + Vector((0, 0, 1)) * math.sin(tilt)).normalized()
            pts.append((p, max(0.010, w_cur), max(0.008, t_cur), right))
        return make_tapered_slab(name, pts, mat, col, bevel=0.003, bevel_segs=1)

    # Crown top swept chunky layered bacon ribbons
    top_specs = [
        ("bc_top_0", -90, 1.036, 0.032, 0.068, 0.056, 0.034,  0.010, main_m,  0, 0.946),
        ("bc_top_1", -52, 1.034, 0.044, 0.072, 0.058, 0.034, -0.012, hi_m,   14, 0.946),
        ("bc_top_2", -128, 1.032, 0.044, 0.070, 0.058, 0.034,  0.012, hi_m, -14, 0.946),
        ("bc_top_3", -22, 1.028, 0.048, 0.088, 0.060, 0.036,  0.010, main_m, 16, 0.910),
        ("bc_top_4", -158, 1.028, 0.048, 0.088, 0.060, 0.036, -0.010, main_m,-16, 0.910),
    ]
    for s in top_specs:
        parts.append(bacon_strip(*s))

    # Front spiky bangs — STRICTLY z >= 0.938!
    front_specs = [
        ("bc_fr_c",  -90, 1.018, 0.022, 0.068, 0.056, 0.028,  0.006, hi_m,    4, 0.944),
        ("bc_fr_l1", -68, 1.016, 0.026, 0.070, 0.052, 0.028, -0.008, main_m, -8, 0.942),
        ("bc_fr_r1", -112, 1.016, 0.026, 0.070, 0.052, 0.028,  0.008, main_m, 8, 0.942),
        ("bc_fr_l2", -42, 1.010, 0.036, 0.095, 0.054, 0.030,  0.009, hi_m,   -6, 0.905),
        ("bc_fr_r2", -138, 1.010, 0.036, 0.095, 0.054, 0.030, -0.009, hi_m,   6, 0.905),
    ]
    for s in front_specs:
        parts.append(bacon_strip(*s))

    # Side & Back thick wavy bacon layers (sweeping out boldly for iconic Pal Hair silhouette!)
    side_back_specs = [
        ("bc_sl_1",  -8, 1.008, 0.054, 0.132, 0.066, 0.034,  0.012, main_m,  8, 0.858),
        ("bc_sl_2",  24, 1.006, 0.058, 0.155, 0.070, 0.036, -0.013, hi_m,   10, 0.835),
        ("bc_sl_3",  56, 1.006, 0.054, 0.172, 0.074, 0.036,  0.011, main_m,  6, 0.818),
        ("bc_bk_c",  90, 1.010, 0.052, 0.184, 0.082, 0.038,  0.006, main_m,  0, 0.808),
        ("bc_bk_l", 124, 1.006, 0.054, 0.172, 0.074, 0.036, -0.011, main_m, -6, 0.818),
        ("bc_sr_3", 156, 1.006, 0.058, 0.155, 0.070, 0.036,  0.013, hi_m,  -10, 0.835),
        ("bc_sr_2", 188, 1.008, 0.054, 0.132, 0.066, 0.034, -0.012, main_m, -8, 0.858),
    ]
    for s in side_back_specs:
        parts.append(bacon_strip(*s))

    # Dramatic top center parting volume crest ridges
    parts.append(make_bevel_box(
        "bc_ridge_l", (0.044, 0.006, 1.032), (0.078, 0.158, 0.038),
        0.012, hi_m, col, rot_xyz=(0.06, 0.24, -0.10), segs=BEVEL_SEGS,
    ))
    parts.append(make_bevel_box(
        "bc_ridge_r", (-0.044, 0.006, 1.032), (0.078, 0.158, 0.038),
        0.012, main_m, col, rot_xyz=(0.06, -0.24, 0.10), segs=BEVEL_SEGS,
    ))

    for p in parts:
        _enforce_front_hair_clearance(p, min_z=0.938)
        bind_rigid(p, arm, "Head")
    out = _join(parts, "hair_roblox_bacon", col)
    _enforce_front_hair_clearance(out, min_z=0.938)
    export_glb(col, os.path.join(HAIR_DIR, "hair_roblox_bacon.glb"), with_animations=False)


# ===========================================================================
# 2. HAIR: Trendy Messy UGC Fluffy Hair -> hair_roblox_messy.glb
# ===========================================================================
def build_hair_roblox_messy():
    arm, col, mats = _fresh_scene("HairRobloxMessy")
    main_m = mats["messy_main"]
    hi_m = mats["messy_hi"]

    parts = []
    parts.append(make_head_cap(
        "ms_cap", main_m, col, r_outer=0.130,
        z_front=0.946, z_side=0.880, z_back=0.818, z_top=1.030,
        u_segs=18, crown_rings=3, lip_r=0.116,
    ))

    # Chunky blocky layered tuft helper (asymmetric flared UGC silhouette!)
    def tuft(name, p0, p1, p2, w0, t0, mat, right_vec=None):
        p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
        if right_vec is None:
            tang = (p2 - p0).normalized()
            radial = Vector((p1.x, p1.y, 0.0))
            if radial.length < 1e-3:
                radial = Vector((1.0, 0.0, 0.0))
            right_vec = radial.cross(tang)
            if right_vec.length < 1e-3:
                right_vec = Vector((1.0, 0.0, 0.0))
        pts = [
            (p0, w0, t0, right_vec),
            (p1, w0 * 0.88, t0 * 0.86, right_vec),
            (p2, w0 * 0.28, t0 * 0.28, right_vec),
        ]
        return make_tapered_slab(name, pts, mat, col, bevel=0.003, bevel_segs=1)

    # Crown fluffy spiky cowlicks (rising boldly up to z ~ 1.095)
    crown_tufts = [
        ("ms_c1", ( 0.00,  0.00, 1.015), ( 0.025, -0.025, 1.072), ( 0.068, -0.055, 1.088), 0.068, 0.036, hi_m,   (0, 1, 0)),
        ("ms_c2", (-0.02,  0.02, 1.012), (-0.058,  0.015, 1.076), (-0.112,  0.028, 1.070), 0.064, 0.034, main_m, (0, 1, 0)),
        ("ms_c3", ( 0.04,  0.03, 1.012), ( 0.095,  0.045, 1.068), ( 0.148,  0.065, 1.052), 0.062, 0.034, main_m, (0, 1, 0)),
        ("ms_c4", (-0.04, -0.02, 1.018), (-0.062, -0.072, 1.066), (-0.098, -0.118, 1.036), 0.058, 0.032, hi_m,   (1, 0, 0)),
        ("ms_c5", ( 0.00,  0.04, 1.015), ( 0.005,  0.095, 1.070), ( 0.018,  0.148, 1.046), 0.070, 0.036, main_m, (1, 0, 0)),
        ("ms_c6", ( 0.05, -0.02, 1.018), ( 0.085, -0.068, 1.058), ( 0.125, -0.105, 1.018), 0.056, 0.030, hi_m,   (1, 0, 0)),
    ]
    for args in crown_tufts:
        parts.append(tuft(*args))

    # Front swept chunky bangs — strictly z >= 0.938!
    bangs = [
        ("ms_b1", (-0.015, -0.085, 1.022), (-0.012, -0.138, 0.985), ( 0.012, -0.148, 0.946), 0.064, 0.032, hi_m,   (1, 0, 0)),
        ("ms_b2", ( 0.042, -0.078, 1.020), ( 0.065, -0.126, 0.982), ( 0.076, -0.132, 0.944), 0.056, 0.030, main_m, (1, 0, 0)),
        ("ms_b3", (-0.058, -0.072, 1.020), (-0.082, -0.116, 0.980), (-0.092, -0.118, 0.944), 0.056, 0.030, main_m, (1, 0, 0)),
    ]
    for args in bangs:
        parts.append(tuft(*args))

    # Outward-flared messy side tufts (framing cheeks without clipping!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(tuft(
            f"ms_sf_{tag}", (sx * 0.095, -0.055, 0.988), (sx * 0.148, -0.072, 0.935),
            (sx * 0.168, -0.080, 0.878), 0.054, 0.028, main_m, (0, 1, 0),
        ))
        parts.append(tuft(
            f"ms_sm_{tag}", (sx * 0.105,  0.005, 0.982), (sx * 0.168,  0.015, 0.922),
            (sx * 0.188,  0.028, 0.865), 0.060, 0.032, hi_m if sx > 0 else main_m, (0, 1, 0),
        ))
        parts.append(tuft(
            f"ms_sb_{tag}", (sx * 0.095,  0.068, 0.975), (sx * 0.148,  0.115, 0.905),
            (sx * 0.162,  0.148, 0.835), 0.062, 0.032, main_m, (1, 0, 0),
        ))

    # Thick layered back volume tufts down to nape
    back_tufts = [
        ("ms_bk1", ( 0.00,  0.095, 0.978), ( 0.00,  0.162, 0.902), ( 0.00,  0.178, 0.808), 0.076, 0.034, main_m, (1, 0, 0)),
        ("ms_bk2", ( 0.06,  0.088, 0.968), ( 0.098, 0.148, 0.892), ( 0.105, 0.156, 0.812), 0.064, 0.032, hi_m,   (1, 0, 0)),
        ("ms_bk3", (-0.06,  0.088, 0.968), (-0.098, 0.148, 0.892), (-0.105, 0.156, 0.812), 0.064, 0.032, hi_m,   (1, 0, 0)),
        ("ms_bk4", ( 0.00,  0.085, 1.006), ( 0.015, 0.165, 0.962), ( 0.028, 0.188, 0.895), 0.074, 0.034, main_m, (1, 0, 0)),
    ]
    for args in back_tufts:
        parts.append(tuft(*args))

    # Fluffy crown pillow base block so zero gaps show between spikes
    parts.append(make_bevel_box(
        "ms_puff", (0.0, 0.012, 1.018), (0.215, 0.215, 0.068),
        0.022, main_m, col, segs=BEVEL_SEGS,
    ))

    for p in parts:
        _enforce_front_hair_clearance(p, min_z=0.938)
        bind_rigid(p, arm, "Head")
    out = _join(parts, "hair_roblox_messy", col)
    _enforce_front_hair_clearance(out, min_z=0.938)
    export_glb(col, os.path.join(HAIR_DIR, "hair_roblox_messy.glb"), with_animations=False)


# ===========================================================================
# 3. HAIR: Cute UGC Pastel Twin Buns -> hair_roblox_twin.glb
# ===========================================================================
def build_hair_roblox_twin():
    arm, col, mats = _fresh_scene("HairRobloxTwin")
    lav = mats["lavender"]
    mint = mats["mint"]
    pearl = mats["pearl"]
    gold = mats["gold_flat"]

    parts = []
    # Main rounded-blocky lavender crown cap
    parts.append(make_head_cap(
        "tw_cap", lav, col, r_outer=0.129,
        z_front=0.946, z_side=0.875, z_back=0.822, z_top=1.022,
        u_segs=20, crown_rings=3, lip_r=0.116,
    ))

    # Cute center-parted fluffy crown lobes
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(make_bevel_box(
            f"tw_lobe_{tag}", (sx * 0.056, 0.008, 1.014), (0.126, 0.205, 0.062),
            0.020, lav, col, rot_xyz=(0.04, sx * 0.16, sx * -0.05), segs=BEVEL_SEGS,
        ))

    # Chunky pastel-lavender front bangs (strictly z >= 0.938!)
    parts.append(make_bevel_box(
        "tw_bang_c", (0.0, -0.106, 0.978), (0.088, 0.064, 0.068),
        0.016, lav, col, rot_xyz=(0.18, 0.0, 0.0), segs=BEVEL_SEGS,
    ))
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(make_bevel_box(
            f"tw_bang_{tag}", (sx * 0.064, -0.095, 0.974), (0.068, 0.064, 0.064),
            0.015, mint if sx > 0 else lav, col, rot_xyz=(0.16, sx * 0.14, sx * -0.25), segs=BEVEL_SEGS,
        ))

    # Chunky beveled twin buns + mint/pearl scrunchies + dangling ribbons!
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bun_ctr = (sx * 0.152, 0.014, 1.012)
        bun_mat = lav if sx > 0 else mint
        tie_mat = mint if sx > 0 else lav
        # Plush rounded-beveled twin bun
        parts.append(make_bevel_box(
            f"tw_bun_{tag}", bun_ctr, (0.108, 0.108, 0.108),
            0.036, bun_mat, col, rot_xyz=(0.10, sx * 0.28, sx * 0.12), segs=BEVEL_SEGS,
        ))
        # Cute accent inner swirl band on bun
        parts.append(_make_torus_ring(
            f"tw_tie_{tag}", (sx * 0.114, 0.014, 0.986),
            0.044, 0.014, 14, 6, tie_mat, col, rot_xyz=(0.0, sx * 1.15, 0.0),
        ))
        # Tiny pearl bobble accent + gold star hair clip on front temple
        parts.append(make_bevel_box(
            f"tw_bobble_{tag}", (sx * 0.130, -0.036, 0.986), (0.026, 0.026, 0.026),
            0.008, pearl, col, segs=1,
        ))
        parts.append(make_bevel_poly(
            f"tw_clip_{tag}", _star_2d(4, 0.020, 0.007), 0.010, gold, col,
            center_xyz=(sx * 0.100, -0.090, 0.968),
            rot_xyz=(0.08, 0.0, sx * -0.58), bevel=0.002, bevel_segs=1,
        ))
        # Cute side cheek-framing mint dip-dyed strands (clear of eyes, |x| >= 0.118)
        parts.append(make_tapered_slab(
            f"tw_side_{tag}",
            [
                ((sx * 0.120, -0.048, 0.968), 0.046, 0.028, (0, 1, 0)),
                ((sx * 0.136, -0.056, 0.892), 0.042, 0.026, (0, 1, 0)),
                ((sx * 0.128, -0.048, 0.822), 0.028, 0.018, (0, 1, 0)),
            ],
            mint, col, bevel=0.004, bevel_segs=1,
        ))
        # Short playful braided tail peeking behind each bun
        parts.append(make_tapered_slab(
            f"tw_tail_{tag}",
            [
                ((sx * 0.146, 0.058, 0.962), 0.044, 0.032, (1, 0, 0)),
                ((sx * 0.160, 0.096, 0.885), 0.036, 0.026, (1, 0, 0)),
                ((sx * 0.152, 0.106, 0.818), 0.022, 0.016, (1, 0, 0)),
            ],
            lav if sx < 0 else mint, col, bevel=0.004, bevel_segs=1,
        ))

    # Neat rounded-blocky back hair panel
    parts.append(make_bevel_box(
        "tw_back", (0.0, 0.108, 0.895), (0.205, 0.068, 0.152),
        0.018, lav, col, segs=BEVEL_SEGS,
    ))

    for p in parts:
        _enforce_front_hair_clearance(p, min_z=0.938)
        bind_rigid(p, arm, "Head")
    out = _join(parts, "hair_roblox_twin", col)
    _enforce_front_hair_clearance(out, min_z=0.938)
    export_glb(col, os.path.join(HAIR_DIR, "hair_roblox_twin.glb"), with_animations=False)


# ===========================================================================
# 4. HAT: Iconic Dominus Hood -> hat_roblox_dominus.glb
# ===========================================================================
def build_hat_roblox_dominus():
    arm, col, mats = _fresh_scene("HatRobloxDominus")
    obs = mats["obsidian"]
    obs_in = mats["obsidian_in"]
    gold = mats["gold_trim"]
    cyan = mats["cyan_glow"]

    parts = []

    # Sculpted open-front faceted gothic cowl hood framing the cylinder head!
    # Built as a lofted horseshoe arch wrapping from left cheek -> crown peak -> right cheek
    mesh = bpy.data.meshes.new("dm_hood")
    hood = bpy.data.objects.new("dm_hood", mesh)
    _link(hood, col)
    bm = bmesh.new()

    # Profile stations along Y from front rim (-0.155) to pointed back tail (+0.185)
    # Each station: (y_offset, arch_w, z_top, z_bot, wall_t, brow_dip)
    stations = [
        (-0.152, 0.154, 1.045, 0.785, 0.018,  0.022),  # sharp overhanging front visor peak!
        (-0.100, 0.166, 1.068, 0.778, 0.022,  0.004),  # wide flaring brow
        ( 0.000, 0.172, 1.084, 0.775, 0.022,  0.000),  # deep crown vault
        ( 0.105, 0.156, 1.072, 0.782, 0.022,  0.000),  # back taper
        ( 0.168, 0.104, 1.028, 0.808, 0.018,  0.000),  # pointed cowl cone rear
        ( 0.205, 0.036, 0.962, 0.870, 0.014,  0.000),  # sharp Dominus tail tip
    ]
    n_arch = 12  # 13 verts around horseshoe arch (0=right bot, 6=top peak, 12=left bot)
    outer_rows, inner_rows = [], []
    for y_pos, aw, z_top, z_bot, wt, dip in stations:
        o_row, i_row = [], []
        for k in range(n_arch + 1):
            t = k / float(n_arch)  # 0..1
            a = (1.0 - t) * math.pi  # pi -> 0 (left to right? cos(pi)=-1 -> cos(0)=+1)
            ca, sa = math.cos(a), math.sin(a)
            # Crisp gothic peak at top center (sa near 1)
            peak_mul = (abs(sa) ** 0.72)
            # Slight angular shoulder flare at sides
            x_out = aw * ca * (1.0 + 0.05 * (1.0 - sa))
            z_mid = z_bot + (z_top - z_bot) * peak_mul
            # Pointed downward V brow at very front peak
            if k == n_arch // 2 and dip > 0.0:
                z_mid -= dip * 0.45
                y_cur = y_pos - 0.028
            else:
                y_cur = y_pos + (0.016 * (1.0 - sa) if y_pos < -0.10 else 0.0)
            o_row.append(bm.verts.new((x_out, y_cur, z_mid)))

            # Inner recessed wall
            x_in = max(0.0, abs(x_out) - wt) * (1.0 if x_out >= 0 else -1.0)
            z_in = z_mid - wt * 0.85 * sa
            y_in = y_cur + (0.006 if y_pos < 0 else -0.006)
            i_row.append(bm.verts.new((x_in, y_in, z_in)))
        outer_rows.append(o_row)
        inner_rows.append(i_row)

    for s in range(len(stations) - 1):
        oa, ob = outer_rows[s], outer_rows[s + 1]
        ia, ib = inner_rows[s], inner_rows[s + 1]
        for k in range(n_arch):
            bm.faces.new((oa[k], oa[k + 1], ob[k + 1], ob[k]))
            bm.faces.new((ia[k + 1], ia[k], ib[k], ib[k + 1]))
        # Bottom left/right edges
        bm.faces.new((oa[0], ob[0], ib[0], ia[0]))
        bm.faces.new((ob[-1], oa[-1], ia[-1], ib[-1]))

    # Front rim face & back tip cap
    for k in range(n_arch):
        bm.faces.new((outer_rows[0][k + 1], outer_rows[0][k], inner_rows[0][k], inner_rows[0][k + 1]))
        bm.faces.new((outer_rows[-1][k], outer_rows[-1][k + 1], inner_rows[-1][k + 1], inner_rows[-1][k]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    outer_rim_pts = [v.co.copy() for v in outer_rows[0]]
    inner_rim_pts = [v.co.copy() for v in inner_rows[0]]
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(hood, obs, smooth=True)
    parts.append(hood)

    # Crisp gold front bevel trim framing the ENTIRE open face cowl!
    trim_pts = []
    cyan_pts = []
    for k in range(n_arch + 1):
        v = outer_rim_pts[k]
        trim_pts.append((v + Vector((0.0, -0.006, 0.002)), 0.015, 0.012, Vector((0, 1, 0))))
        vi = inner_rim_pts[k]
        cyan_pts.append((vi + Vector((0.0, 0.002, -0.003)), 0.008, 0.008, Vector((0, 1, 0))))
    parts.append(make_tapered_slab("dm_gold_rim", trim_pts, gold, col, bevel=0.002, bevel_segs=1))
    parts.append(make_tapered_slab("dm_cyan_rim", cyan_pts, cyan, col, bevel=0.001, bevel_segs=1))

    # Central dorsal gold ridge running over the hood spine
    parts.append(make_tapered_slab(
        "dm_spine",
        [
            ((0.0, -0.180, 1.042), 0.016, 0.016, (1, 0, 0)),
            ((0.0, -0.095, 1.078), 0.018, 0.020, (1, 0, 0)),
            ((0.0,  0.010, 1.092), 0.018, 0.020, (1, 0, 0)),
            ((0.0,  0.115, 1.078), 0.016, 0.018, (1, 0, 0)),
            ((0.0,  0.212, 0.962), 0.010, 0.010, (1, 0, 0)),
        ],
        gold, col, bevel=0.002, bevel_segs=1,
    ))

    # Dark inner recessed shadow cowl back-plate tucked cleanly inside curved hood
    parts.append(make_bevel_box(
        "dm_inner_back", (0.0, 0.118, 0.878), (0.198, 0.024, 0.184),
        0.012, obs_in, col, segs=1,
    ))
    # Rear lower hood skirt sealing the back arch cleanly with zero poke-through
    parts.append(make_bevel_box(
        "dm_rear_skirt", (0.0, 0.132, 0.822), (0.252, 0.056, 0.096),
        0.018, obs, col, rot_xyz=(0.18, 0.0, 0.0), segs=BEVEL_SEGS,
    ))

    # Flared blocky gothic collar mantle + twin iconic GOLD collar clasps!
    parts.append(make_bevel_box(
        "dm_collar_bk", (0.0, 0.095, 0.778), (0.295, 0.145, 0.044),
        0.010, obs, col, rot_xyz=(0.14, 0.0, 0.0), segs=BEVEL_SEGS,
    ))
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(make_bevel_box(
            f"dm_collar_{tag}", (sx * 0.132, -0.042, 0.782), (0.090, 0.190, 0.040),
            0.008, obs, col, rot_xyz=(0.10, sx * -0.18, sx * 0.16), segs=BEVEL_SEGS,
        ))
        # Gold trim strip on front collar wing
        parts.append(make_bevel_box(
            f"dm_col_trim_{tag}", (sx * 0.138, -0.132, 0.788), (0.072, 0.016, 0.016),
            0.003, gold, col, rot_xyz=(0.0, 0.0, sx * 0.22), segs=1,
        ))
        # Iconic twin circular gold clasps flanking neck
        parts.append(make_bevel_cylinder(
            f"dm_clasp_{tag}", (sx * 0.108, -0.146, 0.796), 0.025, 0.018, 12, 0.004,
            gold, col, rot_xyz=(math.pi * 0.5, 0.0, sx * -0.26), bevel_segs=1,
        ))
        parts.append(make_bevel_cylinder(
            f"dm_clasp_c_{tag}", (sx * 0.108, -0.155, 0.796), 0.011, 0.008, 8, 0.002,
            cyan, col, rot_xyz=(math.pi * 0.5, 0.0, sx * -0.26), bevel_segs=1,
        ))

    for p in parts:
        bind_rigid(p, arm, "Head")
    _join(parts, "hat_roblox_dominus", col)
    export_glb(col, os.path.join(HAT_DIR, "hat_roblox_dominus.glb"), with_animations=False)


# ===========================================================================
# 5. HAT: Iconic Violet Valkyrie Helm -> hat_roblox_valk.glb
# ===========================================================================
def build_hat_roblox_valk():
    arm, col, mats = _fresh_scene("HatRobloxValk")
    violet = mats["valk_violet"]
    violet_dk = mats["valk_violet_dk"]
    gold = mats["gold_bright"]
    white = mats["valk_white"]

    parts = []
    # Royal violet dome hugging upper cylinder head (clears eyes completely: front z >= 0.942!)
    parts.append(make_head_cap(
        "vk_dome", violet, col, r_outer=0.130,
        z_front=0.952, z_side=0.916, z_back=0.842, z_top=1.038,
        u_segs=20, crown_rings=4, lip_r=0.116,
    ))

    # Crisp metallic gold brow band ringing the helmet base
    parts.append(make_bevel_cylinder(
        "vk_band", (0.0, 0.0, 0.954), 0.136, 0.026, 20, 0.005, gold, col, bevel_segs=1,
    ))

    # Dramatic central gold brow crest spike & V-trim on front
    parts.append(make_tapered_slab(
        "vk_crest",
        [
            ((0.0, -0.134, 0.942), 0.036, 0.018, (1, 0, 0)),
            ((0.0, -0.144, 0.986), 0.026, 0.020, (1, 0, 0)),
            ((0.0, -0.132, 1.044), 0.022, 0.018, (1, 0, 0)),
            ((0.0, -0.072, 1.090), 0.012, 0.014, (1, 0, 0)),
        ],
        gold, col, bevel=0.003, bevel_segs=1,
    ))
    # Rear dorsal ridge continuing over crown
    parts.append(make_tapered_slab(
        "vk_ridge",
        [
            ((0.0, -0.072, 1.052), 0.026, 0.020, (1, 0, 0)),
            ((0.0,  0.020, 1.062), 0.026, 0.022, (1, 0, 0)),
            ((0.0,  0.122, 1.028), 0.024, 0.018, (1, 0, 0)),
            ((0.0,  0.146, 0.922), 0.020, 0.016, (1, 0, 0)),
        ],
        violet_dk, col, bevel=0.003, bevel_segs=1,
    ))

    # Sculpted twin dramatic Valkyrie side wings (gold mount + 4 fuller layered feather blades!)
    feather_specs = [
        # (x_tip, y_tip, z_tip, w_base, mat)
        (0.308,  0.058, 1.148, 0.056, white),
        (0.286,  0.066, 1.084, 0.052, violet),
        (0.252,  0.062, 1.028, 0.048, white),
        (0.214,  0.052, 0.980, 0.040, violet_dk),
    ]
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        # Gold wing-mount boss medallion on temple
        parts.append(make_bevel_cylinder(
            f"vk_mount_{tag}", (sx * 0.136, 0.006, 0.960), 0.032, 0.020, 12, 0.005,
            gold, col, rot_xyz=(0.0, math.pi * 0.5, 0.0), bevel_segs=1,
        ))
        # Sweeping gold wing leading edge spar
        parts.append(make_tapered_slab(
            f"vk_spar_{tag}",
            [
                ((sx * 0.138, 0.002, 0.972), 0.024, 0.018, (0, 1, 0)),
                ((sx * 0.218, 0.024, 1.072), 0.022, 0.015, (0, 1, 0)),
                ((sx * 0.312, 0.052, 1.160), 0.012, 0.010, (0, 1, 0)),
            ],
            gold, col, bevel=0.002, bevel_segs=1,
        ))
        # Layered sculpted feather blades
        for idx, (xt, yt, zt, wb, fmat) in enumerate(feather_specs):
            zb = 0.968 - idx * 0.007
            yb = 0.012 + idx * 0.008
            parts.append(make_tapered_slab(
                f"vk_f{idx}_{tag}",
                [
                    ((sx * 0.136, yb, zb), wb, 0.018, (0, 1, 0)),
                    ((sx * (0.136 + (xt - 0.136) * 0.58), yb + (yt - yb) * 0.55, zb + (zt - zb) * 0.58),
                     wb * 0.94, 0.016, (0, 1, 0)),
                    ((sx * xt, yt, zt), wb * 0.34, 0.010, (0, 1, 0)),
                ],
                fmat, col, bevel=0.003, bevel_segs=1,
            ))

    for p in parts:
        bind_rigid(p, arm, "Head")
    _join(parts, "hat_roblox_valk", col)
    export_glb(col, os.path.join(HAT_DIR, "hat_roblox_valk.glb"), with_animations=False)


# ===========================================================================
# 6. HAT: Classic Red Blox Visor Cap -> hat_roblox_cap.glb
# ===========================================================================
def build_hat_roblox_cap():
    arm, col, mats = _fresh_scene("HatRobloxCap")
    red = mats["cap_red"]
    white = mats["cap_white"]
    under = mats["cap_under"]

    parts = []
    # Main blocky-rounded classic red crown dome sitting cleanly above eyes (z >= 0.946)
    parts.append(make_head_cap(
        "cp_dome", red, col, r_outer=0.129,
        z_front=0.946, z_side=0.932, z_back=0.916, z_top=1.044,
        u_segs=20, crown_rings=4, lip_r=0.116,
    ))

    # Classic Roblox curved forward visor bill (red upper + dark slate underside)
    mesh = bpy.data.meshes.new("cp_bill")
    bill = bpy.data.objects.new("cp_bill", mesh)
    _link(bill, col)
    bm = bmesh.new()
    segs_u = 14
    top_f, top_b, bot_f, bot_b = [], [], [], []
    for i in range(segs_u + 1):
        u = (i / float(segs_u)) * 2.0 - 1.0  # -1..1
        x = u * 0.122
        y_back = -0.095 + 0.058 * (u * u)
        y_front = -0.232 + 0.074 * (u * u)
        z_arch = 0.950 - 0.016 * (u * u)
        z_front_drop = z_arch - 0.012
        top_b.append(bm.verts.new((x, y_back, z_arch + 0.008)))
        top_f.append(bm.verts.new((x, y_front, z_front_drop + 0.006)))
        bot_b.append(bm.verts.new((x, y_back, z_arch - 0.004)))
        bot_f.append(bm.verts.new((x, y_front, z_front_drop - 0.005)))
    for i in range(segs_u):
        bm.faces.new((top_b[i], top_f[i], top_f[i + 1], top_b[i + 1]))
        bm.faces.new((bot_b[i + 1], bot_f[i + 1], bot_f[i], bot_b[i]))
        bm.faces.new((top_f[i], bot_f[i], bot_f[i + 1], top_f[i + 1]))
        bm.faces.new((top_b[i + 1], bot_b[i + 1], bot_b[i], top_b[i]))
    bm.faces.new((top_b[0], bot_b[0], bot_f[0], top_f[0]))
    bm.faces.new((top_b[-1], top_f[-1], bot_f[-1], bot_b[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(bill, red)
    parts.append(bill)

    # Dark underside visor liner (tucked cleanly inside bill bounds)
    parts.append(make_bevel_box(
        "cp_bill_under", (0.0, -0.168, 0.939), (0.172, 0.104, 0.006),
        0.002, under, col, rot_xyz=(0.08, 0.0, 0.0), segs=1,
    ))

    # Top squatcho button & rear strap buckle detail
    parts.append(make_bevel_cylinder(
        "cp_btn", (0.0, 0.002, 1.046), 0.017, 0.012, 10, 0.003, white, col, bevel_segs=1,
    ))
    parts.append(make_bevel_box(
        "cp_strap", (0.0, 0.128, 0.924), (0.098, 0.016, 0.018),
        0.004, white, col, segs=1,
    ))

    # Clean crisp front emblem area (red crown + pure white stylized bold "R"!)
    # Tilted slightly backward to match the cap dome slope
    em_rot = (0.20, 0.0, 0.0)
    parts.append(make_bevel_box(
        "cp_patch", (0.0, -0.124, 0.996), (0.088, 0.018, 0.072),
        0.007, red, col, rot_xyz=em_rot, segs=1,
    ))
    # Subtle crisp white outline border framing top & bottom of front patch? No, pure clean "R" pops WAY better!
    # Stylized geometric classic Roblox "R" centered at x=0, z=0.996, sitting proud at y=-0.136
    r_y = -0.136
    # Left vertical stem
    parts.append(make_bevel_box("cp_r_stem", (-0.018, r_y, 0.996), (0.013, 0.009, 0.048), 0.002, white, col, rot_xyz=em_rot, segs=1))
    # Top horizontal bar of bowl
    parts.append(make_bevel_box("cp_r_top", (0.001, r_y - 0.003, 1.014), (0.036, 0.009, 0.012), 0.002, white, col, rot_xyz=em_rot, segs=1))
    # Middle horizontal bar of bowl
    parts.append(make_bevel_box("cp_r_mid", (0.001, r_y, 0.996), (0.036, 0.009, 0.011), 0.002, white, col, rot_xyz=em_rot, segs=1))
    # Right vertical side of upper bowl
    parts.append(make_bevel_box("cp_r_bowl", (0.016, r_y - 0.002, 1.005), (0.012, 0.009, 0.028), 0.002, white, col, rot_xyz=em_rot, segs=1))
    # Iconic diagonal lower-right leg angling cleanly down-and-right from bowl bottom (\)
    parts.append(make_bevel_box(
        "cp_r_leg", (0.011, r_y + 0.003, 0.983), (0.012, 0.009, 0.028),
        0.002, white, col, rot_xyz=(0.20, -0.56, 0.0), segs=1,
    ))

    for p in parts:
        bind_rigid(p, arm, "Head")
    _join(parts, "hat_roblox_cap", col)
    export_glb(col, os.path.join(HAT_DIR, "hat_roblox_cap.glb"), with_animations=False)


# ===========================================================================
# 7. GLASSES: Iconic Cool Blocky Shades -> glasses_roblox_shades.glb
# ===========================================================================
def build_glasses_roblox_shades():
    arm, col, mats = _fresh_scene("GlassesRobloxShades")
    black = mats["shades_black"]
    frame = mats["shades_frame"]
    shine = mats["shades_shine"]

    parts = []
    ez = 0.898
    gy = -0.130  # seated cleanly proud of cylinder face y = -0.118

    # Bold chunky upper brow rail spanning across front face
    parts.append(make_bevel_box(
        "sh_brow", (0.0, gy - 0.002, ez + 0.024), (0.214, 0.018, 0.016),
        0.004, frame, col, segs=BEVEL_SEGS,
    ))
    # Nose bridge block
    parts.append(make_bevel_box(
        "sh_bridge", (0.0, gy - 0.002, ez + 0.010), (0.036, 0.016, 0.014),
        0.003, frame, col, segs=1,
    ))

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        yaw = sx * 0.12
        # Main iconic chunky blocky dark lens
        parts.append(make_bevel_box(
            f"sh_lens_{tag}", (sx * 0.056, gy, ez - 0.002), (0.088, 0.014, 0.048),
            0.005, black, col, rot_xyz=(0.0, 0.0, yaw), segs=BEVEL_SEGS,
        ))
        # Subtle lower rim shelf step (gives pixel-cool Roblox deal-with-it silhouette!)
        parts.append(make_bevel_box(
            f"sh_step_{tag}", (sx * 0.056, gy + 0.001, ez - 0.024), (0.068, 0.014, 0.010),
            0.003, frame, col, rot_xyz=(0.0, 0.0, yaw), segs=1,
        ))
        # Twin crisp glossy white diagonal shine strips proud of front lens surface
        parts.append(make_bevel_box(
            f"sh_gl1_{tag}", (sx * 0.056 - 0.016, gy - 0.0085, ez + 0.001), (0.011, 0.0035, 0.044),
            0.0008, shine, col, rot_xyz=(0.0, 0.56, yaw), segs=1,
        ))
        parts.append(make_bevel_box(
            f"sh_gl2_{tag}", (sx * 0.056 + 0.002, gy - 0.0085, ez - 0.002), (0.006, 0.0035, 0.036),
            0.0008, shine, col, rot_xyz=(0.0, 0.56, yaw), segs=1,
        ))
        # Side corner hinge lug wrapping around cylinder edge
        parts.append(make_bevel_box(
            f"sh_hinge_{tag}", (sx * 0.114, gy + 0.018, ez + 0.014), (0.028, 0.042, 0.022),
            0.004, frame, col, rot_xyz=(0.0, 0.0, sx * 0.58), segs=1,
        ))
        # Clean blocky temples hugging sides of r=0.118 head back to y=+0.055
        parts.append(make_bevel_box(
            f"sh_arm_{tag}", (sx * 0.126, -0.026, ez + 0.012), (0.013, 0.172, 0.016),
            0.003, frame, col, segs=1,
        ))
        parts.append(make_bevel_box(
            f"sh_tip_{tag}", (sx * 0.126, 0.056, ez + 0.000), (0.013, 0.022, 0.030),
            0.003, frame, col, rot_xyz=(0.35, 0.0, 0.0), segs=1,
        ))

    for p in parts:
        bind_rigid(p, arm, "Head")
    _join(parts, "glasses_roblox_shades", col)
    export_glb(col, os.path.join(GLASSES_DIR, "glasses_roblox_shades.glb"), with_animations=False)


# ===========================================================================
# 8. FACE: Expressive Blox Star Stickers & Blush -> face_roblox_wink.glb
#    CRITICAL: Object & mesh name MUST start with face_!
# ===========================================================================
def build_face_roblox_wink():
    arm, col, mats = _fresh_scene("FaceRobloxWink")
    blush = mats["blush"]
    gold = mats["gold_flat"]
    cyan = mats["cyan"]
    coral = mats["coral"]

    parts = []
    # Proud cylinder surface offset: y_surface - 0.006!
    off = -0.006

    # Soft cute rosy blush ovals curving around both cheeks (clear of eyes & mouth!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bx = sx * 0.064
        by = rbx_face_y(bx) + off
        parts.append(make_bevel_box(
            f"fw_blush_{tag}", (bx, by, 0.858), (0.034, 0.006, 0.016),
            0.005, blush, col, rot_xyz=(0.0, 0.0, sx * 0.56), segs=BEVEL_SEGS,
        ))

    # Left cheek (+X): Bold gold 5-point Blox Star sticker + mini cyan 4-point sparkle
    parts.append(make_bevel_poly(
        "fw_star_l", _star_2d(5, 0.020, 0.009), 0.0045, gold, col,
        center_xyz=(0.066, 0.0, 0.870), rot_xyz=(0.0, -0.14, 0.56),
        bevel=0.0012, bevel_segs=1, cyl_project_offset=off - 0.001,
    ))
    parts.append(make_bevel_poly(
        "fw_spark_l", _star_2d(4, 0.010, 0.0038), 0.0040, cyan, col,
        center_xyz=(0.088, 0.0, 0.856), rot_xyz=(0.0, 0.10, 0.80),
        bevel=0.001, bevel_segs=1, cyl_project_offset=off - 0.001,
    ))

    # Right cheek (-X): Cute coral heart sticker + twin playful micro star/freckle dots
    parts.append(make_bevel_poly(
        "fw_heart_r", _heart_2d(scale=0.0165, segs=12), 0.0045, coral, col,
        center_xyz=(-0.066, 0.0, 0.870), rot_xyz=(0.0, 0.12, -0.56),
        bevel=0.0012, bevel_segs=1, cyl_project_offset=off - 0.001,
    ))
    for i, (dx, dz, dm) in enumerate([(-0.086, 0.857, gold), (-0.048, 0.848, cyan)]):
        parts.append(make_bevel_box(
            f"fw_dot_{i}", (dx, rbx_face_y(dx) + off - 0.001, dz), (0.007, 0.004, 0.007),
            0.0025, dm, col, rot_xyz=(0.0, 0.0, -0.60), segs=1,
        ))

    # Cheeky tiny gold wink-sparkle accent near outer left brow (+X, high!)
    parts.append(make_bevel_poly(
        "fw_brow_spark", _star_2d(4, 0.011, 0.004), 0.004, gold, col,
        center_xyz=(0.072, 0.0, 0.922), rot_xyz=(0.0, 0.16, 0.64),
        bevel=0.001, bevel_segs=1, cyl_project_offset=off - 0.001,
    ))

    for p in parts:
        bind_rigid(p, arm, "Head")
    joined = _join(parts, "face_roblox_wink", col)
    joined.name = "face_roblox_wink"
    joined.data.name = "face_roblox_wink_Mesh"
    export_glb(col, os.path.join(FACE_DIR, "face_roblox_wink.glb"), with_animations=False)


# ===========================================================================
# 9. SHIRT: Blocky R15 Streetwear Hoodie -> shirt_roblox_hoodie.glb
#    PRIMARY TINT TARGET: M_ShirtWhite
# ===========================================================================
def build_shirt_roblox_hoodie():
    arm, col, mats = _fresh_scene("ShirtRobloxHoodie")
    shirt_m = mats["shirt_white"]   # EXACT tint target M_ShirtWhite!
    trim_m = mats["hoodie_trim"]
    str_m = mats["hoodie_string"]

    parts = []
    # Main blocky R15 hoodie shell (W=0.272, D=0.164, Z=0.500..0.734)
    body = make_bevel_box(
        "hd_body", (0.0, 0.0, 0.617), (0.272, 0.164, 0.234),
        0.016, shirt_m, col, segs=BEVEL_SEGS,
    )
    bind_multi(body, arm, _torso_weight_fn())
    parts.append(body)

    # Thick ribbed bottom waist hem (uses M_ShirtWhite so tinting recolors whole hoodie cleanly!)
    hem = make_bevel_box(
        "hd_hem", (0.0, 0.0, 0.510), (0.278, 0.170, 0.028),
        0.008, shirt_m, col, segs=1,
    )
    bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Front kangaroo pocket with crisp subtle bevel trim rail along top & sides
    pocket = make_bevel_box(
        "hd_pocket", (0.0, -0.084, 0.556), (0.168, 0.022, 0.072),
        0.007, shirt_m, col, segs=BEVEL_SEGS,
    )
    pocket_top = make_bevel_box(
        "hd_ptop", (0.0, -0.085, 0.592), (0.156, 0.020, 0.009),
        0.002, trim_m, col, segs=1,
    )
    bind_rigid(pocket, arm, "Spine")
    bind_rigid(pocket_top, arm, "Spine")
    parts.extend([pocket, pocket_top])
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        lip = make_bevel_box(
            f"hd_plip_{tag}", (sx * 0.078, -0.084, 0.558), (0.014, 0.024, 0.056),
            0.003, trim_m, col, rot_xyz=(0.0, sx * 0.28, 0.0), segs=1,
        )
        bind_rigid(lip, arm, "Spine")
        parts.append(lip)

    # Cozy folded hoodie cowl & draped back hood
    collar = make_bevel_box(
        "hd_collar", (0.0, 0.008, 0.728), (0.186, 0.172, 0.036),
        0.012, shirt_m, col, segs=BEVEL_SEGS,
    )
    back_hood = make_bevel_box(
        "hd_back_hood", (0.0, 0.106, 0.678), (0.208, 0.088, 0.126),
        0.022, shirt_m, col, rot_xyz=(0.24, 0.0, 0.0), segs=BEVEL_SEGS,
    )
    hood_fold = make_bevel_box(
        "hd_hood_fold", (0.0, 0.118, 0.716), (0.172, 0.068, 0.044),
        0.014, trim_m, col, rot_xyz=(0.22, 0.0, 0.0), segs=1,
    )
    for p in (collar, back_hood, hood_fold):
        bind_rigid(p, arm, "Chest")
        parts.append(p)

    # Crisp white drawstrings hanging cleanly proud of chest + tiny aglet caps
    for tag, sx, ln in [("L", 1.0, 0.088), ("R", -1.0, 0.076)]:
        cx = sx * 0.036
        cz = 0.712 - ln * 0.5
        s_cord = make_bevel_box(
            f"hd_str_{tag}", (cx, -0.086, cz), (0.010, 0.010, ln),
            0.003, str_m, col, segs=1,
        )
        s_cap = make_bevel_box(
            f"hd_aglet_{tag}", (cx, -0.086, 0.712 - ln - 0.004), (0.012, 0.012, 0.016),
            0.003, trim_m, col, segs=1,
        )
        bind_rigid(s_cord, arm, "Chest")
        bind_rigid(s_cap, arm, "Chest")
        parts.extend([s_cord, s_cap])

    # Crisp blocky R15 sleeves + ribbed cuffs (hides region_upper_arms)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = _upper_arm_block(f"hd_sl_{side}", side, sx, shirt_m, col, w=0.112, d=0.120, bevel=0.013)
        bind_multi(sl, arm, _sleeve_weight_fn(side))
        cuff = make_bevel_box(
            f"hd_cuff_{side}", (sx * 0.194, 0.0, 0.568), (0.118, 0.126, 0.024),
            0.006, trim_m, col, rot_xyz=(0.0, sx * -0.10, 0.0), segs=1,
        )
        bind_rigid(cuff, arm, f"UpperArm.{side}")
        parts.extend([sl, cuff])

    _join(parts, "shirt_roblox_hoodie", col)
    export_glb(col, os.path.join(CLOTHES_DIR, "shirt_roblox_hoodie.glb"), with_animations=False)


# ===========================================================================
# 10. SHIRT: Blocky R15 Blox Academy Blazer -> shirt_roblox_uniform.glb
#     PRIMARY TINT TARGET: M_ShirtWhite
# ===========================================================================
def build_shirt_roblox_uniform():
    arm, col, mats = _fresh_scene("ShirtRobloxUniform")
    blazer_m = mats["shirt_white"]   # EXACT tint target M_ShirtWhite!
    shirt_in = mats["uniform_shirt"]
    navy = mats["uniform_navy"]
    tie = mats["uniform_tie"]
    gold = mats["gold_bright"]

    parts = []
    # Crisp blocky R15 blazer torso
    body = make_bevel_box(
        "uf_body", (0.0, 0.0, 0.617), (0.272, 0.164, 0.234),
        0.016, blazer_m, col, segs=BEVEL_SEGS,
    )
    bind_multi(body, arm, _torso_weight_fn())
    parts.append(body)

    # Bottom hem navy trim piping
    hem = make_bevel_box(
        "uf_hem", (0.0, 0.0, 0.506), (0.276, 0.168, 0.016),
        0.004, navy, col, segs=1,
    )
    bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Crisp white inner dress-shirt front bib & folded shirt collar
    bib = make_bevel_box(
        "uf_bib", (0.0, -0.078, 0.678), (0.078, 0.018, 0.106),
        0.004, shirt_in, col, segs=1,
    )
    collar = make_bevel_box(
        "uf_collar", (0.0, 0.0, 0.728), (0.146, 0.142, 0.028),
        0.006, shirt_in, col, segs=1,
    )
    bind_rigid(bib, arm, "Chest")
    bind_rigid(collar, arm, "Chest")
    parts.extend([bib, collar])

    # Bold sculpted coral necktie + crisp knot
    tie_knot = make_bevel_box(
        "uf_knot", (0.0, -0.090, 0.706), (0.028, 0.014, 0.022),
        0.004, tie, col, segs=1,
    )
    tie_blade = make_tapered_slab(
        "uf_tie",
        [
            ((0.0, -0.090, 0.696), 0.022, 0.010, (1, 0, 0)),
            ((0.0, -0.090, 0.608), 0.032, 0.010, (1, 0, 0)),
            ((0.0, -0.089, 0.576), 0.008, 0.008, (1, 0, 0)),
        ],
        tie, col, bevel=0.002, bevel_segs=1,
    )
    bind_rigid(tie_knot, arm, "Chest")
    bind_multi(tie_blade, arm, _torso_weight_fn())
    parts.extend([tie_knot, tie_blade])

    # Twin sculpted blazer lapels framing the V-opening (classic \/ silhouette!)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        lapel = make_bevel_box(
            f"uf_lapel_{tag}", (sx * 0.056, -0.084, 0.676), (0.044, 0.016, 0.114),
            0.005, navy, col, rot_xyz=(0.0, sx * 0.34, 0.0), segs=1,
        )
        bind_rigid(lapel, arm, "Chest")
        parts.append(lapel)

    # Double-breasted gleaming gold buttons (2x2)
    for r_i, bz in enumerate([0.592, 0.542]):
        for c_i, bx in enumerate([-0.034, 0.034]):
            btn = make_bevel_cylinder(
                f"uf_btn_{r_i}_{c_i}", (bx, -0.086, bz), 0.010, 0.008, 8, 0.002,
                gold, col, rot_xyz=(math.pi * 0.5, 0.0, 0.0), bevel_segs=1,
            )
            bind_rigid(btn, arm, "Spine")
            parts.append(btn)

    # Proud gold academy shield crest on left chest (+X)
    crest_back = make_bevel_box(
        "uf_crest_bg", (0.084, -0.084, 0.654), (0.040, 0.009, 0.046),
        0.004, navy, col, segs=1,
    )
    crest_star = make_bevel_poly(
        "uf_crest", _star_2d(5, 0.016, 0.007), 0.007, gold, col,
        center_xyz=(0.084, -0.090, 0.654), bevel=0.0012, bevel_segs=1,
    )
    bind_rigid(crest_back, arm, "Chest")
    bind_rigid(crest_star, arm, "Chest")
    parts.extend([crest_back, crest_star])

    # Clean blocky R15 sleeves with navy & gold academy cuff stripes
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = _upper_arm_block(f"uf_sl_{side}", side, sx, blazer_m, col, w=0.112, d=0.120, bevel=0.013)
        bind_multi(sl, arm, _sleeve_weight_fn(side))
        cuff_n = make_bevel_box(
            f"uf_cn_{side}", (sx * 0.194, 0.0, 0.576), (0.117, 0.125, 0.020),
            0.005, navy, col, rot_xyz=(0.0, sx * -0.10, 0.0), segs=1,
        )
        cuff_g = make_bevel_box(
            f"uf_cg_{side}", (sx * 0.193, 0.0, 0.592), (0.116, 0.124, 0.009),
            0.002, gold, col, rot_xyz=(0.0, sx * -0.10, 0.0), segs=1,
        )
        bind_rigid(cuff_n, arm, f"UpperArm.{side}")
        bind_rigid(cuff_g, arm, f"UpperArm.{side}")
        parts.extend([sl, cuff_n, cuff_g])

    _join(parts, "shirt_roblox_uniform", col)
    export_glb(col, os.path.join(CLOTHES_DIR, "shirt_roblox_uniform.glb"), with_animations=False)


# ===========================================================================
# 11. PANTS: Blocky R15 Cargo Pants + Belt + Tail Opening -> pants_roblox_cargo.glb
#     PRIMARY TINT TARGETS: M_PantsNavy, M_PantsWaist
# ===========================================================================
def _make_bevel_pelvis_with_tail_hole(name, w, d, z_bot, z_top, hole_r, mat, col):
    """
    Build a chunky blocky pelvis shell with a real circular cutout in the rear (+Y)
    wall centered around TAIL_OPENING_CTR=(0.0, 0.102, 0.448) so animal tails emerge cleanly!
    """
    tx, _, tz = TAIL_CTR
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    hw, hd = w * 0.5, d * 0.5
    # Subdivided rectangular prism grid around perimeter & height
    nx, nz = 10, 6
    perim = []
    # Front face (-Y): left to right
    for i in range(nx):
        t = i / float(nx)
        perim.append((-hw + w * t, -hd))
    # Right side (+X): front to back
    for i in range(4):
        t = i / 4.0
        perim.append((hw, -hd + d * t))
    # Back face (+Y): right to left (high res for crisp circular hole!)
    for i in range(nx):
        t = i / float(nx)
        perim.append((hw - w * t, hd))
    # Left side (-X): back to front
    for i in range(4):
        t = i / 4.0
        perim.append((-hw, hd - d * t))

    rings = []
    for iz in range(nz + 1):
        z = z_bot + (z_top - z_bot) * (iz / float(nz))
        ring = []
        for (x, y) in perim:
            # Slight rounded corner softening (matches Roblox bevel look cleanly)
            r_c = 0.016
            cx = max(-hw + r_c, min(hw - r_c, x))
            cy = max(-hd + r_c, min(hd - r_c, y))
            dx, dy = x - cx, y - cy
            dl = math.hypot(dx, dy)
            if dl > 1e-5:
                x = cx + dx / dl * min(dl, r_c)
                y = cy + dy / dl * min(dl, r_c)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    n_p = len(perim)
    for iz in range(nz):
        ra, rb = rings[iz], rings[iz + 1]
        for s in range(n_p):
            sn = (s + 1) % n_p
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            # Carve real rear opening centered at (0.0, +Y, 0.448)
            if fc.y > hd * 0.65 and math.hypot(fc.x - tx, fc.z - tz) < hole_r:
                bm.faces.remove(f)

    # Bottom and top caps
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _smooth_and_mat(obj, mat)
    return obj


def build_pants_roblox_cargo():
    arm, col, mats = _fresh_scene("PantsRobloxCargo")
    navy = mats["pants_navy"]       # EXACT tint target M_PantsNavy!
    waist = mats["pants_waist"]     # EXACT tint target M_PantsWaist!
    gold = mats["gold_bright"]
    strap = mats["cargo_strap"]

    parts = []
    # Pelvis block with REAL rear cutout around TAIL_OPENING_CTR=(0, 0.102, 0.448)
    pelvis = _make_bevel_pelvis_with_tail_hole(
        "cg_pelvis", w=0.272, d=0.164, z_bot=0.426, z_top=0.514, hole_r=0.042,
        mat=navy, col=col,
    )
    bind_rigid(pelvis, arm, "Hips")
    parts.append(pelvis)

    # Reinforced beveled collar grommet framing the tail opening protruding neatly toward TAIL_OPENING_CTR!
    tx, ty, tz = TAIL_CTR
    tail_ring = _make_torus_ring(
        "cg_tail_ring", (tx, 0.088, tz), 0.039, 0.011, 16, 6, waist, col,
    )
    # Outer lip extending cleanly to y = 0.102 matching TAIL_OPENING_CTR
    tail_lip = _make_torus_ring(
        "cg_tail_lip", (tx, ty - 0.004, tz), 0.037, 0.007, 16, 6, strap, col,
    )
    bind_rigid(tail_ring, arm, "Hips")
    bind_rigid(tail_lip, arm, "Hips")
    parts.extend([tail_ring, tail_lip])

    # Chunky waistband belt band (M_PantsWaist) + belt loops + gold buckle!
    wb = make_bevel_box(
        "cg_waist", (0.0, 0.0, 0.502), (0.280, 0.172, 0.032),
        0.007, waist, col, segs=1,
    )
    belt = make_bevel_box(
        "cg_belt", (0.0, 0.0, 0.502), (0.284, 0.176, 0.018),
        0.004, strap, col, segs=1,
    )
    buckle = make_bevel_box(
        "cg_buckle", (0.0, -0.091, 0.502), (0.046, 0.012, 0.028),
        0.003, gold, col, segs=1,
    )
    buckle_in = make_bevel_box(
        "cg_buckle_in", (0.0, -0.093, 0.502), (0.024, 0.010, 0.014),
        0.002, strap, col, segs=1,
    )
    for p in (wb, belt, buckle, buckle_in):
        bind_rigid(p, arm, "Hips")
        parts.append(p)

    # 4 crisp belt loops around waist
    for i, lx in enumerate([-0.104, -0.048, 0.048, 0.104]):
        lp = make_bevel_box(
            f"cg_loop_{i}", (lx, -0.088, 0.502), (0.012, 0.010, 0.028),
            0.002, waist, col, segs=1,
        )
        bind_rigid(lp, arm, "Hips")
        parts.append(lp)

    # Blocky R15 legs (W=0.132, D=0.150, bevel=0.014) centered at x = +-0.064
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * 0.064
        # Thigh block (Z=0.232..0.436)
        thigh = make_bevel_box(
            f"cg_thigh_{side}", (cx, 0.0, 0.334), (0.132, 0.150, 0.204),
            0.014, navy, col, segs=BEVEL_SEGS,
        )
        bind_rigid(thigh, arm, f"Thigh.{side}")
        parts.append(thigh)

        # Proud 3D side cargo pocket + overhanging waist-colored flap + gold snap!
        pocket = make_bevel_box(
            f"cg_pk_{side}", (cx + sx * 0.069, -0.002, 0.312), (0.026, 0.098, 0.092),
            0.006, navy, col, segs=1,
        )
        flap = make_bevel_box(
            f"cg_pk_flap_{side}", (cx + sx * 0.072, -0.002, 0.348), (0.028, 0.102, 0.028),
            0.005, waist, col, segs=1,
        )
        snap = make_bevel_cylinder(
            f"cg_pk_snap_{side}", (cx + sx * 0.087, -0.002, 0.344), 0.007, 0.006, 8, 0.001,
            gold, col, rot_xyz=(0.0, math.pi * 0.5, 0.0), bevel_segs=1,
        )
        # Front knee dart seam plate
        knee = make_bevel_box(
            f"cg_knee_{side}", (cx, -0.074, 0.242), (0.106, 0.012, 0.036),
            0.004, waist, col, segs=1,
        )
        for p in (pocket, flap, snap, knee):
            bind_rigid(p, arm, f"Thigh.{side}")
            parts.append(p)

        # Shin block (Z=0.056..0.242)
        shin = make_bevel_box(
            f"cg_shin_{side}", (cx, 0.0, 0.149), (0.130, 0.148, 0.186),
            0.014, navy, col, segs=BEVEL_SEGS,
        )
        cuff = make_bevel_box(
            f"cg_cuff_{side}", (cx, 0.0, 0.072), (0.136, 0.154, 0.032),
            0.007, waist, col, segs=1,
        )
        bind_rigid(shin, arm, f"Shin.{side}")
        bind_rigid(cuff, arm, f"Shin.{side}")
        parts.extend([shin, cuff])

    _join(parts, "pants_roblox_cargo", col)
    export_glb(col, os.path.join(CLOTHES_DIR, "pants_roblox_cargo.glb"), with_animations=False)


# ===========================================================================
# 12. SHOES: Chunky Blocky UGC High-Top Sneakers -> shoes_roblox_kicks.glb
#     FLUSH FLAT AT Z = 0.000
# ===========================================================================
def build_shoes_roblox_kicks():
    arm, col, mats = _fresh_scene("ShoesRobloxKicks")
    white = mats["kicks_white"]
    cyan = mats["cyan"]
    coral = mats["coral"]
    sole_m = mats["kicks_sole"]

    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cx = sx * 0.064
        # Thick flat chunky blocky sole STRICTLY flush at Z = 0.000 (W=0.136, D=0.168)
        sole = make_bevel_box(
            f"rk_sole_{side}", (cx, -0.016, 0.013), (0.136, 0.168, 0.026),
            0.006, sole_m, col, segs=BEVEL_SEGS, flatten_bottom_z=0.0,
        )
        # Coral midsole accent stripe wrapping heel & sides
        stripe = make_bevel_box(
            f"rk_mid_{side}", (cx, -0.016, 0.024), (0.138, 0.170, 0.009),
            0.003, coral, col, segs=1,
        )
        # Crisp white beveled sneaker upper
        upper = make_bevel_box(
            f"rk_up_{side}", (cx, -0.012, 0.052), (0.128, 0.156, 0.048),
            0.012, white, col, segs=BEVEL_SEGS,
        )
        # Chunky cyan toe box
        toe = make_bevel_box(
            f"rk_toe_{side}", (cx, -0.072, 0.042), (0.126, 0.054, 0.036),
            0.010, cyan, col, segs=BEVEL_SEGS,
        )
        # High-top ankle collar (cyan) + crisp white top rim
        collar = make_bevel_box(
            f"rk_col_{side}", (cx, 0.006, 0.088), (0.128, 0.122, 0.046),
            0.010, cyan, col, segs=BEVEL_SEGS,
        )
        collar_lip = make_bevel_box(
            f"rk_lip_{side}", (cx, 0.006, 0.109), (0.130, 0.124, 0.014),
            0.005, white, col, segs=1,
        )
        # Padded white tongue & chunky lace bars crossing vamp
        tongue = make_bevel_box(
            f"rk_tg_{side}", (cx, -0.052, 0.084), (0.068, 0.022, 0.052),
            0.006, white, col, rot_xyz=(-0.24, 0.0, 0.0), segs=1,
        )
        for li, (ly, lz) in enumerate([(-0.066, 0.060), (-0.059, 0.074), (-0.052, 0.088)]):
            lace = make_bevel_box(
                f"rk_lace_{side}_{li}", (cx, ly, lz), (0.080, 0.014, 0.009),
                0.003, coral if li == 2 else white, col, segs=1,
            )
            bind_rigid(lace, arm, f"Foot.{side}")
            parts.append(lace)
        # Coral rear heel pull-tab & bold side flash panel
        heel_tab = make_bevel_box(
            f"rk_ht_{side}", (cx, 0.068, 0.094), (0.036, 0.018, 0.044),
            0.005, coral, col, rot_xyz=(-0.18, 0.0, 0.0), segs=1,
        )
        side_flash = make_bevel_box(
            f"rk_fl_{side}", (cx + sx * 0.064, -0.006, 0.054), (0.012, 0.076, 0.018),
            0.004, coral, col, rot_xyz=(0.24, 0.0, 0.0), segs=1,
        )
        for p in (sole, stripe, upper, toe, collar, collar_lip, tongue, heel_tab, side_flash):
            bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)

    joined = _join(parts, "shoes_roblox_kicks", col)
    # Guarantee exact min Z == 0.000
    min_z = min(v.co.z for v in joined.data.vertices)
    if abs(min_z) > 1e-6:
        for v in joined.data.vertices:
            v.co.z -= min_z
        joined.data.update()
    export_glb(col, os.path.join(SHOES_DIR, "shoes_roblox_kicks.glb"), with_animations=False)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main():
    build_hair_roblox_bacon()
    build_hair_roblox_messy()
    build_hair_roblox_twin()
    build_hat_roblox_dominus()
    build_hat_roblox_valk()
    build_hat_roblox_cap()
    build_glasses_roblox_shades()
    build_face_roblox_wink()
    build_shirt_roblox_hoodie()
    build_shirt_roblox_uniform()
    build_pants_roblox_cargo()
    build_shoes_roblox_kicks()
    print("[DONE] All 12 Roblox UGC & R15 Gear GLBs exported!")


if __name__ == "__main__":
    main()
