---
name: blender-lighting-lookdev
description: Set up Blender studio lighting, HDRI environments, three-point rigs, product backdrops and looping turntables. Use to judge materials under controlled light or present a finished asset.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.1"
---

# Lighting and look development

Use a repeatable lighting setup for material comparisons. Decide whether the camera, asset or light should move. For a locked composition, portrait safe area or animated subject, use `blender-camera-framing`. For dawn, moonlight or fog, use `blender-weather-fx`.

## Build a presentation rig

Set the final aspect ratio and pixel aspect **before** fitting the camera. Include the intended product pieces and omit the floor, construction meshes and backdrop.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend product.blend --tool turntable -- --objects Housing Dial --rig studio --backdrop --frames 120 --lens 85 --save studio.blend
python skills/blender-core/scripts/run_in_blender.py --blend studio.blend --tool render_batch -- --engine CYCLES --preset preview --frames 1,31,61,91 --out //review/angle_####
```

The rig fits a bounding sphere, installs a separate World and adds a camera, lights and optional curved backdrop to `LD_Lookdev`. It sets the camera and frame range and replaces its own generated objects on rerun. Inspect existing scene lights, which still contribute. `--rig hdri` or `--rig both` needs a valid `--hdri` path. For a single view use `--frames 1`.

The pivot orbits the camera, lights and backdrop around the stationary asset. The full turn completes at N+1. Render 1 through N for a loop without the duplicate endpoint. For a rotating object under **fixed** lighting, use a separate turntable parent for the asset and keep lights and camera independent.

## Shape the light

| Objective | First setup | Evidence to inspect |
|---|---|---|
| Neutral material approval | Broad soft key above and to one side, weaker fill, narrow backlight | Read the material under a moving highlight, including seams and roughness. |
| Polished metal or glass | Large reflection panels and dark cards, then a soft environment | Deliberate bright and dark contours describe curvature. Inspect black edges and clipped strips. |
| Interior | Start from openings and practical light positions. Add indirect bounce deliberately. | Check contact shadows, corner brightness and color spill at matched exposure. |
| Exterior | Align Sun and sky direction. In 5.3 disable sky `sun_disc` when a separate lamp supplies that direct light. | Check for doubled shadows or washed-out contrast. |
| Character | Broad key, gentle fill, hair separation and an eye catchlight | Check eyes, hairline, skin and shadow softness against the background. |

Choose emitter size from highlight shape and shadow softness. A larger area light closer to the subject gives a broader reflection. Do not equate an electrical bulb rating with emitted radiant power. For HDRI rotation use a Mapping node before the Environment Texture. Check the World Surface link. Where light linking is needed, inspect the light object's `light_linking.receiver_collection` and `blocker_collection`.

## Camera and review

For a static product, lock the camera and move one source at a time. Look at the largest reflective surface first. Slide a rectangular emitter until a bright band follows its edge, then rotate the panel or place a dark card so the reflection grades into a darker value. Keep the subject distinct from the background along both contours. A second broad frontal light can erase this separation.

Inspect the final view at thumbnail size, then check the most important small feature at 100%. If lettering disappears under glare, change the reflected panel angle before increasing contrast. If a glossy part reads as a solid black hole, give it something bright to reflect and check for intersecting surfaces. Keep contact shadows attached to the support and leave the scale and camera unchanged between comparisons.

- A longer lens with a greater camera distance flattens perspective for the same crop. A short lens close to a product exaggerates the nearest edge. Start around 50–85 mm for a neutral product shot and adjust using the silhouette.
- Set focus on the important surface. Compare a sharp render with the depth-of-field version, especially around branding, transparent edges and small fasteners. Confirm scene scale first.
- Keep the display transform consistent across variants. Add a neutral gray and reflective reference when comparing material response. Review a dark and a bright environment for assets that must work in both.
- Read `camera`, `distance`, `lights`, `pivot` and `frames`. Inspect the actual preview frames at their delivery aspect ratio. Check contact with the floor, clipping, backdrop edges, reflected light shapes and changes at the loop seam.
