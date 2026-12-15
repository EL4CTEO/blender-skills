"""Render the animation in an existing result to a separate image sequence.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P motion.py -- final.blend frames
"""

from pathlib import Path
import sys
import bpy

source, folder = (Path(arg).resolve() for arg in sys.argv[sys.argv.index("--") + 1 :])
if source.suffix.lower() != ".blend" or not source.is_file():
    raise ValueError("Provide the saved scene")
folder.mkdir(exist_ok=True, parents=True)
if any(folder.glob("frame-*.png")):
    raise ValueError("Choose an empty output folder")
bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
scene = bpy.context.scene
r = scene.render
if (
    scene.frame_start != 1
    or scene.frame_end not in (48, 49, 96)
    or abs(r.fps / r.fps_base - 24) > 1e-6
):
    raise ValueError("Unexpected frame range or playback rate")
if scene.frame_end == 49:
    # The closing key duplicates frame 1. Keep only the 48 requested playback frames.
    scene.frame_end = 48
if r.engine not in ("CYCLES", "BLENDER_EEVEE") or not scene.camera:
    raise ValueError("This preview recipe requires Cycles or EEVEE and the delivered camera")
if bpy.app.autoexec_fail:
    raise ValueError("This shot depends on a disabled script")
if scene.compositing_node_group and any(
    n.type == "OUTPUT_FILE" for n in scene.compositing_node_group.nodes
):
    raise ValueError("Review the additional output paths before rendering")
prefs = bpy.context.preferences.addons["cycles"].preferences
scene.cycles.device = "CPU"
for backend in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
    try:
        prefs.compute_device_type = backend
    except TypeError:
        continue
    devices = prefs.get_devices_for_type(backend)
    if any(d.type == backend for d in devices):
        for d in devices:
            d.use = d.type == backend
        scene.cycles.device = "GPU"
        break
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.cycles.denoiser = (
    "OPTIX" if scene.cycles.device == "GPU" and backend == "OPTIX" else "OPENIMAGEDENOISE"
)
r.use_persistent_data = True
if r.engine == "BLENDER_EEVEE":
    scene.eevee.taa_render_samples = 16
r.resolution_percentage = 100
r.resolution_x, r.resolution_y = 960, 640
r.filepath = str(folder / "frame-####")
r.image_settings.media_type = "IMAGE"
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "8"
r.image_settings.compression = 12
r.use_file_extension = True
r.use_placeholder = False
scene.frame_step = 1
print("Render preview", scene.cycles.device, scene.cycles.denoiser, flush=True)
if bpy.ops.render.render(animation=True) != {"FINISHED"}:
    raise RuntimeError("Render failed")
if not all((folder / f"frame-{f:04d}.png").is_file() for f in range(1, scene.frame_end + 1)):
    raise RuntimeError("Missing frames")
