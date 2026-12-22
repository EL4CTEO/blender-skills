---
name: blender-rendering
description: Render stills, animation frames or previews in Blender Cycles, EEVEE or Workbench. Use for GPU selection, denoising, samples, color management, multi-camera jobs, EXR passes and MP4 output.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.2"
---

# Render stills, frames and previews

Confirm the active camera, resolution, pixel aspect, frame rate, enabled compositor effects and whether sequencer strips override the camera. Keep the delivery aspect ratio during previews. Use `blender-camera-framing` to check crop, `blender-lighting-lookdev` for studio lighting and `blender-compositing` for image processing.

## Render an inexpensive proof

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool render_batch -- --engine CYCLES --preset preview --samples 16 --res 1920 1080 --frames 1,24,48 --out //review/shot_####
```

Read `engine`, `device` for Cycles, `res`, `view`, `files` and `sec_per_image`. The preview preset uses **50%** dimensions. Use `--percent 100` when checking a required pixel size. Inspect the files at delivery scale. Verify silhouette, contact shadows, focus, noise, highlights and alpha. Check a representative moving frame and the most expensive shot before a long render.

| Engine | Useful for | Important constraints |
|---|---|---|
| `CYCLES` | Final products, indirect light, reflections, glass and volumes | CPU works headlessly. GPU requests probe an actual supported backend, falling back to CPU. |
| `BLENDER_EEVEE` | Fast previews, Shader to RGB, stylized animation | Needs graphics support even in the background. Check screen-dependent reflections and shadow stability in motion. |
| `BLENDER_WORKBENCH` | Shape, playblasts and contact sheets | Requires a graphics context. It cannot certify the final material or lights. |

## Without a usable GPU

A Cycles GPU request falls back to CPU when the probe finds no supported backend. Read `device` on a proof before a long job.

- Render one representative frame at final settings and multiply `sec_per_image` by the frame count. Report the estimate before starting a long CPU render.
- Before sending work to another machine, farm or cloud service, show the user the expected time and cost and get their approval.
- There, test about 10 consecutive frames first and estimate the full range again from them.
- Send a packed copy saved under a new name (`bpy.ops.file.pack_all()`), never the original `.blend`. Check that linked libraries and caches travel with it. Keep API keys out of the scene, scripts and logs.

## Inspect a detail at delivery scale

For a close-up of a small region, render only that part of the existing camera view. Use the same engine, exposure and intended pixel dimensions as the final still. The example below renders the middle half on both axes at 1:1 scale.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool render_batch -- --engine CYCLES --res 1920 1080 --percent 100 --samples 24 --frames 1 --region 0.25 0.25 0.75 0.75 --out //review/detail.png
```

`--region` takes normalized left, bottom, right and top coordinates from the lower left. It supports PNG, JPEG and single-layer EXR stills. Read `full_res` for the full frame and `res` for the first saved crop, here 960 × 540. The tool restores the previous render border. Allow extra space for filtering and denoising. Judge edge-dependent compositor effects in a full render.

## Choose settings from the image

- `preview` uses 64 Cycles samples and a 0.05 adaptive threshold or 16 EEVEE samples. `final` uses 512 and 0.01 or 128 respectively. `product` targets a transparent background and uses 1024 or 256. Override sample count for the actual noise level.
- A noisy indirect corner may need larger sources or additional diffuse paths. Glass often needs additional transmission bounces. Test clamping on a copy and compare the lost highlights. Inspect denoised fine edges and motion for smearing.
- Choose AgX for a photographic highlight roll-off, Khronos PBR Neutral for product reviews or Standard for display-referred graphics. Match the destination OCIO transform and look. `--transparent` requires a format that carries alpha.
- For a repeated Cycles sequence test consecutive frames before enabling persistent data. Prefer 5.3.1 for affected materials and volumes. See `blender-core/references/api-changes-5x.md`.

## Deliver the requested files

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool render_batch -- --engine CYCLES --preset final --format EXR_MULTI --cameras Front Side --frames 1 --out //layers/shot_####
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool render_batch -- --preset preview --format MP4 --frames 1-120 --out //review/turntable.mp4
```

- A single still can use a literal filename like `//hero.png`. A prefix or `####` pattern generates numbered frames. Sparse sampling such as `1-120:12` includes the last frame. Distinct camera names are included in multi-camera paths.
- PNG supports alpha. JPEG is a lossy preview. EXR and EXR_MULTI use half-float ZIP. Enable the needed passes first and inspect the resulting channel list. For full precision data, configure a dedicated full-float output.
- Prefer PNG/EXR sequences for long work. Resume missing frames and encode with `blender-video-editing`. Direct MP4 (H.264) or WebM (AV1) is useful for short previews. Supply an increasing contiguous range and even output dimensions. A movie pattern such as `cut_####` expands to the frame range.
- The tool restores the previous camera, frame, range, render settings and compute selection after the job. Inspect the files named in the JSON. Decode a delivered movie and check frame count, dimensions and playback timing. The presence of an old file alone is insufficient evidence.

For a farm split still frames across jobs using unique output names. Blender processes arguments in order. With raw CLI put the input before engine, output and frame arguments. In bpy select `image_settings.media_type` before `file_format`.
