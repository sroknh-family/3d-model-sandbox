"""
Shared Blender 5.1 core for the Kahoot!-Style Human Classroom Avatars Pack
(8 unified cute chibi-bean human avatars in 2D + 3D matching the exact clean
v3.0 Kahoot! vinyl-toy aesthetic: glossy dark oval eyes + one tiny glint dot,
ZERO sclera staring rings, ZERO human irises, ZERO lashes, ZERO blush!).

5 embedded Blender 5.1 Slotted-Action NLA clips per character:
  - Idle      (frames 1..49, looping) — calm friendly breath & gentle sway
  - Walk      (frames 1..25, looping) — snappy bouncy Kahoot stride
  - Sit       (frames 1..49, looping) — clean seated pose grounded at Z=0.000
  - Sit_Write (frames 1..49, looping) — seated pose leaning forward writing
  - Emote     (frames 1..33, looping) — joyful Kahoot bounce + cheerful wave

Coordinate conventions (Meters, Z-up, front faces -Y -> +Z in glTF/GLB):
  - Character's LEFT  = +X
  - Character's RIGHT = -X
  - Lowest shoe sole rests flush at Z = 0.000 in Idle.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


HUMAN_ANIMATIONS = [
    {"name": "Idle",      "frames": 49, "fps": 24, "loop": True},
    {"name": "Walk",      "frames": 25, "fps": 24, "loop": True},
    {"name": "Sit",       "frames": 49, "fps": 24, "loop": True},
    {"name": "Sit_Write", "frames": 49, "fps": 24, "loop": True},
    {"name": "Emote",     "frames": 33, "fps": 24, "loop": True},
]


# ---------------------------------------------------------------------------
# Color & Satin-Matte Kahoot! Vinyl Material Factory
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


def build_human_materials():
    m = {}
    # Iconic clean Kahoot! eyes & mouth (NO sclera rings, NO irises, NO lashes, NO blush!)
    m["eye_dark"] = _vinyl_mat("H_EyeDark", _srgb_hex("#151822"), roughness=0.12, spec=0.72, coat=0.45, sss=0.0)
    m["eye_glint"] = _vinyl_mat("H_EyeGlint", _srgb_hex("#FFFFFF"), roughness=0.10, spec=0.40, coat=0.10, sss=0.0)
    m["mouth_dark"] = _vinyl_mat("H_MouthDark", _srgb_hex("#261F24"), roughness=0.42, spec=0.20, coat=0.0, sss=0.0)

    # 4 warm natural skin tones
    m["skin_kh_light"] = _vinyl_mat("H_SkinKhLight", _srgb_hex("#F2C9A4"), roughness=0.42, sss=0.12)
    m["skin_kh_warm"] = _vinyl_mat("H_SkinKhWarm", _srgb_hex("#E5B38A"), roughness=0.42, sss=0.12)
    m["skin_peach"] = _vinyl_mat("H_SkinPeach", _srgb_hex("#F6D2B8"), roughness=0.42, sss=0.12)
    m["skin_tan"] = _vinyl_mat("H_SkinTan", _srgb_hex("#D8A27A"), roughness=0.42, sss=0.12)

    # Glossy smooth sculpted vinyl hair tones
    m["hair_black"] = _vinyl_mat("H_HairBlack", _srgb_hex("#1C1F2A"), roughness=0.30, coat=0.18, sss=0.0)
    m["hair_dark_brown"] = _vinyl_mat("H_HairDarkBrown", _srgb_hex("#432D22"), roughness=0.32, coat=0.16, sss=0.0)
    m["hair_chestnut"] = _vinyl_mat("H_HairChestnut", _srgb_hex("#693D26"), roughness=0.32, coat=0.16, sss=0.0)

    # Cambodian school & modern Kahoot! outfit fabrics
    m["shirt_white"] = _vinyl_mat("H_ShirtWhite", _srgb_hex("#F6F7FA"), roughness=0.48, coat=0.04)
    m["shirt_sky"] = _vinyl_mat("H_ShirtSky", _srgb_hex("#7FB8E8"), roughness=0.46, coat=0.04)
    m["kh_blouse_gold"] = _vinyl_mat("H_KhBlouseGold", _srgb_hex("#F6E9CE"), roughness=0.44, coat=0.06)
    m["navy_uniform"] = _vinyl_mat("H_NavyUniform", _srgb_hex("#1E3056"), roughness=0.50, coat=0.02)
    m["sampot_maroon"] = _vinyl_mat("H_SampotMaroon", _srgb_hex("#7A1D35"), roughness=0.42, coat=0.08)
    m["hoodie_purple"] = _vinyl_mat("H_HoodiePurple", _srgb_hex("#46178F"), roughness=0.48, coat=0.04)
    m["teal_sport"] = _vinyl_mat("H_TealSport", _srgb_hex("#0FA3A3"), roughness=0.46, coat=0.05)
    m["vest_mustard"] = _vinyl_mat("H_VestMustard", _srgb_hex("#F2B705"), roughness=0.48, coat=0.04)
    m["sweater_coral"] = _vinyl_mat("H_SweaterCoral", _srgb_hex("#F25C19"), roughness=0.48, coat=0.04)
    m["cream"] = _vinyl_mat("H_Cream", _srgb_hex("#FCF6E8"), roughness=0.46, coat=0.04)
    m["denim_blue"] = _vinyl_mat("H_DenimBlue", _srgb_hex("#355C8C"), roughness=0.52, coat=0.02)
    m["charcoal_pants"] = _vinyl_mat("H_CharcoalPants", _srgb_hex("#2A2F3D"), roughness=0.50, coat=0.02)
    m["kahoot_blue"] = _vinyl_mat("H_KahootBlue", _srgb_hex("#1368CE"), roughness=0.38, coat=0.08)
    m["accent_red"] = _vinyl_mat("H_AccentRed", _srgb_hex("#E21B3C"), roughness=0.38, coat=0.08)
    m["accent_yellow"] = _vinyl_mat("H_AccentYellow", _srgb_hex("#FFA602"), roughness=0.38, coat=0.08)
    m["gold"] = _vinyl_mat("H_Gold", _srgb_hex("#F2B705"), roughness=0.22, metallic=0.88, spec=0.68, coat=0.14, sss=0.0)
    m["shoe_white"] = _vinyl_mat("H_ShoeWhite", _srgb_hex("#F4F5F8"), roughness=0.34, coat=0.12)
    m["shoe_dark"] = _vinyl_mat("H_ShoeDark", _srgb_hex("#1E222D"), roughness=0.32, coat=0.16)
    m["backpack_brown"] = _vinyl_mat("H_BackpackBrown", _srgb_hex("#36455E"), roughness=0.52, coat=0.04)
    m["glasses_frame"] = _vinyl_mat("H_GlassesFrame", _srgb_hex("#202430"), roughness=0.22, metallic=0.65, spec=0.60, coat=0.20, sss=0.0)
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
            t2, t3 = t * t, t * t * t
            pos = 0.5 * (
                (2.0 * p1) + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            rad = 0.5 * (
                (2.0 * r1) + (-r0 + r2) * t
                + (2.0 * r0 - 5.0 * r1 + 4.0 * r2 - r3) * t2
                + (-r0 + 3.0 * r1 - 3.0 * r2 + r3) * t3
            )
            out.append((pos, max(0.0012, rad)))
    out.append((pts[-1][0], max(0.0012, pts[-1][1])))
    return out


# ---------------------------------------------------------------------------
# Smooth Sculpted Primitives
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


def part_skirt_cone(name, z_top, z_bot, r_top_x, r_top_y, r_bot_x, r_bot_y,
                    seg_u, seg_v, mat, bone, arm, col, pleat_amp=0.0, pleats=10):
    """Smooth rounded A-line skirt or traditional sampot shell with soft closed caps."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    rings = []
    for iv in range(seg_v + 1):
        t = iv / float(seg_v)  # 0 top .. 1 bottom
        z = z_top * (1.0 - t) + z_bot * t
        curve = t ** 0.85
        rx = r_top_x * (1.0 - curve) + r_bot_x * curve
        ry = r_top_y * (1.0 - curve) + r_bot_y * curve
        ring = []
        for iu in range(seg_u):
            ang = (iu / float(seg_u)) * 2.0 * math.pi
            pl = 1.0 + pleat_amp * t * math.cos(pleats * ang)
            ring.append(bm.verts.new((rx * pl * math.cos(ang), ry * pl * math.sin(ang), z)))
        rings.append(ring)
    for iv in range(seg_v):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(seg_u):
            iun = (iu + 1) % seg_u
            bm.faces.new((ra[iu], rb[iu], rb[iun], ra[iun]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


def part_hair_cap(name, head_ctr, head_radii, mat, bone, arm, col,
                  back_drop=0.32, front_lift=0.36, pad=0.012, seg_u=36, seg_v=24):
    """Smooth sculpted vinyl hair dome hugging the head crown with a clean high
    front hairline (NEVER covers the eyes!) and fuller rounded back."""
    hx, hy, hz = head_ctr
    rx, ry, rz = head_radii
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    _link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    # Trim lower front verts cleanly above forehead hairline; keep back fuller
    del_verts = []
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Blend hairline height smoothly from front (-Y) to back (+Y)
        front_fac = max(0.0, min(1.0, (-ny + 0.35) / 1.15))
        min_z = -back_drop * (1.0 - front_fac) + front_lift * front_fac
        if nz < min_z:
            # Push lower skirt gently inward & clamp to hairline to form clean rounded cap
            v.co = Vector((nx * (rx + pad) + hx, ny * (ry + pad) + hy, min_z * (rz + pad) + hz))
            del_verts.append(v)
        else:
            bump = 1.0 + 0.04 * (1.0 - abs(nx)) * max(0.0, nz)
            v.co = Vector((nx * (rx + pad) * bump + hx, ny * (ry + pad) * bump + hy, nz * (rz + pad) * bump + hz))
    # Instead of deleting & leaving jagged holes, build clean closed inner shell via solidify-style extrusion?
    # Simpler & razor-smooth: push clamped bottom vertices slightly inside the head so zero ragged boundary!
    for v in del_verts:
        d = Vector((v.co.x - hx, v.co.y - hy, v.co.z - hz))
        if d.length > 1e-5:
            v.co = Vector((hx, hy, hz)) + d.normalized() * (min(rx, ry) * 0.80)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _bind(obj, arm, bone)
    return obj


# ---------------------------------------------------------------------------
# Clean Kahoot! Human Head, Base Body, Face & Glasses Helpers
# ---------------------------------------------------------------------------
def build_human_base(prefix, arm, col, mats, skin_key="skin_kh_light",
                     shirt_key="shirt_white", pants_key="navy_uniform",
                     shoe_key="shoe_dark", skirt_mode=False,
                     skirt_mat_key=None, skirt_pleats=0.0):
    """Builds the cohesive Kahoot!-style chibi-bean human base:
      - Head center (0, 0, 0.348), radii (0.128, 0.120, 0.116)
      - Small cute rounded side ears + subtle neck plug
      - Smooth capsule upper shirt torso + lower pants/skirt shell
      - Soft tapered sleeves + rounded hands (Arm.L / Arm.R)
      - Short stubby legs + rounded grounded shoes flush at Z=0.000 (Leg.L / Leg.R)"""
    skin = mats[skin_key]
    shirt = mats[shirt_key]
    pants = mats[pants_key]
    shoe = mats[shoe_key]

    head_ctr = (0.0, 0.0, 0.348)
    head_r = (0.128, 0.120, 0.116)

    # Smooth big friendly rounded head
    part_ellipsoid(f"{prefix}_Head", head_ctr, head_r, 36, 26, skin, "Head", arm, col)

    # Small cute rounded side ears
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(
            f"{prefix}_Ear_{tag}", (sx * 0.124, 0.004, 0.340), (0.022, 0.018, 0.028),
            16, 12, skin, "Head", arm, col,
        )

    # Short clean neck connector tucked smoothly under head & collar
    part_ellipsoid(f"{prefix}_Neck", (0.0, 0.0, 0.244), (0.044, 0.042, 0.036), 20, 14, skin, "Body", arm, col)

    # Smooth rounded shirt torso (upper capsule)
    part_ellipsoid(f"{prefix}_Torso", (0.0, 0.0, 0.178), (0.098, 0.078, 0.078), 32, 22, shirt, "Body", arm, col)

    # Lower hips / pants OR smooth A-line skirt/sampot
    if skirt_mode:
        sk_mat = mats[skirt_mat_key or pants_key]
        part_skirt_cone(
            f"{prefix}_Skirt", z_top=0.142, z_bot=0.056,
            r_top_x=0.086, r_top_y=0.070, r_bot_x=0.118, r_bot_y=0.094,
            seg_u=36, seg_v=12, mat=sk_mat, bone="Body", arm=arm, col=col,
            pleat_amp=skirt_pleats, pleats=12,
        )
    else:
        part_ellipsoid(f"{prefix}_Hips", (0.0, 0.0, 0.122), (0.092, 0.076, 0.054), 28, 18, pants, "Body", arm, col)

    # Short tapered arms + rounded cute hands
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_lofted_tube(
            f"{prefix}_Arm_{tag}",
            [
                (sx * 0.078, 0.0, 0.214, 0.030),
                (sx * 0.122, -0.004, 0.176, 0.026),
                (sx * 0.138, -0.010, 0.142, 0.022),
            ],
            segs=16, mat=shirt, bone=f"Arm.{tag}", arm=arm, col=col, subdiv=3,
        )
        part_ellipsoid(
            f"{prefix}_Hand_{tag}", (sx * 0.142, -0.012, 0.128), (0.024, 0.022, 0.024),
            16, 12, skin, f"Arm.{tag}", arm, col,
        )

    # Short stubby legs + rounded grounded shoes flush at Z = 0.000
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        leg_mat = skin if skirt_mode else pants
        part_lofted_tube(
            f"{prefix}_Leg_{tag}",
            [
                (sx * 0.048, 0.0, 0.112, 0.035),
                (sx * 0.048, 0.0, 0.064, 0.030),
                (sx * 0.048, 0.0, 0.026, 0.027),
            ],
            segs=16, mat=leg_mat, bone=f"Leg.{tag}", arm=arm, col=col, subdiv=3,
        )
        part_ellipsoid(
            f"{prefix}_Shoe_{tag}", (sx * 0.048, -0.016, 0.020), (0.034, 0.050, 0.024),
            20, 14, shoe, f"Leg.{tag}", arm=arm, col=col, flatten_bottom_z=0.0,
        )

    return head_ctr, head_r


def add_human_kahoot_face(prefix, arm, col, mats, head_ctr, head_r,
                          skin_key="skin_kh_light", eye_sep=0.35, eye_z_off=0.01,
                          eye_scale=1.0, smile_width=0.17, smile_curve=0.028):
    """Exact clean Kahoot! human face: glossy dark oval eyes + 1 tiny glint dot,
    subtle tiny skin-tone button nose, gentle curved closed smile.
    NO white sclera rings, NO irises, NO lashes, NO eyebrows, NO blush!"""
    hx, hy, hz = head_ctr
    rx, ry, rz = head_r

    def _surf_y(dx, dz):
        nx = max(-0.90, min(0.90, dx / rx))
        nz = max(-0.90, min(0.90, dz / rz))
        return hy - ry * math.sqrt(max(0.05, 1.0 - nx * nx - nz * nz)) - 0.0025

    ew = rx * 0.116 * eye_scale
    eh = rz * 0.150 * eye_scale
    ed = ry * 0.034 * eye_scale

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z_off
        ey = _surf_y(ex - hx, ez - hz)
        yaw = sx * 0.22
        part_ellipsoid(
            f"{prefix}_EyeDark_{tag}", (ex, ey - ed * 0.15, ez),
            (ew, ed, eh), 18, 12, mats["eye_dark"], "Head", arm, col, rot_xyz=(0.0, 0.0, yaw),
        )
        part_ellipsoid(
            f"{prefix}_EyeGlint_{tag}", (ex - ew * 0.28, ey - ed * 0.90, ez + eh * 0.30),
            (ew * 0.24, ed * 0.36, eh * 0.21), 10, 8, mats["eye_glint"], "Head", arm, col, rot_xyz=(0.0, 0.0, yaw),
        )

    # Subtle cute skin-colored button nose
    nz = hz + rz * (eye_z_off - 0.18)
    ny = _surf_y(0.0, nz - hz) - 0.002
    part_ellipsoid(
        f"{prefix}_Nose", (hx, ny, nz),
        (0.011, 0.011, 0.009), 12, 10, mats[skin_key], "Head", arm, col,
    )

    # Gentle closed Kahoot smile
    mz = hz + rz * (eye_z_off - 0.36)
    sw = rx * smile_width
    m_pts = []
    for i in range(7):
        t = (i / 6.0) * 2.0 - 1.0
        mx = hx + t * sw
        mz_i = mz + rz * smile_curve * (t * t - 0.35)
        my_i = _surf_y(mx - hx, mz_i - hz) - 0.002
        m_pts.append((mx, my_i, mz_i, 0.0028 + 0.0006 * (1.0 - abs(t))))
    part_lofted_tube(f"{prefix}_Mouth", m_pts, segs=8, mat=mats["mouth_dark"], bone="Head", arm=arm, col=col, subdiv=2)


def part_glasses(prefix, arm, col, mats, head_ctr, head_r, eye_sep=0.35, eye_z_off=0.01,
                 shape="round"):
    """Slim crisp open wireframe glasses positioned cleanly in front of eyes."""
    hx, hy, hz = head_ctr
    rx, ry, rz = head_r
    fy = hy - ry - 0.012
    ez = hz + rz * eye_z_off
    gx_off = rx * eye_sep
    frame_mat = mats["glasses_frame"]
    r_w = 0.029 if shape == "round" else 0.032
    r_h = 0.029 if shape == "round" else 0.024
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ring_torus(
            f"{prefix}_GlassRim_{tag}",
            (hx + sx * gx_off, fy, ez),
            major_rx=r_w, major_ry=r_h, minor_r=0.0036, minor_rz=0.0038,
            seg_u=28, seg_v=10, mat=frame_mat, bone="Head", arm=arm, col=col,
            rot_xyz=(math.pi * 0.5, 0.0, sx * 0.16),
        )
        # Side temple arm running back to ear
        part_lofted_tube(
            f"{prefix}_GlassArm_{tag}",
            [
                (hx + sx * (gx_off + r_w - 0.002), fy + 0.004, ez + 0.004, 0.0030),
                (hx + sx * 0.125, -0.020, ez - 0.002, 0.0028),
                (hx + sx * 0.125, 0.010, ez - 0.008, 0.0026),
            ],
            segs=8, mat=frame_mat, bone="Head", arm=arm, col=col, subdiv=2,
        )
    # Slim bridge connecting rims
    part_lofted_tube(
        f"{prefix}_GlassBridge",
        [
            (hx - gx_off + r_w - 0.002, fy - 0.002, ez + 0.004, 0.0032),
            (hx, fy - 0.005, ez + 0.006, 0.0032),
            (hx + gx_off - r_w + 0.002, fy - 0.002, ez + 0.004, 0.0032),
        ],
        segs=8, mat=frame_mat, bone="Head", arm=arm, col=col, subdiv=2,
    )


# ---------------------------------------------------------------------------
# Skeleton & 5-Clip Blender 5.1 Slotted Action Animations
# ---------------------------------------------------------------------------
def create_human_rig(name, col, has_hair_tail=False, tail_pos=(0.0, 0.12, 0.35)):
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

    add_bone("Body", (0, 0, 0.145), (0, 0, 0.255), None, (0, -1, 0))
    add_bone("Head", (0, 0, 0.260), (0, 0, 0.440), "Body", (0, -1, 0))
    if has_hair_tail:
        add_bone("HairTail", tail_pos, (tail_pos[0], tail_pos[1] + 0.08, tail_pos[2] - 0.04), "Head", (0, 0, -1))
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        add_bone(f"Arm.{side}", (sx * 0.082, 0.0, 0.215), (sx * 0.140, -0.010, 0.128), "Body", (0, 1, 0))
        add_bone(f"Leg.{side}", (sx * 0.048, 0.0, 0.112), (sx * 0.048, 0.0, 0.005), "Body", (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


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


def animate_human(arm, sit_drop=0.056):
    arm.animation_data_create()
    has_ht = "HairTail" in arm.pose.bones

    idle_a = {"Head": (1, 0, -2), "Arm.L": (0, 0, 5), "Arm.R": (0, 0, -5)}
    idle_b = {"Head": (-1.5, 0, 2), "Arm.L": (0, 0, 9), "Arm.R": (0, 0, -9)}
    if has_ht:
        idle_a["HairTail"] = (3, 0, -4)
        idle_b["HairTail"] = (-3, 0, 4)
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.006, 0.0), (49, idle_a, 0.0, 0.0)])

    w_a = {
        "Body": (3, 3, 4), "Head": (-2, -2, -3),
        "Arm.L": (-26, 0, 12), "Arm.R": (22, 0, -10),
        "Leg.L": (-28, 0, 0),  "Leg.R": (24, 0, 0),
    }
    w_b = {
        "Body": (3, -3, -4), "Head": (-2, 2, 3),
        "Arm.L": (22, 0, 10),  "Arm.R": (-26, 0, -12),
        "Leg.R": (-28, 0, 0),  "Leg.L": (24, 0, 0),
    }
    if has_ht:
        w_a["HairTail"] = (8, 0, -8)
        w_b["HairTail"] = (8, 0, 8)
    _author_clip(arm, "Walk", [
        (1, w_a, 0.0, 0.0), (7, {}, 0.016, 0.0),
        (13, w_b, 0.0, 0.0), (19, {}, 0.016, 0.0), (25, w_a, 0.0, 0.0),
    ])

    sit_a = {
        "Body": (-2, 0, 0), "Head": (2, 0, 0),
        "Leg.L": (-82, 0, 8), "Leg.R": (-82, 0, -8),
        "Arm.L": (-16, 0, 10), "Arm.R": (-16, 0, -10),
    }
    sit_b = dict(sit_a)
    sit_b["Head"] = (1, 0, 2.5)
    _author_clip(arm, "Sit", [(1, sit_a, -sit_drop, 0.0), (25, sit_b, -sit_drop, 0.0), (49, sit_a, -sit_drop, 0.0)])

    sw_a = {
        "Body": (8, 0, 0), "Head": (12, 0, 0),
        "Leg.L": (-82, 0, 8), "Leg.R": (-82, 0, -8),
        "Arm.L": (-48, 0, 14), "Arm.R": (-56, 0, -18),
    }
    sw_b = dict(sw_a)
    sw_b["Arm.R"] = (-48, 0, -6)
    _author_clip(arm, "Sit_Write", [(1, sw_a, -sit_drop, 0.0), (13, sw_b, -sit_drop, 0.0), (25, sw_a, -sit_drop, 0.0), (37, sw_b, -sit_drop, 0.0), (49, sw_a, -sit_drop, 0.0)])

    em_a = {"Head": (0, 0, 0), "Arm.R": (0, 0, -6), "Arm.L": (0, 0, 6)}
    # Raise right arm UP & forward-outward beside cheek to wave cheerfully!
    em_w1 = {"Head": (-3, -3, 0), "Arm.R": (-128, 0, -28), "Arm.L": (0, 0, 14)}
    em_w2 = {"Head": (-3, 3, 0), "Arm.R": (-108, 0, -4), "Arm.L": (0, 0, 14)}
    if has_ht:
        em_w1["HairTail"] = (-10, 0, 8)
        em_w2["HairTail"] = (6, 0, -8)
    _author_clip(arm, "Emote", [
        (1, em_a, 0.0, 0.0), (9, em_w1, 0.020, 0.0), (17, em_w2, 0.004, 0.0),
        (25, em_w1, 0.018, 0.0), (33, em_a, 0.0, 0.0),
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
