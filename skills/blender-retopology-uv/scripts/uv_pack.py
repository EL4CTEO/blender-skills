"""Unwrap + pack UVs with production defaults; optional seams-from-sharp and lightmap UV2.

Methods: smart (auto seams by angle), seams (use marked seams; --seams-from-sharp marks
hard edges first), min_stretch (SLIM, marked seams), lightmap (only adds the non-overlapping UVMap_Lightmap and
keeps existing UVs). --lightmap adds that layer after unwrapping the active one with another method.
Margins are given in pixels at --res so padding survives mip-mapping.
Usage:
  blender -b f.blend -P uv_pack.py -- [--objects A B] [--method smart|seams|min_stretch|lightmap]
      [--angle 66] [--seams-from-sharp 60] [--res 2048] [--margin-px 8] [--lightmap]
      [--shape AABB|CONVEX|CONCAVE] [--save out.blend]
  MCP: import uv_pack; print(uv_pack.run(objects=["SM_Crate"], method="seams", seams_from_sharp=60))
"""
import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def _seams_from_sharp(ob, angle):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = 0
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle):
            e.seam = True
            n += 1
        elif len(e.link_faces) == 1:
            e.seam = True
    bm.to_mesh(ob.data)
    bm.free()
    return n


def _collapsed_ratio(ob):
    """Fraction of faces whose UV area is ~0 (failed unwrap)."""
    uv = ob.data.uv_layers.active.data
    bad = 0
    for p in ob.data.polygons:
        pts = [uv[i].uv for i in p.loop_indices]
        a = sum(pts[i].x * pts[i - 1].y - pts[i - 1].x * pts[i].y for i in range(len(pts)))
        bad += abs(a) < 1e-10
    return bad / max(len(ob.data.polygons), 1)


def _smart(angle, margin):
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)


def _unwrap(obs, method, angle, margin, shape, rep):
    """Unwrap and pack the active UV layer. Expects `obs` selected in Object Mode."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if method == "smart":
        _smart(angle, margin)
    else:
        bpy.ops.uv.unwrap(method="MINIMUM_STRETCH" if method == "min_stretch" else "ANGLE_BASED",
                          fill_holes=True, correct_aspect=True, margin_method="FRACTION", margin=margin)
        bpy.ops.object.mode_set(mode="OBJECT")
        bad = [ob for ob in obs if _collapsed_ratio(ob) > 0.2]  # closed island without seams
        if bad:
            bx.select_only(bad)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            _smart(angle, margin)
            bpy.ops.object.mode_set(mode="OBJECT")
            for ob in bad:
                rep.setdefault(ob.name, {})["fallback"] = "smart (unwrap collapsed: add seams for control)"
            bx.select_only(obs)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", scale=True, shape_method=shape,
                            margin_method="FRACTION", margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def _lightmap(obs, margin_px):
    """Pack every face into UVMap_Lightmap and hand the previously active layer back."""
    active = {}
    for ob in obs:
        uvs = ob.data.uv_layers
        active[ob] = uvs.active_index
        uvs.active = uvs.get("UVMap_Lightmap") or uvs.new(name="UVMap_Lightmap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.lightmap_pack(PREF_CONTEXT="ALL_FACES", PREF_PACK_IN_ONE=False,
                             PREF_MARGIN_DIV=max(0.05, margin_px / 4))
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob, index in active.items():
        ob.data.uv_layers.active_index = index


def run(objects=None, method="smart", angle=66.0, seams_from_sharp=None, res=2048, margin_px=8,
        lightmap=False, shape="AABB", **_):
    bx.object_mode()
    obs = bx.objects(objects)
    if res < 1 or margin_px < 0:
        raise ValueError("expected positive --res and non-negative --margin-px")
    if not obs or any(o.type != "MESH" or not o.data.polygons for o in obs):
        raise ValueError("pass one or more meshes with faces")
    if method == "lightmap":
        bare = [o.name for o in obs if not o.data.uv_layers]
        if bare:
            raise ValueError(f"{bare} have no surface UVs for the first layer. Use another method with --lightmap")
    margin = margin_px / res
    rep = {}
    for ob in obs:
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        if seams_from_sharp is not None:
            rep.setdefault(ob.name, {})["seams_marked"] = _seams_from_sharp(ob, seams_from_sharp)
        if not ob.data.uv_layers:
            ob.data.uv_layers.new(name="UVMap")
    warnings = []
    if method in ("seams", "min_stretch"):
        unseamed = [ob.name for ob in obs if not any(e.use_seam for e in ob.data.edges)]
        if unseamed:
            warnings.append(f"no seams marked on {unseamed[:10]}: {method} unwraps each mesh piece as one "
                            "island (stretched or collapsed); mark seams, pass --seams-from-sharp, or use smart")
    with bx.editable_faces(obs):
        if method != "lightmap":
            _unwrap(obs, method, angle, margin, shape, rep)
        if lightmap or method == "lightmap":
            _lightmap(obs, margin_px)
    for ob in obs:
        rep.setdefault(ob.name, {})["uv_maps"] = [u.name for u in ob.data.uv_layers]
    return {"ok": True, "method": method, "margin_fraction": round(margin, 5), "objects": rep,
            "warnings": warnings}


if __name__ == "__main__":
    p = bx.add_common(bx.parser(__doc__))
    p.add_argument("--method", default="smart", choices=["smart", "seams", "min_stretch", "lightmap"])
    p.add_argument("--angle", type=float, default=66.0)
    p.add_argument("--seams-from-sharp", type=float, default=None)
    p.add_argument("--res", type=int, default=2048)
    p.add_argument("--margin-px", type=int, default=8)
    p.add_argument("--lightmap", action="store_true",
                   help="also add UVMap_Lightmap; this repacks the active UVs (keep them with --method lightmap)")
    p.add_argument("--shape", default="AABB", choices=["AABB", "CONVEX", "CONCAVE"],
                   help="AABB fast; CONCAVE tightest but 2-25s headless even on small meshes")
    bx.cli(run, p)
