"""Re-import an exported asset in a clean background Blender and test the delivered geometry, UVs and rig.

Usage:
  blender -b --factory-startup -P check_export.py -- --file Chair.glb --require uv materials --max-tris 10000
  blender -b --factory-startup source.blend -P check_export.py -- --file //Hero.fbx --source-objects Body
      --require skin animation --names Body --dimensions 0.6 0.35 1.8 --tolerance 0.02
  blender -b --factory-startup rig.blend -P check_export.py -- --file //Hero.glb --source-objects Body
      --frames 1-25:3 --position-tol 0.0001 --require skin morphs animation
Background only. Reads the source first when requested, then resets this process. No scene save.
"""
import contextlib
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

REQUIREMENTS = ("uv", "uv01", "materials", "textures", "skin", "morphs", "animation")


def _skinned(ob):
    arm = ob.find_armature()
    if not arm:
        return False
    bones = {b.name for b in arm.data.bones if b.use_deform}
    groups = {g.index for g in ob.vertex_groups if g.name in bones}
    return bool(groups) and any(g.group in groups and g.weight > 0
                                for v in ob.data.vertices for g in v.groups)


def _meshes(objects):
    dg = bpy.context.evaluated_depsgraph_get()
    if objects is None:
        return [(i.object, i.matrix_world.copy()) for i in dg.object_instances if i.object.type == "MESH"]
    evaluated = [ob.evaluated_get(dg) for ob in objects]
    return [(ob, ob.matrix_world.copy()) for ob in evaluated]


def _coordinates(ob, mesh, transform):
    vertices = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", vertices.ravel())
    matrix = np.asarray(transform)
    scale = bpy.context.scene.unit_settings.scale_length
    for start in range(0, len(vertices), 65536):
        world = vertices[start:start + 65536] @ matrix[:3, :3].T + matrix[:3, 3]
        if not np.isfinite(world).all():
            raise ValueError(f"{ob.name}: non-finite world coordinates")
        yield world * scale


def _positions(objects=None):
    blocks = [block for ob, transform in _meshes(objects) if ob.data.polygons
              for block in _coordinates(ob, ob.data, transform)]
    return np.concatenate(blocks) if blocks else np.empty((0, 3))


def _index(points):
    tree = KDTree(len(points))
    for index, co in enumerate(points):
        tree.insert(co, index)
    tree.balance()
    return tree


def _max_nearest(a, b):
    # Exporters can reorder vertices and split them along UV seams. Test both directions.
    tree = _index(b)
    return max(tree.find(co)[2] for co in a)


def _track_indices(expected, actual, tolerance):
    """Find a source for every imported vertex, allowing many UV splits at the same point."""
    tree = _index(expected)
    indices = np.empty(len(actual), dtype=np.intp)
    for i, point in enumerate(actual):
        hits = tree.find_n(point, 2)
        if hits[0][2] > tolerance or (len(hits) > 1 and hits[1][2] <= tolerance):
            return None
        indices[i] = hits[0][1]
    return indices if len(np.unique(indices)) == len(expected) else None


def _compare_positions(stream, frames, tolerance, track):
    stream.seek(0)
    failed, worst, max_error = [], None, 0.0
    indices = counts = None
    for count, frame in enumerate(frames, 1):
        bpy.context.scene.frame_set(frame)
        expected = np.load(stream, allow_pickle=False)
        actual = _positions()
        if not len(expected) or not len(actual):
            failed.append({"frame": frame, "error": "no mesh vertices to compare"})
            if track and count == 1:
                break
            continue
        # Blender's KDTree uses floats. Recenter both point sets before indexing.
        center = expected.mean(axis=0)
        expected -= center
        actual -= center
        if track:
            if count == 1:
                indices = _track_indices(expected, actual, tolerance)
                if indices is None:
                    failed.append({"frame": frame, "error": "no unique rest correspondence within tolerance"})
                    break
                counts = len(expected), len(actual)
            if indices is None or counts != (len(expected), len(actual)):
                failed.append({"frame": frame, "error": "vertex count changed during tracking"})
                continue
            distance = float(np.linalg.norm(expected[indices] - actual, axis=1).max())
        else:
            distance = max(_max_nearest(expected, actual), _max_nearest(actual, expected))
        if worst is None or distance > max_error:
            worst, max_error = frame, distance
        if distance > tolerance:
            failed.append({"frame": frame, "error_m": distance})
    return {"method": "tracked" if track else "bidirectional_nearest",
            "samples": count, "tolerance_m": tolerance, "worst_frame": worst,
            "max_error_m": max_error if worst is not None else None,
            "failed_count": len(failed), "failures": failed[:20]}


def _uv_issues(mesh):
    """Audit the active UV set, allowing for float noise on a tile boundary."""
    layer = mesh.uv_layers.active
    if not layer:
        return ["missing active UV map"]
    uv = np.empty((len(mesh.loops), 2), dtype=np.float32)
    layer.uv.foreach_get("vector", uv.ravel())
    if not np.isfinite(uv).all():
        return ["non-finite UVs"]
    issues = []
    outside = np.count_nonzero(((uv < -1e-6) | (uv > 1 + 1e-6)).any(axis=1))
    if outside:
        issues.append(f"{outside} corners outside 0-1")
    loops = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    mesh.loop_triangles.foreach_get("loops", loops.ravel())
    collapsed = 0
    for start in range(0, len(loops), 65536):
        triangles = uv[loops[start:start + 65536]].astype(float)
        a = triangles[:, 1] - triangles[:, 0]
        b = triangles[:, 2] - triangles[:, 0]
        collapsed += np.count_nonzero(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) <= 1e-12)
    if collapsed:
        issues.append(f"{collapsed} collapsed UV triangles")
    return issues


def _geometry(objects=None, check_uv=False):
    """Measure evaluated geometry in world meters. Avoid inflated AABBs from rotated local boxes."""
    meshes = _meshes(objects)
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    tris = skinned = morphs = 0
    missing_uv, missing_material, empty = [], [], []
    materials, morph_names, uv_issues = set(), [], {}
    for ob, transform in meshes:
        mesh = ob.to_mesh()
        try:
            if not mesh.polygons:
                empty.append(ob.name)
                continue
            mesh.calc_loop_triangles()
            tris += len(mesh.loop_triangles)
            for world in _coordinates(ob, mesh, transform):
                low = np.minimum(low, world.min(axis=0))
                high = np.maximum(high, world.max(axis=0))
            if not mesh.uv_layers:
                missing_uv.append(ob.name)
            if check_uv and len(uv_issues) < 20:
                issues = _uv_issues(mesh)
                if issues:
                    uv_issues[ob.name] = issues
            slots = ob.material_slots
            indices = np.empty(len(mesh.polygons), dtype=np.int32)
            mesh.polygons.foreach_get("material_index", indices)
            for index in np.unique(indices):
                mat = slots[int(index)].material if index < len(slots) else None
                if mat:
                    materials.add(mat.name)
                elif ob.name not in missing_material:
                    missing_material.append(ob.name)
            original = ob.original
            skinned += _skinned(original)
            keys = original.data.shape_keys
            if keys:
                morphs += max(0, len(keys.key_blocks) - 1)
                morph_names.extend(key.name for key in list(keys.key_blocks)[1:])
        finally:
            ob.to_mesh_clear()
    return {"meshes": len(meshes), "tris": tris, "materials": len(materials), "skinned": skinned,
            "morphs": morphs, "morph_names": sorted(morph_names)[:60],
            "dimensions_m": (high - low).round(7).tolist() if tris else None,
            "center_m": ((high + low) / 2).tolist() if tris else None,
            "uv_issues": uv_issues if check_uv else None,
            "empty_meshes": empty[:20], "missing_uv": missing_uv[:20],
            "missing_material": missing_material[:20]}


def _resources():
    images = [im for im in bpy.data.images if im.source == "FILE"]
    missing = [im.name for im in images if not im.packed_file and
               not os.path.isfile(bpy.path.abspath(im.filepath, library=im.library))]
    actions = [a for a in bpy.data.actions if any(cb.fcurves for layer in a.layers for strip in layer.strips
                                                 for cb in strip.channelbags)]
    clips = sorted(actions, key=lambda a: a.name)[:30]
    render = bpy.context.scene.render
    return {"images": len(images), "missing_images": missing[:20],
            "armatures": len(bpy.data.armatures), "bones": sum(len(a.bones) for a in bpy.data.armatures),
            "actions": len(actions), "clips": [a.name for a in clips],
            "clip_ranges": {a.name: list(a.frame_range) for a in clips},
            "fps": round(render.fps / render.fps_base, 6)}


def run(file=None, source_objects=None, dimensions=None, tolerance=0.01, max_tris=None, require=None,
        names=None, frame=None, frames=None, position_tol=0.0001, track_vertices=False,
        max_materials=None, center=None, center_tol=None):
    if not bpy.app.background:
        raise RuntimeError("check_export replaces the scene. Run in a separate background Blender")
    if not file:
        raise ValueError("--file must point to the exported file")
    path = os.path.abspath(bpy.path.abspath(file))
    if os.path.splitext(path)[1].lower() not in bx.IMPORT_EXTENSIONS:
        raise ValueError(f"expected a mesh interchange file: {sorted(bx.IMPORT_EXTENSIONS)}")
    if not os.path.isfile(path) or not os.path.getsize(path):
        raise ValueError(f"missing or empty file: {path}")
    if not 0 <= tolerance < 1:
        raise ValueError("--tolerance is a fraction in [0,1)")
    if frames is not None and (frame is not None or not source_objects):
        raise ValueError("--frames needs --source-objects and cannot be combined with --frame")
    if track_vertices and frames is None:
        raise ValueError("--track-vertices needs --frames starting at a matching rest pose")
    if not math.isfinite(position_tol) or position_tol < 0:
        raise ValueError("--position-tol must be finite and non-negative")
    if dimensions is not None and (len(dimensions) != 3 or any(not math.isfinite(x) or x < 0 for x in dimensions)):
        raise ValueError("--dimensions must be three non-negative meter values")
    if max_materials is not None and max_materials < 0:
        raise ValueError("--max-materials must be non-negative")
    if center is not None and (len(center) != 3 or not all(math.isfinite(x) for x in center)):
        raise ValueError("--center needs three finite coordinates in meters")
    if center_tol is not None:
        if not math.isfinite(center_tol) or center_tol < 0:
            raise ValueError("--center-tol must be finite and non-negative")
        if center is None and not source_objects:
            raise ValueError("--center-tol needs --center or --source-objects")
    elif center is not None:
        center_tol = 0.0001
    requested = set(require or [])
    if requested.difference(REQUIREMENTS):
        raise ValueError(f"unsupported requirement, choose from {REQUIREMENTS}")
    source = rate = positions = None
    sample = bx.frame_numbers(frames, bpy.context.scene) if frames is not None else []
    if source_objects:
        if not bpy.data.filepath:
            raise ValueError("--source-objects needs an input .blend via --blend")
        scene = bpy.context.scene
        rate = scene.render.fps, scene.render.fps_base
        if frame is None:
            frame = sample[0] if sample else scene.frame_current
        scene.frame_set(frame)
        targets = bx.objects(source_objects)
        if any(o.type != "MESH" or o.name not in bpy.context.view_layer.objects for o in targets):
            raise ValueError("--source-objects needs exact mesh names in the active view layer")
        with bx.evaluable(targets):
            source = _geometry(targets)
        if not source["tris"]:
            raise ValueError("source has no triangles")
        if dimensions is None:
            dimensions = source["dimensions_m"]
        if center_tol is not None and center is None:
            center = source["center_m"]
    # Keep one sample in memory at a time. Never carry Blender references across the reset.
    with tempfile.TemporaryFile() if sample else contextlib.nullcontext() as stream:
        with bx.evaluable(targets if sample else []):
            for number in sample:
                bpy.context.scene.frame_set(number)
                np.save(stream, _positions(targets), allow_pickle=False)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        if rate:
            scene.render.fps, scene.render.fps_base = rate
        bx.import_asset(path)
        if frame is not None:
            scene.frame_set(frame)
        bpy.context.view_layer.update()
        facts = {**_geometry(check_uv="uv01" in requested), **_resources()}
        measured = scene.frame_current
        if sample:
            positions = _compare_positions(stream, sample, position_tol, track_vertices)
    errors = []
    if positions and positions["failed_count"]:
        errors.append(f"vertex position check failed on {positions['failed_count']} samples")
    if not facts["tris"]:
        errors.append("no mesh triangles imported")
    if facts["empty_meshes"]:
        errors.append(f"meshes without faces: {facts['empty_meshes']}")
    if facts["missing_images"]:
        errors.append(f"missing external images: {facts['missing_images']}")
    if max_tris is not None and facts["tris"] > max_tris:
        errors.append(f"{facts['tris']} triangles exceed {max_tris}")
    if max_materials is not None and facts["materials"] > max_materials:
        errors.append(f"{facts['materials']} used materials exceed {max_materials}")
    if center is not None and facts["center_m"] is not None:
        distance = math.dist(center, facts["center_m"])
        if distance > center_tol:
            errors.append(f"bounds center displaced by {distance:g} m, limit {center_tol:g} m")
    if dimensions is not None and facts["dimensions_m"] is not None:
        for axis, target, actual in zip("XYZ", dimensions, facts["dimensions_m"]):
            if not math.isclose(target, actual, rel_tol=tolerance, abs_tol=1e-5):
                errors.append(f"{axis} size {actual:g} m, expected {target:g} m")
    if source:
        for key in ("tris", "skinned", "morphs"):
            if facts[key] != source[key]:
                errors.append(f"{key}: source {source[key]}, imported {facts[key]}")
    absent = sorted(set(names or []) - set(bpy.context.scene.objects.keys()))
    if absent:
        errors.append(f"missing objects: {absent}")
    checks = {"uv": not facts["missing_uv"], "uv01": not facts["uv_issues"],
              "materials": not facts["missing_material"],
              "textures": facts["images"], "skin": facts["skinned"], "morphs": facts["morphs"],
              "animation": facts["actions"]}
    for key in sorted(requested):
        if not checks[key]:
            errors.append(f"requirement failed: {key}")
    return {"ok": True, "pass": not errors, "errors": errors, "file": path, "bytes": os.path.getsize(path),
            "frame": measured, "source": source, "imported": facts, "positions": positions}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--file", required=True, help="delivered file to read in a fresh scene")
    p.add_argument("--source-objects", nargs="+", help="compare these exact meshes from --blend")
    p.add_argument("--dimensions", nargs=3, type=float, help="expected world XYZ size in meters")
    p.add_argument("--tolerance", type=float, default=0.01, help="relative size tolerance (0.01 = 1 percent)")
    p.add_argument("--max-tris", type=int)
    p.add_argument("--max-materials", type=int, help="maximum number of distinct materials used by faces")
    p.add_argument("--center", type=float, nargs=3, help="expected world bounds center XYZ in meters")
    p.add_argument("--center-tol", type=float, help="max center distance from --center or source, in meters")
    p.add_argument("--require", nargs="+", choices=REQUIREMENTS)
    p.add_argument("--names", nargs="+", help="exact required object names after import")
    p.add_argument("--frame", type=int, help="measure static properties on this frame")
    p.add_argument("--frames", help="compare positions at 1,12,24 or 1-48:3 with --source-objects")
    p.add_argument("--position-tol", type=float, default=0.0001, help="maximum vertex distance in meters")
    p.add_argument("--track-vertices", action="store_true", help="keep the first frame's unique vertex mapping")
    bx.cli(run, p)
