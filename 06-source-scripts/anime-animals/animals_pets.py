"""
Cute Anime Pet Animals (3 rigs):
  - anime_cat   : Cute Anime Kitten (Calico cream/orange, red collar + gold bell, emerald eyes)
  - anime_shiba : Cute Anime Shiba Puppy (Golden/cream markings, maro eyebrows, blue collar + bandana, cinnamon-roll tail)
  - anime_bunny : Cute Anime Chibi Bunny (Snow-white pear body, pink tummy, tall bouncy ears w/ floppy R tip, cotton tail)

All animals face -Y, centered at X = 0, lowest paw/foot sole flush at Z = 0.000 in Idle,
100% bone-weighted, smooth shaded, zero empty materials.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Euler

from animal_core import (
    part_ellipsoid,
    part_capsule,
    part_cone,
    add_anime_face,
    create_quadruped_rig,
    create_biped_rig,
    animate_quadruped,
    animate_biped,
)


PETS_SPECS = [
    {
        "id": "anime_cat",
        "name": "Cute Anime Kitten",
        "nameKm": "ឆ្មាតូច",
        "category": "pets",
        "heightM": 0.43,
    },
    {
        "id": "anime_shiba",
        "name": "Cute Anime Shiba Puppy",
        "nameKm": "ឆ្កែស៊ីបា",
        "category": "pets",
        "heightM": 0.46,
    },
    {
        "id": "anime_bunny",
        "name": "Cute Anime Chibi Bunny",
        "nameKm": "ទន្សាយតូច",
        "category": "pets",
        "heightM": 0.56,
    },
]


# ---------------------------------------------------------------------------
# Local Mesh Helpers (same bone-binding & material contract as animal_core)
# ---------------------------------------------------------------------------
def _finish_local_mesh(name, bm, mat, bone, arm, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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


def _part_torus(name, center, major_r, minor_r, maj_segs, min_segs, mat, bone, arm, col,
                rot_xyz=(0.0, 0.0, 0.0), scale_xyz=(1.0, 1.0, 1.0)):
    bm = bmesh.new()
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center)
    rings = []
    for i in range(maj_segs):
        theta = 2.0 * math.pi * i / maj_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(min_segs):
            phi = 2.0 * math.pi * j / min_segs
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            p = Vector((r * ct * scale_xyz[0], r * st * scale_xyz[1], minor_r * sp * scale_xyz[2]))
            ring.append(bm.verts.new(rot_m @ p + ctr))
        rings.append(ring)
    for i in range(maj_segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % maj_segs]
        for j in range(min_segs):
            jn = (j + 1) % min_segs
            bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    return _finish_local_mesh(name, bm, mat, bone, arm, col)


def _part_bandana(name, top_center, width, height, thickness, mat, bone, arm, col, tilt_x=0.16):
    """Cute rounded-tip triangular front bandana hanging from neck collar."""
    bm = bmesh.new()
    hw = width * 0.5
    ht = thickness * 0.5
    tip_w = width * 0.12
    profile = [
        (-hw, 0.0, 0.0),
        (hw, 0.0, 0.0),
        (tip_w, -height * 0.10, -height),
        (-tip_w, -height * 0.10, -height),
    ]
    front_vs = [bm.verts.new(Vector((x, y - ht, z))) for (x, y, z) in profile]
    back_vs = [bm.verts.new(Vector((x, y + ht, z))) for (x, y, z) in profile]
    bm.faces.new(front_vs)
    bm.faces.new(list(reversed(back_vs)))
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front_vs[i], back_vs[i], back_vs[j], front_vs[j]))
    bmesh.ops.bevel(
        bm, geom=list(bm.edges), offset=min(thickness * 0.35, 0.005),
        segments=2, profile=0.5, affect='EDGES', clamp_overlap=True,
    )
    rot_m = Euler((tilt_x, 0.0, 0.0), 'XYZ').to_matrix().to_4x4()
    ctr = Vector(top_center)
    for v in bm.verts:
        v.co = rot_m @ v.co + ctr
    return _finish_local_mesh(name, bm, mat, bone, arm, col)


# ---------------------------------------------------------------------------
# 1. Cute Anime Kitten (Calico)
# ---------------------------------------------------------------------------
def build_anime_cat(mats, col, prefix="AnimeCat"):
    leg_xy = {
        "FL": (0.056, -0.052),
        "FR": (-0.056, -0.052),
        "BL": (0.060, 0.082),
        "BR": (-0.060, 0.082),
    }
    head_ctr = (0.0, -0.105, 0.275)
    head_radii = (0.125, 0.114, 0.108)

    arm = create_quadruped_rig(
        prefix, col,
        body_z=0.155,
        head_pos=(0.0, -0.105, 0.240),
        leg_xy=leg_xy,
        leg_top_z=0.112,
        ear_pos_l=(0.068, -0.102, 0.348),
        tail_pos=(0.0, 0.128, 0.165),
    )

    # Plump cozy cream body + belly fluff
    part_ellipsoid(f"{prefix}_Body", (0.0, 0.020, 0.155), (0.102, 0.132, 0.094), 24, 18, mats["fur_cream"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_Chest", (0.0, -0.062, 0.148), (0.086, 0.078, 0.078), 20, 14, mats["fur_cream"], "Body", arm, col)

    # Calico orange patches on back and rump
    part_ellipsoid(f"{prefix}_PatchBack", (0.032, 0.040, 0.200), (0.082, 0.088, 0.054), 18, 12, mats["fur_orange"], "Body", arm, col, rot_xyz=(0.0, 0.28, -0.12))
    part_ellipsoid(f"{prefix}_PatchRump", (-0.042, 0.098, 0.175), (0.062, 0.056, 0.050), 16, 12, mats["fur_orange"], "Body", arm, col, rot_xyz=(0.15, -0.25, 0.10))

    # Big round chibi head + soft cheek fluff
    part_ellipsoid(f"{prefix}_Head", head_ctr, head_radii, 28, 22, mats["fur_cream"], "Head", arm, col)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(f"{prefix}_CheekFluff_{tag}", (sx * 0.096, -0.118, 0.238), (0.046, 0.050, 0.040), 16, 12, mats["fur_cream"], "Head", arm, col)

    # Calico patches on top/sides of head (kept well above eye line)
    part_ellipsoid(f"{prefix}_PatchHeadL", (0.054, -0.082, 0.338), (0.064, 0.068, 0.048), 18, 12, mats["fur_orange"], "Head", arm, col, rot_xyz=(-0.10, 0.36, 0.0))
    part_ellipsoid(f"{prefix}_PatchHeadR", (-0.072, -0.070, 0.318), (0.046, 0.050, 0.040), 16, 10, mats["fur_orange"], "Head", arm, col, rot_xyz=(0.0, -0.45, 0.0))

    # Pointy plush triangular ears (calico orange L, cream R) with soft pink inner triangles
    for tag, sx, outer_key in [("L", 1.0, "fur_orange"), ("R", -1.0, "fur_cream")]:
        bname = f"Ear.{tag}"
        p0 = (sx * 0.068, -0.102, 0.342)
        p1 = (sx * 0.104, -0.108, 0.422)
        part_cone(f"{prefix}_EarOuter_{tag}", p0, p1, 0.042, 0.011, 14, mats[outer_key], bname, arm, col, scale_xy=(0.95, 0.56))
        part_ellipsoid(f"{prefix}_EarTip_{tag}", p1, (0.012, 0.008, 0.012), 10, 8, mats[outer_key], bname, arm, col)
        # Soft pink inner ear facing -Y
        ip0 = (sx * 0.070, -0.118, 0.350)
        ip1 = (sx * 0.101, -0.118, 0.410)
        part_cone(f"{prefix}_EarInner_{tag}", ip0, ip1, 0.025, 0.005, 12, mats["ear_pink"], bname, arm, col, scale_xy=(0.90, 0.38))

    # Sparkling emerald anime face with `:3` cat smile
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_emerald",
        eye_sep=0.40,
        eye_z_off=0.04,
        eye_scale=1.18,
        nose_mat_key="nose_pink",
        smile_style="cat",
    )

    # Subtle cute whiskers
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_capsule(f"{prefix}_WhiskerUp_{tag}", (sx * 0.095, -0.168, 0.252), (sx * 0.158, -0.145, 0.260), 0.0028, 0.0014, 6, mats["fur_cocoa"], "Head", arm, col)
        part_capsule(f"{prefix}_WhiskerDn_{tag}", (sx * 0.096, -0.168, 0.238), (sx * 0.156, -0.145, 0.232), 0.0028, 0.0014, 6, mats["fur_cocoa"], "Head", arm, col)

    # Red collar + shiny gold bell under chin
    _part_torus(
        f"{prefix}_Collar", (0.0, -0.072, 0.200),
        major_r=0.082, minor_r=0.013, maj_segs=28, min_segs=12,
        mat=mats["collar_red"], bone="Body", arm=arm, col=col,
        rot_xyz=(0.36, 0.0, 0.0), scale_xyz=(1.02, 1.05, 1.0),
    )
    _part_torus(
        f"{prefix}_BellLoop", (0.0, -0.150, 0.172),
        major_r=0.009, minor_r=0.003, maj_segs=14, min_segs=8,
        mat=mats["bell_gold"], bone="Body", arm=arm, col=col,
        rot_xyz=(0.0, math.pi * 0.5, 0.0),
    )
    part_ellipsoid(f"{prefix}_Bell", (0.0, -0.154, 0.154), (0.020, 0.020, 0.019), 18, 14, mats["bell_gold"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_BellSlot", (0.0, -0.171, 0.147), (0.009, 0.004, 0.004), 10, 6, mats["eye_pupil"], "Body", arm, col)

    # 4 stubby cute paws flush at Z = 0.000
    for tag, (lx, ly) in leg_xy.items():
        bname = f"Leg.{tag}"
        leg_mat = mats["fur_orange"] if tag == "BR" else mats["fur_cream"]
        part_capsule(f"{prefix}_Leg_{tag}", (lx, ly, 0.118), (lx, ly, 0.032), 0.032, 0.027, 16, leg_mat, bname, arm, col)
        part_ellipsoid(f"{prefix}_LegJoint_{tag}", (lx, ly, 0.112), (0.035, 0.035, 0.032), 14, 10, leg_mat, bname, arm, col)
        part_ellipsoid(f"{prefix}_Paw_{tag}", (lx, ly - 0.014, 0.024), (0.033, 0.041, 0.027), 16, 12, mats["fur_cream"], bname, arm, col, flatten_bottom_z=0.0)

    # Curving fluffy orange-tipped tail
    tail_pts = [
        ((0.0, 0.128, 0.165), (0.0, 0.176, 0.212), 0.027, 0.025, "fur_cream"),
        ((0.0, 0.176, 0.212), (0.0, 0.208, 0.278), 0.025, 0.024, "fur_cream"),
        ((0.0, 0.208, 0.278), (0.0, 0.194, 0.338), 0.024, 0.025, "fur_orange"),
        ((0.0, 0.194, 0.338), (0.0, 0.164, 0.368), 0.025, 0.022, "fur_orange"),
    ]
    for i, (p0, p1, r0, r1, mkey) in enumerate(tail_pts):
        part_capsule(f"{prefix}_TailSeg{i}", p0, p1, r0, r1, 14, mats[mkey], "Tail", arm, col)
        part_ellipsoid(f"{prefix}_TailJnt{i}", p1, (r1 * 1.02, r1 * 1.02, r1 * 1.02), 12, 10, mats[mkey], "Tail", arm, col)
    part_ellipsoid(f"{prefix}_TailTip", (0.0, 0.158, 0.372), (0.026, 0.028, 0.026), 14, 10, mats["fur_orange"], "Tail", arm, col)

    animate_quadruped(arm, sit_drop=0.055)
    return arm


# ---------------------------------------------------------------------------
# 2. Cute Anime Shiba Puppy
# ---------------------------------------------------------------------------
def build_anime_shiba(mats, col, prefix="AnimeShiba"):
    leg_xy = {
        "FL": (0.062, -0.056),
        "FR": (-0.062, -0.056),
        "BL": (0.066, 0.092),
        "BR": (-0.066, 0.092),
    }
    head_ctr = (0.0, -0.112, 0.298)
    head_radii = (0.132, 0.120, 0.112)

    arm = create_quadruped_rig(
        prefix, col,
        body_z=0.172,
        head_pos=(0.0, -0.112, 0.256),
        leg_xy=leg_xy,
        leg_top_z=0.125,
        ear_pos_l=(0.078, -0.108, 0.378),
        tail_pos=(0.0, 0.148, 0.192),
    )

    # Golden Shiba plump body + cream chest & belly
    part_ellipsoid(f"{prefix}_Body", (0.0, 0.022, 0.172), (0.112, 0.148, 0.102), 24, 18, mats["fur_shiba"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_Chest", (0.0, -0.054, 0.158), (0.096, 0.096, 0.086), 20, 14, mats["fur_cream"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_Belly", (0.0, 0.025, 0.126), (0.088, 0.116, 0.054), 18, 12, mats["fur_cream"], "Body", arm, col)

    # Big round Shiba head + iconic cream muzzle, cheeks & cute oval eyebrows
    part_ellipsoid(f"{prefix}_Head", head_ctr, head_radii, 28, 22, mats["fur_shiba"], "Head", arm, col)
    part_ellipsoid(f"{prefix}_Muzzle", (0.0, -0.190, 0.258), (0.056, 0.042, 0.034), 18, 14, mats["fur_cream"], "Head", arm, col)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(f"{prefix}_CreamCheek_{tag}", (sx * 0.088, -0.146, 0.256), (0.066, 0.056, 0.048), 18, 12, mats["fur_cream"], "Head", arm, col)
        # Signature Shiba "maro" cream oval eyebrows above eyes
        part_ellipsoid(
            f"{prefix}_Brow_{tag}",
            (sx * 0.048, -0.207, 0.354),
            (0.022, 0.014, 0.015), 14, 10,
            mats["fur_cream"], "Head", arm, col,
            rot_xyz=(0.0, -sx * 0.22, 0.0),
        )

    # Perked triangular ears with pink inner lining
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bname = f"Ear.{tag}"
        p0 = (sx * 0.076, -0.106, 0.372)
        p1 = (sx * 0.118, -0.116, 0.452)
        part_cone(f"{prefix}_EarOuter_{tag}", p0, p1, 0.046, 0.012, 14, mats["fur_shiba"], bname, arm, col, scale_xy=(0.92, 0.56))
        part_ellipsoid(f"{prefix}_EarTip_{tag}", p1, (0.013, 0.008, 0.012), 10, 8, mats["fur_shiba"], bname, arm, col)
        ip0 = (sx * 0.078, -0.126, 0.380)
        ip1 = (sx * 0.114, -0.127, 0.438)
        part_cone(f"{prefix}_EarInner_{tag}", ip0, ip1, 0.027, 0.005, 12, mats["ear_pink"], bname, arm, col, scale_xy=(0.88, 0.38))

    # Sparkling brown anime eyes, dark puppy nose, happy `:3` smile
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_brown",
        eye_sep=0.40,
        eye_z_off=0.04,
        eye_scale=1.15,
        nose_mat_key="nose_dark",
        face_y_pad=0.012,
        smile_style="cat",
    )

    # Blue collar + cute triangular front bandana
    _part_torus(
        f"{prefix}_Collar", (0.0, -0.074, 0.212),
        major_r=0.088, minor_r=0.014, maj_segs=28, min_segs=12,
        mat=mats["collar_blue"], bone="Body", arm=arm, col=col,
        rot_xyz=(0.36, 0.0, 0.0), scale_xyz=(1.04, 1.06, 1.0),
    )
    _part_bandana(
        f"{prefix}_Bandana", (0.0, -0.156, 0.190),
        width=0.092, height=0.076, thickness=0.012,
        mat=mats["collar_blue"], bone="Body", arm=arm, col=col,
        tilt_x=0.18,
    )
    part_ellipsoid(f"{prefix}_BandanaKnot", (0.0, -0.164, 0.186), (0.014, 0.010, 0.012), 12, 8, mats["fur_cream"], "Body", arm, col)

    # 4 sturdy cute legs with cream socks & rounded paws flush at Z = 0.000
    for tag, (lx, ly) in leg_xy.items():
        bname = f"Leg.{tag}"
        part_ellipsoid(f"{prefix}_LegJoint_{tag}", (lx, ly, 0.125), (0.040, 0.040, 0.036), 14, 10, mats["fur_shiba"], bname, arm, col)
        part_capsule(f"{prefix}_LegUpper_{tag}", (lx, ly, 0.130), (lx, ly, 0.062), 0.036, 0.032, 16, mats["fur_shiba"], bname, arm, col)
        part_capsule(f"{prefix}_LegSock_{tag}", (lx, ly, 0.070), (lx, ly, 0.025), 0.031, 0.029, 16, mats["fur_cream"], bname, arm, col)
        part_ellipsoid(f"{prefix}_Paw_{tag}", (lx, ly - 0.015, 0.025), (0.034, 0.044, 0.028), 16, 12, mats["fur_cream"], bname, arm, col, flatten_bottom_z=0.0)

    # Iconic cinnamon-roll curled fluffy tail arching over rump with cream tip
    curl_pts = [
        ((0.0, 0.148, 0.192), (0.0, 0.198, 0.244), 0.034, 0.035, "fur_shiba"),
        ((0.0, 0.198, 0.244), (0.0, 0.192, 0.308), 0.035, 0.034, "fur_shiba"),
        ((0.0, 0.192, 0.308), (0.0, 0.138, 0.334), 0.034, 0.033, "fur_shiba"),
        ((0.0, 0.138, 0.334), (0.0, 0.098, 0.300), 0.033, 0.031, "fur_shiba"),
        ((0.0, 0.098, 0.300), (0.0, 0.118, 0.268), 0.031, 0.027, "fur_cream"),
    ]
    for i, (p0, p1, r0, r1, mkey) in enumerate(curl_pts):
        part_capsule(f"{prefix}_TailSeg{i}", p0, p1, r0, r1, 14, mats[mkey], "Tail", arm, col)
        part_ellipsoid(f"{prefix}_TailJnt{i}", p1, (r1 * 1.05, r1 * 1.05, r1 * 1.05), 14, 10, mats[mkey], "Tail", arm, col)
    part_ellipsoid(f"{prefix}_TailTip", (0.0, 0.128, 0.262), (0.031, 0.031, 0.029), 14, 12, mats["fur_cream"], "Tail", arm, col)

    animate_quadruped(arm, sit_drop=0.060)
    return arm


# ---------------------------------------------------------------------------
# 3. Cute Anime Chibi Bunny
# ---------------------------------------------------------------------------
def build_anime_bunny(mats, col, prefix="AnimeBunny"):
    head_ctr = (0.0, -0.015, 0.302)
    head_radii = (0.125, 0.115, 0.110)

    arm = create_biped_rig(
        prefix, col,
        body_z=0.155,
        head_pos=(0.0, -0.012, 0.250),
        arm_pos_l=(0.088, -0.020, 0.205),
        leg_x=0.052,
        leg_top_z=0.092,
        ear_pos_l=(0.056, -0.006, 0.365),
        tail_pos=(0.0, 0.102, 0.116),
    )

    # Snow-white pear-shaped chibi body + soft pink tummy oval
    part_ellipsoid(f"{prefix}_BodyLow", (0.0, 0.005, 0.140), (0.108, 0.104, 0.102), 24, 18, mats["fur_white"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_BodyTop", (0.0, -0.005, 0.195), (0.088, 0.084, 0.068), 22, 16, mats["fur_white"], "Body", arm, col)
    part_ellipsoid(f"{prefix}_Tummy", (0.0, -0.084, 0.142), (0.062, 0.032, 0.066), 18, 14, mats["ear_pink"], "Body", arm, col, rot_xyz=(-0.10, 0.0, 0.0))

    # Big round fluffy head + chubby cheek puffs
    part_ellipsoid(f"{prefix}_Head", head_ctr, head_radii, 28, 22, mats["fur_white"], "Head", arm, col)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        part_ellipsoid(f"{prefix}_Cheek_{tag}", (sx * 0.096, -0.042, 0.268), (0.044, 0.046, 0.038), 16, 12, mats["fur_white"], "Head", arm, col)

    # Tall adorable bouncy bunny ears (~0.22 m tall from base inside head to tip!)
    # Ear.L: perked tall and slightly outward
    part_capsule(f"{prefix}_EarOuter_L", (0.056, -0.005, 0.355), (0.078, -0.012, 0.540), 0.036, 0.025, 16, mats["fur_white"], "Ear.L", arm, col, scale_xy=(0.95, 0.50))
    part_ellipsoid(f"{prefix}_EarTip_L", (0.078, -0.012, 0.540), (0.028, 0.014, 0.024), 14, 10, mats["fur_white"], "Ear.L", arm, col, rot_xyz=(0.0, 0.11, 0.0))
    part_capsule(f"{prefix}_EarInner_L", (0.057, -0.020, 0.372), (0.076, -0.024, 0.526), 0.022, 0.014, 14, mats["ear_pink"], "Ear.L", arm, col, scale_xy=(0.88, 0.32))
    part_ellipsoid(f"{prefix}_EarInnerTip_L", (0.076, -0.024, 0.526), (0.015, 0.006, 0.014), 10, 8, mats["ear_pink"], "Ear.L", arm, col)

    # Ear.R: upright lower half + cute tip bent forward for extra anime charm!
    part_capsule(f"{prefix}_EarBase_R", (-0.056, -0.005, 0.355), (-0.070, -0.010, 0.456), 0.036, 0.030, 16, mats["fur_white"], "Ear.R", arm, col, scale_xy=(0.95, 0.50))
    part_ellipsoid(f"{prefix}_EarBend_R", (-0.070, -0.010, 0.456), (0.030, 0.020, 0.024), 14, 10, mats["fur_white"], "Ear.R", arm, col)
    part_capsule(f"{prefix}_EarTipSeg_R", (-0.070, -0.010, 0.456), (-0.082, -0.086, 0.486), 0.029, 0.024, 16, mats["fur_white"], "Ear.R", arm, col, scale_xy=(0.98, 0.52))
    part_ellipsoid(f"{prefix}_EarTip_R", (-0.082, -0.086, 0.486), (0.027, 0.022, 0.015), 14, 10, mats["fur_white"], "Ear.R", arm, col, rot_xyz=(-0.38, -0.14, 0.0))
    part_capsule(f"{prefix}_EarInnerBase_R", (-0.057, -0.020, 0.372), (-0.068, -0.024, 0.448), 0.022, 0.017, 14, mats["ear_pink"], "Ear.R", arm, col, scale_xy=(0.88, 0.32))
    part_capsule(f"{prefix}_EarInnerTip_R", (-0.068, -0.024, 0.448), (-0.079, -0.078, 0.470), 0.016, 0.013, 12, mats["ear_pink"], "Ear.R", arm, col, scale_xy=(0.88, 0.30))

    # Sparkling blue anime eyes, pink button nose, `:3` smile
    add_anime_face(
        prefix, arm, col, mats,
        head_ctr, head_radii,
        iris_key="iris_blue",
        eye_sep=0.40,
        eye_z_off=0.04,
        eye_scale=1.22,
        nose_mat_key="nose_pink",
        smile_style="cat",
    )

    # Stubby rounded arms
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bname = f"Arm.{tag}"
        p0 = (sx * 0.082, -0.020, 0.205)
        p1 = (sx * 0.118, -0.046, 0.148)
        part_ellipsoid(f"{prefix}_Shoulder_{tag}", p0, (0.032, 0.030, 0.030), 14, 10, mats["fur_white"], bname, arm, col)
        part_capsule(f"{prefix}_Arm_{tag}", p0, p1, 0.030, 0.025, 16, mats["fur_white"], bname, arm, col)
        part_ellipsoid(f"{prefix}_Hand_{tag}", p1, (0.027, 0.029, 0.026), 14, 10, mats["fur_white"], bname, arm, col)

    # Plump bouncy bunny feet flush at Z = 0.000
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        bname = f"Leg.{tag}"
        part_capsule(f"{prefix}_Thigh_{tag}", (sx * 0.052, 0.0, 0.090), (sx * 0.054, -0.002, 0.034), 0.038, 0.032, 16, mats["fur_white"], bname, arm, col)
        part_ellipsoid(
            f"{prefix}_Foot_{tag}",
            (sx * 0.058, -0.032, 0.028),
            (0.040, 0.068, 0.032), 18, 14,
            mats["fur_white"], bname, arm, col,
            rot_xyz=(0.0, 0.0, sx * 0.14),
            flatten_bottom_z=0.0,
        )

    # Fluffy round cotton-puff tail
    part_ellipsoid(f"{prefix}_TailCore", (0.0, 0.115, 0.115), (0.054, 0.052, 0.052), 18, 14, mats["fur_white"], "Tail", arm, col)
    puff_offsets = [
        (0.028, 0.022, 0.018, 0.034),
        (-0.028, 0.022, 0.018, 0.034),
        (0.0, 0.030, -0.020, 0.034),
        (0.0, 0.034, 0.022, 0.032),
    ]
    for i, (dx, dy, dz, r) in enumerate(puff_offsets):
        part_ellipsoid(f"{prefix}_TailPuff{i}", (dx, 0.115 + dy, 0.115 + dz), (r, r * 0.92, r), 14, 10, mats["fur_white"], "Tail", arm, col)

    animate_biped(arm, sit_drop=0.048, is_hopper=True)
    return arm


PETS_BUILDERS = {
    "anime_cat": build_anime_cat,
    "anime_shiba": build_anime_shiba,
    "anime_bunny": build_anime_bunny,
}
