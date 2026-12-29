"""
Renders crisp 2D flat cel-shaded Kahoot! sheets directly from the 8 Kahoot!
Human Classroom Avatars (3-step cel ramp + outer-contour-ONLY #1D202A ink
outlines + Orthographic camera) and composites the 8 2D SVGs into a 4x2 grid.

Outputs:
  - 2d-art/humans_cast_2d.png       (1600x900)
  - 2d-art/humans_actions_2d.png    (1600x1200)
  - 2d-art/humans_svg_icons_sheet.png (1600x840)
"""

import math
import os
import subprocess
import sys
import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler

from human_core import (
    build_human_materials,
    get_or_create_collection,
    freeze_char_pose,
)
from humans_cambodia import CAMBODIA_SPECS, CAMBODIA_BUILDERS
from humans_modern import MODERN_SPECS, MODERN_BUILDERS

ALL_SPECS = CAMBODIA_SPECS + MODERN_SPECS
ALL_BUILDERS = {}
ALL_BUILDERS.update(CAMBODIA_BUILDERS)
ALL_BUILDERS.update(MODERN_BUILDERS)

ART_2D_DIR = os.path.join(OUT_DIR, "2d-art")
SVG_DIR = os.path.join(ART_2D_DIR, "svg")
SVG_RASTER_DIR = "/Users/asuna/.gemini/antigravity/brain/1a59153f-12ac-4755-9946-ea561400ee8e/scratch/humans_svg_raster"

FLAT_FACE_MATS = {
    "H_EyeDark",
    "H_EyeGlint",
    "H_MouthDark",
    "H_GlassesFrame",
}
LIGHT_DIR = Vector((0.45, -0.75, 0.55)).normalized()


def srgb_hex_to_linear(hex_str):
    h = hex_str.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def convert_materials_to_cel(mats):
    for mat in mats.values():
        if mat is None or mat.node_tree is None:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        base = bsdf.inputs["Base Color"].default_value
        r, g, b = float(base[0]), float(base[1]), float(base[2])
        is_flat = mat.name in FLAT_FACE_MATS

        nt.nodes.clear()
        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])

        if is_flat:
            emit.inputs["Color"].default_value = (r, g, b, 1.0)
        else:
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            dot = nt.nodes.new("ShaderNodeVectorMath")
            dot.operation = 'DOT_PRODUCT'
            dot.inputs[1].default_value = (LIGHT_DIR.x, LIGHT_DIR.y, LIGHT_DIR.z)
            nt.links.new(geom.outputs["Normal"], dot.inputs[0])

            ramp = nt.nodes.new("ShaderNodeValToRGB")
            cr = ramp.color_ramp
            cr.interpolation = 'CONSTANT'
            cr.elements[0].position = 0.0
            cr.elements[0].color = (r * 0.78, g * 0.80, b * 0.86, 1.0)
            cr.elements[1].position = 0.18
            cr.elements[1].color = (r, g, b, 1.0)
            hi = cr.elements.new(0.82)
            hi.color = (min(1.0, r * 1.10 + 0.03), min(1.0, g * 1.10 + 0.03), min(1.0, b * 1.08 + 0.03), 1.0)
            nt.links.new(dot.outputs["Value"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])


def make_shadow_disc_mat():
    mat = bpy.data.materials.new("Shadow_Disc_2D")
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*srgb_hex_to_linear("#E2E6F0"), 1.0)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])
    return mat


def add_shadow_disc(name, loc_xyz, rx, ry, mat, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=40, radius=1.0)
    for v in bm.verts:
        v.co.x *= rx
        v.co.y *= ry
    bm.to_mesh(mesh)
    bm.free()
    obj.location = Vector(loc_xyz)
    obj.data.materials.append(mat)
    return obj


def configure_2d_render(res_x, res_y, chars_col, thickness=2.6):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 0
    scene.cycles.glossy_bounces = 0
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        gpu_found = False
        for d in prefs.devices:
            if d.type == 'METAL':
                d.use = True
                gpu_found = True
            else:
                d.use = False
        scene.cycles.device = 'GPU' if gpu_found else 'CPU'
    except Exception:
        scene.cycles.device = 'CPU'

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'Standard'
    try:
        scene.view_settings.look = 'None'
    except Exception:
        pass
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("Canvas_2D_World")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*srgb_hex_to_linear("#F7F8FC"), 1.0)
        bg.inputs["Strength"].default_value = 1.0

    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = 'ABSOLUTE'
    scene.render.line_thickness = thickness
    vl = scene.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.crease_angle = math.radians(125.0)
    ls = fs.linesets[0] if len(fs.linesets) > 0 else fs.linesets.new("AnimeInk")
    ls.select_silhouette = False
    ls.select_border = False
    ls.select_contour = False
    ls.select_external_contour = True
    ls.select_crease = False
    ls.select_material_boundary = False
    ls.select_edge_mark = False
    ls.select_suggestive_contour = False
    ls.select_by_collection = True
    ls.collection = chars_col
    ls.collection_negation = 'INCLUSIVE'
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("AnimeInkStyle")
    ls.linestyle.color = srgb_hex_to_linear("#1D202A")
    ls.linestyle.thickness = thickness
    ls.linestyle.thickness_position = 'CENTER'
    ls.linestyle.caps = 'ROUND'


def setup_ortho_cam(loc, target, ortho_scale, col):
    cam_d = bpy.data.cameras.new("OrthoCam2D")
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = ortho_scale
    cam_d.clip_start = 0.05
    cam_d.clip_end = 50.0
    cam = bpy.data.objects.new("OrthoCam2D", cam_d)
    cam.location = Vector(loc)
    col.objects.link(cam)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    return cam


def _split_face_objs(ct, chars_col, stage_col):
    for o in list(ct.objects):
        if any(tok in o.name for tok in ("_EyeDark_", "_EyeGlint_", "_Mouth", "_Nose", "_Glass")):
            stage_col.objects.link(o)
        else:
            chars_col.objects.link(o)
        ct.objects.unlink(o)


def render_cast_sheet():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_human_materials()
    convert_materials_to_cel(mats)
    chars_col = get_or_create_collection("HCast_Chars")
    stage_col = get_or_create_collection("HCast_Stage")
    shadow_mat = make_shadow_disc_mat()

    rows = [
        ([(s["id"], yaw) for s, yaw in zip(CAMBODIA_SPECS, [0.22, 0.18, -0.18, -0.22])], 0.72),
        ([(s["id"], yaw) for s, yaw in zip(MODERN_SPECS,   [0.22, 0.18, -0.18, -0.22])], 0.00),
    ]
    xs = [-1.14, -0.38, 0.38, 1.14]
    for items, rz_base in rows:
        for cx, (aid, yaw) in zip(xs, items):
            ct = get_or_create_collection(f"_HC2D_{aid}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"HC2D_{aid}")
            arm.location = Vector((cx, 0.0, rz_base))
            arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')
            freeze_char_pose(arm, "Idle", 1)
            _split_face_objs(ct, chars_col, stage_col)
            bpy.data.collections.remove(ct)
            add_shadow_disc(f"Shad_{aid}", (cx, 0.0, rz_base - 0.002), 0.23, 0.14, shadow_mat, stage_col)

    setup_ortho_cam((0.0, -6.0, 1.24), (0.0, 0.0, 0.62), ortho_scale=3.20, col=stage_col)
    configure_2d_render(1600, 900, chars_col, thickness=2.6)
    out_path = os.path.join(ART_2D_DIR, "humans_cast_2d.png")
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[2D CAST] Saved {out_path}")


def render_actions_sheet():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_human_materials()
    convert_materials_to_cel(mats)
    chars_col = get_or_create_collection("HAct_Chars")
    stage_col = get_or_create_collection("HAct_Stage")
    shadow_mat = make_shadow_disc_mat()

    char_rows = [
        ("kahoot_human_student_boy_kh",   2.10),
        ("kahoot_human_student_girl_kh",  1.40),
        ("kahoot_human_teacher_woman_kh", 0.70),
        ("kahoot_human_hoodie_boy",       0.00),
    ]
    action_cols = [
        ("Idle",  1, 0.18),
        ("Walk",  1, 0.72),
        ("Sit",   1, 0.44),
        ("Emote", 9, 0.12),
    ]
    xs = [-1.14, -0.38, 0.38, 1.14]
    for aid, rz_base in char_rows:
        for cx, (clip, frm, yaw) in zip(xs, action_cols):
            ct = get_or_create_collection(f"_HA2D_{aid}_{clip}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"HA2D_{aid}_{clip}")
            arm.location = Vector((cx, 0.0, rz_base))
            arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')
            freeze_char_pose(arm, clip, frm)
            _split_face_objs(ct, chars_col, stage_col)
            bpy.data.collections.remove(ct)
            add_shadow_disc(f"Shad_{aid}_{clip}", (cx, 0.0, rz_base - 0.002), 0.22, 0.13, shadow_mat, stage_col)

    center_z = 1.32
    setup_ortho_cam((0.0, -6.5, center_z + 0.52), (0.0, 0.0, center_z), ortho_scale=3.48, col=stage_col)
    configure_2d_render(1600, 1200, chars_col, thickness=2.2)
    out_path = os.path.join(ART_2D_DIR, "humans_actions_2d.png")
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[2D ACTIONS] Saved {out_path}")


def build_svg_contact_sheet():
    os.makedirs(SVG_RASTER_DIR, exist_ok=True)
    svg_paths = [os.path.join(SVG_DIR, f"{s['id']}.svg") for s in ALL_SPECS]
    missing = [p for p in svg_paths if not os.path.isfile(p)]
    if missing:
        print(f"[WARN] Missing SVGs for contact sheet: {missing}")
        return
    subprocess.run(["qlmanage", "-t", "-s", "420", "-o", SVG_RASTER_DIR] + svg_paths, capture_output=True, text=True)

    cols, rows = 4, 2
    tw, th, pad = 380, 380, 16
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.955, 0.962, 0.980, 1.0], dtype=np.float32)
    borders = [[0.27, 0.09, 0.56, 1.0], [0.06, 0.42, 0.72, 1.0]]
    for idx, spec in enumerate(ALL_SPECS):
        aid = spec["id"]
        png_path = os.path.join(SVG_RASTER_DIR, f"{aid}.svg.png")
        if not os.path.isfile(png_path):
            continue
        img = bpy.data.images.load(png_path)
        if img.size[0] != tw or img.size[1] != th:
            img.scale(tw, th)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)
        alpha = arr[:, :, 3:4]
        rgb = arr[:, :, :3] * alpha + (1.0 - alpha) * 1.0
        card = np.concatenate([rgb, np.ones((th, tw, 1), dtype=np.float32)], axis=2)
        c = idx % cols
        r_bl = (rows - 1) - (idx // cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)
        canvas[y0 - 4:y0 + th + 4, x0 - 4:x0 + tw + 4] = borders[(idx // cols) % 2]
        canvas[y0:y0 + th, x0:x0 + tw] = card

    out_path = os.path.join(ART_2D_DIR, "humans_svg_icons_sheet.png")
    out_img = bpy.data.images.new("humans_svg_icons_sheet", width=sw, height=sh, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[2D SVG SHEET] Saved {out_path}")


def main():
    os.makedirs(ART_2D_DIR, exist_ok=True)
    render_cast_sheet()
    render_actions_sheet()
    build_svg_contact_sheet()
    print("[DONE] All Kahoot human 2D sheets complete.")


if __name__ == "__main__":
    main()
