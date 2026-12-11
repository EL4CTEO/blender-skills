---
name: blender-environment-kits
description: Build Blender terrain from noise or a heightmap, scatter trees and rocks by slope and height, export biome masks, or check modular wall and floor kit pieces against a snap grid.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Terrain, scatter and modular kits

Start with the traversal scale, camera distance and destination. Use `env_report` from `blender-core` to check units. The inputs below use meters. Build a small test patch or a pair of adjacent modules first.

## Build the terrain

```bash
python skills/blender-core/scripts/run_in_blender.py --empty --tool terrain -- --size 400 --res 513 --height 60 --type ridged --erosion 30 --flatten 0 0 40 --material --seed 7 --export-heightmap Height.png --export-splat Layers.png --save valley.blend
```

- A grid has `res²` vertices and `2 × (res − 1)²` triangles. Here the spacing is 400 / 512 m. Pick the resolution for the target importer and tile large worlds before adding fine detail.
- Choose `fbm` for rolling ground, `ridged` for peaks or `hills` for varied relief. `--scale` sets feature size. `--heightmap` replaces noise with an image, resampled and normalized to the chosen height. Preserve the source in a separate path. Reusing the generated object's name rebuilds its mesh.
- Erosion relaxes steep slopes. `--terrace` controls step height. `--flatten X Y RADIUS` levels a disk and blends its edges. Check the actual `height_range_m`, `cell_m` and walkable routes after these operations.
- The mesh stores `ENV_Slope` (degrees / 90) and `ENV_Height` (0–1) on points. The optional material uses these fields. The 16-bit splat PNG stores grass, rock and snow weights in RGB. Sample them as data and check their sum against 1.
- Export height as 16-bit grayscale PNG or unsigned little-endian 16-bit `.raw`. Raw row zero is the −Y edge. Reconstruct meters with `min_height + normalized_height × heightmap_z_scale_m`. Use an asymmetric feature to verify orientation and compare two known elevations after import.

## Place a biome

Create a separate `Trees` collection with one prototype per child, its origin at ground contact. Keep the terrain outside it. Use applied object scale and a local +Z up axis for the filters.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend valley-with-trees.blend --tool scatter -- --target Terrain --collection Trees --density 0.02 --min-distance 5 --max-slope 25 --height-max 45 --seed 7 --export-points //trees.json --save forest.blend
```

The Geometry Nodes modifier excludes the prototype collection in the active view layer. Use a distinct `--name` and collection per layer. Start with canopy, then shrubs and foreground. Limit ground cover to visible patches. `--density` caps points per square meter before Poisson spacing and filters. `--mask` reads a vertex group or float attribute. Height is local Z. Keep `--align 0` for upright trees or try `0.8` for rocks.

Check `instances`, `by_source` and `samples`. Slope and height checks sample up to 500 placements. Inspect cliffs, overlaps and paths in a render. `--export-points` writes world positions in meters, Z up, quaternions in WXYZ order and scale. Use `--realize` on a delivery copy only when mesh geometry is required. Measure `tris_total` afterward.

## Check a modular kit

```bash
python skills/blender-core/scripts/run_in_blender.py --blend kit.blend --tool kit_check --require-pass -- --objects SM_Wall_4m SM_Floor_4m --grid 0.5 --pivot corner --texture 2048
```

Choose one pivot convention and grid for the kit. Errors include unapplied transforms, pivot offsets, footprint mismatches and interior open edges. Dimensions thinner than a cell can represent trim. Review warnings even on a pass, especially seam alignment, off-grid placement and density over 25% from the median.

`--fix` applies rotation and scale, separates shared mesh data and moves origins for independent static pieces. Save a copy and recheck. Snap two copies side by side, rotate one 90°, and examine normals, trim continuity and light leaks. Finish with `blender-asset-qa` and `blender-game-optimization`.
