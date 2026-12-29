"""
Build script for the 12-object modular 3D Classroom Sandbox Asset Pack
and arranged cutaway Demo Classroom (Blender 5.1+, Cycles Metal GPU).

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_classroom_pack.py
"""

import json
import math
import os
import sys
import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if OUT_DIR not in sys.path:
    sys.path.insert(0, OUT_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler

from classroom_builders import (
    ASSET_SPECS,
    BUILDERS,
    generate_textures,
    build_materials,
    get_or_create_collection,
    link_to_collection,
    assign_single_mat,
)

TEX_DIR = os.path.join(OUT_DIR, "textures")
ASSETS_DIR = os.path.join(OUT_DIR, "assets")
RENDERS_DIR = os.path.join(OUT_DIR, "renders")


def point_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def configure_cycles(samples=32, res_x=640, res_y=480, exposure=-0.10):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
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
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        scene.view_settings.look = 'None'
    scene.view_settings.exposure = exposure


def compute_bounds(col):
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for obj in col.objects:
        if obj.type != 'MESH':
            continue
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
    if not xs:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def setup_thumbnail_studio():
    col = get_or_create_collection("Studio")
    mesh_f = bpy.data.meshes.new("Studio_Floor")
    floor = bpy.data.objects.new("Studio_Floor", mesh_f)
    link_to_collection(floor, col)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=64, radius=48.0)
    bm.to_mesh(mesh_f)
    bm.free()
    mat_floor = bpy.data.materials.new("Studio_Floor_Mat")
    bsdf_f = mat_floor.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.83, 0.84, 0.86, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.90
    bsdf_f.inputs["Specular IOR Level"].default_value = 0.16
    floor.data.materials.append(mat_floor)

    world = bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.81, 0.83, 0.86, 1.0)
        bg.inputs["Strength"].default_value = 0.62

    def _light(name, loc, target, energy, color, size, size_y):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.shape = 'RECTANGLE'
        ld.size = size
        ld.size_y = size_y
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        link_to_collection(lo, col)
        point_at(lo, target)
        return lo

    lights = [
        _light("Key",  (2.8, -2.5, 2.7), (0, 0, 0.45), 185.0, (1.00, 0.96, 0.90), 2.2, 1.6),
        _light("Fill", (-3.0, -2.0, 1.8), (0, 0, 0.45), 100.0, (0.90, 0.94, 1.00), 2.8, 2.0),
        _light("Rim",  (-1.8,  2.8, 2.5), (0, 0, 0.50), 130.0, (0.98, 0.99, 1.00), 2.4, 1.2),
    ]

    cam_d = bpy.data.cameras.new("Thumb_Cam")
    cam_d.lens = 46.0
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Thumb_Cam", cam_d)
    link_to_collection(cam, col)
    bpy.context.scene.camera = cam
    return col, floor, lights, cam


def export_collection_assets(col, out_dir, stem):
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in col.objects if o.type == 'MESH']
    for o in meshes:
        o.select_set(True)
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]

    glb = os.path.join(out_dir, f"{stem}.glb")
    usdz = os.path.join(out_dir, f"{stem}.usdz")
    obj = os.path.join(out_dir, f"{stem}.obj")
    stl = os.path.join(out_dir, f"{stem}.stl")

    bpy.ops.export_scene.gltf(
        filepath=glb, export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    bpy.ops.wm.usd_export(
        filepath=usdz, selected_objects_only=True, export_materials=True,
        export_textures_mode='NEW', overwrite_textures=True,
        export_lights=False, export_cameras=False, export_uvmaps=True, export_normals=True,
    )
    bpy.ops.wm.obj_export(
        filepath=obj, export_selected_objects=True, export_materials=True,
        export_uv=True, export_normals=True, export_pbr_extensions=False,
    )
    bpy.ops.wm.stl_export(filepath=stl, export_selected_objects=True)


def auto_frame_camera(cam, bmin, bmax, placement):
    center = 0.5 * (bmin + bmax)
    dims = bmax - bmin
    radius = max(dims.length * 0.5, 0.14)
    fov_v = 2.0 * math.atan((cam.data.sensor_width * 0.75 * 0.5) / cam.data.lens)
    dist = (radius / math.sin(fov_v * 0.5)) * 1.18

    if placement == "wall":
        direction = Vector((0.36, -0.92, 0.18)).normalized()
    else:
        direction = Vector((0.62, -0.72, 0.42)).normalized()
    cam.location = center + direction * dist
    point_at(cam, center)


def build_catalog_sheet(thumb_paths, out_path):
    """Composite 12 640x480 thumbnails into a crisp 4x3 contact sheet using NumPy."""
    cols, rows = 4, 3
    tw, th = 640, 480
    pad = 16
    sheet_w = cols * tw + (cols + 1) * pad
    sheet_h = rows * th + (rows + 1) * pad
    canvas = np.full((sheet_h, sheet_w, 4), [0.92, 0.93, 0.95, 1.0], dtype=np.float32)

    for idx, (path, spec) in enumerate(zip(thumb_paths, ASSET_SPECS)):
        img = bpy.data.images.load(path)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        bpy.data.images.remove(img)

        c = idx % cols
        r_top = idx // cols  # 0 = top row
        r_bl = (rows - 1) - r_top  # Blender image Y=0 is bottom
        x0 = pad + c * (tw + pad)
        y0 = pad + r_bl * (th + pad)

        # Crisp thin border (slate-blue for floor, sage-green for wall)
        border_col = [0.24, 0.34, 0.48, 1.0] if spec["placement"] == "floor" else [0.18, 0.48, 0.36, 1.0]
        canvas[y0 - 4:y0 + th + 4, x0 - 4:x0 + tw + 4] = border_col
        canvas[y0:y0 + th, x0:x0 + tw] = arr

    out_img = bpy.data.images.new("catalog_sheet", width=sheet_w, height=sheet_h, alpha=True)
    out_img.colorspace_settings.name = 'Non-Color'
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[CATALOG] Saved {out_path} ({sheet_w}x{sheet_h})")


def build_and_export_individual_assets():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(RENDERS_DIR, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex = generate_textures(TEX_DIR)
    mats = build_materials(tex)
    studio_col, floor, lights, cam = setup_thumbnail_studio()
    configure_cycles(samples=32, res_x=640, res_y=480, exposure=-0.10)

    manifest_assets = []
    thumb_paths = []
    asset_cols = {}

    for spec in ASSET_SPECS:
        aid = spec["id"]
        col = get_or_create_collection(f"Asset_{aid}")
        asset_cols[aid] = col
        root = BUILDERS[aid](mats, col, prefix=aid)
        bpy.context.view_layer.update()

        bmin, bmax = compute_bounds(col)
        dims = bmax - bmin

        # Export standalone files for this asset
        adir = os.path.join(ASSETS_DIR, aid)
        export_collection_assets(col, adir, aid)

        # Render studio thumbnail (hide other assets)
        for other_id, other_col in asset_cols.items():
            hide = (other_id != aid)
            for o in other_col.objects:
                o.hide_render = hide
        # For wall items, hide floor so it doesn't cast a weird flat seam behind floating wall object
        floor.hide_render = (spec["placement"] == "wall")

        auto_frame_camera(cam, bmin, bmax, spec["placement"])
        thumb_path = os.path.join(adir, "preview.png")
        bpy.context.scene.render.filepath = thumb_path
        bpy.ops.render.render(write_still=True)
        thumb_paths.append(thumb_path)
        print(f"[ASSET] Built/exported/rendered {aid}: {dims.x:.3f} x {dims.y:.3f} x {dims.z:.3f} m")

        manifest_assets.append({
            "id": aid,
            "name": spec["name"],
            "category": spec["category"],
            "placement": spec["placement"],
            "defaultMountHeightM": spec["defaultMountHeightM"],
            "dimensionsM": {
                "width": round(float(dims.x), 3),
                "depth": round(float(dims.y), 3),
                "height": round(float(dims.z), 3),
            },
            "files": {
                "glb": f"assets/{aid}/{aid}.glb",
                "usdz": f"assets/{aid}/{aid}.usdz",
                "obj": f"assets/{aid}/{aid}.obj",
                "mtl": f"assets/{aid}/{aid}.mtl",
                "stl": f"assets/{aid}/{aid}.stl",
                "preview": f"assets/{aid}/preview.png",
            },
        })

    # Unhide all collections & save classroom_assets.blend
    floor.hide_render = False
    for c in asset_cols.values():
        for o in c.objects:
            o.hide_render = False
    bpy.ops.file.pack_all()
    assets_blend = os.path.join(OUT_DIR, "classroom_assets.blend")
    bpy.ops.wm.save_as_mainfile(filepath=assets_blend)
    print(f"[BLEND] Saved {assets_blend}")

    # Write manifest.json
    manifest = {
        "name": "Classroom Sandbox 3D Asset Pack",
        "version": "1.0.0",
        "units": "meters",
        "coordinateSystem": {
            "blender": {"up": "+Z", "front": "-Y"},
            "gltf": {"up": "+Y", "front": "+Z"},
        },
        "placementConventions": {
            "floor": "Centered at (X=0, Y=0); bottom contact rests flush at Z=0.",
            "wall": "Centered at X=0; back mounting face at Y=0 extending toward -Y; bottom at Z=0.",
        },
        "assets": manifest_assets,
        "demoScene": {
            "blend": "classroom_demo.blend",
            "glb": "classroom_demo.glb",
            "usdz": "classroom_demo.usdz",
            "renders": [
                "renders/catalog_sheet.png",
                "renders/classroom_overview.png",
                "renders/classroom_front.png",
            ],
        },
    }
    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"[MANIFEST] Saved {manifest_path}")

    # Composite catalog sheet
    build_catalog_sheet(thumb_paths, os.path.join(RENDERS_DIR, "catalog_sheet.png"))


def build_demo_classroom():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Reload generated textures from disk (zero re-computation)
    tex = {
        "oak_albedo": bpy.data.images.load(os.path.join(TEX_DIR, "oak_albedo.png")),
        "oak_roughness": bpy.data.images.load(os.path.join(TEX_DIR, "oak_roughness.png")),
        "cork_albedo": bpy.data.images.load(os.path.join(TEX_DIR, "cork_albedo.png")),
    }
    tex["oak_albedo"].colorspace_settings.name = 'sRGB'
    tex["oak_roughness"].colorspace_settings.name = 'Non-Color'
    tex["cork_albedo"].colorspace_settings.name = 'sRGB'
    mats = build_materials(tex)

    room_col = get_or_create_collection("Classroom_Shell")
    furn_col = get_or_create_collection("Classroom_Furniture")
    studio_col = get_or_create_collection("Studio")

    # Cutaway room materials
    mat_floor = bpy.data.materials.new("Room_Floor_Mat")
    bsdf_f = mat_floor.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.76, 0.77, 0.79, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.72
    bsdf_f.inputs["Specular IOR Level"].default_value = 0.25

    mat_wall = bpy.data.materials.new("Room_Wall_Mat")
    bsdf_w = mat_wall.node_tree.nodes.get("Principled BSDF")
    bsdf_w.inputs["Base Color"].default_value = (0.87, 0.87, 0.85, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.90
    bsdf_w.inputs["Specular IOR Level"].default_value = 0.15

    mat_baseboard = bpy.data.materials.new("Room_Baseboard_Mat")
    bsdf_b = mat_baseboard.node_tree.nodes.get("Principled BSDF")
    bsdf_b.inputs["Base Color"].default_value = (0.14, 0.15, 0.16, 1.0)
    bsdf_b.inputs["Roughness"].default_value = 0.55

    def _box(name, size_xyz, center_xyz, mat, col):
        mesh = bpy.data.meshes.new(name)
        o = bpy.data.objects.new(name, mesh)
        link_to_collection(o, col)
        o.location = Vector(center_xyz)
        bm = bmesh.new()
        from mathutils import Matrix
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size_xyz, 1.0)))
        bm.to_mesh(mesh)
        bm.free()
        assign_single_mat(o, mat)
        return o

    # Architectural cutaway floor (7.2 x 6.4 m) and 2 walls (teaching Y=+3.0, left X=-3.4)
    _box("Room_Floor", (7.20, 6.40, 0.08), (0.10, -0.10, -0.04), mat_floor, room_col)
    _box("Wall_Teaching", (7.20, 0.16, 3.00), (0.10, 3.08, 1.50), mat_wall, room_col)
    _box("Wall_Left", (0.16, 6.40, 3.00), (-3.48, -0.10, 1.50), mat_wall, room_col)
    # Trim baseboards
    _box("Baseboard_Teaching", (7.04, 0.018, 0.10), (0.18, 2.991, 0.05), mat_baseboard, room_col)
    _box("Baseboard_Left", (0.018, 6.24, 0.10), (-3.391, -0.18, 0.05), mat_baseboard, room_col)

    def place(asset_id, loc, rot_z=0.0, tag=""):
        prefix = f"{asset_id}_{tag}" if tag else asset_id
        root = BUILDERS[asset_id](mats, furn_col, prefix=prefix)
        root.location = Vector(loc)
        root.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
        return root

    # Teaching wall (Y = +3.0, facing -Y)
    place("whiteboard",     (-0.35, 3.00, 0.95), rot_z=0.0, tag="main")
    place("bulletin_board", ( 1.75, 3.00, 1.05), rot_z=0.0, tag="main")
    place("wall_clock",     (-0.35, 3.00, 2.38), rot_z=0.0, tag="main")

    # Left wall (X = -3.40, rot_z = +pi/2 so -Y front faces +X into the room)
    place("chalkboard",      (-3.40,  1.45, 0.95), rot_z=math.pi * 0.5, tag="side")
    place("bookshelf",       (-3.18, -0.45, 0.00), rot_z=math.pi * 0.5, tag="side")
    place("storage_cabinet", (-3.12, -1.70, 0.00), rot_z=math.pi * 0.5, tag="side")

    # Front teaching zone
    # Teacher desk: rot_z = pi so modesty panel faces students (-Y) and drawers face teacher (+Y)
    place("teacher_desk",  ( 1.35, 1.65, 0.00), rot_z=math.pi, tag="main")
    place("teacher_chair", ( 1.35, 2.22, 0.00), rot_z=0.0, tag="main")
    # Podium on left side: audience panel (+Y local) rotated slightly right toward class center
    place("podium",        (-1.60, 1.65, 0.00), rot_z=math.pi + 0.18, tag="main")
    place("trash_bin",     ( 2.35, 1.85, 0.00), rot_z=0.0, tag="main")

    # Student seating zone: 3 cols x 2 rows = 6 desks + 6 chairs facing +Y (whiteboard)
    idx = 1
    for y in (-0.25, -1.70):
        for x in (-1.65, 0.05, 1.75):
            place("student_table", (x, y, 0.00), rot_z=0.0, tag=f"r{idx}")
            place("student_chair", (x, y - 0.34, 0.00), rot_z=math.pi, tag=f"r{idx}")
            idx += 1

    bpy.context.view_layer.update()

    # Export combined demo classroom (Room Shell + Furniture only, no lights/camera)
    bpy.ops.object.select_all(action='DESELECT')
    export_objs = [o for c in (room_col, furn_col) for o in c.objects if o.type == 'MESH']
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = export_objs[0]

    demo_glb = os.path.join(OUT_DIR, "classroom_demo.glb")
    demo_usdz = os.path.join(OUT_DIR, "classroom_demo.usdz")
    bpy.ops.export_scene.gltf(
        filepath=demo_glb, export_format='GLB', use_selection=True, export_apply=True,
        export_materials='EXPORT', export_lights=False, export_cameras=False, export_yup=True,
    )
    bpy.ops.wm.usd_export(
        filepath=demo_usdz, selected_objects_only=True, export_materials=True,
        export_textures_mode='NEW', overwrite_textures=True,
        export_lights=False, export_cameras=False, export_uvmaps=True, export_normals=True,
    )
    print(f"[DEMO] Exported {demo_glb} & {demo_usdz}")

    # Studio lighting for demo classroom renders
    world = bpy.data.worlds.new("Demo_World")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.80, 0.83, 0.87, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    def _dlight(name, loc, target, energy, color, sx, sy):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.color = color
        ld.shape = 'RECTANGLE'
        ld.size = sx
        ld.size_y = sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        link_to_collection(lo, studio_col)
        point_at(lo, target)
        return lo

    _dlight("Sun_Key",   (4.5, -3.8, 5.2), (-0.3, 0.3, 0.7), 620.0, (1.00, 0.96, 0.90), 3.6, 3.0)
    _dlight("Sky_Fill",  (0.5, -1.5, 4.4), ( 0.0, 0.5, 0.7), 220.0, (0.90, 0.94, 1.00), 4.8, 3.6)
    _dlight("Board_Rim", (2.8,  0.5, 3.2), (-1.5, 1.6, 1.1), 160.0, (0.98, 0.99, 1.00), 2.8, 2.0)

    cam_d = bpy.data.cameras.new("Demo_Cam")
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("Demo_Cam", cam_d)
    link_to_collection(cam, studio_col)
    bpy.context.scene.camera = cam

    # Overview render (1440x960)
    configure_cycles(samples=64, res_x=1440, res_y=960, exposure=-0.12)
    cam.location = Vector((5.45, -5.35, 3.95))
    cam.data.lens = 30.0
    point_at(cam, (-0.30, 0.25, 0.72))
    bpy.context.scene.render.filepath = os.path.join(RENDERS_DIR, "classroom_overview.png")
    bpy.ops.render.render(write_still=True)
    print("[DEMO] Rendered classroom_overview.png")

    # Front teaching zone view (1280x800)
    configure_cycles(samples=64, res_x=1280, res_y=800, exposure=-0.12)
    cam.location = Vector((2.65, -2.55, 1.78))
    cam.data.lens = 28.0
    point_at(cam, (-0.35, 1.85, 1.08))
    bpy.context.scene.render.filepath = os.path.join(RENDERS_DIR, "classroom_front.png")
    bpy.ops.render.render(write_still=True)
    print("[DEMO] Rendered classroom_front.png")

    # Restore overview camera & save classroom_demo.blend
    cam.location = Vector((5.45, -5.35, 3.95))
    cam.data.lens = 30.0
    point_at(cam, (-0.30, 0.25, 0.72))
    bpy.ops.file.pack_all()
    demo_blend = os.path.join(OUT_DIR, "classroom_demo.blend")
    bpy.ops.wm.save_as_mainfile(filepath=demo_blend)
    print(f"[BLEND] Saved {demo_blend}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    build_and_export_individual_assets()
    build_demo_classroom()
    print("[DONE] Classroom Sandbox 3D Asset Pack complete.")


if __name__ == "__main__":
    main()
