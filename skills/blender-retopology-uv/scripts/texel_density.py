"""Measure (and optionally set) texel density in px/m for objects' active UV map.

Reports per-object area-weighted mean, min/max over islands, and spread (max/min).
--set scales every island to the target density (about its UV centre) then repacks
without rescaling; reports overflow if it no longer fits in 0-1.
Usage:
  blender -b f.blend -P texel_density.py -- [--objects A B] [--res 2048] [--set 512] [--margin-px 8] [--save out.blend]
  MCP: import texel_density; print(texel_density.run(objects=["SM_Crate"], res=2048))
"""
import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def _islands(bm, uv):
    """UV islands as lists of faces (connected through shared UV coords)."""
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            cur = stack.pop()
            isl.append(cur)
            for loop in cur.loops:
                rad = loop.link_loop_radial_next
                nf = rad.face
                if nf.index in seen or rad == loop:
                    continue
                # same UV on both sides of the edge -> connected
                a1, a2 = loop[uv].uv, loop.link_loop_next[uv].uv
                b1, b2 = rad.link_loop_next[uv].uv, rad[uv].uv
                if (a1 - b1).length < 1e-5 and (a2 - b2).length < 1e-5:
                    seen.add(nf.index)
                    stack.append(nf)
        out.append(isl)
    return out


def _uv_area(f, uv):
    pts = [loop[uv].uv for loop in f.loops]
    return abs(sum(pts[i].x * pts[i - 1].y - pts[i - 1].x * pts[i].y for i in range(len(pts)))) / 2


def _measure(ob, res):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    uv = bm.loops.layers.uv.active
    if uv is None:
        bm.free()
        return None, None, None
    bm.faces.ensure_lookup_table()
    isl_d = []
    tot_w = tot_uv = 0.0
    for isl in _islands(bm, uv):
        wa = sum(f.calc_area() for f in isl)
        ua = sum(_uv_area(f, uv) for f in isl)
        tot_w, tot_uv = tot_w + wa, tot_uv + ua
        if wa > 1e-10:
            isl_d.append((math.sqrt(ua / wa) * res, [f.index for f in isl]))
    mean = math.sqrt(tot_uv / tot_w) * res if tot_w > 1e-10 else 0.0
    scale = bpy.context.scene.unit_settings.scale_length
    return bm, mean / scale, [(density / scale, faces) for density, faces in isl_d]


def run(objects=None, res=2048, set=None, margin_px=8, **_):  # noqa: A002 (CLI name)
    bx.object_mode()
    if res < 1 or margin_px < 0 or set is not None and not 0 < set < math.inf:
        raise ValueError("use a positive resolution and density with non-negative padding")
    bpy.context.view_layer.update()
    obs = bx.objects(objects)
    if not obs or any(o.type != "MESH" for o in obs):
        raise ValueError("pass one or more mesh names")
    if set and any(not o.data.uv_layers or not o.data.polygons for o in obs):
        raise ValueError("unwrap every target before setting density")
    out = {}
    for ob in obs:
        bm, mean, isl = _measure(ob, res)
        if bm is None:
            out[ob.name] = {"error": "no UV map"}
            continue
        bm.free()
        dens = [d for d, _ in isl] or [0]
        rec = {"px_per_m": round(mean, 1), "island_min": round(min(dens), 1),
               "island_max": round(max(dens), 1), "islands": len(isl),
               "spread": round(max(dens) / max(min(dens), 1e-6), 2)}
        if set:
            if ob.data.users > 1:
                ob.data = ob.data.copy()
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            uv = bm.loops.layers.uv.active
            bm.faces.ensure_lookup_table()
            for d, faces in isl:
                k = set / max(d, 1e-6)
                loops = [loop for i in faces for loop in bm.faces[i].loops]
                c = sum((loop[uv].uv for loop in loops), loops[0][uv].uv * 0) / len(loops)
                for loop in loops:
                    loop[uv].uv = c + (loop[uv].uv - c) * k
            bm.to_mesh(ob.data)
            bm.free()
        out[ob.name] = rec
    if set:
        # All named objects share the requested tile. Per-object packing would stack their islands.
        with bx.keep_selection():
            bx.select_only(obs)
            bpy.ops.object.mode_set(mode="EDIT")
            try:
                bpy.ops.mesh.select_all(action="SELECT")
                bpy.ops.uv.select_all(action="SELECT")
                result = bpy.ops.uv.pack_islands(scale=False, rotate=True, shape_method="AABB",
                                                margin_method="FRACTION", margin=margin_px / res)
                if result != {"FINISHED"}:
                    raise RuntimeError(f"packing failed: {sorted(result)}")
            finally:
                bpy.ops.object.mode_set(mode="OBJECT")
        for ob in obs:
            rec = out[ob.name]
            bm, mean2, _ = _measure(ob, res)
            uvl = ob.data.uv_layers.active.data
            co = [d.uv for d in uvl]
            over = any(u.x > 1.0001 or u.y > 1.0001 or u.x < -1e-4 or u.y < -1e-4 for u in co)
            bm.free()
            rec["after"] = {"px_per_m": round(mean2, 1), "fits_0_1": not over}
            if over:
                rec["after"]["hint"] = "lower density, raise --res, or split into more texture sets/UDIMs"
    passed = all("error" not in row and row.get("after", {}).get("fits_0_1", True)
                 and row["island_min"] > 0 for row in out.values())
    return {"ok": True, "pass": passed, "res": res, "objects": out}


if __name__ == "__main__":
    p = bx.add_common(bx.parser(__doc__))
    p.add_argument("--res", type=int, default=2048)
    p.add_argument("--set", type=float, default=None, help="target px/m")
    p.add_argument("--margin-px", type=int, default=8)
    bx.cli(run, p)
