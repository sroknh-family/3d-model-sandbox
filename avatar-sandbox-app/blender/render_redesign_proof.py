"""Render front + back proof sheet by importing the ACTUAL exported GLBs (exact Three.js parity!)."""
import os
import sys
import numpy as np

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(BLENDER_DIR)
PUB = os.path.join(APP_DIR, "public", "avatars")
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import bpy
from mathutils import Vector

import cartoon_rig_core as C


def _import_glb_objs(rel_path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PUB, rel_path))
    return [o for o in bpy.data.objects if o not in before]


def _set_idle_frame(arm):
    if not arm.animation_data or not arm.animation_data.action:
        return
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = C.setup_studio()

    hide_full = {"region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_shins", "region_feet"}
    hide_shorts = {"region_torso", "region_upper_arms", "region_pelvis", "region_thighs", "region_feet"}

    # Blender Z-up, -Y front: Three.js [0, y, z] -> Blender [0, -z, y]
    specs = [
        (-1.56, "bases/base_human.glb", ["hair/hair_bob.glb", "glasses/glasses_round.glb", "clothes/shirt_school_white.glb", "clothes/pants_school_navy.glb", "shoes/shoes_loafers.glb", "hat/hat_grad.glb"], (0, 0, 0), hide_full | {"region_default_hair"}),
        (-0.78, "bases/base_cat.glb", ["face/face_stars.glb", "glasses/glasses_round.glb", "clothes/shirt_hoodie.glb", "clothes/pants_shorts.glb", "shoes/shoes_sneakers.glb", "hat/hat_cap.glb"], (0, -0.014, 0.050), hide_shorts),
        ( 0.00, "bases/base_shiba.glb", ["clothes/shirt_jacket.glb", "clothes/pants_shorts.glb", "shoes/shoes_sneakers.glb", "hat/hat_crown.glb"], (0, 0, 0.032), hide_shorts),
        ( 0.78, "bases/base_bunny.glb", ["face/face_blush.glb", "clothes/shirt_hoodie.glb", "clothes/pants_shorts.glb", "shoes/shoes_loafers.glb"], (0, 0, 0), hide_shorts),
        ( 1.56, "bases/base_frog.glb", ["glasses/glasses_shades.glb", "clothes/shirt_jacket.glb", "clothes/pants_school_navy.glb", "shoes/shoes_sneakers.glb", "hat/hat_crown.glb"], (0, 0, 0.045), hide_full),
    ]

    for x, base_rel, items, hat_off, hide_set in specs:
        base_objs = _import_glb_objs(base_rel)
        base_arm = next(o for o in base_objs if o.type == 'ARMATURE')
        _set_idle_frame(base_arm)
        for o in base_objs:
            if o.type == 'MESH' and o.name.split(".")[0] in hide_set:
                o.hide_render = True
        for rel in items:
            i_objs = _import_glb_objs(rel)
            i_arm = next((o for o in i_objs if o.type == 'ARMATURE'), None)
            is_hat = rel.startswith("hat/")
            for o in i_objs:
                if o.type == 'MESH':
                    if is_hat and hat_off != (0, 0, 0):
                        for v in o.data.vertices:
                            v.co.x += hat_off[0]
                            v.co.y += hat_off[1]
                            v.co.z += hat_off[2]
                        o.data.update()
                    o.parent = base_arm
                    for m in o.modifiers:
                        if m.type == 'ARMATURE':
                            m.object = base_arm
            if i_arm:
                i_arm.hide_render = True
                i_arm.hide_viewport = True
        base_arm.location = Vector((x, 0.0, 0.0))

    scene.render.resolution_x = 1800
    scene.render.resolution_y = 700
    C.point_cam(cam, (0.0, -4.35, 1.12), (0.0, 0.0, 0.56))
    fp = os.path.join(BLENDER_DIR, "_redesign_front.png")
    scene.render.filepath = fp
    bpy.ops.render.render(write_still=True)

    C.point_cam(cam, (0.0, 4.15, 1.12), (0.0, 0.0, 0.56))
    bp = os.path.join(BLENDER_DIR, "_redesign_back.png")
    scene.render.filepath = bp
    bpy.ops.render.render(write_still=True)

    fi = bpy.data.images.load(fp)
    bi = bpy.data.images.load(bp)
    fa = np.array(fi.pixels[:], dtype=np.float32).reshape(700, 1800, 4)
    ba = np.array(bi.pixels[:], dtype=np.float32).reshape(700, 1800, 4)
    bpy.data.images.remove(fi)
    bpy.data.images.remove(bi)
    bar = np.full((12, 1800, 4), [0.42, 0.28, 1.0, 1.0], dtype=np.float32)
    comp = np.concatenate([ba, bar, fa], axis=0)
    out = bpy.data.images.new("redesign_proof", width=1800, height=1412, alpha=True)
    out.colorspace_settings.name = 'Non-Color'
    out.pixels.foreach_set(comp.ravel())
    out.filepath_raw = os.path.join(BLENDER_DIR, "redesign_proof.png")
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    print(f"[PROOF] Saved {os.path.join(BLENDER_DIR, 'redesign_proof.png')}")


if __name__ == "__main__":
    main()
