"""
12 modular 3D architectural & surface builders for Blender 5.1+:
  - 5 floor tiles (1.000 x 1.000 x 0.016 m, top flush at Z=0.000)
  - 3 doors (centered in Y around 0.000, bottom flush at Z=0.000)
  - 3 windows (centered in Y around 0.000, bottom of sill flush at Z=0.000)
  - 1 modular plain wall segment (2.00 x 0.16 x 3.00 m)

Reuses shared helpers and base PBR materials from classroom_builders.py
and _strut_between from table_builders.py.

Coordinate conventions (Meters, Z-up in Blender -> Y-up in GLB):
  - Floor tiles: centered at (X=0, Y=0), spanning Z=-0.016..0.000,
                 clean UV (0..1, 0..1) across top face.
  - Doors, windows, wall segment: centered at X=0 and Y=0 (centeredInWall=True),
                 lowest point resting flush at Z=0.000.
"""

import math
import os
import numpy as np

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from classroom_builders import (
    _save_png_raw_and_reload,
    _simple_mat,
    link_to_collection,
    apply_box_uv,
    set_sharp_edges_and_smooth,
    assign_single_mat,
    create_beveled_box,
    create_cylinder,
    create_sphere,
    create_handle_bar,
)
from table_builders import _strut_between


# ---------------------------------------------------------------------------
# Architecture Catalog Metadata (12 assets)
# ---------------------------------------------------------------------------
ARCH_SPECS = [
    # --- Floor Tiles (5) ---
    {
        "id": "tile_khmer_pattern",
        "name": "Khmer Heritage Pattern Tile",
        "nameKm": "ការ៉ូផ្កាខ្មែរ",
        "category": "tiles",
        "region": "cambodia",
        "placement": "floor_tile",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "tile_ceramic_kh",
        "name": "Cambodia Cream Ceramic Tile",
        "nameKm": "ការ៉ូសេរ៉ាមិចសាលា",
        "category": "tiles",
        "region": "cambodia",
        "placement": "floor_tile",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "tile_terrazzo",
        "name": "School Terrazzo Tile",
        "category": "tiles",
        "region": "international",
        "placement": "floor_tile",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "tile_wood_plank",
        "name": "Oak Wood Plank Floor Tile",
        "category": "tiles",
        "region": "international",
        "placement": "floor_tile",
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "tile_lab_slate",
        "name": "Lab Slate Anti-Slip Tile",
        "category": "tiles",
        "region": "international",
        "placement": "floor_tile",
        "defaultMountHeightM": 0.0,
    },
    # --- Doors (3) ---
    {
        "id": "door_cambodia_double",
        "name": "Cambodia Double Hardwood School Door",
        "nameKm": "ទ្វារឈើសាលាពីរស្លឹក",
        "category": "doors",
        "region": "cambodia",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "door_classroom_single",
        "name": "Modern Classroom Single Door",
        "category": "doors",
        "region": "international",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.0,
    },
    {
        "id": "door_sliding_glass",
        "name": "Aluminum Sliding Glass Door",
        "category": "doors",
        "region": "international",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.0,
    },
    # --- Windows (3) ---
    {
        "id": "window_cambodia_louver",
        "name": "Cambodia Louvered Wooden Window",
        "nameKm": "បង្អួចឈើសាលាកម្ពុជា",
        "category": "windows",
        "region": "cambodia",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.90,
    },
    {
        "id": "window_sliding_aluminum",
        "name": "Aluminum Sliding Glass Window",
        "category": "windows",
        "region": "international",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.95,
    },
    {
        "id": "window_clerestory",
        "name": "Clerestory Transom Window",
        "category": "windows",
        "region": "international",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 2.35,
    },
    # --- Modular Wall Segment (1) ---
    {
        "id": "wall_segment_plain",
        "name": "Classroom Wall Segment (2m)",
        "category": "walls",
        "region": "international",
        "placement": "wall",
        "centeredInWall": True,
        "defaultMountHeightM": 0.0,
    },
]


# ---------------------------------------------------------------------------
# Procedural Tileable Textures & Architecture Materials
# ---------------------------------------------------------------------------
def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _blend(dst, color, mask):
    m = np.clip(mask, 0.0, 1.0)[..., None]
    return dst * (1.0 - m) + color[None, None, :] * m


def _make_textured_tile_mat(name, image, roughness, spec=0.42, coat=0.0, coat_rough=0.18):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if coat > 0.0 and "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = image
    ti.extension = 'REPEAT'

    nt.links.new(tc.outputs["UV"], ti.inputs["Vector"])
    nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _generate_khmer_tile_tex(size=512):
    rng = np.random.default_rng(2025)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    # 2x2 encaustic cement tile grid per 1 m²
    tile_ix = np.floor(U * 2.0).astype(np.int32)
    tile_iy = np.floor(V * 2.0).astype(np.int32)
    tile_id = tile_iy * 2 + tile_ix
    tx = (U * 2.0) % 1.0
    ty = (V * 2.0) % 1.0
    ax = np.abs(tx - 0.5)
    ay = np.abs(ty - 0.5)

    ivory = np.array([0.90, 0.87, 0.80], dtype=np.float32)
    teal = np.array([0.11, 0.34, 0.35], dtype=np.float32)
    ochre = np.array([0.76, 0.54, 0.22], dtype=np.float32)
    grout = np.array([0.23, 0.23, 0.22], dtype=np.float32)

    img = np.broadcast_to(ivory, (size, size, 3)).copy()
    aa = 0.0045

    # Perimeter heritage bands
    d_edge = 0.5 - np.maximum(ax, ay)
    band_teal = _smoothstep(0.020 - aa, 0.020 + aa, d_edge) * (1.0 - _smoothstep(0.048 - aa, 0.048 + aa, d_edge))
    band_ochre = _smoothstep(0.060 - aa, 0.060 + aa, d_edge) * (1.0 - _smoothstep(0.074 - aa, 0.074 + aa, d_edge))
    img = _blend(img, teal, band_teal)
    img = _blend(img, ochre, band_ochre)

    # Diagonal Khmer diamond frame connecting edge midpoints
    d_manh = ax + ay
    diag_teal = _smoothstep(0.418 - aa, 0.418 + aa, d_manh) * (1.0 - _smoothstep(0.458 - aa, 0.458 + aa, d_manh))
    diag_ochre = _smoothstep(0.376 - aa, 0.376 + aa, d_manh) * (1.0 - _smoothstep(0.398 - aa, 0.398 + aa, d_manh))
    img = _blend(img, teal, diag_teal)
    img = _blend(img, ochre, diag_ochre)

    # Cardinal connector diamonds along tile axes
    d_card = np.minimum(np.abs(ax - 0.365) + ay, ax + np.abs(ay - 0.365))
    img = _blend(img, teal, 1.0 - _smoothstep(0.052 - aa, 0.052 + aa, d_card))
    img = _blend(img, ochre, 1.0 - _smoothstep(0.026 - aa, 0.026 + aa, d_card))

    # Corner quarter-lotus medallions (join into full 4-petal rosettes across tiles)
    cx_c = 0.5 - ax
    cy_c = 0.5 - ay
    r_c = np.sqrt(cx_c * cx_c + cy_c * cy_c)
    a_c = np.arctan2(cy_c, cx_c)
    petal_c = 0.168 + 0.050 * np.cos(4.0 * a_c) - 0.012 * np.cos(8.0 * a_c)
    inner_c = 0.098 + 0.030 * np.cos(4.0 * a_c)
    img = _blend(img, teal, 1.0 - _smoothstep(petal_c - aa, petal_c + aa, r_c))
    img = _blend(img, ivory, 1.0 - _smoothstep(petal_c - 0.032 - aa, petal_c - 0.032 + aa, r_c))
    img = _blend(img, ochre, 1.0 - _smoothstep(inner_c - aa, inner_c + aa, r_c))
    img = _blend(img, teal, 1.0 - _smoothstep(0.044 - aa, 0.044 + aa, r_c))
    img = _blend(img, ivory, 1.0 - _smoothstep(0.018 - aa, 0.018 + aa, r_c))

    # Central Khmer lotus / diamond medallion
    r0 = np.sqrt(ax * ax + ay * ay)
    a0 = np.arctan2(ay, ax)
    q_outer = 0.238 + 0.046 * np.cos(4.0 * (a0 - np.pi * 0.25))
    q_cut = q_outer - 0.028
    rosette_teal = 0.190 + 0.030 * np.cos(8.0 * a0)
    rosette_ivory = 0.150 + 0.020 * np.cos(8.0 * a0)
    star_ochre = 0.122 + 0.036 * np.cos(4.0 * (a0 - np.pi * 0.25))
    cross_teal = 0.076 + 0.026 * np.cos(4.0 * a0)

    img = _blend(img, teal, 1.0 - _smoothstep(q_outer - aa, q_outer + aa, r0))
    img = _blend(img, ivory, 1.0 - _smoothstep(q_cut - aa, q_cut + aa, r0))
    img = _blend(img, teal, 1.0 - _smoothstep(rosette_teal - aa, rosette_teal + aa, r0))
    img = _blend(img, ivory, 1.0 - _smoothstep(rosette_ivory - aa, rosette_ivory + aa, r0))
    img = _blend(img, ochre, 1.0 - _smoothstep(star_ochre - aa, star_ochre + aa, r0))
    img = _blend(img, teal, 1.0 - _smoothstep(cross_teal - aa, cross_teal + aa, r0))
    img = _blend(img, ochre, 1.0 - _smoothstep(0.036 - aa, 0.036 + aa, r0))
    img = _blend(img, ivory, 1.0 - _smoothstep(0.015 - aa, 0.015 + aa, r0))

    # Subtle encaustic ceramic grain & soft tile-to-tile tone variation
    tone_lut = np.array([1.000, 0.985, 1.012, 0.990], dtype=np.float32)
    img *= tone_lut[tile_id][..., None]
    grain = rng.normal(0.0, 0.014, (size, size)).astype(np.float32)
    coarse_low = rng.normal(0.0, 0.016, (size // 8, size // 8)).astype(np.float32)
    coarse = np.repeat(np.repeat(coarse_low, 8, axis=0), 8, axis=1)
    img += (grain + coarse)[..., None]

    # Crisp dark-grey grout seams with slight edge darkening
    gd = np.minimum(np.minimum(tx, 1.0 - tx), np.minimum(ty, 1.0 - ty))
    bevel_shade = 0.88 + 0.12 * _smoothstep(0.008, 0.020, gd)
    img *= bevel_shade[..., None]
    grout_mask = 1.0 - _smoothstep(0.008, 0.012, gd)
    img = _blend(img, grout, grout_mask)
    return np.clip(img, 0.0, 1.0)


def _generate_ceramic_kh_tex(size=512):
    rng = np.random.default_rng(307)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    tile_ix = np.floor(U * 2.0).astype(np.int32)
    tile_iy = np.floor(V * 2.0).astype(np.int32)
    tile_id = tile_iy * 2 + tile_ix
    tx = (U * 2.0) % 1.0
    ty = (V * 2.0) % 1.0

    # Gentle per-tile phase offsets and subtle tone shift
    px = np.array([0.00, 0.37, 0.64, 0.19], dtype=np.float32)[tile_id]
    py = np.array([0.00, 0.51, 0.22, 0.78], dtype=np.float32)[tile_id]
    rot = np.array([0.35, -0.50, 0.90, -0.25], dtype=np.float32)[tile_id]
    tu = tx - 0.5
    tv = ty - 0.5
    ru = tu * np.cos(rot) - tv * np.sin(rot) + px
    rv = tu * np.sin(rot) + tv * np.cos(rot) + py

    warp = (
        0.18 * np.sin(2.0 * np.pi * (ru * 1.4 + rv * 0.9))
        + 0.09 * np.sin(2.0 * np.pi * (ru * 2.7 - rv * 1.8 + 0.3))
        + 0.04 * np.sin(2.0 * np.pi * (ru * 5.2 + rv * 4.1))
    )
    vein_a = np.abs(np.sin(2.0 * np.pi * (rv * 1.6 + warp)))
    vein_b = np.abs(np.sin(2.0 * np.pi * (ru * 1.1 - rv * 0.7 + warp * 0.65)))
    veins = np.clip(1.0 - np.minimum(vein_a, vein_b * 1.35), 0.0, 1.0) ** 3.2
    cloud = 0.5 + 0.5 * np.sin(2.0 * np.pi * (ru * 1.0 + warp * 0.5))

    base = np.array([0.885, 0.855, 0.790], dtype=np.float32)
    vein_col = np.array([0.745, 0.705, 0.635], dtype=np.float32)
    warm_col = np.array([0.920, 0.895, 0.840], dtype=np.float32)

    img = _blend(np.broadcast_to(base, (size, size, 3)).copy(), warm_col, cloud * 0.22)
    img = _blend(img, vein_col, veins * 0.34)

    tone_lut = np.array([
        [1.000, 1.000, 1.000],
        [0.976, 0.978, 0.970],
        [1.016, 1.012, 1.004],
        [0.988, 0.984, 0.978],
    ], dtype=np.float32)
    img *= tone_lut[tile_id]
    img += rng.normal(0.0, 0.008, (size, size, 1)).astype(np.float32)

    # Crisp grey grout seams
    gd = np.minimum(np.minimum(tx, 1.0 - tx), np.minimum(ty, 1.0 - ty))
    img *= (0.91 + 0.09 * _smoothstep(0.009, 0.022, gd))[..., None]
    grout = np.array([0.45, 0.44, 0.42], dtype=np.float32)
    img = _blend(img, grout, 1.0 - _smoothstep(0.009, 0.013, gd))
    return np.clip(img, 0.0, 1.0)


def _point_in_poly_mask(px, py, verts):
    """Vectorized even-odd point-in-polygon test over a local pixel grid."""
    inside = np.zeros(px.shape, dtype=bool)
    n = len(verts)
    for i in range(n):
        x1, y1 = verts[i]
        x2, y2 = verts[(i + 1) % n]
        cond = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-9) + x1)
        inside ^= cond
    return inside


def _generate_terrazzo_tex(size=512):
    rng = np.random.default_rng(409)
    half = size // 2
    base = np.array([0.895, 0.885, 0.855], dtype=np.float32)
    palette = [
        np.array([0.20, 0.21, 0.23], dtype=np.float32),  # charcoal
        np.array([0.44, 0.54, 0.46], dtype=np.float32),  # sage
        np.array([0.76, 0.60, 0.30], dtype=np.float32),  # ochre
        np.array([0.72, 0.43, 0.34], dtype=np.float32),  # soft terracotta
        np.array([0.64, 0.63, 0.60], dtype=np.float32),  # warm grey granite
    ]
    probs = [0.22, 0.18, 0.18, 0.16, 0.26]

    img = np.broadcast_to(base, (size, size, 3)).copy()
    tone_lut = np.array([1.000, 0.985, 1.010, 0.992], dtype=np.float32)

    # Generate independent chip distributions per 50x50cm tile
    for iy in range(2):
        for ix in range(2):
            tid = iy * 2 + ix
            tile = np.broadcast_to(base * tone_lut[tid], (half, half, 3)).copy()
            tile += rng.normal(0.0, 0.011, (half, half, 1)).astype(np.float32)

            # Fine mineral specks
            speck_mask = rng.random((half, half)) < 0.032
            tile[speck_mask] *= rng.uniform(0.72, 0.92, size=int(speck_mask.sum()))[:, None]

            # Angular granite/marble chips (clipped cleanly inside each tile)
            for _ in range(135):
                cx = rng.uniform(4, half - 4)
                cy = rng.uniform(4, half - 4)
                r_mean = rng.uniform(2.5, 9.5) if rng.random() < 0.78 else rng.uniform(9.5, 15.0)
                n_v = int(rng.integers(4, 7))
                angs = np.sort(rng.uniform(0.0, 2.0 * np.pi, size=n_v))
                rads = r_mean * rng.uniform(0.58, 1.18, size=n_v)
                verts = [(cx + rad * math.cos(a), cy + rad * math.sin(a)) for rad, a in zip(rads, angs)]
                xs = [p[0] for p in verts]
                ys = [p[1] for p in verts]
                x0 = max(0, int(math.floor(min(xs))))
                x1 = min(half, int(math.ceil(max(xs))) + 1)
                y0 = max(0, int(math.floor(min(ys))))
                y1 = min(half, int(math.ceil(max(ys))) + 1)
                if x1 <= x0 or y1 <= y0:
                    continue
                gx, gy = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
                mask = _point_in_poly_mask(gx, gy, verts)
                col = palette[int(rng.choice(len(palette), p=probs))] * rng.uniform(0.88, 1.12)
                sub = tile[y0:y1, x0:x1]
                sub[mask] = col

            img[iy * half:(iy + 1) * half, ix * half:(ix + 1) * half] = tile

    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, u)
    tx = (U * 2.0) % 1.0
    ty = (V * 2.0) % 1.0
    gd = np.minimum(np.minimum(tx, 1.0 - tx), np.minimum(ty, 1.0 - ty))
    img *= (0.91 + 0.09 * _smoothstep(0.008, 0.020, gd))[..., None]
    grout = np.array([0.46, 0.45, 0.43], dtype=np.float32)
    img = _blend(img, grout, 1.0 - _smoothstep(0.008, 0.012, gd))
    return np.clip(img, 0.0, 1.0)


def _generate_lab_slate_tex(size=512):
    rng = np.random.default_rng(513)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    tile_ix = np.floor(U * 2.0).astype(np.int32)
    tile_iy = np.floor(V * 2.0).astype(np.int32)
    tile_id = tile_iy * 2 + tile_ix
    tx = (U * 2.0) % 1.0
    ty = (V * 2.0) % 1.0

    base = np.array([0.180, 0.190, 0.205], dtype=np.float32)
    tone_lut = np.array([1.00, 0.96, 1.04, 0.98], dtype=np.float32)
    img = base[None, None, :] * tone_lut[tile_id][..., None]

    # Subtle slate strata & anti-slip mineral micro-speckle
    ph = np.array([0.0, 0.4, 0.7, 0.2], dtype=np.float32)[tile_id]
    strata = (
        0.5 * np.sin(2.0 * np.pi * (ty * 2.2 + ph + 0.12 * np.sin(2.0 * np.pi * tx)))
        + 0.5 * np.sin(2.0 * np.pi * (tx * 1.4 - ty * 0.9 + ph))
    )
    img += (strata * 0.014)[..., None]

    fine = rng.normal(0.0, 0.016, (size, size)).astype(np.float32)
    flecks_light = (rng.random((size, size)) < 0.045).astype(np.float32) * 0.040
    flecks_dark = (rng.random((size, size)) < 0.055).astype(np.float32) * -0.032
    img += (fine + flecks_light + flecks_dark)[..., None]

    # Slightly lighter charcoal grout
    gd = np.minimum(np.minimum(tx, 1.0 - tx), np.minimum(ty, 1.0 - ty))
    img *= (0.90 + 0.10 * _smoothstep(0.008, 0.020, gd))[..., None]
    grout = np.array([0.285, 0.295, 0.312], dtype=np.float32)
    img = _blend(img, grout, 1.0 - _smoothstep(0.008, 0.013, gd))
    return np.clip(img, 0.0, 1.0)


def add_architecture_materials(mats, tex_dir):
    os.makedirs(tex_dir, exist_ok=True)

    khmer_img = _save_png_raw_and_reload(
        "tile_khmer_pattern", os.path.join(tex_dir, "tile_khmer_pattern.png"),
        _generate_khmer_tile_tex(512), 'sRGB',
    )
    ceramic_img = _save_png_raw_and_reload(
        "tile_ceramic_kh", os.path.join(tex_dir, "tile_ceramic_kh.png"),
        _generate_ceramic_kh_tex(512), 'sRGB',
    )
    terrazzo_img = _save_png_raw_and_reload(
        "tile_terrazzo", os.path.join(tex_dir, "tile_terrazzo.png"),
        _generate_terrazzo_tex(512), 'sRGB',
    )
    slate_img = _save_png_raw_and_reload(
        "tile_lab_slate", os.path.join(tex_dir, "tile_lab_slate.png"),
        _generate_lab_slate_tex(512), 'sRGB',
    )

    mats["tile_khmer"] = _make_textured_tile_mat("Tile_Khmer_Pattern", khmer_img, roughness=0.38, spec=0.45)
    mats["tile_ceramic"] = _make_textured_tile_mat("Tile_Ceramic_KH", ceramic_img, roughness=0.24, spec=0.52, coat=0.25, coat_rough=0.14)
    mats["tile_terrazzo"] = _make_textured_tile_mat("Tile_Terrazzo", terrazzo_img, roughness=0.32, spec=0.46)
    mats["tile_lab_slate"] = _make_textured_tile_mat("Tile_Lab_Slate", slate_img, roughness=0.62, spec=0.34)

    # Clear architectural glass (Blender 5.1 safe input lookup)
    mat_glass = bpy.data.materials.new("Glass_Clear")
    bsdf_g = mat_glass.node_tree.nodes.get("Principled BSDF")
    bsdf_g.inputs["Base Color"].default_value = (0.56, 0.78, 0.92, 1.0)
    bsdf_g.inputs["Metallic"].default_value = 0.0
    bsdf_g.inputs["Roughness"].default_value = 0.04
    if "IOR" in bsdf_g.inputs:
        bsdf_g.inputs["IOR"].default_value = 1.48
    if "Transmission Weight" in bsdf_g.inputs:
        bsdf_g.inputs["Transmission Weight"].default_value = 0.84
    if "Coat Weight" in bsdf_g.inputs:
        bsdf_g.inputs["Coat Weight"].default_value = 0.35
        bsdf_g.inputs["Coat Roughness"].default_value = 0.04
    if "Alpha" in bsdf_g.inputs:
        bsdf_g.inputs["Alpha"].default_value = 0.36
    mats["glass_clear"] = mat_glass

    mats["wall_plaster"] = _simple_mat("Wall_Plaster", (0.87, 0.87, 0.85), metallic=0.0, roughness=0.90, spec=0.15)
    mats["baseboard_dark"] = _simple_mat("Baseboard_Dark", (0.14, 0.15, 0.16), metallic=0.0, roughness=0.55, spec=0.35)
    mats["door_seal"] = _simple_mat("Door_Seal", (0.05, 0.05, 0.06), metallic=0.0, roughness=0.85, spec=0.20)
    return mats


# ---------------------------------------------------------------------------
# Shared Architecture Geometry Helpers
# ---------------------------------------------------------------------------
def _create_floor_tile_slab(name, mat, col, parent, bevel_w=0.0008):
    """Exact 1.000 x 1.000 x 0.016 m slab spanning Z=-0.016..0.000 with clean (0..1, 0..1) top UVs."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.location = Vector((0.0, 0.0, -0.008))
    obj.parent = parent

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((1.000, 1.000, 0.016, 1.0)))
    if bevel_w > 0.0:
        top_edges = [e for e in bm.edges if e.verts[0].co.z > 0.0 and e.verts[1].co.z > 0.0]
        bmesh.ops.bevel(
            bm, geom=top_edges, offset=bevel_w, segments=2,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        for loop in f.loops:
            co = loop.vert.co
            if abs(n.z) >= 0.4:
                loop[uv_layer].uv = (co.x + 0.5, co.y + 0.5)
            elif abs(n.y) >= abs(n.x):
                loop[uv_layer].uv = (co.x + 0.5, (co.z + 0.008) * 1.0)
            else:
                loop[uv_layer].uv = (co.y + 0.5, (co.z + 0.008) * 1.0)

    bm.to_mesh(mesh)
    bm.free()

    assign_single_mat(obj, mat)
    set_sharp_edges_and_smooth(obj, angle_deg=35.0, add_edge_split=True)
    return obj


def _create_lever_handle(name, x, y_face, z, mount_dir_y, handle_dir_x, mat, col, parent):
    """Architectural lever door handle + rosette backplate + keyhole cylinder."""
    # Backplate escutcheon
    plate_y = y_face + mount_dir_y * 0.004
    create_beveled_box(f"{name}_Plate", (0.044, 0.008, 0.148), (x, plate_y, z - 0.018), 0.002, 2, mat, col, parent)
    # Spindle neck projecting outward from plate
    neck_len = 0.034
    create_cylinder(
        f"{name}_Neck", 0.009, 0.0, neck_len, (0, 0), 16, 0.001, mat, col, parent,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0),
        loc_override=(x, y_face + mount_dir_y * (0.008 + neck_len * 0.5), z),
    )
    # Lever grip extending along X
    grip_len = 0.112
    grip_y = y_face + mount_dir_y * (0.008 + neck_len)
    grip_xc = x + handle_dir_x * (grip_len * 0.5 - 0.006)
    create_cylinder(
        f"{name}_Grip", 0.0085, -grip_len * 0.5, grip_len * 0.5, (0, 0), 16, 0.0015, mat, col, parent,
        rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(grip_xc, grip_y, z),
    )
    # Keyhole boss below lever
    create_cylinder(
        f"{name}_Key", 0.009, 0.0, 0.004, (0, 0), 14, 0.0005, mat, col, parent,
        rot_xyz=(math.pi * 0.5, 0.0, 0.0), loc_override=(x, y_face + mount_dir_y * 0.010, z - 0.056),
    )


def _create_barrel_hinge(name, x, y, z, mat, col, parent):
    create_cylinder(f"{name}", 0.008, z - 0.042, z + 0.042, (x, y), 14, 0.001, mat, col, parent)


def _create_glass_pane(name, size_xyz, center_xyz, mats, col, parent):
    """Thin clear architectural glass pane with crisp edge UV."""
    obj = create_beveled_box(name, size_xyz, center_xyz, 0.0, 1, mats["glass_clear"], col, parent, angle_deg=35.0)
    return obj


# ---------------------------------------------------------------------------
# 1–5. Floor Tiles (1.000 x 1.000 x 0.016 m, top flush at Z=0.000)
# ---------------------------------------------------------------------------
def build_tile_khmer_pattern(mats, col, prefix="TK"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)
    _create_floor_tile_slab(f"{prefix}_Slab", mats["tile_khmer"], col, root)
    return root


def build_tile_ceramic_kh(mats, col, prefix="TC"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)
    _create_floor_tile_slab(f"{prefix}_Slab", mats["tile_ceramic"], col, root)
    return root


def build_tile_terrazzo(mats, col, prefix="TT"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)
    _create_floor_tile_slab(f"{prefix}_Slab", mats["tile_terrazzo"], col, root)
    return root


def build_tile_wood_plank(mats, col, prefix="TW"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Running-bond oak plank splits across 5 rows (each 0.200 m wide)
    row_splits = [
        [(-0.500, 0.140), (0.140, 0.500)],
        [(-0.500, -0.220), (-0.220, 0.360), (0.360, 0.500)],
        [(-0.500, 0.020), (0.020, 0.500)],
        [(-0.500, -0.340), (-0.340, 0.240), (0.240, 0.500)],
        [(-0.500, -0.080), (-0.080, 0.500)],
    ]
    plank_w = 0.200
    for ri, segs in enumerate(row_splits):
        yc = -0.500 + (ri + 0.5) * plank_w
        for si, (x0, x1) in enumerate(segs):
            length = x1 - x0
            xc = 0.5 * (x0 + x1)
            obj = create_beveled_box(
                f"{prefix}_Plank_R{ri}_S{si}",
                (length, plank_w, 0.016),
                (xc, yc, -0.008),
                0.0012, 2, mats["wood"], col, root,
                wood_axis="X", uv_scale=(0.85, 1.05),
            )
            # Offset UV per plank so running-bond joints have authentic grain breaks
            mesh = obj.data
            bm = bmesh.new()
            bm.from_mesh(mesh)
            uv_layer = bm.loops.layers.uv.verify()
            u_off = (ri * 0.31 + si * 0.53) % 1.0
            v_off = (ri * 0.19) % 1.0
            for f in bm.faces:
                for loop in f.loops:
                    uv = loop[uv_layer].uv
                    loop[uv_layer].uv = (uv[0] + u_off, uv[1] + v_off)
            bm.to_mesh(mesh)
            bm.free()
            mesh.update()
    return root


def build_tile_lab_slate(mats, col, prefix="TS"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)
    _create_floor_tile_slab(f"{prefix}_Slab", mats["tile_lab_slate"], col, root)
    return root


# ---------------------------------------------------------------------------
# 6. Cambodia Double Hardwood School Door (1.60 x 0.18 x 2.50 m)
# ---------------------------------------------------------------------------
def build_door_cambodia_double(mats, col, prefix="DCD"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    # Outer jambs (core 0.16 m + casing trim lip reaching ±0.09 m)
    for tag, sx in [("L", -0.765), ("R", 0.765)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.070, 0.164, 2.500), (sx, 0.0, 1.250), 0.003, 2, tk, col, root, wood_axis="Z")
        for ftag, sy in [("F", -0.084), ("B", 0.084)]:
            create_beveled_box(f"{prefix}_Trim_{tag}_{ftag}", (0.082, 0.012, 2.500), (math.copysign(0.759, sx), sy, 1.250), 0.002, 2, tk, col, root, wood_axis="Z")

    # Top header lintel (Z=2.460..2.500) and transom bar (Z=2.040..2.080)
    create_beveled_box(f"{prefix}_Header", (1.600, 0.180, 0.040), (0.0, 0.0, 2.480), 0.003, 2, tk, col, root)
    create_beveled_box(f"{prefix}_TransomBar", (1.460, 0.180, 0.040), (0.0, 0.0, 2.060), 0.003, 2, tk, col, root)
    # Threshold plate flush at Z=0.000..0.010
    create_beveled_box(f"{prefix}_Threshold", (1.460, 0.180, 0.010), (0.0, 0.0, 0.005), 0.001, 1, mats["brass"], col, root)

    # 3-pane glass transom window (Z=2.080..2.460, opening X ∈ [-0.730, +0.730])
    pane_w = (1.460 - 2 * 0.032) / 3.0
    for mi, mx in enumerate((-pane_w * 0.5 - 0.016, pane_w * 0.5 + 0.016)):
        create_beveled_box(f"{prefix}_TransomMullion_{mi}", (0.032, 0.068, 0.380), (mx, 0.0, 2.270), 0.002, 2, tk, col, root, wood_axis="Z")
    for pi, px in enumerate((-pane_w - 0.032, 0.0, pane_w + 0.032)):
        _create_glass_pane(f"{prefix}_TransomGlass_{pi}", (pane_w + 0.004, 0.010, 0.368), (px, 0.0, 2.270), mats, col, root)
        for s_tag, sz in [("Bot", 2.086), ("Top", 2.454)]:
            create_beveled_box(f"{prefix}_TSeal_{pi}_{s_tag}", (pane_w, 0.022, 0.012), (px, 0.0, sz), 0.0, 1, mats["door_seal"], col, root)

    # Twin hardwood door leaves (Z=0.010..2.040, thickness 0.046 m)
    leaf_h = 2.030
    leaf_w = 0.724
    stile_w = 0.104
    inner_w = leaf_w - 2.0 * stile_w
    z_bot, z_lock_b, z_lock_t, z_top_r, z_top = 0.010, 0.940, 1.060, 1.930, 2.040

    # Center astragal seal strip at seam
    create_beveled_box(f"{prefix}_Astragal", (0.018, 0.012, leaf_h), (0.0, -0.026, 0.5 * (z_bot + z_top)), 0.001, 1, tk, col, root, wood_axis="Z")

    for ltag, sign in [("L", -1.0), ("R", 1.0)]:
        xc = sign * (0.003 + leaf_w * 0.5)
        x_in = xc - sign * (leaf_w * 0.5 - stile_w * 0.5)
        x_out = xc + sign * (leaf_w * 0.5 - stile_w * 0.5)

        # Vertical stiles
        create_beveled_box(f"{prefix}_StileIn_{ltag}", (stile_w, 0.046, leaf_h), (x_in, 0.0, 0.5 * (z_bot + z_top)), 0.002, 2, tk, col, root, front_vertical=True)
        create_beveled_box(f"{prefix}_StileOut_{ltag}", (stile_w, 0.046, leaf_h), (x_out, 0.0, 0.5 * (z_bot + z_top)), 0.002, 2, tk, col, root, front_vertical=True)

        # Horizontal rails (bottom, lock mid, top)
        create_beveled_box(f"{prefix}_RailBot_{ltag}", (inner_w, 0.046, 0.160), (xc, 0.0, z_bot + 0.080), 0.002, 2, tk, col, root)
        create_beveled_box(f"{prefix}_RailMid_{ltag}", (inner_w, 0.046, z_lock_t - z_lock_b), (xc, 0.0, 0.5 * (z_lock_b + z_lock_t)), 0.002, 2, tk, col, root)
        create_beveled_box(f"{prefix}_RailTop_{ltag}", (inner_w, 0.046, z_top - z_top_r), (xc, 0.0, 0.5 * (z_top_r + z_top)), 0.002, 2, tk, col, root)

        # Recessed lower solid panel + raised heritage molding panel on both faces
        low_z0 = z_bot + 0.160
        low_zc = 0.5 * (low_z0 + z_lock_b)
        low_h = z_lock_b - low_z0
        create_beveled_box(f"{prefix}_LowPanel_{ltag}", (inner_w + 0.008, 0.024, low_h + 0.008), (xc, 0.0, low_zc), 0.002, 2, tk, col, root)
        create_beveled_box(f"{prefix}_LowRaised_{ltag}", (inner_w - 0.080, 0.034, low_h - 0.090), (xc, 0.0, low_zc), 0.006, 2, tk, col, root)

        # Upper louver section: 8 angled wooden louver slats per leaf
        louver_z0 = z_lock_t + 0.055
        louver_z1 = z_top_r - 0.055
        n_slats = 8
        for si in range(n_slats):
            sz = louver_z0 + (louver_z1 - louver_z0) * (si / (n_slats - 1))
            create_beveled_box(
                f"{prefix}_Louver_{ltag}_{si}",
                (inner_w + 0.008, 0.052, 0.012),
                (xc, 0.0, sz),
                0.0015, 1, tk, col, root,
                rot_xyz=(math.radians(34.0), 0.0, 0.0),
            )

        # Brass lever handles on both -Y and +Y faces
        hx = sign * 0.068
        for ftag, dir_y in [("F", -1.0), ("B", 1.0)]:
            _create_lever_handle(f"{prefix}_Lever_{ltag}_{ftag}", hx, dir_y * 0.023, 1.000, dir_y, sign, mats["brass"], col, root)

        # 3 brass barrel hinges along outer jamb edge
        for hi, hz in enumerate((0.30, 1.04, 1.78)):
            _create_barrel_hinge(f"{prefix}_Hinge_{ltag}_{hi}", sign * 0.728, -0.025, hz, mats["brass"], col, root)

    # Vertical brass slide bolt on left leaf front (-Y) engaging top transom bar
    bx = -0.038
    create_cylinder(f"{prefix}_BoltRod", 0.0055, 1.835, 2.046, (bx, -0.034), 14, 0.001, mats["brass"], col, root)
    for ki, kz in enumerate((1.860, 1.985)):
        create_beveled_box(f"{prefix}_BoltGuide_{ki}", (0.028, 0.022, 0.016), (bx, -0.031, kz), 0.001, 1, mats["brass"], col, root)
    create_beveled_box(f"{prefix}_BoltKeeper", (0.028, 0.024, 0.014), (bx, -0.031, 2.048), 0.001, 1, mats["brass"], col, root)
    create_sphere(f"{prefix}_BoltKnob", 0.010, (bx, -0.048, 1.855), mats["brass"], col, root)
    return root


# ---------------------------------------------------------------------------
# 7. Modern Classroom Single Door (1.00 x 0.18 x 2.20 m)
# ---------------------------------------------------------------------------
def build_door_classroom_single(mats, col, prefix="DCS"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    stl = mats["steel"]
    wd = mats["wood"]
    alu = mats["aluminum"]
    chr_m = mats["chrome"]

    # Steel doorframe (1.000 x 0.180 x 2.200 m)
    for tag, sx in [("L", -0.470), ("R", 0.470)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.060, 0.180, 2.200), (sx, 0.0, 1.100), 0.002, 2, stl, col, root)
        # Acoustic weatherstrip stop inside jamb
        create_beveled_box(f"{prefix}_Stop_{tag}", (0.010, 0.016, 2.130), (sx - math.copysign(0.030, sx), 0.028, 1.073), 0.0, 1, mats["door_seal"], col, root)
    create_beveled_box(f"{prefix}_Header", (1.000, 0.180, 0.060), (0.0, 0.0, 2.170), 0.002, 2, stl, col, root)
    create_beveled_box(f"{prefix}_Threshold", (0.880, 0.180, 0.008), (0.0, 0.0, 0.004), 0.001, 1, alu, col, root)

    # Single wood door leaf (X ∈ [-0.436, +0.436], Z ∈ [0.008, 2.138], thickness 0.044 m)
    # Real opening cut for vertical vision lite: X ∈ [0.110, 0.290] (0.18 m), Z ∈ [0.850, 1.950] (1.10 m)
    lx0, lx1 = -0.436, 0.436
    vx0, vx1 = 0.110, 0.290
    vz0, vz1 = 0.850, 1.950
    z0, z1 = 0.008, 2.138
    dt = 0.044

    # 4 wood segments surrounding vision lite (zero z-fighting, true see-through glass, vertical oak grain)
    create_beveled_box(f"{prefix}_Leaf_L", (vx0 - lx0, dt, z1 - z0), (0.5 * (lx0 + vx0), 0.0, 0.5 * (z0 + z1)), 0.0015, 1, wd, col, root, front_vertical=True)
    create_beveled_box(f"{prefix}_Leaf_R", (lx1 - vx1, dt, z1 - z0), (0.5 * (vx1 + lx1), 0.0, 0.5 * (z0 + z1)), 0.0015, 1, wd, col, root, front_vertical=True)
    create_beveled_box(f"{prefix}_Leaf_Bot", (vx1 - vx0, dt, vz0 - z0), (0.5 * (vx0 + vx1), 0.0, 0.5 * (z0 + vz0)), 0.0015, 1, wd, col, root, front_vertical=True)
    create_beveled_box(f"{prefix}_Leaf_Top", (vx1 - vx0, dt, z1 - vz1), (0.5 * (vx0 + vx1), 0.0, 0.5 * (vz1 + z1)), 0.0015, 1, wd, col, root, front_vertical=True)

    # Vision lite steel glazing frame + clear glass pane
    vcx, vcz = 0.5 * (vx0 + vx1), 0.5 * (vz0 + vz1)
    vw, vh = vx1 - vx0, vz1 - vz0
    _create_glass_pane(f"{prefix}_VisionGlass", (vw + 0.002, 0.010, vh + 0.002), (vcx, 0.0, vcz), mats, col, root)
    for btag, bx in [("L", vx0), ("R", vx1)]:
        create_beveled_box(f"{prefix}_GlazeV_{btag}", (0.018, dt + 0.008, vh + 0.036), (bx, 0.0, vcz), 0.0015, 1, stl, col, root)
    for btag, bz in [("B", vz0), ("T", vz1)]:
        create_beveled_box(f"{prefix}_GlazeH_{btag}", (vw + 0.036, dt + 0.008, 0.018), (vcx, 0.0, bz), 0.0015, 1, stl, col, root)

    # Brushed aluminum kickplates on BOTH -Y and +Y faces
    for ftag, dir_y in [("F", -1.0), ("B", 1.0)]:
        create_beveled_box(f"{prefix}_Kickplate_{ftag}", (0.830, 0.004, 0.220), (0.0, dir_y * 0.024, 0.128), 0.001, 1, alu, col, root)
        _create_lever_handle(f"{prefix}_Lever_{ftag}", -0.340, dir_y * 0.022, 1.000, dir_y, 1.0, chr_m, col, root)

    # 3 chrome barrel hinges on right edge (+X)
    for hi, hz in enumerate((0.32, 1.08, 1.82)):
        _create_barrel_hinge(f"{prefix}_Hinge_{hi}", 0.439, -0.024, hz, chr_m, col, root)

    # Subtle aluminum overhead closer on +Y interior side
    create_beveled_box(f"{prefix}_CloserBody", (0.210, 0.044, 0.050), (0.230, 0.046, 2.060), 0.003, 2, alu, col, root)
    _strut_between(f"{prefix}_CloserArm", (0.145, 0.046, 2.075), (0.260, 0.068, 2.155), 0.006, chr_m, col, root, segs=10)
    return root


# ---------------------------------------------------------------------------
# 8. Aluminum Sliding Glass Door (1.80 x 0.18 x 2.25 m)
# ---------------------------------------------------------------------------
def build_door_sliding_glass(mats, col, prefix="DSG"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    alu = mats["aluminum"]
    seal = mats["door_seal"]
    chr_m = mats["chrome"]

    # Outer aluminum track frame (1.800 x 0.180 x 2.250 m)
    for tag, sx in [("L", -0.874), ("R", 0.874)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.052, 0.180, 2.250), (sx, 0.0, 1.125), 0.002, 2, alu, col, root)
    create_beveled_box(f"{prefix}_Sill", (1.800, 0.180, 0.044), (0.0, 0.0, 0.022), 0.002, 2, alu, col, root)
    create_beveled_box(f"{prefix}_Header", (1.800, 0.180, 0.064), (0.0, 0.0, 2.218), 0.002, 2, alu, col, root)

    # Raised dark track guides on sill & header
    for ti, ty in enumerate((-0.025, 0.025)):
        create_beveled_box(f"{prefix}_TrackBot_{ti}", (1.696, 0.014, 0.010), (0.0, ty, 0.048), 0.0, 1, seal, col, root)
        create_beveled_box(f"{prefix}_TrackTop_{ti}", (1.696, 0.014, 0.012), (0.0, ty, 2.182), 0.0, 1, seal, col, root)

    # Two overlapping aluminum-framed glass panels (offset in Y at -0.025 and +0.025)
    pw = 0.900
    z0, z1 = 0.044, 2.186
    ph = z1 - z0
    pt = 0.034
    stile = 0.056
    bot_rail = 0.088
    top_rail = 0.064
    gl_w = pw - 2.0 * stile
    gl_h = ph - bot_rail - top_rail
    gl_zc = z0 + bot_rail + gl_h * 0.5

    for ptag, pxc, py, h_sign in [("L", -0.400, -0.025, -1.0), ("R", 0.400, 0.025, 1.0)]:
        # Perimeter aluminum frame rails
        create_beveled_box(f"{prefix}_StileL_{ptag}", (stile, pt, ph), (pxc - pw * 0.5 + stile * 0.5, py, 0.5 * (z0 + z1)), 0.002, 2, alu, col, root)
        create_beveled_box(f"{prefix}_StileR_{ptag}", (stile, pt, ph), (pxc + pw * 0.5 - stile * 0.5, py, 0.5 * (z0 + z1)), 0.002, 2, alu, col, root)
        create_beveled_box(f"{prefix}_BotRail_{ptag}", (gl_w, pt, bot_rail), (pxc, py, z0 + bot_rail * 0.5), 0.002, 2, alu, col, root)
        create_beveled_box(f"{prefix}_TopRail_{ptag}", (gl_w, pt, top_rail), (pxc, py, z1 - top_rail * 0.5), 0.002, 2, alu, col, root)
        # Glazing gasket trim & clear glass pane
        create_beveled_box(f"{prefix}_GasketB_{ptag}", (gl_w, 0.018, 0.010), (pxc, py, z0 + bot_rail + 0.005), 0.0, 1, seal, col, root)
        create_beveled_box(f"{prefix}_GasketT_{ptag}", (gl_w, 0.018, 0.010), (pxc, py, z1 - top_rail - 0.005), 0.0, 1, seal, col, root)
        _create_glass_pane(f"{prefix}_Glass_{ptag}", (gl_w + 0.004, 0.010, gl_h + 0.004), (pxc, py, gl_zc), mats, col, root)

        # Vertical slim chrome pull handles on BOTH -Y and +Y faces (staying neatly inside ±0.09 m)
        hx = pxc + h_sign * (pw * 0.5 - stile * 0.5)
        for ftag, mdir in [("F", -1.0), ("B", 1.0)]:
            create_handle_bar(f"{prefix}_Pull_{ptag}_{ftag}", "Z", 0.360, 0.007, (hx, py + mdir * (pt * 0.5), 1.060), mdir, 0.030, chr_m, col, root)
    return root


# ---------------------------------------------------------------------------
# 9. Cambodia Louvered Wooden Window (1.40 x 0.18 x 1.35 m, sill Y=±0.115)
# ---------------------------------------------------------------------------
def build_window_cambodia_louver(mats, col, prefix="WCL"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    tk = mats["teak"]
    stl = mats["steel"]
    brs = mats["brass"]

    # Projecting hardwood sill flush at Z=0.000 (extending slightly to Y=±0.115)
    create_beveled_box(f"{prefix}_Sill", (1.400, 0.230, 0.048), (0.0, 0.0, 0.024), 0.004, 2, tk, col, root)
    # Outer jambs & top header (Y ∈ [-0.09, +0.09])
    for tag, sx in [("L", -0.666), ("R", 0.666)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.068, 0.180, 1.302), (sx, 0.0, 0.699), 0.003, 2, tk, col, root, wood_axis="Z")
    create_beveled_box(f"{prefix}_Header", (1.400, 0.180, 0.068), (0.0, 0.0, 1.316), 0.003, 2, tk, col, root)

    # Interior dark-steel vertical security bars (6 bars + 2 horizontal tie bars)
    for bi in range(6):
        bx = -0.525 + bi * (1.050 / 5.0)
        create_cylinder(f"{prefix}_SecBarV_{bi}", 0.007, 0.046, 1.284, (bx, 0.040), 14, 0.0, stl, col, root)
    for hi, hz in enumerate((0.450, 0.880)):
        create_cylinder(
            f"{prefix}_SecBarH_{hi}", 0.006, -0.634, 0.634, (0, 0), 12, 0.0, stl, col, root,
            rot_xyz=(0.0, math.pi * 0.5, 0.0), loc_override=(0.0, 0.040, hz),
        )

    # Twin hardwood louvered shutter leaves closed neatly flush inside frame (Y=-0.025)
    sy = -0.025
    st = 0.036
    z0, z1 = 0.050, 1.280
    sh = z1 - z0
    sw = 0.626
    stile = 0.062
    inner_w = sw - 2.0 * stile
    z_mid = 0.665

    for ltag, sign in [("L", -1.0), ("R", 1.0)]:
        xc = sign * (0.004 + sw * 0.5)
        x_in = xc - sign * (sw * 0.5 - stile * 0.5)
        x_out = xc + sign * (sw * 0.5 - stile * 0.5)

        create_beveled_box(f"{prefix}_StileIn_{ltag}", (stile, st, sh), (x_in, sy, 0.5 * (z0 + z1)), 0.002, 2, tk, col, root, wood_axis="Z")
        create_beveled_box(f"{prefix}_StileOut_{ltag}", (stile, st, sh), (x_out, sy, 0.5 * (z0 + z1)), 0.002, 2, tk, col, root, wood_axis="Z")
        create_beveled_box(f"{prefix}_RailBot_{ltag}", (inner_w, st, 0.082), (xc, sy, z0 + 0.041), 0.002, 2, tk, col, root)
        create_beveled_box(f"{prefix}_RailMid_{ltag}", (inner_w, st, 0.052), (xc, sy, z_mid), 0.002, 2, tk, col, root)
        create_beveled_box(f"{prefix}_RailTop_{ltag}", (inner_w, st, 0.068), (xc, sy, z1 - 0.034), 0.002, 2, tk, col, root)

        # 12 angled wooden louver slats per leaf (6 lower + 6 upper)
        for sec, za, zb in [("Lo", z0 + 0.118, z_mid - 0.058), ("Hi", z_mid + 0.058, z1 - 0.104)]:
            for si in range(6):
                sz = za + (zb - za) * (si / 5.0)
                create_beveled_box(
                    f"{prefix}_Slat_{ltag}_{sec}_{si}",
                    (inner_w + 0.006, 0.044, 0.011),
                    (xc, sy, sz),
                    0.0012, 1, tk, col, root,
                    rot_xyz=(math.radians(36.0), 0.0, 0.0),
                )

        # Brass latches & butt hinges
        create_beveled_box(f"{prefix}_Latch_{ltag}", (0.022, 0.016, 0.058), (sign * 0.032, sy - st * 0.5 - 0.006, z_mid), 0.0015, 1, brs, col, root)
        for hi, hz in enumerate((0.26, 1.06)):
            _create_barrel_hinge(f"{prefix}_Hinge_{ltag}_{hi}", sign * 0.630, sy - st * 0.5, hz, brs, col, root)
    return root


# ---------------------------------------------------------------------------
# 10. Aluminum Sliding Glass Window (1.60 x 0.18 x 1.25 m, projecting sill)
# ---------------------------------------------------------------------------
def build_window_sliding_aluminum(mats, col, prefix="WSA"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    alu = mats["aluminum"]
    seal = mats["door_seal"]
    chr_m = mats["chrome"]

    # Projecting aluminum sill (Z=0.000..0.045, Y ∈ [-0.105, +0.105])
    create_beveled_box(f"{prefix}_Sill", (1.600, 0.210, 0.045), (0.0, 0.0, 0.0225), 0.003, 2, alu, col, root)
    # Perimeter frame (Y ∈ [-0.09, +0.09])
    for tag, sx in [("L", -0.777), ("R", 0.777)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.046, 0.180, 1.205), (sx, 0.0, 0.6475), 0.002, 2, alu, col, root)
    create_beveled_box(f"{prefix}_Header", (1.600, 0.180, 0.048), (0.0, 0.0, 1.226), 0.002, 2, alu, col, root)

    # Sliding track guide ribs
    for ti, ty in enumerate((-0.020, 0.020)):
        create_beveled_box(f"{prefix}_TrackBot_{ti}", (1.508, 0.012, 0.008), (0.0, ty, 0.049), 0.0, 1, seal, col, root)
        create_beveled_box(f"{prefix}_TrackTop_{ti}", (1.508, 0.012, 0.008), (0.0, ty, 1.198), 0.0, 1, seal, col, root)

    # Two overlapping aluminum-framed glass sliding sashes
    sw = 0.790
    z0, z1 = 0.045, 1.202
    sh = z1 - z0
    st = 0.030
    rail = 0.038
    gl_w = sw - 2.0 * rail
    gl_h = sh - 2.0 * rail
    gl_zc = 0.5 * (z0 + z1)

    for ptag, pxc, py in [("L", -0.359, -0.020), ("R", 0.359, 0.020)]:
        create_beveled_box(f"{prefix}_StileL_{ptag}", (rail, st, sh), (pxc - sw * 0.5 + rail * 0.5, py, gl_zc), 0.0015, 2, alu, col, root)
        create_beveled_box(f"{prefix}_StileR_{ptag}", (rail, st, sh), (pxc + sw * 0.5 - rail * 0.5, py, gl_zc), 0.0015, 2, alu, col, root)
        create_beveled_box(f"{prefix}_BotRail_{ptag}", (gl_w, st, rail), (pxc, py, z0 + rail * 0.5), 0.0015, 2, alu, col, root)
        create_beveled_box(f"{prefix}_TopRail_{ptag}", (gl_w, st, rail), (pxc, py, z1 - rail * 0.5), 0.0015, 2, alu, col, root)
        create_beveled_box(f"{prefix}_GasketB_{ptag}", (gl_w, 0.016, 0.008), (pxc, py, z0 + rail + 0.004), 0.0, 1, seal, col, root)
        create_beveled_box(f"{prefix}_GasketT_{ptag}", (gl_w, 0.016, 0.008), (pxc, py, z1 - rail - 0.004), 0.0, 1, seal, col, root)
        _create_glass_pane(f"{prefix}_Glass_{ptag}", (gl_w + 0.004, 0.008, gl_h + 0.004), (pxc, py, gl_zc), mats, col, root)

    # Center vertical sash latch on meeting stile (both faces lightly detailed)
    create_beveled_box(f"{prefix}_CenterLatch_F", (0.020, 0.016, 0.095), (0.0, -0.041, 0.560), 0.002, 2, chr_m, col, root)
    create_beveled_box(f"{prefix}_CenterLatch_B", (0.020, 0.014, 0.080), (0.0, 0.040, 0.560), 0.002, 2, chr_m, col, root)
    return root


# ---------------------------------------------------------------------------
# 11. Clerestory Transom Window (1.60 x 0.18 x 0.48 m)
# ---------------------------------------------------------------------------
def build_window_clerestory(mats, col, prefix="WCL_T"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    stl = mats["steel"]
    seal = mats["door_seal"]

    # Outer charcoal frame (1.600 x 0.180 x 0.480 m)
    create_beveled_box(f"{prefix}_Sill", (1.600, 0.180, 0.040), (0.0, 0.0, 0.020), 0.002, 2, stl, col, root)
    create_beveled_box(f"{prefix}_Header", (1.600, 0.180, 0.040), (0.0, 0.0, 0.460), 0.002, 2, stl, col, root)
    for tag, sx in [("L", -0.779), ("R", 0.779)]:
        create_beveled_box(f"{prefix}_Jamb_{tag}", (0.042, 0.180, 0.400), (sx, 0.0, 0.240), 0.002, 2, stl, col, root)

    # Two vertical mullions dividing opening into 3 equal crisp panes
    opening_w = 1.516
    mull_w = 0.036
    pane_w = (opening_w - 2.0 * mull_w) / 3.0
    for mi, mx in enumerate((-pane_w * 0.5 - mull_w * 0.5, pane_w * 0.5 + mull_w * 0.5)):
        create_beveled_box(f"{prefix}_Mullion_{mi}", (mull_w, 0.104, 0.400), (mx, 0.0, 0.240), 0.002, 2, stl, col, root)
    for pi, px in enumerate((-pane_w - mull_w, 0.0, pane_w + mull_w)):
        _create_glass_pane(f"{prefix}_Glass_{pi}", (pane_w + 0.004, 0.010, 0.392), (px, 0.0, 0.240), mats, col, root)
        for s_tag, sz in [("Bot", 0.045), ("Top", 0.435)]:
            create_beveled_box(f"{prefix}_Seal_{pi}_{s_tag}", (pane_w, 0.020, 0.010), (px, 0.0, sz), 0.0, 1, seal, col, root)
    return root


# ---------------------------------------------------------------------------
# 12. Classroom Wall Segment (2.00 x 0.16 x 3.00 m + baseboards both sides)
# ---------------------------------------------------------------------------
def build_wall_segment_plain(mats, col, prefix="WSP"):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    link_to_collection(root, col)

    # Matte plaster core (zero bevel on X ends so adjacent segments tile flush)
    create_beveled_box(
        f"{prefix}_Plaster", (2.000, 0.160, 3.000), (0.0, 0.0, 1.500),
        0.0, 1, mats["wall_plaster"], col, root, uv_scale=(0.50, 0.33),
    )
    # Dark baseboards on BOTH -Y and +Y faces (Z=0.000..0.100)
    for ftag, sy in [("F", -0.084), ("B", 0.084)]:
        create_beveled_box(
            f"{prefix}_Baseboard_{ftag}", (2.000, 0.008, 0.100), (0.0, sy, 0.050),
            0.0, 1, mats["baseboard_dark"], col, root,
        )
    return root


ARCH_BUILDERS = {
    "tile_khmer_pattern": build_tile_khmer_pattern,
    "tile_ceramic_kh": build_tile_ceramic_kh,
    "tile_terrazzo": build_tile_terrazzo,
    "tile_wood_plank": build_tile_wood_plank,
    "tile_lab_slate": build_tile_lab_slate,
    "door_cambodia_double": build_door_cambodia_double,
    "door_classroom_single": build_door_classroom_single,
    "door_sliding_glass": build_door_sliding_glass,
    "window_cambodia_louver": build_window_cambodia_louver,
    "window_sliding_aluminum": build_window_sliding_aluminum,
    "window_clerestory": build_window_clerestory,
    "wall_segment_plain": build_wall_segment_plain,
}
