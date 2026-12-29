"""Render front + back proof sheet of the 4 Creative Avatar presets using exported GLBs."""
import math
import os
import bpy
from mathutils import Vector

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(APP_DIR, "public", "avatars")
OUT = os.path.join(APP_DIR, "blender", "creative_proof.png")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 920
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.36, 0.41, 0.48, 1.0)
        bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    # Soft ground
    bpy.ops.mesh.primitive_plane_add(size=18, location=(0, 0, 0))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("Ground")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.58, 0.62, 0.68, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.90
    ground.data.materials.append(gmat)

    # Lights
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

    add_light("Key", "AREA", (3.2, -4.2, 4.0), (50, 0, 34), 160.0, (1.0, 0.97, 0.92), 3.2)
    add_light("Fill", "AREA", (-3.6, -2.8, 2.2), (65, 0, -45), 65.0, (0.86, 0.93, 1.0), 3.5)
    add_light("Rim", "AREA", (0.0, 3.8, 2.8), (-125, 0, 0), 95.0, (1.0, 0.96, 0.98), 3.8)

    # Camera
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 45
    cam = bpy.data.objects.new("Cam", cam_data)
    cam.location = (0.0, -6.95, 1.25)
    direction = Vector((0.0, 0.0, 0.60)) - cam.location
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
        # Astro Bot
        (
            "bases/base_astro.glb",
            [
                "clothes/shirt_astro_pack.glb",
                "clothes/pants_shorts.glb",
                "shoes/shoes_hover_kicks.glb",
                "hat/hat_astro_helm.glb",
            ],
            ["region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"],
        ),
        # Starlight Mage (hair_bob avoids cloud bun brim poke)
        (
            "bases/base_human.glb",
            [
                "hair/hair_bob.glb",
                "clothes/shirt_mage_robe.glb",
                "clothes/pants_mage_skirt.glb",
                "shoes/shoes_loafers.glb",
                "hat/hat_wizard.glb",
                "face/face_cyber_cheek.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
        ),
        # Sakura Axolotl
        (
            "bases/base_axolotl.glb",
            [
                "clothes/shirt_mage_robe.glb",
                "clothes/pants_mage_skirt.glb",
                "shoes/shoes_hover_kicks.glb",
                "hat/hat_sprout.glb",
                "face/face_cyber_cheek.glb",
            ],
            ["region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"],
        ),
        # Cloud Cyber Student
        (
            "bases/base_human.glb",
            [
                "hair/hair_cloud_bun.glb",
                "glasses/glasses_star_visor.glb",
                "face/face_cyber_cheek.glb",
                "clothes/shirt_astro_pack.glb",
                "clothes/pants_shorts.glb",
                "shoes/shoes_hover_kicks.glb",
            ],
            ["region_default_hair", "region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"],
        ),
    ]

    xs = [-2.05, -0.68, 0.68, 2.05]
    for x, (base_rel, items, hides) in zip(xs, presets):
        # Front slightly angled
        place_avatar(x - 0.25, -0.25, -18, base_rel, items, hides)
        # Back view cleanly beside it
        place_avatar(x + 0.28, 0.35, 158, base_rel, items, hides)

    scene.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {OUT}")


if __name__ == "__main__":
    main()
