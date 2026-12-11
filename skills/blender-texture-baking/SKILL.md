---
name: blender-texture-baking
description: Bake a normal map, AO, curvature, thickness, ID or PBR texture set in Blender Cycles. Transfer high-poly sculpt detail to a low-poly mesh or flatten a procedural material for export.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Texture baking with Cycles

Decide which surface carries the information and which UV layout receives it. Bake high-to-low for geometry detail or omit `--high` to flatten a material on the target itself. For a layered procedural material, isolate a small representative area and test the signals before committing a full-resolution set.

## Check the pair

- Identify the actual low mesh, matching high objects and active UV layer. Check normals, scale and coverage separately on each side with `blender-asset-qa`. Overlapping high and low surfaces are expected during projection.
- Keep low UVs unique for a unique bake. Isolate mirrored or stacked copies. Split UVs at intentional hard tangent breaks and use the same triangulation and tangent basis at export.
- Compare surface separation in the same coordinate system. The default extrusion is 2% of the low mesh diagonal. For projection the maximum ray distance is twice the extrusion. Use the smallest distance that includes the required relief without sampling neighboring parts.
- A custom `--cage` needs a matching low topology and locally adjusted positions. For close assemblies bake one matching pair at a time or offset each high/low pair together in a construction copy.

## Run a diagnostic bake

```bash
python skills/blender-core/scripts/run_in_blender.py --blend matched.blend --tool bake_maps -- --low SM_Crate --high Crate_high Bolts --maps normal ao curvature --res 512 --samples 8 --margin-px 4 --out //test_maps
```

Read `device`, `extrusion`, `maps`, `warnings` and `ao_ignored_objects`. The baker temporarily reveals named bake objects, isolates AO and thickness from unrelated props, selects the low target and creates active image nodes in its material slots. An excluded collection still needs to be included in the active view layer. Inspect the written images, including flat areas and edges. A non-empty file can still be a blank bake.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend textured.blend --tool bake_maps -- --low SM_Crate --maps basecolor normal ao roughness metallic opacity --res 2048 --margin-px 16 --pack-orm --out //textures
```

Use a distinct texture directory for each variant. Files are saved separately. Use `--save` when scene changes should persist. Follow with `blender-pbr-materials` to wire a delivery copy.

## Check each signal

| Map | Interpretation and failure checks |
|---|---|
| `normal` | Tangent-space Non-Color, +Y by default. `--directx` writes −Y. If all dents look raised, inspect the green convention before changing geometry. |
| `ao` and `thickness` | Scalar data. Thickness approximates inward occlusion. Inspect cavities for unintended blocking or rays reaching another shell. |
| `curvature` | Dense high geometry uses Cycles Pointiness. A flat signal falls back to divergence of tangent normals. Check the warning and UV seam artifacts. |
| `basecolor`, `metallic`, `opacity` | Principled input values or links routed through emission. Check the selected BSDF in mixed shaders. Opacity is written as `_A`. |
| `id` | Flat color per source material. Check palette boundaries without display grading. |
| `roughness`, `emit`, `combined` | Native passes. Combined includes lighting. Use `--uv-layer UVMap_Lightmap` for an intended second UV set. |
| `position` | Floating-point EXR retains signed and high-range coordinates. Verify representative pixels against the geometry. |

`--pack-orm` puts AO in red, roughness in green and metallic in blue. It only packs maps produced **in this run**. Inspect `orm_defaults` for substitutions. Missing channels use 1, 0.5 and 0 respectively. When high-poly AO and low-poly roughness come from separate runs, combine the corresponding images explicitly.

## Diagnose the artifact

| Evidence | Likely intervention |
|---|---|
| Black holes or missing edges | Verify winding, ray reach, selected sources and cage coverage. |
| Slanted fasteners or wavy cylindrical detail | Refine the low silhouette and local projection direction. Split the bake when nearby surfaces compete. |
| Clean bake with seams only at distance | Compare mip padding and bake dilation at final resolution. Inspect tangent splits and triangle diagonals after re-import. |
| Uniform data or unexpected tint | Verify correct shader socket, source materials and Non-Color treatment. Check actual channel ranges before increasing samples. |

Compare the baked low mesh under a rotating area light and at the final viewing distance. Record the maps that survived export and any projection errors left to fix.
