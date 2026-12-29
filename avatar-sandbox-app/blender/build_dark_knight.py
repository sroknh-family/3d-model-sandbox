"""
Dark Knight v2 — High-Detail Reverse-Engineered Sculpt + Packed Weathered Textures!
Heroic ~1:1.6 head-to-shoulder silhouette on the exact 22-bone SharedRig:
  - Procedural 256x256 numpy weathered textures packed into GLB (box-UV projected):
      steel (hammered gunmetal + scratches + patina), steel_bright (burnished edge grain),
      cloak (tattered charcoal wool weave), mail (interlocking chainmail rings),
      leather (distressed saddle leather grain).
  - Sleek tapered Gothic Barbute Helm (NOT a wide bucket!) w/ swept crest, V-brow, deep T-visor.
  - Contoured V-tapered Breastplate w/ X leather harness, bronze clasp & multi-fold mantle.
  - Wide billowing pleated tattered cape framing both sides behind legs.
  - Sweeping 4-lame gothic left pauldron (+X) w/ brass rivets.
  - Back-mounted ornate Greatsword (6-ring grip, baroque crossguard, fleur-de-lis pommel).
  - Left-hand ornate short sword w/ winged guard & true diamond double-edged blade!
  - Twin angled utility belts, stitched hip pouch, tattered mail tabard, 3-tier tassets,
    pointed hexagonal knee poleyns w/ fan wings, fluted greaves & pointed sabatons!
  - Reinforced rear tail opening at C.TAIL_OPENING_CTR.
"""

import math
import os
import sys
import numpy as np

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler

import cartoon_rig_core as C

PUB = C.PUBLIC_AVATARS


# ---------------------------------------------------------------------------
# Procedural 256x256 Weathered Textures (packed cleanly inside GLB!)
# ---------------------------------------------------------------------------
def _make_tile_image(name, rgb_uint8):
    h, w, _ = rgb_uint8.shape
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb_uint8.astype(np.float32) / 255.0, 0.0, 1.0)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _make_textured_mat(name, base_rgb_uint8, roughness=0.38, spec=0.62, coat=0.14):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    img = _make_tile_image(f"Tex_{name}", base_rgb_uint8)
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.28
    return m


def _fbm_noise(size=128, seed=42):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    for freq in (3, 6, 12, 24):
        px = rng.uniform(0, 2 * math.pi)
        py = rng.uniform(0, 2 * math.pi)
        wave = np.sin(2 * math.pi * freq * x + px) * np.cos(2 * math.pi * freq * y + py)
        wave2 = np.cos(2 * math.pi * freq * (x + y * 0.7) + py)
        acc += amp * (0.55 * wave + 0.45 * wave2)
        amp *= 0.52
    grain = rng.normal(0.0, 0.08, (size, size)).astype(np.float32)
    return np.clip(0.5 + 0.45 * acc + grain, 0.0, 1.0)


def build_knight_materials_v2():
    sz = 96  # crisp weathered grain, super compact packed GLB payload!
    n1 = _fbm_noise(sz, 11)
    n2 = _fbm_noise(sz, 23)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz

    # 1. Moody hammered dark gunmetal iron + subtle edge wear & fine scratches
    rng = np.random.default_rng(7)
    steel_val = 58.0 + n1 * 44.0 + n2 * 14.0
    scratches = np.zeros((sz, sz), dtype=np.float32)
    for _ in range(18):
        x0, y0 = rng.uniform(0, 1, 2)
        ang = rng.uniform(-0.9, 0.9)
        dist = np.abs((xx - x0) * math.sin(ang) - (yy - y0) * math.cos(ang))
        along = (xx - x0) * math.cos(ang) + (yy - y0) * math.sin(ang)
        mask = (dist < 0.007) & (np.abs(along) < rng.uniform(0.06, 0.18))
        scratches[mask] += 13.0
    steel_val = np.clip(steel_val + scratches, 34, 148)
    steel_rgb = np.stack([
        steel_val * 1.02 + n2 * 6,
        steel_val * 1.00 + n2 * 3,
        steel_val * 1.04 - n2 * 4,
    ], axis=-1)

    # 2. Burnished weathered forged steel for crests, blades, edges & knee ridges
    bright_val = 98.0 + n1 * 44.0 + scratches * 0.6
    bright_rgb = np.stack([bright_val * 0.99, bright_val * 1.00, bright_val * 1.05], axis=-1)

    # 3. Dark charcoal weathered wool cloak (organic mottled cloth — NO repeating stripes!)
    cloak_val = 30.0 + n1 * 24.0 + n2 * 16.0
    weave = 2.2 * (np.sin(2 * math.pi * 24.0 * xx) + np.sin(2 * math.pi * 24.0 * yy))
    cloak_rgb = np.stack([cloak_val * 1.03 + weave, cloak_val * 0.99 + weave, cloak_val * 1.05 + weave], axis=-1)

    # 4. Interlocking dark steel chainmail rings
    ring_x = np.sin(2 * math.pi * 14.0 * xx)
    ring_y = np.sin(2 * math.pi * 14.0 * yy + (xx * 14.0 % 2 > 1) * math.pi)
    ring = np.clip(0.5 + 0.5 * (ring_x * ring_y), 0.0, 1.0)
    mail_val = 24.0 + ring * 54.0 + n1 * 14.0
    mail_rgb = np.stack([mail_val * 0.99, mail_val * 1.00, mail_val * 1.05], axis=-1)

    # 5. Distressed dark brown saddle leather
    leath_val = 54.0 + n1 * 32.0 + n2 * 14.0
    leath_rgb = np.stack([leath_val * 1.18, leath_val * 0.80, leath_val * 0.56], axis=-1)

    return {
        "steel":        _make_textured_mat("M_KnightSteel",       steel_rgb,  roughness=0.32, spec=0.72, coat=0.22),
        "steel_bright": _make_textured_mat("M_KnightSteelBright", bright_rgb, roughness=0.24, spec=0.78, coat=0.26),
        "steel_dark":   C.make_mat("M_KnightSteelDark", "#363A43", roughness=0.40, spec=0.60, coat=0.14),
        "visor_void":   C.make_mat("M_KnightVisorVoid", "#0E0C12", roughness=0.88, spec=0.04, coat=0.0),
        "eye_silver":   C.make_mat("M_KnightEyeSilver", "#DCE8FF", roughness=0.12, spec=0.80, coat=0.30),
        "cloak":        _make_textured_mat("M_KnightCloak",       cloak_rgb,  roughness=0.84, spec=0.10, coat=0.0),
        "cloak_dark":   C.make_mat("M_KnightCloakDark", "#211F26", roughness=0.88, spec=0.08, coat=0.0),
        "mail":         _make_textured_mat("M_KnightMail",        mail_rgb,   roughness=0.48, spec=0.50, coat=0.08),
        "leather":      _make_textured_mat("M_KnightLeather",     leath_rgb,  roughness=0.60, spec=0.22, coat=0.04),
        "leather_dark": C.make_mat("M_KnightLeatherDark", "#302119", roughness=0.68, spec=0.16, coat=0.02),
        "bronze":       C.make_mat("M_KnightBronze", "#C7A668", roughness=0.26, spec=0.75, coat=0.20),
    }


def _apply_box_uv(obj, scale=4.2):
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv_layer[li].uv = (v.x * scale, v.y * scale)
            elif ax >= ay:
                uv_layer[li].uv = (v.y * scale, v.z * scale)
            else:
                uv_layer[li].uv = (v.x * scale, v.z * scale)


def _finalize_knight_mesh(parts, name, col):
    out = C.join_objs(parts, name, col)
    _apply_box_uv(out, scale=4.2)
    return out


def _make_poly_plate(name, verts_rings, mat, col, cap_bot=True, cap_top=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    bm_rings = [[bm.verts.new(p) for p in ring] for ring in verts_rings]
    segs = len(verts_rings[0])
    for i in range(len(bm_rings) - 1):
        ra, rb = bm_rings[i], bm_rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    if cap_bot:
        bm.faces.new(list(reversed(bm_rings[0])))
    if cap_top:
        bm.faces.new(bm_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_diamond_blade(name, p_base, p_tip, half_w, half_t, mat, col):
    """True double-edged medieval blade with sharp diamond cross-section & raised central fuller ridge."""
    vb, vt = Vector(p_base), Vector(p_tip)
    axis = (vt - vb).normalized()
    ref = Vector((0, 1, 0)) if abs(axis.y) < 0.85 else Vector((1, 0, 0))
    side = axis.cross(ref).normalized()
    flat = axis.cross(side).normalized()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    fracs = [(0.0, 1.0), (0.35, 0.90), (0.72, 0.62), (1.0, 0.04)]
    rings = []
    for f, sc in fracs:
        c = vb.lerp(vt, f)
        w, t = half_w * sc, half_t * sc
        rings.append([
            bm.verts.new(c + side * w),
            bm.verts.new(c + flat * t),
            bm.verts.new(c - side * w),
            bm.verts.new(c - flat * t),
        ])
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(4):
            sn = (s + 1) % 4
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    # Flat-shaded facets make the forged blade catch dramatic crisp specular highlights!
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = False
    return obj


# ---------------------------------------------------------------------------
# 1. BASE KNIGHT (sleek dark chainmail underbody — zero skin leak!)
# ---------------------------------------------------------------------------
def build_base_knight(km, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.build_redesigned_body_regions(arm, col, km["mail"], km["leather_dark"], belly_mat=None)

    hc = C.HEAD_CTR
    head_parts = [
        C.sculpt_chibi_head("region_head_cowl", km["cloak_dark"], col, radii=(0.110, 0.110, 0.118), ctr=hc),
        C.make_sphere("region_head_void", (0.0, -0.088, hc[2] - 0.004), (0.062, 0.036, 0.066), 12, 8, km["visor_void"], col),
        C.make_sphere("region_head_eye_l", (0.032, -0.120, hc[2] + 0.012), (0.012, 0.004, 0.005), 8, 6, km["eye_silver"], col),
        C.make_sphere("region_head_eye_r", (-0.032, -0.120, hc[2] + 0.012), (0.012, 0.004, 0.005), 8, 6, km["eye_silver"], col),
    ]
    for p in head_parts:
        C.bind_rigid(p, arm, "Head")
    head_obj = C.join_objs(head_parts, "region_head", col)
    _apply_box_uv(head_obj, scale=4.0)

    C.add_shared_animations(arm)
    return arm


# ---------------------------------------------------------------------------
# 2. SLEEK GOTHIC BARBUTE HELM (narrow heroic egg-dome, V-brow, deep T-visor)
# ---------------------------------------------------------------------------
def build_hat_knight_helm(km, col):
    arm = C.create_shared_rig("SharedRig", col)
    hz = C.HEAD_CTR[2] + 0.014
    parts = []

    # Slender tapered egg-dome skull (hides region_head cleanly — zero bucket head!)
    skull = C.make_lathe(
        "hl_skull",
        [
            (hz - 0.152, 0.092, 0.096),  # tight chin gorget taper
            (hz - 0.104, 0.118, 0.122),  # sleek jawline
            (hz - 0.025, 0.136, 0.138),  # cheekbones
            (hz + 0.048, 0.140, 0.144),  # brow peak
            (hz + 0.112, 0.118, 0.124),  # upper dome
            (hz + 0.156, 0.068, 0.078),  # swept crown
            (hz + 0.174, 0.018, 0.024),  # gothic apex
        ],
        segs=20, mat=km["steel"], col=col,
    )
    parts.append(skull)

    # Raised swept gothic crest fin running from brow peak over crown to nape
    crest = C.make_sculpted_strand(
        "hl_crest",
        [
            (0.0, -0.142, hz + 0.048, 0.008, 0.016),
            (0.0, -0.116, hz + 0.124, 0.011, 0.026),
            (0.0, -0.020, hz + 0.184, 0.013, 0.032),
            (0.0,  0.095, hz + 0.154, 0.011, 0.024),
            (0.0,  0.144, hz + 0.040, 0.009, 0.016),
        ],
        8, km["steel_bright"], col,
    )
    parts.append(crest)

    # Fierce angled V-sloped brow ridge above T-visor
    brow = C.make_sculpted_strand(
        "hl_brow",
        [
            (-0.124, -0.084, hz + 0.046, 0.010, 0.013),
            (-0.062, -0.136, hz + 0.030, 0.012, 0.015),
            ( 0.000, -0.149, hz + 0.016, 0.013, 0.016),
            ( 0.062, -0.136, hz + 0.030, 0.012, 0.015),
            ( 0.124, -0.084, hz + 0.046, 0.010, 0.013),
        ],
        8, km["steel_bright"], col,
    )
    parts.append(brow)

    # Deep recessed black T-Visor cutout
    parts.append(C.make_box("hl_ve_l", (0.044, -0.138, hz + 0.005), (0.082, 0.018, 0.019), km["visor_void"], col, rot_xyz=(0, -0.14, 0.34)))
    parts.append(C.make_box("hl_ve_r", (-0.044, -0.138, hz + 0.005), (0.082, 0.018, 0.019), km["visor_void"], col, rot_xyz=(0, 0.14, -0.34)))
    parts.append(C.make_box("hl_vmid", (0.0, -0.142, hz - 0.068), (0.020, 0.026, 0.138), km["visor_void"], col))
    # Subtle glowing sliver inside eye shadow
    parts.append(C.make_sphere("hl_gl_l", (0.034, -0.142, hz + 0.006), (0.009, 0.003, 0.003), 6, 4, km["eye_silver"], col))
    parts.append(C.make_sphere("hl_gl_r", (-0.034, -0.142, hz + 0.006), (0.009, 0.003, 0.003), 6, 4, km["eye_silver"], col))

    # Tapered faceted cheekplates framing narrow central breath slit
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        cheek = C.make_box(
            f"hl_chk_{side}",
            (sx * 0.056, -0.118, hz - 0.070),
            (0.086, 0.038, 0.128),
            km["steel_bright"], col,
            rot_xyz=(0.18, sx * -0.14, sx * 0.42),
        )
        edge = C.make_box(
            f"hl_edg_{side}",
            (sx * 0.016, -0.138, hz - 0.070),
            (0.010, 0.018, 0.128),
            km["steel_bright"], col,
            rot_xyz=(0.16, 0, sx * 0.08),
        )
        rv = C.make_sphere(f"hl_riv_{side}", (sx * 0.108, -0.090, hz - 0.014), (0.009, 0.009, 0.009), 6, 6, km["bronze"], col)
        parts.extend([cheek, edge, rv])

    # Flared dark-steel neck bevor / nape skirt
    parts.append(C.make_lathe(
        "hl_nape",
        [(hz - 0.168, 0.122, 0.126), (hz - 0.138, 0.102, 0.108)],
        segs=18, mat=km["steel_dark"], col=col,
    ))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    _finalize_knight_mesh(parts, "hat_knight_helm", col)
    return arm


# ---------------------------------------------------------------------------
# 3. BROAD HEROIC CUIRASS, 4-LAME PAULDRON, MULTI-FOLD MANTLE/CAPE & 2 SWORDS
# ---------------------------------------------------------------------------
def build_shirt_knight_armor(km, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    # 3a. Contoured V-tapered forged breastplate (heroic broad chest -> slender waist!)
    cuirass = C.make_lathe(
        "k2_cuirass",
        [
            (0.492, 0.118, 0.096),  # slender waist
            (0.548, 0.136, 0.116),  # lower ribs
            (0.625, 0.158, 0.132),  # broad heroic chest!
            (0.696, 0.148, 0.120),  # broad shoulders
            (0.742, 0.096, 0.086),  # neck opening
        ],
        segs=20, mat=km["steel"], col=col,
    )
    C.bind_multi(cuirass, arm, lambda p: (
        {"Chest": C.smoothstep(0.55, 0.62, p.z), "Spine": 1.0 - C.smoothstep(0.55, 0.62, p.z)}
    ))
    parts.append(cuirass)

    # Raised central keel ridge + pointed V-fauld trim + steel gorget collar
    keel = C.make_sculpted_strand(
        "k2_keel",
        [
            (0.0, -0.104, 0.500, 0.011, 0.014),
            (0.0, -0.134, 0.624, 0.016, 0.019),
            (0.0, -0.122, 0.712, 0.012, 0.014),
        ],
        8, km["steel_bright"], col,
    )
    gorget = C.make_lathe("k2_gorget", [(0.718, 0.114, 0.102), (0.760, 0.100, 0.092)], 20, km["steel_bright"], col)
    vfauld = C.make_box("k2_vfauld", (0.0, -0.106, 0.508), (0.126, 0.022, 0.056), km["steel_dark"], col, rot_xyz=(0.12, 0, math.pi / 4))
    for p in (keel, gorget, vfauld):
        C.bind_rigid(p, arm, "Chest")
        parts.append(p)

    # Taut Criss-Cross Leather Chest Harness + Bronze Junction Ring
    for sgn in (1.0, -1.0):
        st = C.make_sculpted_strand(
            f"k2_st_{sgn:.0f}",
            [
                (-sgn * 0.098, -0.102, 0.710, 0.012, 0.008),
                ( 0.000,       -0.138, 0.624, 0.013, 0.009),
                ( sgn * 0.106, -0.100, 0.526, 0.012, 0.008),
            ],
            6, km["leather"], col,
        )
        C.bind_rigid(st, arm, "Chest")
        parts.append(st)
    x_ring = C.make_torus("k2_xring", (0.0, -0.143, 0.624), 0.016, 0.006, 12, 6, km["bronze"], col)
    C.bind_rigid(x_ring, arm, "Chest")
    parts.append(x_ring)

    # 3b. Broad Sweeping Gothic Left Pauldron (+X, viewer's right) w/ 4 overlapping lames!
    p_main = C.make_sphere("k2_pl_main", (0.156, 0.0, 0.696), (0.094, 0.100, 0.080), 16, 10, km["steel_bright"], col, rot_xyz=(0, 0.28, 0))
    p_lip = C.make_torus("k2_pl_lip", (0.148, 0.0, 0.708), 0.086, 0.014, 16, 6, km["steel_bright"], col, rot_xyz=(0, 0.55, 0))
    p_bot = C.make_torus("k2_pl_bot", (0.162, 0.0, 0.664), 0.088, 0.013, 16, 6, km["steel_dark"], col, rot_xyz=(0, 0.30, 0))
    for p in (p_main, p_lip, p_bot):
        C.bind_rigid(p, arm, "UpperArm.L")
        parts.append(p)
    for i in range(4):
        lame = C.make_sphere(
            f"k2_lame_{i}",
            (0.172 + i * 0.012, 0.0, 0.648 - i * 0.024),
            (0.064 - i * 0.005, 0.074 - i * 0.005, 0.019),
            12, 6, km["steel"] if i % 2 == 0 else km["steel_dark"], col,
            rot_xyz=(0, 0.38 + i * 0.06, 0),
        )
        C.bind_rigid(lame, arm, "UpperArm.L")
        parts.append(lame)
    for py in (-0.044, 0.0, 0.044):
        rv = C.make_sphere(f"k2_rv_{py:.2f}", (0.232, py, 0.700), (0.010, 0.010, 0.010), 6, 6, km["bronze"], col)
        C.bind_rigid(rv, arm, "UpperArm.L")
        parts.append(rv)

    # Right shoulder hidden steel cap under heavy mantle
    rp = C.make_sphere("k2_pr", (-0.144, 0.0, 0.684), (0.072, 0.074, 0.060), 12, 8, km["steel_dark"], col)
    C.bind_rigid(rp, arm, "UpperArm.R")
    parts.append(rp)

    # 3c. Multi-Fold Draped Cloth Mantle across RIGHT shoulder (-X) + Sunburst Bronze Clasp
    folds = [
        [(0.088, -0.076, 0.742, 0.036, 0.028), (0.000, -0.106, 0.752, 0.046, 0.032), (-0.098, -0.086, 0.744, 0.062, 0.044), (-0.172, -0.010, 0.716, 0.076, 0.062), (-0.156, 0.092, 0.710, 0.070, 0.056), (-0.032, 0.130, 0.732, 0.056, 0.044), (0.096, 0.106, 0.728, 0.044, 0.034)],
        [(0.040, -0.118, 0.720, 0.026, 0.020), (-0.064, -0.118, 0.712, 0.036, 0.028), (-0.168, -0.070, 0.678, 0.048, 0.036), (-0.194, 0.030, 0.658, 0.044, 0.034)],
        [(-0.158, -0.058, 0.692, 0.040, 0.030), (-0.162, -0.098, 0.624, 0.036, 0.026), (-0.124, -0.122, 0.568, 0.022, 0.016)],
        [(0.096, -0.096, 0.716, 0.028, 0.022), (0.006, -0.128, 0.710, 0.032, 0.022), (-0.096, -0.108, 0.688, 0.034, 0.024)],
    ]
    for i, fpts in enumerate(folds):
        fold_obj = C.make_sculpted_strand(f"k2_mfold_{i}", fpts, 10, km["cloak"] if i % 2 == 0 else km["cloak_dark"], col)
        C.bind_rigid(fold_obj, arm, "Chest")
        parts.append(fold_obj)

    clasp = C.make_sphere("k2_clasp", (0.084, -0.114, 0.722), (0.028, 0.016, 0.028), 12, 8, km["bronze"], col)
    clasp_core = C.make_sphere("k2_clasp_c", (0.084, -0.124, 0.722), (0.014, 0.008, 0.014), 8, 6, km["steel_dark"], col)
    C.bind_rigid(clasp, arm, "Chest")
    C.bind_rigid(clasp_core, arm, "Chest")
    parts.extend([clasp, clasp_core])

    # Billowing Multi-Pleat Tattered Back Cape (sculpted wavy folds down to z ≈ 0.13!)
    cape_rings = []
    pleat_z = [(0.728, 0.168, 0.124, 0.008), (0.560, 0.218, 0.172, 0.016), (0.370, 0.264, 0.216, 0.022), (0.145, 0.308, 0.252, 0.028)]
    n_front = 9
    for z, hw, by, wave in pleat_z:
        outer = []
        inner = []
        for k in range(n_front):
            t = (k / (n_front - 1)) * 2.0 - 1.0
            x = t * hw
            pleat = math.sin(t * math.pi * 2.5) * wave
            hem_jag = (0.024 * math.sin(t * 7.0) - 0.018 * abs(t)) if z < 0.20 else 0.0
            outer.append((x, by + pleat + 0.014, z + hem_jag))
            inner.append((x, by + pleat - 0.008, z + hem_jag))
        cape_rings.append(outer + list(reversed(inner)))
    cape = _make_poly_plate("k2_cape", cape_rings, km["cloak"], col)
    C.bind_multi(cape, arm, lambda p: (
        {"Chest": 1.0} if p.z > 0.60
        else ({"Spine": C.smoothstep(0.40, 0.60, p.z), "Hips": 1.0 - C.smoothstep(0.40, 0.60, p.z)})
    ))
    parts.append(cape)

    # 3d. Ornate Back-Mounted Greatsword (6-ring grip, baroque crossguard, fleur-de-lis pommel!)
    p_base = Vector((0.098, 0.184, 0.870))
    p_top = Vector((0.188, 0.228, 1.115))
    gs_grip = C.make_tube_seg("gs2_grip", p_base, p_top, 0.017, 0.014, 10, km["leather_dark"], col)
    parts.append(gs_grip)
    for i in range(6):
        c_pt = p_base.lerp(p_top, 0.14 + i * 0.14)
        parts.append(C.make_sphere(f"gs2_rg_{i}", c_pt, (0.021, 0.021, 0.008), 8, 6, km["bronze"] if i % 2 == 0 else km["leather"], col))
    # Diamond fleur-de-lis pommel
    parts.append(C.make_sphere("gs2_pom", p_top + Vector((0.008, 0.004, 0.024)), (0.030, 0.022, 0.038), 10, 8, km["bronze"], col, rot_xyz=(0, -0.34, 0)))
    parts.append(C.make_sphere("gs2_ptip", p_top + Vector((0.014, 0.006, 0.056)), (0.014, 0.012, 0.018), 8, 6, km["steel_bright"], col))
    # Curved baroque crossguard with flared scroll tips
    guard_pts = [
        (0.010, 0.172, 0.848, 0.018, 0.014),
        (0.055, 0.180, 0.858, 0.015, 0.014),
        (0.098, 0.184, 0.870, 0.022, 0.018),
        (0.148, 0.194, 0.902, 0.015, 0.014),
        (0.194, 0.204, 0.930, 0.018, 0.014),
    ]
    parts.append(C.make_sculpted_strand("gs2_guard", guard_pts, 8, km["bronze"], col))
    # Diagonal scabbard & steel fuller blade resting cleanly OVER the billowing back cape!
    parts.append(_make_diamond_blade("gs2_blade", (0.102, 0.194, 0.865), (-0.155, 0.254, 0.370), 0.044, 0.016, km["steel_dark"], col))
    for p in parts[-11:]:
        C.bind_rigid(p, arm, "Chest")

    # 3e. Layered Vambraces, Pointed Elbow Cops & Armored Gauntlets
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ua = C.make_sculpted_strand(
            f"k2_ua_{side}",
            [(sx * 0.120, 0.0, 0.684, 0.048), (sx * 0.160, 0.0, 0.628, 0.046), (sx * 0.196, 0.0, 0.574, 0.044)],
            10, km["mail"], col,
        )
        elbow = C.make_sphere(f"k2_el_{side}", (sx * 0.202, 0.010, 0.576), (0.052, 0.048, 0.046), 10, 8, km["steel_bright"], col)
        vamb = C.make_sculpted_strand(
            f"k2_va_{side}",
            [(sx * 0.194, 0.0, 0.572, 0.044), (sx * 0.214, -0.006, 0.514, 0.042), (sx * 0.228, -0.010, 0.462, 0.040)],
            12, km["steel"], col,
        )
        ridge = C.make_box(f"k2_vr_{side}", (sx * 0.246, -0.008, 0.516), (0.014, 0.018, 0.102), km["steel_bright"], col, rot_xyz=(0, sx * -0.18, 0))
        cuff = C.make_torus(f"k2_cf_{side}", (sx * 0.226, -0.010, 0.476), 0.040, 0.010, 14, 6, km["bronze"], col, rot_xyz=(math.pi / 2, 0, 0))
        gaunt = C.make_sphere(f"k2_gn_{side}", (sx * 0.233, -0.014, 0.438), (0.040, 0.036, 0.042), 10, 8, km["steel_dark"], col)
        knuck = C.make_box(f"k2_kn_{side}", (sx * 0.256, -0.022, 0.440), (0.014, 0.046, 0.024), km["steel_bright"], col)
        C.bind_rigid(ua, arm, f"UpperArm.{side}")
        for p in (elbow, vamb, ridge, cuff):
            C.bind_rigid(p, arm, f"LowerArm.{side}")
        for p in (gaunt, knuck):
            C.bind_rigid(p, arm, f"Hand.{side}")
        parts.extend([ua, elbow, vamb, ridge, cuff, gaunt, knuck])

    # 3f. Ornate Left-Hand Short Sword / Dagger w/ True Diamond Double-Edged Blade!
    dg_parts = [
        C.make_tube_seg("dg2_grip", (0.264, 0.006, 0.452), (0.214, -0.048, 0.422), 0.013, 0.012, 8, km["leather_dark"], col),
        C.make_sphere("dg2_pom", (0.274, 0.016, 0.458), (0.022, 0.016, 0.022), 8, 6, km["bronze"], col),
        C.make_sculpted_strand(
            "dg2_guard",
            [(0.168, -0.088, 0.398, 0.014), (0.208, -0.056, 0.418, 0.018), (0.252, -0.028, 0.446, 0.014)],
            8, km["bronze"], col,
        ),
        _make_diamond_blade("dg2_blade", (0.204, -0.060, 0.414), (0.028, -0.236, 0.278), 0.030, 0.011, km["steel_bright"], col),
    ]
    for p in dg_parts:
        C.bind_rigid(p, arm, "Hand.L")
        parts.append(p)

    _finalize_knight_mesh(parts, "clothes_shirt_knight_armor", col)
    return arm


# ---------------------------------------------------------------------------
# 4. TWIN ANGLED BELTS, POUCH, MAIL TABARD, 3-TIER TASSETS, POLEYNS & GREAVES
# ---------------------------------------------------------------------------
def build_pants_knight_armor(km, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    p_mesh = bpy.data.meshes.new("k2_pelvis")
    p_obj = bpy.data.objects.new("k2_pelvis", p_mesh)
    C.link(p_obj, col)
    bm = bmesh.new()
    rings_zr = [(0.388, 0.120, 0.098), (0.418, 0.128, 0.104), (0.448, 0.130, 0.106), (0.478, 0.128, 0.104), (0.506, 0.122, 0.098)]
    segs = 20
    rings = [[bm.verts.new((rx * math.cos((s / segs) * 2 * math.pi),
                            ry * math.sin((s / segs) * 2 * math.pi), z)) for s in range(segs)] for z, rx, ry in rings_zr]
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            fc = f.calc_center_median()
            if fc.y > 0.045 and math.hypot(fc.x, fc.z - C.TAIL_OPENING_CTR[2]) < 0.042:
                bm.faces.remove(f)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(p_mesh)
    bm.free()
    C.smooth_and_mat(p_obj, km["mail"])
    C.bind_rigid(p_obj, arm, "Hips")
    parts.append(p_obj)

    tail_trim = C.make_torus("k2_tail_trim", C.TAIL_OPENING_CTR, 0.038, 0.008, 14, 8, km["steel_dark"], col)
    belt_hi = C.make_lathe("k2_bhi", [(0.486, 0.134, 0.112), (0.514, 0.134, 0.112)], 22, km["leather"], col)
    belt_lo = C.make_lathe("k2_blo", [(0.446, 0.136, 0.114), (0.474, 0.136, 0.114)], 22, km["leather_dark"], col)
    buckle = C.make_box("k2_bck", (0.0, -0.116, 0.500), (0.040, 0.016, 0.034), km["bronze"], col)
    tongue = C.make_box("k2_tng", (-0.056, -0.114, 0.358), (0.022, 0.010, 0.215), km["leather"], col, rot_xyz=(0.06, -0.04, 0))
    t_tip = C.make_box("k2_ttip", (-0.060, -0.118, 0.252), (0.026, 0.012, 0.022), km["bronze"], col)
    # Stitched leather pouch with flap on left hip (+X)
    pouch = C.make_box("k2_pch", (0.144, -0.020, 0.432), (0.048, 0.076, 0.072), km["leather"], col, rot_xyz=(0, 0.18, 0))
    pflap = C.make_box("k2_pfl", (0.150, -0.022, 0.456), (0.052, 0.078, 0.034), km["leather_dark"], col, rot_xyz=(0, 0.18, 0))
    pbtn = C.make_sphere("k2_pbt", (0.172, -0.024, 0.442), (0.008, 0.008, 0.008), 6, 6, km["bronze"], col)
    # Tattered chainmail front tabard
    tabard = C.make_box("k2_tab", (0.0, -0.106, 0.340), (0.094, 0.016, 0.210), km["mail"], col, rot_xyz=(0.05, 0, 0))
    for p in (tail_trim, belt_hi, belt_lo, buckle, tongue, t_tip, pouch, pflap, pbtn, tabard):
        C.bind_rigid(p, arm, "Hips")
        parts.append(p)

    # 3-Tier Hip Tassets, Thigh Cuisses, Pointed Medieval Knee Poleyns w/ Fan Wings & Fluted Greaves!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        for t in range(3):
            tas = C.make_box(
                f"k2_tas_{side}_{t}",
                (sx * (0.098 + t * 0.006), -0.022, 0.422 - t * 0.040),
                (0.058, 0.120 - t * 0.006, 0.042),
                km["steel_dark"] if t % 2 == 0 else km["steel"], col,
                rot_xyz=(0, sx * (0.24 + t * 0.06), 0),
            )
            C.bind_rigid(tas, arm, f"Thigh.{side}")
            parts.append(tas)
        cuisse = C.make_tube_seg(f"k2_cui_{side}", (sx * 0.064, 0.0, 0.425), (sx * 0.064, 0.0, 0.228), 0.068, 0.058, 12, km["steel"], col)
        knee = C.make_sphere(f"k2_kn_{side}", (sx * 0.064, -0.040, 0.236), (0.056, 0.054, 0.056), 12, 8, km["steel_bright"], col)
        k_pt = C.make_box(f"k2_kpt_{side}", (sx * 0.064, -0.072, 0.236), (0.032, 0.024, 0.046), km["steel_bright"], col, rot_xyz=(0, math.pi / 4, 0))
        k_wing = C.make_sphere(f"k2_kw_{side}", (sx * 0.118, -0.012, 0.236), (0.018, 0.042, 0.044), 10, 6, km["steel_dark"], col)
        greave = C.make_tube_seg(f"k2_gr_{side}", (sx * 0.064, 0.0, 0.238), (sx * 0.064, 0.0, 0.064), 0.058, 0.048, 12, km["steel"], col)
        ridge = C.make_box(f"k2_grr_{side}", (sx * 0.064, -0.054, 0.150), (0.014, 0.018, 0.148), km["steel_bright"], col)
        C.bind_rigid(cuisse, arm, f"Thigh.{side}")
        for p in (knee, k_pt, k_wing, greave, ridge):
            C.bind_rigid(p, arm, f"Shin.{side}")
        parts.extend([cuisse, knee, k_pt, k_wing, greave, ridge])

    _finalize_knight_mesh(parts, "clothes_pants_knight_armor", col)
    return arm


# ---------------------------------------------------------------------------
# 5. POINTED MULTI-LAME STEEL SABATONS (flush at Z = 0.000)
# ---------------------------------------------------------------------------
def build_shoes_knight_boots(km, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sole = C.make_sphere(f"s2_sole_{side}", (sx * 0.064, -0.034, 0.014), (0.056, 0.094, 0.018), 14, 8, km["steel_dark"], col, flatten_bottom_z=0.0)
        vamp = C.make_sphere(f"s2_vamp_{side}", (sx * 0.064, -0.028, 0.044), (0.054, 0.080, 0.038), 14, 8, km["steel"], col, flatten_bottom_z=0.014)
        lame1 = C.make_sphere(f"s2_l1_{side}", (sx * 0.064, -0.068, 0.034), (0.048, 0.042, 0.028), 10, 6, km["steel_bright"], col, flatten_bottom_z=0.008)
        toe = C.make_tube_seg(f"s2_toe_{side}", (sx * 0.064, -0.092, 0.024), (sx * 0.064, -0.132, 0.014), 0.032, 0.010, 8, km["steel_bright"], col)
        cuff = C.make_torus(f"s2_cuff_{side}", (sx * 0.064, 0.0, 0.074), 0.048, 0.012, 14, 6, km["steel_dark"], col, rot_xyz=(math.pi / 2, 0, 0))
        for p in (sole, vamp, lame1, toe, cuff):
            C.bind_rigid(p, arm, f"Foot.{side}")
            parts.append(p)
    _finalize_knight_mesh(parts, "shoes_knight_boots", col)
    return arm


# ---------------------------------------------------------------------------
# Export + Moody Reference Portrait + TRUE 4-Angle Proof Sheet
# ---------------------------------------------------------------------------
def _rebind(item_col, base_arm):
    for o in list(item_col.objects):
        if o.type == 'MESH':
            o.parent = base_arm
            for m in o.modifiers:
                if m.type == 'ARMATURE':
                    m.object = base_arm


def _hide_covered(col, hide_set):
    for o in col.objects:
        if o.name.split(".")[0] in hide_set:
            o.hide_render = True


def render_preview_and_proof():
    hide_knight = {"region_torso", "region_upper_arms", "region_forearms", "region_pelvis", "region_thighs", "region_shins", "region_feet", "region_head"}

    # 1. Moody Reference-Style Portrait (base_knight.png)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    km = build_knight_materials_v2()
    cam = C.setup_studio()
    world_bg = scene.world.node_tree.nodes.get("Background")
    if world_bg:
        world_bg.inputs["Color"].default_value = (*C.srgb_hex("#353031"), 1.0)
        world_bg.inputs["Strength"].default_value = 0.72
    bc = C.get_col("PrevKnightV2")
    arm = build_base_knight(km, bc)
    for idx, fn in enumerate([build_hat_knight_helm, build_shirt_knight_armor, build_pants_knight_armor, build_shoes_knight_boots]):
        ec = C.get_col(f"PK2_{idx}")
        fn(km, ec)
        _rebind(ec, arm)
    C.set_clip_frame(arm, "idle", 1)
    _hide_covered(bc, hide_knight)
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    C.point_cam(cam, (0.48, -2.35, 0.78), (0.0, 0.0, 0.56))
    scene.render.filepath = os.path.join(C.PREVIEWS_DIR, "base_knight.png")
    bpy.ops.render.render(write_still=True)

    # 2. TRUE 4-Angle Proof Sheet: Front | 3/4 Hero | TRUE BACK | Close-Up Upper/Helm
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = C.setup_studio()

    def _spawn(x, yaw):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(PUB, "bases/base_knight.glb"))
        base_objs = [o for o in bpy.data.objects if o not in before]
        base_arm = next(o for o in base_objs if o.type == 'ARMATURE')
        for o in base_objs:
            if o.type == 'MESH' and o.name.split(".")[0] in hide_knight:
                o.hide_render = True
        for rel in ("hat/hat_knight_helm.glb", "clothes/shirt_knight_armor.glb", "clothes/pants_knight_armor.glb", "shoes/shoes_knight_boots.glb"):
            b2 = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(PUB, rel))
            i_objs = [o for o in bpy.data.objects if o not in b2]
            i_arm = next((o for o in i_objs if o.type == 'ARMATURE'), None)
            for o in i_objs:
                if o.type == 'MESH':
                    o.parent = base_arm
                    for m in o.modifiers:
                        if m.type == 'ARMATURE':
                            m.object = base_arm
            if i_arm:
                i_arm.hide_render = True
        base_arm.rotation_mode = 'XYZ'  # override glTF quaternion so yaw actually turns!
        base_arm.location = Vector((x, 0.0, 0.0))
        base_arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')

    _spawn(-1.05, 0.0)       # Front
    _spawn( 0.00, -0.58)     # 3/4 Hero
    _spawn( 1.05, math.pi)   # TRUE BACK (cape pleats + diagonal greatsword!)

    scene.render.resolution_x = 1650
    scene.render.resolution_y = 760
    C.point_cam(cam, (0.0, -3.55, 0.96), (0.0, 0.0, 0.56))
    scene.render.filepath = os.path.join(BLENDER_DIR, "knight_proof.png")
    bpy.ops.render.render(write_still=True)
    print(f"[PROOF] Saved {os.path.join(BLENDER_DIR, 'knight_proof.png')}")


def main():
    jobs = [
        ("BaseKnight", C.BASES_DIR, "base_knight.glb", build_base_knight, True),
        ("HatKnightHelm", C.HAT_DIR, "hat_knight_helm.glb", build_hat_knight_helm, False),
        ("ShirtKnightArmor", C.CLOTHES_DIR, "shirt_knight_armor.glb", build_shirt_knight_armor, False),
        ("PantsKnightArmor", C.CLOTHES_DIR, "pants_knight_armor.glb", build_pants_knight_armor, False),
        ("ShoesKnightBoots", C.SHOES_DIR, "shoes_knight_boots.glb", build_shoes_knight_boots, False),
    ]
    for cname, out_dir, fname, fn, with_anim in jobs:
        os.makedirs(out_dir, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        col = C.get_col(cname)
        fn(build_knight_materials_v2(), col)
        C.export_glb(col, os.path.join(out_dir, fname), with_animations=with_anim)

    render_preview_and_proof()
    print("[DONE] Dark Knight v2 sculpted + weathered textures exported!")


if __name__ == "__main__":
    main()
