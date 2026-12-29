"""
Clean, rigged, multi-animation 3D Cambodian Classroom Avatars for Blender 5.1+:
  - avatar_student_kh (1.64 m, white Cambodian school uniform + navy trousers + pocket badge)
  - avatar_teacher_kh (1.72 m, sky-blue collared shirt + tie + glasses + charcoal trousers)

6 embedded Blender 5.1 Slotted-Action NLA tracks exported into GLB:
  - Idle          (frames 1..49, looping)
  - Walk          (frames 1..25, looping)
  - Sit_Down      (frames 1..25, one-shot)
  - Sitting_Idle  (frames 1..49, looping)
  - Sitting_Write (frames 1..49, looping)
  - Stand_Up      (frames 1..25, one-shot)

Coordinate conventions (Meters, Z-up, avatar faces -Y -> +Z in glTF/GLB):
  - Avatar's LEFT  = +X
  - Avatar's RIGHT = -X
  - Lowest shoe sole rests flush at Z = 0.000 in Idle, Walk stance, and Sitting poses.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from classroom_builders import (
    _simple_mat,
    link_to_collection,
    assign_single_mat,
)

AVATAR_ANIMATIONS = [
    {"name": "Idle",          "frames": 49, "fps": 24, "loop": True},
    {"name": "Walk",          "frames": 25, "fps": 24, "loop": True},
    {"name": "Sit_Down",      "frames": 25, "fps": 24, "loop": False},
    {"name": "Sitting_Idle",  "frames": 49, "fps": 24, "loop": True},
    {"name": "Sitting_Write", "frames": 49, "fps": 24, "loop": True},
    {"name": "Stand_Up",      "frames": 25, "fps": 24, "loop": False},
]

AVATAR_SPECS = [
    {
        "id": "avatar_student_kh",
        "name": "Cambodian Student Avatar",
        "nameKm": "សិស្សកម្ពុជា",
        "category": "avatars",
        "region": "cambodia",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
        "heightM": 1.64,
        "scale": 1.00,
    },
    {
        "id": "avatar_teacher_kh",
        "name": "Cambodian Teacher Avatar",
        "nameKm": "គ្រូបង្រៀន",
        "category": "avatars",
        "region": "cambodia",
        "placement": "floor",
        "defaultMountHeightM": 0.0,
        "heightM": 1.72,
        "scale": 1.048,
    },
]


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def build_avatar_materials():
    m = {}
    m["skin"] = _simple_mat("Avatar_Skin", (0.64, 0.44, 0.31), roughness=0.56, spec=0.28)
    m["hair"] = _simple_mat("Avatar_Hair", (0.045, 0.038, 0.035), roughness=0.62, spec=0.28)
    m["eye_white"] = _simple_mat("Avatar_EyeWhite", (0.95, 0.95, 0.95), roughness=0.18, spec=0.55)
    m["eye_dark"] = _simple_mat("Avatar_EyeDark", (0.03, 0.025, 0.025), roughness=0.12, spec=0.70)
    m["mouth"] = _simple_mat("Avatar_Mouth", (0.56, 0.26, 0.24), roughness=0.52, spec=0.22)
    m["shirt_student"] = _simple_mat("Uniform_ShirtWhite", (0.90, 0.91, 0.93), roughness=0.80, spec=0.16)
    m["pants_navy"] = _simple_mat("Uniform_PantsNavy", (0.065, 0.105, 0.225), roughness=0.84, spec=0.14)
    m["badge_blue"] = _simple_mat("Uniform_BadgeBlue", (0.08, 0.25, 0.64), roughness=0.50, spec=0.30)
    m["shirt_teacher"] = _simple_mat("Teacher_ShirtBlue", (0.48, 0.66, 0.84), roughness=0.78, spec=0.16)
    m["pants_charcoal"] = _simple_mat("Teacher_PantsCharcoal", (0.10, 0.11, 0.13), roughness=0.84, spec=0.14)
    m["tie_navy"] = _simple_mat("Teacher_TieNavy", (0.07, 0.11, 0.26), roughness=0.55, spec=0.26)
    m["belt"] = _simple_mat("Avatar_Belt", (0.06, 0.05, 0.045), roughness=0.45, spec=0.35)
    m["buckle"] = _simple_mat("Avatar_Buckle", (0.78, 0.80, 0.82), metallic=0.92, roughness=0.24)
    m["shoe"] = _simple_mat("Avatar_Shoe", (0.04, 0.04, 0.045), roughness=0.38, spec=0.40)
    m["sole"] = _simple_mat("Avatar_Sole", (0.08, 0.08, 0.085), roughness=0.80, spec=0.20)
    m["glasses"] = _simple_mat("Avatar_Glasses", (0.08, 0.08, 0.09), metallic=0.65, roughness=0.30)
    m["pencil_wood"] = _simple_mat("Prop_Pencil", (0.88, 0.68, 0.22), roughness=0.55)
    return m


# ---------------------------------------------------------------------------
# Rigging & Skinned Mesh Helpers
# ---------------------------------------------------------------------------
def _make_part_ellipsoid(name, center, radii, seg_u, seg_v, mat, bone_name, arm, col,
                         rot_xyz=(0, 0, 0), flatten_bottom_z=None, extra_weights=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)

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

    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    _bind_to_bone(obj, arm, bone_name, extra_weights)
    return obj


def _make_part_cylinder(name, p0, p1, r0, r1, segs, mat, bone_name, arm, col,
                        cap_ends=True, scale_xy=(1.0, 1.0), extra_weights=None):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat('Z', 'Y')

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)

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

    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    _bind_to_bone(obj, arm, bone_name, extra_weights)
    return obj


def _make_part_box(name, size_xyz, center_xyz, bevel_w, segs, mat, bone_name, arm, col,
                   rot_xyz=(0, 0, 0), flatten_bottom_z=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size_xyz, 1.0)))
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=segs,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
    rot_m = Euler(rot_xyz, 'XYZ').to_matrix().to_4x4()
    ctr = Vector(center_xyz)
    for v in bm.verts:
        p = rot_m @ v.co + ctr
        if flatten_bottom_z is not None and p.z < flatten_bottom_z:
            p.z = flatten_bottom_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    _bind_to_bone(obj, arm, bone_name)
    return obj


def _bind_to_bone(obj, arm, bone_name, extra_weights=None):
    vg = obj.vertex_groups.new(name=bone_name)
    n_verts = len(obj.data.vertices)
    if extra_weights is None:
        vg.add(list(range(n_verts)), 1.0, 'REPLACE')
    else:
        for i in range(n_verts):
            w_dict = extra_weights(obj.data.vertices[i].co, bone_name)
            for bname, w in w_dict.items():
                if w <= 1e-4:
                    continue
                g = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
                g.add([i], float(w), 'REPLACE')
    obj.parent = arm
    mod = obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = arm


# ---------------------------------------------------------------------------
# Skeleton Definition (Local +X = World +X on ALL bones for clean math!)
# ---------------------------------------------------------------------------
def _create_armature(name, s, col):
    arm_d = bpy.data.armatures.new(f"{name}_ArmData")
    arm = bpy.data.objects.new(name, arm_d)
    link_to_collection(arm, col)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')

    def add_bone(bname, head, tail, parent=None, connected=False, roll_target=(0, -1, 0)):
        b = arm_d.edit_bones.new(bname)
        b.head = Vector(head) * s
        b.tail = Vector(tail) * s
        if parent is not None:
            b.parent = arm_d.edit_bones[parent]
            b.use_connect = connected
        b.align_roll(Vector(roll_target))
        return b

    # Upward spine chain -> roll_target (0, -1, 0) gives local +X = (+1, 0, 0), +Y = +Z, +Z = -Y
    add_bone("Hips",  (0, 0, 0.900), (0, 0, 0.975), None,    False, (0, -1, 0))
    add_bone("Spine", (0, 0, 0.975), (0, 0, 1.110), "Hips",  True,  (0, -1, 0))
    add_bone("Chest", (0, 0, 1.110), (0, 0, 1.320), "Spine", True,  (0, -1, 0))
    add_bone("Neck",  (0, 0, 1.320), (0, 0, 1.405), "Chest", True,  (0, -1, 0))
    add_bone("Head",  (0, 0, 1.405), (0, 0, 1.640), "Neck",  True,  (0, -1, 0))

    # Downward arms -> roll_target (0, +1, 0) gives local +X = (+1, 0, 0), +Y = -Z, +Z = +Y
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        add_bone(f"UpperArm.{side}", (sx * 0.192, 0.0, 1.292), (sx * 0.212, 0.0, 1.025), "Chest", False, (0, 1, 0))
        add_bone(f"Forearm.{side}",  (sx * 0.212, 0.0, 1.025), (sx * 0.216, 0.0, 0.775), f"UpperArm.{side}", True, (0, 1, 0))
        add_bone(f"Hand.{side}",     (sx * 0.216, 0.0, 0.775), (sx * 0.216, 0.0, 0.665), f"Forearm.{side}", True, (0, 1, 0))

    # Downward legs -> roll_target (0, +1, 0) gives local +X = (+1, 0, 0)
    # rot_x < 0 swings FORWARD (-Y); Shin rot_x > 0 bends knee BACKWARD/DOWN!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        add_bone(f"Thigh.{side}", (sx * 0.095, 0.0, 0.900), (sx * 0.095, 0.0, 0.505), "Hips", False, (0, 1, 0))
        add_bone(f"Shin.{side}",  (sx * 0.095, 0.0, 0.505), (sx * 0.095, 0.0, 0.080), f"Thigh.{side}", True, (0, 1, 0))
        add_bone(f"Foot.{side}",  (sx * 0.095, 0.0, 0.080), (sx * 0.095, -0.145, 0.025), f"Shin.{side}", True, (0, 0, -1))

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


# ---------------------------------------------------------------------------
# Stylized-Realistic Humanoid Geometry Builder
# ---------------------------------------------------------------------------
def _build_avatar_geometry(arm, mats, is_teacher, s, prefix, col):
    shirt_mat = mats["shirt_teacher"] if is_teacher else mats["shirt_student"]
    pants_mat = mats["pants_charcoal"] if is_teacher else mats["pants_navy"]
    skin = mats["skin"]
    hair = mats["hair"]

    def S(val):
        return val * s

    def P(x, y, z):
        return (x * s, y * s, z * s)

    # 1. Pelvis / Hips + Belt + Buckle
    _make_part_ellipsoid(f"{prefix}_Pelvis", P(0, 0, 0.905), (S(0.155), S(0.105), S(0.088)), 20, 14, pants_mat, "Hips", arm, col)
    _make_part_cylinder(f"{prefix}_Belt", P(0, 0, 0.945), P(0, 0, 0.980), S(0.148), S(0.146), 22, mats["belt"], "Hips", arm, col, scale_xy=(1.0, 0.69))
    _make_part_box(f"{prefix}_Buckle", P(0.044, 0.014, 0.036), P(0, -0.102, 0.963), S(0.004), 2, mats["buckle"], "Hips", arm, col)

    # 2. Spine & Chest (smoothly tapered shirt torso without sharp cap seams)
    _make_part_cylinder(f"{prefix}_Waist", P(0, 0, 0.972), P(0, 0, 1.125), S(0.138), S(0.148), 24, shirt_mat, "Spine", arm, col, cap_ends=False, scale_xy=(1.0, 0.69))
    _make_part_cylinder(f"{prefix}_Torso", P(0, 0, 1.115), P(0, 0, 1.318), S(0.148), S(0.166), 24, shirt_mat, "Chest", arm, col, cap_ends=False, scale_xy=(1.0, 0.66))
    # Smooth natural shoulder slope (no boxy shoulder-pad bulge)
    _make_part_ellipsoid(f"{prefix}_Shoulders", P(0, 0, 1.295), (S(0.182), S(0.098), S(0.048)), 22, 12, shirt_mat, "Chest", arm, col)

    # Folded shirt collar
    _make_part_cylinder(f"{prefix}_Collar", P(0, 0, 1.318), P(0, 0, 1.352), S(0.072), S(0.064), 18, shirt_mat, "Chest", arm, col, scale_xy=(1.0, 0.92))
    # Front placket
    _make_part_box(f"{prefix}_Placket", P(0.022, 0.010, 0.295), P(0, -0.106, 1.165), S(0.002), 1, shirt_mat, "Chest", arm, col)

    if is_teacher:
        # Dark navy tie (knot seated cleanly right on top of tie blade)
        _make_part_box(f"{prefix}_TieKnot", P(0.030, 0.020, 0.032), P(0, -0.108, 1.312), S(0.004), 1, mats["tie_navy"], "Chest", arm, col)
        _make_part_cylinder(f"{prefix}_TieBlade", P(0, -0.112, 1.305), P(0, -0.115, 1.075), S(0.014), S(0.028), 4, mats["tie_navy"], "Chest", arm, col, scale_xy=(1.1, 0.35))
    else:
        # Classic Cambodian school uniform blue pocket badge on left chest (+X)
        _make_part_box(f"{prefix}_Pocket", P(0.052, 0.010, 0.052), P(0.078, -0.108, 1.225), S(0.002), 1, shirt_mat, "Chest", arm, col)
        _make_part_box(f"{prefix}_Badge", P(0.036, 0.008, 0.020), P(0.078, -0.113, 1.256), S(0.002), 1, mats["badge_blue"], "Chest", arm, col)

    # 3. Neck & Friendly Stylized Head
    _make_part_cylinder(f"{prefix}_Neck", P(0, 0, 1.318), P(0, 0, 1.418), S(0.050), S(0.047), 16, skin, "Neck", arm, col)
    _make_part_ellipsoid(f"{prefix}_Head", P(0, -0.005, 1.515), (S(0.098), S(0.108), S(0.118)), 24, 18, skin, "Head", arm, col)

    # Ears
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        _make_part_ellipsoid(f"{prefix}_Ear_{tag}", P(sx * 0.096, 0.002, 1.512), (S(0.018), S(0.024), S(0.032)), 12, 10, skin, "Head", arm, col)

    # Cute subtle nose
    _make_part_ellipsoid(f"{prefix}_Nose", P(0, -0.112, 1.500), (S(0.014), S(0.018), S(0.019)), 12, 10, skin, "Head", arm, col)

    # Eyes (sclera + dark iris/pupil + tiny white catchlight)
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        ex = sx * 0.038
        _make_part_ellipsoid(f"{prefix}_EyeW_{tag}", P(ex, -0.098, 1.530), (S(0.016), S(0.009), S(0.014)), 14, 10, mats["eye_white"], "Head", arm, col)
        _make_part_ellipsoid(f"{prefix}_EyeP_{tag}", P(ex, -0.105, 1.530), (S(0.009), S(0.006), S(0.010)), 12, 8, mats["eye_dark"], "Head", arm, col)
        _make_part_ellipsoid(f"{prefix}_Brow_{tag}", P(ex, -0.100, 1.556), (S(0.020), S(0.006), S(0.005)), 10, 6, hair, "Head", arm, col, rot_xyz=(0, sx * 0.08, 0))

    # Friendly smile
    _make_part_box(f"{prefix}_Smile", P(0.042, 0.008, 0.008), P(0, -0.104, 1.462), S(0.003), 2, mats["mouth"], "Head", arm, col)

    # Sculpted hair cap + neat front swoop bang
    _make_part_ellipsoid(f"{prefix}_HairCap", P(0, 0.012, 1.542), (S(0.106), S(0.115), S(0.112)), 24, 16, hair, "Head", arm, col)
    _make_part_ellipsoid(f"{prefix}_HairBang", P(0.018 if not is_teacher else -0.022, -0.072, 1.590),
                         (S(0.082), S(0.044), S(0.036)), 18, 12, hair, "Head", arm, col,
                         rot_xyz=(0.15, 0.14 if not is_teacher else -0.16, 0))

    if is_teacher:
        # Thin dark glasses frame (left/right rims + bridge + temples)
        for tag, sx in [("L", 1.0), ("R", -1.0)]:
            ex = sx * 0.039
            _make_part_box(f"{prefix}_GlassTop_{tag}", P(0.044, 0.006, 0.005), P(ex, -0.112, 1.546), S(0.001), 1, mats["glasses"], "Head", arm, col)
            _make_part_box(f"{prefix}_GlassBot_{tag}", P(0.044, 0.006, 0.004), P(ex, -0.112, 1.515), S(0.001), 1, mats["glasses"], "Head", arm, col)
            _make_part_box(f"{prefix}_GlassOut_{tag}", P(0.004, 0.006, 0.035), P(ex + sx * 0.022, -0.112, 1.530), S(0.001), 1, mats["glasses"], "Head", arm, col)
            _make_part_box(f"{prefix}_GlassIn_{tag}",  P(0.004, 0.006, 0.035), P(ex - sx * 0.022, -0.112, 1.530), S(0.001), 1, mats["glasses"], "Head", arm, col)
            _make_part_box(f"{prefix}_Temple_{tag}",   P(0.004, 0.112, 0.004), P(ex + sx * 0.056, -0.056, 1.532), S(0.001), 1, mats["glasses"], "Head", arm, col)
        _make_part_box(f"{prefix}_Bridge", P(0.024, 0.005, 0.004), P(0, -0.112, 1.536), S(0.001), 1, mats["glasses"], "Head", arm, col)

    # 4. Arms (short sleeve on student; long sleeve on teacher; smooth capless seams)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _make_part_ellipsoid(f"{prefix}_ShCap_{side}", P(sx * 0.180, 0, 1.280), (S(0.045), S(0.044), S(0.044)), 14, 10, shirt_mat, f"UpperArm.{side}", arm, col)
        if is_teacher:
            _make_part_cylinder(f"{prefix}_UArm_{side}", P(sx * 0.182, 0, 1.280), P(sx * 0.210, 0, 1.025), S(0.045), S(0.039), 16, shirt_mat, f"UpperArm.{side}", arm, col, cap_ends=False)
            _make_part_ellipsoid(f"{prefix}_Elbow_{side}", P(sx * 0.210, 0, 1.025), (S(0.039), S(0.038), S(0.039)), 12, 8, shirt_mat, f"Forearm.{side}", arm, col)
            _make_part_cylinder(f"{prefix}_FArm_{side}", P(sx * 0.210, 0, 1.025), P(sx * 0.216, 0, 0.780), S(0.039), S(0.031), 16, shirt_mat, f"Forearm.{side}", arm, col, cap_ends=False)
        else:
            # Short sleeve down to mid-bicep
            _make_part_cylinder(f"{prefix}_Sleeve_{side}", P(sx * 0.182, 0, 1.280), P(sx * 0.198, 0, 1.150), S(0.046), S(0.044), 16, shirt_mat, f"UpperArm.{side}", arm, col)
            _make_part_cylinder(f"{prefix}_UArm_{side}", P(sx * 0.198, 0, 1.158), P(sx * 0.210, 0, 1.025), S(0.036), S(0.033), 16, skin, f"UpperArm.{side}", arm, col, cap_ends=False)
            _make_part_ellipsoid(f"{prefix}_Elbow_{side}", P(sx * 0.210, 0, 1.025), (S(0.033), S(0.033), S(0.033)), 12, 8, skin, f"Forearm.{side}", arm, col)
            _make_part_cylinder(f"{prefix}_FArm_{side}", P(sx * 0.210, 0, 1.025), P(sx * 0.216, 0, 0.775), S(0.033), S(0.025), 16, skin, f"Forearm.{side}", arm, col, cap_ends=False)

        # Rounded hand / palm + subtle thumb
        _make_part_ellipsoid(f"{prefix}_Hand_{side}", P(sx * 0.216, -0.004, 0.720), (S(0.023), S(0.029), S(0.055)), 14, 10, skin, f"Hand.{side}", arm, col)
        _make_part_ellipsoid(f"{prefix}_Thumb_{side}", P(sx * 0.202, -0.030, 0.742), (S(0.011), S(0.014), S(0.023)), 10, 8, skin, f"Hand.{side}", arm, col, rot_xyz=(0.35, 0, 0))

    # 5. Legs & Contoured School Shoes (smooth capless knee seam, rounded sole flush at Z = 0.000!)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        _make_part_ellipsoid(f"{prefix}_HipJoint_{side}", P(sx * 0.095, 0, 0.890), (S(0.072), S(0.072), S(0.070)), 14, 10, pants_mat, f"Thigh.{side}", arm, col)
        _make_part_cylinder(f"{prefix}_Thigh_{side}", P(sx * 0.095, 0, 0.895), P(sx * 0.095, 0, 0.505), S(0.072), S(0.056), 20, pants_mat, f"Thigh.{side}", arm, col, cap_ends=False)
        _make_part_ellipsoid(f"{prefix}_Knee_{side}", P(sx * 0.095, 0, 0.505), (S(0.056), S(0.056), S(0.056)), 16, 12, pants_mat, f"Shin.{side}", arm, col)
        _make_part_cylinder(f"{prefix}_Shin_{side}", P(sx * 0.095, 0, 0.505), P(sx * 0.095, 0, 0.088), S(0.056), S(0.044), 20, pants_mat, f"Shin.{side}", arm, col, cap_ends=False)
        # Ankle cuff
        _make_part_cylinder(f"{prefix}_Cuff_{side}", P(sx * 0.095, 0, 0.098), P(sx * 0.095, 0, 0.072), S(0.049), S(0.048), 18, pants_mat, f"Shin.{side}", arm, col)
        # Sleek rounded school shoe upper + contoured rounded sole flush at Z = 0.000
        _make_part_ellipsoid(f"{prefix}_Shoe_{side}", P(sx * 0.095, -0.055, 0.044), (S(0.045), S(0.110), S(0.038)), 20, 12, mats["shoe"], f"Foot.{side}", arm, col, flatten_bottom_z=0.012)
        _make_part_ellipsoid(f"{prefix}_Sole_{side}", P(sx * 0.095, -0.055, 0.008), (S(0.047), S(0.113), S(0.012)), 20, 10, mats["sole"], f"Foot.{side}", arm, col, flatten_bottom_z=0.0)


# ---------------------------------------------------------------------------
# Animation Keyframe Authoring (Blender 5.1 Slotted Actions + NLA Tracks)
# ---------------------------------------------------------------------------
def _apply_pose_dict(arm, pose_deg, hips_dz_world=0.0, hips_dy_world=0.0, scale=1.0):
    """Apply pose dictionary (degrees) onto Armature pose bones.
    Local +Y on Hips = World +Z; Local +Z on Hips = World -Y."""
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')

    hips = arm.pose.bones["Hips"]
    hips.location = Vector((0.0, hips_dz_world * scale, -hips_dy_world * scale))

    for bname, rot_xyz_deg in pose_deg.items():
        pb = arm.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_euler = Euler(
                (math.radians(rot_xyz_deg[0]), math.radians(rot_xyz_deg[1]), math.radians(rot_xyz_deg[2])),
                'XYZ',
            )


def _key_all_bones(arm, frame):
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path='rotation_euler', frame=frame)
    arm.pose.bones["Hips"].keyframe_insert(data_path='location', frame=frame)


def _author_clip(arm, clip_name, keyframes, scale):
    """keyframes: list of (frame, pose_deg, hips_dz, hips_dy)"""
    act = bpy.data.actions.new(f"{arm.name}_{clip_name}")
    arm.animation_data.action = act
    slot = act.slots.new(id_type='OBJECT', name=arm.name)
    arm.animation_data.action_slot = slot

    for frame, pose_deg, dz, dy in keyframes:
        _apply_pose_dict(arm, pose_deg, dz, dy, scale)
        _key_all_bones(arm, frame)

    # Smooth bezier interpolation on all curves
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


def _build_all_animations(arm, scale):
    arm.animation_data_create()

    # 1. Idle (gentle breathing & relaxed shoulders)
    idle_a = {
        "Chest": (1.5, 0, 0), "Head": (-1.5, 2.0, 0),
        "UpperArm.L": (0, 0, 5), "UpperArm.R": (0, 0, -5),
        "Forearm.L": (-10, 0, 0), "Forearm.R": (-10, 0, 0),
    }
    idle_b = {
        "Chest": (-1.5, 0, 0), "Head": (0.8, -2.5, 0),
        "UpperArm.L": (2, 0, 7), "UpperArm.R": (2, 0, -7),
        "Forearm.L": (-13, 0, 0), "Forearm.R": (-13, 0, 0),
    }
    _author_clip(arm, "Idle", [(1, idle_a, 0.0, 0.0), (25, idle_b, 0.008, 0.0), (49, idle_a, 0.0, 0.0)], scale)

    # 2. Walk (natural opposing arm/leg swing, grounded contact frames)
    # Reminder: Thigh/UpperArm rot_x < 0 swings FORWARD (-Y); Shin rot_x > 0 bends knee BACK!
    walk_contact_L = {
        "Hips": (0, 4, 0), "Chest": (4, -5, 0), "Head": (-2, 2, 0),
        "Thigh.L": (-26, 0, 0), "Shin.L": (8, 0, 0), "Foot.L": (12, 0, 0),
        "Thigh.R": (22, 0, 0),  "Shin.R": (16, 0, 0), "Foot.R": (-14, 0, 0),
        "UpperArm.L": (20, 0, 5), "Forearm.L": (-16, 0, 0),
        "UpperArm.R": (-24, 0, -5), "Forearm.R": (-24, 0, 0),
    }
    walk_pass_R = {
        "Hips": (0, 0, 2), "Chest": (5, 0, 0), "Head": (-2, 0, 0),
        "Thigh.L": (-4, 0, 0), "Shin.L": (6, 0, 0), "Foot.L": (-2, 0, 0),
        "Thigh.R": (-14, 0, 0), "Shin.R": (44, 0, 0), "Foot.R": (10, 0, 0),
        "UpperArm.L": (0, 0, 5), "Forearm.L": (-14, 0, 0),
        "UpperArm.R": (0, 0, -5), "Forearm.R": (-14, 0, 0),
    }
    walk_contact_R = {
        "Hips": (0, -4, 0), "Chest": (4, 5, 0), "Head": (-2, -2, 0),
        "Thigh.R": (-26, 0, 0), "Shin.R": (8, 0, 0), "Foot.R": (12, 0, 0),
        "Thigh.L": (22, 0, 0),  "Shin.L": (16, 0, 0), "Foot.L": (-14, 0, 0),
        "UpperArm.R": (20, 0, -5), "Forearm.R": (-16, 0, 0),
        "UpperArm.L": (-24, 0, 5), "Forearm.L": (-24, 0, 0),
    }
    walk_pass_L = {
        "Hips": (0, 0, -2), "Chest": (5, 0, 0), "Head": (-2, 0, 0),
        "Thigh.R": (-4, 0, 0), "Shin.R": (6, 0, 0), "Foot.R": (-2, 0, 0),
        "Thigh.L": (-14, 0, 0), "Shin.L": (44, 0, 0), "Foot.L": (10, 0, 0),
        "UpperArm.R": (0, 0, -5), "Forearm.R": (-14, 0, 0),
        "UpperArm.L": (0, 0, 5), "Forearm.L": (-14, 0, 0),
    }
    _author_clip(arm, "Walk", [
        (1,  walk_contact_L, -0.056, 0.0),
        (7,  walk_pass_R,    -0.004, 0.0),
        (13, walk_contact_R, -0.056, 0.0),
        (19, walk_pass_L,    -0.004, 0.0),
        (25, walk_contact_L, -0.056, 0.0),
    ], scale)

    # 3. Sitting base pose (exact 0.45 m chair math: Hips drops -0.395 m -> knee center 0.505 -> shoe sole 0.000!)
    sit_idle_a = {
        "Spine": (2, 0, 0), "Chest": (2, 0, 0), "Head": (-2, 0, 0),
        "Thigh.L": (-90, 0, 0), "Shin.L": (90, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-90, 0, 0), "Shin.R": (90, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-24, 0, 8), "Forearm.L": (-54, 0, 0),
        "UpperArm.R": (-24, 0, -8), "Forearm.R": (-54, 0, 0),
    }
    sit_idle_b = {
        "Spine": (1, 0, 0), "Chest": (0, 0, 0), "Head": (1, 3, 0),
        "Thigh.L": (-90, 0, 0), "Shin.L": (90, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-90, 0, 0), "Shin.R": (90, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-22, 0, 8), "Forearm.L": (-56, 0, 0),
        "UpperArm.R": (-22, 0, -8), "Forearm.R": (-56, 0, 0),
    }
    sit_mid = {
        "Spine": (12, 0, 0), "Chest": (10, 0, 0), "Head": (-14, 0, 0),
        "Thigh.L": (-52, 0, 0), "Shin.L": (54, 0, 0), "Foot.L": (-2, 0, 0),
        "Thigh.R": (-52, 0, 0), "Shin.R": (54, 0, 0), "Foot.R": (-2, 0, 0),
        "UpperArm.L": (-16, 0, 10), "Forearm.L": (-34, 0, 0),
        "UpperArm.R": (-16, 0, -10), "Forearm.R": (-34, 0, 0),
    }
    _author_clip(arm, "Sit_Down", [
        (1,  idle_a,    0.0,    0.0),
        (13, sit_mid,  -0.210,  0.03),
        (25, sit_idle_a, -0.395, 0.0),
    ], scale)

    # 4. Sitting_Idle (looping)
    _author_clip(arm, "Sitting_Idle", [
        (1,  sit_idle_a, -0.395, 0.0),
        (25, sit_idle_b, -0.395, 0.0),
        (49, sit_idle_a, -0.395, 0.0),
    ], scale)

    # 5. Sitting_Write (leaning slightly forward toward 0.75 m desk, hands resting & writing!)
    write_a = {
        "Spine": (8, 0, 0), "Chest": (8, -2, 0), "Head": (12, -3, 0),
        "Thigh.L": (-90, 0, 0), "Shin.L": (90, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-90, 0, 0), "Shin.R": (90, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-46, 0, 10), "Forearm.L": (-42, 0, 0),
        "UpperArm.R": (-52, -4, -12), "Forearm.R": (-38, 4, 0), "Hand.R": (-8, 0, 0),
    }
    write_b = {
        "Spine": (8, 0, 0), "Chest": (8, 1, 0), "Head": (13, 2, 0),
        "Thigh.L": (-90, 0, 0), "Shin.L": (90, 0, 0), "Foot.L": (0, 0, 0),
        "Thigh.R": (-90, 0, 0), "Shin.R": (90, 0, 0), "Foot.R": (0, 0, 0),
        "UpperArm.L": (-46, 0, 10), "Forearm.L": (-42, 0, 0),
        "UpperArm.R": (-50, 5, -14), "Forearm.R": (-42, -3, 0), "Hand.R": (-4, 0, 0),
    }
    _author_clip(arm, "Sitting_Write", [
        (1,  write_a, -0.395, 0.0),
        (13, write_b, -0.395, 0.0),
        (25, write_a, -0.395, 0.0),
        (37, write_b, -0.395, 0.0),
        (49, write_a, -0.395, 0.0),
    ], scale)

    # 6. Stand_Up (reverse of Sit_Down)
    _author_clip(arm, "Stand_Up", [
        (1,  sit_idle_a, -0.395, 0.0),
        (13, sit_mid,    -0.210, 0.03),
        (25, idle_a,      0.0,   0.0),
    ], scale)

    # Clear active action so all 6 clips export strictly as NLA tracks
    arm.animation_data.action = None


# ---------------------------------------------------------------------------
# Public Builders
# ---------------------------------------------------------------------------
def build_avatar(avatar_id, mats, col, prefix=None):
    spec = next(a for a in AVATAR_SPECS if a["id"] == avatar_id)
    is_teacher = (avatar_id == "avatar_teacher_kh")
    s = spec["scale"]
    pfx = prefix or avatar_id

    arm = _create_armature(f"{pfx}_Rig", s, col)
    _build_avatar_geometry(arm, mats, is_teacher, s, pfx, col)
    _build_all_animations(arm, s)

    # Put rig in clean rest/idle pose on frame 1
    _apply_pose_dict(arm, {}, 0.0, 0.0, s)
    bpy.context.view_layer.update()
    return arm


def set_avatar_clip_frame(arm, clip_name, frame, scale=1.0):
    """Evaluate a specific animation clip at a specific frame (for rendering QA sheets)."""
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


def restore_avatar_nla_mode(arm):
    arm.animation_data.action = None
    for t in arm.animation_data.nla_tracks:
        t.mute = False


AVATAR_BUILDERS = {
    "avatar_student_kh": lambda mats, col, prefix="STU": build_avatar("avatar_student_kh", mats, col, prefix),
    "avatar_teacher_kh": lambda mats, col, prefix="TCH": build_avatar("avatar_teacher_kh", mats, col, prefix),
}
