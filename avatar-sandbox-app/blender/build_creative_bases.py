"""
Build & export the Astro Bot & Axolotl Creative Avatar & Outfit Drop:
  1. public/avatars/bases/base_astro.glb       (<= 340,000 bytes, 5 anims) + previews/base_astro.png (512x512)
  2. public/avatars/bases/base_axolotl.glb     (<= 340,000 bytes, 5 anims) + previews/base_axolotl.png (512x512)
  3. public/avatars/clothes/shirt_astro_pack.glb (<= 120,000 bytes, 0 anims, hides torso + upper_arms, M_ShirtWhite)
  4. public/avatars/hat/hat_astro_helm.glb     (<= 120,000 bytes, 0 anims, bound to Head)
  5. public/avatars/hat/hat_sprout.glb         (<= 120,000 bytes, 0 anims, bound to Head)

Art direction: PURE smooth satin color-blocking — ZERO noise textures, crisp playful silhouettes,
Nintendo / Animal Crossing / Astro Bot toy polish.
Does NOT modify cartoon_rig_core.py or any existing GLBs.
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import cartoon_rig_core as C


# ---------------------------------------------------------------------------
# Material & Utility Helpers
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_emissive_mat(name, hex_color, emit_hex=None, emit_strength=1.6, roughness=0.22, spec=0.55, coat=0.25):
    m = C.make_mat(name, hex_color, roughness=roughness, spec=spec, coat=coat)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    ec = emit_hex or hex_color
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*C.srgb_hex(ec), 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m


def build_creative_materials():
    """Smooth satin color-blocked palette. Preserves M_ShirtWhite for runtime swatch tinting."""
    base = C.build_cartoon_materials()
    base.update({
        # Astro Bot palette
        "astro_white":      C.make_mat("M_AstroWhite", "#FAFBFD", roughness=0.24, spec=0.58, coat=0.35),
        "astro_panel":      C.make_mat("M_AstroPanel", "#E5ECF6", roughness=0.32, spec=0.45, coat=0.18),
        "astro_cobalt":     C.make_mat("M_AstroCobalt", "#3B7BFF", roughness=0.28, spec=0.56, coat=0.26),
        "astro_cobalt_dk":  C.make_mat("M_AstroCobaltDk", "#2454CC", roughness=0.34, spec=0.50, coat=0.18),
        "astro_visor":      C.make_mat("M_AstroVisor", "#161D33", roughness=0.08, spec=0.88, coat=0.72),
        "astro_cyan":       make_emissive_mat("M_AstroCyan", "#38E8FF", "#38E8FF", emit_strength=1.8, roughness=0.16, coat=0.30),
        "astro_led_cyan":   make_emissive_mat("M_AstroLedCyan", "#4DF5FF", "#4DF5FF", emit_strength=2.8, roughness=0.12, coat=0.20),
        "astro_led_pink":   make_emissive_mat("M_AstroLedPink", "#FF8BB5", "#FF8BB5", emit_strength=1.8, roughness=0.22, coat=0.15),
        "astro_silver":     C.make_mat("M_AstroSilver", "#C8D2E0", roughness=0.26, spec=0.72, coat=0.24),
        "astro_silver_dk":  C.make_mat("M_AstroSilverDk", "#8D9AB0", roughness=0.34, spec=0.62, coat=0.18),
        "flame_gold":       make_emissive_mat("M_FlameGold", "#FFD166", "#FFC43D", emit_strength=2.4, roughness=0.22, coat=0.0),
        "flame_cyan":       make_emissive_mat("M_FlameCyan", "#4DF5FF", "#38E8FF", emit_strength=3.0, roughness=0.18, coat=0.0),
        # Axolotl palette
        "axo_pink":         C.make_mat("M_AxoPink", "#FFB8CD", roughness=0.38, spec=0.38, coat=0.14),
        "axo_belly":        C.make_mat("M_AxoBelly", "#FFF2F6", roughness=0.44, spec=0.30, coat=0.08),
        "axo_paw":          C.make_mat("M_AxoPaw", "#FFA3BF", roughness=0.40, spec=0.36, coat=0.12),
        "axo_gill":         C.make_mat("M_AxoGill", "#FF6B97", roughness=0.36, spec=0.42, coat=0.18),
        "axo_gill_tip":     C.make_mat("M_AxoGillTip", "#F25082", roughness=0.34, spec=0.46, coat=0.20),
        "axo_iris":         C.make_mat("M_AxoIris", "#FF78A8", roughness=0.16, spec=0.62, coat=0.35),
        "axo_blush":        C.make_mat("M_AxoBlush", "#FF85AA", roughness=0.52, spec=0.20, coat=0.0),
        # Hats
        "halo_cyan":        make_emissive_mat("M_HaloCyan", "#38E8FF", "#4DF5FF", emit_strength=2.6, roughness=0.16, coat=0.35),
        "halo_gold":        make_emissive_mat("M_HaloGold", "#FFD166", "#FFBE3D", emit_strength=0.9, roughness=0.20, spec=0.78, coat=0.28),
        "sprout_light":     C.make_mat("M_SproutLight", "#4CD964", roughness=0.34, spec=0.44, coat=0.16),
        "sprout_dark":      C.make_mat("M_SproutDark", "#2EB85C", roughness=0.40, spec=0.38, coat=0.12),
    })
    return base


def make_smooth_strand_pt(name, pts_r, segs, mat, col):
    """Parallel-transport twist-free sculpted strand along [(x,y,z,rx[,ry]), ...]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rings = []
    n = len(pts_r)
    prev_u = None
    for i, item in enumerate(pts_r):
        p = Vector(item[:3])
        rx = item[3]
        ry = item[4] if len(item) > 4 else rx
        if i == 0:
            t = (Vector(pts_r[1][:3]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts_r[-2][:3])).normalized()
        else:
            t = (Vector(pts_r[i + 1][:3]) - Vector(pts_r[i - 1][:3])).normalized()
        if t.length < 1e-5:
            t = Vector((0, 0, 1))
        if prev_u is None:
            ref = Vector((0, 1, 0)) if abs(t.y) < 0.85 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
        else:
            u = prev_u - t * prev_u.dot(t)
            if u.length < 1e-5:
                ref = Vector((1, 0, 0)) if abs(t.x) < 0.85 else Vector((0, 1, 0))
                u = t.cross(ref)
            u.normalize()
        prev_u = u
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new(p + u * (rx * math.cos(a)) + v * (ry * math.sin(a))))
        rings.append(ring)
    for i in range(n - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def make_beveled_ring(name, p0, p1, r_outer, r_mid, segs, mat, col):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = 0.5 * (v0 + v1)
    rot_m = diff.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    profile = [
        (-length * 0.5, r_mid),
        (-length * 0.25, r_outer),
        (length * 0.25, r_outer),
        (length * 0.5, r_mid),
    ]
    rings = []
    for z, r in profile:
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new(rot_m @ Vector((r * math.cos(a), r * math.sin(a), z)) + mid))
        rings.append(ring)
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
    C.smooth_and_mat(obj, mat)
    return obj


def make_star_3d(name, center, r_outer, r_inner, thick, mat, col, rot_xyz=(0, 0, 0), points=5):
    """Chunky puffy N-pointed cartoon star (faces -Y before rotation)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    n_pts = points * 2
    front_ring = []
    back_ring = []
    for i in range(n_pts):
        a = math.pi / 2.0 + (i / float(n_pts)) * 2.0 * math.pi
        r = r_outer if (i % 2 == 0) else r_inner
        px = r * math.cos(a)
        pz = r * math.sin(a)
        front_ring.append(bm.verts.new(rot_m @ Vector((px, -thick * 0.45, pz)) + ctr))
        back_ring.append(bm.verts.new(rot_m @ Vector((px, thick * 0.45, pz)) + ctr))
    cf = bm.verts.new(rot_m @ Vector((0.0, -thick * 0.92, 0.0)) + ctr)
    cb = bm.verts.new(rot_m @ Vector((0.0, thick * 0.92, 0.0)) + ctr)
    for i in range(n_pts):
        inext = (i + 1) % n_pts
        bm.faces.new((cf, front_ring[i], front_ring[inext]))
        bm.faces.new((cb, back_ring[inext], back_ring[i]))
        bm.faces.new((front_ring[i], back_ring[i], back_ring[inext], front_ring[inext]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def make_curved_visor_patch(name, u_half, nz_min, nz_max, offset, thick, seg_u, seg_v, mat, col,
                            radii=C.HEAD_RADII, ctr=C.HEAD_CTR, corner_round=0.22):
    """Smooth rounded-rectangle LED visor hugging the sculpted chibi head front (-Y)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    rx, ry, rz = radii
    cx, cy, cz = ctr

    def _pt(u_norm, v_norm, disp):
        # Superellipse rounding on normalized [-1,1]^2 grid for crisp toy visor corners
        r_inf = max(abs(u_norm), abs(v_norm))
        if r_inf > 1e-4:
            p = 1.0 / max(0.08, corner_round)
            r_p = (abs(u_norm) ** p + abs(v_norm) ** p) ** (1.0 / p)
            sc = r_inf / max(r_p, 1e-4)
            u_r = u_norm * sc
            v_r = v_norm * sc
        else:
            u_r, v_r = 0.0, 0.0
        nz = 0.5 * (nz_min + nz_max) + 0.5 * (nz_max - nz_min) * v_r
        ang = u_r * u_half
        sx_ch = C._cheek_scale_x(nz)
        sy_ch = 1.0 + 0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2)
        r_h = math.sqrt(max(0.04, 1.0 - nz * nz))
        nx = r_h * math.sin(ang)
        ny = -r_h * math.cos(ang)
        return Vector((
            cx + nx * (rx * sx_ch + disp),
            cy + ny * (ry * sy_ch + disp),
            cz + nz * (rz + disp * 0.65),
        ))

    fg, bg = [], []
    for iv in range(seg_v + 1):
        vn = (iv / float(seg_v)) * 2.0 - 1.0
        rf, rb = [], []
        for iu in range(seg_u + 1):
            un = (iu / float(seg_u)) * 2.0 - 1.0
            # Soft dome pillowing across the visor glass
            dome = 0.004 * (1.0 - 0.5 * (un * un + vn * vn))
            rf.append(bm.verts.new(_pt(un, vn, offset + dome)))
            rb.append(bm.verts.new(_pt(un, vn, offset - thick)))
        fg.append(rf)
        bg.append(rb)

    for iv in range(seg_v):
        for iu in range(seg_u):
            bm.faces.new((fg[iv][iu], fg[iv][iu + 1], fg[iv + 1][iu + 1], fg[iv + 1][iu]))
            bm.faces.new((bg[iv][iu + 1], bg[iv][iu], bg[iv + 1][iu], bg[iv + 1][iu + 1]))
    for iu in range(seg_u):
        bm.faces.new((bg[0][iu], bg[0][iu + 1], fg[0][iu + 1], fg[0][iu]))
        bm.faces.new((fg[-1][iu], fg[-1][iu + 1], bg[-1][iu + 1], bg[-1][iu]))
    for iv in range(seg_v):
        bm.faces.new((fg[iv][0], fg[iv + 1][0], bg[iv + 1][0], bg[iv][0]))
        bm.faces.new((bg[iv][-1], bg[iv + 1][-1], fg[iv + 1][-1], fg[iv][-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _visor_pt(ang, nz, disp=0.009, radii=C.HEAD_RADII, ctr=C.HEAD_CTR):
    rx, ry, rz = radii
    cx, cy, cz = ctr
    sx_ch = C._cheek_scale_x(nz)
    sy_ch = 1.0 + 0.04 * math.exp(-((nz + 0.20) / 0.35) ** 2)
    r_h = math.sqrt(max(0.04, 1.0 - nz * nz))
    nx = r_h * math.sin(ang)
    ny = -r_h * math.cos(ang)
    return Vector((
        cx + nx * (rx * sx_ch + disp),
        cy + ny * (ry * sy_ch + disp),
        cz + nz * (rz + disp * 0.65),
    ))


def _make_rounded_box(name, center, size, mat, col, bevel_frac=0.22, rot_xyz=(0, 0, 0), bevel_segs=1):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    bwidth = min(sx, sy, sz) * bevel_frac
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bwidth, segments=bevel_segs, profile=0.5, affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def _make_open_collar_arc(name, z_bot, z_top, rx_in, ry_in, rx_out, ry_out,
                          gap_half_rad, segs, mat, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()
    start_a = -math.pi / 2.0 + gap_half_rad
    end_a = 1.5 * math.pi - gap_half_rad
    slices = []
    for i in range(segs + 1):
        t = i / float(segs)
        a = start_a + (end_a - start_a) * t
        ca, sa = math.cos(a), math.sin(a)
        end_fade = min(1.0, min(t, 1.0 - t) / 0.14)
        zt = z_bot + (z_top - z_bot) * (0.55 + 0.45 * end_fade)
        slices.append((
            bm.verts.new((rx_in * ca, ry_in * sa, z_bot)),
            bm.verts.new((rx_out * ca, ry_out * sa, z_bot)),
            bm.verts.new((rx_out * ca, ry_out * sa, zt)),
            bm.verts.new((rx_in * ca, ry_in * sa, zt)),
        ))
    for i in range(segs):
        a0, a1, a2, a3 = slices[i]
        b0, b1, b2, b3 = slices[i + 1]
        bm.faces.new((a0, b0, b1, a1))
        bm.faces.new((a1, b1, b2, a2))
        bm.faces.new((a2, b2, b3, a3))
        bm.faces.new((a3, b3, b0, a0))
    bm.faces.new(slices[0])
    bm.faces.new((slices[-1][3], slices[-1][2], slices[-1][1], slices[-1][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


# ---------------------------------------------------------------------------
# 1. BASE: ASTRO BOT (pearl-white ceramic chibi robot)
# ---------------------------------------------------------------------------
def build_base_astro(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)

    wm = mats["astro_white"]
    pm = mats["astro_panel"]
    bm_col = mats["astro_cobalt"]
    bdk = mats["astro_cobalt_dk"]
    vm = mats["astro_visor"]
    cm = mats["astro_cyan"]
    led_c = mats["astro_led_cyan"]
    led_p = mats["astro_led_pink"]

    # Torso: pearl-white ceramic pod + cobalt collar ring + glowing cyan chest core + waist accent
    torso_shell = C.make_lathe(
        "_as_torso_shell",
        [
            (0.490, 0.114, 0.090),
            (0.545, 0.121, 0.096),
            (0.618, 0.119, 0.093),
            (0.686, 0.107, 0.085),
            (0.725, 0.065, 0.057),
        ],
        segs=16, mat=wm, col=col,
    )
    chest_bezel = C.make_torus("_as_core_bez", (0.0, -0.094, 0.616), 0.032, 0.0075, 14, 6, bm_col, col)
    chest_core = C.make_sphere("_as_core_glow", (0.0, -0.093, 0.616), (0.028, 0.011, 0.028), 12, 6, cm, col)
    chest_ring = C.make_torus("_as_core_in", (0.0, -0.099, 0.616), 0.017, 0.0038, 12, 5, wm, col)
    chest_stripe_top = C.make_torus("_as_collar_ring", (0.0, 0.0, 0.708), 0.068, 0.008, 14, 5, bm_col, col, rot_xyz=(math.pi / 2, 0, 0))
    # Subtle rear ceramic pack plate
    back_plate = _make_rounded_box("_as_back_plate", (0.0, 0.090, 0.620), (0.105, 0.028, 0.108), pm, col, bevel_frac=0.24)
    back_led = _make_rounded_box("_as_back_led", (0.0, 0.103, 0.642), (0.050, 0.008, 0.012), cm, col, bevel_frac=0.35)
    torso = C.join_objs([torso_shell, chest_bezel, chest_core, chest_ring, chest_stripe_top, back_plate, back_led], "region_torso", col)
    C.bind_multi(torso, arm, lambda p: (
        {"Neck": 0.4, "Chest": 0.6} if p.z >= 0.715
        else {"Chest": C.smoothstep(0.56, 0.63, p.z), "Spine": 1.0 - C.smoothstep(0.56, 0.63, p.z)}
    ))

    # Neck (cobalt mechanical neck joint!)
    neck = C.make_lathe(
        "region_neck",
        [(0.700, 0.052, 0.046), (0.752, 0.046, 0.042), (0.808, 0.045, 0.041)],
        segs=12, mat=bm_col, col=col,
    )
    C.bind_rigid(neck, arm, "Neck")

    # Upper arms (clean cobalt shoulder ball + pearl-white tube + crisp cobalt elbow ball)
    ua_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sh = C.make_sphere(f"_as_ua_sh_{side}", (sx * 0.108, 0.0, 0.680), (0.041, 0.040, 0.041), 10, 6, bm_col, col)
        tube = make_smooth_strand_pt(
            f"_as_ua_{side}",
            [
                (sx * 0.124, 0.0, 0.666, 0.034),
                (sx * 0.158, 0.0, 0.625, 0.034),
                (sx * 0.186, 0.0, 0.588, 0.031),
            ],
            segs=10, mat=wm, col=col,
        )
        el = C.make_sphere(f"_as_ua_el_{side}", (sx * 0.194, 0.0, 0.575), (0.035, 0.035, 0.034), 10, 6, bm_col, col)
        for p in (sh, tube, el):
            C.bind_rigid(p, arm, f"UpperArm.{side}")
            ua_parts.append(p)
    C.join_objs(ua_parts, "region_upper_arms", col)

    # Forearms (sleek pearl-white flared gauntlets starting cleanly below cobalt elbow ball + cobalt wrist cuff)
    fa_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        f = make_smooth_strand_pt(
            f"_as_fa_{side}",
            [
                (sx * 0.198, -0.002, 0.562, 0.030),
                (sx * 0.213, -0.006, 0.514, 0.033),
                (sx * 0.224, -0.010, 0.472, 0.030),
            ],
            segs=10, mat=wm, col=col,
        )
        cuff = make_beveled_ring(
            f"_as_wcf_{side}",
            (sx * 0.221, -0.009, 0.480), (sx * 0.226, -0.011, 0.460),
            0.034, 0.030, 10, bm_col, col,
        )
        for p in (f, cuff):
            C.bind_rigid(p, arm, f"LowerArm.{side}")
            fa_parts.append(p)
    C.join_objs(fa_parts, "region_forearms", col)

    # Paws / hands (cobalt-blue rounded robot mittens + white dorsal knuckle pad)
    h_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        palm = C.make_sphere(f"_as_hm_{side}", (sx * 0.233, -0.012, 0.438), (0.035, 0.029, 0.038), 10, 6, bm_col, col)
        thumb = C.make_sphere(f"_as_ht_{side}", (sx * 0.208, -0.028, 0.448), (0.0155, 0.0145, 0.020), 8, 5, bm_col, col, rot_xyz=(0.35, sx * 0.5, 0))
        pad = C.make_sphere(f"_as_hp_{side}", (sx * 0.244, -0.026, 0.442), (0.015, 0.012, 0.015), 8, 5, wm, col)
        for p in (palm, thumb, pad):
            C.bind_rigid(p, arm, f"Hand.{side}")
            h_parts.append(p)
    C.join_objs(h_parts, "region_hands", col)

    # Pelvis (cobalt mechanical hip joint belt + white pod)
    pel_shell = C.make_lathe(
        "_as_pel_shell",
        [(0.395, 0.106, 0.084), (0.445, 0.116, 0.092), (0.502, 0.112, 0.088)],
        segs=14, mat=wm, col=col,
    )
    pel_belt = C.make_lathe(
        "_as_pel_belt",
        [(0.460, 0.119, 0.095), (0.486, 0.118, 0.094)],
        segs=14, mat=bm_col, col=col, cap_bot=False, cap_top=False,
    )
    pelvis = C.join_objs([pel_shell, pel_belt], "region_pelvis", col)
    C.bind_rigid(pelvis, arm, "Hips")

    # Thighs (white + crisp cobalt knee joint ball cleanly proud of tube ends)
    th_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        t = C.make_tube_seg(f"_as_th_{side}", (sx * 0.064, 0.0, 0.430), (sx * 0.064, 0.0, 0.252), 0.055, 0.046, 12, wm, col)
        hip_j = C.make_sphere(f"_as_hj_{side}", (sx * 0.064, 0.0, 0.408), (0.052, 0.048, 0.028), 10, 5, bdk, col)
        knee_j = C.make_sphere(f"_as_kj_{side}", (sx * 0.064, -0.002, 0.238), (0.049, 0.049, 0.036), 10, 6, bm_col, col)
        for p in (t, hip_j, knee_j):
            C.bind_rigid(p, arm, f"Thigh.{side}")
            th_parts.append(p)
    C.join_objs(th_parts, "region_thighs", col)

    # Shins (chunky pearl-white Astro lower legs starting cleanly below knee ball + cobalt ankle collar)
    sh_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        s = C.make_lathe(
            f"_as_sh_{side}",
            [(0.060, 0.042, 0.042), (0.118, 0.048, 0.048), (0.198, 0.047, 0.047), (0.222, 0.044, 0.044)],
            segs=12, mat=wm, col=col, center_xy=(sx * 0.064, 0.0),
        )
        ank = make_beveled_ring(
            f"_as_ank_{side}",
            (sx * 0.064, 0.0, 0.052), (sx * 0.064, 0.0, 0.078),
            0.048, 0.043, 12, bm_col, col,
        )
        for p in (s, ank):
            C.bind_rigid(p, arm, f"Shin.{side}")
            sh_parts.append(p)
    C.join_objs(sh_parts, "region_shins", col)

    # Feet (cobalt-blue paws/boots with white toe sheen & flat sole at Z = 0.000)
    ft_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sole = C.make_sphere(f"_as_ft_{side}", (sx * 0.064, -0.028, 0.027), (0.049, 0.071, 0.034), 12, 6, bm_col, col, flatten_bottom_z=0.0)
        cap = C.make_sphere(f"_as_ftc_{side}", (sx * 0.064, -0.036, 0.038), (0.041, 0.052, 0.022), 10, 5, wm, col)
        for p in (sole, cap):
            C.bind_rigid(p, arm, f"Foot.{side}")
            ft_parts.append(p)
    C.join_objs(ft_parts, "region_feet", col)

    # Head: pearl-white ceramic helmet + curved dark-navy LED visor + glowing cyan eyes/smile + pink pixel blushes
    head_parts = [
        C.sculpt_chibi_head("_as_head_main", wm, col, seg_u=18, seg_v=12),
        # Cobalt bezel rim hugging right behind the dark-navy visor glass
        make_curved_visor_patch("_as_visor_bez", u_half=0.92, nz_min=-0.46, nz_max=0.40, offset=0.006, thick=0.012, seg_u=12, seg_v=6, mat=bm_col, col=col, corner_round=0.28),
        # Glossy curved dark-navy LED visor screen
        make_curved_visor_patch("_as_visor_scr", u_half=0.84, nz_min=-0.40, nz_max=0.34, offset=0.0095, thick=0.010, seg_u=12, seg_v=6, mat=vm, col=col, corner_round=0.30),
    ]

    # Subtle sleek helmet crown stripe + forehead cyan status pip
    crown_pts = []
    for i in range(6):
        t = i / 5.0
        ang_z = 0.48 + t * 1.65  # from just above visor over crown to back
        nz = math.sin(ang_z)
        ny = -math.cos(ang_z)
        r_s = 1.008
        crown_pts.append((0.0, C.HEAD_CTR[1] + ny * C.HEAD_RADII[1] * r_s, C.HEAD_CTR[2] + nz * C.HEAD_RADII[2] * r_s, 0.011, 0.0045))
    head_parts.append(make_smooth_strand_pt("_as_crown_band", crown_pts, 6, pm, col))
    # Tiny glowing forehead pill sensor above visor (keeps crown clear for hats!)
    forehead_p = _visor_pt(0.0, 0.49, disp=0.0045)
    head_parts.append(_make_rounded_box("_as_fh_led", forehead_p, (0.028, 0.008, 0.009), cm, col, bevel_frac=0.35, rot_xyz=(-0.50, 0.0, 0.0)))

    # Glowing LED eyes, smile, and twin pink pixel blushes on visor front
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ep = _visor_pt(sx * 0.34, 0.07, disp=0.0125)
        yaw = sx * 0.34
        # Cute pill-oval glowing cyan LED eye
        eye = C.make_sphere(f"_as_eye_{tag}", ep, (0.021, 0.006, 0.027), 10, 6, led_c, col, rot_xyz=(0, 0, yaw))
        # Subtle white specular dot inside eye glow for extra Astro Bot life
        gp = _visor_pt(sx * 0.34 - 0.045, 0.16, disp=0.0155)
        glint = C.make_sphere(f"_as_gl_{tag}", gp, (0.0068, 0.003, 0.0068), 6, 4, mats["eye_glint"], col, rot_xyz=(0, 0, yaw))
        # Pink pixel blush (rounded horizontal pixel bar!)
        bp = _visor_pt(sx * 0.56, -0.17, disp=0.0125)
        blush = _make_rounded_box(f"_as_blush_{tag}", bp, (0.024, 0.006, 0.011), led_p, col, bevel_frac=0.30, rot_xyz=(0.14, 0.0, sx * 0.54))
        head_parts.extend([eye, glint, blush])

    # Happy curved glowing cyan LED smile
    sm_pts = []
    for i in range(6):
        t = (i / 5.0) * 2.0 - 1.0
        ang = t * 0.21
        nz = -0.24 + 0.095 * (t * t)
        p = _visor_pt(ang, nz, disp=0.0128)
        sm_pts.append((p.x, p.y, p.z, 0.0046))
    head_parts.append(make_smooth_strand_pt("_as_smile", sm_pts, 6, led_c, col))

    for p in head_parts:
        C.bind_rigid(p, arm, "Head")

    # Twin Astro Bot ear-pods + curved antenna stalks bound to Ear.L / Ear.R
    # Kept cleanly wide (x≈±0.155..0.175, z_tip≈1.07) so halo & sprout fit without colliding!
    ear_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        # Cobalt circular ear-pod disc seated tightly against side of helmet
        pod_base = C.make_sphere(f"_as_pod_{side}", (sx * 0.148, 0.0, 0.908), (0.022, 0.043, 0.043), 12, 8, bm_col, col)
        pod_ring = C.make_torus(f"_as_pring_{side}", (sx * 0.157, 0.0, 0.908), 0.029, 0.0052, 12, 5, wm, col, rot_xyz=(0, math.pi / 2, 0))
        pod_led = C.make_sphere(f"_as_pled_{side}", (sx * 0.163, 0.0, 0.908), (0.008, 0.019, 0.019), 8, 6, cm, col)
        # Springy cobalt socket collar at upper ear-pod
        ant_base = C.make_sphere(f"_as_ab_{side}", (sx * 0.144, 0.004, 0.948), (0.015, 0.015, 0.017), 8, 5, bm_col, col)
        # Curved antenna stalk flaring cleanly outward and up to z≈1.055
        stalk = make_smooth_strand_pt(
            f"_as_ant_{side}",
            [
                (sx * 0.144, 0.004, 0.950, 0.0085),
                (sx * 0.162, 0.008, 0.992, 0.0068),
                (sx * 0.172, 0.010, 1.032, 0.0062),
                (sx * 0.169, 0.010, 1.056, 0.0062),
            ],
            segs=6, mat=wm, col=col,
        )
        # Glossy cobalt collar + rounded cyan tip bulb
        tip_col = C.make_sphere(f"_as_tc_{side}", (sx * 0.170, 0.010, 1.054), (0.013, 0.013, 0.010), 8, 5, bm_col, col)
        tip_orb = C.make_sphere(f"_as_to_{side}", (sx * 0.169, 0.010, 1.069), (0.0175, 0.0175, 0.0175), 10, 6, led_c, col)
        for p in (pod_base, pod_ring, pod_led, ant_base, stalk, tip_col, tip_orb):
            C.bind_rigid(p, arm, f"Ear.{side}")
            ear_parts.append(p)

    C.join_objs(head_parts + ear_parts, "region_head", col)
    return arm


# ---------------------------------------------------------------------------
# 2. BASE: AXOLOTL (blossom-pink chibi w/ 6 external gill fronds & finned tail)
# ---------------------------------------------------------------------------
def _make_gill_frond(name, pts, side_sign, mats, col):
    """Plush coral-pink axolotl gill stalk with soft plump leaf-like tip & rounded feathery tufts."""
    parts = [make_smooth_strand_pt(f"{name}_stem", pts, 8, mats["axo_gill"], col)]
    tip = pts[-1]
    parts.append(C.make_sphere(f"{name}_tip", tip[:3], (tip[3] * 1.48, tip[3] * 1.10, tip[3] * 1.52), 8, 6, mats["axo_gill_tip"], col))
    # Plush rounded feathery filament lobes along upper & lower sides of stalk
    for i in (1, 2):
        px, py, pz, pr = pts[i][:4]
        for s_off in (-1.0, 1.0):
            parts.append(C.make_sphere(
                f"{name}_f{i}_{int(s_off)}",
                (px + side_sign * 0.004, py + 0.003, pz + s_off * pr * 1.12),
                (pr * 0.96, pr * 0.72, pr * 1.12),
                7, 5, mats["axo_gill"] if i == 1 else mats["axo_gill_tip"], col,
            ))
    return parts


def build_base_axolotl(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.add_shared_animations(arm)
    C.build_redesigned_body_regions(
        arm, col,
        skin_mat=mats["axo_pink"],
        paw_mat=mats["axo_paw"],
        belly_mat=mats["axo_belly"],
    )

    hx, hy, hz = C.HEAD_CTR
    rx, ry, rz = C.HEAD_RADII
    head_parts = [C.sculpt_chibi_head("_ax_head_main", mats["axo_pink"], col)]

    # Glossy starry pink iris eyes + twin catchlights + star sparkle + rosy cheeks + brows
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * 0.35
        ez = hz + rz * 0.04
        ey = C.face_surface_y(ex, ez) - 0.0022
        yaw = sx * 0.25

        # Deep glossy dark plum-black eye base
        head_parts.append(C.make_sphere(f"_ax_eye_{tag}", (ex, ey, ez), (0.024, 0.0075, 0.028), 12, 8, mats["eye_dark"], col, rot_xyz=(0, 0, yaw)))
        # Bright rosy-pink lower iris crescent
        head_parts.append(C.make_sphere(f"_ax_iris_{tag}", (ex, ey - 0.0034, ez - 0.010), (0.017, 0.005, 0.012), 10, 6, mats["axo_iris"], col, rot_xyz=(0, 0, yaw)))
        # Twin crisp white catchlights
        head_parts.append(C.make_sphere(f"_ax_gl1_{tag}", (ex - 0.007, ey - 0.0058, ez + 0.010), (0.0074, 0.003, 0.0074), 8, 6, mats["eye_glint"], col, rot_xyz=(0, 0, yaw)))
        head_parts.append(C.make_sphere(f"_ax_gl2_{tag}", (ex + 0.007, ey - 0.0054, ez - 0.007), (0.0036, 0.0025, 0.0036), 6, 4, mats["eye_glint"], col, rot_xyz=(0, 0, yaw)))
        # Tiny adorable 4-point star sparkle inside upper-right of eye!
        head_parts.append(make_star_3d(f"_ax_st_{tag}", (ex + 0.006, ey - 0.0062, ez + 0.008), 0.0058, 0.0022, 0.0025, mats["eye_glint"], col, rot_xyz=(0, 0, yaw), points=4))

        # Soft rosy blush ovals
        cx = hx + sx * rx * 0.58
        cz = hz - rz * 0.23
        cy = C.face_surface_y(cx, cz) - 0.0018
        head_parts.append(C.make_sphere(f"_ax_chk_{tag}", (cx, cy, cz), (0.022, 0.0045, 0.012), 10, 6, mats["axo_blush"], col, rot_xyz=(0, 0, sx * 0.54)))

        # Tiny happy rounded brows (gentle soft rose)
        bx0, bx1 = ex - sx * 0.009, ex + sx * 0.011
        bz0, bz1 = ez + 0.044, ez + 0.041
        by0 = C.face_surface_y(bx0, bz0) - 0.0025
        by1 = C.face_surface_y(bx1, bz1) - 0.0025
        head_parts.append(C.make_tube_seg(f"_ax_br_{tag}", (bx0, by0, bz0), (bx1, by1, bz1), 0.0034, 0.0030, 6, mats["axo_gill_tip"], col))

    # Adorable :3 smile
    mz = hz - rz * 0.30
    for side_s in (-1.0, 1.0):
        pts = []
        for i in range(4):
            t = i / 3.0
            mx = hx + side_s * (t * 0.024)
            mz_p = mz - 0.0085 * math.sin(t * math.pi)
            my_p = C.face_surface_y(mx, mz_p) - 0.0045
            pts.append((mx, my_p, mz_p, 0.0035))
        head_parts.append(make_smooth_strand_pt(f"_ax_sm_{side_s:.0f}", pts, 6, mats["mouth_dark"], col))

    for p in head_parts:
        C.bind_rigid(p, arm, "Head")

    # 6 iconic coral-pink external gill fronds (3 per side), fanning gracefully, bound to Ear.L / Ear.R
    gill_parts = []
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        fronds = [
            # Top frond (sweeping high-outward)
            [
                (sx * 0.132, 0.012, 0.946, 0.018),
                (sx * 0.178, 0.022, 0.984, 0.0165),
                (sx * 0.218, 0.030, 1.014, 0.0145),
                (sx * 0.238, 0.034, 1.030, 0.0115),
            ],
            # Middle frond (bold widest outward fan!)
            [
                (sx * 0.146, 0.010, 0.896, 0.019),
                (sx * 0.196, 0.020, 0.902, 0.0175),
                (sx * 0.238, 0.028, 0.904, 0.0155),
                (sx * 0.262, 0.034, 0.902, 0.012),
            ],
            # Lower frond (playful lower curl outward-down)
            [
                (sx * 0.138, 0.012, 0.848, 0.0175),
                (sx * 0.182, 0.022, 0.830, 0.016),
                (sx * 0.218, 0.028, 0.814, 0.0138),
                (sx * 0.238, 0.032, 0.802, 0.011),
            ],
        ]
        for idx, pts in enumerate(fronds):
            f_parts = _make_gill_frond(f"_ax_gill_{side}_{idx}", pts, sx, mats, col)
            for p in f_parts:
                C.bind_rigid(p, arm, f"Ear.{side}")
                gill_parts.append(p)

    C.join_objs(head_parts + gill_parts, "region_head", col)

    # Smooth fin-crested axolotl tail exiting TAIL_OPENING_CTR=(0, 0.102, 0.448) bound to Tail_01..03
    tail_core = make_smooth_strand_pt(
        "_ax_tail_core",
        [
            (0.000, 0.072, 0.446, 0.030, 0.032),
            (0.000, 0.102, 0.448, 0.032, 0.036),
            (0.000, 0.155, 0.456, 0.028, 0.038),
            (0.000, 0.215, 0.476, 0.021, 0.036),
            (0.000, 0.275, 0.506, 0.014, 0.028),
            (0.000, 0.320, 0.532, 0.007, 0.015),
        ],
        segs=12, mat=mats["axo_pink"], col=col,
    )
    # Sculpted coral-pink swimming fin crest wrapping smoothly around the paddle tail!
    fin_crest = make_smooth_strand_pt(
        "_ax_tail_fin",
        [
            (0.000, 0.118, 0.456, 0.007, 0.046),
            (0.000, 0.172, 0.468, 0.007, 0.062),
            (0.000, 0.232, 0.488, 0.0065, 0.066),
            (0.000, 0.292, 0.518, 0.006, 0.056),
            (0.000, 0.336, 0.540, 0.005, 0.036),
            (0.000, 0.356, 0.550, 0.004, 0.016),
        ],
        segs=10, mat=mats["axo_gill"], col=col,
    )
    tail_obj = C.join_objs([tail_core, fin_crest], "region_tail", col)

    def _axo_tail_w(co):
        d = math.hypot(co.y - 0.072, co.z - 0.446)
        if d < 0.085:
            return {"Tail_01": 1.0}
        if d < 0.165:
            t = C.smoothstep(0.085, 0.165, d)
            return {"Tail_01": 1.0 - t, "Tail_02": t}
        if d < 0.245:
            t = C.smoothstep(0.165, 0.245, d)
            return {"Tail_02": 1.0 - t, "Tail_03": t}
        return {"Tail_03": 1.0}

    C.bind_multi(tail_obj, arm, _axo_tail_w)
    return arm


# ---------------------------------------------------------------------------
# 3. SHIRT: ASTRO PACK (M_ShirtWhite tunic + cobalt trim + cyan badge + retro jetpack)
# ---------------------------------------------------------------------------
def build_shirt_astro_pack(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    parts = []

    wm = mats["shirt_white"]   # EXACT name M_ShirtWhite for runtime swatch tinting!
    bm_col = mats["astro_cobalt"]
    cm = mats["astro_cyan"]
    sm = mats["astro_silver"]
    sdk = mats["astro_silver_dk"]
    fg = mats["flame_gold"]
    fc = mats["flame_cyan"]

    def _chest_w(p):
        if p.z >= 0.718:
            return {"Neck": 0.35, "Chest": 0.65}
        c = C.smoothstep(0.555, 0.630, p.z)
        return {"Chest": c, "Spine": 1.0 - c}

    def _sleeve_w(side):
        def _w(p):
            ax = abs(p.x)
            if ax <= 0.128:
                u = C.smoothstep(0.088, 0.128, ax)
                return {f"UpperArm.{side}": 0.25 + 0.75 * u, "Chest": 0.75 * (1.0 - u)}
            return {f"UpperArm.{side}": 1.0}
        return _w

    # Space tunic body (M_ShirtWhite, generous fit over all base torsos)
    body = C.make_lathe(
        "ap_body",
        [
            (0.478, 0.137, 0.113),
            (0.506, 0.139, 0.114),
            (0.556, 0.136, 0.111),
            (0.618, 0.131, 0.106),
            (0.674, 0.120, 0.097),
            (0.708, 0.092, 0.077),
            (0.728, 0.068, 0.059),
        ],
        segs=16, mat=wm, col=col,
    )
    C.bind_multi(body, arm, _chest_w)
    parts.append(body)

    # Cobalt space tunic hem trim + waist accent stripe
    hem = C.make_lathe(
        "ap_hem",
        [(0.476, 0.139, 0.115), (0.504, 0.142, 0.117)],
        segs=16, mat=bm_col, col=col, cap_bot=False, cap_top=False,
    )
    C.bind_rigid(hem, arm, "Spine")
    parts.append(hem)

    # Small cyan buckle pill centered on waist trim
    buckle = _make_rounded_box("ap_buckle", (0.0, -0.117, 0.491), (0.044, 0.012, 0.022), sm, col, bevel_frac=0.30)
    buckle_led = _make_rounded_box("ap_buckle_led", (0.0, -0.122, 0.491), (0.028, 0.006, 0.010), cm, col, bevel_frac=0.35)
    C.bind_rigid(buckle, arm, "Spine")
    C.bind_rigid(buckle_led, arm, "Spine")
    parts.extend([buckle, buckle_led])

    # Crisp cobalt stand collar
    collar = _make_open_collar_arc(
        "ap_collar",
        z_bot=0.714, z_top=0.744,
        rx_in=0.056, ry_in=0.050, rx_out=0.080, ry_out=0.071,
        gap_half_rad=0.34, segs=12, mat=bm_col, col=col,
    )
    C.bind_rigid(collar, arm, "Chest")
    parts.append(collar)

    # Front shoulder harness straps connecting cleanly into jetpack!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        strap = make_smooth_strand_pt(
            f"ap_strap_{side}",
            [
                (sx * 0.064, -0.095, 0.560, 0.014, 0.008),
                (sx * 0.068, -0.098, 0.638, 0.015, 0.008),
                (sx * 0.072, -0.058, 0.706, 0.016, 0.008),
                (sx * 0.072,  0.030, 0.720, 0.016, 0.008),
                (sx * 0.068,  0.100, 0.684, 0.016, 0.008),
            ],
            segs=6, mat=bm_col, col=col,
        )
        C.bind_multi(strap, arm, _chest_w)
        parts.append(strap)

    # Cyan chest badge + cobalt bezel ring + center star accent
    badge_bez = C.make_torus("ap_bbez", (0.0, -0.108, 0.618), 0.033, 0.007, 12, 5, bm_col, col)
    badge_glow = C.make_sphere("ap_bglow", (0.0, -0.107, 0.618), (0.029, 0.010, 0.029), 12, 6, cm, col)
    badge_star = make_star_3d("ap_bstar", (0.0, -0.116, 0.618), 0.016, 0.007, 0.005, wm, col, points=4)
    for p in (badge_bez, badge_glow, badge_star):
        C.bind_rigid(p, arm, "Chest")
        parts.append(p)

    # Smooth tapered short sleeves (M_ShirtWhite) + cobalt cuffs
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sl = make_smooth_strand_pt(
            f"ap_sl_{side}",
            [
                (sx * 0.090, 0.0, 0.684, 0.050, 0.047),
                (sx * 0.122, 0.0, 0.676, 0.049, 0.046),
                (sx * 0.156, 0.0, 0.630, 0.046, 0.044),
                (sx * 0.178, 0.0, 0.598, 0.044, 0.043),
            ],
            segs=10, mat=wm, col=col,
        )
        C.bind_multi(sl, arm, _sleeve_w(side))
        cuff = make_beveled_ring(
            f"ap_cuff_{side}",
            (sx * 0.168, 0.0, 0.612), (sx * 0.180, 0.0, 0.595),
            0.049, 0.0445, 10, bm_col, col,
        )
        C.bind_rigid(cuff, arm, f"UpperArm.{side}")
        parts.extend([sl, cuff])

    # Retro Dual-Thruster Jetpack mounted cleanly on back (Chest bone)
    jp_parts = [
        _make_rounded_box("jp_housing", (0.0, 0.132, 0.628), (0.122, 0.056, 0.132), wm, col, bevel_frac=0.26),
        _make_rounded_box("jp_band", (0.0, 0.154, 0.628), (0.118, 0.022, 0.028), bm_col, col, bevel_frac=0.28),
        _make_rounded_box("jp_light", (0.0, 0.164, 0.668), (0.056, 0.010, 0.014), cm, col, bevel_frac=0.35),
        # Brushed silver center cross bar linking twin thrusters
        _make_rounded_box("jp_bar", (0.0, 0.160, 0.592), (0.152, 0.022, 0.018), sdk, col, bevel_frac=0.28),
    ]
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        tx = sx * 0.068
        ty = 0.168
        # Retro rounded rocket canister body
        pod = C.make_lathe(
            f"jp_pod_{side}",
            [
                (0.556, 0.032, 0.032),
                (0.585, 0.037, 0.037),
                (0.660, 0.036, 0.036),
                (0.692, 0.030, 0.030),
            ],
            segs=12, mat=wm, col=col, center_xy=(tx, ty),
        )
        nose = C.make_sphere(f"jp_nose_{side}", (tx, ty, 0.696), (0.030, 0.030, 0.030), 10, 6, bm_col, col)
        stripe = make_beveled_ring(f"jp_str_{side}", (tx, ty, 0.630), (tx, ty, 0.646), 0.0395, 0.0365, 12, bm_col, col)
        # Flared brushed-silver bell nozzle
        nozzle = C.make_lathe(
            f"jp_noz_{side}",
            [
                (0.520, 0.034, 0.034),
                (0.536, 0.028, 0.028),
                (0.558, 0.023, 0.023),
            ],
            segs=12, mat=sm, col=col, center_xy=(tx, ty),
        )
        noz_lip = C.make_torus(f"jp_lip_{side}", (tx, ty, 0.522), 0.033, 0.0045, 12, 5, sdk, col, rot_xyz=(math.pi / 2, 0, 0))
        # Cute layered cyan-gold plasma flame cones (kept above Z=0.455 to clear seats/tails!)
        flame_outer = C.make_lathe(
            f"jp_flm_out_{side}",
            [
                (0.454, 0.004, 0.004),
                (0.482, 0.019, 0.019),
                (0.512, 0.029, 0.029),
                (0.524, 0.024, 0.024),
            ],
            segs=10, mat=fg, col=col, center_xy=(tx, ty),
        )
        flame_core = C.make_lathe(
            f"jp_flm_in_{side}",
            [
                (0.470, 0.004, 0.004),
                (0.498, 0.014, 0.014),
                (0.522, 0.021, 0.021),
            ],
            segs=8, mat=fc, col=col, center_xy=(tx, ty),
        )
        # Cute little outer stabilizer fin on each canister
        fin = _make_rounded_box(f"jp_fin_{side}", (tx + sx * 0.041, ty + 0.006, 0.586), (0.022, 0.010, 0.048), bm_col, col, bevel_frac=0.30, rot_xyz=(0.0, sx * 0.24, 0.0))
        jp_parts.extend([pod, nose, stripe, nozzle, noz_lip, flame_outer, flame_core, fin])

    for p in jp_parts:
        C.bind_rigid(p, arm, "Chest")
    parts.extend(jp_parts)

    C.join_objs(parts, "clothes_shirt_astro_pack", col)
    return arm


# ---------------------------------------------------------------------------
# 4. HAT: ASTRO HELM (floating cyan-gold space halo + tilted star-ring + twin stars)
# ---------------------------------------------------------------------------
def build_hat_astro_helm(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    cyan = mats["halo_cyan"]
    gold = mats["halo_gold"]

    # Main glowing cyan floating halo ring hovered cleanly above crown (z≈1.115)
    halo_main = C.make_torus(
        "ah_halo_cyan", (0.0, 0.0, 1.116),
        0.114, 0.0115, 28, 8, cyan, col,
        rot_xyz=(math.pi / 2 + 0.14, 0.10, 0.0),
    )
    # Tilted slender golden star-ring creating a dynamic dual-orbit silhouette
    orbit_rot = (math.pi / 2 - 0.24, -0.22, 0.0)
    halo_gold = C.make_torus(
        "ah_orbit_gold", (0.0, 0.0, 1.124),
        0.146, 0.006, 30, 8, gold, col,
        rot_xyz=orbit_rot,
    )

    # Twin chunky orbiting golden stars placed exactly on the tilted golden orbit ring!
    rot_m = Euler(orbit_rot, 'XYZ').to_matrix()
    ctr = Vector((0.0, 0.0, 1.124))
    parts = [halo_main, halo_gold]

    for tag, u_ang, sc in [("L", -0.45, 1.0), ("R", math.pi - 0.45, 0.88)]:
        local_p = Vector((0.146 * math.cos(u_ang), 0.0, 0.146 * math.sin(u_ang)))
        wp = ctr + rot_m @ local_p
        parts.append(make_star_3d(
            f"ah_star_{tag}", wp,
            0.030 * sc, 0.013 * sc, 0.011 * sc, gold, col,
            rot_xyz=(0.12, 0.0, 0.35 if tag == "L" else -0.35),
            points=5,
        ))

    # Tiny glowing cyan bead sparkles along the orbit for toy-grade shimmer
    for tag, u_ang in [("A", math.pi * 0.55), ("B", -math.pi * 0.58)]:
        local_p = Vector((0.146 * math.cos(u_ang), 0.0, 0.146 * math.sin(u_ang)))
        wp = ctr + rot_m @ local_p
        parts.append(C.make_sphere(f"ah_bead_{tag}", wp, (0.011, 0.011, 0.011), 8, 6, cyan, col))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(parts, "hat_astro_helm", col)
    return arm


# ---------------------------------------------------------------------------
# 5. HAT: SPROUT (bright-green curved stem + two plump leaves at crown)
# ---------------------------------------------------------------------------
def _make_plump_leaf(name, root_pt, dir_vec, length, width, thick, arch_z, mat_blade, mat_vein, col):
    """Sculpted plump teardrop cartoon leaf with raised midrib vein."""
    root = Vector(root_pt)
    fwd = Vector(dir_vec).normalized()
    up = Vector((0, 0, 1))
    side = fwd.cross(up)
    if side.length < 1e-4:
        side = Vector((0, 1, 0))
    side.normalize()
    up = side.cross(fwd).normalized()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    C.link(obj, col)
    bm = bmesh.new()

    segs_l = 8
    segs_c = 10
    rings = []
    for il in range(segs_l + 1):
        t = il / float(segs_l)
        # Plump teardrop silhouette width
        w = width * math.sin(t * math.pi) ** 0.72 * (1.0 - 0.18 * t)
        th = thick * (0.35 + 0.65 * math.sin(t * math.pi) ** 0.65)
        lift = arch_z * math.sin(t * math.pi * 0.88)
        spine_p = root + fwd * (length * t) + up * lift
        ring = []
        for ic in range(segs_c):
            a = (ic / float(segs_c)) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            # Subtle cute upward leaf cup
            cup = 0.004 * (ca * ca) * math.sin(t * math.pi)
            pt = spine_p + side * (w * ca) + up * (th * sa + cup)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for il in range(segs_l):
        ra, rb = rings[il], rings[il + 1]
        for ic in range(segs_c):
            icn = (ic + 1) % segs_c
            bm.faces.new((ra[ic], ra[icn], rb[icn], rb[ic]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat_blade)

    # Crisp midrib vein hugging top of leaf
    v_pts = []
    for i in range(5):
        t = 0.08 + 0.76 * (i / 4.0)
        lift = arch_z * math.sin(t * math.pi * 0.88)
        th = thick * (0.35 + 0.65 * math.sin(t * math.pi) ** 0.65)
        p = root + fwd * (length * t) + up * (lift + th * 0.85)
        v_pts.append((p.x, p.y, p.z, 0.0042 * (1.0 - 0.55 * t)))
    vein = make_smooth_strand_pt(f"{name}_vein", v_pts, 6, mat_vein, col)
    return [obj, vein]


def build_hat_sprout(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    gl = mats["sprout_light"]
    gd = mats["sprout_dark"]

    parts = [
        # Tiny base seat right on head crown (z≈1.022..1.045)
        C.make_sphere("sp_base", (0.0, 0.0, 1.032), (0.017, 0.017, 0.012), 10, 6, gd, col),
        # Playful S-curved plump green stem rising cleanly between animal ears
        make_smooth_strand_pt(
            "sp_stem",
            [
                (0.000,  0.000, 1.024, 0.0110),
                (0.005, -0.003, 1.058, 0.0095),
                (0.008, -0.004, 1.092, 0.0088),
                (0.004, -0.002, 1.124, 0.0092),
            ],
            segs=10, mat=gd, col=col,
        ),
        # Tiny rounded sprout bud between the two leaves
        C.make_sphere("sp_bud", (0.004, -0.002, 1.128), (0.011, 0.010, 0.011), 8, 6, gl, col),
    ]

    # Left plump leaf (slightly larger, arching cheerily up-left, angled slightly toward viewer)
    parts.extend(_make_plump_leaf(
        "sp_leaf_L",
        root_pt=(0.006, -0.002, 1.124),
        dir_vec=(0.86, -0.22, 0.46),
        length=0.090, width=0.044, thick=0.017, arch_z=0.018,
        mat_blade=gl, mat_vein=gd, col=col,
    ))
    # Right plump leaf (slightly smaller, tilted forward-right for charming asymmetry)
    parts.extend(_make_plump_leaf(
        "sp_leaf_R",
        root_pt=(0.002, -0.002, 1.120),
        dir_vec=(-0.90, -0.18, 0.38),
        length=0.078, width=0.039, thick=0.016, arch_z=0.015,
        mat_blade=gl, mat_vein=gd, col=col,
    ))

    for p in parts:
        C.bind_rigid(p, arm, "Head")
    C.join_objs(parts, "hat_sprout", col)
    return arm


# ---------------------------------------------------------------------------
# Render & Orchestration
# ---------------------------------------------------------------------------
def render_preview(out_path):
    cam = C.setup_studio()
    C.point_cam(cam, (0.42, -2.35, 0.84), (0.0, 0.0, 0.58))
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
    # Bases (with 5 animations + 512x512 previews)
    base_jobs = [
        ("base_astro", build_base_astro, 340_000),
        ("base_axolotl", build_base_axolotl, 340_000),
    ]
    for name, fn, limit in base_jobs:
        reset_scene()
        col = C.get_col(name)
        mats = build_creative_materials()
        arm = fn(mats, col)
        glb_path = os.path.join(C.BASES_DIR, f"{name}.glb")
        png_path = os.path.join(C.PREVIEWS_DIR, f"{name}.png")
        C.export_glb(col, glb_path, with_animations=True)
        C.set_clip_frame(arm, "idle", 1)
        render_preview(png_path)
        sz = os.path.getsize(glb_path)
        print(f"  -> {name}: {sz:,} bytes / limit {limit:,} ({'OK' if sz <= limit else 'OVER'})")

    # Modular Gear (0 animations)
    gear_jobs = [
        ("ShirtAstroPack", C.CLOTHES_DIR, "shirt_astro_pack.glb", build_shirt_astro_pack, 120_000),
        ("HatAstroHelm",   C.HAT_DIR,     "hat_astro_helm.glb",   build_hat_astro_helm,   120_000),
        ("HatSprout",      C.HAT_DIR,     "hat_sprout.glb",       build_hat_sprout,       120_000),
    ]
    for cname, out_dir, fname, fn, limit in gear_jobs:
        os.makedirs(out_dir, exist_ok=True)
        reset_scene()
        col = C.get_col(cname)
        mats = build_creative_materials()
        fn(mats, col)
        glb_path = os.path.join(out_dir, fname)
        C.export_glb(col, glb_path, with_animations=False)
        sz = os.path.getsize(glb_path)
        print(f"  -> {fname}: {sz:,} bytes / limit {limit:,} ({'OK' if sz <= limit else 'OVER'})")

    print("\n=== CREATIVE BASES & GEAR DROP COMPLETE ===")


if __name__ == "__main__":
    main()
