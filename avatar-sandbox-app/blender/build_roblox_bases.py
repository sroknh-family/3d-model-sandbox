"""
Build & export the 5 Iconic Roblox R15 Base Avatars + 5 Dark-Slate Studio Previews:
  1. public/avatars/bases/base_roblox_noob.glb    + previews/base_roblox_noob.png
  2. public/avatars/bases/base_roblox_student.glb + previews/base_roblox_student.png
  3. public/avatars/bases/base_roblox_bacon.glb   + previews/base_roblox_bacon.png
  4. public/avatars/bases/base_roblox_cat.glb     + previews/base_roblox_cat.png
  5. public/avatars/bases/base_roblox_axolotl.glb + previews/base_roblox_axolotl.png

Art direction:
  - Iconic beveled blocky Roblox R15 silhouettes
  - Glossy-satin SmoothPlastic shading (roughness=0.34, spec=0.45, coat=0.14), ZERO noise textures
  - Exact 22-bone SharedRig hierarchy & order (matching base_human.glb / cartoon_rig_core.py)
  - ALL 5 animation clips: idle, walk, sit_down, sitting, wave
  - Feet flush at Z = 0.000, Tail anchor at TAIL_OPENING_CTR = (0.0, 0.102, 0.448)
  - Dark-slate studio previews (512x512, #1E222B background)

Does NOT modify cartoon_rig_core.py or any existing GLBs.
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import cartoon_rig_core as C

# Exact Roblox R15 Coordinate Spec (Blender Z-up, front -Y)
ROBLOX_HEAD_CTR = (0.0, 0.0, 0.892)
ROBLOX_HEAD_R = 0.118
ROBLOX_HEAD_H = 0.228          # Z = 0.778 .. 1.006
ROBLOX_HEAD_BEVEL = 0.032
TAIL_OPENING_CTR = C.TAIL_OPENING_CTR  # (0.0, 0.102, 0.448)

HEAD_Z_MIN = ROBLOX_HEAD_CTR[2] - ROBLOX_HEAD_H * 0.5  # 0.778
HEAD_Z_MAX = ROBLOX_HEAD_CTR[2] + ROBLOX_HEAD_H * 0.5  # 1.006


# ---------------------------------------------------------------------------
# Scene & SmoothPlastic Materials
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_plastic(name, hex_color, roughness=0.34, spec=0.45, coat=0.14):
    """Iconic glossy-satin Roblox SmoothPlastic material (zero noise textures)."""
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*C.srgb_hex(hex_color), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.22
    return m


def build_roblox_materials():
    return {
        # Shared face ink & glossy highlights
        "face_black":     make_plastic("M_RbxFaceBlack", "#17171B", roughness=0.16, spec=0.65, coat=0.38),
        "face_white":     make_plastic("M_RbxFaceWhite", "#FFFFFF", roughness=0.12, spec=0.55, coat=0.25),
        "face_tongue":    make_plastic("M_RbxTongue", "#EE6B7E", roughness=0.30, spec=0.45, coat=0.18),
        "face_blush":     make_plastic("M_RbxBlush", "#FF8FB0", roughness=0.38, spec=0.35, coat=0.08),
        "face_nose_pink": make_plastic("M_RbxNosePink", "#FF92AD", roughness=0.28, spec=0.48, coat=0.20),
        "axo_iris":       make_plastic("M_RbxAxoIris", "#FF6B9E", roughness=0.14, spec=0.65, coat=0.40),
        "axo_star":       make_plastic("M_RbxAxoStar", "#FFF9F0", roughness=0.12, spec=0.55, coat=0.30),
        # Noob (classic BrickColors)
        "noob_yellow":    make_plastic("M_NoobYellow", "#F5CD30"),
        "noob_blue":      make_plastic("M_NoobBlue", "#0D69AC"),
        "noob_green":     make_plastic("M_NoobGreen", "#A4BD47"),
        # Student
        "stu_skin":       make_plastic("M_StuSkin", "#FAD5B8"),
        "stu_navy":       make_plastic("M_StuNavy", "#2F4368"),
        "stu_shorts":     make_plastic("M_StuShorts", "#23324D"),
        "stu_trim":       make_plastic("M_StuTrim", "#E8EEF7"),
        "stu_accent":     make_plastic("M_StuAccent", "#4E78C4"),
        "stu_hair":       make_plastic("M_StuHair", "#3E261C"),
        "stu_hair_dk":    make_plastic("M_StuHairDk", "#2D1A12"),
        # Bacon Pro
        "bac_skin":       make_plastic("M_BacSkin", "#F3C8A6"),
        "bac_hair":       make_plastic("M_BacHair", "#6E4128"),
        "bac_hair_dk":    make_plastic("M_BacHairDk", "#512E1A"),
        "bac_hair_hi":    make_plastic("M_BacHairHi", "#855133"),
        "bac_torso":      make_plastic("M_BacTorso", "#2C303A"),
        "bac_trim":       make_plastic("M_BacTrim", "#474E5E"),
        "bac_denim":      make_plastic("M_BacDenim", "#2D4F8C"),
        "bac_denim_dk":   make_plastic("M_BacDenimDk", "#223D6D"),
        "bac_shoe":       make_plastic("M_BacShoe", "#23262E"),
        # Blox Cat
        "cat_slate":      make_plastic("M_RbxCatSlate", "#5C7394"),
        "cat_slate_dk":   make_plastic("M_RbxCatSlateDk", "#495C78"),
        "cat_cream":      make_plastic("M_RbxCatCream", "#FFF4E2"),
        "cat_ear_in":     make_plastic("M_RbxCatEarIn", "#F5A8BA"),
        "cat_whisker":    make_plastic("M_RbxCatWhisker", "#232732"),
        # Blox Axolotl
        "axo_pink":       make_plastic("M_RbxAxoPink", "#FFB3CA"),
        "axo_cream":      make_plastic("M_RbxAxoCream", "#FFF4EA"),
        "axo_gill":       make_plastic("M_RbxAxoGill", "#FF6B97"),
        "axo_gill_dk":    make_plastic("M_RbxAxoGillDk", "#E64E7C"),
        "axo_paw":        make_plastic("M_RbxAxoPaw", "#FF9DBB"),
    }


# ---------------------------------------------------------------------------
# Crisp Beveled Blocky Roblox Primitives
# ---------------------------------------------------------------------------
def set_smooth_weighted(obj, mat, smooth=True):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = smooth


def make_beveled_box(name, center, size, bevel, mat, col, segments=2, rot_xyz=(0.0, 0.0, 0.0), flatten_bottom_z=None, bevel_affect='EDGES'):
    """Crisp beveled Roblox R15 rectangular block."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    sx, sy, sz = size
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    max_bev = min(sx, sy, sz) * 0.44
    b_amt = min(bevel, max_bev)
    if b_amt > 1e-5:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=b_amt,
            offset_type='OFFSET',
            segments=segments,
            profile=0.5,
            affect=bevel_affect,
            clamp_overlap=True,
        )
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        p = rot_m @ v.co + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def make_beveled_box_z(name, z0, z1, width, depth, bevel, mat, col, x=0.0, y=0.0, segments=2, rot_xyz=(0.0, 0.0, 0.0), flatten_bottom_z=None):
    return make_beveled_box(
        name,
        center=(x, y, 0.5 * (z0 + z1)),
        size=(width, depth, z1 - z0),
        bevel=bevel,
        mat=mat,
        col=col,
        segments=segments,
        rot_xyz=rot_xyz,
        flatten_bottom_z=flatten_bottom_z,
    )


def make_cylinder_z(name, z0, z1, radius, segs, mat, col, x=0.0, y=0.0):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    h = z1 - z0
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=h)
    zc = 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co += Vector((x, y, zc))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def make_roblox_head(name, mat, col, ctr=ROBLOX_HEAD_CTR, radius=ROBLOX_HEAD_R, height=ROBLOX_HEAD_H, bevel_r=ROBLOX_HEAD_BEVEL, segs=28, cap_rings=4):
    """Iconic Roblox rounded vertical cylinder head with smooth beveled/domed top & bottom caps."""
    cx, cy, cz = ctr
    half_h = height * 0.5
    straight_half = half_h - bevel_r
    inner_r = radius - bevel_r

    profile = []
    # Bottom domed cap (from small center ring out to vertical wall)
    for i in range(cap_rings + 1):
        a = -math.pi * 0.5 + (i / float(cap_rings)) * (math.pi * 0.5)
        r = inner_r + bevel_r * math.cos(a)
        z = cz - straight_half + bevel_r * math.sin(a)
        if i == 0:
            # Tiny flat/soft bottom ring
            profile.append((max(0.012, inner_r * 0.55), cz - half_h))
        else:
            profile.append((r, z))
    # Subtle mid cylinder ring so side shading stays ultra-clean
    profile.append((radius, cz))
    # Top domed cap
    for i in range(cap_rings + 1):
        a = (i / float(cap_rings)) * (math.pi * 0.5)
        r = inner_r + bevel_r * math.cos(a)
        z = cz + straight_half + bevel_r * math.sin(a)
        if i == cap_rings:
            profile.append((max(0.012, inner_r * 0.55), cz + half_h))
        else:
            profile.append((r, z))

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([
            bm.verts.new((cx + r * math.cos((s / float(segs)) * 2.0 * math.pi),
                          cy + r * math.sin((s / float(segs)) * 2.0 * math.pi),
                          z))
            for s in range(segs)
        ])
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


# ---------------------------------------------------------------------------
# Conformed Cylinder Face Decal Helpers (front -Y wall of R=0.118 cylinder)
# ---------------------------------------------------------------------------
def cyl_pt(x, z, r=ROBLOX_HEAD_R, offset=0.004):
    """Point proud of the vertical Roblox cylinder face (-Y)."""
    # Map horizontal x along the cylinder arc cleanly
    theta = max(-1.15, min(1.15, x / r))
    rr = r + offset
    return Vector((rr * math.sin(theta), -rr * math.cos(theta), z))


def make_face_oval(name, x_c, z_c, rx, rz, mat, col, offset=0.0042, thickness=0.0028, segs=12, rot_2d=0.0):
    """Conformed curved oval plaque sitting proud of the cylinder face."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    ca, sa = math.cos(rot_2d), math.sin(rot_2d)

    back_ring = []
    front_ring = []
    for s in range(segs):
        a = (s / float(segs)) * 2.0 * math.pi
        lx = rx * math.cos(a)
        lz = rz * math.sin(a)
        ux = x_c + lx * ca - lz * sa
        uz = z_c + lx * sa + lz * ca
        back_ring.append(bm.verts.new(cyl_pt(ux, uz, offset=offset - thickness)))
        front_ring.append(bm.verts.new(cyl_pt(ux, uz, offset=offset)))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((back_ring[s], back_ring[sn], front_ring[sn], front_ring[s]))
    bm.faces.new(list(reversed(back_ring)))
    bm.faces.new(front_ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def make_face_ribbon(name, pts_xz, half_w, mat, col, offset=0.0046, thickness=0.0030, cap_round=True):
    """Thick conformed ribbon stroke along [(x, z), ...] hugging the cylinder face."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    n = len(pts_xz)
    left_f, right_f, left_b, right_b = [], [], [], []
    for i, (px, pz) in enumerate(pts_xz):
        if i == 0:
            tx, tz = pts_xz[1][0] - px, pts_xz[1][1] - pz
        elif i == n - 1:
            tx, tz = px - pts_xz[-2][0], pz - pts_xz[-2][1]
        else:
            tx, tz = pts_xz[i + 1][0] - pts_xz[i - 1][0], pts_xz[i + 1][1] - pts_xz[i - 1][1]
        ln = max(1e-6, math.hypot(tx, tz))
        nx, nz = -tz / ln, tx / ln
        hw = half_w
        if cap_round and (i == 0 or i == n - 1):
            hw *= 0.62
        lx, lz = px + nx * hw, pz + nz * hw
        rx, rz = px - nx * hw, pz - nz * hw
        left_f.append(bm.verts.new(cyl_pt(lx, lz, offset=offset)))
        right_f.append(bm.verts.new(cyl_pt(rx, rz, offset=offset)))
        left_b.append(bm.verts.new(cyl_pt(lx, lz, offset=offset - thickness)))
        right_b.append(bm.verts.new(cyl_pt(rx, rz, offset=offset - thickness)))
    for i in range(n - 1):
        bm.faces.new((left_f[i], right_f[i], right_f[i + 1], left_f[i + 1]))
        bm.faces.new((right_b[i], left_b[i], left_b[i + 1], right_b[i + 1]))
        bm.faces.new((left_b[i], left_f[i], left_f[i + 1], left_b[i + 1]))
        bm.faces.new((right_f[i], right_b[i], right_b[i + 1], right_f[i + 1]))
    bm.faces.new((left_b[0], right_b[0], right_f[0], left_f[0]))
    bm.faces.new((right_b[-1], left_b[-1], left_f[-1], right_f[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def make_face_poly(name, poly_xz, mat, col, offset=0.0044, thickness=0.0030):
    """Filled conformed curved polygon decal on the cylinder face."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    front = [bm.verts.new(cyl_pt(x, z, offset=offset)) for x, z in poly_xz]
    back = [bm.verts.new(cyl_pt(x, z, offset=offset - thickness)) for x, z in poly_xz]
    n = len(poly_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((back[i], back[j], front[j], front[i]))
    bm.faces.new(list(reversed(back)))
    bm.faces.new(front)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def make_face_star4(name, x_c, z_c, r_out, r_in, mat, col, offset=0.0062, thickness=0.0022):
    poly = []
    for i in range(8):
        a = i * math.pi * 0.25 + math.pi * 0.5
        rr = r_out if i % 2 == 0 else r_in
        poly.append((x_c + rr * math.cos(a), z_c + rr * math.sin(a)))
    return make_face_poly(name, poly, mat, col, offset=offset, thickness=thickness)


def add_face_classic_smile(prefix, mats, col):
    """Classic iconic Roblox :) smile & vertical oval eyes."""
    cz = ROBLOX_HEAD_CTR[2]
    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(make_face_oval(f"{prefix}_eye_{tag}", sx * 0.032, cz + 0.017, 0.0115, 0.0205, mats["face_black"], col, offset=0.0044, thickness=0.0036, segs=12))
    smile_pts = []
    for i in range(9):
        t = (i / 8.0) * 2.0 - 1.0
        smile_pts.append((t * 0.044, cz - 0.038 + 0.024 * (t * t)))
    parts.append(make_face_ribbon(f"{prefix}_smile", smile_pts, 0.0044, mats["face_black"], col, offset=0.0044, thickness=0.0036))
    return parts


def add_face_happy_student(prefix, mats, col):
    """Expressive happy Roblox :D face with glossy dark eyes, white shines, eyebrows & joyful open smile."""
    cz = ROBLOX_HEAD_CTR[2]
    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.034
        ez = cz + 0.016
        parts.append(make_face_oval(f"{prefix}_eye_{tag}", ex, ez, 0.0155, 0.0225, mats["face_black"], col, offset=0.0044, thickness=0.0036, segs=14))
        parts.append(make_face_oval(f"{prefix}_gl1_{tag}", ex - 0.0045, ez + 0.0075, 0.0056, 0.0064, mats["face_white"], col, offset=0.0056, thickness=0.0020, segs=8))
        parts.append(make_face_oval(f"{prefix}_gl2_{tag}", ex + 0.0045, ez - 0.0065, 0.0028, 0.0028, mats["face_white"], col, offset=0.0055, thickness=0.0020, segs=8))
        # Friendly arched brow
        bpts = [(ex - sx * 0.013, ez + 0.031), (ex, ez + 0.036), (ex + sx * 0.013, ez + 0.032)]
        parts.append(make_face_ribbon(f"{prefix}_brow_{tag}", bpts, 0.0032, mats["face_black"], col, offset=0.0043, thickness=0.0028))
        # Subtle warm blush
        parts.append(make_face_oval(f"{prefix}_chk_{tag}", sx * 0.056, cz - 0.012, 0.014, 0.0075, mats["face_blush"], col, offset=0.0038, thickness=0.0020, segs=10))

    # Open joyful :D smile
    top_y = cz - 0.019
    poly = [(-0.036, top_y)]
    for i in range(9):
        t = (i / 8.0) * 2.0 - 1.0
        poly.append((t * 0.036, top_y - 0.030 * (1.0 - t * t)))
    poly.append((0.036, top_y))
    parts.append(make_face_poly(f"{prefix}_mouth", poly, mats["face_black"], col, offset=0.0044, thickness=0.0034))
    # Teeth bar across top of :D mouth
    teeth = [(-0.030, top_y - 0.0015), (-0.030, top_y - 0.0095), (0.030, top_y - 0.0095), (0.030, top_y - 0.0015)]
    parts.append(make_face_poly(f"{prefix}_teeth", teeth, mats["face_white"], col, offset=0.0052, thickness=0.0022))
    # Cute coral tongue curve at bottom of :D mouth
    tongue = []
    for i in range(7):
        t = (i / 6.0) * 2.0 - 1.0
        tongue.append((t * 0.019, top_y - 0.028 + 0.011 * (1.0 - t * t)))
    for i in range(7):
        t = 1.0 - (i / 6.0) * 2.0
        tongue.append((t * 0.019, top_y - 0.029 + 0.005 * (t * t)))
    parts.append(make_face_poly(f"{prefix}_tongue", tongue, mats["face_tongue"], col, offset=0.0052, thickness=0.0020))
    return parts


def add_face_smirk_bacon(prefix, mats, col):
    """Confident Roblox smirk face (tilted brow + asymmetrical smirk + crisp glint eyes)."""
    cz = ROBLOX_HEAD_CTR[2]
    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.032
        ez = cz + 0.016
        parts.append(make_face_oval(f"{prefix}_eye_{tag}", ex, ez, 0.0135, 0.0205, mats["face_black"], col, offset=0.0044, thickness=0.0036, segs=12))
        parts.append(make_face_oval(f"{prefix}_gl_{tag}", ex - 0.004, ez + 0.0065, 0.0046, 0.0054, mats["face_white"], col, offset=0.0055, thickness=0.0020, segs=8))
    # Confident asymmetric eyebrows (viewer-right raised slightly)
    parts.append(make_face_ribbon(f"{prefix}_brow_L", [(0.018, cz + 0.044), (0.033, cz + 0.052), (0.048, cz + 0.048)], 0.0038, mats["face_black"], col, offset=0.0044))
    parts.append(make_face_ribbon(f"{prefix}_brow_R", [(-0.048, cz + 0.043), (-0.033, cz + 0.044), (-0.018, cz + 0.041)], 0.0038, mats["face_black"], col, offset=0.0044))
    # Classic asymmetrical Roblox smirk!
    smirk = [
        (-0.030, cz - 0.028),
        (-0.012, cz - 0.033),
        (0.010,  cz - 0.032),
        (0.028,  cz - 0.024),
        (0.042,  cz - 0.010),
    ]
    parts.append(make_face_ribbon(f"{prefix}_smirk", smirk, 0.0044, mats["face_black"], col, offset=0.0045, thickness=0.0036))
    return parts


def add_face_cat_uwu(prefix, mats, col):
    """Cute :3 Roblox cat face + triangular pink nose + whiskers + cream muzzle patch."""
    cz = ROBLOX_HEAD_CTR[2]
    parts = []
    # Soft cream muzzle patch conformed to lower face
    parts.append(make_face_oval(f"{prefix}_muzzle", 0.0, cz - 0.029, 0.062, 0.030, mats["cat_cream"], col, offset=0.0028, thickness=0.0030, segs=16))
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.037
        ez = cz + 0.020
        parts.append(make_face_oval(f"{prefix}_eye_{tag}", ex, ez, 0.017, 0.0225, mats["face_black"], col, offset=0.0046, thickness=0.0036, segs=14))
        parts.append(make_face_oval(f"{prefix}_gl1_{tag}", ex - 0.005, ez + 0.0075, 0.0060, 0.0066, mats["face_white"], col, offset=0.0058, thickness=0.0020, segs=8))
        parts.append(make_face_oval(f"{prefix}_gl2_{tag}", ex + 0.005, ez - 0.007, 0.0030, 0.0030, mats["face_white"], col, offset=0.0056, thickness=0.0020, segs=8))
        parts.append(make_face_oval(f"{prefix}_chk_{tag}", sx * 0.064, cz - 0.011, 0.014, 0.0075, mats["face_blush"], col, offset=0.0042, thickness=0.0020, segs=10))
        # Tiny cute cat brows
        parts.append(make_face_ribbon(f"{prefix}_br_{tag}", [(ex - sx * 0.010, ez + 0.032), (ex + sx * 0.010, ez + 0.030)], 0.0028, mats["cat_slate_dk"], col, offset=0.0044))
        # 3 crisp blocky whiskers sticking out slightly from the cheeks
        for wi, (dz, pitch) in enumerate([(0.002, 0.16), (-0.012, 0.0), (-0.026, -0.16)]):
            w_p = cyl_pt(sx * 0.094, cz + dz, offset=0.003)
            parts.append(make_beveled_box(
                f"{prefix}_wh_{tag}_{wi}",
                (w_p.x + sx * 0.014, w_p.y + 0.006, w_p.z),
                (0.038, 0.0055, 0.0055),
                bevel=0.0014,
                mat=mats["cat_whisker"],
                col=col,
                segments=1,
                rot_xyz=(0.0, sx * pitch, sx * -0.45),
            ))
    # Tiny triangular pink nose
    nose = [(-0.009, cz - 0.009), (0.009, cz - 0.009), (0.0, cz - 0.019)]
    parts.append(make_face_poly(f"{prefix}_nose", nose, mats["face_nose_pink"], col, offset=0.0052, thickness=0.0032))
    # Crisp :3 W-smile
    for side_s in (-1.0, 1.0):
        pts = [(side_s * (t * 0.024), cz - 0.028 - 0.011 * math.sin(t * math.pi)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        parts.append(make_face_ribbon(f"{prefix}_sm_{int(side_s)}", pts, 0.0034, mats["face_black"], col, offset=0.0049, thickness=0.0028))
    return parts


def add_face_axolotl_starry(prefix, mats, col):
    """Glossy starry Roblox axolotl face with pink iris crescents, star glints, blush & :3 smile."""
    cz = ROBLOX_HEAD_CTR[2]
    parts = []
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.037
        ez = cz + 0.014
        parts.append(make_face_oval(f"{prefix}_eye_{tag}", ex, ez, 0.0185, 0.0245, mats["face_black"], col, offset=0.0044, thickness=0.0036, segs=14))
        parts.append(make_face_oval(f"{prefix}_iris_{tag}", ex, ez - 0.009, 0.0125, 0.0095, mats["axo_iris"], col, offset=0.0054, thickness=0.0020, segs=10))
        parts.append(make_face_oval(f"{prefix}_gl1_{tag}", ex - 0.0055, ez + 0.0085, 0.0062, 0.0068, mats["face_white"], col, offset=0.0060, thickness=0.0020, segs=8))
        parts.append(make_face_oval(f"{prefix}_gl2_{tag}", ex + 0.0055, ez - 0.0065, 0.0030, 0.0030, mats["face_white"], col, offset=0.0058, thickness=0.0020, segs=8))
        parts.append(make_face_star4(f"{prefix}_st_{tag}", ex + 0.006, ez + 0.008, 0.0058, 0.0021, mats["axo_star"], col, offset=0.0063, thickness=0.0018))
        # Soft rosy blush ovals
        parts.append(make_face_oval(f"{prefix}_chk_{tag}", sx * 0.062, cz - 0.014, 0.016, 0.0085, mats["face_blush"], col, offset=0.0040, thickness=0.0020, segs=10))
        parts.append(make_face_ribbon(f"{prefix}_br_{tag}", [(ex - sx * 0.009, ez + 0.035), (ex + sx * 0.010, ez + 0.033)], 0.0028, mats["axo_gill_dk"], col, offset=0.0044))
    # Cute :3 smile
    for side_s in (-1.0, 1.0):
        pts = [(side_s * (t * 0.023), cz - 0.022 - 0.010 * math.sin(t * math.pi)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        parts.append(make_face_ribbon(f"{prefix}_sm_{int(side_s)}", pts, 0.0034, mats["face_black"], col, offset=0.0047, thickness=0.0028))
    return parts


# ---------------------------------------------------------------------------
# Iconic Beveled Blocky Roblox R15 Body Builder
# ---------------------------------------------------------------------------
def build_r15_body(
    arm, col,
    mat_neck,
    mat_torso,
    mat_pelvis,
    mat_upper_arm,
    mat_forearm,
    mat_hand,
    mat_thigh,
    mat_shin,
    mat_foot,
    torso_extras_fn=None,
    upper_arm_sleeve_mat=None,
    thigh_shorts_mat=None,
    thigh_trim_mat=None,
):
    """Build exact R15 beveled blocky body regions bound to SharedRig."""
    # Torso (W=0.256, D=0.148, bevel=0.016, Z=0.506..0.728)
    torso = make_beveled_box_z("region_torso", 0.506, 0.728, 0.256, 0.148, 0.016, mat_torso, col, segments=2)
    if torso_extras_fn is not None:
        extras = torso_extras_fn(col)
        torso = C.join_objs([torso] + extras, "region_torso", col)
    C.bind_multi(torso, arm, lambda p: (
        {"Neck": 0.25, "Chest": 0.75} if p.z >= 0.718
        else {"Chest": C.smoothstep(0.56, 0.63, p.z), "Spine": 1.0 - C.smoothstep(0.56, 0.63, p.z)}
    ))

    # Pelvis (W=0.256, D=0.148, bevel=0.016, Z=0.430..0.512)
    pelvis = make_beveled_box_z("region_pelvis", 0.430, 0.512, 0.256, 0.148, 0.016, mat_pelvis, col, segments=2)
    C.bind_rigid(pelvis, arm, "Hips")

    # Neck (clean short cylinder r=0.048, Z=0.720..0.785)
    neck = make_cylinder_z("region_neck", 0.720, 0.785, 0.048, 16, mat_neck, col)
    C.bind_rigid(neck, arm, "Neck")

    # Arms (W=0.098, D=0.106, bevel=0.013, segments=2) following UpperArm/LowerArm/Hand with subtle R15 bevel gaps
    ua_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        tilt = sx * -0.09  # gentle outward R15 taper matching SharedRig shoulder-to-elbow path
        if upper_arm_sleeve_mat is not None:
            # Split cleanly into short-sleeve upper half + bare lower half
            slv = make_beveled_box_z(f"_uas_{side}", 0.642, 0.726, 0.100, 0.108, 0.013, upper_arm_sleeve_mat, col, x=sx * 0.180, segments=2, rot_xyz=(0.0, tilt, 0.0))
            skin_u = make_beveled_box_z(f"_uab_{side}", 0.580, 0.646, 0.096, 0.104, 0.012, mat_upper_arm, col, x=sx * 0.186, segments=2, rot_xyz=(0.0, tilt, 0.0))
            C.bind_rigid(slv, arm, f"UpperArm.{side}")
            C.bind_rigid(skin_u, arm, f"UpperArm.{side}")
            ua_parts.extend([slv, skin_u])
        else:
            u = make_beveled_box_z(f"_ua_{side}", 0.580, 0.726, 0.098, 0.106, 0.013, mat_upper_arm, col, x=sx * 0.183, segments=2, rot_xyz=(0.0, tilt, 0.0))
            C.bind_rigid(u, arm, f"UpperArm.{side}")
            ua_parts.append(u)
    C.join_objs(ua_parts, "region_upper_arms", col)

    fa_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        tilt = sx * -0.06
        f = make_beveled_box_z(f"_fa_{side}", 0.464, 0.582, 0.098, 0.106, 0.013, mat_forearm, col, x=sx * 0.194, y=-0.004, segments=2, rot_xyz=(0.0, tilt, 0.0))
        C.bind_rigid(f, arm, f"LowerArm.{side}")
        fa_parts.append(f)
    C.join_objs(fa_parts, "region_forearms", col)

    h_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        h = make_beveled_box_z(f"_hd_{side}", 0.408, 0.466, 0.094, 0.102, 0.013, mat_hand, col, x=sx * 0.200, y=-0.008, segments=2)
        C.bind_rigid(h, arm, f"Hand.{side}")
        h_parts.append(h)
    C.join_objs(h_parts, "region_hands", col)

    # Legs (W=0.118, D=0.136, bevel=0.014, segments=2) centered at x = ±0.064
    th_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        if thigh_shorts_mat is not None:
            sh = make_beveled_box_z(f"_ths_{side}", 0.312, 0.434, 0.120, 0.138, 0.014, thigh_shorts_mat, col, x=sx * 0.064, segments=2)
            parts_t = [sh]
            if thigh_trim_mat is not None:
                tr = make_beveled_box_z(f"_tht_{side}", 0.308, 0.326, 0.122, 0.140, 0.008, thigh_trim_mat, col, x=sx * 0.064, segments=1)
                parts_t.append(tr)
            sk = make_beveled_box_z(f"_thb_{side}", 0.235, 0.316, 0.116, 0.134, 0.013, mat_thigh, col, x=sx * 0.064, segments=2)
            parts_t.append(sk)
            for pt in parts_t:
                C.bind_rigid(pt, arm, f"Thigh.{side}")
            th_parts.extend(parts_t)
        else:
            t = make_beveled_box_z(f"_th_{side}", 0.235, 0.434, 0.118, 0.136, 0.014, mat_thigh, col, x=sx * 0.064, segments=2)
            C.bind_rigid(t, arm, f"Thigh.{side}")
            th_parts.append(t)
    C.join_objs(th_parts, "region_thighs", col)

    sh_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        s = make_beveled_box_z(f"_sh_{side}", 0.060, 0.240, 0.118, 0.136, 0.014, mat_shin, col, x=sx * 0.064, segments=2)
        C.bind_rigid(s, arm, f"Shin.{side}")
        sh_parts.append(s)
    C.join_objs(sh_parts, "region_shins", col)

    # Feet: flat sole flush at Z = 0.000!
    ft_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ft = make_beveled_box_z(
            f"_ft_{side}", 0.000, 0.065, 0.118, 0.136, 0.014,
            mat_foot, col, x=sx * 0.064, segments=2, flatten_bottom_z=0.0,
        )
        C.bind_rigid(ft, arm, f"Foot.{side}")
        ft_parts.append(ft)
    C.join_objs(ft_parts, "region_feet", col)


# ---------------------------------------------------------------------------
# Blocky Hair & Creature Helpers
# ---------------------------------------------------------------------------
def build_student_swoop_hair(mats, col, arm):
    """Clean short blocky-styled dark-brown Roblox swoop hair (hideable region_default_hair)."""
    h_main = mats["stu_hair"]
    h_dk = mats["stu_hair_dk"]
    parts = [
        # Top beveled blocky crown cap sitting cleanly over cylinder head
        make_beveled_box("sh_crown", (0.0, 0.006, 0.990), (0.256, 0.250, 0.086), 0.026, h_main, col, segments=2),
        # Upper swoop ridge adding dynamic Roblox hair height
        make_beveled_box("sh_top_ridge", (0.018, -0.012, 1.021), (0.200, 0.178, 0.038), 0.017, h_main, col, segments=2, rot_xyz=(0.06, -0.07, -0.05)),
        # Back nape wrap hugging rear cylinder wall
        make_beveled_box("sh_back", (0.0, 0.088, 0.916), (0.244, 0.104, 0.170), 0.020, h_dk, col, segments=2),
        make_beveled_box("sh_nape", (0.0, 0.098, 0.840), (0.214, 0.066, 0.054), 0.015, h_dk, col, segments=2),
        # Side temple blocks framing face cleanly without covering eyes
        make_beveled_box("sh_side_L", (0.118, 0.016, 0.930), (0.040, 0.132, 0.128), 0.013, h_main, col, segments=2, rot_xyz=(0.0, 0.04, 0.0)),
        make_beveled_box("sh_side_R", (-0.118, 0.016, 0.930), (0.040, 0.132, 0.128), 0.013, h_main, col, segments=2, rot_xyz=(0.0, -0.04, 0.0)),
        # Clean side-swept front swoop bangs clear above eyes (eyes top ≈ 0.931)
        make_beveled_box("sh_fringe_1", (-0.012, -0.104, 0.986), (0.195, 0.066, 0.046), 0.015, h_main, col, segments=2, rot_xyz=(0.14, 0.12, -0.08)),
        make_beveled_box("sh_fringe_2", (0.072, -0.098, 0.968), (0.092, 0.054, 0.042), 0.013, h_main, col, segments=2, rot_xyz=(0.10, -0.22, -0.18)),
        make_beveled_box("sh_fringe_3", (-0.082, -0.094, 0.964), (0.068, 0.050, 0.044), 0.013, h_dk, col, segments=2, rot_xyz=(0.08, 0.20, 0.18)),
    ]
    for p in parts:
        C.bind_rigid(p, arm, "Head")
    return C.join_objs(parts, "region_default_hair", col)


def _make_bacon_strip(name, center, size, rot_xyz, mat, col):
    """Curved beveled 'bacon strip' spiky ribbon lock."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        # Subtle wavy taper toward tip (local -Y or +Z)
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
    # Give each bacon lock a gentle playful S-wave & tapered point
    for v in bm.verts:
        t = (v.co.z / max(sz, 1e-4)) + 0.5  # 0 bottom tip .. 1 top root
        taper = 0.42 + 0.58 * math.sin(min(1.0, max(0.0, t)) * math.pi * 0.72 + 0.28)
        v.co.x *= taper
        v.co.y += 0.008 * math.sin(t * math.pi * 2.0)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(sx, sy) * 0.22, segments=1, affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def build_bacon_hair(mats, col, arm):
    """Iconic spiky Roblox Bacon Hair (Pal Hair) sculpted from layered beveled ribbons."""
    hm = mats["bac_hair"]
    hdk = mats["bac_hair_dk"]
    hhi = mats["bac_hair_hi"]

    parts = [
        # Inner solid dome core so zero scalp peeks between spikes
        make_beveled_box("bh_core", (0.0, 0.012, 0.986), (0.246, 0.240, 0.080), 0.028, hdk, col, segments=2),
        make_beveled_box("bh_back_core", (0.0, 0.086, 0.922), (0.232, 0.098, 0.148), 0.024, hdk, col, segments=2),
    ]

    # Fanning crown spikes (the unmistakable Pal Hair silhouette!)
    crown_spikes = [
        # Smooth layered top swoop ribbons sweeping forward/outward cleanly
        ("c1", (0.000, -0.052, 1.026), (0.064, 0.026, 0.132), (1.28, 0.04, 0.02), hm),
        ("c2", (-0.056, -0.042, 1.022), (0.060, 0.025, 0.128), (1.24, -0.32, 0.26), hhi),
        ("c3", (0.058, -0.042, 1.022), (0.060, 0.025, 0.128), (1.24, 0.34, -0.24), hhi),
        # Upper crown fanning ribbons sweeping backward-out
        ("u1", (0.000, 0.024, 1.032), (0.066, 0.026, 0.136), (-1.18, 0.0, 0.0), hhi),
        ("u2", (-0.072, 0.016, 1.020), (0.060, 0.025, 0.130), (-1.08, -0.54, 0.20), hm),
        ("u3", (0.072, 0.016, 1.020), (0.060, 0.025, 0.130), (-1.08, 0.54, -0.20), hm),
        # Iconic wide-flaring side bacon strips!
        ("sL1", (0.124, -0.036, 0.962), (0.054, 0.024, 0.126), (0.28, -0.48, 0.52), hm),
        ("sL2", (0.132, 0.018, 0.934), (0.056, 0.024, 0.130), (-0.18, -0.55, 0.18), hhi),
        ("sL3", (0.118, 0.068, 0.902), (0.052, 0.024, 0.118), (-0.42, -0.38, -0.28), hdk),
        ("sR1", (-0.124, -0.036, 0.962), (0.054, 0.024, 0.126), (0.28, 0.48, -0.52), hm),
        ("sR2", (-0.132, 0.018, 0.934), (0.056, 0.024, 0.130), (-0.18, 0.55, -0.18), hhi),
        ("sR3", (-0.118, 0.068, 0.902), (0.052, 0.024, 0.118), (-0.42, 0.38, 0.28), hdk),
        # Forehead jagged bangs framing brow clearly above eyes
        ("f1", (-0.074, -0.098, 0.980), (0.052, 0.022, 0.092), (0.55, 0.45, 0.18), hm),
        ("f2", (-0.020, -0.106, 0.986), (0.054, 0.022, 0.088), (0.62, 0.18, 0.05), hhi),
        ("f3", (0.036, -0.104, 0.982), (0.054, 0.022, 0.090), (0.58, -0.22, -0.08), hm),
        ("f4", (0.082, -0.094, 0.974), (0.050, 0.022, 0.088), (0.52, -0.48, -0.20), hdk),
        # Rear layered spiky bacon tails hugging back of head
        ("b1", (0.000, 0.122, 0.920), (0.060, 0.024, 0.128), (-0.46, 0.0, 0.0), hm),
        ("b2", (-0.064, 0.112, 0.908), (0.056, 0.024, 0.122), (-0.44, -0.24, 0.20), hhi),
        ("b3", (0.064, 0.112, 0.908), (0.056, 0.024, 0.122), (-0.44, 0.24, -0.20), hhi),
        ("b4", (-0.038, 0.118, 0.858), (0.050, 0.022, 0.096), (-0.34, -0.16, 0.12), hdk),
        ("b5", (0.038, 0.118, 0.858), (0.050, 0.022, 0.096), (-0.34, 0.16, -0.12), hdk),
    ]
    for tag, ctr, sz, rot, mat in crown_spikes:
        parts.append(_make_bacon_strip(f"bh_{tag}", ctr, sz, rot, mat, col))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    return C.join_objs(parts, "region_default_hair", col)


def make_beveled_prism_tri(name, center, width, height, depth, bevel, mat, col, rot_xyz=(0.0, 0.0, 0.0)):
    """Crisp beveled triangular prism (for iconic blocky Roblox cat ears!)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    hw, hd = width * 0.5, depth * 0.5
    front = [
        bm.verts.new((-hw, -hd, 0.0)),
        bm.verts.new((hw, -hd, 0.0)),
        bm.verts.new((0.0, -hd, height)),
    ]
    back = [
        bm.verts.new((-hw, hd, 0.0)),
        bm.verts.new((hw, hd, 0.0)),
        bm.verts.new((0.0, hd, height)),
    ]
    bm.faces.new(list(reversed(front)))
    bm.faces.new(back)
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 1e-5:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth_weighted(obj, mat, smooth=True)
    return obj


def build_blocky_tail(arm, col, mat_main, mat_tip, fin_mat=None):
    """Beveled blocky 3-segment tail exiting TAIL_OPENING_CTR=(0, 0.102, 0.448) bound to Tail_01..03."""
    ox, oy, oz = TAIL_OPENING_CTR
    segs = [
        ("Tail_01", (ox, oy + 0.032, oz + 0.008), (0.062, 0.088, 0.056), (-0.18, 0.0, 0.0), mat_main),
        ("Tail_02", (ox, oy + 0.102, oz + 0.044), (0.058, 0.094, 0.054), (-0.64, 0.0, 0.0), mat_main),
        ("Tail_03", (ox, oy + 0.152, oz + 0.118), (0.054, 0.096, 0.050), (-1.20, 0.0, 0.0), mat_tip),
    ]
    parts = []
    for i, (bname, ctr, sz, rot, mat) in enumerate(segs):
        blk = make_beveled_box(f"_tl_{i}", ctr, sz, 0.012, mat, col, segments=2, rot_xyz=rot)
        C.bind_rigid(blk, arm, bname)
        parts.append(blk)
        if fin_mat is not None:
            # Axolotl beveled dorsal crest fins along tail segments
            f_ctr = (ctr[0], ctr[1] - (0.012 if i < 2 else 0.008), ctr[2] + (0.036 if i < 2 else 0.022))
            fin = make_beveled_box(f"_tf_{i}", f_ctr, (0.018, 0.084, 0.042 if i < 2 else 0.064), 0.006, fin_mat, col, segments=1, rot_xyz=rot)
            C.bind_rigid(fin, arm, bname)
            parts.append(fin)
    if fin_mat is not None:
        # Broad beveled axolotl paddle tip fin
        pad = make_beveled_box("_tf_pad", (ox, oy + 0.168, oz + 0.174), (0.020, 0.072, 0.078), 0.008, fin_mat, col, segments=2, rot_xyz=(-1.32, 0.0, 0.0))
        C.bind_rigid(pad, arm, "Tail_03")
        parts.append(pad)
    return C.join_objs(parts, "region_tail", col)


# ---------------------------------------------------------------------------
# 5 Roblox R15 Base Avatars
# ---------------------------------------------------------------------------
def build_base_roblox_noob(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    build_r15_body(
        arm, col,
        mat_neck=mats["noob_yellow"],
        mat_torso=mats["noob_blue"],
        mat_pelvis=mats["noob_green"],
        mat_upper_arm=mats["noob_yellow"],
        mat_forearm=mats["noob_yellow"],
        mat_hand=mats["noob_yellow"],
        mat_thigh=mats["noob_green"],
        mat_shin=mats["noob_green"],
        mat_foot=mats["noob_green"],
    )

    head_parts = [make_roblox_head("_nb_head", mats["noob_yellow"], col)]
    head_parts.extend(add_face_classic_smile("_nb", mats, col))
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(head_parts, "region_head", col)
    return arm


def build_base_roblox_student(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    def _torso_extras(c):
        # Clean athletic tee white collar & subtle varsity chest stripe
        return [
            make_cylinder_z("_st_collar", 0.720, 0.733, 0.068, 16, mats["stu_trim"], c),
            make_beveled_box("_st_stripe1", (0.0, -0.072, 0.652), (0.258, 0.012, 0.022), 0.004, mats["stu_accent"], c, segments=1),
            make_beveled_box("_st_stripe2", (0.0, -0.072, 0.626), (0.258, 0.012, 0.010), 0.003, mats["stu_trim"], c, segments=1),
        ]

    build_r15_body(
        arm, col,
        mat_neck=mats["stu_skin"],
        mat_torso=mats["stu_navy"],
        mat_pelvis=mats["stu_shorts"],
        mat_upper_arm=mats["stu_skin"],
        mat_forearm=mats["stu_skin"],
        mat_hand=mats["stu_skin"],
        mat_thigh=mats["stu_skin"],
        mat_shin=mats["stu_skin"],
        mat_foot=mats["stu_skin"],
        torso_extras_fn=_torso_extras,
        upper_arm_sleeve_mat=mats["stu_navy"],
        thigh_shorts_mat=mats["stu_shorts"],
        thigh_trim_mat=mats["stu_trim"],
    )

    head_parts = [make_roblox_head("_st_head", mats["stu_skin"], col)]
    head_parts.extend(add_face_happy_student("_st", mats, col))
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(head_parts, "region_head", col)

    build_student_swoop_hair(mats, col, arm)
    return arm


def build_base_roblox_bacon(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    def _torso_extras(c):
        # Clean subtle motorcycle/jacket chest accent on dark charcoal tee/torso
        return [
            make_cylinder_z("_bc_collar", 0.720, 0.733, 0.066, 16, mats["bac_trim"], c),
            make_beveled_box("_bc_zip", (0.0, -0.073, 0.616), (0.024, 0.010, 0.214), 0.003, mats["bac_trim"], c, segments=1),
            make_beveled_box("_bc_pocket_L", (0.072, -0.073, 0.648), (0.058, 0.008, 0.018), 0.003, mats["bac_trim"], c, segments=1),
        ]

    build_r15_body(
        arm, col,
        mat_neck=mats["bac_skin"],
        mat_torso=mats["bac_torso"],
        mat_pelvis=mats["bac_denim_dk"],
        mat_upper_arm=mats["bac_skin"],
        mat_forearm=mats["bac_skin"],
        mat_hand=mats["bac_skin"],
        mat_thigh=mats["bac_denim"],
        mat_shin=mats["bac_denim"],
        mat_foot=mats["bac_shoe"],
        torso_extras_fn=_torso_extras,
        upper_arm_sleeve_mat=mats["bac_torso"],
    )

    head_parts = [make_roblox_head("_bc_head", mats["bac_skin"], col)]
    head_parts.extend(add_face_smirk_bacon("_bc", mats, col))
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(head_parts, "region_head", col)

    build_bacon_hair(mats, col, arm)
    return arm


def build_base_roblox_cat(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    def _torso_extras(c):
        # Soft cream chest/belly block inset slightly proud of front torso
        return [
            make_beveled_box("_ct_belly", (0.0, -0.072, 0.612), (0.168, 0.018, 0.164), 0.010, mats["cat_cream"], c, segments=2),
        ]

    build_r15_body(
        arm, col,
        mat_neck=mats["cat_slate"],
        mat_torso=mats["cat_slate"],
        mat_pelvis=mats["cat_slate"],
        mat_upper_arm=mats["cat_slate"],
        mat_forearm=mats["cat_slate"],
        mat_hand=mats["cat_cream"],
        mat_thigh=mats["cat_slate"],
        mat_shin=mats["cat_slate"],
        mat_foot=mats["cat_cream"],
        torso_extras_fn=_torso_extras,
    )

    head_parts = [make_roblox_head("_ct_head", mats["cat_slate"], col)]
    head_parts.extend(add_face_cat_uwu("_ct", mats, col))
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")

    # Crisp beveled triangular cat ears bound rigidly to Ear.L / Ear.R
    ear_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        outer = make_beveled_prism_tri(
            f"_ct_ear_{side}",
            (sx * 0.072, -0.004, 0.972),
            width=0.078, height=0.098, depth=0.044, bevel=0.008,
            mat=mats["cat_slate"], col=col,
            rot_xyz=(0.06, sx * 0.14, sx * -0.10),
        )
        inner = make_beveled_prism_tri(
            f"_ct_ear_in_{side}",
            (sx * 0.072, -0.022, 0.982),
            width=0.046, height=0.062, depth=0.016, bevel=0.004,
            mat=mats["cat_ear_in"], col=col,
            rot_xyz=(0.06, sx * 0.14, sx * -0.10),
        )
        C.bind_rigid(outer, arm, f"Ear.{side}")
        C.bind_rigid(inner, arm, f"Ear.{side}")
        ear_parts.extend([outer, inner])

    C.join_objs(head_parts + ear_parts, "region_head", col)
    build_blocky_tail(arm, col, mats["cat_slate"], mats["cat_cream"], fin_mat=None)
    return arm


def build_base_roblox_axolotl(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    def _torso_extras(c):
        return [
            make_beveled_box("_ax_belly", (0.0, -0.072, 0.612), (0.172, 0.018, 0.168), 0.010, mats["axo_cream"], c, segments=2),
        ]

    build_r15_body(
        arm, col,
        mat_neck=mats["axo_pink"],
        mat_torso=mats["axo_pink"],
        mat_pelvis=mats["axo_pink"],
        mat_upper_arm=mats["axo_pink"],
        mat_forearm=mats["axo_pink"],
        mat_hand=mats["axo_paw"],
        mat_thigh=mats["axo_pink"],
        mat_shin=mats["axo_pink"],
        mat_foot=mats["axo_paw"],
        torso_extras_fn=_torso_extras,
    )

    head_parts = [make_roblox_head("_ax_head", mats["axo_pink"], col)]
    head_parts.extend(add_face_axolotl_starry("_ax", mats, col))
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")

    # 6 beveled coral-pink external gill fins (3 per side), bound to Ear.L / Ear.R
    gill_parts = []
    gill_specs = [
        # (dx, dy, dz, width, height, depth, pitch_y, yaw_z)
        (0.140, 0.008, 0.946, 0.102, 0.036, 0.026, -0.44, -0.12),  # top gill angling up-out
        (0.148, 0.008, 0.892, 0.114, 0.038, 0.026, -0.04, -0.10),  # mid gill wide horizontal
        (0.140, 0.008, 0.838, 0.100, 0.034, 0.026,  0.38, -0.12),  # bottom gill angling down-out
    ]
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        for gi, (dx, dy, dz, w, h, d, ry, rz) in enumerate(gill_specs):
            stalk = make_beveled_box(
                f"_ax_g_{side}_{gi}",
                (sx * dx, dy, dz),
                (w, d, h),
                bevel=0.009,
                mat=mats["axo_gill"],
                col=col,
                segments=2,
                rot_xyz=(0.0, sx * ry, sx * rz),
            )
            # Crisp darker coral tip lobe on each external gill fin for blocky charm
            tip = make_beveled_box(
                f"_ax_gt_{side}_{gi}",
                (sx * (dx + math.cos(ry) * w * 0.42), dy + 0.004, dz - math.sin(ry) * w * 0.42),
                (0.034, d + 0.004, h + 0.012),
                bevel=0.009,
                mat=mats["axo_gill_dk"],
                col=col,
                segments=2,
                rot_xyz=(0.0, sx * ry, sx * rz),
            )
            C.bind_rigid(stalk, arm, f"Ear.{side}")
            C.bind_rigid(tip, arm, f"Ear.{side}")
            gill_parts.extend([stalk, tip])

    C.join_objs(head_parts + gill_parts, "region_head", col)
    build_blocky_tail(arm, col, mats["axo_pink"], mats["axo_pink"], fin_mat=mats["axo_gill"])
    return arm


# ---------------------------------------------------------------------------
# Dark-Slate Studio Preview Renderer (512x512, #1E222B bg)
# ---------------------------------------------------------------------------
def setup_dark_slate_studio():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'METAL')
        scene.cycles.device = 'GPU'
    except Exception:
        scene.cycles.device = 'CPU'

    # AgX gives glossy SmoothPlastic highlights; exact #1E222B dark-slate camera background
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = -0.10
    scene.render.film_transparent = False

    col = C.get_col("DarkSlateStudio")

    # Subtle matte shadow-catcher ground plane so feet are grounded cleanly against exact #1E222B bg
    mesh_f = bpy.data.meshes.new("StudioFloor")
    fl = bpy.data.objects.new("StudioFloor", mesh_f)
    col.objects.link(fl)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=2.5)
    bm.to_mesh(mesh_f)
    bm.free()
    set_smooth_weighted(fl, make_plastic("FloorSlate", "#1E222B", roughness=0.95, spec=0.02, coat=0.0), smooth=True)
    fl.is_shadow_catcher = True

    # World: exact #1E222B for camera rays, soft studio dome for SmoothPlastic reflections/GI
    world = bpy.data.worlds.new("DarkSlateWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_mix = nt.nodes.new("ShaderNodeMixShader")
    n_lp = nt.nodes.new("ShaderNodeLightPath")
    n_bg_cam = nt.nodes.new("ShaderNodeBackground")
    n_bg_cam.inputs["Color"].default_value = (*C.srgb_hex("#1E222B"), 1.0)
    n_bg_cam.inputs["Strength"].default_value = 1.0
    n_bg_env = nt.nodes.new("ShaderNodeBackground")
    n_bg_env.inputs["Color"].default_value = (*C.srgb_hex("#DCE8FA"), 1.0)
    n_bg_env.inputs["Strength"].default_value = 0.58
    nt.links.new(n_lp.outputs["Is Camera Ray"], n_mix.inputs["Fac"])
    nt.links.new(n_bg_env.outputs["Background"], n_mix.inputs[1])
    nt.links.new(n_bg_cam.outputs["Background"], n_mix.inputs[2])
    nt.links.new(n_mix.outputs["Shader"], n_out.inputs["Surface"])

    def _area(name, loc, tgt, energy, size, color_hex="#FFFFFF"):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = C.srgb_hex(color_hex)
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    # Crisp 3-point SmoothPlastic lighting: warm key, cool fill, strong rim to separate dark charcoal clothes
    _area("Key",  (2.4, -3.0, 2.9),  (0.0, 0.0, 0.56), 175.0, 2.8, "#FFF8EE")
    _area("Fill", (-2.6, -2.2, 2.0), (0.0, 0.0, 0.54), 95.0, 3.2, "#CFE2FF")
    _area("Rim",  (0.2,  2.5, 2.4),  (0.0, 0.0, 0.66), 210.0, 2.6, "#FFFFFF")

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 48.0
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    scene.camera = cam
    return cam


def render_dark_preview(out_path):
    cam = setup_dark_slate_studio()
    # Hero 3/4 framing so avatar fills ~75% of the 512x512 dark-slate card
    C.point_cam(cam, (0.50, -1.96, 0.80), (0.0, 0.0, 0.54))
    scene = bpy.context.scene
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] {out_path} ({os.path.getsize(out_path):,} bytes)")


def main():
    jobs = [
        ("base_roblox_noob",    build_base_roblox_noob,    340_000),
        ("base_roblox_student", build_base_roblox_student, 340_000),
        ("base_roblox_bacon",   build_base_roblox_bacon,   340_000),
        ("base_roblox_cat",     build_base_roblox_cat,     340_000),
        ("base_roblox_axolotl", build_base_roblox_axolotl, 340_000),
    ]
    for name, fn, limit in jobs:
        reset_scene()
        col = C.get_col(name)
        mats = build_roblox_materials()
        arm = fn(mats, col)
        glb_path = os.path.join(C.BASES_DIR, f"{name}.glb")
        png_path = os.path.join(C.PREVIEWS_DIR, f"{name}.png")
        C.export_glb(col, glb_path, with_animations=True)
        C.set_clip_frame(arm, "idle", 1)
        render_dark_preview(png_path)
        sz = os.path.getsize(glb_path)
        print(f"  -> {name}: {sz:,} bytes / limit {limit:,} ({'OK' if sz <= limit else 'OVER'})")

    print("\n=== 5 ROBLOX R15 BASE AVATARS COMPLETE ===")


if __name__ == "__main__":
    main()
