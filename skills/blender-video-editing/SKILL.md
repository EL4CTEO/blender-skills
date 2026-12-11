---
name: blender-video-editing
description: Edit rendered shots, footage, music, titles and crossfades into an MP4 or image sequence in Blender's VSE. Track features and solve a camera in a live Clip Editor for a VFX match move.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Video editing and motion tracking

Choose the execution mode by task. Blender's Video Sequencer can assemble edits headlessly. Feature tracking and a camera solve require a real Clip Editor. For rendering a 3D shot use `blender-rendering`. For a grade or background plate use `blender-compositing`.

## Assemble an edit

Check source frame rates, resolution, orientation, color encoding and audio. Inspect the file list for gaps and duplicated numbers before treating a folder as one shot. Match the integer `--fps` to the intended timeline. For fractional rates or mixed footage, set explicit time bases and retime the sources.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend project.blend --tool vse_edit -- --clips //shots/intro_####.png //shots/detail/ //logo.png --fps 24 --resolution 1920 1080 --crossfade 8 --still-seconds 2 --title "Studio Series" --audio //music.wav --audio-fade 1.5 --out //review/cut.mp4 --render --save edit.blend
```

`--scene` defaults to `Edit`. The tool builds an independent scene and replaces strips in an earlier tool-generated edit of that name. Choose a new scene name to protect an existing cut or preserve manual refinements. `--render` writes the media. `--save` saves the editable project separately.

| Tracks | Contents |
|---|---|
| 1 and 2 | Alternating movie, still or image-sequence strips |
| 3 | Cross dissolves, limited by available footage. Use `--crossfade 0` for cuts. |
| 4 | Optional title overlay |
| 6 and 7 | Available audio from movie clips |
| 8 | Music bed with a fade ending at the earlier of the music or edit end |

Check the returned `clips` and `frame_end`. The right handle is exclusive. A 24-frame shot starting at 1 ends at handle 25. For the visual program, subtract actual overlap frames from the sum of clip lengths. Inspect transitions around short middle shots, the last frame and audio tails.

The edit uses Standard to avoid adding a photographic grade to display-referred footage. Check strip color space for scene-linear EXR. Output suffixes `.mp4`, `.mov` and `.mkv` select H.264/AAC. Use a frame path for PNGs. Decode the written movie, compare size and duration, and listen for drift, clipping or abrupt fades.

## Solve a camera in a live window

Make a working copy before tracking. The helper borrows a window area, changes clip tracking state, cleans tracks and can set up a new camera. Use the actual path of this skill's scripts directory.

```python
import sys
sys.path.insert(0, r"<installed skills>/blender-video-editing/scripts")
import track_camera
result = track_camera.run(clip=r"C:/shots/dolly.mp4", sensor=36, focal=35, setup_scene=False)
print(result)
```

- Set sensor width before focal length when known. Normal motion solving needs parallax, static features distributed through the image and points at multiple depths. Use `tripod=True` for pure rotations. Reject tracking on moving subjects or reflections.
- Read `solved`, `tracks`, `bundles` and `solve_error_px`. A low average error can conceal sliding in one region. Overlay a test grid or grounded object and inspect early, middle and late frames. Verify distortion and rolling-shutter effects separately.
- A solve leaves global orientation and scale ambiguous. Set a floor plane with three suitable tracks, an origin and a known distance between two tracks. Use plane tracking for a sign or screen replacement when there is no need for a full 3D solve.
- With `setup_scene=True` inspect the new camera, solver constraint, clip background and frame range. Do not retry Clip Editor operators in a background process.

## Blender 5.x details

Use `left_handle`, `right_handle` and `duration`. Strip keyframes belong to the scene's action. `strips.new_movie` and `new_sound` accept a stream index for multitrack files. Removing a strip can remove connected effects, so reacquire them by name. Blender 5.3 uses `RIPPLE` for the former expand mode. Scene strips follow their source range. On 5.3.1, recheck tracking edits and scene-strip view-layer names against the final render.
