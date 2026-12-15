"""Render a multi-angle review contact sheet (headless-safe Workbench) for visual QA.

Modes: solid (studio light + cavity), random (color per object/part -> spot detached
parts), wire (black wireframe over solid -> topology), material (image textures when any material has one,
else viewport material colors; with a mix, untextured parts show their viewport color, so check slots too).
Usage:
  blender -b f.blend -P review_shots.py -- [--objects A B] [--out //review.png]
      [--views front right back left top three_quarter] [--mode solid|random|wire|material] [--res 512]
  MCP: prefer the `look` tool; this script is for agents without live viewport access.
Returns {"sheet": path, "views": [paths]} - open the PNG with your image reader.
"""
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

DIRS = {"front": (0, -1, 0.15), "back": (0, 1, 0.15), "right": (1, 0, 0.15), "left": (-1, 0, 0.15),
        "top": (0, -0.001, 1), "bottom": (0, 0.001, -1), "three_quarter": (1, -1, 0.6)}


def _bounds(obs):
    bpy.context.view_layer.update()  # bound_box is stale on freshly built objects
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (lo + hi) / 2, max((hi - lo).length / 2, 1e-3)


def _has_image_textures(obs):
    """True if any material on `obs` has an Image Texture node with an image (viewport colors would lie)."""
    return any(n.type == "TEX_IMAGE" and n.image
               for o in obs for sl in o.material_slots if sl.material and sl.material.node_tree
               for n in sl.material.node_tree.nodes)


def run(objects=None, out="", views=None, mode="solid", res=512, **_):
    bpy.context.view_layer.update()  # Freshly linked objects may not yet be in the layer.
    types = ("MESH", "CURVE", "FONT", "SURFACE", "CURVES", "VOLUME")
    obs = bx.objects(objects, types=types)
    if not obs:
        raise ValueError("nothing to render")
    invalid = [ob.name for ob in obs if ob.type not in types or ob.name not in bpy.context.view_layer.objects]
    if invalid:
        raise ValueError(f"expected geometry in the active view layer: {invalid}")
    if mode == "wire" and not any(ob.type == "MESH" for ob in obs):
        raise ValueError("wire review needs a mesh")
    if not isinstance(res, int) or res < 4:
        raise ValueError("--res needs an integer of at least 4 pixels")
    views = views or ["front", "right", "top", "three_quarter"]
    sc = bpy.context.scene
    out = os.path.abspath(bpy.path.abspath(out)) if out else os.path.join(
        os.path.dirname(bpy.data.filepath) or tempfile.gettempdir(), "review_sheet.png")
    if not out.lower().endswith(".png"):
        raise ValueError("--out needs a .png filename")
    bx.object_mode()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    # snapshot settings we touch, restore after
    r, sh = sc.render, sc.display.shading
    saved = dict(engine=r.engine, rx=r.resolution_x, ry=r.resolution_y, pct=r.resolution_percentage,
                 fp=r.filepath, cam=sc.camera, light=sh.light, color=sh.color_type,
                 cavity=sh.show_cavity, outline=sh.show_object_outline, transp=r.film_transparent)
    hidden = {o: o.hide_render for o in sc.objects}
    colors = {o: tuple(o.color) for o in obs if mode == "wire" and o.type == "MESH"}
    settings = r.image_settings
    media = getattr(settings, "media_type", None)
    fmt, channels, depth = settings.file_format, settings.color_mode, settings.color_depth
    compositing, sequencer, border = r.use_compositing, r.use_sequencer, r.use_border
    aspect = r.pixel_aspect_x, r.pixel_aspect_y
    temp = []
    try:
        for o in sc.objects:
            o.hide_render = o not in obs
        r.engine = "BLENDER_WORKBENCH"
        r.use_compositing = r.use_sequencer = r.use_border = False
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        r.resolution_x = r.resolution_y = res
        r.resolution_percentage = 100
        r.film_transparent = False
        if hasattr(r.image_settings, "media_type"):  # 5.x only; 4.2 needs file_format alone
            r.image_settings.media_type = "IMAGE"
        r.image_settings.file_format = "PNG"
        sh.light = "STUDIO"
        sh.show_cavity = mode in ("solid", "wire")
        sh.show_object_outline = True
        sh.color_type = {"random": "RANDOM", "material": "MATERIAL", "wire": "OBJECT"}.get(mode, "SINGLE")
        if mode == "material" and _has_image_textures(obs):
            sh.color_type, sh.light = "TEXTURE", "FLAT"  # real texture colors, no studio lighting tint
        if mode == "wire":
            wire_t = _bounds(obs)[1] * 0.006
            for o in obs:
                if o.type != "MESH":
                    continue
                w = o.copy()
                w.data = o.data
                wire = w.modifiers.new("QA_Wire", "WIREFRAME")
                # The modifier runs in local space. Bound the world-space thickness
                # even with unapplied scale, transformed parents or shear.
                stretch = np.linalg.norm(np.asarray(o.matrix_world.to_3x3()), ord=2)
                wire.thickness = wire_t / max(float(stretch), 1e-8)
                wire.use_even_offset = False  # Avoid long spikes at acute face corners.
                w.color = (0, 0, 0, 1)
                sc.collection.objects.link(w)
                temp.append(w)
                o.color = (0.8, 0.8, 0.8, 1)

        cam_data = bpy.data.cameras.new("QA_Cam")
        cam_data.lens = 50
        cam = bpy.data.objects.new("QA_Cam", cam_data)
        sc.collection.objects.link(cam)
        temp.append(cam)
        sc.camera = cam
        center, radius = _bounds(obs)
        fov = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
        dist = radius / math.sin(fov / 2) * 1.05
        cam_data.clip_end = dist * 4
        cam_data.clip_start = dist / 1000
        paths = []
        for v in views:
            d = Vector(DIRS[v] if isinstance(v, str) else v).normalized()
            cam.location = center + d * dist
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            p = os.path.splitext(out)[0] + f"_{v}.png"
            r.filepath = p
            if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not os.path.isfile(p):
                raise RuntimeError(f"review render failed: {p}")
            paths.append(p)

        # tile into a contact sheet
        imgs = []
        for p in paths:
            im = bpy.data.images.load(p, check_existing=False)
            try:
                a = np.empty(res * res * 4, dtype=np.float32)
                im.pixels.foreach_get(a)
                imgs.append(a.reshape(res, res, 4))
            finally:
                bpy.data.images.remove(im)
        n = len(imgs)
        cols = n if n <= 3 else 2 if n == 4 else 3  # 1-3 views in one row: no empty cells
        rows = math.ceil(n / cols)
        sheet = np.empty((rows * res, cols * res, 4), dtype=np.float32)
        sheet[:] = imgs[0][0, 0]  # unused cells take the render background, not white
        for i, a in enumerate(imgs):
            rr, cc = rows - 1 - i // cols, i % cols  # pixel rows are bottom-up
            sheet[rr * res:(rr + 1) * res, cc * res:(cc + 1) * res] = a
        im = bpy.data.images.new("QA_Sheet", cols * res, rows * res, alpha=True)
        try:
            im.pixels.foreach_set(sheet.ravel())
            im.filepath_raw = out
            im.file_format = "PNG"
            im.save()
        finally:
            bpy.data.images.remove(im)
    finally:
        for o in temp:
            data = o.data if o.type == "CAMERA" else None
            bpy.data.objects.remove(o)
            if data:
                bpy.data.cameras.remove(data)
        for o, h in hidden.items():
            o.hide_render = h
        for o, color in colors.items():
            o.color = color
        if media is not None:
            settings.media_type = media
        settings.file_format = fmt
        settings.color_mode, settings.color_depth = channels, depth
        r.use_compositing, r.use_sequencer, r.use_border = compositing, sequencer, border
        r.pixel_aspect_x, r.pixel_aspect_y = aspect
        r.engine, r.resolution_x, r.resolution_y = saved["engine"], saved["rx"], saved["ry"]
        r.resolution_percentage, r.filepath, sc.camera = saved["pct"], saved["fp"], saved["cam"]
        r.film_transparent = saved["transp"]
        sh.light, sh.color_type, sh.show_cavity = saved["light"], saved["color"], saved["cavity"]
        sh.show_object_outline = saved["outline"]
    return {"ok": True, "sheet": out, "views": paths, "layout": f"{cols}x{rows}", "order": views}


if __name__ == "__main__":
    p = bx.add_common(bx.parser(__doc__), save=False)
    p.add_argument("--out", default="")
    p.add_argument("--views", nargs="*", default=None, choices=list(DIRS))
    p.add_argument("--mode", default="solid", choices=["solid", "random", "wire", "material"])
    p.add_argument("--res", type=int, default=512)
    bx.cli(run, p)
