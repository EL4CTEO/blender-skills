"""Render stills/animations with quality presets, per-camera batches, any output format.

Presets: preview (fast look-dev), final (production), product (clean, transparent bg).
Formats: PNG, JPEG, EXR (half float), EXR_MULTI (all passes), MP4 (H.264), WEBM.
Usage:
  blender -b f.blend -P render_batch.py -- [--engine CYCLES|BLENDER_EEVEE|BLENDER_WORKBENCH]
      [--preset preview|final|product] [--res 1920 1080] [--percent 100] [--samples N]
      [--out //render/shot_####] [--format PNG] [--frames 1-120 | 1,12,24] [--cameras CamA CamB]
      [--view AgX|"Khronos PBR Neutral"|Standard] [--look "AgX - Punchy"] [--transparent] [--device GPU|CPU]
      [--region LEFT BOTTOM RIGHT TOP]
  MCP: import render_batch as r; print(r.run(preset="preview", frames="1"))
Returns written files and seconds per image.
"""
import contextlib
import os
import re
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

PRESETS = {
    "preview": {"cycles": dict(samples=64, adaptive_threshold=0.05, use_denoising=True),
                "eevee": dict(taa_render_samples=16, use_raytracing=False), "percent": 50},
    "final": {"cycles": dict(samples=512, adaptive_threshold=0.01, use_denoising=True),
              "eevee": dict(taa_render_samples=128, use_raytracing=True), "percent": 100},
    "product": {"cycles": dict(samples=1024, adaptive_threshold=0.005, use_denoising=True),
                "eevee": dict(taa_render_samples=256, use_raytracing=True), "percent": 100,
                "transparent": True},
}
FORMATS = {"PNG": ("IMAGE", "PNG", ".png"), "JPEG": ("IMAGE", "JPEG", ".jpg"),
           "EXR": ("IMAGE", "OPEN_EXR", ".exr"), "EXR_MULTI": ("MULTI_LAYER_IMAGE", "OPEN_EXR_MULTILAYER", ".exr"),
           "MP4": ("VIDEO", "FFMPEG", ".mp4"), "WEBM": ("VIDEO", "FFMPEG", ".webm")}


def _path(base, camera, extension, frame, frames):
    """Allow a literal filename for one image, a # pattern, a directory or a prefix."""
    stem = base[:-len(extension)] if base.lower().endswith(extension) else base
    directory, name = os.path.split(stem)
    if camera:
        name = f"{bpy.path.clean_name(camera)}_{name}"
    if frame is None:
        # With an explicit movie extension Blender keeps literal # characters in the filename.
        name = re.sub(r"#+", lambda m: "-".join(str(f).zfill(len(m.group())) for f in (frames[0], frames[-1])),
                      name or "####")
    else:
        if "#" in name:
            name = re.sub(r"#+", lambda m: str(frame).zfill(len(m.group())), name)
        elif len(frames) != 1 or not base.lower().endswith(extension):
            name += f"{frame:04d}"
    return os.path.join(directory, name + extension)


def _render(path, animation):
    # Blender appends frame ranges for movies without an extension. Use its own path resolver.
    r = bpy.context.scene.render
    r.filepath = path
    actual = r.frame_path() if animation else path
    before = os.stat(actual).st_mtime_ns if os.path.isfile(actual) else None
    status = bpy.ops.render.render(animation=animation, write_still=not animation)
    if status != {"FINISHED"} or not os.path.isfile(actual) or not os.path.getsize(actual):
        raise RuntimeError(f"render did not write {actual}: {sorted(status)}")
    if os.stat(actual).st_mtime_ns == before:
        raise RuntimeError(f"render left the old file unchanged: {actual}")
    return actual


def _read_size(path):
    """Measure the first cropped file. Blender rounds the border to pixel boundaries."""
    image = bpy.data.images.load(path, check_existing=False)
    try:
        width, height = image.size
        if not width or not height:
            raise RuntimeError(f"could not read render dimensions for {path}")
        return [width, height]
    finally:
        bpy.data.images.remove(image)


def run(engine=None, preset="preview", res=None, percent=None, samples=None, out="//render/####",
        format="PNG", frames=None, cameras=None, view=None, look=None, transparent=None,  # noqa: A002
        device="GPU", region=None, **_):
    sc = bpy.context.scene
    r, color = sc.render, sc.view_settings
    media, fmt, ext = FORMATS[format]
    movie = media == "VIDEO"
    fr = bx.frame_numbers(frames, sc)
    if movie and (fr[0] < 0 or any(b != a + 1 for a, b in zip(fr, fr[1:]))):
        raise ValueError("movie frames must be a contiguous, increasing, non-negative range")
    cams = [sc.objects.get(c) for c in cameras] if cameras else [sc.camera]
    if any(not c or c.type != "CAMERA" for c in cams):
        raise ValueError("expected a scene camera (see blender-camera-framing)")
    if len(set(cams)) != len(cams):
        raise ValueError("duplicate camera")
    if percent is not None and not 1 <= percent <= 100:
        raise ValueError("percent must be 1–100")
    if samples is not None and samples < 1:
        raise ValueError("samples must be positive")
    if region is not None:
        if movie or format == "EXR_MULTI":
            raise ValueError("region requires a PNG, JPEG or single-layer EXR still")
        if len(region) != 4 or not (0 <= region[0] < region[2] <= 1 and 0 <= region[1] < region[3] <= 1):
            raise ValueError("region needs left bottom right top in [0, 1] with positive area")
    base = os.path.abspath(bpy.path.abspath(out))
    if out.endswith(("/", os.sep)):
        base += os.sep
    os.makedirs(os.path.dirname(base), exist_ok=True)
    jobs = []
    for cam in cams:
        tag = cam.name if len(cams) > 1 else None
        for f in [None] if movie else fr:
            path = _path(base, tag, ext, f, fr)
            jobs.append((cam, f, path))
    if len({os.path.normcase(p) for _, _, p in jobs}) != len(jobs):
        raise ValueError("camera names or frame patterns produce duplicate output files")
    pr = PRESETS[preset]
    chosen = engine or r.engine
    info = {"engine": chosen, "frames_per_camera": len(fr)}
    images = r.image_settings
    files, elapsed = [], 0.0
    with contextlib.ExitStack() as stack:
        # Capture the previous render session, including settings the format switch can reset.
        stack.enter_context(bx.keep_settings(
            (r, "engine resolution_x resolution_y resolution_percentage film_transparent filepath use_file_extension"),
            (sc, "frame_start frame_end frame_step"),
            (color, "view_transform look"),
            (images, "media_type file_format color_mode color_depth exr_codec"),
            (r.ffmpeg, "format codec constant_rate_factor")))
        if engine:
            bx.set_enum(r, "engine", engine)
        if chosen == "CYCLES":
            info["device"] = stack.enter_context(bx.cycles_device(sc, device))
            stack.enter_context(bx.keep_settings(
                (sc.cycles, "samples adaptive_threshold use_denoising use_adaptive_sampling denoiser")))
            for k, v in pr["cycles"].items():
                setattr(sc.cycles, k, v)
            sc.cycles.use_adaptive_sampling = True
            if samples:
                sc.cycles.samples = samples
            sc.cycles.denoiser = "OPTIX" if info["device"] == "OPTIX" else "OPENIMAGEDENOISE"
        elif chosen == "BLENDER_EEVEE":
            stack.enter_context(bx.keep_settings((sc.eevee, "taa_render_samples use_raytracing")))
            for k, v in pr["eevee"].items():
                setattr(sc.eevee, k, v)
            if samples:
                sc.eevee.taa_render_samples = samples
        if res:
            r.resolution_x, r.resolution_y = res
        r.resolution_percentage = percent or pr["percent"]
        if region is not None:
            stack.enter_context(bx.keep_settings(
                (r, "use_border use_crop_to_border border_min_x border_min_y border_max_x border_max_y")))
            left, bottom, right, top = region
            scale = r.resolution_percentage / 100
            if ((right - left) * int(r.resolution_x * scale) < 1 - 1e-6 or
                    (top - bottom) * int(r.resolution_y * scale) < 1 - 1e-6):
                raise ValueError("region needs at least one pixel per axis at the selected resolution")
            r.use_border = r.use_crop_to_border = True
            r.border_min_x, r.border_min_y = left, bottom
            r.border_max_x, r.border_max_y = right, top
            info["region"] = list(region)
        r.film_transparent = pr.get("transparent", False) if transparent is None else transparent
        r.use_file_extension = True
        if view:
            bx.set_enum(color, "view_transform", view)
        if look:
            bx.set_enum(color, "look", look)
        images.media_type = media
        images.file_format = fmt
        if fmt in ("OPEN_EXR", "OPEN_EXR_MULTILAYER"):
            images.color_depth, images.exr_codec = "16", "ZIP"
        if not movie:  # the scene may still be set to BW or RGB
            images.color_mode = "RGBA" if r.film_transparent and fmt != "JPEG" else "RGB"
        if movie:
            r.ffmpeg.format = "MPEG4" if format == "MP4" else "WEBM"
            r.ffmpeg.codec = "H264" if format == "MP4" else "AV1"
            r.ffmpeg.constant_rate_factor = "HIGH"
            sc.frame_start, sc.frame_end, sc.frame_step = fr[0], fr[-1], 1
        if r.film_transparent and fmt in ("JPEG", "FFMPEG"):
            info["warning"] = f"{format} preset does not deliver alpha. Use PNG or EXR for transparency"
        info["res"] = [r.resolution_x * r.resolution_percentage // 100,
                       r.resolution_y * r.resolution_percentage // 100]
        info["view"] = color.view_transform
        if movie and any(size % 2 for size in info["res"]):
            raise ValueError("movie output needs even dimensions after applying --percent")
        original = sc.frame_current, sc.frame_subframe, sc.camera
        # markers bound to a camera would override the requested ones
        bound = [(m, m.camera) for m in sc.timeline_markers if m.camera] if cameras else []
        try:
            for marker, _ in bound:
                marker.camera = None
            for cam, f, path in jobs:
                if not movie:
                    sc.frame_set(f)
                sc.camera = cam
                start = time.monotonic()
                files.append(_render(path, movie))
                elapsed += time.monotonic() - start
                if region is not None and len(files) == 1:
                    info["full_res"] = info["res"]
                    info["res"] = _read_size(files[0])
        finally:
            sc.frame_set(original[0], subframe=original[1])
            sc.camera = original[2]
            for marker, cam in bound:
                marker.camera = cam
    info.update({"ok": True, "files": files, "sec_per_image": round(elapsed / (len(fr) * len(cams)), 3)})
    return info


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--engine", default=None)
    p.add_argument("--preset", default="preview", choices=list(PRESETS))
    p.add_argument("--res", nargs=2, type=int, default=None)
    p.add_argument("--percent", type=int, default=None)
    p.add_argument("--region", nargs=4, type=float, help="crop a still to normalized left bottom right top")
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--out", default="//render/####")
    p.add_argument("--format", default="PNG", choices=list(FORMATS))
    p.add_argument("--frames", default=None)
    p.add_argument("--cameras", nargs="+", default=None)
    p.add_argument("--view", default=None)
    p.add_argument("--look", default=None)
    p.add_argument("--transparent", action="store_true", default=None)
    p.add_argument("--device", default="GPU", choices=["GPU", "CPU"])
    bx.cli(run, p)
