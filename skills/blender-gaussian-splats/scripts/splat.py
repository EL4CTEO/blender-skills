"""Inspect a Gaussian PLY/SPZ header, import native splats, or preview a filtered point-cloud copy.

Usage:
  blender -b -P splat.py -- --file scan.ply --header-only
  blender -b -P splat.py -- --file scan.spz --max-points 3000000 --save scan.blend
  blender -b scan.blend -P splat.py -- --object scan --min-opacity 0.02 --copy Trimmed --save trim.blend
  MCP: splat.run(object="scan", bounds=[-2,-2,0,2,2,3])
"""
import gzip
import os
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

REQUIRED = {"position": "FLOAT_VECTOR", "scale": "FLOAT_VECTOR",
            "rotation": "QUATERNION", "radiance:base": "FLOAT4"}
FIELDS = {"FLOAT_VECTOR": ("vector", 3, np.float32), "FLOAT4": ("vector", 4, np.float32),
          "QUATERNION": ("value", 4, np.float32), "FLOAT_COLOR": ("color", 4, np.float32),
          "FLOAT2": ("vector", 2, np.float32), "FLOAT": ("value", 1, np.float32),
          "INT": ("value", 1, np.int32), "BOOLEAN": ("value", 1, np.bool_)}


def _header(path):
    if path.lower().endswith(".spz"):
        with open(path, "rb") as f:
            compressed = f.read(2) == b"\x1f\x8b"
        with (gzip.open if compressed else open)(path, "rb") as f:
            data = f.read(16)
        if len(data) != 16 or data[:4] != b"NGSP":
            raise ValueError("missing SPZ header")
        version, count, degree = struct.unpack_from("<IIB", data, 4)
        return {"format": "SPZ", "version": version, "points": count, "sh_degree": degree}
    if not path.lower().endswith(".ply"):
        raise ValueError("expected a Gaussian .ply or .spz")
    names, count, vertex = set(), 0, False
    with open(path, "rb") as f:
        if f.readline(16).strip() != b"ply":
            raise ValueError("missing PLY header")
        while f.tell() < 1024 * 1024:
            line = f.readline(8192)
            if not line:
                break
            parts = line.decode("ascii", "replace").split()
            if parts == ["end_header"]:
                required = {"x", "y", "z", "opacity"}
                for prefix, size in (("scale", 3), ("rot", 4), ("f_dc", 3)):
                    required.update(f"{prefix}_{i}" for i in range(size))
                return {"format": "PLY", "points": count, "missing_fields": sorted(required - names),
                        "sh_scalars": sum(n.startswith("f_rest_") for n in names)}
            if len(parts) == 3 and parts[0] == "element":
                vertex = parts[1] == "vertex"
                if vertex:
                    count = int(parts[2])
            if vertex and len(parts) == 3 and parts[0] == "property":
                names.add(parts[2])
    raise ValueError("incomplete or oversized PLY header")


def _import(path):
    if bpy.context.mode != "OBJECT":
        raise ValueError("import splats in Object Mode")
    layer = bpy.context.view_layer
    active, selected = layer.objects.active, list(bpy.context.selected_objects)
    known = {ob.session_uid for ob in bpy.data.objects}
    op = bpy.ops.wm.ply_import if path.lower().endswith(".ply") else bpy.ops.wm.spz_import
    try:
        status = op(filepath=path)
        layer.update()
        added = [o for o in bpy.data.objects if o.session_uid not in known]
        if status != {"FINISHED"} or len(added) != 1 or added[0].type != "POINTCLOUD":
            raise ValueError("file did not import as one native point cloud. Check the splat encoding")
        return added[0]
    finally:
        bx.select_only(selected, active)
        layer.objects.active = active


def _values(attr):
    prop, width, dtype = FIELDS[attr.data_type]
    a = np.empty((len(attr.data), width), dtype=dtype)
    attr.data.foreach_get(prop, a.ravel())
    return a


def _copy(ob, name, keep):
    pc = ob.data
    unsupported = [a.name for a in pc.attributes if a.data_type not in FIELDS or a.domain != "POINT"]
    if unsupported:
        raise ValueError(f"cannot copy these attributes without data loss: {unsupported}")
    if not keep.any():
        raise ValueError("filter would leave no points")
    new = pc.copy()
    result = None
    try:
        new.name = name
        new.resize(int(keep.sum()))
        for attr in pc.attributes:
            prop = FIELDS[attr.data_type][0]
            new.attributes[attr.name].data.foreach_set(prop, _values(attr)[keep].ravel())
        new.update_tag()
        result = bpy.data.objects.new(name, new)
        result.matrix_world = ob.matrix_world.copy()
        bpy.context.scene.collection.objects.link(result)
        bpy.context.view_layer.update()
        # The source stays visible. Never render twice at identical coordinates.
        result.hide_render = True
        result.hide_set(True)
        return result.name
    except Exception:
        if result is not None:
            bpy.data.objects.remove(result, do_unlink=True)
        bpy.data.pointclouds.remove(new)
        raise


def _audit(ob, min_opacity, max_scale, bounds):
    if ob.type != "POINTCLOUD" or ob.data.type != "GAUSSIAN_SPLAT":
        raise ValueError(f"{ob.name} is not a native Gaussian splat point cloud")
    pc = ob.data
    count = len(pc.points)
    attrs = {a.name: a.data_type for a in pc.attributes if a.domain == "POINT"}
    missing = [k for k, kind in REQUIRED.items() if attrs.get(k) != kind]
    if not count or missing:
        raise ValueError(f"{count} points, missing or mistyped attributes: {missing}")
    sh = [k for k in attrs if k.startswith("radiance:sh_")]
    valid = np.ones(count, dtype=bool)
    keep = valid.copy()
    stats = {"points": count, "sh_attributes": len(sh), "object": ob.name, "warnings": []}
    for key in [*REQUIRED, *sh]:
        if key in sh and attrs[key] != "FLOAT_VECTOR":
            raise ValueError(f"expected a vector for {key}")
        a = _values(pc.attributes[key])
        finite = np.isfinite(a).all(axis=1)
        valid &= finite
        if key == "position":
            if finite.any():
                stats["center_bounds"] = [a[finite].min(axis=0).tolist(), a[finite].max(axis=0).tolist()]
            if bounds is not None:
                keep &= ((a >= bounds[:3]) & (a <= bounds[3:])).all(axis=1)
        elif key == "scale":
            valid &= (a > 0).all(axis=1)
            if max_scale is not None:
                keep &= (a <= max_scale).all(axis=1)
        elif key == "rotation":
            norm = np.linalg.norm(a, axis=1)
            valid &= norm > 1e-8
            count_bad = int((np.abs(norm - 1) > 1e-3).sum())
            if count_bad:
                stats["warnings"].append(f"{count_bad} non-unit rotations")
        elif key == "radiance:base":
            alpha = a[:, 3]
            valid &= (alpha >= 0) & (alpha <= 1)
            keep &= alpha >= min_opacity
            if finite.any():
                stats["opacity_range"] = [float(alpha[finite].min()), float(alpha[finite].max())]
    keep &= valid
    invalid = count - int(valid.sum())
    stats.update({"ok": True, "pass": invalid == 0, "invalid_points": invalid, "kept": int(keep.sum())})
    if ob.modifiers:
        stats["warnings"].append("Uses original point data before modifiers")
    return stats, keep


def run(file=None, object=None, header_only=False, max_points=None, min_opacity=0.0, max_scale=None,  # noqa: A002
        bounds=None, copy=None):
    if bool(file) == bool(object):
        raise ValueError("pass one --file to import or --object to inspect")
    if header_only and (not file or copy or bounds is not None or min_opacity or max_scale is not None):
        raise ValueError("--header-only requires --file and does not apply filters")
    if copy and copy in bpy.data.objects:
        raise ValueError(f"{copy!r} exists. Choose a new --copy name")
    if not 0 <= min_opacity <= 1 or max_scale is not None and not 0 < max_scale < float("inf"):
        raise ValueError("use opacity in [0,1] and a positive finite scale")
    if bounds is not None:
        bounds = np.asarray(bounds, dtype=float)
        if bounds.shape != (6,) or not np.isfinite(bounds).all() or np.any(bounds[:3] > bounds[3:]):
            raise ValueError("--bounds needs local xmin ymin zmin xmax ymax zmax")
    native = hasattr(bpy.types, "PointCloud") and "type" in bpy.types.PointCloud.bl_rna.properties
    if file:
        path = os.path.abspath(bpy.path.abspath(file))
        header = _header(path)
        fits = max_points is None or header["points"] <= max_points
        if header_only:
            return {"ok": True, "pass": bool(fits and header["points"] > 0 and not header.get("missing_fields")),
                    "native": native, "header": header, "within_budget": fits}
        if not fits or header["points"] <= 0 or header.get("missing_fields"):
            raise ValueError(f"check point count, --max-points and Gaussian fields: {header}")
    if not native:
        raise RuntimeError("native Gaussian splats require Blender 5.3+. Use --file with --header-only on 5.2")
    ob = _import(path) if file else bx.resolve_object(object)
    if max_points is not None and ob.type == "POINTCLOUD" and len(ob.data.points) > max_points:
        raise ValueError(f"{ob.name} exceeds --max-points {max_points}")
    stats, keep = _audit(ob, min_opacity, max_scale, bounds)
    if file:
        stats["header"] = header
        if stats["points"] != header["points"]:
            stats["pass"] = False
            stats["warnings"].append("Imported count differs from the header")
    if copy:
        stats["hidden_copy"] = _copy(ob, copy, keep)
    return stats


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--file", help="Gaussian PLY or SPZ to import")
    p.add_argument("--object", help="existing native point cloud")
    p.add_argument("--header-only", action="store_true", help="inspect file metadata without importing")
    p.add_argument("--max-points", type=int, help="reject inputs above this point count")
    p.add_argument("--min-opacity", type=float, default=0.0)
    p.add_argument("--max-scale", type=float, help="largest allowed local axis scale")
    p.add_argument("--bounds", type=float, nargs=6, help="local min XYZ then max XYZ")
    p.add_argument("--copy", help="make a hidden filtered copy with this name")
    p.add_argument("--save", help="save the resulting .blend")
    bx.cli(run, p)
