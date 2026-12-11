---
name: blender-time-of-day
description: Light a Blender scene for dawn, golden hour, sunset, a moonlit night with stars, or overcast skies. Set sun and sky, exposure, volumetric fog, city glow and atmospheric mood.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Time of day and atmosphere

Decide which side of the subject should receive the key and where a viewer must still read detail. Check the active camera, horizon, world, practical lights, unit scale, view settings and compositor before changing them. For studio or product work use `blender-lighting-lookdev`.

## Establish a baseline

Render the same camera before and after the change. Use a copy so the original world and color settings remain available. These are separate alternatives.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend street.blend --tool scene_mood -- --time golden --heading 95 --no-grade --save evening.blend
python skills/blender-core/scripts/run_in_blender.py --blend street.blend --tool scene_mood -- --time night --moon-elevation 30 --fog-visibility 250 --no-grade --save night.blend
python skills/blender-core/scripts/run_in_blender.py --blend street.blend --tool scene_mood -- --time morning --fog-visibility 120 --fog-height 4 --save mist.blend
```

| Starting point | Adjust and check |
|---|---|
| `noon`, `morning`, `afternoon` | Look at shadow direction first. Increase `--overcast` toward 1 to reduce direct light. |
| `golden`, `sunrise`, `sunset` | The defaults use 6°, 1° and 1° respectively. Set `--heading` to distinguish opposite horizons. Watch long shadows and reflected highlights. |
| `blue_hour` | Sun elevation starts at −4°. Balance cool ambient fill against practical lights. |
| `night`, `moonless` | Preserve a readable silhouette. Adjust `--stars` and `--city-glow`. A moonless scene usually needs local light sources. |
| Art-directed shots | `--mood cyberpunk`, `horror`, `desert` or `underwater` supplies defaults. Explicit options override them. Check the effect on skin, neutrals and emissive signs. |

Heading 0 points toward +Y and 90 toward +X. The default derives from camera yaw plus 135°. The daytime rig pairs a multiple-scattering sky with a separate Sun and disables the sky disc. Inspect existing lamps and disable competing keys in the working copy if appropriate. Rebuilding the rig replaces its own lights and fog.

## Balance lighting before grading

The default scales environment light toward a preset gray-card target and sets view exposure to zero. `exposure` reports the computed correction. `--use-exposure` puts the correction on the view instead. Check `practical_scale` before adjusting lamp power. `--keep-view` preserves the view transform and look. Record exposure separately. The presets assume meter-scale scenes.

`--no-grade` removes a previous generated grade. Review any existing compositor effects and warnings. For a layered grade after the lighting is approved, use `blender-compositing`. For a storm, set the world before using `blender-weather-fx`.

## Check depth

Start with visibility around 1000 m for distant haze, 250 m for a foggy street or 35 m for dense fog. Use a lit opening and an occluder to make shafts visible. Compare foreground contrast with two known distances. If detail bands or disappears, check clip distances, EEVEE volume resolution, sample noise and the fog box before raising energy.

Render the delivery camera. Inspect shadow direction, horizon seams, star visibility, color clipping and the brightest practical. Report the chosen preset, heading, key strength, actual view exposure, fog and outstanding warnings.

- [Light values](references/light-values.md) covers lamp temperatures and power.
- [Night and moods](references/night-and-moods.md) covers practical placement and contrast.
- [Fog and volumetrics](references/fog-volumetrics.md) covers density, falloff, samples and engine differences.
