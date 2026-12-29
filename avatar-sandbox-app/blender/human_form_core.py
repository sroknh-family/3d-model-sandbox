"""
Form 1 — Clean Realistic Human Master Avatar Core (Single Source of Truth).

Maps ~5.8-heads-tall stylized realistic human proportions (~0.945m tall, Blender
Z-up, front -Y, feet strictly flat at Z = 0.000) directly onto the canonical
22-bone SharedRig from `cartoon_rig_core.py` (read-only import -> IBMs match
`base_human.glb` with 0.000 diff).

Key exported API (shared with Subagent 2 & future outfit builders):
  - HUMAN_FORM_SPEC: dict of exact head/nose/ear/torso/pelvis/arm/leg/tail specs
  - make_human_mat(name, hex_color, roughness=0.58, spec=0.28, coat=0.0, metallic=0.0)
  - build_human_materials() -> dict of named PBR materials
  - build_loft_shell(name, rings, segs, mat, col, offset_x=0.0, offset_y=0.0, cap_bot=False, cap_top=False)
  - bind_human_body_weights(obj, arm) -> unified smoothstep skinning
  - head_surface_y(x, z, head_spec=None, soft=False) -> exact front (-Y) head surface Y
  - sculpt_human_head(name, mat, col, head_spec=None, soft=False, seg_u=28, seg_v=20)
  - build_human_face(prefix, mats, col, head_spec=None, soft=False)
  - build_human_body(arm, mats, col, soft=False, athletic_underlayer=True)
  - build_human_hair_classic(mats, col, arm, head_spec=None)
  - build_human_hair_soft(mats, col, arm, head_spec=None)
  - add_human_animations(arm) -> 5 smooth natural human clips
  - setup_human_studio(bg_hex="#1E222B", samples=32) -> camera
  - point_human_cam(cam, loc, tgt, lens=58.0)
  - render_to_path(out_path, width=512, height=512)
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

# Read-only reuse of canonical 22-bone skeleton, binding, export & paths
from cartoon_rig_core import (  # noqa: E402,F401
    SHARED_BONES,
    create_shared_rig,
    bind_rigid,
    bind_multi,
    export_glb,
    srgb_hex,
    TAIL_OPENING_CTR,
    APP_DIR,
    PUBLIC_AVATARS,
    BASES_DIR,
    HAIR_DIR,
    FACE_DIR,
    GLASSES_DIR,
    CLOTHES_DIR,
    SHOES_DIR,
    HAT_DIR,
    PREVIEWS_DIR,
    get_col,
    link,
    smooth_and_mat,
    smoothstep,
    join_objs,
    set_clip_frame,
    _apply_pose,
    _author_clip,
)

# ---------------------------------------------------------------------------
# Single-Source-of-Truth Parametric Human Spec (Blender Z-up, front -Y)
# ---------------------------------------------------------------------------
HUMAN_FORM_SPEC = {
    "total_height": 0.913,
    "heads_tall": 5.8,
    "waist_split_z": 0.505,
    "knee_split_z": 0.235,
    "ankle_split_z": 0.055,
    "tail_opening": TAIL_OPENING_CTR,
    "head": {
        "center": (0.0, 0.002, 0.834),
        "rx": 0.059,          # natural human head width = 0.118
        "ry": 0.068,          # natural human head depth = 0.136
        "rz": 0.079,          # total height = 0.158 (z = 0.755..0.913)
        "z_min": 0.755,
        "z_max": 0.913,
        "eye_x": 0.0218,
        "eye_z": 0.835,
        "brow_z": 0.851,
        "mouth_z": 0.793,
        "nose_bridge": (0.0, -0.061, 0.839),
        "nose_tip": (0.0, -0.074, 0.816),
        "nose_base": (0.0, -0.061, 0.808),
        "ear_x": 0.058,
        "ear_y": 0.008,
        "ear_z": 0.829,
        "ear_h": 0.036,
    },
    "neck": {
        # Short anatomical neck (only ~0.035m exposed between clavicles and chin)
        # flaring smoothly into sloping trapezius muscles
        # (z, rx, ry, cy)
        "rings": [
            (0.710, 0.046, 0.042, -0.001),
            (0.724, 0.037, 0.035, -0.001),
            (0.740, 0.032, 0.031,  0.000),
            (0.756, 0.031, 0.030,  0.001),
            (0.772, 0.033, 0.032,  0.002),
        ],
    },
    # Continuous pelvis + torso loft split EXACTLY at waist_split_z = 0.505
    # Tuple format: (z, rx, ry, cy, chest_fwd, glute_back, waist_pinch)
    "torso_pelvis_rings": [
        (0.422, 0.074, 0.056,  0.005, 0.0,   0.004, 0.0),  # sleek tapered pelvis bottom
        (0.442, 0.090, 0.066,  0.008, 0.0,   0.008, 0.0),
        (0.464, 0.094, 0.068,  0.009, 0.0,   0.010, 0.0),  # clean glute curve
        (0.484, 0.088, 0.062,  0.005, 0.0,   0.005, 0.0),
        (0.505, 0.078, 0.054,  0.000, 0.0,   0.0,   0.0),  # EXACT WAIST SPLIT (0.078 Classic / 0.072 Soft)
        (0.532, 0.082, 0.056, -0.002, 0.001, 0.0,   0.0),
        (0.568, 0.092, 0.062, -0.004, 0.003, 0.0,   0.0),
        (0.600, 0.099, 0.066, -0.005, 0.005, 0.0,   0.0),
        (0.620, 0.102, 0.067, -0.005, 0.006, 0.0,   0.0),  # pectoral / ribcage
        (0.658, 0.106, 0.064, -0.003, 0.005, 0.0,   0.0),  # upper chest
        (0.684, 0.100, 0.056, -0.001, 0.002, 0.0,   0.0),  # rounded deltoid
        (0.706, 0.068, 0.046, -0.001, 0.0,   0.0,   0.0),  # smooth diagonal trapezius slope
        (0.726, 0.040, 0.036, -0.001, 0.0,   0.0,   0.0),  # seamless into neck!
    ],
    # Relaxed human arms hanging close to body (SHARED_BONES unchanged -> 0.000 IBM diff!)
    "arm": {
        "shoulder": (0.102,  0.004, 0.672),
        "elbow":    (0.128,  0.008, 0.556),
        "wrist":    (0.136, -0.006, 0.446),
        "hand_tip": (0.138, -0.012, 0.390),
        "upper_radii": [
            # (t along UpperArm, rx_lat, ry_ap)
            (0.00, 0.028, 0.030),  # rounded deltoid blending into sloping trap
            (0.22, 0.027, 0.029),
            (0.50, 0.025, 0.026),  # athletic bicep/tricep
            (0.76, 0.023, 0.024),
            (1.00, 0.022, 0.022),  # EXACT ELBOW RING
        ],
        "forearm_radii": [
            (0.00, 0.022, 0.022),  # EXACT ELBOW RING (identical!)
            (0.24, 0.023, 0.023),  # forearm belly
            (0.56, 0.020, 0.019),
            (0.84, 0.017, 0.015),
            (1.00, 0.015, 0.013),  # EXACT WRIST RING
        ],
    },
    # Sleek anatomical leg chain (hip_x = 0.058, feet strictly flush flat at Z = 0.000)
    "leg": {
        "hip_x": 0.058,
        "thigh_rings": [
            # (z, rx, ry, cx_offset, cy_offset)
            (0.456, 0.039, 0.048, -0.009,  0.007),  # tucked smoothly inside pelvis hip & glute
            (0.428, 0.044, 0.051, -0.006,  0.006),
            (0.386, 0.045, 0.050, -0.003,  0.003),  # natural quad/hamstring curve
            (0.336, 0.041, 0.045, -0.001,  0.000),
            (0.284, 0.036, 0.039,  0.000, -0.001),
            (0.258, 0.033, 0.035,  0.000, -0.002),  # smooth pre-knee bend transition
            (0.235, 0.031, 0.034,  0.000, -0.003),  # EXACT KNEE RING (sculpted patella)
        ],
        "shin_rings": [
            (0.235, 0.031, 0.034,  0.000, -0.003),  # EXACT KNEE RING (identical!)
            (0.212, 0.030, 0.033,  0.000, -0.001),  # smooth post-knee bend transition
            (0.172, 0.034, 0.037,  0.001,  0.006),  # athletic gastrocnemius calf belly
            (0.130, 0.029, 0.032,  0.001,  0.004),
            (0.088, 0.024, 0.026,  0.000,  0.001),
            (0.055, 0.021, 0.023,  0.000,  0.000),  # EXACT ANKLE RING (slender ankle)
        ],
        "foot": {
            "sole_z": 0.000,
            "heel_y": 0.028,
            "toe_y": -0.106,
            "width": 0.052,
            "arch_z": 0.042,
        },
    },
    "sit_dz": -0.175,
}


# ---------------------------------------------------------------------------
# Realistic PBR Materials
# ---------------------------------------------------------------------------
def make_human_mat(name, hex_color, roughness=0.58, spec=0.28, coat=0.0, metallic=0.0):
    """Create a realistic Principled BSDF material (safe for glTF export & live tinting)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_hex(hex_color), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.22 if coat > 0.2 else 0.32
    return m


def build_human_materials():
    """Canonical realistic human PBR palette including live-tint targets."""
    return {
        # Live-tintable base targets
        "skin": make_human_mat("M_HumanSkin", "#E8B48A", roughness=0.56, spec=0.28, coat=0.0),
        "hair": make_human_mat("M_HumanHair", "#2B211E", roughness=0.62, spec=0.20, coat=0.0),
        "eye": make_human_mat("M_HumanEye", "#3A2418", roughness=0.10, spec=0.76, coat=0.38),
        # Supporting facial materials (compact draw-call count; brows share M_HumanHair for live sync!)
        "sclera": make_human_mat("M_HumanSclera", "#F4F0EB", roughness=0.14, spec=0.65, coat=0.28),
        "pupil": make_human_mat("M_HumanPupil", "#120D0C", roughness=0.10, spec=0.76, coat=0.32),
        "glint": make_human_mat("M_HumanGlint", "#FFFFFF", roughness=0.06, spec=0.82, coat=0.22),
        "lip": make_human_mat("M_HumanLip", "#CB8377", roughness=0.46, spec=0.26, coat=0.04),
        "mouth_line": make_human_mat("M_HumanMouthLine", "#8E5148", roughness=0.62, spec=0.10, coat=0.0),
        # Modest dark athletic base under-layer on bare base mannequin
        "under": make_human_mat("M_HumanUnder", "#2A313D", roughness=0.74, spec=0.18, coat=0.0),
        # Live-tintable cloth targets (for outfits/Subagent 2)
        "shirt_white": make_human_mat("M_ShirtWhite", "#F4F6F9", roughness=0.74, spec=0.18, coat=0.0),
        "pants_navy": make_human_mat("M_PantsNavy", "#273A5D", roughness=0.74, spec=0.18, coat=0.0),
        "pants_waist": make_human_mat("M_PantsWaist", "#1B2944", roughness=0.74, spec=0.18, coat=0.0),
    }


# ---------------------------------------------------------------------------
# Generic Loft Shell Builder & Seamless Boundary Normal Welding
# ---------------------------------------------------------------------------
def build_loft_shell(name, rings, segs, mat, col, offset_x=0.0, offset_y=0.0,
                     cap_bot=False, cap_top=False):
    """Build a smooth closed-ring lofted shell.

    Each ring in `rings` may be:
      - (z, rx, ry)
      - (z, rx, ry, cy)
      - (z, rx, ry, cx, cy)
      - or a list of explicit (x, y, z) vertex tuples of length `segs`.
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bm_rings = []

    for r in rings:
        if isinstance(r, list) and len(r) == segs:
            bm_rings.append([bm.verts.new((p[0] + offset_x, p[1] + offset_y, p[2])) for p in r])
        else:
            if len(r) == 3:
                z, rx, ry = r
                cx, cy = 0.0, 0.0
            elif len(r) == 4:
                z, rx, ry, cy = r
                cx = 0.0
            else:
                z, rx, ry, cx, cy = r[:5]
            ring_v = []
            for s in range(segs):
                a = (s / segs) * 2.0 * math.pi
                px = offset_x + cx + rx * math.cos(a)
                py = offset_y + cy + ry * math.sin(a)
                ring_v.append(bm.verts.new((px, py, z)))
            bm_rings.append(ring_v)

    for i in range(len(bm_rings) - 1):
        ra, rb = bm_rings[i], bm_rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))

    if cap_bot and len(bm_rings) > 0:
        bm.faces.new(list(reversed(bm_rings[0])))
    if cap_top and len(bm_rings) > 0:
        bm.faces.new(bm_rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _weld_seam_normals(obj_a, obj_b, tol=1e-4):
    """Average vertex normals across coincident boundary vertices of two split meshes.

    Eliminates horizontal shading crease lines at waist, knee, elbow, and wrist seams
    while keeping meshes cleanly split for modular garment hiding!
    """
    ma, mb = obj_a.data, obj_b.data
    # Force Blender 5.x to ensure fresh vertex normals
    ma.update()
    mb.update()
    na = [v.normal.copy() for v in ma.vertices]
    nb = [v.normal.copy() for v in mb.vertices]

    # Spatial bucket for fast matching
    scale = 1.0 / tol
    buckets = {}
    for idx, v in enumerate(mb.vertices):
        key = (round(v.co.x * scale), round(v.co.y * scale), round(v.co.z * scale))
        buckets.setdefault(key, []).append(idx)

    matched = 0
    for ia, va in enumerate(ma.vertices):
        kx, ky, kz = round(va.co.x * scale), round(va.co.y * scale), round(va.co.z * scale)
        best_ib = None
        best_d2 = tol * tol
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for ib in buckets.get((kx + dx, ky + dy, kz + dz), ()):
                        d2 = (va.co - mb.vertices[ib].co).length_squared
                        if d2 <= best_d2:
                            best_d2 = d2
                            best_ib = ib
        if best_ib is not None:
            avg = (na[ia] + nb[best_ib])
            if avg.length > 1e-6:
                avg.normalize()
                na[ia] = avg
                nb[best_ib] = avg
                matched += 1

    if matched > 0:
        ma.normals_split_custom_set_from_vertices(na)
        mb.normals_split_custom_set_from_vertices(nb)
    return matched


# ---------------------------------------------------------------------------
# Sculpted Head Surface Evaluator
# ---------------------------------------------------------------------------
def _head_sculpt_point(nx, ny, nz, head_spec=None, soft=False):
    """Exact parametric human cranium/face sculpt from unit sphere coords (nx, ny, nz).

    Front is -Y (`ny < 0`), crown is +Z (`nz > 0`), chin is -Z (`nz < 0`).
    Used identically for head mesh generation AND `head_surface_y()`.
    """
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    cx, cy, cz = hs["center"]
    rx, ry, rz = hs["rx"], hs["ry"], hs["rz"]

    front = max(0.0, -ny)
    back = max(0.0, ny)
    side = abs(nx)

    occiput = 0.13 * back * math.exp(-((nz - 0.16) / 0.56) ** 2)
    parietal = 0.065 * math.exp(-((nz - 0.28) / 0.46) ** 2)
    temple = -0.055 * side * math.exp(-((nz - 0.18) / 0.24) ** 2) * (0.4 + 0.6 * front)

    # Crisp jawline & chin (Classic: subtle structured jaw; Soft: graceful oval taper)
    jaw_t = max(0.0, -nz - 0.04) / 0.96
    jaw_power = 1.62 if soft else 1.48
    jaw_narrow = -(0.30 if soft else 0.24) * (jaw_t ** jaw_power)
    jaw_corner = (0.012 if soft else 0.036) * (side ** 1.35) * math.exp(-((nz + 0.45) / 0.19) ** 2)

    # Defined cheekbones (zygomatic arch)
    cheek_z = math.exp(-((nz + 0.13) / 0.20) ** 2)
    cheek_x = math.exp(-((side - 0.56) / 0.26) ** 2)
    cheek_proj_x = (0.048 if soft else 0.042) * cheek_z * cheek_x * (0.45 + 0.55 * front)
    cheek_proj_y = (0.064 if soft else 0.052) * cheek_z * math.exp(-((side - 0.46) / 0.26) ** 2) * front

    # Refined brow ridge
    brow = (0.014 if soft else 0.030) * math.exp(-((nz - 0.21) / 0.11) ** 2) * math.exp(-(side / 0.60) ** 2) * front

    # Deeper sculpted orbital eye sockets so almond eyeballs sit recessed inside the skull!
    socket_dx = (side - 0.38) / 0.21
    socket_dz = (nz - 0.01) / 0.13
    socket = -0.095 * math.exp(-(socket_dx * socket_dx + socket_dz * socket_dz)) * front

    # Subtle nasal root (glabella/nasion) indent between eyes for natural nose integration
    nasion = -0.024 * math.exp(-((side / 0.16) ** 2 + ((nz - 0.10) / 0.08) ** 2)) * front

    # Sculpted muzzle/philtrum plane & rounded chin
    chin_y = (0.056 if soft else 0.066) * math.exp(-((nz + 0.78) / 0.22) ** 2) * math.exp(-(side / 0.32) ** 2) * front
    submental = -0.10 * max(0.0, -nz - 0.55) * (0.5 + 0.5 * back)
    muzzle = 0.036 * math.exp(-((nz + 0.48) / 0.22) ** 2) * math.exp(-(side / 0.36) ** 2) * front
    philtrum = -0.010 * math.exp(-((side / 0.08) ** 2 + ((nz + 0.34) / 0.09) ** 2)) * front

    sx = 1.0 + parietal + temple + jaw_narrow + jaw_corner + cheek_proj_x
    sy = 1.0 + occiput + brow + socket + nasion + cheek_proj_y + chin_y + submental + muzzle + philtrum

    px = cx + nx * rx * sx
    py = cy + ny * ry * sy
    pz = cz + nz * rz
    if pz < hs["z_min"]:
        pz = hs["z_min"]
    return Vector((px, py, pz))


def head_surface_y(x, z, head_spec=None, soft=False):
    """Exact front (-Y) surface Y coordinate on the sculpted human head at (x, z)."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    cx, cy, cz = hs["center"]
    rx, ry, rz = hs["rx"], hs["ry"], hs["rz"]

    nz = max(-0.96, min(0.96, (z - cz) / rz))
    nx_guess = max(-0.92, min(0.92, (x - cx) / max(rx, 1e-4)))
    for _ in range(3):
        ny_g = -math.sqrt(max(0.01, 1.0 - nx_guess * nx_guess - nz * nz))
        p_g = _head_sculpt_point(nx_guess, ny_g, nz, hs, soft=soft)
        eff_rx = max((p_g.x - cx) / nx_guess if abs(nx_guess) > 1e-3 else rx, 1e-4)
        nx_guess = max(-0.95, min(0.95, (x - cx) / eff_rx))
    ny_front = -math.sqrt(max(0.005, 1.0 - nx_guess * nx_guess - nz * nz))
    return _head_sculpt_point(nx_guess, ny_front, nz, hs, soft=soft).y


# ---------------------------------------------------------------------------
# Unified Smoothstep Skinning (Guarantees Zero Cracks Across Split Rings!)
# ---------------------------------------------------------------------------
def _human_weight_fn(co, role=None):
    """Unified anatomical weight function driven strictly by rest coordinates + optional role.

    Role isolation prevents outer chest/pelvis vertices from ever catching UpperArm or Thigh
    weights (zero stretched spikes during wave/walk/sit!). Shared boundary rings still receive
    identical weights because matching pairs share the same transition formula.
    """
    x, y, z = co.x, co.y, co.z
    ax = abs(x)
    side = "L" if x >= 0 else "R"

    if role == "neck":
        if z >= 0.752:
            t = smoothstep(0.746, 0.766, z)
            return {"Head": t, "Neck": 1.0 - t}
        t = smoothstep(0.708, 0.728, z)
        return {"Neck": t, "Chest": 1.0 - t}

    if role in ("torso", "pelvis"):
        # Strictly Hips / Spine / Chest / Neck — NEVER UpperArm or Thigh spikes!
        if z < 0.535:
            w_spine = smoothstep(0.470, 0.535, z)
            return {"Spine": w_spine, "Hips": 1.0 - w_spine}
        if z < 0.640:
            w_chest = smoothstep(0.565, 0.638, z)
            return {"Chest": w_chest, "Spine": 1.0 - w_chest}
        if z >= 0.700 and ax < 0.056:
            w_neck = smoothstep(0.700, 0.724, z)
            return {"Neck": w_neck, "Chest": 1.0 - w_neck}
        return {"Chest": 1.0}

    if role in ("upper_arms", "forearms", "hands"):
        sh = Vector((0.102,  0.004, 0.672))
        el = Vector((0.128,  0.008, 0.556))
        wr = Vector((0.136, -0.006, 0.446))
        p_abs = Vector((ax, y, z))
        u_vec = el - sh
        t_u = (p_abs - sh).dot(u_vec) / max(u_vec.length_squared, 1e-6)
        l_vec = wr - el
        t_l = (p_abs - el).dot(l_vec) / max(l_vec.length_squared, 1e-6)

        if role == "upper_arms":
            if z > 0.624 and ax < 0.124 and t_u < 0.36:
                w_arm = smoothstep(0.084, 0.120, ax)
                return {f"UpperArm.{side}": w_arm, "Chest": 1.0 - w_arm}
            if t_u > 0.70:
                d_el = (p_abs - el).dot((u_vec.normalized() + l_vec.normalized()).normalized())
                w_low = smoothstep(-0.024, 0.024, d_el)
                return {f"LowerArm.{side}": w_low, f"UpperArm.{side}": 1.0 - w_low}
            return {f"UpperArm.{side}": 1.0}

        if role == "forearms":
            if t_l < 0.32:
                d_el = (p_abs - el).dot((u_vec.normalized() + l_vec.normalized()).normalized())
                w_low = smoothstep(-0.024, 0.024, d_el)
                return {f"LowerArm.{side}": w_low, f"UpperArm.{side}": 1.0 - w_low}
            if t_l > 0.72:
                d_wr = (p_abs - wr).dot(l_vec.normalized())
                w_hand = smoothstep(-0.015, 0.015, d_wr)
                return {f"Hand.{side}": w_hand, f"LowerArm.{side}": 1.0 - w_hand}
            return {f"LowerArm.{side}": 1.0}

        # hands
        if t_l < 1.15:
            d_wr = (p_abs - wr).dot(l_vec.normalized())
            w_hand = smoothstep(-0.015, 0.015, d_wr)
            return {f"Hand.{side}": w_hand, f"LowerArm.{side}": 1.0 - w_hand}
        return {f"Hand.{side}": 1.0}

    if role in ("thighs", "shins", "feet"):
        if role == "thighs":
            if z >= 0.402:
                w_thigh = 1.0 - smoothstep(0.412, 0.458, z)
                return {f"Thigh.{side}": max(0.35, w_thigh), "Hips": min(0.65, 1.0 - w_thigh)}
            if z <= 0.275:
                w_thigh = smoothstep(0.195, 0.275, z)
                return {f"Thigh.{side}": w_thigh, f"Shin.{side}": 1.0 - w_thigh}
            return {f"Thigh.{side}": 1.0}
        if role == "shins":
            if z >= 0.195:
                w_thigh = smoothstep(0.195, 0.275, z)
                return {f"Thigh.{side}": w_thigh, f"Shin.{side}": 1.0 - w_thigh}
            if z <= 0.072:
                w_shin = smoothstep(0.038, 0.072, z)
                return {f"Shin.{side}": w_shin, f"Foot.{side}": 1.0 - w_shin}
            return {f"Shin.{side}": 1.0}
        # feet
        if z >= 0.038:
            w_shin = smoothstep(0.038, 0.072, z)
            return {f"Shin.{side}": w_shin, f"Foot.{side}": 1.0 - w_shin}
        return {f"Foot.{side}": 1.0}

    # Generic fallback (for clothing/modular shells calling bind_human_body_weights directly)
    if z >= 0.752:
        t = smoothstep(0.746, 0.766, z)
        return {"Head": t, "Neck": 1.0 - t}
    if z >= 0.710 and ax < 0.052:
        t = smoothstep(0.708, 0.728, z)
        return {"Neck": t, "Chest": 1.0 - t}
    if ax > 0.106 and 0.380 < z < 0.706:
        sh = Vector((0.102,  0.004, 0.672))
        el = Vector((0.128,  0.008, 0.556))
        wr = Vector((0.136, -0.006, 0.446))
        p_abs = Vector((ax, y, z))
        u_vec = el - sh
        t_u = (p_abs - sh).dot(u_vec) / max(u_vec.length_squared, 1e-6)
        l_vec = wr - el
        t_l = (p_abs - el).dot(l_vec) / max(l_vec.length_squared, 1e-6)
        if t_l > 0.72:
            w_hand = smoothstep(-0.015, 0.015, (p_abs - wr).dot(l_vec.normalized()))
            return {f"Hand.{side}": w_hand, f"LowerArm.{side}": 1.0 - w_hand}
        if t_u > 0.70 and t_l < 0.32:
            d_el = (p_abs - el).dot((u_vec.normalized() + l_vec.normalized()).normalized())
            w_low = smoothstep(-0.024, 0.024, d_el)
            return {f"LowerArm.{side}": w_low, f"UpperArm.{side}": 1.0 - w_low}
        if z < 0.568:
            return {f"LowerArm.{side}": 1.0}
        return {f"UpperArm.{side}": 1.0}
    if z < 0.435:
        if 0.195 <= z <= 0.275:
            w_thigh = smoothstep(0.195, 0.275, z)
            return {f"Thigh.{side}": w_thigh, f"Shin.{side}": 1.0 - w_thigh}
        if 0.038 <= z <= 0.072:
            w_shin = smoothstep(0.038, 0.072, z)
            return {f"Shin.{side}": w_shin, f"Foot.{side}": 1.0 - w_shin}
        if z > 0.275:
            return {f"Thigh.{side}": 1.0}
        if z > 0.072:
            return {f"Shin.{side}": 1.0}
        return {f"Foot.{side}": 1.0}
    if z < 0.535:
        w_spine = smoothstep(0.470, 0.535, z)
        return {"Spine": w_spine, "Hips": 1.0 - w_spine}
    if z < 0.640:
        w_chest = smoothstep(0.565, 0.638, z)
        return {"Chest": w_chest, "Spine": 1.0 - w_chest}
    return {"Chest": 1.0}


def bind_human_body_weights(obj, arm, role=None):
    """Apply unified smoothstep anatomical skinning matching the base body identically."""
    inferred = role
    if inferred is None:
        nm = obj.name.lower()
        for key in ("upper_arms", "forearms", "hands", "thighs", "shins", "feet", "torso", "pelvis", "neck"):
            if key in nm:
                inferred = key
                break
    bind_multi(obj, arm, lambda co: _human_weight_fn(co, role=inferred))


# ---------------------------------------------------------------------------
# Sculpted Realistic Human Head, Ears, Nose, Eyes, Eyebrows & Lips
# ---------------------------------------------------------------------------
def _make_uv_ellipsoid(name, center, radii, seg_u, seg_v, mat, col, rot_xyz=(0.0, 0.0, 0.0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rx, ry, rz = radii
    for v in bm.verts:
        v.co = rot_m @ Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz)) + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_curved_ribbon(name, spine_pts, half_widths, thickness, mat, col, segs=6):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    n = len(spine_pts)
    rings = []
    for i in range(n):
        p = Vector(spine_pts[i])
        hw = half_widths[i]
        if i == 0:
            tang = (Vector(spine_pts[1]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(spine_pts[-2])).normalized()
        else:
            tang = (Vector(spine_pts[i + 1]) - Vector(spine_pts[i - 1])).normalized()
        fwd = Vector((0.0, -1.0, 0.0))
        up = fwd.cross(tang).normalized()
        if up.length < 1e-5:
            up = Vector((0.0, 0.0, 1.0))
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            ring.append(bm.verts.new(p + up * (hw * math.cos(a)) + fwd * (thickness * math.sin(a))))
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
    smooth_and_mat(obj, mat)
    return obj


def _build_human_nose(name, mat, col, head_spec=None, soft=False):
    """Smooth integrated human nose: soft curved bridge, rounded tip, gentle nostrils embedded into face."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    w_scale = 0.88 if soft else 1.00
    proj = 0.0076 if soft else 0.0092

    slices = [
        # (z, half_width, tip_extra_proj, back_embed)
        (0.842, 0.0072 * w_scale, 0.0004, 0.008),  # smoothly buried inside glabella
        (0.833, 0.0064 * w_scale, 0.0030, 0.008),  # slender nasal bridge
        (0.824, 0.0072 * w_scale, 0.0062, 0.008),
        (0.817, 0.0090 * w_scale, proj,   0.009),  # soft rounded nasal tip
        (0.812, 0.0108 * w_scale, proj * 0.72, 0.010),  # gentle blended alae wings
        (0.808, 0.0072 * w_scale, 0.0014, 0.009),  # columella base tucked into philtrum
    ]
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    segs = 10
    rings = []
    for z, hw, extra, embed in slices:
        base_y = head_surface_y(0.0, z, hs, soft=soft) + 0.0022
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            px = hw * math.cos(a)
            sa = math.sin(a)
            if sa >= 0.0:
                py = base_y - (extra * (sa ** 0.78) + 0.0004)
            else:
                py = base_y + embed * (-sa)
            ring.append(bm.verts.new((px, py, z)))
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
    smooth_and_mat(obj, mat)
    return obj


def _build_human_ear(name, side_sign, mat, col, head_spec=None):
    """Sculpted anatomical ear tucked cleanly at eye-to-nose-bottom height (z ~ 0.810..0.848)."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    ex = side_sign * hs["ear_x"]
    ey = hs["ear_y"]
    ez = hs["ear_z"]

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=1.0)
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        w_prof = 1.0 + 0.16 * nz - 0.22 * max(0.0, -nz)
        lx = nx * 0.0065
        ly = ny * 0.0110 * w_prof
        lz = nz * 0.0185
        # Soft concha hollow facing forward-outward
        if ny < -0.05 and abs(nz) < 0.52 and nx * side_sign > 0.0:
            lx -= side_sign * 0.0032 * (1.0 - (nz / 0.52) ** 2)
        # Subtle rolled outer helix rim
        if ny > 0.20:
            lx += side_sign * 0.0022 * ny
        v.co = Vector((lx, ly, lz))

    rot_m = Euler((math.radians(-7.0), side_sign * math.radians(7.0), side_sign * math.radians(-19.0)), 'XYZ').to_matrix().to_4x4()
    ctr = Vector((ex, ey, ez))
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_sculpted_eyelid(name, pts, hw_list, thick, mat, col, segs=5):
    """Build a sculpted skin-toned eyelid fold wrapping tightly over the recessed eyeball."""
    return _make_curved_ribbon(name, pts, hw_list, thick, mat, col, segs=segs)


def sculpt_human_head(name, mat, col, head_spec=None, soft=False, seg_u=36, seg_v=26):
    """Build the sculpted realistic human cranium/jaw/socket mesh."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=1.0)
    for v in bm.verts:
        v.co = _head_sculpt_point(v.co.x, v.co.y, v.co.z, hs, soft=soft)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def build_human_face(prefix, mats, col, head_spec=None, soft=False):
    """Build studio-sculpted recessed almond eyes with eyelid folds, smooth nose, ears, brows & natural lips."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    parts = []

    parts.append(_build_human_nose(f"{prefix}_nose", mats["skin"], col, hs, soft=soft))
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(_build_human_ear(f"{prefix}_ear_{tag}", sx, mats["skin"], col, hs))

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * hs["eye_x"]
        ez = hs["eye_z"]
        ey = head_surface_y(ex, ez, hs, soft=soft)
        yaw = sx * 0.25

        # Curved eyeball tucked cleanly inside orbital recess (alive & expressive!)
        eye_h = 0.0076 if soft else 0.0069
        eye_w = 0.0134
        ball_cy = ey + 0.0044
        parts.append(_make_uv_ellipsoid(
            f"{prefix}_sclera_{tag}",
            (ex, ball_cy, ez),
            (eye_w, 0.0088, eye_h * 1.12),
            10, 6, mats["sclera"], col,
            rot_xyz=(0.0, 0.0, yaw),
        ))

        # Expressive tintable iris curving flush across front of eyeball
        iris_r = 0.0068 if soft else 0.0064
        parts.append(_make_uv_ellipsoid(
            f"{prefix}_iris_{tag}",
            (ex, ball_cy - 0.0073, ez - 0.0001),
            (iris_r, 0.0024, iris_r * 0.96),
            8, 5, mats["eye"], col,
            rot_xyz=(0.0, 0.0, yaw),
        ))

        # Crisp dark pupil
        parts.append(_make_uv_ellipsoid(
            f"{prefix}_pupil_{tag}",
            (ex, ball_cy - 0.0090, ez - 0.0001),
            (0.0031, 0.0014, 0.0030),
            6, 4, mats["pupil"], col,
            rot_xyz=(0.0, 0.0, yaw),
        ))

        # Single clean studio catchlight (no cartoon double sparkle!)
        parts.append(_make_uv_ellipsoid(
            f"{prefix}_gl1_{tag}",
            (ex - 0.0020, ball_cy - 0.0098, ez + 0.0020),
            (0.0016, 0.0007, 0.0016),
            6, 4, mats["glint"], col,
            rot_xyz=(0.0, 0.0, yaw),
        ))

        # Delicate skin-toned UPPER eyelid fold wrapping snugly into orbital socket (NO puffy ring!)
        ulid_pts, ulid_hw = [], []
        for i in range(6):
            u = (i / 5.0 - 0.5) * 2.0
            lx = ex + sx * u * (eye_w + 0.0012)
            arc = math.cos(u * math.pi * 0.5)
            lz = ez + eye_h * (0.34 + 0.72 * arc) + (0.0006 if u > 0.25 else 0.0)
            ly = head_surface_y(lx, lz, hs, soft=soft) - 0.0004 - 0.0020 * arc
            ulid_pts.append((lx, ly, lz))
            ulid_hw.append((0.0021 if soft else 0.0019) * (0.45 + 0.55 * arc))
        parts.append(_make_sculpted_eyelid(f"{prefix}_ulid_{tag}", ulid_pts, ulid_hw, 0.0020, mats["skin"], col, segs=4))

        # Delicate skin-toned LOWER eyelid fold gently framing underside of eye
        llid_pts, llid_hw = [], []
        for i in range(6):
            u = (i / 5.0 - 0.5) * 2.0
            lx = ex + sx * u * (eye_w + 0.0006)
            arc = math.cos(u * math.pi * 0.5)
            lz = ez - eye_h * (0.20 + 0.64 * arc)
            ly = head_surface_y(lx, lz, hs, soft=soft) + 0.0001 - 0.0014 * arc
            llid_pts.append((lx, ly, lz))
            llid_hw.append(0.0013 * (0.40 + 0.60 * arc))
        parts.append(_make_sculpted_eyelid(f"{prefix}_llid_{tag}", llid_pts, llid_hw, 0.0014, mats["skin"], col, segs=4))

        # Crisp dark upper lash rim clearly framing top edge of eye (visible & lively!)
        lash_pts, lash_hw = [], []
        for i in range(6):
            u = (i / 5.0 - 0.5) * 2.0
            lx = ex + sx * u * (eye_w + (0.0016 if soft else 0.0006))
            arc = math.cos(u * math.pi * 0.5)
            lz = ez + eye_h * (0.14 + 0.72 * arc) + (0.0011 if (soft and u > 0.40) else 0.0)
            ly = head_surface_y(lx, lz, hs, soft=soft) - 0.0026 - 0.0032 * arc
            lash_pts.append((lx, ly, lz))
            lash_hw.append((0.0017 if soft else 0.0013) * (0.45 + 0.65 * arc))
        parts.append(_make_curved_ribbon(f"{prefix}_lash_{tag}", lash_pts, lash_hw, 0.0013, mats["pupil"], col, segs=4))

        # Softly arched tapered eyebrow nestled tightly on the brow ridge (shares M_HumanHair!)
        brow_pts, brow_hw = [], []
        for i in range(6):
            t = i / 5.0
            bx = sx * (0.0086 + t * 0.0272)
            arch = math.sin(t * math.pi * 0.88)
            bz = hs["brow_z"] - 0.0018 + (0.0036 if soft else 0.0018) * arch - 0.0012 * (t ** 2)
            by = head_surface_y(bx, bz, hs, soft=soft) - 0.0001
            brow_pts.append((bx, by, bz))
            base_w = 0.0017 if soft else 0.0022
            brow_hw.append(base_w * (1.0 - 0.62 * (t ** 1.4)))
        parts.append(_make_curved_ribbon(f"{prefix}_brow_{tag}", brow_pts, brow_hw, 0.0010, mats["hair"], col, segs=4))

    # Natural sculpted lips emerging cleanly from skin (subtle Cupid's bow + soft closed smile line)
    mz = hs["mouth_z"]
    lip_w = 0.0168 if soft else 0.0176
    ul_pts, ul_hw = [], []
    for i in range(7):
        u = (i / 6.0) * 2.0 - 1.0
        lx = u * lip_w
        cupid = 0.0013 * math.exp(-((abs(u) - 0.22) / 0.17) ** 2) - 0.0005 * math.exp(-(u / 0.16) ** 2)
        lz = mz + 0.0015 + cupid + 0.0020 * (u * u)
        ly = head_surface_y(lx, lz, hs, soft=soft) + 0.0002 - 0.0014 * (1.0 - u * u)
        ul_pts.append((lx, ly, lz))
        ul_hw.append((0.0025 if soft else 0.0021) * math.sqrt(max(0.05, 1.0 - 0.94 * u * u)))
    parts.append(_make_curved_ribbon(f"{prefix}_ulip", ul_pts, ul_hw, 0.0018, mats["lip"], col, segs=5))

    ll_pts, ll_hw = [], []
    for i in range(7):
        u = (i / 6.0) * 2.0 - 1.0
        lx = u * (lip_w * 0.88)
        lz = mz - 0.0023 + 0.0024 * (u * u)
        ly = head_surface_y(lx, lz, hs, soft=soft) + 0.0001 - 0.0019 * (1.0 - u * u)
        ll_pts.append((lx, ly, lz))
        ll_hw.append((0.0031 if soft else 0.0025) * math.sqrt(max(0.06, 1.0 - 0.92 * u * u)))
    parts.append(_make_curved_ribbon(f"{prefix}_llip", ll_pts, ll_hw, 0.0020, mats["lip"], col, segs=5))

    # Delicate recessed resting mouth line (NO wide dark cartoon ring!)
    ml_pts, ml_hw = [], []
    for i in range(7):
        u = (i / 6.0) * 2.0 - 1.0
        lx = u * (lip_w * 0.90)
        lz = mz - 0.0003 + 0.0022 * (u * u)
        ly = head_surface_y(lx, lz, hs, soft=soft) - 0.0004 - 0.0014 * (1.0 - u * u)
        ml_pts.append((lx, ly, lz))
        ml_hw.append(0.00048 * math.sqrt(max(0.08, 1.0 - 0.90 * u * u)))
    parts.append(_make_curved_ribbon(f"{prefix}_mline", ml_pts, ml_hw, 0.0006, mats["mouth_line"], col, segs=4))

    return parts


# ---------------------------------------------------------------------------
# Continuous Split Anatomical Torso, Pelvis, Arms, Hands, Legs & Feet
# ---------------------------------------------------------------------------
def _make_torso_pelvis_ring(z, rx, ry, cy, chest_fwd, glute_back, segs, soft=False):
    if soft and 0.46 <= z <= 0.57:
        # Graceful waist taper: Classic 0.078 -> Soft 0.072 at z=0.505
        t = max(0.0, 1.0 - abs(z - 0.505) / 0.060)
        rx *= (1.0 - 0.077 * t)
        ry *= (1.0 - 0.048 * t)
    if soft and 0.58 <= z <= 0.665:
        t = max(0.0, 1.0 - abs(z - 0.625) / 0.042)
        chest_fwd += 0.0065 * t

    # Subtle natural lumbar back hollow right above the glutes
    lumbar_hollow = 0.0045 * math.exp(-((z - 0.525) / 0.042) ** 2)

    verts = []
    for s in range(segs):
        a = (s / segs) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        px = rx * ca
        py = cy + ry * sa
        if sa < 0.0 and chest_fwd > 0.0:
            lobe = math.exp(-((abs(ca) - 0.42) / 0.40) ** 2)
            py -= chest_fwd * (-sa) * (0.45 + 0.55 * lobe)
        if sa > 0.0:
            if glute_back > 0.0:
                glute = math.exp(-((abs(ca) - 0.40) / 0.36) ** 2)
                py += glute_back * sa * (0.30 + 0.70 * glute)
            if lumbar_hollow > 0.0:
                py -= lumbar_hollow * sa * (0.35 + 0.65 * math.exp(-(ca / 0.42) ** 2))
        verts.append((px, py, z))
    return verts


def _build_split_torso_pelvis(arm, mats, col, soft=False, athletic_underlayer=True):
    """Build continuous torso+pelvis loft split at EXACT z=0.505 with welded seam normals."""
    spec_rings = HUMAN_FORM_SPEC["torso_pelvis_rings"]
    waist_z = HUMAN_FORM_SPEC["waist_split_z"]
    segs = 20
    ring_pts = [
        _make_torso_pelvis_ring(z, rx, ry, cy, cf, gb, segs, soft=soft)
        for (z, rx, ry, cy, cf, gb, _wp) in spec_rings
    ]
    waist_idx = next(i for i, r in enumerate(spec_rings) if abs(r[0] - waist_z) < 1e-4)

    def _make_sub_loft(name, r_slice, cap_bot, cap_top, under_mode):
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        link(obj, col)
        bm = bmesh.new()
        bm_rings = [[bm.verts.new(p) for p in r] for r in r_slice]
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

        obj.data.materials.clear()
        obj.data.materials.append(mats["skin"])
        if athletic_underlayer:
            obj.data.materials.append(mats["under"])
        for p in obj.data.polygons:
            p.use_smooth = True
            p.material_index = 0
            if athletic_underlayer:
                cz = p.center.z
                if under_mode == "pelvis" and cz < 0.488:
                    # Razor-clean sleek athletic compression shorts (zero stair-step notches!)
                    p.material_index = 1
                elif under_mode == "torso" and 0.528 <= cz <= 0.678:
                    # Razor-clean fitted bandeau/athletic crop top leaving sloping traps & shoulders bare!
                    p.material_index = 1
        bind_human_body_weights(obj, arm)
        return obj

    pelvis = _make_sub_loft("region_pelvis", ring_pts[:waist_idx + 1], True, False, "pelvis")
    torso = _make_sub_loft("region_torso", ring_pts[waist_idx:], False, True, "torso")
    _weld_seam_normals(pelvis, torso)
    return torso, pelvis


def _build_arm_segment_ring(p, tangent, rx, ry, segs):
    up_ref = Vector((0.0, 1.0, 0.0)) if abs(tangent.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    side_u = up_ref.cross(tangent).normalized()
    side_v = tangent.cross(side_u).normalized()
    return [
        tuple(p + side_u * (rx * math.cos((s / segs) * 2.0 * math.pi))
                + side_v * (ry * math.sin((s / segs) * 2.0 * math.pi)))
        for s in range(segs)
    ]


def _build_human_arms(arm, mats, col):
    """Build tapered upper arms, forearms, and hands with welded elbow/wrist seam normals."""
    a_spec = HUMAN_FORM_SPEC["arm"]
    segs = 12
    ua_parts, fa_parts, hd_parts = [], [], []

    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sh = Vector((sx * a_spec["shoulder"][0], a_spec["shoulder"][1], a_spec["shoulder"][2]))
        el = Vector((sx * a_spec["elbow"][0],    a_spec["elbow"][1],    a_spec["elbow"][2]))
        wr = Vector((sx * a_spec["wrist"][0],    a_spec["wrist"][1],    a_spec["wrist"][2]))

        t_up = (el - sh).normalized()
        t_lo = (wr - el).normalized()
        t_elbow = (t_up + t_lo).normalized()
        t_wrist = t_lo

        # Extend smoothly INSIDE torso deltoid pocket so shoulder reads as one silky rounded slope!
        sh_in = sh + Vector((-sx * 0.018, 0.0, 0.004))
        u_rings = [_build_arm_segment_ring(sh_in, t_up, 0.027, 0.028, segs)]
        for t, rx, ry in a_spec["upper_radii"]:
            p = sh.lerp(el, t)
            tang = t_elbow if t >= 0.999 else t_up
            u_rings.append(_build_arm_segment_ring(p, tang, rx, ry, segs))
        ua_seg = build_loft_shell(f"_ua_{side}", u_rings, segs, mats["skin"], col, cap_bot=True, cap_top=False)
        ua_cap = _make_uv_ellipsoid(f"_ua_cap_{side}", tuple(sh + Vector((-sx * 0.007, 0.0, -0.002))),
                                    (0.029, 0.030, 0.030), 10, 6, mats["skin"], col)
        ua_parts.extend([ua_seg, ua_cap])

        f_rings = [u_rings[-1]]  # EXACT shared elbow ring!
        for t, rx, ry in a_spec["forearm_radii"][1:]:
            p = el.lerp(wr, t)
            tang = t_wrist if t >= 0.999 else t_lo
            f_rings.append(_build_arm_segment_ring(p, tang, rx, ry, segs))
        fa_seg = build_loft_shell(f"_fa_{side}", f_rings, segs, mats["skin"], col, cap_bot=False, cap_top=False)
        fa_parts.append(fa_seg)

        # Sculpted relaxed human hand: slender palm + distinct angled thumb + 4 curved fingers!
        palm_end = wr + Vector((sx * 0.001, -0.004, -0.031))
        palm_len_dir = palm_end - wr
        t_hand = palm_len_dir.normalized()
        h_specs = [
            (0.00, 0.015, 0.013,  0.000),
            (0.36, 0.0095, 0.0185, -0.001),
            (0.72, 0.0082, 0.0205, -0.002),
            (1.00, 0.0074, 0.0195, -0.002),
        ]
        h_rings = [f_rings[-1]]  # EXACT shared wrist ring!
        for t, rx, ry, y_off in h_specs[1:]:
            p = wr + palm_len_dir * t + Vector((0.0, y_off, 0.0))
            h_rings.append(_build_arm_segment_ring(p, t_hand, rx, ry, segs))
        palm_obj = build_loft_shell(f"_hd_palm_{side}", h_rings, segs, mats["skin"], col, cap_bot=False, cap_top=True)
        hd_parts.append(palm_obj)

        # Distinct angled relaxed thumb with subtle rounded tip
        thumb_pts = [
            wr + Vector((-sx * 0.003, -0.012, -0.010)),
            wr + Vector((-sx * 0.006, -0.022, -0.022)),
            wr + Vector((-sx * 0.008, -0.027, -0.034)),
            wr + Vector((-sx * 0.007, -0.028, -0.043)),
        ]
        thumb_rad = [(0.0082, 0.0080), (0.0068, 0.0064), (0.0056, 0.0054), (0.0044, 0.0042)]
        th_rings = []
        for idx_t, (pt, (trx, try_)) in enumerate(zip(thumb_pts, thumb_rad)):
            t_th = (thumb_pts[min(idx_t + 1, len(thumb_pts) - 1)] - thumb_pts[max(idx_t - 1, 0)]).normalized()
            th_rings.append(_build_arm_segment_ring(pt, t_th, trx, try_, 6))
        hd_parts.append(build_loft_shell(f"_hd_thumb_{side}", th_rings, 6, mats["skin"], col, cap_bot=True, cap_top=True))

        # 4 softly curved sculpted fingers (index, middle, ring, pinky)
        finger_defs = [
            # (tag, y_offset, length, radius)
            ("idx", -0.0145, 0.029, 0.0043),
            ("mid", -0.0048, 0.032, 0.0045),
            ("rng",  0.0048, 0.029, 0.0042),
            ("pnk",  0.0135, 0.023, 0.0036),
        ]
        for ftag, fy, flen, frad in finger_defs:
            k_base = wr + Vector((-sx * 0.001, fy - 0.002, -0.027))
            f_pts = [
                k_base,
                k_base + Vector((-sx * 0.003, -0.002, -flen * 0.42)),
                k_base + Vector((-sx * 0.006, -0.003, -flen * 0.78)),
                k_base + Vector((-sx * 0.008, -0.004, -flen)),
            ]
            f_rads = [frad, frad * 0.90, frad * 0.78, frad * 0.58]
            fing_rings = []
            for idx_f, (pt, rr) in enumerate(zip(f_pts, f_rads)):
                tf = (f_pts[min(idx_f + 1, len(f_pts) - 1)] - f_pts[max(idx_f - 1, 0)]).normalized()
                fing_rings.append(_build_arm_segment_ring(pt, tf, rr, rr * 1.04, 5))
            hd_parts.append(build_loft_shell(f"_hd_{ftag}_{side}", fing_rings, 5, mats["skin"], col, cap_bot=True, cap_top=True))

    upper_arms = join_objs(ua_parts, "region_upper_arms", col)
    forearms = join_objs(fa_parts, "region_forearms", col)
    hands = join_objs(hd_parts, "region_hands", col)

    _weld_seam_normals(upper_arms, forearms)
    _weld_seam_normals(forearms, hands)

    for obj in (upper_arms, forearms, hands):
        bind_human_body_weights(obj, arm)
    return upper_arms, forearms, hands


def _build_human_foot(name, sx, mat, col, ankle_ring):
    hx = sx * HUMAN_FORM_SPEC["leg"]["hip_x"]
    segs = len(ankle_ring)
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    f_slices = [
        ( 0.028, 0.015, 0.032, 0.004,  0.000),
        ( 0.014, 0.022, 0.048, 0.000,  0.000),
        (-0.008, 0.023, 0.056, 0.000,  0.000),
        (-0.038, 0.023, 0.042, 0.000,  0.000),
        (-0.070, 0.027, 0.029, 0.000, -0.001),
        (-0.094, 0.023, 0.021, 0.000, -0.003),
        (-0.106, 0.013, 0.012, 0.002, -0.004),
    ]
    f_segs = 10
    f_rings = []
    for y, hw, z_top, z_bot, x_skew in f_slices:
        zc = 0.5 * (z_top + z_bot)
        hz = 0.5 * (z_top - z_bot)
        ring = []
        for s in range(f_segs):
            a = (s / f_segs) * 2.0 * math.pi
            px = hx + sx * x_skew + hw * math.cos(a)
            sa = math.sin(a)
            pz = z_bot if sa < -0.20 else max(0.0, zc + hz * sa)
            ring.append(bm.verts.new((px, y, pz)))
        f_rings.append(ring)

    for i in range(len(f_rings) - 1):
        ra, rb = f_rings[i], f_rings[i + 1]
        for s in range(f_segs):
            sn = (s + 1) % f_segs
            bm.faces.new((ra[s], rb[s], rb[sn], ra[sn]))
    bm.faces.new(f_rings[0])
    bm.faces.new(list(reversed(f_rings[-1])))

    a_top = [bm.verts.new(p) for p in ankle_ring]
    a_bot = [bm.verts.new((p[0], p[1] - 0.003, p[2] - 0.024)) for p in ankle_ring]
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((a_bot[s], a_bot[sn], a_top[sn], a_top[s]))
    bm.faces.new(list(reversed(a_bot)))

    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _build_human_legs(arm, mats, col, athletic_underlayer=True):
    """Build tapered thighs, calves, and flat-soled feet with welded knee & ankle normals."""
    l_spec = HUMAN_FORM_SPEC["leg"]
    hip_x = l_spec["hip_x"]
    segs = 14
    th_parts, sh_parts, ft_parts = [], [], []

    for side, sx in [("L", 1.0), ("R", -1.0)]:
        t_rings = []
        for z, rx, ry, cx, cy in l_spec["thigh_rings"]:
            t_rings.append([
                (sx * (hip_x + cx) + rx * math.cos((s / segs) * 2.0 * math.pi),
                 cy + ry * math.sin((s / segs) * 2.0 * math.pi),
                 z)
                for s in range(segs)
            ])
        th = build_loft_shell(f"_th_{side}", t_rings, segs, mats["skin"], col, cap_bot=False, cap_top=True)
        if athletic_underlayer:
            th.data.materials.append(mats["under"])
            for p in th.data.polygons:
                p.material_index = 1 if p.center.z > 0.421 else 0
        th_parts.append(th)

        s_rings = [t_rings[-1]]  # EXACT shared knee ring!
        for z, rx, ry, cx, cy in l_spec["shin_rings"][1:]:
            s_rings.append([
                (sx * (hip_x + cx) + rx * math.cos((s / segs) * 2.0 * math.pi),
                 cy + ry * math.sin((s / segs) * 2.0 * math.pi),
                 z)
                for s in range(segs)
            ])
        sh = build_loft_shell(f"_sh_{side}", s_rings, segs, mats["skin"], col, cap_bot=False, cap_top=False)
        sh_parts.append(sh)

        ft = _build_human_foot(f"_ft_{side}", sx, mats["skin"], col, s_rings[-1])
        ft_parts.append(ft)

    thighs = join_objs(th_parts, "region_thighs", col)
    shins = join_objs(sh_parts, "region_shins", col)
    feet = join_objs(ft_parts, "region_feet", col)

    _weld_seam_normals(thighs, shins)
    _weld_seam_normals(shins, feet)

    for obj in (thighs, shins, feet):
        bind_human_body_weights(obj, arm)
    return thighs, shins, feet


def build_human_body(arm, mats, col, soft=False, athletic_underlayer=True):
    """Assemble the complete realistic human base body regions on `arm`."""
    hs = HUMAN_FORM_SPEC["head"]

    head_mesh = sculpt_human_head("_head_shell", mats["skin"], col, hs, soft=soft, seg_u=36, seg_v=26)
    face_parts = build_human_face("_hf", mats, col, hs, soft=soft)
    region_head = join_objs([head_mesh] + face_parts, "region_head", col)
    bind_rigid(region_head, arm, "Head")

    neck = build_loft_shell("region_neck", HUMAN_FORM_SPEC["neck"]["rings"], 16, mats["skin"], col,
                            cap_bot=True, cap_top=True)
    bind_human_body_weights(neck, arm)

    torso, pelvis = _build_split_torso_pelvis(arm, mats, col, soft=soft, athletic_underlayer=athletic_underlayer)
    upper_arms, forearms, hands = _build_human_arms(arm, mats, col)
    thighs, shins, feet = _build_human_legs(arm, mats, col, athletic_underlayer=athletic_underlayer)

    return {
        "head": region_head,
        "neck": neck,
        "torso": torso,
        "pelvis": pelvis,
        "upper_arms": upper_arms,
        "forearms": forearms,
        "hands": hands,
        "thighs": thighs,
        "shins": shins,
        "feet": feet,
    }


# ---------------------------------------------------------------------------
# Clean Bold Stylized Sculpted Default Hair (Sims-4 / Clay Volumes, Matte!)
# ---------------------------------------------------------------------------
def _make_smooth_hair_cap(name, mat, col, head_spec=None, soft=False,
                          front_line_z=0.875, back_line_z=0.785, crown_extra=0.0120,
                          segs_u=28, rings_v=11):
    """Build a closed smooth stylized hair volume cap directly parametrically (ZERO stair-steps!)."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    ctr = Vector(hs["center"])
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()

    rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)  # 0 = smooth hairline rim, 1 = crown zenith
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi  # 0 = +X, pi/2 = +Y (back), -pi/2 = -Y (front)
            front_w = max(0.0, -math.sin(phi))
            back_w = max(0.0, math.sin(phi))
            side_w = abs(math.cos(phi))

            side_line_z = (front_line_z - 0.024) if not soft else (back_line_z + 0.018)
            rim_z = (
                front_line_z * front_w
                + back_line_z * back_w
                + side_line_z * side_w
            ) / max(front_w + back_w + side_w, 1e-4)
            # Clean gentle dip toward temples framing the brow line smoothly
            if front_w > 0.05:
                rim_z -= 0.011 * (side_w ** 1.35) * front_w

            nz_rim = max(-0.88, min(0.88, (rim_z - ctr.z) / hs["rz"]))
            theta_rim = math.asin(nz_rim)
            theta = theta_rim + t * (math.pi * 0.485 - theta_rim)
            nz = math.sin(theta)
            r_xy = math.cos(theta)
            nx = r_xy * math.cos(phi)
            ny = r_xy * math.sin(phi)

            p = _head_sculpt_point(nx, ny, nz, hs, soft=soft)
            d = (p - ctr).normalized()
            # Bold smooth matte clay volume with plump crown silhouette
            thick = 0.0042 + crown_extra * math.sin(t * math.pi * 0.68)
            ring.append(bm.verts.new(p + d * thick))
        rings.append(ring)

    for iv in range(rings_v - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_hair_lock(name, pts_r, mat, col, segs=10):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    rings = []
    n = len(pts_r)
    for i, item in enumerate(pts_r):
        p = Vector(item[:3])
        rx = item[3]
        ry = item[4] if len(item) > 4 else rx
        if i == 0:
            tang = (Vector(pts_r[1][:3]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts_r[-2][:3])).normalized()
        else:
            tang = (Vector(pts_r[i + 1][:3]) - Vector(pts_r[i - 1][:3])).normalized()
        if tang.length < 1e-5:
            tang = Vector((0, 0, 1))
        up = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        su = tang.cross(up).normalized()
        sv = tang.cross(su).normalized()
        rings.append([
            bm.verts.new(p + su * (rx * math.cos((s / segs) * 2.0 * math.pi))
                           + sv * (ry * math.sin((s / segs) * 2.0 * math.pi)))
            for s in range(segs)
        ])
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
    smooth_and_mat(obj, mat)
    return obj


def build_human_hair_classic(mats, col, arm, head_spec=None):
    """Clean bold stylized short sweep crop with smooth layered bangs (matte clay Sims-4 vibe)."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    parts = [
        _make_smooth_hair_cap("_hc_cap", mats["hair"], col, hs, soft=False,
                              front_line_z=0.874, back_line_z=0.784, crown_extra=0.0105,
                              segs_u=24, rings_v=8)
    ]

    # Low, sleek, bold stylized side-swept clay masses hugging the skull smoothly
    # (NO tall pompadour ridge, NO stacked horizontal steps!)
    locks = [
        # Main sleek sweeping crown-to-right-temple wave blending seamlessly into cap
        [(-0.042, -0.018, 0.888, 0.019, 0.011), (-0.014, -0.038, 0.896, 0.024, 0.012),
         ( 0.018, -0.046, 0.892, 0.023, 0.011), ( 0.044, -0.036, 0.878, 0.017, 0.010),
         ( 0.056, -0.020, 0.858, 0.010, 0.009)],
        # Smooth broad layered front bang sweeping cleanly across forehead clearing brows
        [(-0.030, -0.044, 0.884, 0.016, 0.010), (-0.002, -0.057, 0.878, 0.020, 0.010),
         ( 0.028, -0.052, 0.872, 0.017, 0.009), ( 0.048, -0.036, 0.862, 0.010, 0.008)],
        # Subtle left-temple sweep completing the smooth part
        [(-0.028, -0.044, 0.883, 0.013, 0.009), (-0.047, -0.038, 0.872, 0.012, 0.009),
         (-0.055, -0.020, 0.854, 0.009, 0.007)],
        # Clean tapered rounded sideburn framing ears
        [(-0.055, -0.012, 0.858, 0.008, 0.007), (-0.055, -0.006, 0.838, 0.005, 0.005)],
        [( 0.055, -0.012, 0.858, 0.008, 0.007), ( 0.055, -0.006, 0.838, 0.005, 0.005)],
        # Smooth rounded nape fullness
        [(-0.034, 0.044, 0.848, 0.020, 0.018), ( 0.000, 0.054, 0.822, 0.030, 0.018),
         ( 0.034, 0.044, 0.848, 0.020, 0.018)],
    ]
    for i, pts in enumerate(locks):
        parts.append(_make_hair_lock(f"_hc_lk_{i}", pts, mats["hair"], col, segs=8))

    hair = join_objs(parts, "region_default_hair", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_human_hair_soft(mats, col, arm, head_spec=None):
    """Clean bold stylized chin-length curved bob with smooth parting (matte clay Sims-4 vibe)."""
    hs = head_spec or HUMAN_FORM_SPEC["head"]
    parts = [
        _make_smooth_hair_cap("_hs_cap", mats["hair"], col, hs, soft=True,
                              front_line_z=0.876, back_line_z=0.778, crown_extra=0.0115,
                              segs_u=24, rings_v=8)
    ]

    # Silky-smooth continuous stylized bob shell (zero z-fighting against crown cap!)
    mesh = bpy.data.meshes.new("_hs_bob")
    bob = bpy.data.objects.new("_hs_bob", mesh)
    link(bob, col)
    bm = bmesh.new()
    u_segs = 20
    phi_start = math.radians(-26.0)
    phi_end = math.radians(206.0)
    levels = [
        # (z, r_scale_x, r_scale_y, y_shift)
        (0.884, 1.07, 1.08,  0.002),
        (0.860, 1.18, 1.16,  0.004),
        (0.832, 1.24, 1.20,  0.006),  # plush rounded cheek/side volume
        (0.804, 1.20, 1.16,  0.008),
        (0.782, 1.08, 1.05,  0.010),  # clean smooth inward curl under jaw
        (0.768, 0.94, 0.92,  0.012),
    ]
    v_rings = []
    for z, rx_s, ry_s, ys in levels:
        ring = []
        for iu in range(u_segs):
            t = iu / (u_segs - 1)
            phi = phi_start + t * (phi_end - phi_start)
            edge_round = 1.0 - 0.06 * ((2.0 * t - 1.0) ** 4)
            px = math.cos(phi) * hs["rx"] * rx_s * edge_round
            py = math.sin(phi) * hs["ry"] * ry_s * edge_round + ys
            ring.append(bm.verts.new((px, py, z)))
        v_rings.append(ring)
    for iv in range(len(v_rings) - 1):
        ra, rb = v_rings[iv], v_rings[iv + 1]
        for iu in range(u_segs - 1):
            bm.faces.new((ra[iu], ra[iu + 1], rb[iu + 1], rb[iu]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.015)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(bob, mats["hair"])
    parts.append(bob)

    # Broad smooth S-curved side-parted clay fringe volumes tucked seamlessly into bob sides
    bang_l = [
        (-0.004, -0.022, 0.906, 0.018, 0.013),
        ( 0.018, -0.049, 0.890, 0.023, 0.014),
        ( 0.043, -0.043, 0.862, 0.022, 0.014),
        ( 0.060, -0.022, 0.828, 0.019, 0.015),
        ( 0.061, -0.012, 0.798, 0.014, 0.013),
    ]
    bang_r = [
        (-0.004, -0.022, 0.906, 0.018, 0.013),
        (-0.028, -0.047, 0.888, 0.022, 0.014),
        (-0.050, -0.039, 0.860, 0.021, 0.014),
        (-0.061, -0.020, 0.826, 0.019, 0.015),
        (-0.061, -0.012, 0.798, 0.014, 0.013),
    ]
    parts.append(_make_hair_lock("_hs_bl", bang_l, mats["hair"], col, segs=8))
    parts.append(_make_hair_lock("_hs_br", bang_r, mats["hair"], col, segs=8))

    hair = join_objs(parts, "region_default_hair", col)
    bind_rigid(hair, arm, "Head")
    return hair


# ---------------------------------------------------------------------------
# 5 Smooth Natural Human Motion Clips (sit_dz = -0.175 exact)
# ---------------------------------------------------------------------------
def add_human_animations(arm):
    """Author 5 grounded, natural human motion clips matching SharedRig clip names."""
    arm.animation_data_create()
    sit_dz = HUMAN_FORM_SPEC["sit_dz"]  # -0.175 exact for CHAIR_SEAT_HEIGHT=0.23

    # 1. Idle — relaxed natural stance, arms resting gracefully beside thighs
    i_a = {
        "Spine": (0.8, 0, 0), "Chest": (1.0, 0, 0), "Neck": (-0.5, 0, 0), "Head": (-1.0, 0, -1.5),
        "UpperArm.L": (2.0, 0, -2.5), "LowerArm.L": (-8.0, 0, 0), "Hand.L": (0, 0, -2),
        "UpperArm.R": (2.0, 0,  2.5), "LowerArm.R": (-8.0, 0, 0), "Hand.R": (0, 0,  2),
        "Thigh.L": (-1.0, 0, 1.0), "Shin.L": (2.0, 0, 0), "Foot.L": (-1.0, 0, 0),
        "Thigh.R": (-1.0, 0, -1.0), "Shin.R": (2.0, 0, 0), "Foot.R": (-1.0, 0, 0),
    }
    i_b = {
        "Spine": (-0.8, 0, 0), "Chest": (-1.0, 0, 0), "Neck": (0.4, 0, 0), "Head": (0.9, 0, 1.5),
        "UpperArm.L": (-1.0, 0, -1.2), "LowerArm.L": (-10.0, 0, 0), "Hand.L": (0, 0, -1),
        "UpperArm.R": (-1.0, 0,  1.2), "LowerArm.R": (-10.0, 0, 0), "Hand.R": (0, 0,  1),
        "Thigh.L": (-1.0, 0, 1.0), "Shin.L": (2.0, 0, 0), "Foot.L": (-1.0, 0, 0),
        "Thigh.R": (-1.0, 0, -1.0), "Shin.R": (2.0, 0, 0), "Foot.R": (-1.0, 0, 0),
    }
    _author_clip(arm, "idle", [(1, i_a, 0.0, 0.0), (25, i_b, 0.004, 0.0), (49, i_a, 0.0, 0.0)])

    # 2. Walk — grounded natural stride, heel-toe roll, counter-arm swing
    w_contact_l = {
        "Spine": (2.0, 0, 3.5), "Chest": (2.0, 0, 4.5), "Head": (-3.0, 0, -4.5),
        "UpperArm.L": (20.0, 0, 3.5), "LowerArm.L": (-24.0, 0, 0),
        "UpperArm.R": (-24.0, 0, -3.5), "LowerArm.R": (-18.0, 0, 0),
        "Thigh.L": (-26.0, 0, 0), "Shin.L": (10.0, 0, 0), "Foot.L": (10.0, 0, 0),
        "Thigh.R": (22.0, 0, 0), "Shin.R": (16.0, 0, 0), "Foot.R": (-18.0, 0, 0),
    }
    w_pass_l = {
        "Spine": (1.5, 0, 0.0), "Chest": (1.5, 0, 0.0), "Head": (-2.0, 0, 0.0),
        "UpperArm.L": (0.0, 0, 3.5), "LowerArm.L": (-16.0, 0, 0),
        "UpperArm.R": (0.0, 0, -3.5), "LowerArm.R": (-16.0, 0, 0),
        "Thigh.L": (-2.0, 0, 0), "Shin.L": (4.0, 0, 0), "Foot.L": (-2.0, 0, 0),
        "Thigh.R": (-18.0, 0, 0), "Shin.R": (42.0, 0, 0), "Foot.R": (-12.0, 0, 0),
    }
    w_contact_r = {
        "Spine": (2.0, 0, -3.5), "Chest": (2.0, 0, -4.5), "Head": (-3.0, 0, 4.5),
        "UpperArm.R": (20.0, 0, -3.5), "LowerArm.R": (-24.0, 0, 0),
        "UpperArm.L": (-24.0, 0, 3.5), "LowerArm.L": (-18.0, 0, 0),
        "Thigh.R": (-26.0, 0, 0), "Shin.R": (10.0, 0, 0), "Foot.R": (10.0, 0, 0),
        "Thigh.L": (22.0, 0, 0), "Shin.L": (16.0, 0, 0), "Foot.L": (-18.0, 0, 0),
    }
    w_pass_r = {
        "Spine": (1.5, 0, 0.0), "Chest": (1.5, 0, 0.0), "Head": (-2.0, 0, 0.0),
        "UpperArm.R": (0.0, 0, -3.5), "LowerArm.R": (-16.0, 0, 0),
        "UpperArm.L": (0.0, 0, 3.5), "LowerArm.L": (-16.0, 0, 0),
        "Thigh.R": (-2.0, 0, 0), "Shin.R": (4.0, 0, 0), "Foot.R": (-2.0, 0, 0),
        "Thigh.L": (-18.0, 0, 0), "Shin.L": (42.0, 0, 0), "Foot.L": (-12.0, 0, 0),
    }
    _author_clip(arm, "walk", [
        (1,  w_contact_l, -0.020, 0.0),
        (7,  w_pass_l,     0.004, 0.0),
        (13, w_contact_r, -0.020, 0.0),
        (19, w_pass_r,     0.004, 0.0),
        (25, w_contact_l, -0.020, 0.0),
    ])

    # 3. Sit down — graceful forward weight shift to exact sit_dz = -0.175
    sit_pose = {
        "Spine": (-2.0, 0, 0), "Chest": (1.5, 0, 0), "Neck": (0.5, 0, 0), "Head": (1.5, 0, 0),
        "Thigh.L": (-86.0, 0, 4.0), "Shin.L": (86.0, 0, 0), "Foot.L": (0.0, 0, 0),
        "Thigh.R": (-86.0, 0, -4.0), "Shin.R": (86.0, 0, 0), "Foot.R": (0.0, 0, 0),
        "UpperArm.L": (-24.0, 0, 6.0), "LowerArm.L": (-34.0, 0, 0), "Hand.L": (0, 0, -8),
        "UpperArm.R": (-24.0, 0, -6.0), "LowerArm.R": (-34.0, 0, 0), "Hand.R": (0, 0, 8),
    }
    mid_sit = {
        "Spine": (14.0, 0, 0), "Chest": (8.0, 0, 0), "Head": (-14.0, 0, 0),
        "Thigh.L": (-48.0, 0, 3.0), "Shin.L": (52.0, 0, 0), "Foot.L": (-4.0, 0, 0),
        "Thigh.R": (-48.0, 0, -3.0), "Shin.R": (52.0, 0, 0), "Foot.R": (-4.0, 0, 0),
        "UpperArm.L": (-16.0, 0, 7.0), "LowerArm.L": (-24.0, 0, 0),
        "UpperArm.R": (-16.0, 0, -7.0), "LowerArm.R": (-24.0, 0, 0),
    }
    _author_clip(arm, "sit_down", [
        (1,  i_a,      0.0,    0.0),
        (13, mid_sit, -0.090,  0.0),
        (25, sit_pose, sit_dz, 0.0),
    ])

    # 4. Sitting — relaxed seated posture with gentle breathing
    sit_b = dict(sit_pose)
    sit_b["Chest"] = (-0.5, 0, 0)
    sit_b["Head"] = (0.5, 0, 3.5)
    _author_clip(arm, "sitting", [
        (1,  sit_pose, sit_dz, 0.0),
        (25, sit_b,    sit_dz, 0.0),
        (49, sit_pose, sit_dz, 0.0),
    ])

    # 5. Wave — right arm raised cleanly OUT TO THE SIDE beside head (clear silhouette!)
    wv_a = {
        "Spine": (0.0, 0, -1.5), "Chest": (0.0, 0, -2.5), "Head": (-2.0, 0, 3.5),
        "UpperArm.L": (2.0, 0, -2.0), "LowerArm.L": (-10.0, 0, 0),
        "UpperArm.R": (-114.0, 0.0, -56.0), "LowerArm.R": (-20.0, 0.0, 20.0), "Hand.R": (0, 0, 12.0),
        "Thigh.L": (-1.0, 0, 1.0), "Shin.L": (2.0, 0, 0), "Foot.L": (-1.0, 0, 0),
        "Thigh.R": (-1.0, 0, -1.0), "Shin.R": (2.0, 0, 0), "Foot.R": (-1.0, 0, 0),
    }
    wv_b = {
        "Spine": (0.0, 0, 1.5), "Chest": (0.0, 0, 2.5), "Head": (-2.0, 0, -3.0),
        "UpperArm.L": (2.0, 0, -1.0), "LowerArm.L": (-10.0, 0, 0),
        "UpperArm.R": (-108.0, 0.0, -40.0), "LowerArm.R": (-20.0, 0.0, -20.0), "Hand.R": (0, 0, -12.0),
        "Thigh.L": (-1.0, 0, 1.0), "Shin.L": (2.0, 0, 0), "Foot.L": (-1.0, 0, 0),
        "Thigh.R": (-1.0, 0, -1.0), "Shin.R": (2.0, 0, 0), "Foot.R": (-1.0, 0, 0),
    }
    _author_clip(arm, "wave", [
        (1,  wv_a, 0.0,   0.0),
        (9,  wv_b, 0.005, 0.0),
        (17, wv_a, 0.0,   0.0),
        (25, wv_b, 0.005, 0.0),
        (33, wv_a, 0.0,   0.0),
    ])

    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Dark-Slate Studio Preview Renderer (#1E222B)
# ---------------------------------------------------------------------------
def setup_human_studio(bg_hex="#1E222B", samples=32):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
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

    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        pass
    scene.view_settings.exposure = 0.08

    col = get_col("HumanStudio")
    if bpy.data.objects.get("HumanFloor") is None:
        mesh_f = bpy.data.meshes.new("HumanFloor")
        fl = bpy.data.objects.new("HumanFloor", mesh_f)
        col.objects.link(fl)
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=10.0)
        bm.to_mesh(mesh_f)
        bm.free()
        smooth_and_mat(fl, make_human_mat("HumanFloorMat", bg_hex, roughness=0.92, spec=0.06, coat=0.0))

    world = bpy.data.worlds.get("HumanWorld") or bpy.data.worlds.new("HumanWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*srgb_hex(bg_hex), 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def _area(name, loc, tgt, energy, size, color=(1.0, 1.0, 1.0)):
        if bpy.data.objects.get(name):
            return
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        col.objects.link(lo)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    _area("HKey",  (1.9, -2.4, 2.2), (0, 0, 0.50), 185.0, 2.6, (1.00, 0.96, 0.92))
    _area("HFill", (-2.2, -1.9, 1.6), (0, 0, 0.52), 100.0, 3.0, (0.88, 0.93, 1.00))
    _area("HRim",  (0.0,  2.2, 2.1), (0, 0, 0.58), 95.0, 2.8, (0.94, 0.97, 1.00))

    cam = bpy.data.objects.get("HCam")
    if cam is None:
        cam_d = bpy.data.cameras.new("HCam")
        cam_d.lens = 58.0
        cam = bpy.data.objects.new("HCam", cam_d)
        col.objects.link(cam)
    scene.camera = cam
    return cam


def point_human_cam(cam, loc, tgt, lens=58.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()


def render_to_path(out_path, width=512, height=512):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[RENDER] {out_path} ({width}x{height})")
