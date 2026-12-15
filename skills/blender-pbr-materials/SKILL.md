---
name: blender-pbr-materials
description: Build and texture Blender PBR materials. Wire Principled BSDF texture maps, ORM, normal, roughness, transparency and displacement with correct color spaces. Add edge wear, grime, rust or dust. Place a decal or sticker, paint with vertex colors or build trim sheets and tileable surfaces.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.0"
---

# Materials and texturing

Identify what each texture encodes before wiring the shader. Check the target engine, UV layer, normal convention, transparency and whether the surface represents a coating or exposed substrate. Use [material values](references/pbr-values.md) for starting reflectance and roughness estimates.

If the base shader already works, go directly to [surface layers and decals](references/surface-detail.md) or [trim sheets, tiling and painting](references/trims-tiling-painting.md). Rebuilding the base can disconnect an artist's existing setup.

## Build from maps or a preset

```bash
python skills/blender-core/scripts/run_in_blender.py --blend crate.blend --tool build_pbr_material -- --name M_Crate --textures //textures/crate --objects SM_Crate --save material.blend
python skills/blender-core/scripts/run_in_blender.py --blend product.blend --tool build_pbr_material -- --name M_Paint --preset paint --color 0.13 0.32 0.52 --objects Housing --save painted.blend
```

Use one directory per texture set or list exact files. Filenames determine roles. Different resolutions or variants in one folder can cause the first match to win. Inspect returned `maps`, `material` and `assigned`. The tool builds a separate graph, assigns the first material slot on named targets and preserves same-named artist materials. Without `--objects` it retains a standalone material. Confirm the faces use that slot. For an existing authored graph, edit the intended sockets instead of rebuilding it.

## Interpret channels

| Source | Interpretation | Connection |
|---|---|---|
| Encoded base color or emissive color | sRGB for ordinary PNG/JPEG. Respect a linear EXR or custom OCIO source. | Base Color or Emission Color and appropriate strength |
| Metallic, roughness, AO, opacity or height | Non-Color | Separate scalar channels. Invert smoothness when converting to roughness. |
| ORM / ARM | Non-Color | Red AO, green roughness, blue metallic. The glTF Material Output group carries occlusion. |
| Tangent normal | Non-Color | Normal Map node into Normal. Blender uses +Y. `--dx-normal` flips green for −Y sources. |

Color space is an image datablock property. If a file is used both as color and data, use independent image IDs. In 5.3 `image.colorspace_settings.interop_id` identifies a role across OCIO configurations. Confirm the rendered result for any custom configuration.

The baker uses `T_Name_BC` for albedo and `T_Name_A` for opacity. A supplied ORM takes precedence over separate AO, roughness and metallic files. Check the packed channels individually. Principled has no direct AO input. Avoid multiplying AO into an albedo that will receive physical lighting.

## Tune the light response

- Treat clean painted surfaces as dielectric and exposed metal as metallic. Use intermediates for mixtures and filtered boundaries. Inspect base color without baked lighting. `--color` accepts sRGB values from 0 to 1. Direct BSDF socket values are scene-linear.
- Set a credible roughness from the highlight size under a known area light. Add variation only where abrasion, polishing or contamination explains it. Keep Specular IOR Level near its physical default unless matching data.
- Glass and liquids use Transmission Weight and IOR. Use a closed mesh for volume. Coat Weight and Coat Roughness control a distinct top layer. Sheen is useful on fibers. Subsurface Scale depends on object scale. Blender 5.3 adds dispersion controls for transmission.
- Height through Displacement uses a source-specific midlevel and scale. `--displacement both` needs adequate tessellation in Cycles. Check that the silhouette changes as intended. A bump-only result changes shading.
- `--alpha clip` selects Dithered and `--alpha blend` selects Blended for the viewport. Inspect the exported alpha mode and cutoff in the actual target. Dithering alone does not establish a particular engine cutoff.

## Add a finish

For a repeated grain, start with a physical feature size. If a 100 mm patch spans 500 pixels, a 0.4 mm grain is only two pixels wide. Finer bumps can turn into noise or disappear under denoising. Use object coordinates with consistent scale across adjacent pieces. Separate broad roughness variation from fine relief and keep high contrast out of the color channel unless it is visible in the real finish. Compare a smooth patch with the textured one under the same grazing light.

Decide where handling, contact or weather changes the finish. Preserve clean areas between worn edges. Check the layer under a moving highlight. For example, on a painted metal case, keep paint dielectric and expose metal only in the chips.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend painted.blend --tool smart_material -- --objects Housing --wear 0.2 --grime 0.1 --edge-width 0.002 --save worn.blend
```

Inspect the returned `materials` and `curvature`. If wear spreads across flat faces, try a baked curvature map. Use `decal` for a separate projected label. Check clearance from the side and include the decal in the export or bake it into the surface.

## Verify the target

Inspect under neutral light and a grazing highlight. Rotate the light across an embossed detail to catch an inverted normal channel. Check the rendered result at actual size for sparkles, stretched grain at seams and lost lettering. Match the bake's triangulation and tangent basis. Test transparency over light and dark backgrounds.

For glTF use the expected metallic-roughness channels. Unity pipelines often expect smoothness in alpha. Roblox SurfaceAppearance uses separate maps. Check `blender-export-pipelines` for the selected importer. Procedural math and a shader-side green flip may require baking to portable image data. Reopen the result and check textures on the mesh, including seams and mip levels.
