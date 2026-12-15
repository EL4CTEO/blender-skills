"""Report Blender version, engines, GPU, add-ons, units and scene stats as JSON.

Usage:
  blender -b [file.blend] -P env_report.py -- [--limit 20] [--match Hero*]
  MCP: import env_report; print(env_report.run())
"""
from fnmatch import fnmatchcase
import os
import sys

import addon_utils
import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def _gpu():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.refresh_devices()
        return {"backend": prefs.compute_device_type,
                "devices": sorted({d.name for d in prefs.devices if d.type != "CPU"})}
    except Exception as e:
        return {"error": str(e)}


def run(limit=0, match="*"):
    """Keep the default payload small. Opt into a bounded object inventory for exact names.

    Notes:
    - pixel_aspect_x defaults to 1.0 if only pixel_aspect_y is set on render settings
    - pixel_aspect_y can be set independently; pixel_aspect_x is independent
    - effective_px calculates [resolution_x * percentage // 100, resolution_y * percentage // 100]
    """
    if limit < 0:
        raise ValueError("--limit must be non-negative")
    sc = bpy.context.scene
    layer = bpy.context.view_layer
    try:
        sc.render.engine = "__probe__"
    except TypeError as e:
        engines = str(e).split("in (")[-1].rstrip(")").replace("'", "").split(", ")
    us = sc.unit_settings
    render = sc.render
    size = [render.resolution_x, render.resolution_y]
    kinds = {}
    for o in sc.objects:
        kinds[o.type] = kinds.get(o.type, 0) + 1
    enabled = sorted(bpy.context.preferences.addons.keys())
    result = {
        "ok": True,
        "blender": bpy.app.version_string,
        "build": bpy.app.build_hash.decode("ascii", "replace"),
        "python": sys.version.split()[0],
        "background": bpy.app.background,
        "file": bpy.data.filepath or None,
        "scene": sc.name,
        "view_layer": layer.name,
        "mode": bpy.context.mode,
        "active": layer.objects.active.name if layer.objects.active else None,
        "camera": sc.camera.name if sc.camera else None,
        "engines": engines,
        "engine": sc.render.engine,
        "render": {"resolution": size, "percentage": render.resolution_percentage,
                   "effective_px": [n * render.resolution_percentage // 100 for n in size],
                   "pixel_aspect": bx.r([render.pixel_aspect_x, render.pixel_aspect_y], 6),
                   "border": render.use_border, "crop": render.use_border and render.use_crop_to_border},
        "gpu": _gpu(),
        "addons_enabled": enabled,
        "rigify_available": any(m.__name__ == "rigify" for m in addon_utils.modules()),
        "units": {"system": us.system, "scale_length": us.scale_length, "length": us.length_unit},
        "color": {"view": sc.view_settings.view_transform, "look": sc.view_settings.look,
                  "display": sc.display_settings.display_device},
        "frame_range": [sc.frame_start, sc.frame_end, sc.render.fps],
        "frame": sc.frame_current,
        "fps": round(sc.render.fps / sc.render.fps_base, 6),
        "objects": kinds,
        "data": {k: len(getattr(bpy.data, k)) for k in
                 ("meshes", "materials", "images", "actions", "node_groups", "collections")},
    }
    if limit or match != "*":
        matched = sorted((o for o in layer.objects if fnmatchcase(o.name, match)), key=lambda o: o.name)
        result["matches"] = len(matched)
        result["inventory"] = [
            {"name": o.name, "type": o.type, "selected": o.select_get(), "visible": o.visible_get(),
             "dimensions": bx.r(o.dimensions, 6), "linked": bool(o.library)}
            for o in matched[:limit or 20]]
    return result


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--limit", type=int, default=0, help="include up to N view-layer objects, sorted by name")
    p.add_argument("--match", default="*", help="case-sensitive object glob (default limit 20 when filtering)")
    bx.cli(run, p)
