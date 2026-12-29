"""
Shared Blender 5.1 core for the True Kahoot!-Style Animal Mascots Pack (v3.0)
(8 unified upright rounded-bean / pill animal avatars matching Kahoot!'s
clean, iconic, joyful avatar aesthetic in BOTH 3D and 2D).

Art Direction v3.0 (True Kahoot! Animal Avatars):
  - Cohesive upright rounded-bean / capsule silhouette across ALL 8 animals:
    plump standing egg/pill body+head with NO skinny neck, tiny stubby rounded
    side arms, tiny stubby grounded feet at Z = 0.000, bold clean geometric
    ears/tails/beaks/trunk (~0.44 - 0.48 m tall).
  - Iconic clean Kahoot! eyes:
      * Simple glossy solid charcoal-black rounded ovals (#151822)
      * ONE tiny crisp specular white glint dot
      * NO white sclera staring rings (except Frog's iconic round dome eyes!)
      * NO colored human irises, NO eyelashes, NO floating eyebrows
      * NO pink blush cheeks, NO giant anime sparkles
  - Vibrant flat-matte-satin Kahoot! vinyl palette & minimal clean smiles.

4 embedded Blender 5.1 Slotted-Action NLA clips per character:
  - Idle  (frames 1..49, looping) — gentle joyful bob & subtle look
  - Walk  (frames 1..25, looping) — snappy bouncy Kahoot waddle
  - Sit   (frames 1..49, looping) — cute grounded sit with feet out front
  - Emote (frames 1..33, looping) — happy bounce + wave + ear/trunk wiggle

Coordinate conventions (Meters, Z-up, front faces -Y -> +Z in glTF/GLB):
  - Character's LEFT  = +X
  - Character's RIGHT = -X
  - Lowest foot/paw rests flush at Z = 0.000 in Idle.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


KAHOOT_ANIMATIONS = [
    {"name": "Idle",  "frames": 49, "fps": 24, "loop": True},
    {"name": "Walk",  "frames": 25, "fps": 24, "loop": True},
    {"name": "Sit",   "frames": 49, "fps": 24, "loop": True},
    {"name": "Emote", "frames": 33, "fps": 24, "loop": True},
]


# ---------------------------------------------------------------------------
# Vibrant Kahoot! Satin-Matte Vinyl Material Factory
# ---------------------------------------------------------------------------
def _srgb_hex(hex_str):
    h = hex_str.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _vinyl_mat(name, color, roughness=0.38, spec=0.40, metallic=0.0, coat=0.10, sss=0.04):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.28
    if sss > 0.0 and metallic < 0.2 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.012
    return mat


def build_kahoot_materials():
    m = {}
    # Iconic clean Kahoot! eye & facial materials
    m["eye_dark"] = _vinyl_mat("K_EyeDark", _srgb_hex("#151822"), roughness=0.12, spec=0.70, coat=0.45, sss=0.0)
    m["eye_glint"] = _vinyl_mat("K_EyeGlint", _srgb_hex("#FFFFFF"), roughness=0.10, spec=0.40, coat=0.10, sss=0.0)
    m["eye_ring_light"] = _vinyl_mat("K_EyeRingLight", _srgb_hex("#EDF1F7"), roughness=0.28, spec=0.35, coat=0.10, sss=0.0)
    m["eye_white"] = _vinyl_mat("K_EyeWhite", _srgb_hex("#F9FAFC"), roughness=0.20, spec=0.48, coat=0.22, sss=0.0)
    m["eye_pupil"] = _vinyl_mat("K_EyePupil", _srgb_hex("#151822"), roughness=0.12, spec=0.70, coat=0.45, sss=0.0)
    m["eye_dot"] = _vinyl_mat("K_EyeDot", _srgb_hex("#FFFFFF"), roughness=0.10, spec=0.40, coat=0.10, sss=0.0)
    m["mouth_dark"] = _vinyl_mat("K_MouthDark", _srgb_hex("#232028"), roughness=0.42, spec=0.20, coat=0.0, sss=0.0)
    m["nose_dark"] = _vinyl_mat("K_NoseDark", _srgb_hex("#1D202A"), roughness=0.22, spec=0.55, coat=0.22, sss=0.0)

    # Kept aliases for backward compatibility with any external script
    m["iris_brown"] = m["eye_dark"]
    m["iris_amber"] = m["eye_dark"]
    m["iris_teal"] = m["eye_dark"]
    m["iris_navy"] = m["eye_dark"]
    m["lash_dark"] = m["eye_dark"]
    m["brow_dark"] = m["eye_dark"]

    # Rich, joyful, saturated Kahoot! color palette
    m["cat_slate"] = _vinyl_mat("K_CatSlate", _srgb_hex("#52627A"))
    m["shiba_amber"] = _vinyl_mat("K_ShibaAmber", _srgb_hex("#ED9635"))
    m["fox_orange"] = _vinyl_mat("K_FoxOrange", _srgb_hex("#F25C19"))
    m["navy"] = _vinyl_mat("K_Navy", _srgb_hex("#1A4FA8"))
    m["peng_navy"] = _vinyl_mat("K_PengNavy", _srgb_hex("#1A4FA8"))
    m["duck_yellow"] = _vinyl_mat("K_DuckYellow", _srgb_hex("#FFCC1A"))
    m["beak_orange"] = _vinyl_mat("K_BeakOrange", _srgb_hex("#FF7A14"), roughness=0.30)
    m["frog_lime"] = _vinyl_mat("K_FrogLime", _srgb_hex("#2BC44D"))
    m["frog_belly"] = _vinyl_mat("K_FrogBelly", _srgb_hex("#BCEB9E"))
    m["elephant_grey"] = _vinyl_mat("K_ElephantGrey", _srgb_hex("#7A8FA8"))
    m["elephant_inner"] = _vinyl_mat("K_ElephantInner", _srgb_hex("#B5BECF"))
    m["white"] = _vinyl_mat("K_White", _srgb_hex("#F6F7FA"))
    m["cream"] = _vinyl_mat("K_Cream", _srgb_hex("#FCF6E8"))
    m["ivory"] = _vinyl_mat("K_Ivory", _srgb_hex("#F9F4E8"), roughness=0.28)
    m["charcoal"] = _vinyl_mat("K_Charcoal", _srgb_hex("#1D202A"), roughness=0.36, sss=0.02)
    m["ear_warm"] = _vinyl_mat("K_EarWarm", _srgb_hex("#F2B8A2"), roughness=0.38)

    # Bold Kahoot! accent colors
    m["accent_red"] = _vinyl_mat("K_AccentRed", _srgb_hex("#E21B3C"), roughness=0.32)
    m["accent_teal"] = _vinyl_mat("K_AccentTeal", _srgb_hex("#0FA3A3"), roughness=0.32)
    m["accent_green"] = _vinyl_mat("K_AccentGreen", _srgb_hex("#26890C"), roughness=0.32)
    m["accent_yellow"] = _vinyl_mat("K_AccentYellow", _srgb_hex("#FFA602"), roughness=0.32)
    m["gold"] = _vinyl_mat("K_Gold", _srgb_hex("#F2B705"), roughness=0.22, metallic=0.88, spec=0.68, coat=0.14, sss=0.0)
    return m


# ---------------------------------------------------------------------------
# Collection & Skinned Mesh Helpers
# ---------------------------------------------------------------------------
def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _bind(obj, arm, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = arm


def _assign_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True


def _catmull_rom(pts, subdivisions=4):
    n = len(pts)
    if n < 2 or subdivisions <= 1:
        return list(pts)
    out = []
    for i in range(n - 1):
        p0, r0 = pts[max(0, i - 1)]
        p1, r1 = pts[i]
        p2, r2 = pts[i + 1]
        p3, r3 = pts[min(n - 1, i + 2)]
        for s in range(subdivisions):
            t = s / float(subdivisions)
            t2 = t * t
            t3 = t2 * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            rad = 0.5 * (
                (2.0 * r1)
                + (-r0 + r2) * t
                + (2.0 * r0 - 5.0 * r1 + 4.0 * r2 - r3) * t2
                + (-r0 + 3.0 * r1 - 3.0 * r2 + r3) * t3
            )
            out.append((pos, max(0.0012, rad)))
    out.append((pts[-1][0], max(0.0012, pts[-1][1])))
    return out


# ---------------------------------------------------------------------------
# Basic Primitives (full API compatibility)
# ---------------------------------------------------------------------------
def part_ellipsoid(name, center, radii, seg_u, seg_v, mat, bone, arm, col,
                   rot_xyz=(0, 0, 0), flatten_bottom_z=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        p = Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
        p = rot_m @ p + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_capsule(name, p0, p1, r0, r1, segs, mat, bone, arm, col,
                 cap_ends=True, scale_xy=(1.0, 1.0)):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r0, radius2=r1, depth=length,
    )
    rot_m = quat.to_matrix().to_4x4()
    for v in bm.verts:
        p = Vector((v.co.x * scale_xy[0], v.co.y * scale_xy[1], v.co.z))
        v.co = rot_m @ p + mid
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_cone(name, p0, p1, r_base, r_tip, segs, mat, bone, arm, col, scale_xy=(1.0, 1.0)):
    return part_capsule(name, p0, p1, r_base, r_tip, segs, mat, bone, arm, col, cap_ends=True, scale_xy=scale_xy)


def part_box(name, size_xyz, center_xyz, bevel_w, segs, mat, bone, arm, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size_xyz, 1.0)))
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=segs,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center_xyz)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


# ---------------------------------------------------------------------------
# Iconic Kahoot! Rounded-Bean / Pill Silhouette & Sculpting Helpers
# ---------------------------------------------------------------------------
def part_kahoot_bean(name, center_z, rx, ry, half_h, top_round=0.96, bot_bulge=1.08,
                     seg_u=36, seg_v=28, mat=None, bone="Body", arm=None, col=None,
                     flatten_bottom_z=None, center_xy=(0.0, 0.0)):
    """Signature Kahoot! upright rounded-capsule / plump pill-bean body+head:
    one super smooth continuous rounded silhouette with cozy fuller bottom and
    friendly rounded dome top (zero skinny neck crease!)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    cx, cy = center_xy
    for v in bm.verts:
        # Superellipsoid-inspired smooth vertical pill profile
        z_raw = v.co.z  # -1 .. +1
        r_xy = math.hypot(v.co.x, v.co.y)
        # Push equator out smoothly for that iconic plump Kahoot pill/egg feel
        sign_z = 1.0 if z_raw >= 0.0 else -1.0
        az = abs(z_raw)
        # Blend sphere -> plush capsule (exponent ~0.78 along z)
        z_pill = sign_z * (az ** 0.78)
        xy_boost = (1.0 - az ** 2.6) ** 0.34 if az < 0.999 else 0.0
        denom = max(r_xy, 1e-4)
        nx, ny = v.co.x / denom, v.co.y / denom
        if r_xy < 1e-4:
            nx, ny = 0.0, 0.0
        t = 0.5 * (z_raw + 1.0)  # 0 bottom .. 1 top
        taper = (bot_bulge * (1.0 - t) + top_round * t) + 0.04 * math.sin(math.pi * t)
        x = nx * rx * xy_boost * taper
        y = ny * ry * xy_boost * taper
        z = center_z + z_pill * half_h
        if flatten_bottom_z is not None and z < flatten_bottom_z:
            z = flatten_bottom_z
        v.co = Vector((cx + x, cy + y, z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_sculpted_body(name, center, radii, top_taper=0.78, bot_bulge=1.14,
                       seg_u=32, seg_v=24, mat=None, bone="Body", arm=None, col=None,
                       rot_xyz=(0, 0, 0), flatten_bottom_z=None, belly_push_y=0.0):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rx, ry, rz = radii
    for v in bm.verts:
        u = v.co.z
        t = 0.5 * (u + 1.0)
        profile = (bot_bulge * (1.0 - t) + top_taper * t) + 0.08 * math.sin(math.pi * t)
        x = v.co.x * rx * profile
        y = v.co.y * ry * profile
        if belly_push_y != 0.0 and v.co.y < 0.0:
            y -= belly_push_y * (-v.co.y) * max(0.0, math.sin(math.pi * max(0.0, 1.0 - t * 1.1)))
        z = u * rz
        p = rot_m @ Vector((x, y, z)) + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_sculpted_head(name, center, radii, cheek_bulge=1.08, top_taper=0.94,
                       chin_taper=0.92, snout_push_y=0.0, seg_u=32, seg_v=24,
                       mat=None, bone="Head", arm=None, col=None, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rx, ry, rz = radii
    for v in bm.verts:
        u = v.co.z
        cheek = math.exp(-((u + 0.20) / 0.44) ** 2)
        crown_scale = 1.0 - (1.0 - top_taper) * max(0.0, u) ** 1.4
        chin_scale = 1.0 - (1.0 - chin_taper) * max(0.0, -u) ** 1.5
        sx = (1.0 + (cheek_bulge - 1.0) * cheek) * crown_scale * chin_scale
        sy = (1.0 + (cheek_bulge - 1.0) * 0.50 * cheek) * crown_scale * chin_scale
        x = v.co.x * rx * sx
        y = v.co.y * ry * sy
        if snout_push_y > 0.0 and v.co.y < -0.2:
            fw = max(0.0, -v.co.y - 0.2) / 0.8
            snout_mask = math.exp(-((u + 0.25) / 0.35) ** 2) * math.exp(-(v.co.x / 0.55) ** 2)
            y -= snout_push_y * fw * snout_mask
        z = u * rz
        v.co = rot_m @ Vector((x, y, z)) + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_lofted_tube(name, points_radii, segs=18, mat=None, bone="Body", arm=None, col=None,
                     cap_start=True, cap_end=True, scale_x=1.0, scale_y=1.0,
                     subdiv=4, flatten_bottom_z=None):
    ctrl = [(Vector(p[:3]), float(p[3])) for p in points_radii]
    samples = _catmull_rom(ctrl, subdivisions=subdiv)

    def _cap_rings(pt, rad, tangent_out, rings=3):
        out = []
        for k in range(1, rings + 1):
            ang = (k / float(rings + 1)) * (math.pi * 0.46)
            cr = max(0.0009, rad * math.cos(ang))
            cp = pt + tangent_out * (rad * math.sin(ang) * 0.82)
            out.append((cp, cr))
        return out

    t_start = (samples[0][0] - samples[1][0]).normalized() if len(samples) >= 2 else Vector((0, 0, -1))
    t_end = (samples[-1][0] - samples[-2][0]).normalized() if len(samples) >= 2 else Vector((0, 0, 1))
    if cap_start:
        samples = list(reversed(_cap_rings(samples[0][0], samples[0][1], t_start, rings=3))) + samples
    if cap_end:
        samples = samples + _cap_rings(samples[-1][0], samples[-1][1], t_end, rings=3)

    tangents = []
    for i in range(len(samples)):
        if i == 0:
            t = samples[1][0] - samples[0][0]
        elif i == len(samples) - 1:
            t = samples[-1][0] - samples[-2][0]
        else:
            t = samples[i + 1][0] - samples[i - 1][0]
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    up_ref = Vector((0, 1, 0)) if abs(tangents[0].dot(Vector((0, 1, 0)))) < 0.9 else Vector((1, 0, 0))
    normal = (up_ref - tangents[0] * up_ref.dot(tangents[0])).normalized()
    binormal = tangents[0].cross(normal).normalized()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()

    rings_verts = []
    for i, (pt, rad) in enumerate(samples):
        if i > 0:
            t_prev, t_cur = tangents[i - 1], tangents[i]
            axis = t_prev.cross(t_cur)
            if axis.length > 1e-6:
                ang = math.acos(max(-1.0, min(1.0, t_prev.dot(t_cur))))
                rot_q = Matrix.Rotation(ang, 3, axis.normalized())
                normal = (rot_q @ normal).normalized()
            normal = (normal - t_cur * normal.dot(t_cur)).normalized()
            binormal = t_cur.cross(normal).normalized()
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            offset = (normal * math.cos(a) * scale_x + binormal * math.sin(a) * scale_y) * rad
            p = pt + offset
            if flatten_bottom_z is not None and p.z < flatten_bottom_z:
                p.z = flatten_bottom_z
            ring.append(bm.verts.new(p))
        rings_verts.append(ring)

    for i in range(len(rings_verts) - 1):
        r0, r1 = rings_verts[i], rings_verts[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    if cap_start:
        bm.faces.new(list(reversed(rings_verts[0])))
    if cap_end:
        bm.faces.new(rings_verts[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_cupped_ear(name, base_pos, tip_pos, width, depth, mat_outer, mat_inner,
                    bone, arm, col, roundness=0.52):
    b0 = Vector(base_pos)
    t0 = Vector(tip_pos)
    up_v = t0 - b0
    height = max(up_v.length, 0.02)
    z_ax = up_v.normalized()
    ref_fwd = Vector((0.0, -1.0, 0.0))
    if abs(z_ax.dot(ref_fwd)) > 0.9:
        ref_fwd = Vector((1.0, 0.0, 0.0))
    x_ax = z_ax.cross(ref_fwd).normalized()
    y_ax = x_ax.cross(z_ax).normalized()
    if y_ax.y < 0.0:
        x_ax = -x_ax
        y_ax = -y_ax
    rot_m = Matrix((
        (x_ax.x, y_ax.x, z_ax.x),
        (x_ax.y, y_ax.y, z_ax.y),
        (x_ax.z, y_ax.z, z_ax.z),
    )).to_4x4()
    ctr = b0 + up_v * 0.48

    def _build_shell(sname, w, d, h, y_offset, concav, mat):
        mesh = bpy.data.meshes.new(sname)
        obj = bpy.data.objects.new(sname, mesh)
        _link(obj, col)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=16, radius=1.0)
        for v in bm.verts:
            u = v.co.z
            t = 0.5 * (u + 1.0)
            taper = (1.0 - t) ** (1.0 - roundness * 0.72) * 1.15 + 0.14 * (1.0 - t * 0.45)
            taper = min(1.12, taper)
            x = v.co.x * w * 0.5 * taper
            z = u * h * 0.5
            y = v.co.y * d * 0.5 * (0.65 + 0.35 * (1.0 - t))
            if v.co.y < 0.0:
                r2 = min(1.0, v.co.x * v.co.x + (u * 0.9) ** 2)
                y += concav * d * (1.0 - r2)
            v.co = rot_m @ Vector((x, y + y_offset, z)) + ctr
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        _assign_mat(obj, mat)
        _bind(obj, arm, bone)
        return obj

    outer = _build_shell(name, width, depth, height, 0.0, 0.22, mat_outer)
    inner = _build_shell(f"{name}_Inner", width * 0.62, depth * 0.46, height * 0.66, -depth * 0.22, 0.08, mat_inner)
    return outer, inner


def part_ring_torus(name, center, major_rx, major_ry, minor_r, minor_rz,
                    seg_u, seg_v, mat, bone, arm, col, rot_xyz=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rings = []
    for i in range(seg_u):
        u = (i / float(seg_u)) * 2.0 * math.pi
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for j in range(seg_v):
            v = (j / float(seg_v)) * 2.0 * math.pi
            cv, sv = math.cos(v), math.sin(v)
            x = (major_rx + minor_r * cv) * cu
            y = (major_ry + minor_r * cv) * su
            z = minor_rz * sv
            ring.append(bm.verts.new(rot_m @ Vector((x, y, z)) + ctr))
        rings.append(ring)
    for i in range(seg_u):
        inext = (i + 1) % seg_u
        for j in range(seg_v):
            jnext = (j + 1) % seg_v
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


# ---------------------------------------------------------------------------
# Iconic Clean Kahoot! Eyes & Face Helper (NO sclera rings, NO irises/lashes/brows!)
# ---------------------------------------------------------------------------
def add_kahoot_eyes(prefix, arm, col, mats, head_ctr, head_radii,
                    eye_sep=0.34, eye_z_off=0.06, eye_scale=1.0,
                    has_nose=True, nose_key="nose_dark",
                    has_mouth=True, mouth_style="smile",
                    face_y_pad=0.004, light_rim=False,
                    smile_width=0.18, smile_curve=0.028,
                    eye_bone="Head", surf_y_fn=None):
    """True Kahoot! avatar eyes:
      - Simple glossy solid charcoal-black rounded ovals (#151822)
      - ONE tiny subtle crisp white specular dot
      - ZERO white sclera staring rings (light_rim=True optional thin rim for Panda!)
      - ZERO colored human irises, ZERO eyelashes, ZERO eyebrows, ZERO blush."""
    hx, hy, hz = head_ctr
    rx, ry, rz = head_radii

    def _default_surf_y(dx, dz):
        nx = max(-0.90, min(0.90, dx / max(rx, 1e-4)))
        nz = max(-0.90, min(0.90, dz / max(rz, 1e-4)))
        # Rounded bean / sphere surface approximation
        rem = max(0.06, 1.0 - nx * nx - nz * nz)
        return hy - ry * math.sqrt(rem) - face_y_pad

    _surf_y = surf_y_fn if surf_y_fn is not None else _default_surf_y

    ew = rx * 0.118 * eye_scale
    eh = rz * 0.148 * eye_scale
    ed = ry * 0.036 * eye_scale

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z_off
        ey = _surf_y(ex - hx, ez - hz)
        yaw = sx * 0.22

        if light_rim:
            # Super clean thin off-white rim behind dark eye (for Panda's dark eye patch!)
            part_ellipsoid(
                f"{prefix}_EyeRing_{tag}",
                (ex, ey + ed * 0.28, ez),
                (ew * 1.24, ed * 0.65, eh * 1.20), 18, 12,
                mats["eye_ring_light"], eye_bone, arm, col, rot_xyz=(0.0, 0.0, yaw),
            )

        # Clean glossy solid charcoal-black rounded oval Kahoot eye
        part_ellipsoid(
            f"{prefix}_EyeDark_{tag}",
            (ex, ey - ed * 0.15, ez),
            (ew, ed, eh), 18, 12,
            mats["eye_dark"], eye_bone, arm, col, rot_xyz=(0.0, 0.0, yaw),
        )

        # ONE tiny subtle crisp white specular dot at upper-left
        part_ellipsoid(
            f"{prefix}_EyeGlint_{tag}",
            (ex - ew * 0.28, ey - ed * 0.92, ez + eh * 0.30),
            (ew * 0.24, ed * 0.36, eh * 0.21), 10, 8,
            mats["eye_glint"], eye_bone, arm, col, rot_xyz=(0.0, 0.0, yaw),
        )

    if has_nose:
        nz = hz + rz * (eye_z_off - 0.18)
        ny = _surf_y(0.0, nz - hz) - ry * 0.030
        part_ellipsoid(
            f"{prefix}_Nose", (hx, ny, nz),
            (rx * 0.088, ry * 0.068, rz * 0.060), 16, 12,
            mats[nose_key], eye_bone, arm, col,
        )

    if has_mouth:
        mz = hz + rz * (eye_z_off - 0.34)
        sw = rx * smile_width
        m_pts = []
        n_m = 7
        for i in range(n_m):
            t = (i / float(n_m - 1)) * 2.0 - 1.0
            mx = hx + t * sw
            if mouth_style == "smirk":
                curve = rz * smile_curve * (t * t + 0.38 * t)
            else:
                curve = rz * smile_curve * (t * t)
            mz_i = mz + curve - rz * (smile_curve * 0.35)
            my_i = _surf_y(mx - hx, mz_i - hz) - ry * 0.018
            mr = rz * (0.019 + 0.004 * (1.0 - abs(t)))
            m_pts.append((mx, my_i, mz_i, mr))
        part_lofted_tube(
            f"{prefix}_Mouth", m_pts, segs=10,
            mat=mats["mouth_dark"], bone=eye_bone, arm=arm, col=col, subdiv=2,
        )


def add_normal_face(prefix, arm, col, mats, head_ctr, head_radii,
                    eye_sep=0.34, eye_z_off=0.06, eye_scale=1.0,
                    has_nose=True, nose_key="nose_dark",
                    has_mouth=True, mouth_style="smile",
                    face_y_pad=0.004, light_rim=False,
                    smile_width=0.18, smile_curve=0.028,
                    eye_bone="Head", surf_y_fn=None, **_ignored):
    """Unified alias delegating directly to the iconic clean Kahoot! eye style."""
    return add_kahoot_eyes(
        prefix, arm, col, mats, head_ctr, head_radii,
        eye_sep=eye_sep, eye_z_off=eye_z_off, eye_scale=eye_scale,
        has_nose=has_nose, nose_key=nose_key,
        has_mouth=has_mouth, mouth_style=mouth_style,
        face_y_pad=face_y_pad, light_rim=light_rim,
        smile_width=smile_width, smile_curve=smile_curve,
        eye_bone=eye_bone, surf_y_fn=surf_y_fn,
    )


# ---------------------------------------------------------------------------
# Skeleton Builders (Blender 5.1, Local +X = World +X)
# ---------------------------------------------------------------------------
def create_quadruped_rig(name, col, body_z, head_pos, leg_xy, leg_top_z, ear_pos_l, tail_pos,
                         has_trunk=False, trunk_end=None):
    arm_d = bpy.data.armatures.new(f"{name}_ArmData")
    arm = bpy.data.objects.new(name, arm_d)
    _link(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')

    def add_bone(bname, head, tail, parent=None, roll=(0, -1, 0)):
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
        b.align_roll(Vector(roll))
        return b

    add_bone("Body", (0, 0, body_z), (0, 0, body_z + 0.10), None, (0, -1, 0))
    add_bone("Head", head_pos, (head_pos[0], head_pos[1], head_pos[2] + 0.12), "Body", (0, -1, 0))
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ep = (sx * abs(ear_pos_l[0]), ear_pos_l[1], ear_pos_l[2])
        add_bone(f"Ear.{side}", ep, (ep[0], ep[1], ep[2] + 0.08), "Head", (0, -1, 0))
    if has_trunk and trunk_end is not None:
        t0 = (0.0, head_pos[1] - 0.10, head_pos[2] + 0.01)
        add_bone("Trunk", t0, trunk_end, "Head", (0, 0, -1))
    add_bone("Tail", tail_pos, (tail_pos[0], tail_pos[1] + 0.12, tail_pos[2] + 0.06), "Body", (0, 0, -1))
    for tag, (lx, ly) in leg_xy.items():
        add_bone(f"Leg.{tag}", (lx, ly, leg_top_z), (lx, ly, 0.01), "Body", (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def create_biped_rig(name, col, body_z, head_pos, arm_pos_l, leg_x, leg_top_z,
                     ear_pos_l=None, tail_pos=None, has_trunk=False, trunk_end=None):
    arm_d = bpy.data.armatures.new(f"{name}_ArmData")
    arm = bpy.data.objects.new(name, arm_d)
    _link(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')

    def add_bone(bname, head, tail, parent=None, roll=(0, -1, 0)):
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
        b.align_roll(Vector(roll))
        return b

    add_bone("Body", (0, 0, body_z), (0, 0, body_z + 0.12), None, (0, -1, 0))
    add_bone("Head", head_pos, (head_pos[0], head_pos[1], head_pos[2] + 0.14), "Body", (0, -1, 0))
    if ear_pos_l is not None:
        for side, sx in [("L", 1.0), ("R", -1.0)]:
            ep = (sx * abs(ear_pos_l[0]), ear_pos_l[1], ear_pos_l[2])
            add_bone(f"Ear.{side}", ep, (ep[0], ep[1], ep[2] + 0.08), "Head", (0, -1, 0))
    if has_trunk and trunk_end is not None:
        t0 = (0.0, head_pos[1] - 0.10, head_pos[2] - 0.02)
        add_bone("Trunk", t0, trunk_end, "Head", (0, 0, -1))
    if tail_pos is not None:
        add_bone("Tail", tail_pos, (tail_pos[0], tail_pos[1] + 0.09, tail_pos[2] + 0.03), "Body", (0, 0, -1))
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ap = (sx * abs(arm_pos_l[0]), arm_pos_l[1], arm_pos_l[2])
        add_bone(f"Arm.{side}", ap, (ap[0] + sx * 0.02, ap[1], ap[2] - 0.11), "Body", (0, 1, 0))
        add_bone(f"Leg.{side}", (sx * leg_x, 0.0, leg_top_z), (sx * leg_x, 0.0, 0.01), "Body", (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


# ---------------------------------------------------------------------------
# Joyful Bouncy Kahoot! Animations (Idle, Walk, Sit, Emote)
# ---------------------------------------------------------------------------
def _apply_pose(arm, pose_deg, dz=0.0, dy=0.0):
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    arm.pose.bones["Body"].location = Vector((0.0, dz, -dy))
    for bname, rot_xyz in pose_deg.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_euler = Euler(tuple(math.radians(a) for a in rot_xyz), 'XYZ')


def _author_clip(arm, clip_name, keyframes):
    act = bpy.data.actions.new(f"{arm.name}_{clip_name}")
    arm.animation_data.action = act
    slot = act.slots.new(id_type='OBJECT', name=arm.name)
    arm.animation_data.action_slot = slot
    for frame, pose_deg, dz, dy in keyframes:
        _apply_pose(arm, pose_deg, dz, dy)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path='rotation_euler', frame=frame)
        arm.pose.bones["Body"].keyframe_insert(data_path='location', frame=frame)
    if hasattr(act, "layers") and len(act.layers) > 0:
        cb = act.layers[0].strips[0].channelbag(slot)
        if cb is not None:
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
    track = arm.animation_data.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, 1, act)
    strip.name = clip_name
    strip.action_slot = slot


def animate_quadruped(arm, sit_drop=0.055, is_elephant=False):
    arm.animation_data_create()
    idle_a = {"Head": (1, 1, 0), "Tail": (4, 0, -6)}
    idle_b = {"Head": (-2, -2, 0), "Tail": (8, 0, 8)}
    if is_elephant:
        idle_a["Trunk"] = (-5, 0, 0)
        idle_b["Trunk"] = (5, 0, 0)
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.005, 0.0), (49, idle_a, 0.0, 0.0)])

    w_a = {
        "Body": (2, 2, 0), "Head": (-2, -2, 0), "Tail": (8, 0, -12),
        "Leg.FL": (-24, 0, 0), "Leg.BR": (-24, 0, 0),
        "Leg.FR": (22, 0, 0),  "Leg.BL": (22, 0, 0),
    }
    w_b = {
        "Body": (2, -2, 0), "Head": (-2, 2, 0), "Tail": (8, 0, 12),
        "Leg.FR": (-24, 0, 0), "Leg.BL": (-24, 0, 0),
        "Leg.FL": (22, 0, 0),  "Leg.BR": (22, 0, 0),
    }
    if is_elephant:
        w_a["Trunk"] = (-8, 0, 0)
        w_b["Trunk"] = (6, 0, 0)
    _author_clip(arm, "Walk", [
        (1, w_a, 0.0, 0.0), (7, {}, 0.015, 0.0),
        (13, w_b, 0.0, 0.0), (19, {}, 0.015, 0.0), (25, w_a, 0.0, 0.0),
    ])

    sit_a = {
        "Body": (-20, 0, 0), "Head": (16, 0, 0), "Tail": (16, 0, -8),
        "Leg.FL": (18, 0, 0), "Leg.FR": (18, 0, 0),
        "Leg.BL": (-66, 0, 0), "Leg.BR": (-66, 0, 0),
    }
    sit_b = dict(sit_a)
    sit_b["Head"] = (14, 3, 0)
    sit_b["Tail"] = (16, 0, 8)
    _author_clip(arm, "Sit", [(1, sit_a, -sit_drop, 0.0), (25, sit_b, -sit_drop, 0.0), (49, sit_a, -sit_drop, 0.0)])

    em_a = {"Body": (0, 0, 0), "Head": (-3, 0, 0), "Tail": (16, 0, -14)}
    em_b = {"Body": (-5, 0, 0), "Head": (5, 4, 0), "Leg.FR": (-42, 0, -10), "Tail": (22, 0, 14)}
    if is_elephant:
        em_b["Trunk"] = (-38, 0, 0)
    _author_clip(arm, "Emote", [
        (1, em_a, 0.0, 0.0), (11, em_b, 0.0, 0.0), (21, em_a, 0.0, 0.0), (33, em_a, 0.0, 0.0),
    ])
    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


def animate_biped(arm, sit_drop=0.042, is_bird=False, is_elephant=False):
    """Unified joyful Kahoot! biped motion for all 8 upright bean mascots."""
    arm.animation_data_create()
    has_ears = "Ear.L" in arm.pose.bones
    has_tail = "Tail" in arm.pose.bones
    has_trunk = is_elephant or ("Trunk" in arm.pose.bones)

    idle_a = {"Head": (0, 0, -1.5), "Arm.L": (0, 0, 6), "Arm.R": (0, 0, -6)}
    idle_b = {"Head": (-1.5, 0, 1.5), "Arm.L": (0, 0, 11), "Arm.R": (0, 0, -11)}
    if has_tail:
        idle_a["Tail"] = (2, 0, -6)
        idle_b["Tail"] = (6, 0, 8)
    if has_trunk:
        idle_a["Trunk"] = (-5, 0, 0)
        idle_b["Trunk"] = (6, 0, 0)
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.008, 0.0), (49, idle_a, 0.0, 0.0)])

    tilt = 8 if is_bird else 6
    w_a = {
        "Body": (3, 4, tilt), "Head": (-2, -2, -tilt * 0.4),
        "Arm.L": (-20, 0, 18), "Arm.R": (18, 0, -14),
        "Leg.L": (-24, 0, 0), "Leg.R": (20, 0, 0),
    }
    w_b = {
        "Body": (3, -4, -tilt), "Head": (-2, 2, tilt * 0.4),
        "Arm.L": (18, 0, 14), "Arm.R": (-20, 0, -18),
        "Leg.R": (-24, 0, 0), "Leg.L": (20, 0, 0),
    }
    if has_tail:
        w_a["Tail"] = (6, 0, -14)
        w_b["Tail"] = (6, 0, 14)
    if has_trunk:
        w_a["Trunk"] = (-8, 0, 0)
        w_b["Trunk"] = (8, 0, 0)
    _author_clip(arm, "Walk", [
        (1, w_a, 0.0, 0.0), (7, {}, 0.020, 0.0),
        (13, w_b, 0.0, 0.0), (19, {}, 0.020, 0.0), (25, w_a, 0.0, 0.0),
    ])

    sit_a = {
        "Body": (-3, 0, 0), "Head": (2, 0, 0),
        "Leg.L": (-76, 0, 14), "Leg.R": (-76, 0, -14),
        "Arm.L": (-8, 0, 12), "Arm.R": (-8, 0, -12),
    }
    sit_b = dict(sit_a)
    sit_b["Head"] = (1, 0, 2.5)
    sit_b["Arm.L"] = (-8, 0, 16)
    sit_b["Arm.R"] = (-8, 0, -16)
    if has_tail:
        sit_a["Tail"] = (10, 0, -6)
        sit_b["Tail"] = (10, 0, 6)
    _author_clip(arm, "Sit", [(1, sit_a, -sit_drop, 0.0), (25, sit_b, -sit_drop, 0.0), (49, sit_a, -sit_drop, 0.0)])

    # Joyful Kahoot bounce + cheerful wave + ear/trunk wiggle!
    em_a = {"Head": (0, 0, 0), "Arm.R": (0, 0, -8), "Arm.L": (0, 0, 8)}
    em_w1 = {"Head": (-3, -3, 0), "Arm.R": (-20, 0, -112), "Arm.L": (0, 0, 14)}
    em_w2 = {"Head": (-3, 3, 0), "Arm.R": (-20, 0, -84), "Arm.L": (0, 0, 14)}
    if has_ears:
        em_w1["Ear.L"] = (0, 0, -8)
        em_w1["Ear.R"] = (0, 0, 8)
        em_w2["Ear.L"] = (0, 0, 6)
        em_w2["Ear.R"] = (0, 0, -6)
    if has_trunk:
        em_w1["Trunk"] = (-34, 0, 0)
        em_w2["Trunk"] = (-16, 0, 0)
    if has_tail:
        em_w1["Tail"] = (14, 0, -16)
        em_w2["Tail"] = (14, 0, 16)
    _author_clip(arm, "Emote", [
        (1, em_a, 0.0, 0.0), (9, em_w1, 0.022, 0.0), (17, em_w2, 0.004, 0.0),
        (25, em_w1, 0.020, 0.0), (33, em_a, 0.0, 0.0),
    ])
    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


def set_char_clip_frame(arm, clip_name, frame):
    track = next((t for t in arm.animation_data.nla_tracks if t.name == clip_name), None)
    if track is None:
        return
    strip = track.strips[0]
    arm.animation_data.action = strip.action
    arm.animation_data.action_slot = strip.action_slot
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def restore_char_nla_mode(arm):
    arm.animation_data.action = None
    for t in arm.animation_data.nla_tracks:
        t.mute = False


def freeze_char_pose(arm, clip, frame):
    set_char_clip_frame(arm, clip, frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_eval = arm.evaluated_get(depsgraph)
    frozen = {pb.name: (pb.location.copy(), pb.rotation_euler.copy()) for pb in arm_eval.pose.bones}
    arm.animation_data_clear()
    for bname, (lv, re) in frozen.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.location = lv
            pb.rotation_euler = re
    bpy.context.view_layer.update()
