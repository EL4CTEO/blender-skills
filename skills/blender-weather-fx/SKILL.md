---
name: blender-weather-fx
description: Light a Blender sky for dawn, golden hour, sunset or a moonlit night with stars. Set exposure and volumetric fog. Create looping rain, snow, ash or embers, wet surfaces, puddles, ripples, snow cover and storm lightning.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.0"
---

# Sky, atmosphere and weather

Check the shot camera, horizon, unit scale, world and existing lights. Preserve the original in a separate file. If the sky is approved, keep it and start with the precipitation or surface layer. The presets assume meter-scale scenes.

## Establish time of day

Choose key direction before exposure. Compare a dry baseline with the same camera and view transform. For the night street below, start with

```bash
python skills/blender-core/scripts/run_in_blender.py --blend street.blend --tool scene_mood -- --time night --moon-elevation 30 --fog-visibility 250 --no-grade --save night.blend
```

`--heading` points toward +Y at 0° and +X at 90°. Check the brightest practical light and the shadow side of the subject. Compare contrast at two known distances before adding more fog. For dawn, sun angles, exposure or moonlight, see [sky and fog](references/sky-and-fog.md). For studio lights and HDRI setups use `blender-lighting-lookdev`.

## Layer a rainy street

Check effective fps, duration, distance and ground names. For a 96-frame shot, use the saved output of each command as the next input. Omit lightning for a seamless loop unless its timing has been matched across the cut.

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
