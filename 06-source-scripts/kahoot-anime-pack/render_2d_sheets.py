"""
Renders crisp 2D drawn anime cel-shaded PNG sheets directly from the Kahoot-Style
Clean Anime 3D Mascots using Blender 5.1 (flat 2-tone cel Emission shaders +
dark Freestyle ink outlines + Orthographic camera on clean studio white canvas).

Also composites the 8 hand-drawn 2D SVG portraits (rasterized via macOS qlmanage)
into 2d-art/svg_2d_icons_sheet.png (4x2 grid) for easy visual inspection.

Outputs:
  - 2d-art/cast_concept_2d.png       (1600x900)  — all 8 mascots, 2 rows x 4
  - 2d-art/actions_turnaround_2d.png (1600x1200) — 4 mascots x 4 actions
  - 2d-art/svg_2d_icons_sheet.png    (1600x840)  — 8 SVG portraits, 4x2 grid

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python render_2d_sheets.py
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

from kahoot_core import (
    build_kahoot_materials,
    get_or_create_collection,
    freeze_char_pose,
)
from kahoot_land import LAND_SPECS, LAND_BUILDERS
from kahoot_friends import FRIENDS_SPECS, FRIENDS_BUILDERS

ALL_SPECS = LAND_SPECS + FRIENDS_SPECS
ALL_BUILDERS = {}
ALL_BUILDERS.update(LAND_BUILDERS)
ALL_BUILDERS.update(FRIENDS_BUILDERS)

ART_2D_DIR = os.path.join(OUT_DIR, "2d-art")
SVG_DIR = os.path.join(ART_2D_DIR, "svg")
SVG_RASTER_DIR = "/Users/asuna/.gemini/antigravity/brain/1a59153f-12ac-4755-9946-ea561400ee8e/scratch/svg_raster"

FLAT_FACE_MATS = {
    "K_EyeDark",
    "K_EyeGlint",
    "K_EyeRingLight",
    "K_EyeWhite",
    "K_EyePupil",
    "K_EyeDot",
    "K_MouthDark",
    "K_NoseDark",
}

LIGHT_DIR = Vector((0.45, -0.75, 0.55)).normalized()
INK_COLOR = (0.09, 0.11, 0.15)  # #171C26


def convert_materials_to_cel(mats):
    """Replace Principled BSDF graphs with crisp flat 2-tone anime cel Emission shaders."""
    for mat in mats.values():
        if mat is None or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = None
        for n in nt.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
                break
        if bsdf is None:
            continue
        base = bsdf.inputs["Base Color"].default_value
        r, g, b = float(base[0]), float(base[1]), float(base[2])
        is_flat = mat.name in FLAT_FACE_MATS

        nt.nodes.clear()
        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        out_node.location = (600, 0)
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.location = (360, 0)
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])

        if is_flat:
            emit.inputs["Color"].default_value = (r, g, b, 1.0)
        else:
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            geom.location = (-520, 0)
            dot = nt.nodes.new("ShaderNodeVectorMath")
            dot.operation = 'DOT_PRODUCT'
            dot.location = (-280, 0)
            dot.inputs[1].default_value = (LIGHT_DIR.x, LIGHT_DIR.y, LIGHT_DIR.z)
            nt.links.new(geom.outputs["Normal"], dot.inputs[0])

            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.location = (-20, 0)
            cr = ramp.color_ramp
            cr.interpolation = 'CONSTANT'
            # Crisp 3-step anime cel ramp: cool shadow, vibrant base, subtle top highlight
            cr.elements[0].position = 0.0
            cr.elements[0].color = (r * 0.78, g * 0.80, b * 0.86, 1.0)
            cr.elements[1].position = 0.18
            cr.elements[1].color = (r, g, b, 1.0)
            hi = cr.elements.new(0.82)
            hi.color = (min(1.0, r * 1.12 + 0.04), min(1.0, g * 1.12 + 0.04), min(1.0, b * 1.10 + 0.04), 1.0)
            nt.links.new(dot.outputs["Value"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])


def make_shadow_disc_mat():
    mat = bpy.data.materials.new("Shadow_Disc_2D")
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.886, 0.902, 0.941, 1.0)  # ~#E2E6F0 in sRGB
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])
    return mat


def add_shadow_disc(name, loc_xy, rx, ry, mat, col):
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
    obj.location = Vector((loc_xy[0], loc_xy[1], -0.002))
    obj.data.materials.append(mat)
    return obj


def srgb_hex_to_linear(hex_str):
    h = hex_str.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    out = []
    for c in vals:
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def configure_2d_render(res_x, res_y, chars_col, thickness=2.4):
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

    # Crisp flat 2D color pipeline (Standard, not AgX)
    scene.view_settings.view_transform = 'Standard'
    try:
        scene.view_settings.look = 'None'
    except Exception:
        pass
    scene.view_settings.exposure = 0.0

    # Clean studio canvas #F7F8FC (converted to linear for world bg)
    bg_lin = srgb_hex_to_linear("#F7F8FC")
    world = bpy.data.worlds.new("Canvas_2D_World")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*bg_lin, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    # Crisp anime ink outlines via Freestyle (characters collection ONLY — excludes shadow discs)
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = 'ABSOLUTE'
    scene.render.line_thickness = thickness
    vl = scene.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.crease_angle = math.radians(125.0)
    if len(fs.linesets) == 0:
        ls = fs.linesets.new("AnimeInk")
    else:
        ls = fs.linesets[0]
        ls.name = "AnimeInk"
    # Crisp anime outer-contour-ONLY ink outline (#1B2230, ZERO interior wireframe clutter!)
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


def render_cast_concept_sheet():
    """1600x900 — all 8 Kahoot mascots, 2 rows x 4 columns in Idle slight 3/4 turn."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_kahoot_materials()
    convert_materials_to_cel(mats)

    chars_col = get_or_create_collection("Cast2D_Chars")
    stage_col = get_or_create_collection("Cast2D_Stage")
    shadow_mat = make_shadow_disc_mat()
    # Set shadow disc linear color for #E2E6F0
    s_lin = srgb_hex_to_linear("#E2E6F0")
    for n in shadow_mat.node_tree.nodes:
        if n.type == 'EMISSION':
            n.inputs["Color"].default_value = (*s_lin, 1.0)

    top_row = [
        ("kahoot_cat",   0.26),
        ("kahoot_shiba", 0.24),
        ("kahoot_fox",  -0.24),
        ("kahoot_panda",-0.26),
    ]
    bot_row = [
        ("kahoot_penguin",  0.26),
        ("kahoot_duck",     0.22),
        ("kahoot_frog",    -0.22),
        ("kahoot_elephant",-0.26),
    ]

    xs = [-1.14, -0.38, 0.38, 1.14]
    row_configs = [
        (top_row, 0.72),   # elevated upper shelf row in 2D character sheet
        (bot_row, 0.0),    # bottom row
    ]
    for row_items, rz_base in row_configs:
        for cx, (aid, yaw) in zip(xs, row_items):
            ct = get_or_create_collection(f"_C2D_{aid}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"C2D_{aid}")
            arm.location = Vector((cx, 0.0, rz_base))
            arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')
            freeze_char_pose(arm, "Idle", 1)
            for o in list(ct.objects):
                if any(tok in o.name for tok in ("_EyeDark_", "_EyeGlint_", "_EyeRing_", "_Pupil_", "_Dot_", "_Sclera_", "_Mouth")):
                    stage_col.objects.link(o)
                else:
                    chars_col.objects.link(o)
                ct.objects.unlink(o)
            bpy.data.collections.remove(ct)
            add_shadow_disc(f"Shad_{aid}", (cx, 0.0), 0.27, 0.16, shadow_mat, stage_col)
            # Offset shadow disc vertically to row shelf
            stage_col.objects[f"Shad_{aid}"].location.z = rz_base - 0.002

    # Slight downward orthographic pitch so shadow discs appear as flat ovals
    cam_y = -6.0
    cam_z = 0.65 + 0.55
    setup_ortho_cam((0.0, cam_y, cam_z), (0.0, 0.0, 0.60), ortho_scale=3.20, col=stage_col)
    configure_2d_render(1600, 900, chars_col, thickness=2.8)

    out_path = os.path.join(ART_2D_DIR, "cast_concept_2d.png")
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[2D CAST] Saved {out_path}")


def render_actions_turnaround_sheet():
    """1600x1200 — 4 rows (cat, shiba, frog, elephant) x 4 cols (Idle, Walk, Sit, Emote)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_kahoot_materials()
    convert_materials_to_cel(mats)

    chars_col = get_or_create_collection("Act2D_Chars")
    stage_col = get_or_create_collection("Act2D_Stage")
    shadow_mat = make_shadow_disc_mat()
    s_lin = srgb_hex_to_linear("#E2E6F0")
    for n in shadow_mat.node_tree.nodes:
        if n.type == 'EMISSION':
            n.inputs["Color"].default_value = (*s_lin, 1.0)

    char_rows = [
        ("kahoot_cat",      2.04),
        ("kahoot_shiba",    1.36),
        ("kahoot_frog",     0.68),
        ("kahoot_elephant", 0.00),
    ]
    action_cols = [
        ("Idle",  1,  0.22),
        ("Walk",  1,  0.90),   # strong 3/4 side view to read walk stride
        ("Sit",   1,  0.48),   # 3/4 front-side view for sitting posture
        ("Emote", 11, 0.16),   # crisp front-3/4 view for wave/emote
    ]
    xs = [-1.14, -0.38, 0.38, 1.14]

    for aid, rz_base in char_rows:
        for cx, (clip, frm, yaw) in zip(xs, action_cols):
            ct = get_or_create_collection(f"_A2D_{aid}_{clip}")
            arm = ALL_BUILDERS[aid](mats, ct, prefix=f"A2D_{aid}_{clip}")
            arm.location = Vector((cx, 0.0, rz_base))
            arm.rotation_euler = Euler((0.0, 0.0, yaw), 'XYZ')
            freeze_char_pose(arm, clip, frm)
            for o in list(ct.objects):
                if any(tok in o.name for tok in ("_EyeDark_", "_EyeGlint_", "_EyeRing_", "_Pupil_", "_Dot_", "_Sclera_", "_Mouth")):
                    stage_col.objects.link(o)
                else:
                    chars_col.objects.link(o)
                ct.objects.unlink(o)
            bpy.data.collections.remove(ct)
            s_obj = add_shadow_disc(f"Shad_{aid}_{clip}", (cx, 0.0), 0.25, 0.14, shadow_mat, stage_col)
            s_obj.location.z = rz_base - 0.002

    # 1600x1200 aspect = 4:3 -> ortho_scale = 3.44 gives width=3.44m, height=2.58m
    center_z = 1.26
    setup_ortho_cam((0.0, -6.5, center_z + 0.55), (0.0, 0.0, center_z), ortho_scale=3.44, col=stage_col)
    configure_2d_render(1600, 1200, chars_col, thickness=2.3)

    out_path = os.path.join(ART_2D_DIR, "actions_turnaround_2d.png")
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[2D ACTIONS] Saved {out_path}")


def build_svg_contact_sheet():
    """Rasterize 8 SVGs via macOS qlmanage and composite into 2d-art/svg_2d_icons_sheet.png."""
    os.makedirs(SVG_RASTER_DIR, exist_ok=True)
    svg_paths = [os.path.join(SVG_DIR, f"{s['id']}.svg") for s in ALL_SPECS]
    missing = [p for p in svg_paths if not os.path.isfile(p)]
    if missing:
        print(f"[WARN] Missing SVGs for contact sheet: {missing}")
        return

    cmd = ["qlmanage", "-t", "-s", "420", "-o", SVG_RASTER_DIR] + svg_paths
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[WARN] qlmanage returned {res.returncode}: {res.stderr.strip()}")

    cols, rows = 4, 2
    tw, th = 380, 380
    pad = 16
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    # Crisp light background with subtle border colors
    canvas = np.full((sh, sw, 4), [0.955, 0.962, 0.980, 1.0], dtype=np.float32)
    borders = [[0.28, 0.14, 0.64, 1.0], [0.08, 0.48, 0.72, 1.0]]

    for idx, spec in enumerate(ALL_SPECS):
        aid = spec["id"]
        # qlmanage writes <filename>.svg.png
        png_path = os.path.join(SVG_RASTER_DIR, f"{aid}.svg.png")
        if not os.path.isfile(png_path):
            print(f"[WARN] Raster missing for {aid}: {png_path}")
            continue
        img = bpy.data.images.load(png_path)
        w, h = img.size[0], img.size[1]
        if w != tw or h != th:
            img.scale(tw, th)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)
        # Composite onto white card if semi-transparent
        alpha = arr[:, :, 3:4]
        rgb = arr[:, :, :3] * alpha + (1.0 - alpha) * 1.0
        card = np.concatenate([rgb, np.ones((th, tw, 1), dtype=np.float32)], axis=2)

        c = idx % cols
        r_bl = (rows - 1) - (idx // cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)
        canvas[y0 - 4:y0 + th + 4, x0 - 4:x0 + tw + 4] = borders[(idx // cols) % 2]
        canvas[y0:y0 + th, x0:x0 + tw] = card

    out_path = os.path.join(ART_2D_DIR, "svg_2d_icons_sheet.png")
    out_img = bpy.data.images.new("svg_2d_icons_sheet", width=sw, height=sh, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[2D SVG SHEET] Saved {out_path}")


def main():
    os.makedirs(ART_2D_DIR, exist_ok=True)
    render_cast_concept_sheet()
    render_actions_turnaround_sheet()
    build_svg_contact_sheet()
    print("[DONE] All 2D cel-shaded anime sheets complete.")


if __name__ == "__main__":
    main()
