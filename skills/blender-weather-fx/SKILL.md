---
name: blender-weather-fx
description: Create looping rain, falling snow, ash or embers in Blender. Add wet surfaces, puddles, ripples, snow cover and storm lightning, with geometry or masks for real-time use.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Weather effects

Start with the shot camera, effective fps, frame range, distance to the subject and named ground surfaces. Check for a meter-scale scene. Use `blender-time-of-day` to establish the sky before weather. Render a dry baseline. Preserve the world and original materials in a separate file.

## Layer a rainy street

For a 96-frame shot, use the saved output of each command as the next input. Omit lightning for a seamless loop unless its timing has been matched across the cut.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend night.blend --tool precipitation -- --type rain --intensity heavy --ground Street Roofs --wind 2 0 --loop-frames 96 --seed 13 --save rain.blend
python skills/blender-core/scripts/run_in_blender.py --blend rain.blend --tool surface_weather -- --objects Street Walls --wetness 0.7 --puddles 0.4 --ripples 0.7 --streaks 0.5 --save wet.blend
python skills/blender-core/scripts/run_in_blender.py --blend wet.blend --tool lightning -- --frames 24 72 --strokes 3 --no-sky --save storm.blend
```

- **Air.** Rain needs side or back light against a darker background. Start at `moderate` and adjust `--distance` before increasing `--density`. Check `box_m`, `count` and any cap warning. Wind is horizontal X/Y. Watch the streak length at delivery resolution. Avoid a second long motion smear.
- **Contact.** Give the tool the surfaces that should interrupt precipitation. It links these to its own ground collection. Inspect roof edges, sheltered areas and splash placement. Use `--no-splash` where ground contact is out of frame.
- **Surfaces.** Check roughness, coat, puddle reflections and wall streaks under a practical light. Ripples require puddles. Ensure the intended Principled shader is actually on the output path. The tool separates mesh and material data shared with unselected objects. Remove stacked effects in reverse order with `--remove`.
- **Flash.** `--frames` supplies flash starts. Each event contains several short strokes. Use `--no-bolt` for off-screen illumination. Keep `--no-sky` when an existing world or its animation must remain untouched. Otherwise the effect can keyframe the world Background strength. Review the frame before the hit, peak and decay.

## Adapt to snow or drifting particles

```bash
python skills/blender-core/scripts/run_in_blender.py --blend morning.blend --tool precipitation -- --type snow --intensity moderate --ground Terrain Roofs --seed 27 --save snowfall.blend
python skills/blender-core/scripts/run_in_blender.py --blend snowfall.blend --tool surface_weather -- --objects Terrain Roofs --snow 0.8 --snow-depth 0.06 --vertex-mask --save winter.blend
```

`--snow` controls shading and coverage. Positive `--snow-depth` adds a Geometry Nodes shell on upward-facing surfaces. Check thin edges, intersections, drainage and triangle cost with `blender-asset-qa`. Use `dust` or `ash` for suspended particles and `embers` for rising ones.

## Verify the result

Compare the start with start + loop length, then inspect the last delivered frame to catch a duplicated endpoint. Check evaluated instances through the dependency graph. Viewport and background evaluation can show a reduced count. Judge the full result in rendered frames.

For a real-time asset, export the active `ENV_Weather` color attribute (R puddles, G snow, B wall exposure) or bake maps. Check interpolation on coarse surfaces and recreate precipitation in the destination engine. See [engine handoff](references/realtime-engines.md) and [weather values](references/weather-values.md).
