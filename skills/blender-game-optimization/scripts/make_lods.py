"""Generate an LOD chain (<name>_LOD1..N) with Decimate, preserving UV seams/normals/silhouette.

Default ratios halve the triangles per level: 1.0, 0.5, 0.25, 0.125. LOD0 is the source (renamed
<base>_LOD0 if --rename). Also cleans the mesh first (merge by distance, delete loose, degenerate).
--mode collapse (default; organic/scans, uses --ratios), planar (hard-surface: dissolves coplanar faces
up to --angles degrees per level, default 5 10 20; keeps seams/sharp/material/UV borders), unsubdiv
(undoes N subdivision levels per LOD; only works on subdivided/grid topology).
LOD1+ are hidden (viewport + render); export_asset reveals them temporarily when you list them.
Usage:
  blender -b f.blend -P make_lods.py -- --objects SM_Crate [--ratios 0.5 0.25 0.125]
      [--mode collapse|planar|unsubdiv] [--angles 5 10 20]
      [--symmetry] [--cleanup] [--rename] [--collection LODs] [--save out.blend]
  MCP: import make_lods; print(make_lods.run(objects=["SM_Crate"], ratios=[0.5, 0.2]))
"""
import os
import re
import sys
from math import radians

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def cleanup(ob, dist=1e-4):
    """Merge by distance, dissolve degenerate, delete loose. Returns removed vert count."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=dist)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    return n0 - len(ob.data.vertices)


MODES = ("collapse", "planar", "unsubdiv")


def _configure(d, mode, level, ratio, angle, symmetry):
    """Set the Decimate modifier `d` for LOD `level` (1-based)."""
    if mode == "planar":
        d.decimate_type = "DISSOLVE"
        d.angle_limit = angle
        d.delimit = {"SEAM", "SHARP", "MATERIAL", "UV"}
        d.use_dissolve_boundaries = False
    elif mode == "unsubdiv":
        d.decimate_type = "UNSUBDIV"
        d.iterations = level
    else:
        d.decimate_type = "COLLAPSE"
        d.ratio = ratio
        d.use_symmetry = symmetry
        d.use_collapse_triangulate = True


def run(objects=None, ratios=None, symmetry=False, do_cleanup=False, rename=False,
        collection=None, mode="collapse", angles=None, **_):
    bx.object_mode()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    ratios = ratios or [0.5, 0.25, 0.125]
    if mode == "collapse" and any(not 0 < ratio <= 1 for ratio in ratios):
        raise ValueError("each collapse ratio must be in (0, 1]")
    if mode == "planar" and angles and any(not 0 <= a <= 180 for a in angles):
        raise ValueError("planar angles are degrees in [0, 180]")
    if mode == "planar":  # one LOD per angle (default: one per ratio, 5/10/20/40/60 degrees)
        angles = [radians(a) for a in (angles or [min(5 * 2 ** k, 60) for k in range(len(ratios))])]
        ratios = [None] * len(angles)
    out = {}
    skipped = []
    sources = bx.objects(objects)
    if not sources:
        raise ValueError("no source meshes to simplify")
    plans = {}
    for src in sources:
        if src.type != "MESH" or re.search(r"_LOD[1-9]\d*$", src.name, re.I):
            raise ValueError(f"{src.name}: use the original mesh or LOD0 as source")
        base = re.sub(r"_LOD0$", "", src.name)
        if base in plans:
            raise ValueError(f"multiple sources for {base}")
        if do_cleanup and src.data.shape_keys:
            raise ValueError(f"{src.name}: topology cleanup would invalidate shape keys")
        for i in range(0 if rename else 1, len(ratios) + 1):
            old = bpy.data.objects.get(f"{base}_LOD{i}")
            if old and old != src and (i == 0 or not bx.owns(old, "make_lods")
                                       or old.children or len(old.users_scene) != 1
                                       or old.name not in bpy.context.scene.objects):
                raise ValueError(f"{old.name} already exists outside this LOD chain. Rename it before rebuilding")
        plans[base] = src
    with bx.evaluable(sources):
        for base, src in plans.items():
            rec = {}
            if do_cleanup:
                if src.data.users > 1:
                    src.data = src.data.copy()
                rec["cleanup_removed_verts"] = cleanup(src)
            if rename and not src.name.endswith("_LOD0"):
                src.name = f"{base}_LOD0"
            col = None
            if collection:
                col = bpy.data.collections.get(collection) or bpy.data.collections.new(collection)
                if col.name not in bpy.context.scene.collection.children:
                    bpy.context.scene.collection.children.link(col)
            tris0 = bx.mesh_tris(src)
            rec["LOD0"] = tris0
            for i, ratio in enumerate(ratios, start=1):
                name = f"{base}_LOD{i}"
                old = bpy.data.objects.get(name)
                if old:
                    mesh = old.data
                    bpy.data.objects.remove(old, do_unlink=True)
                    if mesh and not mesh.users:
                        bpy.data.meshes.remove(mesh)
                lod = src.copy()
                lod.name = name
                bx.tag(lod, "make_lods")
                for c in [col] if col else src.users_collection:
                    c.objects.link(lod)
                # apply existing modifiers into the copy, then decimate
                dg = bpy.context.evaluated_depsgraph_get()
                me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
                lod.data = me
                me.name = name
                lod.modifiers.clear()
                d = lod.modifiers.new("Decimate", "DECIMATE")
                _configure(d, mode, i, ratio, angles[i - 1] if mode == "planar" else None, symmetry)
                with bpy.context.temp_override(object=lod, active_object=lod, selected_objects=[lod],
                                               selected_editable_objects=[lod]):
                    if bpy.ops.object.modifier_apply(modifier=d.name) != {"FINISHED"}:
                        raise RuntimeError(f"Decimate did not apply to {name}")
                lod.hide_set(True)
                lod.hide_render = True
                rec[f"LOD{i}"] = bx.mesh_tris(lod, evaluated=False)
                if rec[f"LOD{i}"] >= rec[f"LOD{i - 1}"]:
                    skipped.append(f"{name}: no reduction in {mode} mode, identical LOD kept (try another --mode or a larger angle)")
            out[src.name] = rec
            stale = [o.name for o in bpy.context.scene.objects if bx.owns(o, "make_lods")
                     and re.fullmatch(re.escape(base) + r"_LOD(\d+)", o.name) and int(o.name.rsplit("_LOD", 1)[1]) > len(ratios)]
            if stale:
                skipped.append(f"{sorted(stale)} remain from an earlier, longer chain. Delete them if they are not needed")
    return {"ok": True, "mode": mode, "lods": out, "warnings": skipped,
            "screen_size_hint": {"LOD1": 0.5, "LOD2": 0.25, "LOD3": 0.125},
            "note": "check each LOD silhouette (look/review_shots) and UV seams; LOD3+ may need a billboard/imposter"}


if __name__ == "__main__":
    p = bx.add_common(bx.parser(__doc__))
    p.add_argument("--ratios", nargs="*", type=float, default=None)
    p.add_argument("--mode", default="collapse", choices=list(MODES))
    p.add_argument("--angles", nargs="*", type=float, default=None, help="planar mode: degrees per LOD")
    p.add_argument("--symmetry", action="store_true")
    p.add_argument("--cleanup", dest="do_cleanup", action="store_true")
    p.add_argument("--rename", action="store_true")
    p.add_argument("--collection", default=None)
    bx.cli(run, p)
