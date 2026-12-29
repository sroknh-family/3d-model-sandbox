"""Render 5-pose multi-angle deformation proof sheet for Form 1 — Realistic Human Master Avatar."""
import math
import os
import bpy
from mathutils import Vector

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(APP_DIR, "public", "avatars")
OUT = os.path.join(APP_DIR, "blender", "human_form_proof.png")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    scene.world = world

    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("Ground")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.20, 0.26, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
    ground.data.materials.append(gmat)

    def add_light(name, ltype, loc, rot_deg, energy, color=(1, 1, 1), size=2.5):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        obj = bpy.data.objects.new(name, ld)
        obj.location = loc
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(obj)

    add_light("Key", "AREA", (3.6, -4.4, 4.2), (50, 0, 34), 240.0, (1.0, 0.97, 0.94), 3.4)
    add_light("Fill", "AREA", (-4.0, -3.0, 2.2), (65, 0, -45), 115.0, (0.85, 0.92, 1.0), 3.8)
    add_light("Rim", "AREA", (0.0, 4.0, 2.8), (-125, 0, 0), 150.0, (0.92, 0.96, 1.0), 4.0)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 45
    cam = bpy.data.objects.new("Cam", cam_data)
    cam.location = (0.0, -6.15, 1.12)
    direction = Vector((0.0, 0.0, 0.48)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene


def import_glb(rel_path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PUB, rel_path))
    return [o for o in bpy.data.objects if o not in before]


def apply_anim_frame(arm, clip_name, frame):
    if not arm or not arm.animation_data:
        return
    act = next((a for a in bpy.data.actions if clip_name in a.name), None)
    if act is None:
        return
    arm.animation_data.action = act
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    bpy.context.scene.frame_set(frame)


def place_pose(x, y, yaw_deg, base_rel, items, hide_regions, clip_name, frame, z_offset=0.0):
    base_objs = import_glb(base_rel)
    base_arm = next((o for o in base_objs if o.type == "ARMATURE"), None)
    if base_arm:
        base_arm.rotation_mode = "XYZ"
        base_arm.location = (x, y, z_offset)
        base_arm.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    for o in base_objs:
        if any(o.name.startswith(h) for h in hide_regions):
            o.hide_render = True
            o.hide_viewport = True

    base_bones_action = None
    if base_arm and base_arm.animation_data:
        act = next((a for a in bpy.data.actions if a.name.endswith(f"_{clip_name}") or clip_name in a.name), None)
        if act:
            base_arm.animation_data.action = act
            base_bones_action = act
        for t in base_arm.animation_data.nla_tracks:
            if t.name == clip_name:
                t.mute = False
                base_arm.animation_data.action = t.strips[0].action
                base_bones_action = t.strips[0].action
            else:
                t.mute = True

    for rel in items:
        objs = import_glb(rel)
        arm = next((o for o in objs if o.type == "ARMATURE"), None)
        meshes = [o for o in objs if o.type == "MESH"]
        for m in meshes:
            # Re-bind directly to base_arm so garment deforms in lockstep with base pose!
            for mod in m.modifiers:
                if mod.type == "ARMATURE":
                    mod.object = base_arm
            m.parent = base_arm
        if arm:
            bpy.data.objects.remove(arm, do_unlink=True)

    if base_bones_action:
        bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def main():
    scene = reset_scene()

    poses = [
        # 1. Front 3/4 Idle
        (
            -1.76, 0.0, -20,
            "bases/base_human_form.glb",
            [
                "hair/hair_form_short.glb",
                "clothes/shirt_form_school.glb",
                "clothes/pants_form_trousers.glb",
                "shoes/shoes_form_loafers.glb",
                "glasses/glasses_form_round.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
            "idle", 1, 0.0,
        ),
        # 2. Back 3/4 Idle
        (
            -0.88, 0.0, 152,
            "bases/base_human_form_soft.glb",
            [
                "hair/hair_form_long.glb",
                "clothes/shirt_form_hoodie.glb",
                "clothes/pants_form_skirt.glb",
                "shoes/shoes_form_sneakers.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"],
            "idle", 1, 0.0,
        ),
        # 3. Mid-Walk
        (
            0.0, 0.0, -52,
            "bases/base_human_form.glb",
            [
                "hair/hair_form_short.glb",
                "clothes/shirt_form_tee.glb",
                "clothes/pants_form_shorts.glb",
                "shoes/shoes_form_sneakers.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"],
            "walk", 1, 0.0,
        ),
        # 4. Seated (sitting frame 1)
        (
            0.88, 0.0, -52,
            "bases/base_human_form_soft.glb",
            [
                "hair/hair_form_ponytail.glb",
                "clothes/shirt_form_school.glb",
                "clothes/pants_form_skirt.glb",
                "shoes/shoes_form_loafers.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"],
            "sitting", 1, 0.0,
        ),
        # 5. Wave
        (
            1.76, 0.0, -18,
            "bases/base_human_form.glb",
            [
                "hair/hair_form_bob.glb",
                "clothes/shirt_form_hoodie.glb",
                "clothes/pants_form_trousers.glb",
                "shoes/shoes_form_sneakers.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
            "wave", 9, 0.0,
        ),
    ]

    for p in poses:
        place_pose(*p)

    # Note: reset frame once after importing all poses
    scene.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {OUT}")


if __name__ == "__main__":
    main()
