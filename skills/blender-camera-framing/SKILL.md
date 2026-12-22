---
name: blender-camera-framing
description: Fit a new Blender camera or check shot framing across animation frames. Use for cropped subjects, safe areas, product coverage, copy space, portrait or orthographic layouts, lens shift and near/far clipping.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.2"
---

# Camera framing

Decide which edges of the subject are meant to stay visible. A close-up can crop a body deliberately. In that case check the named product detail, head mesh or other subject that carries the shot. Use `blender-lighting-lookdev` for orbit rigs and `blender-video-editing` for solving camera motion from footage.

## Check the shot before moving anything

Read the scene's delivery resolution, pixel aspect, active camera and frame range. Use exact geometry names from `env_report --limit 20`. From the repository root, or with the installed `blender-core` runner, run

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool camera_frame --require-pass -- --objects Body Bag --camera Main --frames 1-96:4
```

- `--camera` defaults to the current scene camera. Checks evaluate camera animation, parents, constraints, lens shift, modifiers and subject transforms without editing the camera. The frame and subframe are restored.
- `--frames 1-96:4` includes the last frame. Use sparse sampling for layout, then `--frames 1-96` when every frame must pass. Check each shot separately across camera cuts.
- `--safe L B R T` is a rectangle in normalized frame coordinates. The origin is the bottom left. Defaults leave 5% on all sides. For a 1080 × 1920 image with 192 px reserved at the bottom, use `--safe 0.05 0.10 0.95 0.95`.
- Use `--collection Product` in place of `--objects` to include geometry in nested collections. Check `subjects` for unwanted floors or helpers. Keep light rigs outside that collection.

## Fit a separate camera

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool camera_frame -- --objects Product Dial --create Packshot --lens 70 --azimuth 30 --elevation 12 --safe 0.06 0.08 0.64 0.92 --activate --save framed.blend
```

The rightmost 36% stays clear of the subject's bounds. `--create` fits one static camera across the sampled motion. Use a fresh name. The existing camera stays active unless `--activate` is set. Render `framed.blend`, since each CLI invocation starts a separate process.

For round or rotating meshes, empty corners of a box can waste space. Measure evaluated mesh vertices for a closer fit. This mode samples the motion twice when creating a camera. Bake time-dependent geometry first.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool camera_frame --require-pass -- --collection Product --vertices --frames 1-48 --safe 0.06 0.08 0.64 0.92 --min-fill 0.9 --create Campaign --activate --save campaign.blend
```

`fill` is the larger of the fractions of safe width and height occupied by the union of all samples. A product can fit every edge and still be too small. `--min-fill` rejects that shot with `underfilled=true` even when no individual frame clips. To enforce a specific width, divide `bounds[2] - bounds[0]` by the safe width yourself.

| Direction | Control |
|---|---|
| Front view, then reveal a side | Azimuth 0 looks from −Y. Positive angles move the camera toward +X. Elevation is degrees above horizontal. |
| More depth between near and far features | Try a shorter lens and refit. Changing focal length alone on a fixed camera changes the crop. |
| Flat elevations or consistent part size | Use `--projection ORTHO`. The tool solves the scale from the delivery aspect ratio. |
| Preserve a tracked or rigged camera | Audit it. Adjust its controls or framing in the source rig only when requested. |

## Read the evidence

`pass` covers projected bounds, depth clipping and any requested minimum fill. The default uses evaluated boxes. `--vertices` requires meshes and includes loose vertices. `bounds` is the union of projectable samples in L/B/R/T order. `failed_count` counts failed frames and `failures` shows the first 20 with offending edges or `near_clip`, `far_clip` or `behind`. A point behind the perspective camera has no useful screen rectangle.

`tightest_frames` identifies the first projectable sample closest to each edge, or returns null when none project. Render these frames plus the first and last. A rotated box can overestimate the silhouette. Check occlusion, cuts, blur, render-only geometry, particles, instances and render borders. Panoramic cameras need a rendered review.
