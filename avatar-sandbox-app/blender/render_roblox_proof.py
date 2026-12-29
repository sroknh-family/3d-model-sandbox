"""Render front + back proof sheet of the 5 Roblox R15 showcases using exported GLBs."""
import math
import os
import bpy
from mathutils import Vector

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(APP_DIR, "public", "avatars")
OUT = os.path.join(APP_DIR, "blender", "roblox_proof.png")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 920
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    scene.world = world

    # Dark Roblox studio ground
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("Ground")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.20, 0.26, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
    ground.data.materials.append(gmat)

    def add_light(name, ltype, loc, rot_deg, energy, color=(1, 1, 1), size=2.0):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        obj = bpy.data.objects.new(name, ld)
        obj.location = loc
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(obj)

    add_light("Key", "AREA", (3.8, -4.6, 4.4), (50, 0, 36), 240.0, (1.0, 0.98, 0.95), 3.4)
    add_light("Fill", "AREA", (-4.2, -3.2, 2.4), (65, 0, -45), 110.0, (0.82, 0.90, 1.0), 3.8)
    add_light("Rim", "AREA", (0.0, 4.2, 3.0), (-125, 0, 0), 160.0, (0.90, 0.95, 1.0), 4.0)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 42
    cam = bpy.data.objects.new("Cam", cam_data)
    cam.location = (0.0, -7.8, 1.28)
    direction = Vector((0.0, 0.0, 0.56)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene


def import_glb(rel_path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PUB, rel_path))
    return [o for o in bpy.data.objects if o not in before]


def place_avatar(x, y, yaw_deg, base_rel, items, hide_regions):
    base_objs = import_glb(base_rel)
    base_arm = next((o for o in base_objs if o.type == "ARMATURE"), None)
    if base_arm:
        base_arm.rotation_mode = "XYZ"
        base_arm.location = (x, y, 0.0)
        base_arm.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    for o in base_objs:
        if any(o.name.startswith(h) for h in hide_regions):
            o.hide_render = True
            o.hide_viewport = True

    for rel in items:
        objs = import_glb(rel)
        arm = next((o for o in objs if o.type == "ARMATURE"), None)
        if arm:
            arm.rotation_mode = "XYZ"
            arm.location = (x, y, 0.0)
            arm.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))


def main():
    scene = reset_scene()

    presets = [
        # 1. Classic Noob
        (
            "bases/base_roblox_noob.glb",
            ["hat/hat_roblox_cap.glb"],
            [],
        ),
        # 2. Bacon Pro
        (
            "bases/base_roblox_bacon.glb",
            [
                "clothes/shirt_roblox_hoodie.glb",
                "clothes/pants_roblox_cargo.glb",
                "shoes/shoes_roblox_kicks.glb",
                "glasses/glasses_roblox_shades.glb",
            ],
            ["region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
        ),
        # 3. Dominus Student
        (
            "bases/base_roblox_student.glb",
            [
                "hat/hat_roblox_dominus.glb",
                "clothes/shirt_roblox_uniform.glb",
                "clothes/pants_roblox_cargo.glb",
                "shoes/shoes_roblox_kicks.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
        ),
        # 4. Valkyrie Blox Cat
        (
            "bases/base_roblox_cat.glb",
            [
                "hat/hat_roblox_valk.glb",
                "clothes/shirt_roblox_hoodie.glb",
                "clothes/pants_roblox_cargo.glb",
            ],
            ["region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins"],
        ),
        # 5. Blox Axolotl
        (
            "bases/base_roblox_axolotl.glb",
            [
                "clothes/shirt_roblox_uniform.glb",
                "clothes/pants_roblox_cargo.glb",
                "shoes/shoes_roblox_kicks.glb",
                "face/face_roblox_wink.glb",
            ],
            ["region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
        ),
    ]

    xs = [-2.56, -1.28, 0.0, 1.28, 2.56]
    for x, (base_rel, items, hides) in zip(xs, presets):
        place_avatar(x - 0.25, -0.22, -18, base_rel, items, hides)
        place_avatar(x + 0.28, 0.34, 158, base_rel, items, hides)

    scene.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {OUT}")


if __name__ == "__main__":
    main()
