"""
Shared Blender 5.1 core for the 12-Animal Cute Anime 3D Rigged & Animated Pack.

Provides:
  - build_anime_animal_materials(): soft velvety plush/anime PBR materials +
    glowing kawaii eye catchlights.
  - Skinned geometry helpers (100% bone-weighted, smooth shaded, zero gaps):
    part_ellipsoid, part_capsule, part_cone, part_box.
  - add_anime_face(): big sparkling anime eyes (iris + pupil + 2 bright white
    catchlights), rosy blush ovals, cute nose, and happy `:3` / curved smile.
  - Quadruped & Biped rig builders (local +X = world +X on all main bones).
  - Blender 5.1 Slotted-Action NLA animation authors for 4 clips per animal:
      * Idle  (frames 1..49, looping)
      * Walk  (frames 1..25, looping)
      * Sit   (frames 1..49, looping)
      * Happy (frames 1..33, looping)

Coordinate conventions (Meters, Z-up, animal faces -Y -> +Z in glTF/GLB):
  - Animal's LEFT  = +X
  - Animal's RIGHT = -X
  - Lowest paw/foot sole rests flush at Z = 0.000 in Idle.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


ANIMAL_ANIMATIONS = [
    {"name": "Idle",  "frames": 49, "fps": 24, "loop": True},
    {"name": "Walk",  "frames": 25, "fps": 24, "loop": True},
    {"name": "Sit",   "frames": 49, "fps": 24, "loop": True},
    {"name": "Happy", "frames": 33, "fps": 24, "loop": True},
]


# ---------------------------------------------------------------------------
# Material Factory
# ---------------------------------------------------------------------------
def _plush_mat(name, color, roughness=0.68, sheen=0.40, spec=0.26, metallic=0.0,
               emit_color=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Roughness"].default_value = 0.55
    if emit_color is not None and emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emit_color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def build_anime_animal_materials():
    m = {}
    # Anime face & sparkle materials
    m["eye_white"] = _plush_mat("Anime_EyeWhite", (0.97, 0.97, 0.98), roughness=0.14, sheen=0.0, spec=0.65)
    m["eye_pupil"] = _plush_mat("Anime_EyePupil", (0.03, 0.025, 0.04), roughness=0.08, sheen=0.0, spec=0.80)
    m["eye_catchlight"] = _plush_mat(
        "Anime_Catchlight", (1.0, 1.0, 1.0), roughness=0.05, sheen=0.0, spec=0.5,
        emit_color=(1.0, 1.0, 1.0), emit_strength=1.4,
    )
    m["iris_brown"] = _plush_mat("Anime_IrisBrown", (0.28, 0.14, 0.08), roughness=0.12, sheen=0.0, spec=0.72)
    m["iris_amber"] = _plush_mat("Anime_IrisAmber", (0.86, 0.52, 0.10), roughness=0.12, sheen=0.0, spec=0.72)
    m["iris_blue"] = _plush_mat("Anime_IrisBlue", (0.14, 0.36, 0.78), roughness=0.12, sheen=0.0, spec=0.72)
    m["iris_emerald"] = _plush_mat("Anime_IrisEmerald", (0.10, 0.58, 0.42), roughness=0.12, sheen=0.0, spec=0.72)
    m["iris_gold"] = _plush_mat("Anime_IrisGold", (0.90, 0.66, 0.12), roughness=0.12, sheen=0.0, spec=0.72)
    m["blush_pink"] = _plush_mat("Anime_BlushPink", (0.96, 0.46, 0.56), roughness=0.72, sheen=0.20, spec=0.15)
    m["ear_pink"] = _plush_mat("Anime_EarPink", (0.94, 0.60, 0.66), roughness=0.74, sheen=0.30, spec=0.18)
    m["nose_dark"] = _plush_mat("Anime_NoseDark", (0.09, 0.07, 0.08), roughness=0.24, sheen=0.0, spec=0.55)
    m["nose_pink"] = _plush_mat("Anime_NosePink", (0.92, 0.46, 0.54), roughness=0.28, sheen=0.0, spec=0.50)
    m["mouth_dark"] = _plush_mat("Anime_MouthDark", (0.28, 0.14, 0.15), roughness=0.52, sheen=0.0, spec=0.20)

    # Soft velvety fur & coat palettes
    m["fur_cream"] = _plush_mat("Fur_Cream", (0.94, 0.89, 0.80), roughness=0.70, sheen=0.45)
    m["fur_white"] = _plush_mat("Fur_White", (0.95, 0.94, 0.93), roughness=0.70, sheen=0.45)
    m["fur_orange"] = _plush_mat("Fur_Orange", (0.90, 0.46, 0.16), roughness=0.68, sheen=0.45)
    m["fur_shiba"] = _plush_mat("Fur_Shiba", (0.82, 0.52, 0.22), roughness=0.68, sheen=0.45)
    m["fur_brown"] = _plush_mat("Fur_Brown", (0.44, 0.26, 0.14), roughness=0.70, sheen=0.42)
    m["fur_caramel"] = _plush_mat("Fur_Caramel", (0.68, 0.44, 0.24), roughness=0.70, sheen=0.45)
    m["fur_cocoa"] = _plush_mat("Fur_Cocoa", (0.34, 0.22, 0.15), roughness=0.72, sheen=0.40)
    m["fur_dark"] = _plush_mat("Fur_Dark", (0.11, 0.10, 0.12), roughness=0.66, sheen=0.32)
    m["fur_grey_lav"] = _plush_mat("Fur_GreyLav", (0.64, 0.65, 0.72), roughness=0.68, sheen=0.35)
    m["fur_penguin_blue"] = _plush_mat("Fur_PenguinBlue", (0.20, 0.30, 0.48), roughness=0.64, sheen=0.38)
    m["fur_duck_yellow"] = _plush_mat("Fur_DuckYellow", (0.96, 0.80, 0.20), roughness=0.64, sheen=0.42)
    m["fur_frog_green"] = _plush_mat("Fur_FrogGreen", (0.36, 0.72, 0.34), roughness=0.46, sheen=0.18, spec=0.38)
    m["fur_mint_belly"] = _plush_mat("Fur_MintBelly", (0.84, 0.92, 0.74), roughness=0.60, sheen=0.22)

    # Accessories & cute details
    m["beak_orange"] = _plush_mat("Acc_BeakOrange", (0.95, 0.56, 0.14), roughness=0.34, sheen=0.0, spec=0.42)
    m["collar_red"] = _plush_mat("Acc_CollarRed", (0.84, 0.16, 0.18), roughness=0.48, sheen=0.20, spec=0.30)
    m["collar_blue"] = _plush_mat("Acc_CollarBlue", (0.14, 0.38, 0.78), roughness=0.48, sheen=0.20, spec=0.30)
    m["bell_gold"] = _plush_mat("Acc_BellGold", (0.90, 0.72, 0.22), roughness=0.22, sheen=0.0, spec=0.65, metallic=0.92)
    m["yuzu_orange"] = _plush_mat("Acc_YuzuOrange", (0.95, 0.55, 0.08), roughness=0.38, sheen=0.0, spec=0.40)
    m["leaf_green"] = _plush_mat("Acc_LeafGreen", (0.20, 0.58, 0.20), roughness=0.48, sheen=0.15, spec=0.32)
    m["ivory_tusk"] = _plush_mat("Acc_IvoryTusk", (0.95, 0.92, 0.84), roughness=0.30, sheen=0.0, spec=0.45)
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
# Reusable Kawaii Anime Face Builder (Eyes + 2 Sparkles + Blush + Nose + Smile)
# ---------------------------------------------------------------------------
def add_anime_face(prefix, arm, col, mats, head_ctr, head_radii, iris_key="iris_brown",
                   eye_sep=0.40, eye_z_off=0.05, eye_scale=1.0, nose_mat_key="nose_dark",
                   has_mouth=True, has_blush=True, face_y_pad=0.008, smile_style="cat"):
    """Place glossy sparkling anime eyes, blush ovals, cute nose, and smile proudly
    on the front (-Y) surface of the ellipsoid head."""
    hx, hy, hz = head_ctr
    rx, ry, rz = head_radii

    def _surface_y(dx, dz):
        nx = max(-0.92, min(0.92, dx / max(rx, 1e-4)))
        nz = max(-0.92, min(0.92, dz / max(rz, 1e-4)))
        rem = max(0.05, 1.0 - nx * nx - nz * nz)
        return hy - ry * math.sqrt(rem) - face_y_pad

    # Large glossy anime eyes + dual glowing white catchlights hugging head curve!
    eff_pad = min(face_y_pad, 0.005)
    ew = rx * 0.21 * eye_scale
    eh = rz * 0.25 * eye_scale
    ed = ry * 0.042 * eye_scale
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = hx + sx * rx * eye_sep
        ez = hz + rz * eye_z_off
        ey = _surface_y(ex - hx, ez - hz) + (face_y_pad - eff_pad) * 0.55
        yaw = sx * 0.24
        # Outer dark eye rim / sclera
        part_ellipsoid(f"{prefix}_EyeRim_{tag}", (ex, ey + ed * 0.15, ez), (ew * 1.08, ed * 1.15, eh * 1.08), 16, 12, mats["eye_pupil"], "Head", arm, col, rot_xyz=(0, 0, yaw))
        # Rich colored anime iris
        part_ellipsoid(f"{prefix}_Iris_{tag}", (ex, ey - ed * 0.25, ez - eh * 0.05), (ew * 0.88, ed * 0.88, eh * 0.88), 16, 12, mats[iris_key], "Head", arm, col, rot_xyz=(0, 0, yaw))
        # Deep pupil center
        part_ellipsoid(f"{prefix}_Pupil_{tag}", (ex, ey - ed * 0.58, ez - eh * 0.02), (ew * 0.55, ed * 0.72, eh * 0.58), 14, 10, mats["eye_pupil"], "Head", arm, col, rot_xyz=(0, 0, yaw))
        # Upper-left big glowing sparkle catchlight
        part_ellipsoid(f"{prefix}_SparkBig_{tag}", (ex - ew * 0.22, ey - ed * 1.00, ez + eh * 0.34), (ew * 0.30, ed * 0.45, eh * 0.28), 12, 8, mats["eye_catchlight"], "Head", arm, col, rot_xyz=(0, 0, yaw))
        # Lower-right tiny sparkle catchlight
        part_ellipsoid(f"{prefix}_SparkSm_{tag}", (ex + ew * 0.26, ey - ed * 0.92, ez - eh * 0.28), (ew * 0.14, ed * 0.34, eh * 0.13), 10, 8, mats["eye_catchlight"], "Head", arm, col, rot_xyz=(0, 0, yaw))

        # Soft rosy blush cheek oval under each eye
        if has_blush:
            bx = hx + sx * rx * (eye_sep + 0.14)
            bz = hz + rz * (eye_z_off - 0.30)
            by = _surface_y(bx - hx, bz - hz) + face_y_pad * 0.45
            part_ellipsoid(f"{prefix}_Blush_{tag}", (bx, by, bz), (rx * 0.16, ry * 0.032, rz * 0.088), 14, 8, mats["blush_pink"], "Head", arm, col, rot_xyz=(0, 0, yaw * 1.25))

    # Cute nose button
    if nose_mat_key is not None:
        nz = hz + rz * (eye_z_off - 0.22)
        ny = _surface_y(0.0, nz - hz) - eff_pad * 0.15
        part_ellipsoid(f"{prefix}_Nose", (hx, ny, nz), (rx * 0.092, ry * 0.068, rz * 0.068), 12, 8, mats[nose_mat_key], "Head", arm, col)

    # Happy upward smile (`cat` = cheerful upward :3 / w smile; `smile` = sweet grin)
    if has_mouth:
        mz = hz + rz * (eye_z_off - 0.38)
        my = _surface_y(0.0, mz - hz) + face_y_pad * 0.22
        if smile_style == "cat":
            for tag, sx in [("L", 1.0), ("R", -1.0)]:
                # Happy upward curve from center-low out to cheek-high!
                part_capsule(f"{prefix}_Smile_{tag}",
                             (hx, my, mz - rz * 0.015),
                             (hx + sx * rx * 0.145, my + ry * 0.022, mz + rz * 0.034),
                             rx * 0.023, rx * 0.019, 8, mats["mouth_dark"], "Head", arm, col)
        else:
            part_ellipsoid(f"{prefix}_Smile", (hx, my, mz), (rx * 0.16, ry * 0.028, rz * 0.036), 12, 8, mats["mouth_dark"], "Head", arm, col)


# ---------------------------------------------------------------------------
# Skeleton Builders (Blender 5.1, Local +X = World +X on main axes)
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

    def add_bone(bname, head, tail, parent=None, connected=False, roll=(0, -1, 0)):
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
            b.use_connect = connected
        b.align_roll(Vector(roll))
        return b

    # Root/Body pointing up (+Z) -> roll (0,-1,0) gives local +X = world +X, +Y = +Z, +Z = -Y
    add_bone("Body", (0, 0, body_z), (0, 0, body_z + 0.10), None, False, (0, -1, 0))
    add_bone("Head", head_pos, (head_pos[0], head_pos[1], head_pos[2] + 0.12), "Body", False, (0, -1, 0))
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ep = (sx * abs(ear_pos_l[0]), ear_pos_l[1], ear_pos_l[2])
        add_bone(f"Ear.{side}", ep, (ep[0], ep[1], ep[2] + 0.08), "Head", False, (0, -1, 0))

    if has_trunk and trunk_end is not None:
        t0 = (0.0, head_pos[1] - 0.10, head_pos[2] + 0.01)
        add_bone("Trunk", t0, trunk_end, "Head", False, (0, 0, -1))

    # Tail pointing backward (+Y) -> roll (0, 0, -1) keeps local +X = world +X!
    add_bone("Tail", tail_pos, (tail_pos[0], tail_pos[1] + 0.12, tail_pos[2] + 0.06), "Body", False, (0, 0, -1))

    # 4 legs pointing straight DOWN -> roll (0, 1, 0) gives local +X = world +X!
    # rot_x < 0 swings forward (-Y); rot_x > 0 swings backward (+Y).
    for tag, (lx, ly) in leg_xy.items():
        add_bone(f"Leg.{tag}", (lx, ly, leg_top_z), (lx, ly, 0.01), "Body", False, (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def create_biped_rig(name, col, body_z, head_pos, arm_pos_l, leg_x, leg_top_z, ear_pos_l=None, tail_pos=None):
    arm_d = bpy.data.armatures.new(f"{name}_ArmData")
    arm = bpy.data.objects.new(name, arm_d)
    _link(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')

    def add_bone(bname, head, tail, parent=None, connected=False, roll=(0, -1, 0)):
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
            b.use_connect = connected
        b.align_roll(Vector(roll))
        return b

    add_bone("Body", (0, 0, body_z), (0, 0, body_z + 0.12), None, False, (0, -1, 0))
    add_bone("Head", head_pos, (head_pos[0], head_pos[1], head_pos[2] + 0.14), "Body", False, (0, -1, 0))

    if ear_pos_l is not None:
        for side, sx in [("L", 1.0), ("R", -1.0)]:
            ep = (sx * abs(ear_pos_l[0]), ear_pos_l[1], ear_pos_l[2])
            add_bone(f"Ear.{side}", ep, (ep[0], ep[1], ep[2] + 0.08), "Head", False, (0, -1, 0))

    if tail_pos is not None:
        add_bone("Tail", tail_pos, (tail_pos[0], tail_pos[1] + 0.09, tail_pos[2] + 0.03), "Body", False, (0, 0, -1))

    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ap = (sx * abs(arm_pos_l[0]), arm_pos_l[1], arm_pos_l[2])
        add_bone(f"Arm.{side}", ap, (ap[0] + sx * 0.02, ap[1], ap[2] - 0.12), "Body", False, (0, 1, 0))
        add_bone(f"Leg.{side}", (sx * leg_x, 0.0, leg_top_z), (sx * leg_x, 0.0, 0.01), "Body", False, (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


# ---------------------------------------------------------------------------
# Animation Authoring (Blender 5.1 Slotted Actions -> NLA Tracks)
# ---------------------------------------------------------------------------
def _apply_pose(arm, pose_deg, dz=0.0, dy=0.0):
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    # Local +Y on Body = World +Z; Local +Z on Body = World -Y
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
    # Idle
    idle_a = {"Head": (2, 2, 0), "Tail": (6, 0, -10), "Ear.L": (0, 0, 3), "Ear.R": (0, 0, -3)}
    idle_b = {"Head": (-3, -3, 0), "Tail": (12, 0, 12), "Ear.L": (0, 0, -2), "Ear.R": (0, 0, 2)}
    if is_elephant:
        idle_a["Trunk"] = (-8, 0, 0)
        idle_b["Trunk"] = (8, 0, 0)
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.006, 0.0), (49, idle_a, 0.0, 0.0)])

    # Walk (bouncy diagonal trot)
    w_a = {
        "Body": (3, 3, 0), "Head": (-4, -3, 0), "Tail": (12, 0, -18),
        "Ear.L": (6, 0, 0), "Ear.R": (-6, 0, 0),
        "Leg.FL": (-24, 0, 0), "Leg.BR": (-24, 0, 0),
        "Leg.FR": (22, 0, 0),  "Leg.BL": (22, 0, 0),
    }
    w_m = {"Body": (0, 0, 2), "Head": (-2, 0, 0), "Tail": (8, 0, 0)}
    w_b = {
        "Body": (3, -3, 0), "Head": (-4, 3, 0), "Tail": (12, 0, 18),
        "Ear.L": (-6, 0, 0), "Ear.R": (6, 0, 0),
        "Leg.FR": (-24, 0, 0), "Leg.BL": (-24, 0, 0),
        "Leg.FL": (22, 0, 0),  "Leg.BR": (22, 0, 0),
    }
    if is_elephant:
        w_a["Trunk"] = (-12, 0, 0)
        w_b["Trunk"] = (10, 0, 0)
    _author_clip(arm, "Walk", [
        (1, w_a, 0.0, 0.0), (7, w_m, 0.020, 0.0),
        (13, w_b, 0.0, 0.0), (19, w_m, 0.020, 0.0), (25, w_a, 0.0, 0.0),
    ])

    # Sit (proud upright puppy/kitty sit, front paws planted, back paws tucked forward!)
    sit_a = {
        "Body": (-22, 0, 0), "Head": (18, 0, 0), "Tail": (22, 0, -14),
        "Leg.FL": (20, 0, 0), "Leg.FR": (20, 0, 0),
        "Leg.BL": (-68, 0, 0), "Leg.BR": (-68, 0, 0),
    }
    sit_b = dict(sit_a)
    sit_b["Head"] = (15, 4, 0)
    sit_b["Tail"] = (22, 0, 16)
    if is_elephant:
        sit_a["Trunk"] = (-18, 0, 0)
        sit_b["Trunk"] = (-12, 0, 0)
    _author_clip(arm, "Sit", [(1, sit_a, -sit_drop, 0.0), (25, sit_b, -sit_drop, 0.0), (49, sit_a, -sit_drop, 0.0)])

    # Happy (joyful bounce + ear perk + fast wag!)
    hap_a = {"Body": (4, 0, 0), "Head": (-6, 0, 5), "Tail": (26, 0, -28), "Ear.L": (0, 0, 10), "Ear.R": (0, 0, -10)}
    hap_up = {
        "Body": (-6, 0, 0), "Head": (-10, 0, -5), "Tail": (34, 0, 28),
        "Ear.L": (0, 0, 18), "Ear.R": (0, 0, -18),
        "Leg.FL": (-22, 0, 0), "Leg.FR": (-22, 0, 0),
        "Leg.BL": (22, 0, 0), "Leg.BR": (22, 0, 0),
    }
    if is_elephant:
        hap_a["Trunk"] = (-20, 0, 0)
        hap_up["Trunk"] = (-52, 0, 0)
    _author_clip(arm, "Happy", [
        (1, hap_a, 0.0, 0.0), (9, hap_up, 0.085, 0.0),
        (17, hap_a, 0.0, 0.0), (25, hap_up, 0.075, 0.0), (33, hap_a, 0.0, 0.0),
    ])

    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


def animate_biped(arm, sit_drop=0.052, is_bird=False, is_hopper=False):
    arm.animation_data_create()
    # Idle
    idle_a = {"Head": (2, 2, 0), "Arm.L": (0, 0, 10), "Arm.R": (0, 0, -10), "Tail": (8, 0, -8)}
    idle_b = {"Head": (-2, -3, 0), "Arm.L": (0, 0, 16), "Arm.R": (0, 0, -16), "Tail": (8, 0, 8)}
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.008, 0.0), (49, idle_a, 0.0, 0.0)])

    # Walk (waddle for birds, bouncy hop for bunny/frog, cute toddle for panda/bear)
    if is_hopper:
        h_dn = {"Body": (8, 0, 0), "Head": (-8, 0, 0), "Arm.L": (-16, 0, 12), "Arm.R": (-16, 0, -12),
                "Leg.L": (-18, 0, 0), "Leg.R": (-18, 0, 0), "Ear.L": (12, 0, 0), "Ear.R": (12, 0, 0)}
        h_up = {"Body": (-6, 0, 0), "Head": (4, 0, 0), "Arm.L": (-28, 0, 24), "Arm.R": (-28, 0, -24),
                "Leg.L": (24, 0, 0), "Leg.R": (24, 0, 0), "Ear.L": (-16, 0, 0), "Ear.R": (-16, 0, 0)}
        _author_clip(arm, "Walk", [(1, h_dn, 0.0, 0.0), (7, h_up, 0.085, 0.0), (13, h_dn, 0.0, 0.0), (19, h_up, 0.085, 0.0), (25, h_dn, 0.0, 0.0)])
    else:
        tilt = 9 if is_bird else 5
        w_a = {"Body": (3, 5, tilt), "Head": (-2, -4, -tilt), "Arm.L": (-16, 0, 26), "Arm.R": (14, 0, -18),
               "Leg.L": (-20, 0, 0), "Leg.R": (18, 0, 0), "Tail": (10, 0, -14)}
        w_b = {"Body": (3, -5, -tilt), "Head": (-2, 4, tilt), "Arm.L": (14, 0, 18), "Arm.R": (-16, 0, -26),
               "Leg.R": (-20, 0, 0), "Leg.L": (18, 0, 0), "Tail": (10, 0, 14)}
        _author_clip(arm, "Walk", [(1, w_a, 0.0, 0.0), (7, {}, 0.018, 0.0), (13, w_b, 0.0, 0.0), (19, {}, 0.018, 0.0), (25, w_a, 0.0, 0.0)])

    # Sit (adorable chibi sit: feet forward!)
    sit_a = {"Body": (-4, 0, 0), "Head": (4, 0, 0), "Leg.L": (-82, 0, 14), "Leg.R": (-82, 0, -14),
             "Arm.L": (-12, 0, 16), "Arm.R": (-12, 0, -16), "Tail": (14, 0, -8)}
    sit_b = {"Body": (-4, 0, 0), "Head": (2, 4, 0), "Leg.L": (-82, 0, 14), "Leg.R": (-82, 0, -14),
             "Arm.L": (-10, 0, 22), "Arm.R": (-10, 0, -22), "Tail": (14, 0, 10)}
    _author_clip(arm, "Sit", [(1, sit_a, -sit_drop, 0.0), (25, sit_b, -sit_drop, 0.0), (49, sit_a, -sit_drop, 0.0)])

    # Happy (jumping + flapping wings/arms!)
    hp_dn = {"Body": (6, 0, 0), "Head": (-4, 0, 0), "Arm.L": (0, 0, 18), "Arm.R": (0, 0, -18), "Tail": (14, 0, -18)}
    hp_up = {"Body": (-5, 0, 0), "Head": (-8, 0, 0), "Arm.L": (0, 0, 72), "Arm.R": (0, 0, -72),
             "Leg.L": (16, 0, 0), "Leg.R": (16, 0, 0), "Tail": (22, 0, 18)}
    _author_clip(arm, "Happy", [
        (1, hp_dn, 0.0, 0.0), (9, hp_up, 0.095, 0.0),
        (17, hp_dn, 0.0, 0.0), (25, hp_up, 0.088, 0.0), (33, hp_dn, 0.0, 0.0),
    ])

    arm.animation_data.action = None
    _apply_pose(arm, {}, 0.0, 0.0)


def set_animal_clip_frame(arm, clip_name, frame):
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


def restore_animal_nla_mode(arm):
    arm.animation_data.action = None
    for t in arm.animation_data.nla_tracks:
        t.mute = False
