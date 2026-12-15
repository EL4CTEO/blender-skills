---
name: blender-stylized-npr
description: Create anime, cartoon or cel shading in Blender. Use for toon bands, rim lighting, ink outlines, inverted hulls, Line Art, Grease Pencil and stylized rendering for games.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.0"
---

# Cel shading, ink and Grease Pencil

Pick a target first. For portable toon bands use `key` in Cycles or EEVEE. For cast shadows and multiple lights driving the bands use `scene` in EEVEE. For illustration use a camera and Line Art. Check the original view transform, output material, scale, UVs and explicit subjects before applying the look.

## Establish readable bands

```bash
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool toon_setup -- --objects Figure Satchel --bands 2 --rim 0.3 --outline 0.004 --save toon.blend
python skills/blender-core/scripts/run_in_blender.py --blend shot.blend --tool toon_setup -- --objects Figure --lighting scene --bands 3 --outline 0 --line-art --save ink.blend
```

These are alternatives. The tool puts an emission group on the active material output and derives color from a Principled Base Color. Inspect complex mixes, alpha, emission and displacement separately. It separates data shared with unselected objects and sets the scene view transform to Standard. Save a working copy.

- `key` compares the shading normal to a Sun direction. Pass `--light SunName` or check the reported light. Rotate it until features read at thumbnail size. A generated Sun can affect other illuminated materials.
- `scene` uses Shader to RGB. Render in EEVEE. Change `--threshold` to move the transition and `--softness` to reduce crawling edges. A third band increases separation on broad curved forms.
- Start with a restrained cool `--shadow-tint` and keep dark regions distinguishable. Use `--spec` for a hard highlight on glossy details and `--rim` to separate a silhouette. Check both on dark and light backgrounds.

## Choose a line treatment

| Need | Method | Common failure |
|---|---|---|
| Outer contour | `--outline` adds an inverted hull. Try 0.002–0.006 m on a human-scale mesh with applied scale. Use `--outline-group` to taper. | Open seams, inside surfaces, doubled geometry and varying apparent thickness with distance. |
| Creases and intersections | `--line-art --outline 0` adds scene-wide Grease Pencil Line Art. Set a scene camera and tune `--line-radius`. | Flicker during motion, unintended background contours, absent strokes without a camera. |
| Outline pass in an engine | `--smooth-normals` stores `NPR_OutlineNormal` as corner colors. Requires UVs. Decode tangent-space direction with `TBN × (2c − 1)` and normalize. | Missing attribute, changed tangents, hard splits or color conversion in the destination. |

For a face with noisy bands, test custom normals transferred from a smooth proxy on a masked copy. Inspect eyelids, lips and the neck while turning the head. For manually drawn strokes, access `bpy.data.grease_pencils`, create a layer and frame, and call `drawing.add_strokes([point_count])` before setting point positions and radii.

## Verify and hand off

Render a front view, three-quarter angle and motion sample at output size. Check highlights, outline breaks, unintended inner lines and silhouette contrast. Use `--remove` on the same objects to restore recorded surface links. Include `--line-art` to remove the generated scene-wide drawing. Check the active light and color settings afterward.

For games, preserve base textures and record band thresholds, shadow colors, Sun direction and outline units. Recreate shading in the target renderer. Export a shell only if its geometry cost is accepted. Verify the re-import with `blender-export-pipelines`.
