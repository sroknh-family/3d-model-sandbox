"""
Build redesigned chibi cartoon Base 1 (Human) and Base 2 (Cat) + 512x512 studio previews.
Strictly imports cartoon_rig_core (never modifies it).
Outputs:
  - public/avatars/bases/base_human.glb
  - public/avatars/previews/base_human.png
  - public/avatars/bases/base_cat.glb
  - public/avatars/previews/base_cat.png
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import cartoon_rig_core as C


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def clear_armature_mods(obj):
    for m in list(obj.modifiers):
        if m.type == 'ARMATURE':
            obj.modifiers.remove(m)


def ensure_single_armature_mod(obj, arm):
    clear_armature_mods(obj)
    obj.parent = arm
    mod = obj.modifiers.new("Armature", type='ARMATURE')
    mod.object = arm


def assign_rigid_group(obj, bone_name):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')


def head_surface_point(nx, ny, nz, offset=0.0, radii=C.HEAD_RADII, ctr=C.HEAD_CTR):
    """Map normalized sphere direction onto sculpted chibi head surface (+ normal-ish radial offset)."""
    v = Vector((nx, ny, nz))
    if v.length < 1e-6:
        v = Vector((0.0, 0.0, 1.0))
    v.normalize()
    rx, ry, rz = radii
    cx, cy, cz = ctr
    sx = C._cheek_scale_x(v.z)
    sy = 1.0 + (0.04 * math.exp(-((v.z + 0.20) / 0.35) ** 2) if v.y < 0 else 0.0)
    return Vector((
        cx + v.x * (rx * sx + offset),
        cy + v.y * (ry * sy + offset),
        cz + v.z * (rz + offset),
    ))


# ---------------------------------------------------------------------------
# Human Base (Chibi head + separate sculpted anime hair `region_default_hair`)
# ---------------------------------------------------------------------------
def build_human_crown_cap(mat, col):
    """Sculpted fitted hair crown cap wrapping back/top/sides, strictly ABOVE eyes in front."""
    mesh = bpy.data.meshes.new("_hu_hair_cap")
    obj = bpy.data.objects.new("_hu_hair_cap", mesh)
    C.link(obj, col)

    bm = bmesh.new()
    u_seg = 22
    v_seg = 12
    rx, ry, rz = C.HEAD_RADII
    cx, cy, cz = C.HEAD_CTR

    # Build open-bottom hemispherical shell with custom front-to-back hairline contour
    # Using latitude t in [0..1] from hairline rim (0) to crown apex (1)
    rings = []
    for iv in range(v_seg):
        t = iv / float(v_seg - 1)
        if iv == v_seg - 1:
            apex = bm.verts.new((cx, cy + 0.006, cz + rz + 0.024))
            rings.append([apex])
            break
        ring = []
        for iu in range(u_seg):
            ang = (iu / float(u_seg)) * 2.0 * math.pi
            # cos=side (X), sin=front/back (Y, negative is front -Y)
            dx = math.cos(ang)
            dy = math.sin(ang)
            # front_fac: 1 at dead front (dy=-1), 0 at sides/back
            front_fac = max(0.0, min(1.0, (-dy - 0.05) / 0.85))
            side_fac = max(0.0, 1.0 - abs(dy)) ** 1.4
            back_fac = max(0.0, min(1.0, (dy + 0.10) / 0.90))

            # Hairline latitude sin(phi) = nz_min:
            # - Front center strictly ABOVE eyebrows (eyebrows top ~0.948 -> nz >= 0.45 -> z >= 0.963)
            # - Temples dip smoothly near ear tops (nz ~ 0.04)
            # - Back hugs softly down to nape (nz ~ -0.58)
            nz_min = 0.06 * (1.0 - front_fac - back_fac) + 0.44 * front_fac - 0.56 * back_fac
            nz_min += 0.04 * side_fac
            nz_max = 0.985
            nz = nz_min + (nz_max - nz_min) * (t ** 0.85)
            horiz = math.sqrt(max(0.02, 1.0 - nz * nz))
            nx = dx * horiz
            ny = dy * horiz

            # Smooth plump anime hair dome: snug rim (t=0), soft even volume over crown & back
            puff = 0.016 + 0.011 * math.sin(t * math.pi)
            if back_fac > 0.0:
                puff += 0.007 * back_fac * (1.0 - t * 0.35)
            if iv == 0:
                puff = 0.006
            p = head_surface_point(nx, ny, nz, offset=puff)
            p.z += 0.007 * (t ** 1.4)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    # Connect rings
    for iv in range(len(rings) - 2):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(u_seg):
            iun = (iu + 1) % u_seg
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    # Connect top ring to apex
    top_ring = rings[-2]
    apex = rings[-1][0]
    for iu in range(u_seg):
        iun = (iu + 1) % u_seg
        bm.faces.new((top_ring[iu], top_ring[iun], apex))

    # Close bottom rim subtly inward onto skull so cap is watertight and clean from below
    bot_ring = rings[0]
    inner_ring = []
    for v in bot_ring:
        d = v.co - Vector(C.HEAD_CTR)
        inner_ring.append(bm.verts.new(Vector(C.HEAD_CTR) + d * 0.90))
    for iu in range(u_seg):
        iun = (iu + 1) % u_seg
        bm.faces.new((inner_ring[iu], inner_ring[iun], bot_ring[iun], bot_ring[iu]))
    bm.faces.new(list(reversed(inner_ring)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    C.smooth_and_mat(obj, mat)
    return obj


def build_human_default_hair(mats, col, arm):
    """Build swept anime hair/bangs in its OWN object `region_default_hair` bound rigidly to Head."""
    hmat = mats["hair_espresso"]
    parts = [build_human_crown_cap(hmat, col)]

    # Helper to curve a hair strand right over head surface using spherical-ish direction points
    def hair_strand(name, dir_pts, segs=7):
        pts = []
        for nx, ny, nz, off, rx, ry in dir_pts:
            p = head_surface_point(nx, ny, nz, offset=off)
            pts.append((p.x, p.y, p.z, rx, ry))
        return C.make_sculpted_strand(name, pts, segs, hmat, col)

    # Swept front anime bangs — roots tucked smoothly INSIDE crown cap (no bumpy crest!),
    # ALL tips strictly ABOVE eyebrows (eyes z~0.906, brows top z~0.948 -> bang tips z>=0.955 -> nz>=0.40)!
    parts.append(hair_strand("_h_bang_c1", [
        (-0.10, -0.52, 0.84, 0.003, 0.030, 0.010),
        (0.02,  -0.78, 0.65, 0.014, 0.042, 0.014),
        (0.14,  -0.85, 0.50, 0.014, 0.034, 0.012),
        (0.24,  -0.83, 0.41, 0.009, 0.014, 0.007),
    ], segs=8))
    parts.append(hair_strand("_h_bang_c2", [
        (0.04,  -0.50, 0.85, 0.003, 0.028, 0.010),
        (0.24,  -0.75, 0.63, 0.013, 0.038, 0.013),
        (0.40,  -0.76, 0.47, 0.013, 0.030, 0.012),
        (0.50,  -0.71, 0.37, 0.009, 0.012, 0.006),
    ], segs=8))
    parts.append(hair_strand("_h_bang_r1", [
        (-0.16, -0.52, 0.83, 0.003, 0.028, 0.010),
        (-0.32, -0.73, 0.62, 0.013, 0.036, 0.013),
        (-0.46, -0.73, 0.47, 0.013, 0.028, 0.012),
        (-0.56, -0.66, 0.38, 0.009, 0.011, 0.006),
    ], segs=8))
    # Soft parted center swoop right above brows
    parts.append(hair_strand("_h_bang_mid", [
        (-0.18, -0.62, 0.76, 0.004, 0.024, 0.009),
        (-0.10, -0.82, 0.59, 0.015, 0.032, 0.012),
        (-0.01, -0.87, 0.47, 0.015, 0.022, 0.010),
        (0.06,  -0.86, 0.40, 0.009, 0.009, 0.006),
    ], segs=8))

    # Cute side temple framing locks (roots tucked smoothly in cap, framing outside eyes)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        parts.append(hair_strand(f"_h_side_{tag}", [
            (sx * 0.50, -0.44, 0.68, 0.004, 0.024, 0.011),
            (sx * 0.78, -0.34, 0.42, 0.014, 0.030, 0.013),
            (sx * 0.89, -0.25, 0.14, 0.014, 0.025, 0.012),
            (sx * 0.89, -0.20, -0.10, 0.008, 0.010, 0.007),
        ], segs=8))
        # Ear-tucked upper side tuft
        parts.append(hair_strand(f"_h_tuft_{tag}", [
            (sx * 0.62, 0.04, 0.64, 0.004, 0.026, 0.011),
            (sx * 0.88, 0.08, 0.34, 0.015, 0.034, 0.014),
            (sx * 0.92, 0.14, 0.04, 0.014, 0.024, 0.012),
            (sx * 0.86, 0.22, -0.22, 0.007, 0.009, 0.006),
        ], segs=8))

    # Back sculpted nape tufts curving smoothly around rear silhouette
    for i, ang_x in enumerate((-0.46, -0.18, 0.14, 0.44)):
        parts.append(hair_strand(f"_h_back_{i}", [
            (ang_x, 0.60, 0.44, 0.004, 0.030, 0.012),
            (ang_x * 1.05, 0.84, 0.04, 0.016, 0.038, 0.016),
            (ang_x * 0.95, 0.82, -0.34, 0.014, 0.026, 0.013),
            (ang_x * 0.82, 0.72, -0.58, 0.008, 0.011, 0.007),
        ], segs=8))

    # Smooth playful anime crown ahoge swoop
    cx, cy, cz = C.HEAD_CTR
    rz = C.HEAD_RADII[2]
    parts.append(C.make_sculpted_strand(
        "_h_ahoge",
        [
            (cx - 0.012, cy - 0.012, cz + rz + 0.010, 0.018, 0.011),
            (cx + 0.008, cy - 0.016, cz + rz + 0.036, 0.017, 0.011),
            (cx + 0.036, cy - 0.014, cz + rz + 0.052, 0.014, 0.009),
            (cx + 0.068, cy - 0.008, cz + rz + 0.054, 0.009, 0.007),
            (cx + 0.090, cy - 0.002, cz + rz + 0.042, 0.004, 0.003),
        ],
        segs=8, mat=hmat, col=col,
    ))

    hair_obj = C.join_objs(parts, "region_default_hair", col)
    C.bind_rigid(hair_obj, arm, "Head")
    return hair_obj


def build_base_human(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.build_redesigned_body_regions(arm, col, mats["skin"], mats["skin"], belly_mat=None)

    hx, _, hz = C.HEAD_CTR
    head_main = C.sculpt_chibi_head("region_head_main", mats["skin"], col)
    head_parts = [head_main]

    # Cute rounded side ears sitting snugly on the chibi cheeks
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.165
        ey = 0.006
        ez = hz - 0.008
        outer = C.make_sphere(
            f"_hu_ear_{side}",
            (ex, ey, ez),
            (0.025, 0.019, 0.033),
            10, 7, mats["skin"], col,
            rot_xyz=(0.0, sx * -0.18, sx * -0.12),
        )
        inner = C.make_sphere(
            f"_hu_ear_in_{side}",
            (ex + sx * 0.004, ey - 0.012, ez - 0.002),
            (0.013, 0.007, 0.019),
            8, 6, mats["shiba_ear_in"], col,
            rot_xyz=(0.0, sx * -0.18, sx * -0.12),
        )
        head_parts.extend([outer, inner])

    # Soft tiny button nose
    nz = hz - 0.026
    ny = C.face_surface_y(hx, nz) - 0.005
    nose = C.make_sphere(
        "_hu_nose",
        (hx, ny, nz),
        (0.012, 0.013, 0.009),
        8, 6, mats["skin"], col,
    )
    head_parts.append(nose)

    # Expressive anime cartoon face
    face_parts = C.add_expressive_cartoon_face(
        "hu", mats, col, arm, mats["iris_brown"],
        eye_sep=0.33, eye_z=0.04, mouth_style='human', cheek_blush=True,
    )
    for p in face_parts:
        clear_armature_mods(p)

    # Join head + face + ears + nose into region_head, bound rigidly to Head once
    region_head = C.join_objs(head_parts + face_parts, "region_head", col)
    assign_rigid_group(region_head, "Head")
    ensure_single_armature_mod(region_head, arm)

    # CRITICAL: Built-in hair stays in its OWN object `region_default_hair`
    build_human_default_hair(mats, col, arm)

    C.add_shared_animations(arm)
    return arm


# ---------------------------------------------------------------------------
# Cat Base (Chibi head + cheek tufts + cream muzzle + plush ears + curved tail)
# ---------------------------------------------------------------------------
def build_plush_cat_ear(side, sx, mats, col):
    """Build plush rounded-tip cat ear (outer slate + pink inner fold) as a joined pair."""
    # Curved gentle triangular-oval ear profile seated smoothly inside upper crown with plush rounded tip
    outer_pts = [
        (sx * 0.072,  0.006, 0.976, 0.056, 0.032),
        (sx * 0.086,  0.004, 1.012, 0.052, 0.029),
        (sx * 0.102,  0.002, 1.050, 0.043, 0.025),
        (sx * 0.114,  0.001, 1.084, 0.031, 0.020),
        (sx * 0.122,  0.000, 1.106, 0.019, 0.015),
        (sx * 0.125,  0.000, 1.116, 0.009, 0.008),
    ]
    ear_out = C.make_sculpted_strand(f"_ca_ear_out_{side}", outer_pts, 12, mats["cat_slate"], col)

    # Pink recessed inner fold nestled smoothly on the front face of the ear
    inner_pts = [
        (sx * 0.076, -0.021, 0.992, 0.034, 0.011),
        (sx * 0.090, -0.020, 1.024, 0.031, 0.010),
        (sx * 0.104, -0.018, 1.056, 0.023, 0.009),
        (sx * 0.114, -0.015, 1.082, 0.014, 0.007),
        (sx * 0.119, -0.012, 1.095, 0.006, 0.004),
    ]
    ear_in = C.make_sculpted_strand(f"_ca_ear_in_{side}", inner_pts, 10, mats["cat_pink"], col)

    ear_obj = C.join_objs([ear_out, ear_in], f"_ca_ear_{side}", col)
    assign_rigid_group(ear_obj, f"Ear.{side}")
    return ear_obj


def build_cat_tail(mats, col, arm):
    """Build smooth fluffy curved cream-tipped cat tail exiting TAIL_OPENING_CTR cleanly."""
    # Starts at (0, 0.072, 0.445), passes cleanly through TAIL_OPENING_CTR (0, 0.102, 0.448)
    pts_r = [
        (0.000, 0.072, 0.445, 0.031, 0.031),
        (0.000, 0.110, 0.448, 0.030, 0.030),
        (0.000, 0.160, 0.456, 0.029, 0.029),
        (0.000, 0.212, 0.482, 0.030, 0.030),
        (0.000, 0.252, 0.528, 0.032, 0.032),
        (0.000, 0.274, 0.588, 0.034, 0.034),
        (0.000, 0.276, 0.642, 0.033, 0.033),
        (0.000, 0.264, 0.684, 0.025, 0.025),
        (0.000, 0.252, 0.706, 0.012, 0.012),
    ]
    tail = C.make_sculpted_strand("region_tail", pts_r, 10, mats["cat_slate"], col)
    tail.data.materials.append(mats["cat_cream"])

    # Assign cream tip smoothly to the upper curl tip (z >= 0.618)
    for p in tail.data.polygons:
        zc = sum(tail.data.vertices[vi].co.z for vi in p.vertices) / len(p.vertices)
        yc = sum(tail.data.vertices[vi].co.y for vi in p.vertices) / len(p.vertices)
        if zc >= 0.615 or (zc >= 0.600 and yc > 0.270):
            p.material_index = 1
        else:
            p.material_index = 0
        p.use_smooth = True

    # Smooth arc-length skin weights across Tail_01 -> Tail_02 -> Tail_03
    cum = [0.0]
    for i in range(1, len(pts_r)):
        p0 = Vector(pts_r[i - 1][:3])
        p1 = Vector(pts_r[i][:3])
        cum.append(cum[-1] + (p1 - p0).length)
    total_len = cum[-1]

    def tail_weight(co):
        # Project vertex to nearest centerline segment for smooth blend
        best_s = 0.0
        best_d2 = 1e9
        for i in range(len(pts_r) - 1):
            a = Vector(pts_r[i][:3])
            b = Vector(pts_r[i + 1][:3])
            ab = b - a
            denom = ab.length_squared
            t = max(0.0, min(1.0, (co - a).dot(ab) / denom)) if denom > 1e-8 else 0.0
            proj = a + ab * t
            d2 = (co - proj).length_squared
            if d2 < best_d2:
                best_d2 = d2
                best_s = cum[i] + t * (cum[i + 1] - cum[i])
        u = best_s / max(total_len, 1e-6)
        if u < 0.25:
            return {"Tail_01": 1.0}
        if u < 0.55:
            t = C.smoothstep(0.25, 0.55, u)
            return {"Tail_01": 1.0 - t, "Tail_02": t}
        if u < 0.80:
            t = C.smoothstep(0.55, 0.80, u)
            return {"Tail_02": 1.0 - t, "Tail_03": t}
        return {"Tail_03": 1.0}

    C.bind_multi(tail, arm, tail_weight)
    return tail


def build_base_cat(mats, col):
    arm = C.create_shared_rig("SharedRig", col)
    C.build_redesigned_body_regions(arm, col, mats["cat_slate"], mats["cat_cream"], belly_mat=mats["cat_cream"])

    hx, _, hz = C.HEAD_CTR
    rz = C.HEAD_RADII[2]
    head_main = C.sculpt_chibi_head("region_head_main", mats["cat_slate"], col)
    head_parts = [head_main]

    # Fluffy sculpted side cheek tufts peeking gently left/right for adorable Animal Crossing charm!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        # Upper cheek tuft
        head_parts.append(C.make_sculpted_strand(
            f"_ca_tuft_u_{side}",
            [
                (sx * 0.132, -0.006, 0.896, 0.030, 0.020),
                (sx * 0.168, -0.004, 0.892, 0.024, 0.016),
                (sx * 0.194,  0.000, 0.884, 0.015, 0.010),
                (sx * 0.208,  0.003, 0.878, 0.006, 0.005),
            ],
            segs=9, mat=mats["cat_slate"], col=col,
        ))
        # Lower cheek tuft
        head_parts.append(C.make_sculpted_strand(
            f"_ca_tuft_l_{side}",
            [
                (sx * 0.128, -0.008, 0.868, 0.028, 0.018),
                (sx * 0.164, -0.006, 0.860, 0.021, 0.014),
                (sx * 0.188, -0.002, 0.850, 0.012, 0.009),
                (sx * 0.198,  0.001, 0.844, 0.005, 0.004),
            ],
            segs=9, mat=mats["cat_slate"], col=col,
        ))

    # Cream muzzle kept flush with face_surface_y so the :3 smile sits 100% crisp in front!
    muzzle_z = hz - rz * 0.31
    muzzle_sy = C.face_surface_y(hx, muzzle_z)
    # Center placed so front surface lands at muzzle_sy - 0.0005 (smile sits at ~muzzle_sy - 0.004!)
    muzzle_ry = 0.032
    muzzle_cy = (muzzle_sy - 0.0005) + muzzle_ry
    head_parts.append(C.make_sphere(
        "_ca_muzzle",
        (hx, muzzle_cy, muzzle_z),
        (0.064, muzzle_ry, 0.034),
        14, 9, mats["cat_cream"], col,
    ))

    # Cute pink rounded-triangle nose sitting proudly above the :3 smile
    nose_z = hz - rz * 0.19
    nose_y = C.face_surface_y(hx, nose_z) - 0.007
    mesh_n = bpy.data.meshes.new("_ca_nose")
    nose_obj = bpy.data.objects.new("_ca_nose", mesh_n)
    C.link(nose_obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=3, radius1=0.014, radius2=0.008, depth=0.011)
    # Rotate so wide flat edge is at TOP (+Z), soft tip at bottom (-Z), axis facing forward (-Y)
    rot_m = Euler((math.pi * 0.5, math.pi, 0.0), 'XYZ').to_matrix().to_4x4()
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0028, segments=2, affect='EDGES', clamp_overlap=True)
    for v in bm.verts:
        p = rot_m @ v.co
        v.co = Vector((hx + p.x * 1.15, nose_y + p.y * 0.75, nose_z + p.z * 0.90))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_n)
    bm.free()
    C.smooth_and_mat(nose_obj, mats["cat_pink"])
    head_parts.append(nose_obj)

    # Expressive teal-iris cartoon face with :3 mouth & blush
    face_parts = C.add_expressive_cartoon_face(
        "ca", mats, col, arm, mats["iris_teal"],
        eye_sep=0.34, eye_z=0.06, mouth_style='animal', cheek_blush=True,
    )
    for p in face_parts:
        clear_armature_mods(p)

    # Assign Head group to head_main, tufts, muzzle, nose
    for p in head_parts:
        assign_rigid_group(p, "Head")

    # Plush rounded-tip cat ears weighted to Ear.L / Ear.R
    ear_l = build_plush_cat_ear("L", 1.0, mats, col)
    ear_r = build_plush_cat_ear("R", -1.0, mats, col)

    # Join all into region_head (preserving Head / Ear.L / Ear.R vertex groups!)
    region_head = C.join_objs(head_parts + face_parts + [ear_l, ear_r], "region_head", col)
    ensure_single_armature_mod(region_head, arm)

    # Smooth fluffy curved cream-tipped tail weighted across Tail_01..03
    build_cat_tail(mats, col, arm)

    C.add_shared_animations(arm)
    return arm


# ---------------------------------------------------------------------------
# Rendering & Orchestration
# ---------------------------------------------------------------------------
def render_preview(arm, out_png, res=512):
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    cam = C.setup_studio()
    C.point_cam(cam, (0.42, -2.25, 0.80), (0.0, 0.0, 0.56))
    C.set_clip_frame(arm, "idle", 1)
    scene = bpy.context.scene
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] {out_png} ({os.path.getsize(out_png):,} bytes)")


def verify_rig_and_groups(arm, label, expect_default_hair=False, expect_ears=False, expect_tail=False):
    col_objs = list(arm.users_collection[0].objects)
    mesh_objs = [o for o in col_objs if o.type == 'MESH']
    names = sorted(o.name for o in mesh_objs)
    print(f"[CHECK] {label}: bones={len(arm.data.bones)}, meshes={names}")
    assert len(arm.data.bones) == 22, f"{label}: expected 22 bones"
    rh = bpy.data.objects.get("region_head")
    assert rh is not None, f"{label}: missing region_head"
    assert len([m for m in rh.modifiers if m.type == 'ARMATURE']) == 1, f"{label}: duplicate Armature modifier on region_head"
    vgroups = {vg.name for vg in rh.vertex_groups}
    assert "Head" in vgroups, f"{label}: region_head missing Head group"
    if expect_ears:
        assert "Ear.L" in vgroups and "Ear.R" in vgroups, f"{label}: region_head missing Ear.L/Ear.R groups ({vgroups})"
    if expect_default_hair:
        dh = bpy.data.objects.get("region_default_hair")
        assert dh is not None, f"{label}: missing separate region_default_hair"
        assert {vg.name for vg in dh.vertex_groups} == {"Head"}, f"{label}: region_default_hair not rigidly bound to Head"
    if expect_tail:
        tl = bpy.data.objects.get("region_tail")
        assert tl is not None, f"{label}: missing region_tail"
        tvg = {vg.name for vg in tl.vertex_groups}
        assert {"Tail_01", "Tail_02", "Tail_03"}.issubset(tvg), f"{label}: tail missing groups ({tvg})"


def build_and_export(name, builder_fn, glb_path, png_path, **checks):
    reset_scene()
    col = C.get_col(name)
    mats = C.build_cartoon_materials()
    arm = builder_fn(mats, col)
    verify_rig_and_groups(arm, name, **checks)
    # Export cleanly BEFORE setting studio/preview frame
    C.export_glb(col, glb_path, with_animations=True)
    render_preview(arm, png_path, res=512)
    sz = os.path.getsize(glb_path)
    assert sz < 340_000, f"{glb_path} exceeded 340 KB ({sz:,} bytes)"
    return sz


def main():
    hu_glb = os.path.join(C.BASES_DIR, "base_human.glb")
    hu_png = os.path.join(C.PREVIEWS_DIR, "base_human.png")
    ca_glb = os.path.join(C.BASES_DIR, "base_cat.glb")
    ca_png = os.path.join(C.PREVIEWS_DIR, "base_cat.png")

    hu_sz = build_and_export(
        "BaseHuman", build_base_human, hu_glb, hu_png,
        expect_default_hair=True, expect_ears=False, expect_tail=False,
    )
    ca_sz = build_and_export(
        "BaseCat", build_base_cat, ca_glb, ca_png,
        expect_default_hair=False, expect_ears=True, expect_tail=True,
    )

    print(f"\n[DONE] base_human.glb = {hu_sz:,} bytes ({hu_sz/1024:.1f} KB)")
    print(f"[DONE] base_cat.glb   = {ca_sz:,} bytes ({ca_sz/1024:.1f} KB)")


if __name__ == "__main__":
    main()
