"""
Land Mascot Builders for the True Kahoot!-Style Animal Mascots Pack (v3.0):
  1. kahoot_cat   ("Kahoot Street Cat",   biped bean, ~0.45 m)
  2. kahoot_shiba ("Kahoot Shiba Mascot", biped bean, ~0.45 m)
  3. kahoot_fox   ("Kahoot Kitsune Fox",  biped bean, ~0.47 m)
  4. kahoot_panda ("Kahoot Vinyl Panda",  biped bean, ~0.46 m)

Art Direction v3.0 (True Kahoot! Animal Avatars):
  - Unified upright rounded-bean / plump pill silhouette for ALL 4 characters
    built with part_kahoot_bean(...) — ZERO skinny neck!
  - Biped rig (create_biped_rig + animate_biped) with zero-seam binding:
      * Body: unified bean + flush masks + belly + collar + eyes/nose/mouth
              (eye_bone="Body" keeps face locked flush during every clip)
      * Ear.L / Ear.R: deeply nested cupped ears for cute Emote wiggle
      * Arm.L / Arm.R: cute stubby rounded side arms embedded inside bean
      * Leg.L / Leg.R: cute stubby grounded feet flattened flush at Z = 0.000
      * Tail: iconic plush/curved animal tail
  - Iconic clean Kahoot! eyes (add_kahoot_eyes): glossy solid #151822 rounded
    ovals with ONE tiny crisp white glint dot. Panda gets light_rim=True inside
    its smooth charcoal eye patches. NO sclera staring rings, NO colored irises,
    NO eyelashes, NO eyebrows, NO blush, NO giant sparkles.
  - Faces -Y, centered at X = 0, feet flattened flush at Z = 0.000 in Idle,
    100% single-bone vertex-weighted, zero empty material slots.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

from kahoot_core import (
    part_ellipsoid,
    part_kahoot_bean,
    part_lofted_tube,
    part_cupped_ear,
    part_ring_torus,
    add_kahoot_eyes,
    create_biped_rig,
    animate_biped,
)


LAND_SPECS = [
    {"id": "kahoot_cat",   "name": "Kahoot Street Cat",   "category": "land"},
    {"id": "kahoot_shiba", "name": "Kahoot Shiba Mascot", "category": "land"},
    {"id": "kahoot_fox",   "name": "Kahoot Kitsune Fox",  "category": "land"},
    {"id": "kahoot_panda", "name": "Kahoot Vinyl Panda",  "category": "land"},
]


# ---------------------------------------------------------------------------
# Exact Kahoot! Rounded-Bean Surface Math & Flush Overlay Helpers
# ---------------------------------------------------------------------------
def _bean_radii_at_dz(dz, rx, ry, half_h, top_round=0.96, bot_bulge=1.08):
    """Exact horizontal (Rx, Ry) of part_kahoot_bean at vertical offset dz."""
    z_pill = max(-0.999, min(0.999, dz / max(half_h, 1e-5)))
    az = abs(z_pill) ** (1.0 / 0.78)
    sign_z = 1.0 if z_pill >= 0.0 else -1.0
    z_raw = sign_z * az
    t = 0.5 * (z_raw + 1.0)
    xy_boost = (1.0 - az ** 2.6) ** 0.34 if az < 0.999 else 0.0
    taper = (bot_bulge * (1.0 - t) + top_round * t) + 0.04 * math.sin(math.pi * t)
    return rx * xy_boost * taper, ry * xy_boost * taper


def _make_bean_surf_y_fn(center_z, rx, ry, half_h, top_round, bot_bulge,
                         center_y=0.0, face_y_pad=0.0025):
    """Returns surf_y_fn(dx, dz) giving exact front (-Y) bean surface Y."""
    def _surf_y(dx, dz):
        rx_z, ry_z = _bean_radii_at_dz(dz, rx, ry, half_h, top_round, bot_bulge)
        nx = max(-0.94, min(0.94, dx / max(rx_z, 1e-4)))
        ny = -math.sqrt(max(0.04, 1.0 - nx * nx))
        return center_y + ny * ry_z - face_y_pad
    return _surf_y


def _bean_point(vx, vy, vz, center_z, rx, ry, half_h, top_round, bot_bulge, center_xy=(0.0, 0.0)):
    """Exact mirror of kahoot_core.part_kahoot_bean vertex mapping."""
    cx, cy = center_xy
    r_xy = math.hypot(vx, vy)
    sign_z = 1.0 if vz >= 0.0 else -1.0
    az = abs(vz)
    z_pill = sign_z * (az ** 0.78)
    xy_boost = (1.0 - az ** 2.6) ** 0.34 if az < 0.999 else 0.0
    if r_xy > 1e-4:
        nx, ny = vx / r_xy, vy / r_xy
    else:
        nx, ny = 0.0, 0.0
    t = 0.5 * (vz + 1.0)
    taper = (bot_bulge * (1.0 - t) + top_round * t) + 0.04 * math.sin(math.pi * t)
    return Vector((
        cx + nx * rx * xy_boost * taper,
        cy + ny * ry * xy_boost * taper,
        center_z + z_pill * half_h,
    ))


def _finish_local_mesh(name, bm, mat, bone, arm, col, ref_center=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if ref_center is not None and len(bm.faces) > 0:
        rc = Vector(ref_center)
        dot_sum = sum(f.normal.dot(f.calc_center_median() - rc) for f in bm.faces)
        if dot_sum < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = arm
    return obj


def _part_bean_patch(name, center_z, rx, ry, half_h, top_round, bot_bulge,
                     patch_cx, patch_cz, contour_fn, mat, bone, arm, col,
                     thickness=0.0065, tuck=0.0055, seg_r=10, seg_a=52, center_y=0.0):
    """Closed manifold vinyl front-surface patch conforming smoothly to part_kahoot_bean.
    Interior floats forward by `thickness`, rim tucks smoothly inside by `-tuck` for
    razor-smooth zero-stair-step color boundaries."""
    surf_y = _make_bean_surf_y_fn(center_z, rx, ry, half_h, top_round, bot_bulge, center_y=center_y, face_y_pad=0.0)

    def _pt(x, z, y_off):
        return Vector((x, surf_y(x, z - center_z) - y_off, z))

    bm = bmesh.new()
    v_center = bm.verts.new(_pt(patch_cx, patch_cz, thickness))
    rings = []
    for ir in range(1, seg_r + 1):
        u = ir / float(seg_r)
        y_off = thickness * ((max(0.0, 1.0 - u ** 2.6)) ** 0.52) - tuck * (u ** 3.2)
        ring = []
        for ia in range(seg_a):
            theta = (ia / float(seg_a)) * 2.0 * math.pi
            dx, dz = contour_fn(theta)
            ring.append(bm.verts.new(_pt(patch_cx + dx * u, patch_cz + dz * u, y_off)))
        rings.append(ring)

    r0 = rings[0]
    for ia in range(seg_a):
        ian = (ia + 1) % seg_a
        bm.faces.new((v_center, r0[ian], r0[ia]))
    for ir in range(seg_r - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for ia in range(seg_a):
            ian = (ia + 1) % seg_a
            bm.faces.new((ra[ia], ra[ian], rb[ian], rb[ia]))

    back_ring = []
    for ia in range(seg_a):
        theta = (ia / float(seg_a)) * 2.0 * math.pi
        dx, dz = contour_fn(theta)
        back_ring.append(bm.verts.new(_pt(patch_cx + dx * 0.96, patch_cz + dz * 0.96, -tuck - 0.012)))
    outer_r = rings[-1]
    for ia in range(seg_a):
        ian = (ia + 1) % seg_a
        bm.faces.new((outer_r[ia], outer_r[ian], back_ring[ian], back_ring[ia]))
    bm.faces.new(back_ring)
    return _finish_local_mesh(name, bm, mat, bone, arm, col)


def _part_ear_tip_cap(name, base_pos, tip_pos, width, depth, mat, bone, arm, col,
                      roundness=0.34, cut_frac=0.64):
    """Dark vinyl-dipped upper tip shell hugging the exact top of part_cupped_ear."""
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

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=18, radius=1.0)
    u_cut = cut_frac * 2.0 - 1.0
    keep_scores = {}
    for v in bm.verts:
        u = v.co.z
        t = 0.5 * (u + 1.0)
        taper = (1.0 - t) ** (1.0 - roundness * 0.72) * 1.15 + 0.14 * (1.0 - t * 0.45)
        taper = min(1.12, taper)
        x = v.co.x * width * 0.5 * taper
        z = u * height * 0.5
        y = v.co.y * depth * 0.5 * (0.65 + 0.35 * (1.0 - t))
        if v.co.y < 0.0:
            r2 = min(1.0, v.co.x * v.co.x + (u * 0.9) ** 2)
            y += 0.22 * depth * (1.0 - r2)
        p_loc = Vector((x, y, z))
        dip = u - (u_cut - 0.08 * (v.co.x * v.co.x))
        keep_scores[v] = dip
        scale_off = 1.05 if dip >= 0.02 else 0.97
        p_loc.x *= scale_off
        p_loc.y *= scale_off
        p_loc.z *= (1.0 + 0.022 * (1.0 if dip >= 0.02 else 0.0))
        v.co = rot_m @ p_loc + ctr

    del_faces = [f for f in bm.faces if all(keep_scores[v] <= -0.04 for v in f.verts)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    return _finish_local_mesh(name, bm, mat, bone, arm, col, ref_center=ctr)


def _add_stubby_arm(prefix, side, sx, rx_at_sh, sh_z, mat_arm, mat_tip, arm, col,
                    reach_out=0.048, drop_z=0.056, base_r=0.036, tip_r=0.029):
    """Cute rounded Kahoot stubby arm deeply embedded into the bean side (zero gap!)."""
    bone = f"Arm.{side}"
    x_in = sx * (rx_at_sh - 0.032)
    x_mid = sx * (rx_at_sh + reach_out * 0.42)
    x_tip = sx * (rx_at_sh + reach_out)
    pts = [
        (x_in, -0.002, sh_z + 0.004, base_r),
        (x_mid, -0.008, sh_z - drop_z * 0.44, base_r * 0.94),
        (x_tip, -0.016, sh_z - drop_z, tip_r),
    ]
    part_lofted_tube(
        f"{prefix}_Arm_{side}", pts, segs=18, mat=mat_arm,
        bone=bone, arm=arm, col=col, subdiv=3,
    )
    if mat_tip is not None:
        # Clean rounded paw-tip dip on distal end of stubby arm
        part_ellipsoid(
            f"{prefix}_ArmTip_{side}",
            (x_tip, -0.017, sh_z - drop_z - 0.003),
            (tip_r * 1.03, tip_r * 1.01, tip_r * 0.95),
            16, 12, mat_tip, bone, arm, col,
        )


def _add_stubby_feet(prefix, leg_x, mat_foot, arm, col, r_x=0.040, r_y=0.052, r_z=0.032):
    """Cute tiny rounded Kahoot stubby feet grounded flush at Z = 0.000."""
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        bone = f"Leg.{side}"
        lx = sx * leg_x
        pts = [
            (lx, 0.006, 0.086, r_x * 0.96),
            (lx, -0.002, 0.048, r_x * 0.98),
            (lx, -0.022, 0.024, r_x * 0.94),
        ]
        part_lofted_tube(
            f"{prefix}_Leg_{side}", pts, segs=18, mat=mat_foot,
            bone=bone, arm=arm, col=col, scale_x=1.06, scale_y=0.92,
            subdiv=3, flatten_bottom_z=0.0,
        )
        # Plump rounded toe front flattened cleanly flush at Z = 0.000
        part_ellipsoid(
            f"{prefix}_Foot_{side}",
            (lx, -0.030, r_z * 0.72),
            (r_x * 1.04, r_y * 0.78, r_z * 0.86),
            18, 12, mat_foot, bone, arm, col,
            flatten_bottom_z=0.0,
        )


def _belly_oval_fn(center_z, half_w, half_h):
    """Returns a smooth flush rounded-oval belly mask on the lower front of the bean."""
    def _fn(x, y, z, vx, vy, vz):
        if vy >= -0.20:
            return -1.0
        d = (x / half_w) ** 2 + ((z - center_z) / half_h) ** 2
        return 1.0 - d
    return _fn


# ---------------------------------------------------------------------------
# 1. Kahoot Street Cat (~0.45 m, unified rounded-bean biped)
# ---------------------------------------------------------------------------
def build_kahoot_cat(mats, col, prefix="kahoot_cat"):
    cz, rx, ry, hh = 0.220, 0.148, 0.138, 0.175
    top_r, bot_b = 0.95, 1.08
    head_ctr = (0.0, 0.0, cz)
    head_rad = (rx, ry, hh)
    surf_y_fn = _make_bean_surf_y_fn(cz, rx, ry, hh, top_r, bot_b, face_y_pad=0.0025)

    rx_arm, _ = _bean_radii_at_dz(0.164 - cz, rx, ry, hh, top_r, bot_b)
    rx_col, ry_col = _bean_radii_at_dz(0.166 - cz, rx, ry, hh, top_r, bot_b)

    arm = create_biped_rig(
        name=prefix,
        col=col,
        body_z=cz,
        head_pos=(0.0, 0.0, cz + 0.095),
        arm_pos_l=(rx_arm - 0.022, -0.002, 0.164),
        leg_x=0.064,
        leg_top_z=0.072,
        ear_pos_l=(0.088, -0.004, 0.356),
        tail_pos=(0.0, ry * 0.94, 0.118),
    )

    # Unified upright Kahoot! slate-blue rounded-bean body+head
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b,
        seg_u=40, seg_v=32, mat=mats["cat_slate"], bone="Body", arm=arm, col=col,
    )

    # Razor-smooth white rounded-oval muzzle patch & plump belly oval
    _part_bean_patch(
        f"{prefix}_MuzzlePatch", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.214,
        lambda th: (0.056 * math.cos(th), 0.031 * math.sin(th)),
        mats["white"], "Body", arm, col, thickness=0.0042, tuck=0.005,
    )
    _part_bean_patch(
        f"{prefix}_Belly", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.106,
        lambda th: (0.088 * math.cos(th), 0.062 * math.sin(th)),
        mats["white"], "Body", arm, col, thickness=0.0052, tuck=0.006,
    )

    # Bold Kahoot red collar torus wrapping snugly below muzzle + shiny gold bell
    part_ring_torus(
        f"{prefix}_Collar", (0.0, 0.0, 0.166),
        major_rx=rx_col + 0.002, major_ry=ry_col + 0.002,
        minor_r=0.0115, minor_rz=0.013,
        seg_u=36, seg_v=14, mat=mats["accent_red"], bone="Body", arm=arm, col=col,
    )
    bell_y = -(ry_col + 0.018)
    part_ellipsoid(f"{prefix}_BellBail", (0.0, bell_y + 0.006, 0.156), (0.006, 0.006, 0.008), 12, 8, mats["gold"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_Bell", (0.0, bell_y, 0.140), (0.019, 0.018, 0.018), 20, 14, mats["gold"], "Body", arm, col)
    part_ring_torus(
        f"{prefix}_BellBand", (0.0, bell_y, 0.140),
        major_rx=0.0185, major_ry=0.0175, minor_r=0.0020, minor_rz=0.0020,
        seg_u=24, seg_v=8, mat=mats["gold"], bone="Body", arm=arm, col=col,
    )
    part_ellipsoid(f"{prefix}_BellSlit", (0.0, bell_y - 0.017, 0.133), (0.005, 0.003, 0.005), 10, 8, mats["charcoal"], "Body", arm, col)

    # Crisp rounded-triangle cupped cat ears nested deeply into top (~0.45 m total)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_cupped_ear(
            f"{prefix}_Ear_{side}",
            base_pos=(sx * 0.088, -0.004, 0.348),
            tip_pos=(sx * 0.120, -0.004, 0.450),
            width=0.086, depth=0.040,
            mat_outer=mats["cat_slate"], mat_inner=mats["ear_warm"],
            bone=f"Ear.{side}", arm=arm, col=col, roundness=0.46,
        )

    # Cute stubby cat_slate arms with white paw tips + stubby white-tipped feet (Z=0.0)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _add_stubby_arm(
            prefix, side, sx, rx_arm, 0.164,
            mats["cat_slate"], mats["white"], arm, col,
            reach_out=0.046, drop_z=0.056, base_r=0.036, tip_r=0.028,
        )
    _add_stubby_feet(prefix, 0.064, mats["white"], arm, col, r_x=0.039, r_y=0.050, r_z=0.031)

    # Sleek curved lofted tail (cat_slate + white tip)
    tail_pts = [
        (0.0, ry * 0.84, 0.114, 0.028),
        (0.0, ry + 0.060, 0.132, 0.026),
        (0.0, ry + 0.084, 0.198, 0.024),
        (0.0, ry + 0.066, 0.268, 0.022),
    ]
    part_lofted_tube(f"{prefix}_Tail", tail_pts, segs=16, mat=mats["cat_slate"], bone="Tail", arm=arm, col=col, subdiv=4)
    part_lofted_tube(
        f"{prefix}_TailTip",
        [(0.0, ry + 0.066, 0.262, 0.0225), (0.0, ry + 0.080, 0.304, 0.020)],
        segs=16, mat=mats["white"], bone="Tail", arm=arm, col=col, subdiv=3,
    )

    # Iconic clean Kahoot! eyes, nose & happy closed smile locked to Body
    add_kahoot_eyes(
        prefix, arm, col, mats, head_ctr, head_rad,
        eye_sep=0.35, eye_z_off=0.28, eye_scale=1.05,
        mouth_style="smile", smile_width=0.15, smile_curve=0.025,
        eye_bone="Body", surf_y_fn=surf_y_fn,
    )

    animate_biped(arm, sit_drop=0.036)
    return arm


# ---------------------------------------------------------------------------
# 2. Kahoot Shiba Mascot (~0.45 m, unified rounded-bean biped)
# ---------------------------------------------------------------------------
def build_kahoot_shiba(mats, col, prefix="kahoot_shiba"):
    cz, rx, ry, hh = 0.220, 0.152, 0.142, 0.174
    top_r, bot_b = 0.95, 1.09
    head_ctr = (0.0, 0.0, cz)
    head_rad = (rx, ry, hh)
    surf_y_fn = _make_bean_surf_y_fn(cz, rx, ry, hh, top_r, bot_b, face_y_pad=0.0025)

    rx_arm, _ = _bean_radii_at_dz(0.162 - cz, rx, ry, hh, top_r, bot_b)
    rx_col, ry_col = _bean_radii_at_dz(0.166 - cz, rx, ry, hh, top_r, bot_b)

    arm = create_biped_rig(
        name=prefix,
        col=col,
        body_z=cz,
        head_pos=(0.0, 0.0, cz + 0.095),
        arm_pos_l=(rx_arm - 0.022, -0.002, 0.162),
        leg_x=0.066,
        leg_top_z=0.072,
        ear_pos_l=(0.092, -0.004, 0.356),
        tail_pos=(0.0, ry * 0.94, 0.132),
    )

    # Unified upright Kahoot! warm golden-amber rounded-bean body+head
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b,
        seg_u=40, seg_v=32, mat=mats["shiba_amber"], bone="Body", arm=arm, col=col,
    )

    # Clean smooth flush cream lower-face mask (zero protruding cheek balls!)
    def _shiba_contour(th):
        ct, st = math.cos(th), math.sin(th)
        dx = 0.118 * ct
        if st >= 0.0:
            # Gentle rounded-W brow dip curving smoothly under the eyes
            cheek = 0.012 * (ct * ct)
            center_dip = 0.008 * math.exp(-((abs(ct) - 0.42) / 0.22) ** 2)
            dz = (0.038 + cheek - center_dip) * st
        else:
            dz = 0.038 * st
        return dx, dz

    _part_bean_patch(
        f"{prefix}_FaceMask", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.208, _shiba_contour,
        mats["cream"], "Body", arm, col, thickness=0.0044, tuck=0.006,
    )

    # Cozy smooth cream belly oval
    _part_bean_patch(
        f"{prefix}_Belly", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.106,
        lambda th: (0.092 * math.cos(th), 0.062 * math.sin(th)),
        mats["cream"], "Body", arm, col, thickness=0.0052, tuck=0.006,
    )

    # Crisp Kahoot teal collar torus hugging below the face mask
    part_ring_torus(
        f"{prefix}_Collar", (0.0, 0.0, 0.166),
        major_rx=rx_col + 0.002, major_ry=ry_col + 0.002,
        minor_r=0.0115, minor_rz=0.013,
        seg_u=36, seg_v=14, mat=mats["accent_teal"], bone="Body", arm=arm, col=col,
    )

    # Crisp rounded-triangle Shiba ears (cream inner, nested deeply, ~0.452 m)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_cupped_ear(
            f"{prefix}_Ear_{side}",
            base_pos=(sx * 0.092, -0.004, 0.348),
            tip_pos=(sx * 0.124, -0.006, 0.452),
            width=0.088, depth=0.042,
            mat_outer=mats["shiba_amber"], mat_inner=mats["cream"],
            bone=f"Ear.{side}", arm=arm, col=col, roundness=0.42,
        )

    # Cute stubby shiba_amber arms with cream tips + cream-tipped feet (Z=0.0)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _add_stubby_arm(
            prefix, side, sx, rx_arm, 0.162,
            mats["shiba_amber"], mats["cream"], arm, col,
            reach_out=0.046, drop_z=0.056, base_r=0.038, tip_r=0.030,
        )
    _add_stubby_feet(prefix, 0.066, mats["cream"], arm, col, r_x=0.041, r_y=0.052, r_z=0.032)

    # Thick cute curled donut tail (shiba_amber + cream tip)
    tail_pts = [
        (0.0, ry * 0.84, 0.128, 0.036),
        (0.0, ry + 0.066, 0.156, 0.042),
        (0.0, ry + 0.088, 0.218, 0.042),
        (0.0, ry + 0.054, 0.268, 0.038),
        (0.0, ry + 0.010, 0.260, 0.033),
    ]
    part_lofted_tube(f"{prefix}_Tail", tail_pts, segs=18, mat=mats["shiba_amber"], bone="Tail", arm=arm, col=col, subdiv=4)
    part_lofted_tube(
        f"{prefix}_TailTip",
        [(0.0, ry + 0.016, 0.262, 0.033), (0.0, ry - 0.018, 0.232, 0.025)],
        segs=16, mat=mats["cream"], bone="Tail", arm=arm, col=col, subdiv=3,
    )

    # Iconic clean Kahoot! eyes, nose & joyful smile locked to Body
    add_kahoot_eyes(
        prefix, arm, col, mats, head_ctr, head_rad,
        eye_sep=0.35, eye_z_off=0.28, eye_scale=1.05,
        mouth_style="smile", smile_width=0.16, smile_curve=0.028,
        eye_bone="Body", surf_y_fn=surf_y_fn,
    )

    animate_biped(arm, sit_drop=0.036)
    return arm


# ---------------------------------------------------------------------------
# 3. Kahoot Kitsune Fox (~0.47 m, unified rounded-bean biped)
# ---------------------------------------------------------------------------
def build_kahoot_fox(mats, col, prefix="kahoot_fox"):
    cz, rx, ry, hh = 0.224, 0.146, 0.138, 0.176
    top_r, bot_b = 0.94, 1.07
    head_ctr = (0.0, 0.0, cz)
    head_rad = (rx, ry, hh)
    surf_y_fn = _make_bean_surf_y_fn(cz, rx, ry, hh, top_r, bot_b, face_y_pad=0.0025)

    rx_arm, _ = _bean_radii_at_dz(0.166 - cz, rx, ry, hh, top_r, bot_b)

    arm = create_biped_rig(
        name=prefix,
        col=col,
        body_z=cz,
        head_pos=(0.0, 0.0, cz + 0.095),
        arm_pos_l=(rx_arm - 0.022, -0.002, 0.166),
        leg_x=0.064,
        leg_top_z=0.072,
        ear_pos_l=(0.086, -0.004, 0.362),
        tail_pos=(0.0, ry * 0.94, 0.118),
    )

    # Unified upright Kahoot! vivid tangerine rounded-bean body+head
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b,
        seg_u=40, seg_v=32, mat=mats["fox_orange"], bone="Body", arm=arm, col=col,
    )

    # Clean flush cream cheek-flare face mask (sweeping gracefully under eyes)
    def _fox_mask(x, y, z, vx, vy, vz):
        if vy >= -0.10:
            return -1.0
        ax = abs(x) / rx
        top_z = 0.242 - 0.016 * math.exp(-((ax - 0.34) / 0.18) ** 2) + 0.010 * math.exp(-(ax / 0.16) ** 2)
        if ax > 0.50:
            # Iconic swept cheek flare curving gently upward at sides
            top_z += 0.036 * min(1.0, (ax - 0.50) / 0.42) ** 1.3
        bot_z = 0.178 + 0.022 * (ax ** 1.6)
        vert = min(top_z - z, z - bot_z) / 0.060
        side = (-vy - 0.10) / 0.28
        return min(vert, side)

    def _fox_contour(th):
        ct, st = math.cos(th), math.sin(th)
        dx = 0.124 * ct
        if st >= 0.0:
            flare = 0.022 * (ct * ct) ** 1.4
            center_dip = 0.010 * math.exp(-((abs(ct) - 0.42) / 0.22) ** 2)
            dz = (0.036 + flare - center_dip) * st
        else:
            dz = 0.036 * st
        return dx, dz

    _part_bean_patch(
        f"{prefix}_FaceMask", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.212, _fox_contour,
        mats["cream"], "Body", arm, col, thickness=0.0044, tuck=0.006,
    )

    # Cozy smooth cream belly oval
    _part_bean_patch(
        f"{prefix}_Belly", cz, rx, ry, hh, top_r, bot_b,
        0.0, 0.104,
        lambda th: (0.088 * math.cos(th), 0.060 * math.sin(th)),
        mats["cream"], "Body", arm, col, thickness=0.0052, tuck=0.006,
    )

    # Tall iconic cupped fox ears (cream inner) with crisp charcoal dipped ear tips (~0.472 m)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        e_base = (sx * 0.086, -0.004, 0.352)
        e_tip = (sx * 0.126, -0.004, 0.472)
        part_cupped_ear(
            f"{prefix}_Ear_{side}",
            base_pos=e_base, tip_pos=e_tip,
            width=0.086, depth=0.040,
            mat_outer=mats["fox_orange"], mat_inner=mats["cream"],
            bone=f"Ear.{side}", arm=arm, col=col, roundness=0.34,
        )
        _part_ear_tip_cap(
            f"{prefix}_EarTip_{side}",
            base_pos=e_base, tip_pos=e_tip,
            width=0.086, depth=0.040,
            mat=mats["charcoal"], bone=f"Ear.{side}", arm=arm, col=col,
            roundness=0.34, cut_frac=0.66,
        )

    # Cute dark charcoal stubby arms & stubby feet (Z=0.0)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _add_stubby_arm(
            prefix, side, sx, rx_arm, 0.166,
            mats["charcoal"], None, arm, col,
            reach_out=0.046, drop_z=0.056, base_r=0.036, tip_r=0.028,
        )
    _add_stubby_feet(prefix, 0.064, mats["charcoal"], arm, col, r_x=0.039, r_y=0.050, r_z=0.031)

    # Big iconic plush sweeping lofted fox tail (fox_orange + crisp cream tip)
    tail_pts = [
        (0.0, ry * 0.84, 0.114, 0.032),
        (0.0, ry + 0.064, 0.144, 0.056),
        (0.0, ry + 0.124, 0.204, 0.066),
        (0.0, ry + 0.158, 0.258, 0.054),
    ]
    part_lofted_tube(f"{prefix}_Tail", tail_pts, segs=20, mat=mats["fox_orange"], bone="Tail", arm=arm, col=col, subdiv=4)
    tip_pts = [
        (0.0, ry + 0.148, 0.246, 0.055),
        (0.0, ry + 0.188, 0.286, 0.038),
        (0.0, ry + 0.214, 0.304, 0.015),
    ]
    part_lofted_tube(f"{prefix}_TailTip", tip_pts, segs=20, mat=mats["cream"], bone="Tail", arm=arm, col=col, subdiv=4)

    # Iconic clean Kahoot! eyes, nose & playful smirk locked to Body
    add_kahoot_eyes(
        prefix, arm, col, mats, head_ctr, head_rad,
        eye_sep=0.35, eye_z_off=0.28, eye_scale=1.04,
        mouth_style="smirk", smile_width=0.16, smile_curve=0.026,
        eye_bone="Body", surf_y_fn=surf_y_fn,
    )

    animate_biped(arm, sit_drop=0.036)
    return arm


# ---------------------------------------------------------------------------
# 4. Kahoot Vinyl Panda (~0.46 m, unified rounded-bean biped)
# ---------------------------------------------------------------------------
def build_kahoot_panda(mats, col, prefix="kahoot_panda"):
    cz, rx, ry, hh = 0.222, 0.154, 0.142, 0.176
    top_r, bot_b = 0.96, 1.08
    head_ctr = (0.0, 0.0, cz)
    head_rad = (rx, ry, hh)
    # Slight extra pad clears flush charcoal eye patches cleanly with zero z-fighting
    surf_y_fn = _make_bean_surf_y_fn(cz, rx, ry, hh, top_r, bot_b, face_y_pad=0.0046)

    rx_arm, _ = _bean_radii_at_dz(0.166 - cz, rx, ry, hh, top_r, bot_b)

    arm = create_biped_rig(
        name=prefix,
        col=col,
        body_z=cz,
        head_pos=(0.0, 0.0, cz + 0.095),
        arm_pos_l=(rx_arm - 0.022, -0.002, 0.166),
        leg_x=0.066,
        leg_top_z=0.072,
        ear_pos_l=(0.104, -0.004, 0.362),
        tail_pos=(0.0, ry * 0.94, 0.106),
    )

    # Unified upright Kahoot! crisp white rounded-bean body+head
    part_kahoot_bean(
        f"{prefix}_Bean", cz, rx, ry, hh,
        top_round=top_r, bot_bulge=bot_b,
        seg_u=40, seg_v=32, mat=mats["white"], bone="Body", arm=arm, col=col,
    )

    # Clean smooth charcoal chest/shoulder band wrapping snugly behind stubby arms
    def _panda_band(x, y, z, vx, vy, vz):
        ax = abs(x) / rx
        # Gentle dip in front below mouth (mouth ~0.211) and smooth wrap around back
        front_w = max(0.0, -vy)
        top_z = 0.194 - 0.016 * front_w * (1.0 - min(1.0, ax * 1.15))
        bot_z = 0.128 + 0.008 * front_w * (1.0 - min(1.0, ax * 1.15))
        return min(top_z - z, z - bot_z) / 0.045

    # Smooth continuous charcoal chest/shoulder band (zero stair-steps!)
    rx_b, ry_b = _bean_radii_at_dz(0.162 - cz, rx, ry, hh, top_r, bot_b)
    part_ring_torus(
        f"{prefix}_ChestBand", (0.0, 0.0, 0.162),
        major_rx=rx_b - 0.010, major_ry=ry_b - 0.010,
        minor_r=0.016, minor_rz=0.036,
        seg_u=44, seg_v=18, mat=mats["charcoal"], bone="Body", arm=arm, col=col,
    )

    # Two razor-smooth tilted charcoal oval eye patches flush on the face
    eye_sep = 0.36
    eye_z_off = 0.28
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * rx * eye_sep
        ez = cz + hh * eye_z_off
        ang = sx * 0.26
        ca, sa = math.cos(ang), math.sin(ang)

        def _patch_contour(th, _ca=ca, _sa=sa):
            lx = 0.035 * math.cos(th)
            lz = 0.042 * math.sin(th)
            return lx * _ca - lz * _sa, lx * _sa + lz * _ca

        _part_bean_patch(
            f"{prefix}_EyePatch_{side}", cz, rx, ry, hh, top_r, bot_b,
            ex, ez, _patch_contour, mats["charcoal"], "Body", arm, col,
            thickness=0.0036, tuck=0.005, seg_r=8, seg_a=44,
        )

    # Round cupped charcoal panda ears nested deeply into top (~0.460 m)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        part_cupped_ear(
            f"{prefix}_Ear_{side}",
            base_pos=(sx * 0.102, -0.004, 0.354),
            tip_pos=(sx * 0.128, -0.004, 0.460),
            width=0.092, depth=0.044,
            mat_outer=mats["charcoal"], mat_inner=mats["charcoal"],
            bone=f"Ear.{side}", arm=arm, col=col, roundness=0.92,
        )

    # Cute charcoal stubby arms & stubby feet (Z=0.0)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _add_stubby_arm(
            prefix, side, sx, rx_arm, 0.166,
            mats["charcoal"], None, arm, col,
            reach_out=0.046, drop_z=0.056, base_r=0.038, tip_r=0.030,
        )
    _add_stubby_feet(prefix, 0.066, mats["charcoal"], arm, col, r_x=0.041, r_y=0.052, r_z=0.032)

    # Cute tiny round white stub tail
    part_ellipsoid(
        f"{prefix}_Tail",
        (0.0, ry * 0.96, 0.106),
        (0.034, 0.032, 0.032),
        18, 12, mats["white"], "Tail", arm, col,
    )

    # Iconic clean Kahoot! eyes with thin clean light rim inside charcoal eye patches
    add_kahoot_eyes(
        prefix, arm, col, mats, head_ctr, head_rad,
        light_rim=True, eye_sep=eye_sep, eye_z_off=eye_z_off, eye_scale=1.06,
        mouth_style="smile", smile_width=0.15, smile_curve=0.025,
        eye_bone="Body", surf_y_fn=surf_y_fn,
    )

    animate_biped(arm, sit_drop=0.036)
    return arm


LAND_BUILDERS = {
    "kahoot_cat": build_kahoot_cat,
    "kahoot_shiba": build_kahoot_shiba,
    "kahoot_fox": build_kahoot_fox,
    "kahoot_panda": build_kahoot_panda,
}
