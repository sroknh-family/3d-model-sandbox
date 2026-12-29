"""
Step 2: Build All 13 Studio-Grade VRoid / Zepeto Form-1 Modular Hair & Modern Academy/Streetwear Wardrobe GLBs
directly from calibrated Teen Student Master Bodies (`studio_form1_master.blend`).

Reads read-only:
  - blender/sources/studio_form1_master.blend (MasterBody_Classic [Boy], MasterBody_Soft [Girl])
  - blender/sources/studio_landmarks.json
  - blender/studio_human_core.py (canonical materials, face-set helpers, _make_anime_hair_lock, export, studio renderer)

Outputs (all <= 120,000 bytes, 0 animations, exact 22-bone SharedRig matching base_human.glb):
  Hair (4, Head bone, matte-satin M_HumanHair, multi-lock sculpted anime ribbons):
    1. public/avatars/hair/hair_form_short.glb     (K-Pop / VRoid Two-Block Curtain Crop)
    2. public/avatars/hair/hair_form_bob.glb       (Zepeto Airy Layered Bob)
    3. public/avatars/hair/hair_form_long.glb      (VRoid Flowing Anime Long Waves)
    4. public/avatars/hair/hair_form_ponytail.glb  (Anime High Ponytail + #E8566D Accent Ribbon)
  Tops (3, hides region_torso + region_upper_arms, tintable M_ShirtWhite + M_HumanSkin continuations):
    5. public/avatars/clothes/shirt_form_school.glb  (Academy Uniform Shirt + Sculpted #2B3E74 Tie + Gold Clip)
    6. public/avatars/clothes/shirt_form_tee.glb     (Streetwear Crew Tee clearing trousers buckle)
    7. public/avatars/clothes/shirt_form_hoodie.glb  (Streetwear Hoodie w/ 3/4 sleeves & ribbed hem)
  Bottoms (3, tintable M_PantsNavy + M_PantsWaist + M_HumanSkin continuations):
    8. public/avatars/clothes/pants_form_trousers.glb (Slim Teen Academy Slacks w/ recessed belt)
    9. public/avatars/clothes/pants_form_skirt.glb    (High-Waist Anime Pleated Skirt + Safety Shorts)
   10. public/avatars/clothes/pants_form_shorts.glb   (Modern Casual Above-Knee Teen Shorts w/ Cuff)
  Shoes & Glasses (3):
   11. public/avatars/shoes/shoes_form_loafers.glb    (Dark Brown Academy Loafers + White Crew Socks, minY=0)
   12. public/avatars/shoes/shoes_form_sneakers.glb   (Chunky Streetwear Sneakers + Ankle Socks, minY=0)
   13. public/avatars/glasses/glasses_form_round.glb  (Slim Round Anime Glasses fitted to studio_landmarks.json)

QA Render:
  - blender/studio_human_wardrobe_check.png (1920x960, 4x2 grid testing BOTH Boy & Girl in all 8 scenarios)

Run:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
    /Users/asuna/Documents/eKYC/fun-thing/classroom-sandbox-3d-studio/avatar-sandbox-app/blender/build_studio_human_wardrobe.py
"""

import json
import math
import os
import struct
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from cartoon_rig_core import (  # noqa: E402
    SHARED_BONES,
    HAIR_DIR,
    CLOTHES_DIR,
    SHOES_DIR,
    GLASSES_DIR,
    BASES_DIR,
    create_shared_rig,
    bind_rigid,
    get_col,
    link,
    smooth_and_mat,
    smoothstep,
    join_objs,
)
from studio_human_core import (  # noqa: E402
    MASTER_BLEND_PATH,
    LANDMARKS_JSON_PATH,
    FACE_SET_REGIONS,
    NON_DEFORM_BONES,
    make_studio_mat,
    build_studio_materials,
    get_face_set_array,
    build_vert_face_sets,
    _build_body_bvh,
    _make_anime_hair_lock,
    export_studio_glb,
    setup_studio_scene,
    point_studio_cam,
    render_studio,
)

MAX_BYTES = 120_000
EXPECTED_BONES = [
    "Hips", "Spine", "Chest", "Neck", "Head", "Ear.L", "Ear.R",
    "UpperArm.L", "LowerArm.L", "Hand.L",
    "UpperArm.R", "LowerArm.R", "Hand.R",
    "Tail_01", "Tail_02", "Tail_03",
    "Thigh.L", "Shin.L", "Foot.L",
    "Thigh.R", "Shin.R", "Foot.R",
]

# Catalog region-hiding map (mirrors data/avatar-catalog.json for exact runtime QA testing)
ITEM_HIDES = {
    "hair_form_short": ["region_default_hair"],
    "hair_form_bob": ["region_default_hair"],
    "hair_form_long": ["region_default_hair"],
    "hair_form_ponytail": ["region_default_hair"],
    "glasses_form_round": [],
    "shirt_form_school": ["region_torso", "region_upper_arms"],
    "shirt_form_tee": ["region_torso", "region_upper_arms"],
    "shirt_form_hoodie": ["region_torso", "region_upper_arms"],
    "pants_form_trousers": ["region_pelvis", "region_thighs", "region_shins"],
    "pants_form_skirt": ["region_pelvis", "region_thighs"],
    "pants_form_shorts": ["region_pelvis", "region_thighs"],
    "shoes_form_sneakers": ["region_feet"],
    "shoes_form_loafers": ["region_feet"],
}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24


def build_wardrobe_materials():
    """Canonical VRoid / Zepeto Form-1 wardrobe PBR material set with exact required tint target names."""
    mats = build_studio_materials()
    # Accent hair ribbon/band (#E8566D coral-rose!)
    mats["hair_band"] = make_studio_mat("M_HairBand", "#E8566D", roughness=0.54, spec=0.26, coat=0.04)
    # Academy uniform tie (#2B3E74 deep navy) + gold tie clip & crisp subtle stripe
    mats["tie_accent"] = make_studio_mat("M_TieAccent", "#2B3E74", roughness=0.48, spec=0.30, coat=0.05)
    mats["tie_stripe"] = make_studio_mat("M_TieStripe", "#DCE3F2", roughness=0.44, spec=0.32, coat=0.04)
    mats["tie_clip"] = make_studio_mat("M_TieClip", "#E0BC60", roughness=0.20, spec=0.82, coat=0.12, metallic=0.90)
    # Shirts & Hoodies
    mats["button"] = make_studio_mat("M_ShirtButton", "#E9EEF5", roughness=0.34, spec=0.45, coat=0.08)
    mats["drawstring"] = make_studio_mat("M_Drawstring", "#F3EDE2", roughness=0.78, spec=0.14, coat=0.0)
    # Bottoms accents
    mats["belt_leather"] = make_studio_mat("M_BeltLeather", "#2A201B", roughness=0.44, spec=0.36, coat=0.06)
    mats["belt_gold"] = make_studio_mat("M_BeltGold", "#D8B458", roughness=0.22, spec=0.78, coat=0.10, metallic=0.88)
    mats["safety_shorts"] = make_studio_mat("M_SafetyShorts", "#1B222E", roughness=0.78, spec=0.14, coat=0.0)
    mats["skirt_trim"] = make_studio_mat("M_SkirtTrim", "#F0F4FA", roughness=0.72, spec=0.18, coat=0.0)
    # Crisp White Socks (#F7F8FC)
    mats["sock_white"] = make_studio_mat("M_SockWhite", "#F7F8FC", roughness=0.78, spec=0.14, coat=0.0)
    # Chunky Streetwear Sneakers (bright sky-blue + coral accent!)
    mats["snk_upper"] = make_studio_mat("M_SneakerUpper", "#F3F6FB", roughness=0.60, spec=0.22, coat=0.02)
    mats["snk_accent"] = make_studio_mat("M_SneakerAccent", "#3EA4F8", roughness=0.50, spec=0.28, coat=0.04)
    mats["snk_coral"] = make_studio_mat("M_SneakerCoral", "#F06278", roughness=0.52, spec=0.26, coat=0.03)
    mats["snk_sole"] = make_studio_mat("M_SneakerSole", "#FAFBFD", roughness=0.64, spec=0.18, coat=0.0)
    mats["snk_outsole"] = make_studio_mat("M_SneakerOutsole", "#333A48", roughness=0.84, spec=0.12, coat=0.0)
    # Glossy Dark Brown Leather Academy Loafers
    mats["lfr_leather"] = make_studio_mat("M_LoaferLeather", "#42261A", roughness=0.24, spec=0.54, coat=0.24)
    mats["lfr_sole"] = make_studio_mat("M_LoaferSole", "#1E1410", roughness=0.72, spec=0.16, coat=0.0)
    # Slim Metallic Round Anime Glasses
    mats["gls_metal"] = make_studio_mat("M_GlassMetal", "#282D38", roughness=0.22, spec=0.82, coat=0.14, metallic=0.90)
    gls_lens = make_studio_mat("M_GlassLens", "#DCEBF8", roughness=0.06, spec=0.85, coat=0.45, metallic=0.0)
    bsdf = gls_lens.node_tree.nodes.get("Principled BSDF")
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = 0.14
    if hasattr(gls_lens, "blend_method"):
        gls_lens.blend_method = 'BLEND'
    mats["gls_lens"] = gls_lens
    return mats


# ---------------------------------------------------------------------------
# Master Body Loading, Dual-Body Outer Envelope & Barycentric Weight Transfer
# ---------------------------------------------------------------------------
class MasterContext:
    """Loads Teen Boy (Classic) & Teen Girl (Soft) master bodies, dual BVHs, envelope & weights."""

    def __init__(self, landmarks):
        self.landmarks = landmarks
        self.col_ref = get_col("_MastersRef")
        with bpy.data.libraries.load(MASTER_BLEND_PATH, link=False) as (df, dt):
            dt.objects = ["MasterBody_Classic", "MasterBody_Soft"]

        self.classic = bpy.data.objects["MasterBody_Classic"]
        self.soft = bpy.data.objects["MasterBody_Soft"]
        for obj in (self.classic, self.soft):
            link(obj, self.col_ref)
            for m in list(obj.modifiers):
                if m.type == 'ARMATURE':
                    obj.modifiers.remove(m)
            obj.parent = None
            obj.matrix_world.identity()

        self.fs_vals = get_face_set_array(self.classic.data)
        self.vfs = build_vert_face_sets(self.classic.data, self.fs_vals)

        # Shared anatomical anchor averages (measured directly from studio_landmarks.json!)
        lm_c, lm_s = landmarks["classic"], landmarks["soft"]
        self.head_ctr = 0.5 * (Vector(lm_c["head_center"]) + Vector(lm_s["head_center"]))
        self.brow_z = max(lm_c["brow_z"], lm_s["brow_z"])
        self.crown_z = max(lm_c["crown_z"], lm_s["crown_z"])
        self.chin_z = min(lm_c["chin_z"], lm_s["chin_z"])
        self.eye_z = 0.5 * (lm_c["eye_L"][2] + lm_s["eye_L"][2])
        self.ear_z = 0.5 * (lm_c["ear_L"][2] + lm_s["ear_L"][2])
        self.ear_x = max(abs(lm_c["ear_L"][0]), abs(lm_s["ear_L"][0]))
        self.sh_L = 0.5 * (Vector(lm_c["shoulder_L"]) + Vector(lm_s["shoulder_L"]))
        self.el_L = 0.5 * (Vector(lm_c["elbow_L"]) + Vector(lm_s["elbow_L"]))
        self.wr_L = 0.5 * (Vector(lm_c["wrist_L"]) + Vector(lm_s["wrist_L"]))
        self.waist_z = 0.5 * (lm_c["waist_z"] + lm_s["waist_z"])
        self.hip_z = 0.5 * (lm_c["hip_z"] + lm_s["hip_z"])
        self.knee_z = 0.5 * (lm_c["knee_z"] + lm_s["knee_z"])
        self.ankle_z = 0.5 * (lm_c["ankle_z"] + lm_s["ankle_z"])

        # Exact dual-body BVHs
        self.bvh_c_all = _build_body_bvh(self.classic)
        self.bvh_s_all = _build_body_bvh(self.soft)
        head_noear = FACE_SET_REGIONS["region_head"] - {29}
        self.bvh_c_skull_only = self._build_include_bvh(self.classic, head_noear)
        self.bvh_s_skull_only = self._build_include_bvh(self.soft, head_noear)
        self.bvh_c_head = self._build_include_bvh(self.classic, FACE_SET_REGIONS["region_head"])
        self.bvh_s_head = self._build_include_bvh(self.soft, FACE_SET_REGIONS["region_head"])
        trunk_fs = {259, 258, 256, 257}
        self.bvh_c_trunk = self._build_include_bvh(self.classic, trunk_fs)
        self.bvh_s_trunk = self._build_include_bvh(self.soft, trunk_fs)
        self.bvh_c_neck = self._build_include_bvh(self.classic, {6})
        self.bvh_s_neck = self._build_include_bvh(self.soft, {6})
        self.bvh_c_forearm = self._build_include_bvh(self.classic, {262})
        self.bvh_s_forearm = self._build_include_bvh(self.soft, {262})

        # Precompute classic per-vertex bone weights & region-specific triangulated BVHs
        self._build_weight_transfer_cache()

        # Build shared outer max-envelope mesh (3,513 verts, identical topology to MasterBody_Classic)
        self.env = self._build_dual_envelope_mesh()
        self.bvh_env = _build_body_bvh(self.env)
        self.bvh_env_trunk = self._build_include_bvh(self.env, trunk_fs)

        # Shared garment BVHs populated during sequential build for cross-garment clearance
        self.trousers_bvh = None
        self.skirt_bvh = None
        self.hood_bvh = None

    def _build_include_bvh(self, body, include_fs):
        me = body.data
        fs = get_face_set_array(me)
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        del_faces = [bm.faces[i] for i, v in enumerate(fs) if v not in include_fs]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh

    def _build_weight_bvh_subset(self, include_fs=None):
        me = self.classic.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        orig_layer = bm.verts.layers.int.new("orig_vi")
        for i, v in enumerate(bm.verts):
            v[orig_layer] = i
        if include_fs is not None:
            del_faces = [bm.faces[i] for i, fv in enumerate(self.fs_vals) if fv not in include_fs]
            if del_faces:
                bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.faces.ensure_lookup_table()
        tris = []
        for f in bm.faces:
            vs = list(f.verts)
            tris.append((
                (vs[0].co.copy(), vs[1].co.copy(), vs[2].co.copy()),
                (vs[0][orig_layer], vs[1][orig_layer], vs[2][orig_layer]),
            ))
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh, tris

    def _build_weight_transfer_cache(self):
        me = self.classic.data
        vg_names = [vg.name for vg in self.classic.vertex_groups]
        self.vert_weights = []
        for v in me.vertices:
            wd = {}
            for g in v.groups:
                bn = vg_names[g.group]
                if bn not in NON_DEFORM_BONES and g.weight > 1e-4:
                    wd[bn] = g.weight
            self.vert_weights.append(wd)

        self.w_bvh_all, self.w_tris_all = self._build_weight_bvh_subset(None)
        self.w_bvh_upper, self.w_tris_upper = self._build_weight_bvh_subset({6, 259, 258, 260, 263, 262})
        self.w_bvh_lower, self.w_tris_lower = self._build_weight_bvh_subset({259, 258, 256, 257, 288})

    def _local_axis_center(self, vi, p):
        s = self.vfs[vi]
        sx = 1.0 if p.x >= 0.0 else -1.0
        if (260 in s) or (263 in s):
            a = Vector((sx * abs(self.sh_L.x), self.sh_L.y, self.sh_L.z))
            b = Vector((sx * abs(self.el_L.x), self.el_L.y, self.el_L.z))
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-8)))
            return a + ab * t
        if 262 in s:
            a = Vector((sx * abs(self.el_L.x), self.el_L.y, self.el_L.z))
            b = Vector((sx * abs(self.wr_L.x), self.wr_L.y, self.wr_L.z))
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-8)))
            return a + ab * t
        if 256 in s:
            a = Vector((sx * 0.044, -0.008, self.hip_z))
            b = Vector((sx * 0.047, -0.014, self.knee_z))
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-8)))
            return a + ab * t
        if 257 in s:
            a = Vector((sx * 0.047, -0.014, self.knee_z))
            b = Vector((sx * 0.042, 0.003, self.ankle_z))
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-8)))
            return a + ab * t
        return Vector((0.0, -0.016, p.z))

    def _build_dual_envelope_mesh(self):
        """Construct smooth outer max-envelope mesh enclosing BOTH Boy (Classic) and Girl (Soft) cleanly."""
        env = self.classic.copy()
        env.data = self.classic.data.copy()
        env.name = "MasterBody_Env"
        env.data.name = "MasterBody_Env_Mesh"
        link(env, self.col_ref)

        mc = self.classic.data
        ms = self.soft.data
        me = env.data

        for vi in range(len(me.vertices)):
            pc = mc.vertices[vi].co
            ps = ms.vertices[vi].co
            pmid = 0.5 * (pc + ps)
            ctr = self._local_axis_center(vi, pmid)
            dc = pc - ctr
            ds = ps - ctr
            rc = dc.length
            rs = ds.length
            if rc >= rs:
                w = smoothstep(0.0, 0.006, rc - rs)
                p_out = ps.lerp(pc, 0.5 + 0.5 * w)
            else:
                w = smoothstep(0.0, 0.006, rs - rc)
                p_out = pc.lerp(ps, 0.5 + 0.5 * w)
            me.vertices[vi].co = p_out
        me.update()

        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        garment_fs = {259, 258, 260, 263, 262, 256, 257}
        sm_verts = [bm.verts[vi] for vi, s in enumerate(self.vfs) if s & garment_fs]
        for _ in range(2):
            bmesh.ops.smooth_vert(bm, verts=sm_verts, factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in sm_verts:
            p = v.co
            for bvh in (self.bvh_c_all, self.bvh_s_all):
                loc, norm, _, _ = bvh.find_nearest(p)
                if loc is not None and norm.length > 1e-6:
                    n = norm.normalized()
                    sd = (p - loc).dot(n)
                    if sd < 0.0006:
                        p = p + n * (0.0006 - sd)
            v.co = p
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.update()
        return env

    def make_blend_body(self, w_soft=0.5):
        """Return a new Mesh copy blending `(1 - w_soft) * Classic + w_soft * Soft` (for bare-skin seams)."""
        me = self.classic.data.copy()
        mc = self.classic.data
        ms = self.soft.data
        for vi in range(len(me.vertices)):
            me.vertices[vi].co = mc.vertices[vi].co.lerp(ms.vertices[vi].co, w_soft)
        me.update()
        return me

    def sample_dual_skull(self, direction, origin=None):
        """Raycast inward against BOTH Classic and Soft pure skulls (no ears, no neck/shoulders)."""
        ctr = Vector(origin) if origin is not None else self.head_ctr
        d = direction.normalized()
        p_out = ctr + d * 0.25
        best_p = None
        best_r2 = -1.0
        for bvh in (self.bvh_c_skull_only, self.bvh_s_skull_only):
            loc, _, _, _ = bvh.ray_cast(p_out, -d, 0.24)
            if loc is None:
                loc, _, _, _ = bvh.ray_cast(ctr, d, 0.20)
            if loc is not None:
                r2 = (loc - ctr).length_squared
                if r2 > best_r2:
                    best_r2 = r2
                    best_p = loc
        return best_p if best_p is not None else ctr + d * 0.062

    def lock_pt(self, az_deg, z, clearance, hw, th, pull_xy=1.0):
        """Place an anime hair lock control point cleanly over BOTH Classic & Soft skulls."""
        hc = self.head_ctr
        az = math.radians(az_deg)
        dx = math.sin(az) * 0.062
        dy = -math.cos(az) * 0.068
        dz = (z - hc.z)
        d = Vector((dx, dy, dz)).normalized()
        surf = self.sample_dual_skull(d, hc)
        if z >= hc.z - 0.018:
            p = surf + d * clearance
            p.z = z
            d2 = (p - hc).normalized()
            s2 = self.sample_dual_skull(d2, hc)
            if (p - hc).length < (s2 - hc).length + clearance * 0.88:
                p = s2 + d2 * clearance
        else:
            d_mid = Vector((math.sin(az) * 0.062, -math.cos(az) * 0.068, -0.008)).normalized()
            s_mid = self.sample_dual_skull(d_mid, hc)
            rad_xy = math.hypot(s_mid.x, s_mid.y - hc.y) * pull_xy + clearance
            p = Vector((math.sin(az) * rad_xy, hc.y - math.cos(az) * rad_xy, z))
            d_chk = (p - hc).normalized()
            s_chk = self.sample_dual_skull(d_chk, hc)
            min_safe = (s_chk - hc).length + max(0.007, clearance * 0.72)
            if (p - hc).length < min_safe:
                p = hc + d_chk * min_safe
        return (p.x, p.y, p.z, hw, th)

    def push_outside_bvhs(self, bm_or_mesh, bvhs, min_clear=0.004, vert_filter=None, smooth_iters=0):
        """Push vertices cleanly outside all given BVHs so signed distance >= min_clear."""
        is_bm = isinstance(bm_or_mesh, bmesh.types.BMesh)
        bm = bm_or_mesh if is_bm else bmesh.new()
        if not is_bm:
            bm.from_mesh(bm_or_mesh)
        bm.verts.ensure_lookup_table()
        verts = [v for v in bm.verts if vert_filter is None or vert_filter(v.co)]
        for _ in range(2):
            for v in verts:
                p = v.co
                for bvh in bvhs:
                    loc, norm, _, _ = bvh.find_nearest(p)
                    if loc is not None and norm.length > 1e-6:
                        n = norm.normalized()
                        sd = (p - loc).dot(n)
                        if sd < min_clear:
                            p = p + n * (min_clear - sd)
                v.co = p
            if smooth_iters > 0:
                bmesh.ops.smooth_vert(bm, verts=verts, factor=0.22, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in verts:
            p = v.co
            for bvh in bvhs:
                loc, norm, _, _ = bvh.find_nearest(p)
                if loc is not None and norm.length > 1e-6:
                    n = norm.normalized()
                    sd = (p - loc).dot(n)
                    if sd < min_clear:
                        p = p + n * (min_clear - sd)
            v.co = p
        if not is_bm:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(bm_or_mesh)
            bm.free()
            bm_or_mesh.update()

    def query_barycentric_weights(self, p, allowed_bones=None, domain="all"):
        """Exact barycentric vertex-weight interpolation from uncut rigged MasterBody_Classic."""
        if domain == "upper":
            bvh, tris = self.w_bvh_upper, self.w_tris_upper
        elif domain == "lower":
            bvh, tris = self.w_bvh_lower, self.w_tris_lower
        else:
            bvh, tris = self.w_bvh_all, self.w_tris_all
        loc, _, tri_idx, _ = bvh.find_nearest(p)
        if loc is None:
            return {"Hips": 1.0}
        (a, b, c), (ia, ib, ic) = tris[tri_idx]
        v0 = b - a
        v1 = c - a
        v2 = loc - a
        d00 = v0.dot(v0)
        d01 = v0.dot(v1)
        d11 = v1.dot(v1)
        d20 = v2.dot(v0)
        d21 = v2.dot(v1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) < 1e-12:
            bw = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
        else:
            v_c = (d11 * d20 - d01 * d21) / denom
            w_c = (d00 * d21 - d01 * d20) / denom
            u_c = 1.0 - v_c - w_c
            u_c = max(0.0, min(1.0, u_c))
            v_c = max(0.0, min(1.0, v_c))
            w_c = max(0.0, min(1.0, w_c))
            s = u_c + v_c + w_c
            bw = (u_c / s, v_c / s, w_c / s) if s > 1e-8 else (1.0, 0.0, 0.0)

        acc = {}
        for vi, weight in ((ia, bw[0]), (ib, bw[1]), (ic, bw[2])):
            if weight <= 1e-6:
                continue
            for bn, bw_val in self.vert_weights[vi].items():
                if allowed_bones is not None and bn not in allowed_bones:
                    continue
                acc[bn] = acc.get(bn, 0.0) + bw_val * weight

        if not acc:
            for vi, weight in ((ia, bw[0]), (ib, bw[1]), (ic, bw[2])):
                for bn, bw_val in self.vert_weights[vi].items():
                    acc[bn] = acc.get(bn, 0.0) + bw_val * weight

        top4 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
        tot = sum(val for _, val in top4)
        if tot <= 1e-6:
            return {"Hips": 1.0}
        return {k: val / tot for k, val in top4 if val / tot > 1e-4}

    def bind_with_transferred_weights(self, obj, arm, allowed_bones_fn=None, override_fn=None, domain="all"):
        """Bind mesh object to canonical 22-bone SharedRig using barycentric master weights."""
        obj.vertex_groups.clear()
        vg_map = {bn: obj.vertex_groups.new(name=bn) for bn, _, _, _, _ in SHARED_BONES}
        for v in obj.data.vertices:
            wd = override_fn(v.co) if override_fn is not None else None
            if wd is None:
                allowed = allowed_bones_fn(v.co) if allowed_bones_fn is not None else None
                wd = self.query_barycentric_weights(v.co, allowed_bones=allowed, domain=domain)
            top4 = sorted(wd.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(val for _, val in top4)
            if tot <= 1e-6:
                vg_map["Hips"].add([v.index], 1.0, 'REPLACE')
            else:
                for bn, val in top4:
                    if val / tot > 1e-4:
                        vg_map[bn].add([v.index], val / tot, 'REPLACE')
        obj.parent = arm
        mod = obj.modifiers.new("Armature", type='ARMATURE')
        mod.object = arm

    def transfer_custom_normals(self, obj, ref_obj=None):
        """Apply DATA_TRANSFER CUSTOM_NORMAL from uncut master body so skin seams disappear."""
        ref = ref_obj or self.classic
        arm_mod = next((m for m in obj.modifiers if m.type == 'ARMATURE'), None)
        if arm_mod:
            arm_mod.show_viewport = False
        dt = obj.modifiers.new("TransferNormals", type='DATA_TRANSFER')
        dt.object = ref
        dt.use_loop_data = True
        dt.data_types_loops = {'CUSTOM_NORMAL'}
        dt.loop_mapping = 'POLYINTERP_NEAREST'
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_move_to_index(modifier=dt.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dt.name)
        if arm_mod:
            arm_mod.show_viewport = True


# ---------------------------------------------------------------------------
# Generic Mesh Sculpting & Extraction Helpers
# ---------------------------------------------------------------------------
def _make_tube(name, pts_r, mat, col, segs=10, closed=False, cap_ends=True):
    """Build smooth circular/elliptical tube loft along [(x,y,z,rx[,ry]), ...]."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    n = len(pts_r)
    rings = []
    for i, item in enumerate(pts_r):
        p = Vector(item[:3])
        rx = item[3]
        ry = item[4] if len(item) > 4 else rx
        if closed:
            tang = (Vector(pts_r[(i + 1) % n][:3]) - Vector(pts_r[(i - 1) % n][:3])).normalized()
        elif i == 0:
            tang = (Vector(pts_r[1][:3]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts_r[-2][:3])).normalized()
        else:
            tang = (Vector(pts_r[i + 1][:3]) - Vector(pts_r[i - 1][:3])).normalized()
        if tang.length < 1e-6:
            tang = Vector((0, 0, 1))
        ref = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        su = tang.cross(ref).normalized()
        sv = tang.cross(su).normalized()
        rings.append([
            bm.verts.new(p + su * (rx * math.cos((s / segs) * 2.0 * math.pi))
                           + sv * (ry * math.sin((s / segs) * 2.0 * math.pi)))
            for s in range(segs)
        ])
    limit = n if closed else n - 1
    for i in range(limit):
        ra, rb = rings[i], rings[(i + 1) % n]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    if not closed and cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _make_loft(name, rings_pts, mat, col, cap_start=False, cap_end=False):
    """Build smooth quad loft from list of equal-length rings of 3D points."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    bm_rings = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings_pts]
    n_s = len(bm_rings[0])
    for i in range(len(bm_rings) - 1):
        ra, rb = bm_rings[i], bm_rings[i + 1]
        for s in range(n_s):
            sn = (s + 1) % n_s
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    if cap_start:
        bm.faces.new(list(reversed(bm_rings[0])))
    if cap_end:
        bm.faces.new(bm_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _extract_fs_bmesh(src_mesh, fs_vals, keep_fs):
    """Extract only polygons whose `.sculpt_face_set` is in `keep_fs` into a fresh BMesh."""
    bm = bmesh.new()
    bm.from_mesh(src_mesh)
    bm.faces.ensure_lookup_table()
    del_faces = [bm.faces[i] for i, v in enumerate(fs_vals) if v not in keep_fs]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _bisect_clip(bm, plane_co, plane_no, clear_outer=True, clear_inner=False, vert_pred=None):
    """Cleanly slice bmesh with a plane (optionally only on faces matching vert_pred)."""
    if vert_pred is not None:
        faces = [f for f in bm.faces if any(vert_pred(v.co) for v in f.verts)]
        edges = list({e for f in faces for e in f.edges})
        verts = list({v for f in faces for v in f.verts})
        geom = verts + edges + faces
    else:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    if not geom:
        return
    bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-5,
        plane_co=Vector(plane_co),
        plane_no=Vector(plane_no).normalized(),
        use_snap_center=False,
        clear_outer=clear_outer,
        clear_inner=clear_inner,
    )


def _extrude_boundary_return(bm, edge_pred, offset_fn):
    """Extrude matching open boundary edges inward/upward to create solid folded cloth hems."""
    b_edges = [e for e in bm.edges if e.is_boundary and edge_pred(0.5 * (e.verts[0].co + e.verts[1].co))]
    if not b_edges:
        return
    res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
    ext_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in ext_verts:
        v.co = offset_fn(v.co)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _mesh_to_obj(name, bm, mat, col):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


def _project_panel_onto_bvh(name, u_vals, z_vals, bvh, proud_fn, mat, col, thick=0.0025):
    """Project a clean 2D (x, z) garment patch (placket, pocket) directly onto a front garment BVH."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link(obj, col)
    bm = bmesh.new()
    nu, nz = len(u_vals), len(z_vals)
    front_grid = []
    back_grid = []
    for iz, z in enumerate(z_vals):
        f_row, b_row = [], []
        for iu, x in enumerate(u_vals):
            loc, norm, _, _ = bvh.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
            if loc is None:
                loc, norm, _, _ = bvh.find_nearest(Vector((x, -0.09, z)))
            n = norm.normalized() if (norm is not None and norm.length > 1e-5) else Vector((0.0, -1.0, 0.0))
            if n.y > 0.0:
                n = -n
            p_off = proud_fn(iu / max(nu - 1, 1), iz / max(nz - 1, 1))
            f_row.append(bm.verts.new(loc + n * p_off))
            b_row.append(bm.verts.new(loc - n * thick))
        front_grid.append(f_row)
        back_grid.append(b_row)

    for iz in range(nz - 1):
        for iu in range(nu - 1):
            bm.faces.new((front_grid[iz][iu], front_grid[iz][iu + 1],
                          front_grid[iz + 1][iu + 1], front_grid[iz + 1][iu]))
    for iu in range(nu - 1):
        bm.faces.new((back_grid[0][iu], back_grid[0][iu + 1], front_grid[0][iu + 1], front_grid[0][iu]))
        bm.faces.new((front_grid[-1][iu], front_grid[-1][iu + 1], back_grid[-1][iu + 1], back_grid[-1][iu]))
    for iz in range(nz - 1):
        bm.faces.new((back_grid[iz][0], front_grid[iz][0], front_grid[iz + 1][0], back_grid[iz + 1][0]))
        bm.faces.new((front_grid[iz][-1], back_grid[iz][-1], back_grid[iz + 1][-1], front_grid[iz + 1][-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(obj, mat)
    return obj


# ---------------------------------------------------------------------------
# A. 4 STYLISH MULTI-LOCK SCULPTED ANIME / ZEPETO HAIRSTYLES (M_HumanHair)
# ---------------------------------------------------------------------------
def _make_dual_anime_crown(name, ctx, mat, col, front_z, side_z, back_z,
                           crown_thick=0.0125, part_az=-0.26, ripple_amp=0.0014,
                           segs_u=22, rings_v=8, back_gather=0.0):
    """Silky soft airy volume crown base fitted over BOTH Classic & Soft skulls.
    Front hairline sits HIGH (`front_z ~ brow_z + 0.036`) with a gentle part notch so bright
    forehead skin peeks cleanly through airy parted anime bangs — ZERO dark cap shelf!"""
    hc = ctx.head_ctr
    top_pt = ctx.sample_dual_skull(Vector((0.0, 0.0, 1.0)), hc)
    skull_rz = max(0.056, top_pt.z - hc.z)

    mesh = bpy.data.meshes.new(name)
    cap = bpy.data.objects.new(name, mesh)
    link(cap, col)
    bm = bmesh.new()

    rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi  # 0=+X(L), pi/2=+Y(back), -pi/2=-Y(front)
            c_phi, s_phi = math.cos(phi), math.sin(phi)
            front_w = max(0.0, -s_phi)
            back_w = max(0.0, s_phi)
            side_w = abs(c_phi)
            ang_front = math.atan2(c_phi, -s_phi)

            rim_z = (front_z * front_w + back_z * back_w + side_z * side_w) / max(front_w + back_w + side_w, 1e-4)
            if front_w > 0.10:
                rim_z += 0.0085 * math.exp(-(((ang_front - part_az) / 0.24) ** 2)) * front_w
            # Lift subtly over ears when side_z is ear-level
            if side_w > 0.65 and back_w < 0.35:
                rim_z += 0.006 * (side_w ** 2.0) * (1.0 - back_w)

            nz_rim = max(-0.85, min(0.85, (rim_z - hc.z) / skull_rz))
            theta_rim = math.asin(nz_rim)
            theta = theta_rim + t * (math.pi * 0.478 - theta_rim)
            d = Vector((math.cos(theta) * c_phi, math.cos(theta) * s_phi, math.sin(theta))).normalized()
            surf = ctx.sample_dual_skull(d, hc)

            ripple = ripple_amp * math.sin(phi * 10.0) * math.sin(t * math.pi)
            gather = back_gather * back_w * smoothstep(0.32, 0.85, t)
            thick = (
                0.0046 + crown_thick * math.sin(t * math.pi * 0.78)
                + 0.0030 * back_w * (1.0 - 0.30 * t)
                + 0.0030 * (t ** 1.2) + ripple + gather
            )
            ring.append(bm.verts.new(surf + d * thick))
        rings.append(ring)

    crown_v = bm.verts.new(Vector((0.0, hc.y + 0.002, top_pt.z + crown_thick + 0.0050)))
    for iv in range(rings_v - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((rings[-1][iu], rings[-1][iun], crown_v))

    # Strict dual-skull clearance
    outer_vs = [v for r in rings for v in r] + [crown_v]
    for v in outer_vs:
        p = v.co
        for bvh in (ctx.bvh_c_skull_only, ctx.bvh_s_skull_only):
            loc, norm, _, _ = bvh.find_nearest(p)
            if loc is not None and norm.length > 1e-6:
                n = norm.normalized()
                sd = (p - loc).dot(n)
                if sd < 0.0042:
                    p = p + n * (0.0042 - sd)
        v.co = p

    in_rim = []
    for v in rings[0]:
        d = (v.co - hc).normalized()
        s = ctx.sample_dual_skull(d, hc)
        in_rim.append(bm.verts.new(s - d * 0.002))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((in_rim[iu], in_rim[iun], rings[0][iun], rings[0][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(cap, mat)
    return cap


def build_hair_short(ctx, mats, col, arm):
    """1. hair_form_short.glb: Modern K-Pop / VRoid Two-Block Curtain Crop!
      - Silky airy volume crown with high open forehead (ZERO dark shelf!)
      - 7 curved comma/curtain bang & tousled top locks clearing brows & glasses cleanly
      - 4 crisp tapered two-block temple & ear-front side locks
      - 7 layered airy back & crisp tapered nape locks!
    """
    hc = ctx.head_ctr
    brow_z = ctx.brow_z
    eye_z = ctx.eye_z
    crown_z = ctx.crown_z
    chin_z = ctx.chin_z
    ear_z = ctx.ear_z
    lpt = ctx.lock_pt

    parts = []
    cap = _make_dual_anime_crown(
        "_hshort_cap", ctx, mats["hair"], col,
        front_z=brow_z + 0.036,
        side_z=ear_z + 0.014,
        back_z=chin_z + 0.034,
        crown_thick=0.0130, part_az=-0.24, ripple_amp=0.0015,
    )
    parts.append(cap)

    # 7 Sleek Curved Comma / Curtain Bang & Crown Texture Locks (buried roots, tips >= brow_z - 0.002 -> clears glasses!)
    bang_specs = [
        # Left hero comma bang arching cleanly over bright forehead peak
        [
            lpt(-10, crown_z + 0.006, 0.006, 0.0110, 0.0046),
            lpt(  3, crown_z - 0.015, 0.013, 0.0138, 0.0052),
            lpt( 15, brow_z + 0.022,  0.012, 0.0125, 0.0046),
            lpt( 19, brow_z + 0.007,  0.010, 0.0080, 0.0034),
            lpt( 12, brow_z - 0.001,  0.008, 0.0022, 0.0015),
        ],
        # Mid-left layered curtain sweep
        [
            lpt( -2, crown_z + 0.006, 0.006, 0.0112, 0.0046),
            lpt( 18, crown_z - 0.017, 0.013, 0.0140, 0.0052),
            lpt( 32, brow_z + 0.018,  0.012, 0.0130, 0.0046),
            lpt( 38, brow_z + 0.002,  0.010, 0.0080, 0.0034),
            lpt( 33, eye_z + 0.015,   0.009, 0.0022, 0.0015),
        ],
        # Outer-left curtain wing to temple
        [
            lpt( 12, crown_z + 0.003, 0.005, 0.0110, 0.0045),
            lpt( 34, crown_z - 0.019, 0.013, 0.0140, 0.0050),
            lpt( 48, brow_z + 0.014,  0.012, 0.0120, 0.0044),
            lpt( 56, brow_z - 0.003,  0.011, 0.0072, 0.0032),
            lpt( 53, eye_z + 0.007,   0.009, 0.0022, 0.0015),
        ],
        # Right hero comma bang opening breezy V-part
        [
            lpt(-16, crown_z + 0.006, 0.006, 0.0110, 0.0046),
            lpt(-27, crown_z - 0.016, 0.013, 0.0138, 0.0052),
            lpt(-35, brow_z + 0.020,  0.012, 0.0120, 0.0045),
            lpt(-37, brow_z + 0.004,  0.010, 0.0078, 0.0034),
            lpt(-30, brow_z - 0.002,  0.008, 0.0022, 0.0015),
        ],
        # Mid-right curtain framing sweep
        [
            lpt(-24, crown_z + 0.003, 0.005, 0.0110, 0.0045),
            lpt(-40, crown_z - 0.019, 0.013, 0.0140, 0.0050),
            lpt(-51, brow_z + 0.014,  0.012, 0.0120, 0.0044),
            lpt(-56, brow_z - 0.004,  0.011, 0.0072, 0.0032),
            lpt(-52, eye_z + 0.006,   0.009, 0.0022, 0.0015),
        ],
        # Trendy K-pop airy layered crown-left texture lock (smoothly blended into crown!)
        [
            lpt( -6, crown_z + 0.006, 0.004, 0.0110, 0.0040),
            lpt( 10, crown_z - 0.011, 0.014, 0.0130, 0.0044),
            lpt( 26, brow_z + 0.026,  0.014, 0.0105, 0.0038),
            lpt( 37, brow_z + 0.012,  0.012, 0.0024, 0.0015),
        ],
        # Trendy K-pop airy crown-right lift lock
        [
            lpt(-18, crown_z + 0.006, 0.004, 0.0105, 0.0038),
            lpt(-32, crown_z - 0.013, 0.014, 0.0120, 0.0042),
            lpt(-44, brow_z + 0.024,  0.013, 0.0095, 0.0036),
            lpt(-48, brow_z + 0.010,  0.012, 0.0022, 0.0015),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_hs_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 4 Tapered Two-Block Temple & Ear-Front Side Locks
    for sx_i, sgn in enumerate((1.0, -1.0)):
        temple = [
            lpt(sgn * 54, crown_z - 0.015, 0.006, 0.0100, 0.0042),
            lpt(sgn * 65, brow_z + 0.006,  0.010, 0.0092, 0.0040),
            lpt(sgn * 67, eye_z - 0.005,   0.008, 0.0062, 0.0030),
            lpt(sgn * 64, eye_z - 0.020,   0.006, 0.0020, 0.0015),
        ]
        parts.append(_make_anime_hair_lock(f"_hs_temple_{sx_i}", temple, hc, mats["hair"], col, n_samples=5))

        side_up = [
            lpt(sgn * 56, crown_z - 0.004, 0.006, 0.0140, 0.0052),
            lpt(sgn * 79, crown_z - 0.025, 0.014, 0.0150, 0.0056),
            lpt(sgn * 95, brow_z + 0.002,  0.014, 0.0130, 0.0048),
            lpt(sgn * 98, ear_z + 0.005,   0.012, 0.0082, 0.0034),
            lpt(sgn * 93, ear_z - 0.006,   0.010, 0.0024, 0.0016),
        ]
        parts.append(_make_anime_hair_lock(f"_hs_side_{sx_i}", side_up, hc, mats["hair"], col, n_samples=6))

    # 7 Layered Airy Back Crown & Crisp Tapered Nape Locks
    back_azs = [115, 138, 160, 180, -160, -138, -115]
    for idx, az in enumerate(back_azs):
        is_alt = (idx % 2 == 0)
        z_tip = (chin_z + 0.024) if is_alt else (chin_z + 0.032)
        tw = 0.0185
        spec = [
            lpt(az * 0.94, crown_z - 0.002, 0.006, tw * 0.80, 0.0050),
            lpt(az,        crown_z - 0.028, 0.015, tw,        0.0058),
            lpt(az,        eye_z + 0.000,   0.014, tw * 0.90, 0.0052),
            lpt(az,        ear_z - 0.018,   0.012, tw * 0.62, 0.0038),
            lpt(az,        z_tip,           0.007, 0.0026,    0.0018, pull_xy=0.89),
        ]
        parts.append(_make_anime_hair_lock(f"_hs_back_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    hair = join_objs(parts, "hair_form_short", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_bob(ctx, mats, col, arm):
    """2. hair_form_bob.glb: Zepeto Airy Layered Bob!
      - Plush strand-ribbed bouncy chin-length bob dome (high open forehead + BVH-cleared over BOTH ears!)
      - 6 light sculpted wispy-chunky bangs framing bright forehead skin & clearing brows/glasses!
      - 4 inward-curved cheek-framing locks + 4 layered outer bob feather tips!
    """
    hc = ctx.head_ctr
    brow_z = ctx.brow_z
    eye_z = ctx.eye_z
    crown_z = ctx.crown_z
    chin_z = ctx.chin_z
    lpt = ctx.lock_pt

    # 1. Plush strand-ribbed inward-curling dual-skull bob shell
    mesh = bpy.data.meshes.new("_hbob_shell")
    bob_shell = bpy.data.objects.new("_hbob_shell", mesh)
    link(bob_shell, col)
    bm = bmesh.new()

    segs_u = 28
    rings_v = 10
    head_rx = max(0.0565, ctx.ear_x * 0.90)
    head_ry = 0.0655
    z_top = crown_z + 0.015
    z_hem_base = chin_z + 0.003

    v_rings = []
    for iv in range(rings_v):
        t = iv / (rings_v - 1)
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi
            c_phi, s_phi = math.cos(phi), math.sin(phi)
            ang_front = math.atan2(c_phi, -s_phi)

            face_open = math.exp(-((ang_front / 0.96) ** 4))
            hem_scallop = 0.0046 * math.sin(phi * 9.0) * (1.0 - face_open)
            hem_z = (z_hem_base + hem_scallop) * (1.0 - face_open) + (brow_z + 0.040) * face_open

            u_z = 0.5 - 0.5 * math.cos(t * math.pi * 0.94)
            z = hem_z + u_z * (z_top - hem_z)

            h_norm = max(0.0, min(1.0, (z - z_hem_base) / max(z_top - z_hem_base, 1e-4)))
            if h_norm >= 0.38:
                u_dom = (h_norm - 0.38) / 0.62
                r_env = math.sqrt(max(0.02, 1.0 - (u_dom ** 2)))
            else:
                u_bot = h_norm / 0.38
                r_env = 0.77 + 0.23 * math.sin(u_bot * math.pi * 0.5)

            strand_wave = 0.0023 * math.sin(phi * 14.0) * math.sin(t * math.pi) * (1.0 - 0.7 * face_open)
            rx_b = head_rx * 1.25 * r_env + strand_wave
            ry_b = head_ry * 1.20 * r_env + strand_wave
            p_env = Vector((c_phi * rx_b, hc.y + 0.005 + s_phi * ry_b, z))

            d_rad = p_env - hc
            if d_rad.length > 1e-5:
                d_dir = d_rad.normalized()
                surf = ctx.sample_dual_skull(d_dir, hc)
                min_r = (surf - hc).length + (0.0068 if face_open > 0.25 else 0.0118)
                if d_rad.length < min_r:
                    p_env = hc + d_dir * min_r

            if face_open > 0.02 and t < 0.45:
                d_f = Vector((c_phi, s_phi, (z - hc.z) / 0.08)).normalized()
                s_f = ctx.sample_dual_skull(d_f, hc)
                p_front = s_f + d_f * (0.0068 + 0.005 * t)
                w_f = face_open * (1.0 - smoothstep(0.0, 0.45, t))
                p_env = p_env.lerp(p_front, w_f)

            ring.append(bm.verts.new(p_env))
        v_rings.append(ring)

    crown_v = bm.verts.new(Vector((0.0, hc.y + 0.004, z_top + 0.0025)))
    for iv in range(rings_v - 1):
        ra, rb = v_rings[iv], v_rings[iv + 1]
        for iu in range(segs_u):
            iun = (iu + 1) % segs_u
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((v_rings[-1][iu], v_rings[-1][iun], crown_v))

    # Strictly clear BOTH heads + ears
    outer_vs = [v for r in v_rings for v in r] + [crown_v]
    for v in outer_vs:
        p = v.co
        for bvh in (ctx.bvh_c_head, ctx.bvh_s_head):
            loc, norm, _, _ = bvh.find_nearest(p)
            if loc is not None and norm.length > 1e-6:
                n = norm.normalized()
                sd = (p - loc).dot(n)
                if sd < 0.0055:
                    p = p + n * (0.0055 - sd)
        v.co = p

    in_rim = []
    for v in v_rings[0]:
        toward = Vector((0.0, hc.y, v.co.z)) - v.co
        if toward.length > 1e-4:
            toward.normalize()
        in_rim.append(bm.verts.new(v.co + toward * 0.011 + Vector((0.0, 0.0, 0.005))))
    for iu in range(segs_u):
        iun = (iu + 1) % segs_u
        bm.faces.new((in_rim[iu], in_rim[iun], v_rings[0][iun], v_rings[0][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    smooth_and_mat(bob_shell, mats["hair"])
    parts = [bob_shell]

    # 2. 6 Light Airy Wispy-Chunky Front Bangs (bright forehead peek, tips clear brows & glasses!)
    bang_specs = [
        [
            lpt( -5, crown_z + 0.006, 0.005, 0.0085, 0.0040),
            lpt(  4, crown_z - 0.018, 0.013, 0.0108, 0.0045),
            lpt(  9, brow_z + 0.018,  0.011, 0.0092, 0.0038),
            lpt(  7, brow_z + 0.005,  0.009, 0.0055, 0.0026),
            lpt(  3, brow_z - 0.002,  0.008, 0.0018, 0.0014),
        ],
        [
            lpt(  2, crown_z + 0.006, 0.005, 0.0095, 0.0042),
            lpt( 18, crown_z - 0.018, 0.014, 0.0118, 0.0046),
            lpt( 28, brow_z + 0.016,  0.012, 0.0105, 0.0042),
            lpt( 31, brow_z + 0.002,  0.010, 0.0065, 0.0028),
            lpt( 27, eye_z + 0.014,   0.009, 0.0020, 0.0014),
        ],
        [
            lpt( 16, crown_z + 0.002, 0.003, 0.0100, 0.0042),
            lpt( 35, crown_z - 0.020, 0.013, 0.0120, 0.0046),
            lpt( 47, brow_z + 0.012,  0.012, 0.0110, 0.0042),
            lpt( 53, brow_z - 0.004,  0.011, 0.0070, 0.0030),
            lpt( 51, eye_z + 0.006,   0.009, 0.0022, 0.0015),
        ],
        [
            lpt(-11, crown_z + 0.006, 0.005, 0.0085, 0.0040),
            lpt(-19, crown_z - 0.018, 0.013, 0.0108, 0.0045),
            lpt(-24, brow_z + 0.016,  0.011, 0.0090, 0.0038),
            lpt(-25, brow_z + 0.003,  0.009, 0.0055, 0.0026),
            lpt(-20, brow_z - 0.003,  0.008, 0.0018, 0.0014),
        ],
        [
            lpt(-16, crown_z + 0.005, 0.005, 0.0095, 0.0042),
            lpt(-32, crown_z - 0.020, 0.014, 0.0118, 0.0046),
            lpt(-41, brow_z + 0.014,  0.012, 0.0102, 0.0040),
            lpt(-43, brow_z + 0.000,  0.010, 0.0065, 0.0028),
            lpt(-38, eye_z + 0.013,   0.009, 0.0020, 0.0014),
        ],
        [
            lpt(-24, crown_z + 0.002, 0.005, 0.0105, 0.0044),
            lpt(-42, crown_z - 0.022, 0.014, 0.0120, 0.0046),
            lpt(-52, brow_z + 0.010,  0.012, 0.0105, 0.0040),
            lpt(-56, brow_z - 0.005,  0.011, 0.0068, 0.0028),
            lpt(-53, eye_z + 0.005,   0.009, 0.0022, 0.0015),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_hb_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 3. 4 Inward-Curved Cheek-Framing Locks + 4 Bouncy Layered Outer Bob Feathers
    for sx_i, sgn in enumerate((1.0, -1.0)):
        cheek_main = [
            lpt(sgn * 48, crown_z - 0.006, 0.006, 0.012, 0.0048),
            lpt(sgn * 63, brow_z + 0.002,  0.013, 0.013, 0.0052),
            lpt(sgn * 66, eye_z - 0.018,   0.014, 0.012, 0.0048, pull_xy=1.08),
            lpt(sgn * 60, chin_z + 0.022,  0.013, 0.009, 0.0038, pull_xy=1.02),
            lpt(sgn * 46, chin_z + 0.004,  0.011, 0.0024, 0.0016, pull_xy=0.89),
        ]
        parts.append(_make_anime_hair_lock(f"_hb_cheek_{sx_i}", cheek_main, hc, mats["hair"], col, n_samples=7))

        cheek_inner = [
            lpt(sgn * 55, crown_z - 0.014, 0.006, 0.009, 0.0040),
            lpt(sgn * 67, eye_z - 0.002,   0.013, 0.009, 0.0040),
            lpt(sgn * 64, eye_z - 0.026,   0.013, 0.007, 0.0032, pull_xy=1.03),
            lpt(sgn * 53, chin_z + 0.016,  0.011, 0.0022, 0.0015, pull_xy=0.93),
        ]
        parts.append(_make_anime_hair_lock(f"_hb_inner_{sx_i}", cheek_inner, hc, mats["hair"], col, n_samples=6))

        bob_feather = [
            lpt(sgn * 72, crown_z - 0.012, 0.003, 0.012, 0.0046),
            lpt(sgn * 84, eye_z - 0.004,   0.017, 0.014, 0.0052, pull_xy=1.09),
            lpt(sgn * 82, chin_z + 0.024,  0.017, 0.012, 0.0044, pull_xy=1.05),
            lpt(sgn * 71, chin_z + 0.001,  0.011, 0.0028, 0.0018, pull_xy=0.88),
        ]
        parts.append(_make_anime_hair_lock(f"_hb_feather_{sx_i}", bob_feather, hc, mats["hair"], col, n_samples=6))

        back_feather = [
            lpt(sgn * 108, crown_z - 0.010, 0.004, 0.014, 0.0050),
            lpt(sgn * 116, eye_z - 0.006,   0.017, 0.015, 0.0052, pull_xy=1.08),
            lpt(sgn * 114, chin_z + 0.020,  0.016, 0.012, 0.0044, pull_xy=1.02),
            lpt(sgn * 106, chin_z - 0.002,  0.011, 0.0028, 0.0018, pull_xy=0.88),
        ]
        parts.append(_make_anime_hair_lock(f"_hb_bfeather_{sx_i}", back_feather, hc, mats["hair"], col, n_samples=6))

    hair = join_objs(parts, "hair_form_bob", col)
    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_long(ctx, mats, col, arm):
    """3. hair_form_long.glb: VRoid Flowing Anime Long Waves!
      - Silky high-forehead crown base + curved parted curtain bangs
      - Twin graceful cheek-framing face locks sweeping down past chin
      - Continuous inner back sheet + 11 lush multi-lock layered anime S-wave ribbons
        flowing smoothly down the back and mathematically clearing shoulders & hoodie hood!
    """
    hc = ctx.head_ctr
    brow_z = ctx.brow_z
    eye_z = ctx.eye_z
    crown_z = ctx.crown_z
    chin_z = ctx.chin_z
    lpt = ctx.lock_pt

    parts = []
    cap = _make_dual_anime_crown(
        "_hlong_cap", ctx, mats["hair"], col,
        front_z=brow_z + 0.036,
        side_z=eye_z - 0.012,
        back_z=chin_z + 0.014,
        crown_thick=0.0135, part_az=0.0, ripple_amp=0.0016,
    )
    parts.append(cap)

    # 1. 6 Curved Center-Parted Anime Front Curtain Bangs (clearing eyes/brows/glasses cleanly!)
    bang_specs = [
        [
            lpt(  0, crown_z + 0.006, 0.005, 0.0090, 0.0042),
            lpt( 11, crown_z - 0.017, 0.014, 0.0115, 0.0046),
            lpt( 18, brow_z + 0.017,  0.012, 0.0105, 0.0042),
            lpt( 20, brow_z + 0.003,  0.010, 0.0065, 0.0028),
            lpt( 15, brow_z - 0.002,  0.008, 0.0020, 0.0014),
        ],
        [
            lpt(  8, crown_z + 0.005, 0.005, 0.0105, 0.0044),
            lpt( 26, crown_z - 0.019, 0.014, 0.0125, 0.0048),
            lpt( 37, brow_z + 0.014,  0.013, 0.0115, 0.0044),
            lpt( 41, brow_z - 0.001,  0.010, 0.0072, 0.0030),
            lpt( 37, eye_z + 0.012,   0.009, 0.0022, 0.0015),
        ],
        [
            lpt( 18, crown_z + 0.002, 0.004, 0.0105, 0.0044),
            lpt( 38, crown_z - 0.021, 0.014, 0.0125, 0.0048),
            lpt( 50, brow_z + 0.010,  0.013, 0.0112, 0.0042),
            lpt( 56, brow_z - 0.006,  0.011, 0.0070, 0.0030),
            lpt( 53, eye_z + 0.004,   0.009, 0.0022, 0.0015),
        ],
        [
            lpt( -2, crown_z + 0.006, 0.005, 0.0090, 0.0042),
            lpt(-13, crown_z - 0.017, 0.014, 0.0115, 0.0046),
            lpt(-20, brow_z + 0.017,  0.012, 0.0105, 0.0042),
            lpt(-22, brow_z + 0.003,  0.010, 0.0065, 0.0028),
            lpt(-17, brow_z - 0.002,  0.008, 0.0020, 0.0014),
        ],
        [
            lpt(-10, crown_z + 0.005, 0.005, 0.0105, 0.0044),
            lpt(-28, crown_z - 0.019, 0.014, 0.0125, 0.0048),
            lpt(-39, brow_z + 0.014,  0.013, 0.0115, 0.0044),
            lpt(-43, brow_z - 0.001,  0.010, 0.0072, 0.0030),
            lpt(-39, eye_z + 0.012,   0.009, 0.0022, 0.0015),
        ],
        [
            lpt(-20, crown_z + 0.002, 0.004, 0.0105, 0.0044),
            lpt(-40, crown_z - 0.021, 0.014, 0.0125, 0.0048),
            lpt(-52, brow_z + 0.010,  0.013, 0.0112, 0.0042),
            lpt(-57, brow_z - 0.006,  0.011, 0.0070, 0.0030),
            lpt(-54, eye_z + 0.004,   0.009, 0.0022, 0.0015),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_hl_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 2. Twin Lush Cheek-Framing Face Locks (sweeping past cheeks down to jawline/collarbone!)
    for sx_i, sgn in enumerate((1.0, -1.0)):
        face_lock = [
            lpt(sgn * 48, crown_z - 0.006, 0.006, 0.0125, 0.0050),
            lpt(sgn * 64, brow_z + 0.002,  0.014, 0.0135, 0.0054),
            lpt(sgn * 68, eye_z - 0.018,   0.014, 0.0125, 0.0050, pull_xy=1.08),
            lpt(sgn * 66, chin_z + 0.012,  0.014, 0.0100, 0.0042, pull_xy=1.04),
            lpt(sgn * 58, chin_z - 0.026,  0.013, 0.0065, 0.0032, pull_xy=0.98),
            (sgn * 0.056, -0.028, chin_z - 0.056, 0.0024, 0.0016),
        ]
        parts.append(_make_anime_hair_lock(f"_hl_face_{sx_i}", face_lock, hc, mats["hair"], col, n_samples=7))

        # Side ear-covering transition lock sweeping gracefully behind shoulder into back waves!
        side_back = [
            lpt(sgn * 66, crown_z - 0.010, 0.006, 0.015, 0.0056),
            lpt(sgn * 86, eye_z + 0.002,   0.017, 0.017, 0.0062, pull_xy=1.10),
            lpt(sgn * 98, chin_z + 0.016,  0.018, 0.017, 0.0062, pull_xy=1.12),
            (sgn * 0.088, 0.068, 0.745,    0.016, 0.0060),
            (sgn * 0.094, 0.114, 0.675,    0.013, 0.0050),
            (sgn * 0.084, 0.116, 0.605,    0.008, 0.0035),
            (sgn * 0.072, 0.110, 0.562,    0.0026, 0.0018),
        ]
        parts.append(_make_anime_hair_lock(f"_hl_sideback_{sx_i}", side_back, hc, mats["hair"], col, n_samples=8))

    # 3. Sleek Continuous Inner Back Backing Sheet (prevents any see-through gap between layered locks!)
    #    Explicitly arches behind hoodie back hood (hood max y <= 0.094 -> sheet sits at y = 0.106..0.116!)
    mesh_sheet = bpy.data.meshes.new("_hl_sheet")
    sheet = bpy.data.objects.new("_hl_sheet", mesh_sheet)
    link(sheet, col)
    bm = bmesh.new()

    sheet_profile = [
        (0.916, 0.060, 0.054, 0.016),
        (0.870, 0.075, 0.076, 0.018),
        (0.818, 0.084, 0.095, 0.019),
        (0.765, 0.089, 0.113, 0.019),
        (0.715, 0.094, 0.117, 0.018),
        (0.665, 0.090, 0.111, 0.016),
        (0.615, 0.078, 0.107, 0.013),
        (0.572, 0.054, 0.104, 0.008),
    ]
    segs_s = 16
    s_rings = []
    for ir, (zb, hw, yc, th) in enumerate(sheet_profile):
        tv = ir / (len(sheet_profile) - 1)
        ring = []
        for iu in range(segs_s):
            a = (iu / segs_s) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            x = ca * hw
            side_wrap = -0.020 * (ca ** 2) * (1.0 - smoothstep(0.0, 0.45, tv))
            y = yc + side_wrap + sa * (th * 0.5)
            z = zb - 0.010 * (1.0 - abs(ca)) * smoothstep(0.55, 1.0, tv)
            ring.append(bm.verts.new(Vector((x, y, z))))
        s_rings.append(ring)
    for ir in range(len(s_rings) - 1):
        ra, rb = s_rings[ir], s_rings[ir + 1]
        for iu in range(segs_s):
            iun = (iu + 1) % segs_s
            bm.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    bm.faces.new(list(reversed(s_rings[0])))
    bm.faces.new(s_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_sheet)
    bm.free()
    smooth_and_mat(sheet, mats["hair"])
    parts.append(sheet)

    # 4. 11 Lush Multi-Lock Layered Flowing Anime Back Wave Ribbons (staggered S-waves & crisp V-tips!)
    #    Primary layer (7 broad silky wave ribbons across back) + 4 top-layered accent wave ribbons!
    back_ref = Vector((0.0, 0.02, 0.72))
    primary_locks = [
        # (x_root, x_mid, x_low, x_tip, y_peak, z_tip, hw, wave_phase)
        ( 0.000,  0.004, -0.006,  0.002, 0.128, 0.528, 0.022,  0.0),
        ( 0.020,  0.032,  0.026,  0.034, 0.126, 0.538, 0.021,  0.9),
        (-0.020, -0.032, -0.026, -0.034, 0.126, 0.538, 0.021, -0.9),
        ( 0.038,  0.060,  0.056,  0.064, 0.122, 0.552, 0.020,  1.8),
        (-0.038, -0.060, -0.056, -0.064, 0.122, 0.552, 0.020, -1.8),
        ( 0.052,  0.084,  0.084,  0.086, 0.114, 0.574, 0.018,  2.6),
        (-0.052, -0.084, -0.084, -0.086, 0.114, 0.574, 0.018, -2.6),
    ]
    for idx, (xr, xm, xl, xt, yp, zt, hw, ph) in enumerate(primary_locks):
        spec = [
            (xr * 0.72, 0.044,          crown_z - 0.012, hw * 0.65, 0.0055),
            (xr * 1.05, 0.072,          0.865,           hw * 0.92, 0.0072),
            (xm * 0.92, 0.102,          0.805,           hw * 1.05, 0.0080),
            (xm,        yp + 0.004 * math.sin(ph), 0.735, hw * 1.08, 0.0082),
            (xl,        yp - 0.006,     0.660,           hw * 0.95, 0.0072),
            (xt * 0.96, yp - 0.008 + 0.005 * math.cos(ph), 0.595, hw * 0.68, 0.0054),
            (xt,        yp - 0.014,     zt,              0.0028,    0.0020),
        ]
        parts.append(_make_anime_hair_lock(f"_hl_wave_{idx}", spec, back_ref, mats["hair"], col, n_samples=8))

    # 4 Layered Upper-Back Sculpted Accent Wave Ribbons (gives airy mid-back VRoid anime layering!)
    layer_locks = [
        ( 0.012,  0.024,  0.016, 0.135, 0.618, 0.016),
        (-0.012, -0.024, -0.016, 0.135, 0.618, 0.016),
        ( 0.034,  0.058,  0.050, 0.130, 0.635, 0.015),
        (-0.034, -0.058, -0.050, 0.130, 0.635, 0.015),
    ]
    for idx, (xr, xm, xt, yp, zt, hw) in enumerate(layer_locks):
        spec = [
            (xr * 0.75, 0.048, crown_z - 0.016, hw * 0.65, 0.0050),
            (xr * 1.08, 0.082, 0.855,           hw * 0.95, 0.0068),
            (xm,        yp,    0.760,           hw * 1.05, 0.0074),
            (xm * 0.96, yp + 0.003, 0.680,      hw * 0.82, 0.0058),
            (xt,        yp - 0.006, zt,         0.0024,    0.0018),
        ]
        parts.append(_make_anime_hair_lock(f"_hl_layer_{idx}", spec, back_ref, mats["hair"], col, n_samples=7))

    hair = join_objs(parts, "hair_form_long", col)

    # Strictly clear BOTH trunks, necks, AND compact hoodie back hood by >= 9mm!
    clear_bvhs = [ctx.bvh_c_trunk, ctx.bvh_s_trunk, ctx.bvh_c_neck, ctx.bvh_s_neck]
    if ctx.hood_bvh is not None:
        clear_bvhs.append(ctx.hood_bvh)
    bm_chk = bmesh.new()
    bm_chk.from_mesh(hair.data)
    for v in bm_chk.verts:
        if v.co.z < 0.82 and v.co.y > 0.02:
            p = v.co
            for bvh in clear_bvhs:
                loc, norm, _, _ = bvh.find_nearest(p)
                if loc is not None and norm.length > 1e-6:
                    n = norm.normalized()
                    sd = (p - loc).dot(n)
                    if sd < 0.0095:
                        push_dir = Vector((n.x * 0.22, max(0.82, n.y), n.z * 0.08)).normalized()
                        p = p + push_dir * (0.0095 - sd)
            v.co = p
    bmesh.ops.recalc_face_normals(bm_chk, faces=bm_chk.faces)
    bm_chk.to_mesh(hair.data)
    bm_chk.free()
    hair.data.update()

    bind_rigid(hair, arm, "Head")
    return hair


def build_hair_ponytail(ctx, mats, col, arm):
    """4. hair_form_ponytail.glb: Anime High Ponytail!
      - Sleek gathered crown + parted curved anime front bangs + twin cheek-framing side locks
      - Stylish #E8566D accent hair ribbon/band + cute sculpted bow loops & fluttering ribbon tails
      - Bouncy multi-lock swooping high ponytail (core + 7 dynamic anime ribbon locks!)
    """
    hc = ctx.head_ctr
    brow_z = ctx.brow_z
    eye_z = ctx.eye_z
    crown_z = ctx.crown_z
    chin_z = ctx.chin_z
    ear_z = ctx.ear_z
    lpt = ctx.lock_pt

    parts = []
    # 1. Sleek gathered dual-skull crown converging smoothly toward high ponytail tie
    cap = _make_dual_anime_crown(
        "_hpony_cap", ctx, mats["hair"], col,
        front_z=brow_z + 0.036,
        side_z=ear_z + 0.015,
        back_z=chin_z + 0.034,
        crown_thick=0.0105, part_az=-0.16, ripple_amp=0.0012, back_gather=0.0065,
    )
    parts.append(cap)

    # 2. 6 Parted Curved Anime Front Bang Locks (bright forehead peek, clears brows & eyes!)
    bang_specs = [
        [
            lpt( -4, crown_z + 0.005, 0.005, 0.0085, 0.0040),
            lpt(  6, crown_z - 0.018, 0.013, 0.0108, 0.0044),
            lpt( 12, brow_z + 0.017,  0.011, 0.0095, 0.0038),
            lpt( 10, brow_z + 0.004,  0.009, 0.0058, 0.0026),
            lpt(  6, brow_z - 0.002,  0.008, 0.0018, 0.0014),
        ],
        [
            lpt(  4, crown_z + 0.005, 0.005, 0.0095, 0.0042),
            lpt( 20, crown_z - 0.018, 0.014, 0.0118, 0.0046),
            lpt( 30, brow_z + 0.015,  0.012, 0.0105, 0.0042),
            lpt( 33, brow_z + 0.001,  0.010, 0.0065, 0.0028),
            lpt( 29, eye_z + 0.013,   0.009, 0.0020, 0.0014),
        ],
        [
            lpt( 16, crown_z + 0.002, 0.004, 0.0100, 0.0042),
            lpt( 36, crown_z - 0.020, 0.013, 0.0118, 0.0045),
            lpt( 48, brow_z + 0.011,  0.012, 0.0105, 0.0040),
            lpt( 54, brow_z - 0.004,  0.010, 0.0065, 0.0028),
            lpt( 51, eye_z + 0.005,   0.009, 0.0020, 0.0014),
        ],
        [
            lpt(-12, crown_z + 0.005, 0.005, 0.0085, 0.0040),
            lpt(-22, crown_z - 0.018, 0.013, 0.0108, 0.0044),
            lpt(-27, brow_z + 0.016,  0.011, 0.0092, 0.0038),
            lpt(-28, brow_z + 0.002,  0.009, 0.0056, 0.0026),
            lpt(-22, brow_z - 0.003,  0.008, 0.0018, 0.0014),
        ],
        [
            lpt(-18, crown_z + 0.004, 0.005, 0.0095, 0.0042),
            lpt(-34, crown_z - 0.020, 0.014, 0.0115, 0.0045),
            lpt(-43, brow_z + 0.013,  0.012, 0.0100, 0.0040),
            lpt(-45, brow_z - 0.001,  0.010, 0.0064, 0.0028),
            lpt(-40, eye_z + 0.012,   0.009, 0.0020, 0.0014),
        ],
        [
            lpt(-26, crown_z + 0.002, 0.004, 0.0100, 0.0042),
            lpt(-44, crown_z - 0.021, 0.013, 0.0115, 0.0044),
            lpt(-53, brow_z + 0.009,  0.012, 0.0102, 0.0040),
            lpt(-57, brow_z - 0.005,  0.010, 0.0064, 0.0028),
            lpt(-54, eye_z + 0.004,   0.009, 0.0020, 0.0014),
        ],
    ]
    for idx, spec in enumerate(bang_specs):
        parts.append(_make_anime_hair_lock(f"_hp_bang_{idx}", spec, hc, mats["hair"], col, n_samples=6))

    # 3. Twin Graceful Cheek-Framing Face Locks (signature anime high-ponytail side bangs!)
    for sx_i, sgn in enumerate((1.0, -1.0)):
        side_lock = [
            lpt(sgn * 50, crown_z - 0.008, 0.005, 0.0110, 0.0044),
            lpt(sgn * 64, brow_z + 0.002,  0.012, 0.0115, 0.0046),
            lpt(sgn * 66, eye_z - 0.018,   0.012, 0.0100, 0.0040, pull_xy=1.05),
            lpt(sgn * 60, chin_z + 0.022,  0.011, 0.0072, 0.0032, pull_xy=0.99),
            lpt(sgn * 48, chin_z + 0.002,  0.010, 0.0022, 0.0015, pull_xy=0.89),
        ]
        parts.append(_make_anime_hair_lock(f"_hp_cheek_{sx_i}", side_lock, hc, mats["hair"], col, n_samples=6))

    # 4. Stylish Accent Hair Ribbon / Band (`M_HairBand`, #E8566D) + Cute Sculpted Bow & Fluttering Tails!
    tie_pos = Vector((0.0, 0.066, 0.904))
    band_axis = Vector((0.0, 0.84, 0.54)).normalized()
    bu = Vector((1.0, 0.0, 0.0))
    bv = band_axis.cross(bu).normalized()
    band_pts = []
    n_b = 14
    for i in range(n_b):
        a = (i / n_b) * 2.0 * math.pi
        p = tie_pos + (bu * math.cos(a) + bv * math.sin(a)) * 0.0175
        band_pts.append((p.x, p.y, p.z, 0.0068, 0.0068))
    parts.append(_make_tube("_hp_band", band_pts, mats["hair_band"], col, segs=8, closed=True))

    # Cute twin bow wings & fluttering ribbon tails (`M_HairBand`) perched crisply on top/sides of tie!
    for sx in (1.0, -1.0):
        wing = [
            (sx * 0.006, 0.072, 0.916, 0.0040, 0.0032),
            (sx * 0.022, 0.076, 0.928, 0.0095, 0.0042),
            (sx * 0.036, 0.078, 0.924, 0.0110, 0.0040),
            (sx * 0.032, 0.074, 0.912, 0.0085, 0.0035),
            (sx * 0.008, 0.071, 0.912, 0.0040, 0.0030),
        ]
        parts.append(_make_tube(f"_hp_bow_{sx}", wing, mats["hair_band"], col, segs=6, closed=False, cap_ends=True))

        tail_rib = [
            (sx * 0.008, 0.075, 0.908, 0.0045, 0.0022),
            (sx * 0.022, 0.088, 0.886, 0.0062, 0.0022),
            (sx * 0.034, 0.096, 0.858, 0.0072, 0.0020),
            (sx * 0.042, 0.100, 0.834, 0.0055, 0.0018),
        ]
        parts.append(_make_tube(f"_hp_rib_{sx}", tail_rib, mats["hair_band"], col, segs=6, closed=False, cap_ends=True))

    # 5. Bouncy Multi-Lock Swooping High Ponytail (plush core + 7 sculpted curved anime ribbon locks!)
    core_tail = [
        (0.000, 0.060, 0.902, 0.014, 0.013),
        (0.000, 0.084, 0.920, 0.022, 0.018),
        (0.000, 0.114, 0.924, 0.027, 0.021),
        (0.000, 0.138, 0.896, 0.029, 0.021),
        (0.000, 0.149, 0.846, 0.026, 0.018),
        (0.000, 0.146, 0.790, 0.020, 0.014),
        (0.000, 0.138, 0.736, 0.012, 0.009),
        (0.000, 0.132, 0.692, 0.003, 0.003),
    ]
    parts.append(_make_tube("_hp_core", core_tail, mats["hair"], col, segs=12, closed=False, cap_ends=True))

    pony_ref = Vector((0.0, 0.108, 0.820))
    # Top hero swoop ribbon crest arching high and flicking gracefully at bottom tip!
    top_swoop = [
        (0.000, 0.068, 0.908, 0.012, 0.0055),
        (0.000, 0.098, 0.936, 0.019, 0.0080),
        (0.000, 0.136, 0.930, 0.022, 0.0085),
        (0.000, 0.162, 0.888, 0.022, 0.0082),
        (0.000, 0.168, 0.828, 0.018, 0.0068),
        (0.000, 0.160, 0.762, 0.012, 0.0048),
        (0.000, 0.150, 0.706, 0.006, 0.0030),
        (0.000, 0.156, 0.668, 0.0022, 0.0016),
    ]
    parts.append(_make_anime_hair_lock("_hp_top", top_swoop, pony_ref, mats["hair"], col, n_samples=8))

    # 6 Layered Twin Side & Outer Flare Ponytail Locks (dynamic bouncy anime silhouette!)
    for sx_i, sgn in enumerate((1.0, -1.0)):
        # Upper-side arching wave lock
        up_side = [
            (sgn * 0.006, 0.070, 0.906, 0.010, 0.0050),
            (sgn * 0.022, 0.104, 0.924, 0.016, 0.0072),
            (sgn * 0.036, 0.138, 0.896, 0.018, 0.0074),
            (sgn * 0.040, 0.154, 0.842, 0.016, 0.0064),
            (sgn * 0.032, 0.152, 0.780, 0.011, 0.0046),
            (sgn * 0.024, 0.144, 0.728, 0.005, 0.0028),
            (sgn * 0.032, 0.148, 0.692, 0.0022, 0.0016),
        ]
        parts.append(_make_anime_hair_lock(f"_hp_upside_{sx_i}", up_side, pony_ref, mats["hair"], col, n_samples=8))

        # Lower-outer bouncy cascade lock
        lo_side = [
            (sgn * 0.008, 0.072, 0.900, 0.010, 0.0048),
            (sgn * 0.024, 0.106, 0.902, 0.014, 0.0064),
            (sgn * 0.034, 0.132, 0.858, 0.015, 0.0062),
            (sgn * 0.030, 0.138, 0.798, 0.011, 0.0048),
            (sgn * 0.020, 0.132, 0.742, 0.006, 0.0030),
            (sgn * 0.014, 0.134, 0.708, 0.0022, 0.0016),
        ]
        parts.append(_make_anime_hair_lock(f"_hp_loside_{sx_i}", lo_side, pony_ref, mats["hair"], col, n_samples=7))

        # Playful outer wispy accent flick
        flick = [
            (sgn * 0.005, 0.074, 0.912, 0.008, 0.0040),
            (sgn * 0.028, 0.114, 0.918, 0.011, 0.0048),
            (sgn * 0.044, 0.146, 0.870, 0.010, 0.0044),
            (sgn * 0.048, 0.154, 0.812, 0.006, 0.0030),
            (sgn * 0.056, 0.158, 0.774, 0.0020, 0.0015),
        ]
        parts.append(_make_anime_hair_lock(f"_hp_flick_{sx_i}", flick, pony_ref, mats["hair"], col, n_samples=6))

    hair = join_objs(parts, "hair_form_ponytail", col)
    bind_rigid(hair, arm, "Head")
    return hair


# ---------------------------------------------------------------------------
# SHARED BARE-SKIN CONTINUATION BUILDERS (Zero Gaps When Base Regions Hidden!)
# ---------------------------------------------------------------------------
def _build_bare_upper_arm_skin(ctx, mats, col, arm_cut_t=0.46):
    """Smooth M_HumanSkin lower upper-arm continuation from inside short sleeve down to elbow seam."""
    blend_me = ctx.make_blend_body(w_soft=0.50)
    bm = _extract_fs_bmesh(blend_me, ctx.fs_vals, {263})
    bpy.data.meshes.remove(blend_me)

    sh_L, el_L = ctx.sh_L, ctx.el_L
    u_L = (el_L - sh_L).normalized()
    cut_pt_L = sh_L.lerp(el_L, arm_cut_t - 0.09)
    _bisect_clip(bm, cut_pt_L, -u_L, clear_outer=True, vert_pred=lambda p: p.x > 0.0)

    sh_R = Vector((-sh_L.x, sh_L.y, sh_L.z))
    el_R = Vector((-el_L.x, el_L.y, el_L.z))
    u_R = (el_R - sh_R).normalized()
    cut_pt_R = sh_R.lerp(el_R, arm_cut_t - 0.09)
    _bisect_clip(bm, cut_pt_R, -u_R, clear_outer=True, vert_pred=lambda p: p.x < 0.0)

    f_L = (ctx.wr_L - el_L).normalized()
    f_R = Vector((-f_L.x, f_L.y, f_L.z))
    _extrude_boundary_return(
        bm,
        edge_pred=lambda p: p.z < 0.625,
        offset_fn=lambda p: (
            p + (f_L if p.x > 0 else f_R) * 0.007
            + ((el_L if p.x > 0 else el_R) - p).normalized() * 0.0015
        ),
    )

    obj = _mesh_to_obj("_skin_upper_arms", bm, mats["skin"], col)
    ctx.transfer_custom_normals(obj, ctx.classic)
    return obj


def _build_collarbone_throat_skin(ctx, mats, col, top_z=0.772):
    """Smooth M_HumanSkin collarbone/throat continuation closing open shirt necklines on BOTH teen bases."""
    rings = []
    segs = 20
    # Calibrated precisely to measured teen neck (rx=0.031..0.035, cy=-0.004, ry=0.025 at z=0.770)!
    specs = [
        (0.720, 0.058, 0.044, -0.006),
        (0.738, 0.049, 0.036, -0.005),
        (0.754, 0.037, 0.028, -0.004),
        (0.766, 0.029, 0.023, -0.004),
        (top_z, 0.023, 0.019, -0.004),  # tucks cleanly inside BOTH Boy & Girl necks!
    ]
    for z, rx, ry, cy in specs:
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            ring.append((rx * math.cos(a), cy + ry * math.sin(a), z))
        rings.append(ring)
    obj = _make_loft("_skin_throat", rings, mats["skin"], col, cap_start=True, cap_end=True)
    ctx.transfer_custom_normals(obj, ctx.classic)
    return obj


def _build_lower_thigh_skin(ctx, mats, col, top_z=0.405, w_soft=0.55):
    """Smooth M_HumanSkin lower-thigh + kneecap continuation into visible region_shins."""
    blend_me = ctx.make_blend_body(w_soft=w_soft)
    bm = _extract_fs_bmesh(blend_me, ctx.fs_vals, {256, 257})
    bpy.data.meshes.remove(blend_me)

    _bisect_clip(bm, Vector((0, 0, top_z)), Vector((0, 0, 1)), clear_outer=True)
    _bisect_clip(bm, Vector((0, 0, 0.242)), Vector((0, 0, -1)), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    for v in bm.verts:
        if v.co.z < 0.260:
            t_in = 1.0 - smoothstep(0.242, 0.260, v.co.z)
            sx = 1.0 if v.co.x >= 0.0 else -1.0
            ctr = Vector((sx * 0.047, -0.015, v.co.z))
            d = v.co - ctr
            if d.length > 1e-5:
                v.co = v.co - d.normalized() * (0.0022 * t_in)

    obj = _mesh_to_obj("_skin_lower_thighs", bm, mats["skin"], col)
    ctx.transfer_custom_normals(obj, ctx.soft if w_soft >= 0.55 else ctx.classic)
    return obj


def _build_ankle_skin_cuffs(ctx, mats, col, z_bot=0.044, z_top=0.076, inset=0.0):
    """Smooth M_HumanSkin ankle cuffs aligned to exact measured shin ankle (cx=0.041..0.043, cy=+0.003)."""
    parts = []
    segs = 12
    for sx in (1.0, -1.0):
        specs = [
            (z_bot,       0.0408, 0.0020, 0.0138 - inset, 0.0135 - inset),
            (0.058,       0.0412, 0.0026, 0.0138 - inset, 0.0135 - inset),
            (0.068,       0.0422, 0.0036, 0.0134 - inset, 0.0132 - inset),
            (z_top,       0.0432, 0.0044, 0.0115 - inset, 0.0112 - inset),
        ]
        rings = []
        for z, cx_abs, cy, rx, ry in specs:
            cx = sx * cx_abs
            rings.append([(cx + rx * math.cos((s / segs) * 2.0 * math.pi),
                           cy + ry * math.sin((s / segs) * 2.0 * math.pi), z)
                          for s in range(segs)])
        parts.append(_make_loft(f"_skin_ankle_{sx}", rings, mats["skin"], col, cap_start=True, cap_end=True))
    return join_objs(parts, "_skin_ankles", col)


# ---------------------------------------------------------------------------
# B. 3 CRISP MODERN ACADEMY & STREETWEAR TOPS (M_ShirtWhite + M_HumanSkin)
# ---------------------------------------------------------------------------
def _shirt_allowed_bones(p):
    """Strict anatomical bone mask for short-sleeve tops -> ZERO arm-to-hem bleed!"""
    if p.z < 0.635:
        return {"Hips", "Spine", "Chest"}
    if abs(p.x) < 0.072:
        return {"Hips", "Spine", "Chest", "Neck"}
    side = "L" if p.x >= 0.0 else "R"
    return {"Chest", "Neck", f"UpperArm.{side}", f"LowerArm.{side}"}


def _hoodie_allowed_bones(p):
    """Strict anatomical bone mask for 3/4-sleeve hoodie -> ZERO arm-to-hem or torso-to-sleeve bleed!"""
    # Torso & extended hem sit strictly inside abs(x) <= 0.130; 3/4 sleeves below z=0.635 sit at abs(x) >= 0.138!
    if p.z < 0.635 and abs(p.x) < 0.134:
        return {"Hips", "Spine", "Chest"}
    if abs(p.x) < 0.072:
        return {"Hips", "Spine", "Chest", "Neck"}
    side = "L" if p.x >= 0.0 else "R"
    return {"Chest", "Neck", f"UpperArm.{side}", f"LowerArm.{side}"}


def _extend_straight_hem_down(bm, ctx, z_cut, z_rings_offsets, ctr_y=-0.016,
                              extra_clear_bvhs=None, extra_min_clear=0.0052):
    """Extrude clean razor-straight horizontal untucked hem rings down from a bisected waist boundary loop."""
    cur_edges = [
        e for e in bm.edges
        if e.is_boundary and abs(0.5 * (e.verts[0].co.z + e.verts[1].co.z) - z_cut) < 0.010
        and abs(0.5 * (e.verts[0].co.x + e.verts[1].co.x)) < 0.130
    ]
    if not cur_edges:
        return

    for z_tgt, r_clr, f_extra in z_rings_offsets:
        res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        new_edges = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge)]
        for v in new_verts:
            orig = Vector((0.0, ctr_y, z_tgt))
            d = Vector((v.co.x, v.co.y - ctr_y, 0.0))
            if d.length < 1e-5:
                d = Vector((1.0, 0.0, 0.0))
            else:
                d.normalize()
            r_body = 0.062
            for bvh in (ctx.bvh_c_trunk, ctx.bvh_s_trunk, ctx.bvh_env_trunk):
                loc, _, _, _ = bvh.ray_cast(orig + d * 0.25, -d, 0.24)
                if loc is not None:
                    r_body = max(r_body, (loc - orig).length)
            r_garment = 0.0
            if extra_clear_bvhs:
                for gbvh in extra_clear_bvhs:
                    if gbvh is None:
                        continue
                    gloc, _, _, _ = gbvh.ray_cast(orig + d * 0.25, -d, 0.24)
                    if gloc is not None:
                        r_garment = max(r_garment, (gloc - orig).length + extra_min_clear)
            cur_r = math.hypot(v.co.x, v.co.y - ctr_y)
            f_boost = f_extra * max(0.0, -d.y) ** 1.4
            target_r = max(r_body + r_clr + f_boost, r_garment, cur_r * 0.968)
            v.co = orig + d * target_r
        bmesh.ops.smooth_vert(bm, verts=new_verts, factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        if extra_clear_bvhs:
            for v in new_verts:
                orig = Vector((0.0, ctr_y, z_tgt))
                d = Vector((v.co.x, v.co.y - ctr_y, 0.0))
                if d.length > 1e-5:
                    d.normalize()
                    r_cur = math.hypot(v.co.x, v.co.y - ctr_y)
                    r_req = r_cur
                    for gbvh in extra_clear_bvhs:
                        if gbvh is None:
                            continue
                        gloc, _, _, _ = gbvh.ray_cast(orig + d * 0.25, -d, 0.24)
                        if gloc is not None:
                            r_req = max(r_req, (gloc - orig).length + extra_min_clear)
                    if r_req > r_cur:
                        v.co = orig + d * r_req
        for v in new_verts:
            v.co.z = z_tgt
        cur_edges = [e for e in new_edges if e.is_boundary]

    if cur_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        lip_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in lip_verts:
            v.co = Vector((v.co.x * 0.88, ctr_y + (v.co.y - ctr_y) * 0.88, v.co.z + 0.008))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _extract_tailored_shirt_shell(ctx, keep_fs, z_bot, sleeve_cut_t, offset_fn, smooth_iters=3,
                                  mat=None, col=None, name="_shirt_shell", clear_forearms=False,
                                  extend_hem_rings=None, extra_clear_bvhs=None,
                                  ribbed_cuff_steps=None, short_cuff_roll=False):
    """Extract clean tailored upper-body garment shell directly from MasterBody_Env."""
    bm = _extract_fs_bmesh(ctx.env.data, ctx.fs_vals, keep_fs)
    _bisect_clip(bm, Vector((0, 0, z_bot)), Vector((0, 0, -1)), clear_outer=True)

    if sleeve_cut_t is not None:
        if sleeve_cut_t <= 1.0:
            sh_L, el_L = ctx.sh_L, ctx.el_L
            u_L = (el_L - sh_L).normalized()
            pt_L = sh_L.lerp(el_L, sleeve_cut_t)
            _bisect_clip(bm, pt_L, u_L, clear_outer=True, vert_pred=lambda p: p.x > 0.082)
            sh_R = Vector((-sh_L.x, sh_L.y, sh_L.z))
            el_R = Vector((-el_L.x, el_L.y, el_L.z))
            u_R = (el_R - sh_R).normalized()
            pt_R = sh_R.lerp(el_R, sleeve_cut_t)
            _bisect_clip(bm, pt_R, u_R, clear_outer=True, vert_pred=lambda p: p.x < -0.082)
        else:
            tf = sleeve_cut_t - 1.0
            el_L, wr_L = ctx.el_L, ctx.wr_L
            f_L = (wr_L - el_L).normalized()
            pt_L = el_L.lerp(wr_L, tf)
            _bisect_clip(bm, pt_L, f_L, clear_outer=True, vert_pred=lambda p: p.x > 0.130)
            el_R = Vector((-el_L.x, el_L.y, el_L.z))
            wr_R = Vector((-wr_L.x, wr_L.y, wr_L.z))
            f_R = (wr_R - el_R).normalized()
            pt_R = el_R.lerp(wr_R, tf)
            _bisect_clip(bm, pt_R, f_R, clear_outer=True, vert_pred=lambda p: p.x < -0.130)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    orig_cos = [v.co.copy() for v in bm.verts]
    orig_nrms = [v.normal.copy() for v in bm.verts]
    for v, p, n in zip(bm.verts, orig_cos, orig_nrms):
        v.co = offset_fn(p, n)

    non_bnd = [v for v in bm.verts if not v.is_boundary]
    for _ in range(smooth_iters):
        bmesh.ops.smooth_vert(bm, verts=non_bnd, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    ctx.push_outside_bvhs(
        bm, [ctx.bvh_c_neck, ctx.bvh_s_neck], min_clear=0.0040,
        vert_filter=lambda p: p.z > 0.725 and abs(p.x) < 0.080, smooth_iters=1,
    )
    if clear_forearms:
        ctx.push_outside_bvhs(
            bm, [ctx.bvh_c_forearm, ctx.bvh_s_forearm], min_clear=0.0095,
            vert_filter=lambda p: abs(p.x) > 0.120 and p.z < 0.650, smooth_iters=1,
        )

    if extra_clear_bvhs:
        valid_g = [b for b in extra_clear_bvhs if b is not None]
        if valid_g:
            ctx.push_outside_bvhs(
                bm, valid_g, min_clear=0.0052,
                vert_filter=lambda p: p.z < 0.595 and abs(p.x) < 0.135, smooth_iters=0,
            )

    if extend_hem_rings:
        _extend_straight_hem_down(bm, ctx, z_bot, extend_hem_rings, extra_clear_bvhs=extra_clear_bvhs)
    else:
        _extrude_boundary_return(
            bm,
            edge_pred=lambda p: p.z <= z_bot + 0.010 and abs(p.x) < 0.130,
            offset_fn=lambda p: Vector((p.x * 0.88, -0.014 + (p.y + 0.014) * 0.88, p.z + 0.006)),
        )

    sh_L, el_L, wr_L = ctx.sh_L, ctx.el_L, ctx.wr_L
    if sleeve_cut_t is not None:
        if sleeve_cut_t <= 1.0:
            c_L = sh_L.lerp(el_L, sleeve_cut_t)
            c_R = Vector((-c_L.x, c_L.y, c_L.z))
            u_L = (el_L - sh_L).normalized()
            u_R = Vector((-u_L.x, u_L.y, u_L.z))
            if short_cuff_roll:
                # Subtle crisp cuffed short sleeve edge on streetwear crew tee!
                for step_d, rad_scale in ((0.003, 1.05), (0.009, 1.04), (-0.008, 0.84)):
                    b_edges = [e for e in bm.edges if e.is_boundary and abs(0.5 * (e.verts[0].co.x + e.verts[1].co.x)) > 0.100 and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < 0.72]
                    if not b_edges:
                        break
                    res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
                    vs = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
                    for v in vs:
                        sx = 1.0 if v.co.x >= 0.0 else -1.0
                        ax = u_L if sx > 0 else u_R
                        orig_a = sh_L if sx > 0 else Vector((-sh_L.x, sh_L.y, sh_L.z))
                        t_p = (v.co - orig_a).dot(ax)
                        axis_p = orig_a + ax * (t_p + step_d)
                        rad_v = v.co - (orig_a + ax * t_p)
                        v.co = axis_p + rad_v * rad_scale
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            else:
                _extrude_boundary_return(
                    bm,
                    edge_pred=lambda p: abs(p.x) > 0.100 and p.z < 0.72,
                    offset_fn=lambda p: (
                        p - (u_L if p.x > 0 else u_R) * 0.007
                        + ((c_L if p.x > 0 else c_R) - p).normalized() * 0.0055
                    ),
                )
        else:
            tf = sleeve_cut_t - 1.0
            f_L = (wr_L - el_L).normalized()
            f_R = Vector((-f_L.x, f_L.y, f_L.z))
            steps = ribbed_cuff_steps or ((0.004, 0.90), (0.015, 0.85), (-0.009, 0.72))
            for step_d, rad_scale in steps:
                b_edges = [
                    e for e in bm.edges
                    if e.is_boundary
                    and abs(0.5 * (e.verts[0].co.x + e.verts[1].co.x)) > 0.135
                    and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < 0.62
                ]
                if not b_edges:
                    break
                res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
                vs = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
                for v in vs:
                    sx = 1.0 if v.co.x >= 0.0 else -1.0
                    ax = f_L if sx > 0 else f_R
                    orig_a = el_L if sx > 0 else Vector((-el_L.x, el_L.y, el_L.z))
                    t_p = (v.co - orig_a).dot(ax)
                    axis_p = orig_a + ax * (t_p + step_d)
                    rad_v = v.co - (orig_a + ax * t_p)
                    v.co = axis_p + rad_v * rad_scale
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    return _mesh_to_obj(name, bm, mat, col)


def _build_academy_tie(bvh_shell, mats, col):
    """Build sculpted modern academy tie (`M_TieAccent` #2B3E74) with crisp knot, tailored blade,
    diagonal uniform stripe (`M_TieStripe`) & metallic gold tie clip (`M_TieClip`) sitting cleanly over placket!"""
    parts = []

    def proj_front(x, z, offset):
        loc, norm, _, _ = bvh_shell.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
        if loc is None:
            loc, norm, _, _ = bvh_shell.find_nearest(Vector((x, -0.08, z)))
        n = norm.normalized() if (norm is not None and norm.length > 1e-5) else Vector((0.0, -1.0, 0.0))
        if n.y > 0.0:
            n = -n
        return loc + n * offset, n

    # 1. Crisp triangular Windsor tie knot right inside V-collar opening (z = 0.742 .. 0.766)
    knot_rows = [
        (0.766, 0.0112, 0.0082),
        (0.758, 0.0102, 0.0094),
        (0.749, 0.0078, 0.0086),
        (0.741, 0.0058, 0.0066),
    ]
    bm_k = bmesh.new()
    k_rings = []
    segs_k = 8
    for z, hw, depth in knot_rows:
        c_pt, n = proj_front(0.0, z, 0.0022)
        ring = []
        for s in range(segs_k):
            a = (s / segs_k) * 2.0 * math.pi  # 0=+X, pi/2=front(outward), pi=-X, 3pi/2=back(into shirt)
            ca, sa = math.cos(a), math.sin(a)
            # Flattened trapezoidal pillow knot cross-section
            out_d = depth * sa if sa > 0 else 0.0020 * sa
            p = c_pt + Vector((ca * hw, 0.0, 0.0)) + n * out_d
            ring.append(bm_k.verts.new(p))
        k_rings.append(ring)
    for ir in range(len(k_rings) - 1):
        ra, rb = k_rings[ir], k_rings[ir + 1]
        for s in range(segs_k):
            sn = (s + 1) % segs_k
            bm_k.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
    bm_k.faces.new(list(reversed(k_rings[0])))
    bm_k.faces.new(k_rings[-1])
    parts.append(_mesh_to_obj("_school_tie_knot", bm_k, mats["tie_accent"], col))

    # 2. Tailored Academy Tie Blade (z = 0.744 down to crisp diamond tip at z = 0.588 -> cleanly above waistband!)
    blade_rows = [
        (0.744, 0.0058, 0.0056),
        (0.720, 0.0078, 0.0058),
        (0.692, 0.0100, 0.0060),
        (0.664, 0.0120, 0.0062),
        (0.636, 0.0138, 0.0062),
        (0.608, 0.0150, 0.0060),
        (0.588, 0.0012, 0.0044),  # crisp pointed academy diamond tip!
    ]
    bm_bl = bmesh.new()
    f_grid, b_grid = [], []
    us = [-1.0, -0.45, 0.45, 1.0]
    for z, hw, proud in blade_rows:
        fr, br = [], []
        for u in us:
            x = u * hw
            # Gentle rounded fabric crown in center, sleek tapered bevel at edges
            p_off = proud if abs(u) < 0.7 else proud * 0.62
            p_f, n = proj_front(x, z, p_off)
            p_b = p_f - n * 0.0042
            fr.append(bm_bl.verts.new(p_f))
            br.append(bm_bl.verts.new(p_b))
        f_grid.append(fr)
        b_grid.append(br)

    nr = len(blade_rows)
    nu = len(us)
    for ir in range(nr - 1):
        for iu in range(nu - 1):
            bm_bl.faces.new((f_grid[ir][iu], f_grid[ir][iu + 1], f_grid[ir + 1][iu + 1], f_grid[ir + 1][iu]))
    for ir in range(nr - 1):
        bm_bl.faces.new((b_grid[ir][0], f_grid[ir][0], f_grid[ir + 1][0], b_grid[ir + 1][0]))
        bm_bl.faces.new((f_grid[ir][-1], b_grid[ir][-1], b_grid[ir + 1][-1], f_grid[ir + 1][-1]))
    for iu in range(nu - 1):
        bm_bl.faces.new((f_grid[-1][iu], f_grid[-1][iu + 1], b_grid[-1][iu + 1], b_grid[-1][iu]))
        bm_bl.faces.new((b_grid[0][iu], b_grid[0][iu + 1], f_grid[0][iu + 1], f_grid[0][iu]))
    parts.append(_mesh_to_obj("_school_tie_blade", bm_bl, mats["tie_accent"], col))

    # 3. Crisp Diagonal Academy Stripe Accent (`M_TieStripe`) cleanly wrapping lower-mid blade
    for si, z_c in enumerate((0.630, 0.614)):
        hw_s = 0.0138 if si == 0 else 0.0146
        pts_s = []
        for k in range(5):
            u = -1.0 + 2.0 * (k / 4.0)
            x = u * hw_s
            z = z_c + u * 0.0072  # crisp diagonal collegiate stripe angle!
            p_s, _ = proj_front(x, z, 0.0068 if abs(u) < 0.7 else 0.0052)
            pts_s.append((p_s.x, p_s.y, p_s.z, 0.0014, 0.0010))
        parts.append(_make_tube(f"_school_tie_stripe_{si}", pts_s, mats["tie_stripe"], col, segs=5, closed=False, cap_ends=True))

    # 4. Sleek Metallic Gold Tie Clip (`M_TieClip`) at chest mid-height (z = 0.668)
    clip_z = 0.668
    clip_pts = []
    for k in range(5):
        u = -0.25 + 1.32 * (k / 4.0)  # clips cleanly from right edge across tie front
        x = u * 0.0124
        p_c, _ = proj_front(x, clip_z, 0.0074 if abs(u) < 0.8 else 0.0058)
        clip_pts.append((p_c.x, p_c.y, p_c.z, 0.0014, 0.0016))
    parts.append(_make_tube("_school_tie_clip", clip_pts, mats["tie_clip"], col, segs=6, closed=False, cap_ends=True))

    return parts


def build_shirt_school(ctx, mats, col, arm):
    """5. shirt_form_school.glb: Modern Academy Uniform Shirt + Sculpted Tie + Gold Tie Clip!"""
    def off_fn(p, n):
        if abs(p.x) > 0.090 and p.z > 0.61:
            return p + n * 0.0078  # crisp tailored short sleeve (NOT puffy!)
        t_tuck = smoothstep(0.574, 0.606, p.z)
        off = 0.0028 + 0.0046 * t_tuck
        waist_band = math.exp(-((p.z - 0.618) / 0.036) ** 2)
        off += 0.0024 * waist_band
        if p.z > 0.735:
            off += 0.0018 * smoothstep(0.735, 0.768, p.z)
        return p + n * off

    shell = _extract_tailored_shirt_shell(
        ctx, keep_fs={259, 258, 260, 263}, z_bot=0.532, sleeve_cut_t=0.50,
        offset_fn=off_fn, smooth_iters=3, mat=mats["shirt_white"], col=col, name="_school_shell",
    )

    bm_sh = bmesh.new()
    bm_sh.from_mesh(shell.data)
    bmesh.ops.triangulate(bm_sh, faces=bm_sh.faces)
    bvh_shell = BVHTree.FromBMesh(bm_sh)
    bm_sh.free()

    parts = [shell]

    # 1. Snug crisp folded academy V-collar calibrated precisely to teen neck (framing tie knot crisply!)
    segs_c = 28
    col_specs = [
        (0.748, 0.038, 0.031, -0.004,  0.000, 0.000),  # inner stand base
        (0.766, 0.037, 0.030, -0.004, -0.005, 0.000),  # stand mid
        (0.782, 0.038, 0.031, -0.004, -0.011, 0.000),  # crisp top fold crest
        (0.775, 0.047, 0.040, -0.006, -0.009, 0.000),  # outer turn-down upper fold
        (0.748, 0.056, 0.048, -0.010, -0.002, 0.025),  # crisp tailored V-collar points hugging tie knot!
    ]
    ang_start = -math.pi * 0.5 + 0.16
    ang_end = math.pi * 1.5 - 0.16
    bm_col = bmesh.new()
    c_grid = []
    for ir, (zb, rx, ry, cy, fdip, pdrop) in enumerate(col_specs):
        row = []
        for iu in range(segs_c):
            u = iu / (segs_c - 1)
            phi = ang_start + u * (ang_end - ang_start)
            c_p, s_p = math.cos(phi), math.sin(phi)
            front_w = max(0.0, -s_p)
            pt_w = max(math.exp(-((u - 0.03) / 0.11) ** 2), math.exp(-((u - 0.97) / 0.11) ** 2))
            z = zb + fdip * (front_w ** 1.4) - pdrop * pt_w
            rad_boost = 1.0 + 0.20 * pt_w * (1.0 if ir == 4 else 0.45 if ir == 3 else 0.0)
            x = c_p * rx * rad_boost
            y = cy + s_p * ry * rad_boost
            row.append(bm_col.verts.new(Vector((x, y, z))))
        c_grid.append(row)
    for ir in range(len(c_grid) - 1):
        for iu in range(segs_c - 1):
            bm_col.faces.new((c_grid[ir][iu], c_grid[ir][iu + 1], c_grid[ir + 1][iu + 1], c_grid[ir + 1][iu]))
    ctx.push_outside_bvhs(bm_col, [ctx.bvh_c_neck, ctx.bvh_s_neck], min_clear=0.0038)
    outer_lapel_vs = [v for r in c_grid[3:] for v in r]
    for v in outer_lapel_vs:
        loc, norm, _, _ = bvh_shell.find_nearest(v.co)
        if loc is not None and norm.length > 1e-6:
            n = norm.normalized()
            sd = (v.co - loc).dot(n)
            if sd < 0.0048:
                v.co = v.co + n * (0.0048 - sd)
    parts.append(_mesh_to_obj("_school_collar", bm_col, mats["shirt_white"], col))

    # 2. Crisp center placket projected onto shirt shell
    placket = _project_panel_onto_bvh(
        "_school_placket",
        u_vals=[-0.009, 0.0, 0.009],
        z_vals=[0.562 + i * (0.742 - 0.562) / 8 for i in range(9)],
        bvh=bvh_shell,
        proud_fn=lambda u, v: 0.0022 if 0.1 < u < 0.9 else 0.0016,
        mat=mats["shirt_white"], col=col, thick=0.0025,
    )
    parts.append(placket)

    # 3. Sculpted Modern Academy Tie (#2B3E74) + Crisp Diagonal Stripe + Gold Tie Clip sitting cleanly over placket!
    parts.extend(_build_academy_tie(bvh_shell, mats, col))

    # 4. Crisp shirt buttons (`M_ShirtButton`) along placket (visible below tie tip & collar closure)
    for bi, bz in enumerate((0.580, 0.618, 0.656, 0.696)):
        loc, norm, _, _ = bvh_shell.ray_cast(Vector((0.0, -0.35, bz)), Vector((0.0, 1.0, 0.0)), 0.50)
        if loc is None:
            continue
        n = norm.normalized()
        if n.y > 0:
            n = -n
        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=1, radius=1.0)
        rot_q = Vector((0, 0, 1)).rotation_difference(n)
        pos = loc + n * 0.0030
        for v in bm_b.verts:
            v.co = pos + (rot_q @ Vector((v.co.x * 0.0034, v.co.y * 0.0034, v.co.z * 0.0012)))
        parts.append(_mesh_to_obj(f"_school_btn_{bi}", bm_b, mats["button"], col))

    # 5. Crisp tailored left chest pocket
    pocket = _project_panel_onto_bvh(
        "_school_pocket",
        u_vals=[0.024, 0.035, 0.046, 0.056],
        z_vals=[0.638, 0.650, 0.664, 0.674],
        bvh=bvh_shell,
        proud_fn=lambda u, v: 0.0030 if v > 0.78 else 0.0022,
        mat=mats["shirt_white"], col=col, thick=0.0020,
    )
    parts.append(pocket)

    # 6. Seamless M_HumanSkin continuations with DATA_TRANSFER normals
    parts.append(_build_collarbone_throat_skin(ctx, mats, col, top_z=0.772))
    parts.append(_build_bare_upper_arm_skin(ctx, mats, col, arm_cut_t=0.50))

    shirt = join_objs(parts, "shirt_form_school", col)
    ctx.bind_with_transferred_weights(shirt, arm, allowed_bones_fn=_shirt_allowed_bones, domain="upper")
    return shirt


def build_shirt_tee(ctx, mats, col, arm):
    """6. shirt_form_tee.glb: Clean Streetwear Crew Tee with ribbed crew collar, cuffed short sleeves,
    and untucked hem clearing trousers belt buckle with ZERO poke-through!"""
    def off_fn(p, n):
        if abs(p.x) > 0.090 and p.z > 0.61:
            return p + n * 0.0088  # youthful relaxed streetwear sleeve
        t_low = 1.0 - smoothstep(0.562, 0.660, p.z)
        off = 0.0082 + 0.0092 * t_low
        if p.y < 0.0 and p.z < 0.612:
            off += 0.0036 * (1.0 - smoothstep(0.562, 0.612, p.z))
        if p.z > 0.735:
            off += 0.0022 * smoothstep(0.735, 0.768, p.z)
        return p + n * off

    tee_hem_rings = [
        (0.546, 0.0175, 0.0040),
        (0.526, 0.0185, 0.0032),
        (0.506, 0.0185, 0.0026),
        (0.490, 0.0185, 0.0022),
        (0.478, 0.0185, 0.0018),
    ]
    shell = _extract_tailored_shirt_shell(
        ctx, keep_fs={259, 258, 260, 263}, z_bot=0.564, sleeve_cut_t=0.53,
        offset_fn=off_fn, smooth_iters=4, mat=mats["shirt_white"], col=col, name="_tee_shell",
        extend_hem_rings=tee_hem_rings, extra_clear_bvhs=[ctx.trousers_bvh, ctx.skirt_bvh],
        short_cuff_roll=True,
    )
    parts = [shell]

    # Crisp snug ribbed crew collar calibrated accurately to teen neck (rx=0.0445, ry=0.0365, cy=-0.004)
    segs_c = 28
    neck_pts = []
    for i in range(segs_c):
        a = (i / segs_c) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        front_w = max(0.0, -sa)
        x = ca * 0.0445
        y = -0.004 + sa * 0.0365
        z = 0.768 - 0.018 * (front_w ** 1.45)
        neck_pts.append((x, y, z, 0.0062, 0.0048))
    rib = _make_tube("_tee_collar", neck_pts, mats["shirt_white"], col, segs=8, closed=True)
    ctx.push_outside_bvhs(rib.data, [ctx.bvh_c_neck, ctx.bvh_s_neck], min_clear=0.0034)
    parts.append(rib)

    parts.append(_build_collarbone_throat_skin(ctx, mats, col, top_z=0.770))
    parts.append(_build_bare_upper_arm_skin(ctx, mats, col, arm_cut_t=0.53))

    tee = join_objs(parts, "shirt_form_tee", col)
    ctx.bind_with_transferred_weights(tee, arm, allowed_bones_fn=_shirt_allowed_bones, domain="upper")
    return tee


def build_shirt_hoodie(ctx, mats, col, arm):
    """7. shirt_form_hoodie.glb: Trendy Streetwear Hoodie with compact folded back hood, proud kangaroo pocket,
    cream drawstrings, ribbed hem clearing trousers belt & skirt waistband (ZERO z-fighting!),
    and clean pushed-up 3/4 streetwear sleeves clearing forearms +9.5mm with ZERO clipping!"""
    def off_fn(p, n):
        if abs(p.x) > 0.095 and p.z < 0.745:
            sh_soft = -0.0030 * smoothstep(0.675, 0.735, p.z)
            elbow_bump = 0.0038 * math.exp(-((p.z - 0.608) / 0.034) ** 2)
            return p + n * (0.0125 + sh_soft + elbow_bump)

        t_low = 1.0 - smoothstep(0.564, 0.680, p.z)
        off = 0.0108 + 0.0112 * t_low
        if p.y < 0.0 and p.z < 0.615:
            off += 0.0032 * (1.0 - smoothstep(0.564, 0.615, p.z))
        if p.z > 0.735:
            off += 0.0022 * smoothstep(0.735, 0.768, p.z)
        return p + n * off

    # Trendy slightly-tapered ribbed bottom hem band clearing BOTH trousers belt & skirt waistband!
    hoodie_hem_rings = [
        (0.548, 0.0220, 0.0032),
        (0.530, 0.0235, 0.0032),
        (0.512, 0.0240, 0.0030),  # body swell right above ribbed hem seam
        (0.502, 0.0218, 0.0028),  # crisp ribbed hem band step-in
        (0.486, 0.0212, 0.0026),  # clean bottom rib hem above skirt flare -> ZERO z-fighting!
    ]
    # Clean pushed-up 3/4 streetwear sleeves (`sleeve_cut_t = 1.48`, ending cleanly at mid-forearm!)
    # Include `258` so bisecting at z_bot=0.564 produces a 100% closed waist loop around front, sides & back!
    shell = _extract_tailored_shirt_shell(
        ctx, keep_fs={259, 258, 260, 263, 262}, z_bot=0.564, sleeve_cut_t=1.48,
        offset_fn=off_fn, smooth_iters=4, mat=mats["shirt_white"], col=col,
        name="_hoodie_shell", clear_forearms=True, extend_hem_rings=hoodie_hem_rings,
        extra_clear_bvhs=[ctx.trousers_bvh, ctx.skirt_bvh],
        ribbed_cuff_steps=((0.004, 0.90), (0.016, 0.86), (-0.008, 0.74)),
    )

    ctx.push_outside_bvhs(
        shell.data, [ctx.bvh_c_forearm, ctx.bvh_s_forearm], min_clear=0.0095,
        vert_filter=lambda p: abs(p.x) > 0.120 and 0.520 < p.z < 0.640, smooth_iters=1,
    )

    bm_hs = bmesh.new()
    bm_hs.from_mesh(shell.data)
    bmesh.ops.triangulate(bm_hs, faces=bm_hs.faces)
    bvh_shell = BVHTree.FromBMesh(bm_hs)
    bm_hs.free()

    parts = [shell]

    # 2. Compact folded back hood tailored snugly to teen neck (max y <= +0.094 so long hair clears cleanly!)
    bm_hood = bmesh.new()
    n_u = 28
    hood_rings = []
    h_specs = [
        (0.0, 0.746, 0.742, 0.047, -0.044,  0.044),
        (1.0, 0.766, 0.772, 0.046, -0.046,  0.050),
        (2.0, 0.780, 0.786, 0.051, -0.045,  0.064),
        (3.0, 0.772, 0.772, 0.065, -0.044,  0.086),
        (4.0, 0.756, 0.740, 0.077, -0.045,  0.093),  # compact folded back pouch peak (<= 0.094!)
        (5.0, 0.744, 0.706, 0.074, -0.042,  0.088),
        (6.0, 0.740, 0.694, 0.062, -0.036,  0.064),
    ]
    for ir, (_, zf, zb, rx, yf, yb) in enumerate(h_specs):
        ring = []
        for iu in range(n_u):
            phi = (iu / n_u) * 2.0 * math.pi
            cp, sp = math.cos(phi), math.sin(phi)
            bw = max(0.0, sp)
            fw = max(0.0, -sp)
            fold_dip = -0.0045 * math.exp(-((cp / 0.28) ** 2)) * bw if ir in (3, 4, 5) else 0.0
            rx_local = rx * (0.86 if fw > 0.2 else 1.0)
            x = cp * rx_local
            cy = 0.5 * (yf + yb)
            ry = 0.5 * (yb - yf)
            y = cy + sp * ry + fold_dip
            z = zf * (0.5 - 0.5 * sp) + zb * (0.5 + 0.5 * sp)
            ring.append(bm_hood.verts.new(Vector((x, y, z))))
        hood_rings.append(ring)

    for ir in range(len(hood_rings) - 1):
        ra, rb = hood_rings[ir], hood_rings[ir + 1]
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            bm_hood.faces.new((ra[iu], ra[iun], rb[iun], rb[iu]))
    bmesh.ops.smooth_vert(bm_hood, verts=list(bm_hood.verts), factor=0.22, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    ctx.push_outside_bvhs(bm_hood, [ctx.bvh_c_neck, ctx.bvh_s_neck], min_clear=0.0038)
    hood_obj = _mesh_to_obj("_hoodie_hood", bm_hood, mats["shirt_white"], col)
    parts.append(hood_obj)

    bm_hb = bmesh.new()
    bm_hb.from_mesh(hood_obj.data)
    bmesh.ops.triangulate(bm_hb, faces=bm_hb.faces)
    ctx.hood_bvh = BVHTree.FromBMesh(bm_hb)
    bm_hb.free()

    # 3. Proud front kangaroo pocket (`M_ShirtWhite`)
    bm_pk = bmesh.new()
    pk_z = [0.506, 0.524, 0.546, 0.568, 0.588]
    pk_hw = [0.068, 0.068, 0.062, 0.054, 0.046]
    nu = 9
    f_grid, b_grid = [], []
    for iz, (z, hw) in enumerate(zip(pk_z, pk_hw)):
        fr, br = [], []
        for iu in range(nu):
            t_u = (iu / (nu - 1)) * 2.0 - 1.0
            x = t_u * hw
            loc, norm, _, _ = bvh_shell.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
            if loc is None:
                loc, norm, _, _ = bvh_shell.find_nearest(Vector((x, -0.095, z)))
            n = norm.normalized() if (norm is not None and norm.length > 1e-5) else Vector((0, -1, 0))
            if n.y > 0:
                n = -n
            pillow = 0.0068 - 0.0022 * (t_u ** 2) - 0.0014 * ((iz / (len(pk_z) - 1) - 0.5) * 2.0) ** 2
            fr.append(bm_pk.verts.new(loc + n * pillow))
            br.append(bm_pk.verts.new(loc - n * 0.003))
        f_grid.append(fr)
        b_grid.append(br)
    nz_p = len(pk_z)
    for iz in range(nz_p - 1):
        for iu in range(nu - 1):
            bm_pk.faces.new((f_grid[iz][iu], f_grid[iz][iu + 1], f_grid[iz + 1][iu + 1], f_grid[iz + 1][iu]))
    for iu in range(nu - 1):
        bm_pk.faces.new((b_grid[0][iu], b_grid[0][iu + 1], f_grid[0][iu + 1], f_grid[0][iu]))
        bm_pk.faces.new((f_grid[-1][iu], f_grid[-1][iu + 1], b_grid[-1][iu + 1], b_grid[-1][iu]))
    for iz in range(nz_p - 1):
        bm_pk.faces.new((b_grid[iz][0], f_grid[iz][0], f_grid[iz + 1][0], b_grid[iz + 1][0]))
        bm_pk.faces.new((f_grid[iz][-1], b_grid[iz][-1], b_grid[iz + 1][-1], f_grid[iz + 1][-1]))
    parts.append(_mesh_to_obj("_hoodie_pocket", bm_pk, mats["shirt_white"], col))

    # 4. Cream drawstrings (`M_Drawstring`) draping cleanly down upper chest
    for sx in (1.0, -1.0):
        cord = []
        zs = [0.750, 0.732, 0.708, 0.684, 0.660, 0.648]
        for k, z in enumerate(zs):
            x = sx * (0.015 + 0.005 * (k / (len(zs) - 1)) + 0.0018 * math.sin(k * 1.1))
            loc, norm, _, _ = bvh_shell.ray_cast(Vector((x, -0.35, z)), Vector((0.0, 1.0, 0.0)), 0.50)
            if loc is not None:
                n = norm.normalized()
                if n.y > 0:
                    n = -n
                pt = loc + n * (0.0042 if k > 0 else 0.0020)
            else:
                pt = Vector((x, -0.075, z))
            r = 0.0025 if k < len(zs) - 1 else 0.0030
            cord.append((pt.x, pt.y, pt.z, r, r))
        parts.append(_make_tube(f"_hoodie_cord_{sx}", cord, mats["drawstring"], col, segs=6, closed=False, cap_ends=True))

    # 5. Inner M_HumanSkin throat continuation
    parts.append(_build_collarbone_throat_skin(ctx, mats, col, top_z=0.770))

    hoodie = join_objs(parts, "shirt_form_hoodie", col)
    ctx.bind_with_transferred_weights(hoodie, arm, allowed_bones_fn=_hoodie_allowed_bones, domain="upper")
    return hoodie


# ---------------------------------------------------------------------------
# C. 3 SLEEK MODERN TEEN BOTTOMS (M_PantsNavy, M_PantsWaist, M_HumanSkin)
# ---------------------------------------------------------------------------
def _pants_allowed_bones(p):
    """Strict lower-body bone mask -> ZERO hand/arm bleed onto hips or thighs!"""
    if p.z > 0.490:
        return {"Hips", "Spine"}
    side = "L" if p.x >= 0.0 else "R"
    if p.z > 0.340:
        return {"Hips", f"Thigh.{side}"}
    if p.z > 0.140:
        return {f"Thigh.{side}", f"Shin.{side}"}
    return {f"Shin.{side}", f"Foot.{side}"}


def _build_tailored_waistband(ctx, mats, col, z_bot=0.548, z_top=0.580, radial_off=0.0074, name="_waistband"):
    """Clean Layer-2 recessed waistband (`M_PantsWaist`) strictly around dual-body TRUNK waist."""
    segs = 28
    ctr_y = -0.022
    rings = []
    z_specs = [
        (z_top - 0.002, 0.0010),
        (z_top,         radial_off),
        (0.5 * (z_top + z_bot), radial_off + 0.0004),
        (z_bot,         radial_off + 0.0004),
    ]
    for z, off in z_specs:
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            d = Vector((math.cos(a), math.sin(a), 0.0))
            orig = Vector((0.0, ctr_y, z))
            r = 0.056
            for bvh in (ctx.bvh_c_trunk, ctx.bvh_s_trunk, ctx.bvh_env_trunk):
                loc, _, _, _ = bvh.ray_cast(orig + d * 0.25, -d, 0.24)
                if loc is not None:
                    r = max(r, (loc - orig).length)
            ring.append(orig + d * (r + off))
        sm = []
        for s in range(segs):
            p_prev, p_cur, p_next = ring[(s - 1) % segs], ring[s], ring[(s + 1) % segs]
            sm.append(p_cur * 0.5 + (p_prev + p_next) * 0.25)
        rings.append(sm)
    return _make_loft(name, rings, mats["pants_waist"], col), rings[2]


def build_pants_trousers(ctx, mats, col, arm):
    """8. pants_form_trousers.glb: Sleek Slim Teen Academy Slacks!
      - Built from athletic `MasterBody_Classic` so hips are sleek & straight (NOT curvy/puffy!)
        while `pants_form_trousers` hides `region_pelvis`, `region_thighs`, `region_shins` on BOTH bases!
      - Clean straight-slim tailored press drape from thigh -> knee -> crisp ankle cuff (z=0.068)
      - Low-profile recessed belt & flush gold buckle staying cleanly under untucked tees/hoodies!
    """
    bm = bmesh.new()
    bm.from_mesh(ctx.classic.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    keep_fs = {259, 258, 256, 257} | FACE_SET_REGIONS["region_feet"]
    del_faces = [bm.faces[i] for i, v in enumerate(ctx.fs_vals) if v not in keep_fs]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')

    _bisect_clip(bm, Vector((0, 0, 0.556)), Vector((0, 0, 1)), clear_outer=True)
    _bisect_clip(bm, Vector((0, 0, 0.048)), Vector((0, 0, -1)), clear_outer=True)
    bm.normal_update()

    # Sleek modern tailored academy straight-slim slacks (trim hips, clean straight lower leg drape!)
    orig_cos = [v.co.copy() for v in bm.verts]
    orig_nrms = [v.normal.copy() for v in bm.verts]
    for v, p, n in zip(bm.verts, orig_cos, orig_nrms):
        if p.z > 0.435:
            # Trim straight hip/pelvis (+5.2mm, ZERO ballooning!)
            off = 0.0052
            v.co = p + n * off
        else:
            nh = Vector((n.x, n.y, 0.0))
            nh = nh.normalized() if nh.length > 1e-4 else Vector((1.0 if p.x >= 0 else -1.0, 0.0, 0.0))
            t_down = 1.0 - smoothstep(0.068, 0.435, p.z)
            # Clean pressed straight-slim slacks: +5.8mm upper thigh -> +11.8mm knee/calf -> +13.0mm crisp cuff!
            # (Clears white crew socks by ~10mm AND hangs like real tailored slacks instead of tight leggings!)
            off_h = 0.0058 + 0.0074 * (t_down ** 0.78)
            v.co = Vector((p.x + nh.x * off_h, p.y + nh.y * off_h, p.z))

    non_bnd = [v for v in bm.verts if not v.is_boundary]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=non_bnd, factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Crisp flat horizontal ankle cuff at z = 0.068 (exposes crisp white crew sock flash above loafer!)
    _bisect_clip(bm, Vector((0, 0, 0.068)), Vector((0, 0, -1)), clear_outer=True)

    for sx in (1.0, -1.0):
        b_edges = [
            e for e in bm.edges
            if e.is_boundary
            and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < 0.074
            and 0.5 * (e.verts[0].co.x + e.verts[1].co.x) * sx > 0.0
        ]
        if not b_edges:
            continue
        b_vs = list({v for e in b_edges for v in e.verts})
        ctr = sum((v.co for v in b_vs), Vector()) / len(b_vs)
        res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
        ext_vs = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ext_vs:
            v.co = Vector((
                ctr.x + (v.co.x - ctr.x) * 0.74,
                ctr.y + (v.co.y - ctr.y) * 0.74,
                v.co.z + 0.009,
            ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    legs_obj = _mesh_to_obj("_trousers_legs", bm, mats["pants_navy"], col)

    # Low-profile recessed waistband (+7.2mm) + belt (+8.6mm) + flush buckle (<= +9.8mm -> ZERO poke-through!)
    wb_obj, wb_mid_ring = _build_tailored_waistband(ctx, mats, col, z_bot=0.548, z_top=0.580, radial_off=0.0072, name="_trousers_wb")
    parts = [legs_obj, wb_obj]

    ctr_w = Vector((0.0, -0.022, 0.564))
    belt_rings = []
    for z_b, dr in ((0.556, 0.0004), (0.557, 0.0014), (0.571, 0.0014), (0.572, 0.0004)):
        r = []
        for p in wb_mid_ring:
            d = Vector((p.x - ctr_w.x, p.y - ctr_w.y, 0.0)).normalized()
            r.append(Vector((p.x + d.x * dr, p.y + d.y * dr, z_b)))
        belt_rings.append(r)
    parts.append(_make_loft("_trousers_belt", belt_rings, mats["belt_leather"], col))

    n_wb = len(wb_mid_ring)
    for idx in (3, 11, 18, 22, 25):
        p = wb_mid_ring[idx % n_wb]
        d = Vector((p.x - ctr_w.x, p.y - ctr_w.y, 0.0)).normalized()
        tang = Vector((-d.y, d.x, 0.0))
        bm_lp = bmesh.new()
        bmesh.ops.create_cube(bm_lp, size=1.0)
        for v in bm_lp.verts:
            v.co = (
                Vector((p.x, p.y, 0.564))
                + d * (0.0012 + v.co.y * 0.0015)
                + tang * (v.co.x * 0.0060)
                + Vector((0, 0, v.co.z * 0.022))
            )
        parts.append(_mesh_to_obj(f"_trousers_loop_{idx}", bm_lp, mats["pants_waist"], col))

    front_p = min(wb_mid_ring, key=lambda q: q.y)
    bm_bk = bmesh.new()
    bx0, bx1 = -0.0115, 0.0115
    bz0, bz1 = 0.5570, 0.5710
    by_in = front_p.y - 0.0004
    by_out = front_p.y - 0.0024
    bars = [
        ((bx0, bx1), (bz1 - 0.0024, bz1)),
        ((bx0, bx1), (bz0, bz0 + 0.0024)),
        ((bx0, bx0 + 0.0025), (bz0, bz1)),
        ((bx1 - 0.0025, bx1), (bz0, bz1)),
        ((-0.0009, 0.0009), (bz0 + 0.002, bz1 - 0.002)),
    ]
    for (x0, x1), (z0, z1) in bars:
        res = bmesh.ops.create_cube(bm_bk, size=1.0)
        for v in res["verts"]:
            v.co = Vector((
                0.5 * (x0 + x1) + v.co.x * (x1 - x0),
                0.5 * (by_in + by_out) + v.co.y * (by_in - by_out),
                0.5 * (z0 + z1) + v.co.z * (z1 - z0),
            ))
    parts.append(_mesh_to_obj("_trousers_buckle", bm_bk, mats["belt_gold"], col))

    # Recessed inner M_HumanSkin ankle bridge (strictly inside socks & trouser cuff!)
    parts.append(_build_ankle_skin_cuffs(ctx, mats, col, z_bot=0.056, z_top=0.086, inset=0.0008))

    trousers = join_objs(parts, "pants_form_trousers", col)
    ctx.bind_with_transferred_weights(trousers, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")

    bm_tb = bmesh.new()
    bm_tb.from_mesh(trousers.data)
    bmesh.ops.triangulate(bm_tb, faces=bm_tb.faces)
    ctx.trousers_bvh = BVHTree.FromBMesh(bm_tb)
    bm_tb.free()
    return trousers


def build_pants_skirt(ctx, mats, col, arm):
    """9. pants_form_skirt.glb: High-Waist Anime Pleated Skirt!
      - Sharp crisp 16-pleat accordion skirt (`M_PantsNavy`, tintable!) + subtle crisp white academy hem stripe
      - Recessed waistband (`M_PantsWaist`), fitted dark `M_SafetyShorts` underneath
      - Seamless `M_HumanSkin` lower thigh/kneecap continuation
      - Sitting-proof lap-weighted front pleats (ZERO thigh poke-through in `sitting`!)
    """
    wb_obj, _ = _build_tailored_waistband(ctx, mats, col, z_bot=0.548, z_top=0.580, radial_off=0.0074, name="_skirt_wb")

    # Fitted dark M_SafetyShorts underneath
    bm_ss = _extract_fs_bmesh(ctx.env.data, ctx.fs_vals, {258, 256})
    _bisect_clip(bm_ss, Vector((0, 0, 0.552)), Vector((0, 0, 1)), clear_outer=True)
    _bisect_clip(bm_ss, Vector((0, 0, 0.398)), Vector((0, 0, -1)), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm_ss, faces=bm_ss.faces)
    bm_ss.normal_update()
    for v in bm_ss.verts:
        v.co = v.co + v.normal * 0.0036
    safety_obj = _mesh_to_obj("_skirt_safety", bm_ss, mats["safety_shorts"], col)

    thigh_skin_obj = _build_lower_thigh_skin(ctx, mats, col, top_z=0.418, w_soft=0.65)

    # Crisp 16-pleat High-Waist Anime Accordion Skirt (`z=0.550` -> `z=0.340`)
    n_pleats = 16
    segs_u = n_pleats * 4  # 64 radial samples
    n_v = 13
    z_top = 0.550
    z_hem = 0.340
    ctr_y = -0.016

    env_r_table = []
    for iv in range(n_v):
        tv = iv / (n_v - 1)
        z = z_top - tv * (z_top - z_hem)
        row_r = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi
            d = Vector((math.cos(phi), math.sin(phi), 0.0))
            orig = Vector((0.0, ctr_y, z))
            r_max = 0.058
            for bvh in (ctx.bvh_c_trunk, ctx.bvh_s_trunk, ctx.bvh_env_trunk):
                loc, _, _, _ = bvh.ray_cast(orig + d * 0.25, -d, 0.24)
                if loc is not None:
                    r_max = max(r_max, (loc - orig).length)
            row_r.append(r_max)
        max_x = max(abs(math.cos((iu / segs_u) * 2.0 * math.pi) * row_r[iu]) for iu in range(segs_u))
        max_yf = max(max(0.0, -math.sin((iu / segs_u) * 2.0 * math.pi)) * row_r[iu] for iu in range(segs_u))
        max_yb = max(max(0.0,  math.sin((iu / segs_u) * 2.0 * math.pi)) * row_r[iu] for iu in range(segs_u))
        env_r_table.append((z, max_x, max_yf, max_yb))

    rx_list = [e[1] for e in env_r_table]
    yf_list = [e[2] for e in env_r_table]
    yb_list = [e[3] for e in env_r_table]
    for i in range(1, n_v):
        rx_list[i] = max(rx_list[i], rx_list[i - 1] + 0.0026)
        yf_list[i] = max(yf_list[i], yf_list[i - 1] + 0.0034)
        yb_list[i] = max(yb_list[i], yb_list[i - 1] + 0.0024)

    skirt_rings = []
    for iv in range(n_v):
        tv = iv / (n_v - 1)
        z = z_top - tv * (z_top - z_hem)
        flare = smoothstep(0.20, 1.0, tv)
        clr_x = 0.0076 + 0.0205 * flare
        clr_f = 0.0076 + 0.0255 * flare
        clr_b = 0.0076 + 0.0190 * flare
        rx = rx_list[iv] + clr_x
        ry_f = yf_list[iv] + clr_f
        ry_b = yb_list[iv] + clr_b
        # Stitched-flat upper yoke above z=0.498 -> ZERO hoodie z-fighting; sharp knife pleats below!
        pleat_amp = 0.0086 * smoothstep(0.24, 0.54, tv)
        ring = []
        for iu in range(segs_u):
            phi = (iu / segs_u) * 2.0 * math.pi
            cp, sp = math.cos(phi), math.sin(phi)
            sub = iu % 4
            p_wave = (-0.68, 0.08, 0.86, 0.22)[sub]
            ry = ry_f if sp < 0.0 else ry_b
            bx = cp * rx
            by = ctr_y + sp * ry
            out_dir = Vector((cp / max(rx, 1e-4), sp / max(ry, 1e-4), 0.0)).normalized()
            p = Vector((bx, by, z)) + out_dir * (pleat_amp * p_wave)
            ring.append(p)
        skirt_rings.append(ring)

    inner_hem = []
    for p in skirt_rings[-1]:
        toward = Vector((0.0, ctr_y, p.z)) - p
        if toward.length > 1e-5:
            toward.normalize()
        inner_hem.append(p + toward * 0.014 + Vector((0.0, 0.0, 0.006)))
    skirt_rings.append(inner_hem)

    # Build pleated skirt mesh with crisp white academy hem accent stripe on band `iv == n_v - 3`!
    mesh_sk = bpy.data.meshes.new("_skirt_pleats")
    mesh_sk.materials.clear()
    mesh_sk.materials.append(mats["pants_navy"])  # 0: primary tintable skirt!
    mesh_sk.materials.append(mats["skirt_trim"])  # 1: subtle crisp academy hem accent stripe!
    skirt_shell = bpy.data.objects.new("_skirt_pleats", mesh_sk)
    link(skirt_shell, col)
    bm_sk = bmesh.new()
    bm_rings = [[bm_sk.verts.new(Vector(p)) for p in ring] for ring in skirt_rings]
    for iv in range(len(bm_rings) - 1):
        ra, rb = bm_rings[iv], bm_rings[iv + 1]
        is_trim_band = (iv == n_v - 3)
        for s in range(segs_u):
            sn = (s + 1) % segs_u
            f = bm_sk.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            f.material_index = 1 if is_trim_band else 0
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    bm_sk.to_mesh(mesh_sk)
    bm_sk.free()
    for p in mesh_sk.polygons:
        p.use_smooth = True

    for sub in (wb_obj, safety_obj, thigh_skin_obj):
        ctx.bind_with_transferred_weights(sub, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")

    def skirt_weight_fn(p):
        if p.z >= 0.542:
            return {"Hips": 1.0}
        t_v = 1.0 - smoothstep(0.448, 0.542, p.z)
        front_side_w = 1.0 - smoothstep(0.015, 0.072, p.y - ctr_y)
        w_thigh_tot = t_v * (0.20 + 0.66 * front_side_w)
        w_hip = 1.0 - w_thigh_tot
        s_L = smoothstep(-0.028, 0.028, p.x)
        return {
            "Hips": w_hip,
            "Thigh.L": w_thigh_tot * s_L,
            "Thigh.R": w_thigh_tot * (1.0 - s_L),
        }

    ctx.bind_with_transferred_weights(skirt_shell, arm, override_fn=skirt_weight_fn)

    bm_sb = bmesh.new()
    bm_sb.from_mesh(wb_obj.data)
    bm_sb.from_mesh(skirt_shell.data)
    bmesh.ops.triangulate(bm_sb, faces=bm_sb.faces)
    ctx.skirt_bvh = BVHTree.FromBMesh(bm_sb)
    bm_sb.free()

    skirt = join_objs([wb_obj, skirt_shell, safety_obj, thigh_skin_obj], "pants_form_skirt", col)
    skirt.parent = arm
    arm_mod = next((m for m in skirt.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod is None:
        arm_mod = skirt.modifiers.new("Armature", type='ARMATURE')
    arm_mod.object = arm
    return skirt


def build_pants_shorts(ctx, mats, col, arm):
    """10. pants_form_shorts.glb: Modern Casual Above-Knee Teen Shorts with subtle rolled cuff!"""
    bm = _extract_fs_bmesh(ctx.env.data, ctx.fs_vals, {259, 258, 256})
    _bisect_clip(bm, Vector((0, 0, 0.556)), Vector((0, 0, 1)), clear_outer=True)
    _bisect_clip(bm, Vector((0, 0, 0.338)), Vector((0, 0, -1)), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    for v in bm.verts:
        p = v.co
        n = v.normal
        t_hem = 1.0 - smoothstep(0.338, 0.470, p.z)
        v.co = p + n * (0.0074 + 0.0044 * t_hem)

    non_bnd = [v for v in bm.verts if not v.is_boundary]
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=non_bnd, factor=0.32, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Crisp subtle folded hem cuff at bottom of shorts (`z=0.338 -> 0.326` + inward return!)
    for dz, r_scale in ((-0.002, 1.045), (-0.011, 1.040), (0.009, 0.80)):
        b_edges = [e for e in bm.edges if e.is_boundary and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < 0.348]
        if not b_edges:
            break
        res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
        vs = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in vs:
            cx = 0.047 if v.co.x >= 0 else -0.047
            cy = -0.014
            v.co = Vector((
                cx + (v.co.x - cx) * r_scale,
                cy + (v.co.y - cy) * r_scale,
                v.co.z + dz,
            ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    legs_obj = _mesh_to_obj("_shorts_legs", bm, mats["pants_navy"], col)
    wb_obj, _ = _build_tailored_waistband(ctx, mats, col, z_bot=0.548, z_top=0.580, radial_off=0.0074, name="_shorts_wb")
    thigh_skin_obj = _build_lower_thigh_skin(ctx, mats, col, top_z=0.365, w_soft=0.50)

    shorts = join_objs([legs_obj, wb_obj, thigh_skin_obj], "pants_form_shorts", col)
    ctx.bind_with_transferred_weights(shorts, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")
    return shorts


# ---------------------------------------------------------------------------
# D. 2 STYLISH SHOES (+ CRISP WHITE SOCKS!) & SLIM ROUND ANIME GLASSES
# ---------------------------------------------------------------------------
def _shoe_weight_fn(p):
    side = "L" if p.x >= 0.0 else "R"
    if p.z < 0.052:
        return {f"Foot.{side}": 1.0}
    w_shin = smoothstep(0.052, 0.076, p.z) * 0.85
    return {f"Foot.{side}": 1.0 - w_shin, f"Shin.{side}": w_shin}


def _build_fitted_socks(ctx, mats, col, z_bot=0.036, z_top=0.136, cuff_h=0.012, name="_socks"):
    """Build crisp white crew or ankle socks (`M_SockWhite` #F7F8FC) extracted directly from
    `MasterBody_Env` shin+ankle so they hug the leg 100% seamlessly with ZERO shin poke-through
    AND stay ~8mm INSIDE trousers shin when paired with `pants_form_trousers`!"""
    bm = _extract_fs_bmesh(ctx.env.data, ctx.fs_vals, {257, 288})
    _bisect_clip(bm, Vector((0, 0, z_top)), Vector((0, 0, 1)), clear_outer=True)
    _bisect_clip(bm, Vector((0, 0, z_bot)), Vector((0, 0, -1)), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Smooth snug knit offset (+2.1mm shaft, +3.0mm plush folded ribbed top cuff!)
    orig_cos = [v.co.copy() for v in bm.verts]
    orig_nrms = [v.normal.copy() for v in bm.verts]
    for v, p, n in zip(bm.verts, orig_cos, orig_nrms):
        nh = Vector((n.x, n.y, 0.0))
        nh = nh.normalized() if nh.length > 1e-4 else Vector((1.0 if p.x >= 0 else -1.0, 0.0, 0.0))
        cuff_w = smoothstep(z_top - cuff_h - 0.003, z_top - cuff_h + 0.002, p.z)
        off = 0.0022 + 0.0009 * cuff_w
        v.co = Vector((p.x + nh.x * off, p.y + nh.y * off, p.z))

    # Light horizontal smoothing on interior sock shaft
    non_bnd = [v for v in bm.verts if not v.is_boundary]
    bmesh.ops.smooth_vert(bm, verts=non_bnd, factor=0.20, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Guarantee strict clearance over BOTH Classic & Soft shins (>= 1.8mm!)
    ctx.push_outside_bvhs(
        bm, [ctx.bvh_c_trunk, ctx.bvh_s_trunk], min_clear=0.0018,
        vert_filter=lambda p: p.z >= 0.060, smooth_iters=0,
    )

    # Clean turned-in top sock lip tucking neatly into the shin so there's ZERO dark void!
    for sx in (1.0, -1.0):
        b_edges = [
            e for e in bm.edges
            if e.is_boundary
            and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) > z_top - 0.005
            and 0.5 * (e.verts[0].co.x + e.verts[1].co.x) * sx > 0.0
        ]
        if not b_edges:
            continue
        b_vs = list({v for e in b_edges for v in e.verts})
        ctr = sum((v.co for v in b_vs), Vector()) / len(b_vs)
        res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
        ext_vs = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ext_vs:
            v.co = Vector((
                ctr.x + (v.co.x - ctr.x) * 0.80,
                ctr.y + (v.co.y - ctr.y) * 0.80,
                v.co.z - 0.005,
            ))

    return _mesh_to_obj(name, bm, mats["sock_white"], col)


def _shoe_footprint_ring(z, side_sign, y_heel, y_toe, half_w_heel, half_w_ball, half_w_toe,
                         x_heel=0.0425, x_toe=0.0495, segs=22, arch_pinch=0.09):
    """Build realistic sculpted left/right teen shoe footprint horizontal contour."""
    pts = []
    y_mid = 0.5 * (y_heel + y_toe)
    y_len = 0.5 * (y_heel - y_toe)
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        y = y_mid + sa * y_len
        u = max(0.0, min(1.0, (y_heel - y) / max(y_heel - y_toe, 1e-5)))
        cx = side_sign * (x_heel + (x_toe - x_heel) * u)
        if u < 0.40:
            hw = half_w_heel + (half_w_ball - half_w_heel) * smoothstep(0.0, 0.40, u)
        elif u < 0.72:
            hw = half_w_ball
        else:
            hw = half_w_ball + (half_w_toe - half_w_ball) * smoothstep(0.72, 1.0, u)
        is_inner = (ca * side_sign < 0.0)
        if is_inner:
            arch = math.exp(-(((u - 0.36) / 0.16) ** 2))
            hw *= (1.0 - arch_pinch * arch)
        x = cx + ca * hw
        pts.append(Vector((x, y, z)))
    return pts


def _ground_flush_zero(obj):
    """Guarantee strict mathematical ground flush min_z == 0.000000 (glTF minY == 0.0000)."""
    min_z = min(v.co.z for v in obj.data.vertices)
    for v in obj.data.vertices:
        v.co.z -= min_z
        if v.co.z < 0.0003:
            v.co.z = 0.0
    obj.data.update()


def build_shoes_loafers(ctx, mats, col, arm):
    """11. shoes_form_loafers.glb: Academy Loafers + Crisp White Crew Socks (`M_SockWhite` #F7F8FC)!
      - Glossy dark brown leather loafer with penny strap, moc-toe apron & neat sole (minY == 0.0000!)
      - Crisp white crew socks (`z = 0.036 .. 0.136`) hugging ankle/shin cleanly!
    """
    shoe_parts = []
    for sx in (1.0, -1.0):
        # 1. Neat dark dress sole strictly flush Z = 0.0000
        sole_rings = [
            _shoe_footprint_ring(0.0000, sx, 0.029, -0.105, 0.0205, 0.0268, 0.0180, arch_pinch=0.14),
            _shoe_footprint_ring(0.0095, sx, 0.030, -0.106, 0.0212, 0.0276, 0.0190, arch_pinch=0.14),
            _shoe_footprint_ring(0.0122, sx, 0.028, -0.103, 0.0205, 0.0268, 0.0180, arch_pinch=0.12),
        ]
        shoe_parts.append(_make_loft(f"_lfr_sole_{sx}", sole_rings, mats["lfr_sole"], col, cap_start=True, cap_end=False))

        # 2. Glossy dark brown leather academy loafer upper
        segs = 22
        up_rings = []
        l_specs = [
            (0.0122, 0.0122, 0.028, -0.103, 0.0205, 0.0268, 0.0180),
            (0.0255, 0.0225, 0.026, -0.098, 0.0200, 0.0258, 0.0165),
            (0.0380, 0.0275, 0.024, -0.084, 0.0195, 0.0238, 0.0142),
            (0.0460, 0.0295, 0.022, -0.056, 0.0188, 0.0215, 0.0132),
            (0.0485, 0.0375, 0.020, -0.025, 0.0182, 0.0194, 0.0130),
            (0.0395, 0.0315, 0.016, -0.018, 0.0155, 0.0168, 0.0120),
        ]
        for z_heel, z_toe, yh, yt, hwh, hwb, hwt in l_specs:
            base_r = _shoe_footprint_ring(0.0, sx, yh, yt, hwh, hwb, hwt, segs=segs, arch_pinch=0.11)
            shaped = []
            for p in base_r:
                u = max(0.0, min(1.0, (yh - p.y) / max(yh - yt, 1e-5)))
                scoop = -0.0055 * math.exp(-(((u - 0.34) / 0.16) ** 2)) if z_heel > 0.042 else 0.0
                z = z_heel * (1.0 - smoothstep(0.18, 0.90, u)) + z_toe * smoothstep(0.18, 0.90, u) + scoop
                shaped.append(Vector((p.x, p.y, z)))
            up_rings.append(shaped)
        shoe_parts.append(_make_loft(f"_lfr_up_{sx}", up_rings, mats["lfr_leather"], col, cap_start=False, cap_end=True))

        # 3. Classic penny-loafer saddle strap across the instep
        cx_s = sx * 0.046
        strap = [
            (cx_s - 0.022, -0.044, 0.023, 0.0068, 0.0024),
            (cx_s - 0.015, -0.046, 0.037, 0.0074, 0.0026),
            (cx_s,         -0.047, 0.043, 0.0082, 0.0028),
            (cx_s + 0.015, -0.046, 0.037, 0.0074, 0.0026),
            (cx_s + 0.022, -0.044, 0.023, 0.0068, 0.0024),
        ]
        shoe_parts.append(_make_tube(f"_lfr_strap_{sx}", strap, mats["lfr_leather"], col, segs=6, closed=False, cap_ends=True))

        # 4. Crisp moc-toe stitched apron ridge around forefoot
        apron = []
        n_ap = 11
        for k in range(n_ap):
            ang = math.pi * (0.08 + 0.84 * (k / (n_ap - 1)))
            ax = cx_s + math.cos(ang) * 0.0175
            ay = -0.056 - math.sin(ang) * 0.032
            az = 0.0295 - 0.0045 * math.sin(ang)
            apron.append((ax, ay, az, 0.0018, 0.0015))
        shoe_parts.append(_make_tube(f"_lfr_apron_{sx}", apron, mats["lfr_leather"], col, segs=5, closed=False, cap_ends=True))

    # 5. Crisp White Academy Crew Socks (`M_SockWhite` #F7F8FC, z=0.034..0.138) + recessed inner M_HumanSkin bridge
    socks_obj = _build_fitted_socks(ctx, mats, col, z_bot=0.034, z_top=0.138, cuff_h=0.013, name="_lfr_socks")
    skin_inner = _build_ankle_skin_cuffs(ctx, mats, col, z_bot=0.042, z_top=0.072, inset=0.0014)

    # Bind shoes with clean foot/ankle weights, and socks+inner skin with exact transferred MasterBody shin weights!
    shoe_base = join_objs(shoe_parts, "_lfr_base", col)
    ctx.bind_with_transferred_weights(shoe_base, arm, override_fn=_shoe_weight_fn)
    ctx.bind_with_transferred_weights(socks_obj, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")
    ctx.bind_with_transferred_weights(skin_inner, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")

    loafers = join_objs([shoe_base, socks_obj, skin_inner], "shoes_form_loafers", col)
    _ground_flush_zero(loafers)
    loafers.parent = arm
    arm_mod = next((m for m in loafers.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod is None:
        arm_mod = loafers.modifiers.new("Armature", type='ARMATURE')
    arm_mod.object = arm
    return loafers


def build_shoes_sneakers(ctx, mats, col, arm):
    """12. shoes_form_sneakers.glb: Chunky Streetwear Sneakers + Crisp White Ankle Socks!
      - Thick white streetwear midsole, bright sky-blue side stripe & coral heel accent, rounded toe box, laces
      - Crisp white ankle socks (`M_SockWhite` #F7F8FC, z=0.038..0.094) hugging ankle seam cleanly
      - Strictly flush minY == 0.0000!
    """
    shoe_parts = []
    for sx in (1.0, -1.0):
        # 1. Flat dark grip outsole strictly flush Z = 0.0000
        out_rings = [
            _shoe_footprint_ring(0.0000, sx, 0.033, -0.109, 0.0235, 0.0298, 0.0230),
            _shoe_footprint_ring(0.0055, sx, 0.034, -0.110, 0.0245, 0.0308, 0.0240),
        ]
        shoe_parts.append(_make_loft(f"_snk_out_{sx}", out_rings, mats["snk_outsole"], col, cap_start=True, cap_end=False))

        # 2. Chunky crisp white streetwear midsole (`z = 0.0055 -> 0.0205` with trendy flared sculpted wall!)
        mid_rings = [
            _shoe_footprint_ring(0.0055, sx, 0.034, -0.110, 0.0245, 0.0308, 0.0240),
            _shoe_footprint_ring(0.0130, sx, 0.036, -0.111, 0.0258, 0.0318, 0.0248),
            _shoe_footprint_ring(0.0205, sx, 0.033, -0.107, 0.0238, 0.0298, 0.0230),
        ]
        shoe_parts.append(_make_loft(f"_snk_mid_{sx}", mid_rings, mats["snk_sole"], col, cap_start=False, cap_end=False))

        # 3. Sculpted streetwear sneaker upper (rounded chunky toe box + plush padded ankle collar)
        segs = 22
        up_rings = []
        u_specs = [
            (0.0205, 0.0205, 0.033, -0.107, 0.0238, 0.0298, 0.0230),
            (0.0315, 0.0285, 0.031, -0.103, 0.0232, 0.0288, 0.0216),
            (0.0435, 0.0335, 0.028, -0.090, 0.0222, 0.0268, 0.0188),
            (0.0545, 0.0345, 0.025, -0.064, 0.0212, 0.0242, 0.0156),
            (0.0585, 0.0380, 0.022, -0.026, 0.0202, 0.0218, 0.0150),
            (0.0495, 0.0355, 0.018, -0.018, 0.0168, 0.0182, 0.0138),
        ]
        for z_heel, z_toe, yh, yt, hwh, hwb, hwt in u_specs:
            base_r = _shoe_footprint_ring(0.0, sx, yh, yt, hwh, hwb, hwt, segs=segs)
            shaped = []
            for p in base_r:
                u = max(0.0, min(1.0, (yh - p.y) / max(yh - yt, 1e-5)))
                z = z_heel * (1.0 - smoothstep(0.15, 0.92, u)) + z_toe * smoothstep(0.15, 0.92, u)
                shaped.append(Vector((p.x, p.y, z)))
            up_rings.append(shaped)
        shoe_parts.append(_make_loft(f"_snk_up_{sx}", up_rings, mats["snk_upper"], col, cap_start=False, cap_end=True))

        # 4. Sculpted sneaker tongue rising cleanly up the instep
        cx_t = sx * 0.046
        tongue_pts = [
            (cx_t, -0.070, 0.034, 0.0155, 0.0046),
            (cx_t, -0.050, 0.043, 0.0165, 0.0052),
            (cx_t, -0.030, 0.055, 0.0160, 0.0050),
            (cx_t, -0.019, 0.064, 0.0135, 0.0040),
        ]
        shoe_parts.append(_make_tube(f"_snk_tongue_{sx}", tongue_pts, mats["snk_upper"], col, segs=8, closed=False, cap_ends=True))

        # 5. 4 crisp white laces across vamp
        for li, (ly, lz, lhw) in enumerate((
            (-0.066, 0.0395, 0.0150),
            (-0.054, 0.0445, 0.0155),
            (-0.042, 0.0498, 0.0155),
            (-0.031, 0.0552, 0.0145),
        )):
            lace = [
                (cx_t - lhw, ly, lz - 0.0015, 0.0022, 0.0018),
                (cx_t,       ly, lz + 0.0015, 0.0024, 0.0019),
                (cx_t + lhw, ly, lz - 0.0015, 0.0022, 0.0018),
            ]
            shoe_parts.append(_make_tube(f"_snk_lace_{sx}_{li}", lace, mats["snk_sole"], col, segs=6, closed=False, cap_ends=True))

        # 6. Bright Sky-Blue Streetwear Side Stripes (`M_SneakerAccent`) + Coral Heel Tab (`M_SneakerCoral`)!
        for side_m in (1.0, -1.0):
            stripe = [
                (sx * 0.044 + side_m * 0.0235,  0.014, 0.044, 0.0034, 0.0050),
                (sx * 0.046 + side_m * 0.0268, -0.014, 0.034, 0.0032, 0.0046),
                (sx * 0.047 + side_m * 0.0278, -0.046, 0.026, 0.0030, 0.0040),
                (sx * 0.048 + side_m * 0.0265, -0.068, 0.024, 0.0024, 0.0032),
            ]
            shoe_parts.append(_make_tube(f"_snk_stripe_{sx}_{side_m}", stripe, mats["snk_accent"], col, segs=6, closed=False, cap_ends=True))

        tab = [
            (sx * 0.0425 - 0.012, 0.025, 0.0555, 0.0036, 0.0048),
            (sx * 0.0425,         0.027, 0.0585, 0.0040, 0.0055),
            (sx * 0.0425 + 0.012, 0.025, 0.0555, 0.0036, 0.0048),
        ]
        shoe_parts.append(_make_tube(f"_snk_heel_{sx}", tab, mats["snk_coral"], col, segs=6, closed=False, cap_ends=True))

    # 7. Crisp White Ankle Socks (`M_SockWhite` #F7F8FC, z=0.038..0.095) + recessed inner M_HumanSkin bridge
    socks_obj = _build_fitted_socks(ctx, mats, col, z_bot=0.038, z_top=0.095, cuff_h=0.011, name="_snk_socks")
    skin_inner = _build_ankle_skin_cuffs(ctx, mats, col, z_bot=0.044, z_top=0.072, inset=0.0014)

    shoe_base = join_objs(shoe_parts, "_snk_base", col)
    ctx.bind_with_transferred_weights(shoe_base, arm, override_fn=_shoe_weight_fn)
    ctx.bind_with_transferred_weights(socks_obj, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")
    ctx.bind_with_transferred_weights(skin_inner, arm, allowed_bones_fn=_pants_allowed_bones, domain="lower")

    sneakers = join_objs([shoe_base, socks_obj, skin_inner], "shoes_form_sneakers", col)
    _ground_flush_zero(sneakers)
    sneakers.parent = arm
    arm_mod = next((m for m in sneakers.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod is None:
        arm_mod = sneakers.modifiers.new("Armature", type='ARMATURE')
    arm_mod.object = arm
    return sneakers


def build_glasses_round(ctx, mats, col, arm):
    """13. glasses_form_round.glb: Slim Round Anime Glasses fitted with sub-mm precision to
    `studio_landmarks.json` (eye_L/R, eye_z ~ 0.866, nose_bridge, ear_L/R)!"""
    lm_c, lm_s = ctx.landmarks["classic"], ctx.landmarks["soft"]

    # Both Teen Boy & Teen Girl share eye_x = 0.0279, eye_z = 0.8662, nose_bridge_y = -0.0789!
    eye_x = 0.5 * (lm_c["eye_L"][0] + lm_s["eye_L"][0])            # 0.02790
    eye_z = 0.5 * (lm_c["eye_L"][2] + lm_s["eye_L"][2])            # 0.86624
    nose_y = min(lm_c["nose_bridge"][1], lm_s["nose_bridge"][1])   # -0.07897
    front_y = nose_y - 0.0062                                      # -0.0852 (snug & clip-free!)
    lens_r = 0.0170   # generously frames luminous anime eyes while staying strictly below bangs!
    rim_r = 0.00105   # ultra-slim stylish metallic wire anime rim!

    ear_z = 0.5 * (lm_c["ear_L"][2] + lm_s["ear_L"][2]) + 0.0110   # top of ear crest (~0.8682)
    ear_y = 0.5 * (lm_c["ear_L"][1] + lm_s["ear_L"][1])            # -0.0044
    ear_x = max(abs(lm_c["ear_L"][0]), abs(lm_s["ear_L"][0]))      # 0.0561
    temple_x = max(abs(lm_c["cranium_bbox_max"][0]), abs(lm_s["cranium_bbox_max"][0])) + 0.0028

    parts = []
    segs_rim = 24
    for sx in (1.0, -1.0):
        cx = sx * eye_x
        # 1. Slim round metallic wire rim
        rim_pts = []
        for i in range(segs_rim):
            a = (i / segs_rim) * 2.0 * math.pi
            wrap_y = front_y + 0.0016 * max(0.0, sx * math.cos(a))
            rim_pts.append((cx + lens_r * math.cos(a), wrap_y, eye_z + lens_r * math.sin(a), rim_r, rim_r))
        parts.append(_make_tube(f"_gls_rim_{sx}", rim_pts, mats["gls_metal"], col, segs=7, closed=True))

        # 2. Translucent low-alpha glass lens disk (`M_GlassLens`, alpha=0.14 < 0.99)
        bm_l = bmesh.new()
        center_v = bm_l.verts.new(Vector((cx, front_y + 0.0004, eye_z)))
        ring_v = []
        for i in range(segs_rim):
            a = (i / segs_rim) * 2.0 * math.pi
            wrap_y = front_y + 0.0016 * max(0.0, sx * math.cos(a)) + 0.0004
            ring_v.append(bm_l.verts.new(Vector((
                cx + (lens_r - 0.0005) * math.cos(a),
                wrap_y,
                eye_z + (lens_r - 0.0005) * math.sin(a),
            ))))
        for i in range(segs_rim):
            bm_l.faces.new((center_v, ring_v[i], ring_v[(i + 1) % segs_rim]))
        parts.append(_mesh_to_obj(f"_gls_lens_{sx}", bm_l, mats["gls_lens"], col))

        # 3. Slim metallic endpiece + temple arm curving cleanly outside cheeks & resting behind ears
        outer_x = sx * (eye_x + lens_r)
        temple_pts = [
            (outer_x,                 front_y + 0.0016, eye_z + 0.0020, 0.0011, 0.0011),
            (sx * (temple_x - 0.002), front_y + 0.0075, eye_z + 0.0020, 0.0010, 0.0011),
            (sx * (temple_x + 0.001), -0.048,           eye_z + 0.0018, 0.0009, 0.0012),
            (sx * (temple_x + 0.001), -0.020,           ear_z + 0.0012, 0.0009, 0.0012),
            (sx * (ear_x + 0.0005),   ear_y - 0.001,    ear_z + 0.0004, 0.0009, 0.0012),
            (sx * (ear_x - 0.0010),   ear_y + 0.011,    ear_z - 0.0055, 0.0009, 0.0013),
            (sx * (ear_x - 0.0018),   ear_y + 0.017,    ear_z - 0.0175, 0.0009, 0.0012),
        ]
        parts.append(_make_tube(f"_gls_temple_{sx}", temple_pts, mats["gls_metal"], col, segs=6, closed=False, cap_ends=True))

        # 4. Delicate nose pad arm resting gently near nose bridge
        inner_x = sx * (eye_x - lens_r)
        pad_pts = [
            (inner_x,     front_y + 0.0005, eye_z - 0.0022, 0.00065, 0.00065),
            (sx * 0.0070, nose_y - 0.0024,  eye_z - 0.0032, 0.00080, 0.00120),
        ]
        parts.append(_make_tube(f"_gls_pad_{sx}", pad_pts, mats["gls_metal"], col, segs=5, closed=False, cap_ends=True))

    # 5. Clean thin arched metallic nose bridge connecting left & right rims
    ix = eye_x - lens_r
    bridge_pts = [
        (-ix,        front_y,          eye_z + 0.0018, 0.00095, 0.00095),
        (-ix * 0.55, front_y + 0.0012, eye_z + 0.0038, 0.00095, 0.00095),
        (0.0,        front_y + 0.0016, eye_z + 0.0044, 0.00095, 0.00095),
        ( ix * 0.55, front_y + 0.0012, eye_z + 0.0038, 0.00095, 0.00095),
        ( ix,        front_y,          eye_z + 0.0018, 0.00095, 0.00095),
    ]
    parts.append(_make_tube("_gls_bridge", bridge_pts, mats["gls_metal"], col, segs=6, closed=False, cap_ends=True))

    glasses = join_objs(parts, "glasses_form_round", col)
    bind_rigid(glasses, arm, "Head")
    return glasses


# ---------------------------------------------------------------------------
# Export & Automated GLB Binary Verification
# ---------------------------------------------------------------------------
def _read_ibm_array(gltf, blob):
    acc_idx = gltf["skins"][0]["inverseBindMatrices"]
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"] * 16
    return struct.unpack_from(f"<{count}f", blob, offset)


def audit_wardrobe_glb(glb_path, ref_bones, ref_ibms, req_mats, check_ground=False, check_translucent_lens=False):
    with open(glb_path, "rb") as f:
        data = f.read()
    sz = len(data)
    jlen = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    bin_off = 20 + jlen
    blen = struct.unpack_from("<I", data, bin_off)[0]
    blob = data[bin_off + 8:bin_off + 8 + blen]

    errs = []
    if sz > MAX_BYTES:
        errs.append(f"size {sz:,} > {MAX_BYTES:,}")

    anims = gltf.get("animations", [])
    if len(anims) != 0:
        errs.append(f"animations={len(anims)} (expected 0)")

    skins = gltf.get("skins", [])
    max_ibm_diff = -1.0
    if len(skins) != 1:
        errs.append(f"skins={len(skins)} (expected 1)")
    else:
        joints = [gltf["nodes"][j]["name"] for j in skins[0]["joints"]]
        if joints != ref_bones:
            errs.append(f"bone mismatch: {joints}")
        else:
            ibms = _read_ibm_array(gltf, blob)
            max_ibm_diff = max(abs(a - b) for a, b in zip(ibms, ref_ibms))
            if max_ibm_diff > 1e-6:
                errs.append(f"max_IBM_diff={max_ibm_diff:.8f}")

    mat_names = {m.get("name") for m in gltf.get("materials", [])}
    missing = set(req_mats) - mat_names
    if missing:
        errs.append(f"missing mats: {sorted(missing)}")

    if check_translucent_lens:
        lens_mat = next((m for m in gltf.get("materials", []) if m.get("name") == "M_GlassLens"), None)
        if lens_mat is None:
            errs.append("missing M_GlassLens")
        else:
            bc = lens_mat.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])
            alpha = bc[3] if len(bc) >= 4 else 1.0
            if alpha >= 0.99:
                errs.append(f"M_GlassLens alpha={alpha:.3f} >= 0.99")

    min_y, max_y = 1e9, -1e9
    verts, tris = 0, 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is not None:
                acc = gltf["accessors"][pos_idx]
                verts += acc["count"]
                if "min" in acc:
                    min_y = min(min_y, acc["min"][1])
                if "max" in acc:
                    max_y = max(max_y, acc["max"][1])
            idx_acc = prim.get("indices")
            if idx_acc is not None:
                tris += gltf["accessors"][idx_acc]["count"] // 3

    if check_ground and abs(min_y) > 0.0005:
        errs.append(f"minY={min_y:.5f} != 0.0000")

    status = "PASS" if not errs else f"FAIL ({'; '.join(errs)})"
    print(
        f"[QA] {os.path.basename(glb_path):26s}: {status} | {sz:6,d} B | "
        f"{verts:4,d}v {tris:4,d}t | IBM={max_ibm_diff:.7f} | anims={len(anims)} | "
        f"minY={min_y:+.4f} | mats={sorted(mat_names)}"
    )
    return not errs, {
        "file": os.path.basename(glb_path),
        "bytes": sz,
        "verts": verts,
        "tris": tris,
        "max_ibm_diff": max_ibm_diff,
        "anims": len(anims),
        "minY": min_y,
        "mats": sorted(mat_names),
        "ok": not errs,
        "errs": errs,
    }


# ---------------------------------------------------------------------------
# 8-Panel Runtime-Exact QA Contact Sheet (Imports REAL Exported GLBs!)
# ---------------------------------------------------------------------------
def _import_glb_objects(filepath):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    after = set(bpy.data.objects)
    return list(after - before)


def _assemble_runtime_avatar(base_glb, item_glbs, clip_name, frame):
    """Exact replica of Three.js runtime assembly: import base GLB + item GLBs, hide regions, rebind SharedRig!"""
    reset_scene()
    base_objs = _import_glb_objects(base_glb)
    base_arm = next(o for o in base_objs if o.type == 'ARMATURE')

    hide_set = set()
    for item_id, _ in item_glbs:
        hide_set.update(ITEM_HIDES.get(item_id, []))

    for o in base_objs:
        if o.type == 'MESH':
            base_name = o.name.split(".")[0]
            if base_name in hide_set:
                o.hide_viewport = True
                o.hide_render = True

    for item_id, glb_path in item_glbs:
        new_objs = _import_glb_objects(glb_path)
        dup_arms = [o for o in new_objs if o.type == 'ARMATURE']
        for o in new_objs:
            if o.type == 'MESH':
                mw = o.matrix_world.copy()
                o.parent = base_arm
                o.matrix_world = mw
                for m in o.modifiers:
                    if m.type == 'ARMATURE':
                        m.object = base_arm
        for da in dup_arms:
            d_data = da.data
            bpy.data.objects.remove(da, do_unlink=True)
            if d_data.users == 0:
                bpy.data.armatures.remove(d_data, do_unlink=True)

    act = next((a for a in bpy.data.actions if a.name == clip_name or a.name.endswith(f"_{clip_name}")), None)
    if act is not None and base_arm.animation_data is not None:
        for tr in base_arm.animation_data.nla_tracks:
            tr.mute = True
        base_arm.animation_data.action = act
        if hasattr(act, "slots") and len(act.slots) > 0:
            base_arm.animation_data.action_slot = act.slots[0]
        bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    return base_arm


def render_wardrobe_qa_sheet(out_path, landmarks):
    """Render 1920x960 (4x2, 480x480 each) bright clean studio QA contact sheet across all 8 scenarios!"""
    base_c = os.path.join(BASES_DIR, "base_human_form.glb")
    base_s = os.path.join(BASES_DIR, "base_human_form_soft.glb")
    g = lambda d, f: os.path.join(d, f)

    hc_c = landmarks["classic"]["head_center"]
    hc_s = landmarks["soft"]["head_center"]

    panels = [
        # P1: Boy idle front (hair_form_short + glasses_form_round + shirt_form_school w/ tie + trousers + loafers)
        (
            "P1 Boy Academy Uniform", base_c,
            [
                ("hair_form_short", g(HAIR_DIR, "hair_form_short.glb")),
                ("glasses_form_round", g(GLASSES_DIR, "glasses_form_round.glb")),
                ("shirt_form_school", g(CLOTHES_DIR, "shirt_form_school.glb")),
                ("pants_form_trousers", g(CLOTHES_DIR, "pants_form_trousers.glb")),
                ("shoes_form_loafers", g(SHOES_DIR, "shoes_form_loafers.glb")),
            ],
            "idle", 1, (0.28, -2.02, 0.54), (0.0, 0.0, 0.48), 62.0,
        ),
        # P2: Boy idle front (shirt_form_tee + pants_form_trousers -> verify ZERO belt-buckle poke-through!)
        (
            "P2 Boy Tee+Trousers", base_c,
            [
                ("hair_form_short", g(HAIR_DIR, "hair_form_short.glb")),
                ("shirt_form_tee", g(CLOTHES_DIR, "shirt_form_tee.glb")),
                ("pants_form_trousers", g(CLOTHES_DIR, "pants_form_trousers.glb")),
                ("shoes_form_sneakers", g(SHOES_DIR, "shoes_form_sneakers.glb")),
            ],
            "idle", 1, (0.22, -1.96, 0.54), (0.0, 0.0, 0.48), 62.0,
        ),
        # P3: Girl idle front (hair_form_bob + shirt_form_hoodie + pants_form_skirt + sneakers w/ socks)
        (
            "P3 Girl Hoodie+Skirt", base_s,
            [
                ("hair_form_bob", g(HAIR_DIR, "hair_form_bob.glb")),
                ("shirt_form_hoodie", g(CLOTHES_DIR, "shirt_form_hoodie.glb")),
                ("pants_form_skirt", g(CLOTHES_DIR, "pants_form_skirt.glb")),
                ("shoes_form_sneakers", g(SHOES_DIR, "shoes_form_sneakers.glb")),
            ],
            "idle", 1, (0.24, -2.02, 0.54), (0.0, 0.0, 0.48), 62.0,
        ),
        # P4: Girl SEATED side-3/4 (sitting f1: ponytail + school w/ tie + skirt + loafers w/ crew socks!)
        (
            "P4 Girl Sitting Skirt", base_s,
            [
                ("hair_form_ponytail", g(HAIR_DIR, "hair_form_ponytail.glb")),
                ("shirt_form_school", g(CLOTHES_DIR, "shirt_form_school.glb")),
                ("pants_form_skirt", g(CLOTHES_DIR, "pants_form_skirt.glb")),
                ("shoes_form_loafers", g(SHOES_DIR, "shoes_form_loafers.glb")),
            ],
            "sitting", 1, (1.30, -1.16, 0.44), (0.0, -0.07, 0.36), 60.0,
        ),
        # P5: Girl back 3/4 (hair_form_long + shirt_form_hoodie + pants_form_shorts + sneakers!)
        (
            "P5 Girl Back Long+Hoodie", base_s,
            [
                ("hair_form_long", g(HAIR_DIR, "hair_form_long.glb")),
                ("shirt_form_hoodie", g(CLOTHES_DIR, "shirt_form_hoodie.glb")),
                ("pants_form_shorts", g(CLOTHES_DIR, "pants_form_shorts.glb")),
                ("shoes_form_sneakers", g(SHOES_DIR, "shoes_form_sneakers.glb")),
            ],
            "idle", 1, (0.95, 1.84, 0.60), (0.0, 0.02, 0.50), 62.0,
        ),
        # P6: Boy face close-up (hair_form_short + glasses_form_round + school shirt/tie)
        (
            "P6 Boy Face Close-Up", base_c,
            [
                ("hair_form_short", g(HAIR_DIR, "hair_form_short.glb")),
                ("glasses_form_round", g(GLASSES_DIR, "glasses_form_round.glb")),
                ("shirt_form_school", g(CLOTHES_DIR, "shirt_form_school.glb")),
            ],
            "idle", 1, (0.20, -0.54, hc_c[2] + 0.015), (0.0, -0.02, hc_c[2] - 0.012), 74.0,
        ),
        # P7: Girl face close-up (hair_form_bob + glasses_form_round + school shirt/tie)
        (
            "P7 Girl Face Close-Up", base_s,
            [
                ("hair_form_bob", g(HAIR_DIR, "hair_form_bob.glb")),
                ("glasses_form_round", g(GLASSES_DIR, "glasses_form_round.glb")),
                ("shirt_form_school", g(CLOTHES_DIR, "shirt_form_school.glb")),
            ],
            "idle", 1, (0.20, -0.54, hc_s[2] + 0.015), (0.0, -0.02, hc_s[2] - 0.012), 74.0,
        ),
        # P8: Boy Wave (wave f9, hoodie + trousers + sneakers -> ZERO armpit/sleeve clipping!)
        (
            "P8 Boy Wave Hoodie", base_c,
            [
                ("hair_form_short", g(HAIR_DIR, "hair_form_short.glb")),
                ("shirt_form_hoodie", g(CLOTHES_DIR, "shirt_form_hoodie.glb")),
                ("pants_form_trousers", g(CLOTHES_DIR, "pants_form_trousers.glb")),
                ("shoes_form_sneakers", g(SHOES_DIR, "shoes_form_sneakers.glb")),
            ],
            "wave", 9, (-0.68, -1.96, 0.56), (0.0, 0.0, 0.50), 62.0,
        ),
    ]

    tmp_tile = os.path.join(BLENDER_DIR, "_studio_wardrobe_tile.png")
    tiles = []
    tw, th = 480, 480

    for label, base_glb, items, clip, frame, cam_loc, cam_tgt, lens in panels:
        _assemble_runtime_avatar(base_glb, items, clip, frame)
        cam = setup_studio_scene(bg_hex="#252C3A", samples=30)
        point_studio_cam(cam, cam_loc, cam_tgt, lens=lens)
        render_studio(tmp_tile, width=tw, height=th)
        img = bpy.data.images.load(tmp_tile, check_existing=False)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape((th, tw, 4))
        bpy.data.images.remove(img)
        tiles.append(arr)
        print(f"[QA PANEL] Rendered {label}")

    cols, rows = 4, 2
    canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
    for idx, tile in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        y0 = (rows - 1 - r) * th
        x0 = c * tw
        canvas[y0:y0 + th, x0:x0 + tw, :] = tile

    img_out = bpy.data.images.new("_wardrobe_sheet", width=cols * tw, height=rows * th, alpha=True)
    img_out.pixels.foreach_set(canvas.ravel())
    img_out.filepath_raw = out_path
    img_out.file_format = 'PNG'
    img_out.save()
    bpy.data.images.remove(img_out)
    print(f"[SHEET] Saved {out_path} ({cols * tw}x{rows * th})")


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------
def main():
    with open(LANDMARKS_JSON_PATH, "r", encoding="utf-8") as f:
        landmarks = json.load(f)

    # Load canonical reference 22-bone order & IBMs from base_human.glb
    ref_path = os.path.join(BASES_DIR, "base_human.glb")
    with open(ref_path, "rb") as f:
        rdata = f.read()
    rjlen = struct.unpack_from("<I", rdata, 12)[0]
    ref_gltf = json.loads(rdata[20:20 + rjlen].decode("utf-8"))
    rbin_off = 20 + rjlen
    rblen = struct.unpack_from("<I", rdata, rbin_off)[0]
    ref_blob = rdata[rbin_off + 8:rbin_off + 8 + rblen]
    ref_bones = [ref_gltf["nodes"][j]["name"] for j in ref_gltf["skins"][0]["joints"]]
    ref_ibms = _read_ibm_array(ref_gltf, ref_blob)
    assert ref_bones == EXPECTED_BONES

    reset_scene()
    mats = build_wardrobe_materials()
    ctx = MasterContext(landmarks)

    # Sequential build order:
    #   1) Trousers & Skirt first -> populate ctx.trousers_bvh & ctx.skirt_bvh for untucked tops!
    #   2) Hoodie before Long Hair -> populates ctx.hood_bvh for long hair back-wave clearance!
    build_specs = [
        ("pants_form_trousers", build_pants_trousers, CLOTHES_DIR, ["M_PantsNavy", "M_PantsWaist", "M_HumanSkin"], False, False),
        ("pants_form_skirt",    build_pants_skirt,    CLOTHES_DIR, ["M_PantsNavy", "M_PantsWaist", "M_HumanSkin"], False, False),
        ("pants_form_shorts",   build_pants_shorts,   CLOTHES_DIR, ["M_PantsNavy", "M_PantsWaist", "M_HumanSkin"], False, False),
        ("shirt_form_school",   build_shirt_school,   CLOTHES_DIR, ["M_ShirtWhite", "M_HumanSkin", "M_TieAccent"], False, False),
        ("shirt_form_tee",      build_shirt_tee,      CLOTHES_DIR, ["M_ShirtWhite", "M_HumanSkin"], False, False),
        ("shirt_form_hoodie",   build_shirt_hoodie,   CLOTHES_DIR, ["M_ShirtWhite", "M_HumanSkin"], False, False),
        ("shoes_form_loafers",  build_shoes_loafers,  SHOES_DIR,   ["M_SockWhite", "M_HumanSkin"], True, False),
        ("shoes_form_sneakers", build_shoes_sneakers, SHOES_DIR,   ["M_SockWhite", "M_HumanSkin"], True, False),
        ("hair_form_short",     build_hair_short,     HAIR_DIR,    ["M_HumanHair"], False, False),
        ("hair_form_bob",       build_hair_bob,       HAIR_DIR,    ["M_HumanHair"], False, False),
        ("hair_form_long",      build_hair_long,      HAIR_DIR,    ["M_HumanHair"], False, False),
        ("hair_form_ponytail",  build_hair_ponytail,  HAIR_DIR,    ["M_HumanHair", "M_HairBand"], False, False),
        ("glasses_form_round",  build_glasses_round,  GLASSES_DIR, ["M_GlassMetal", "M_GlassLens"], False, True),
    ]

    exported = []
    for name, fn, out_dir, req_mats, check_ground, check_lens in build_specs:
        col = get_col(f"Export_{name}")
        arm = create_shared_rig("SharedRig", col)
        fn(ctx, mats, col, arm)
        out_path = os.path.join(out_dir, f"{name}.glb")
        export_studio_glb(col, out_path, with_animations=False)
        exported.append((out_path, req_mats, check_ground, check_lens))
        for o in list(col.objects):
            d = o.data
            ot = o.type
            bpy.data.objects.remove(o, do_unlink=True)
            if ot == 'MESH' and d.users == 0:
                bpy.data.meshes.remove(d, do_unlink=True)
            elif ot == 'ARMATURE' and d.users == 0:
                bpy.data.armatures.remove(d, do_unlink=True)
        bpy.data.collections.remove(col)

    print("\n=== BINARY GLB AUDIT (ALL 13 VRoid/Zepeto FORM-1 ITEMS) ===")
    all_ok = True
    for out_path, req_mats, check_ground, check_lens in exported:
        ok, _ = audit_wardrobe_glb(
            out_path, ref_bones, ref_ibms, req_mats,
            check_ground=check_ground, check_translucent_lens=check_lens,
        )
        all_ok = all_ok and ok

    if not all_ok:
        print("\nERROR: One or more GLBs failed binary QA!")
        sys.exit(1)

    print("\n=== RENDERING 8-PANEL RUNTIME QA CONTACT SHEET ===")
    sheet_path = os.path.join(BLENDER_DIR, "studio_human_wardrobe_check.png")
    render_wardrobe_qa_sheet(sheet_path, landmarks)
    print("\nALL 13 FORM-1 WARDROBE & HAIR GLBS BUILT & VERIFIED!")


if __name__ == "__main__":
    main()
