---
name: blender-game-optimization
description: Reduce triangle count, draw calls and texture memory for Blender game assets. Measure mobile, web, VR or desktop budgets, clean meshes, make LODs, or plan collision proxies and instancing.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.1"
---

# Game asset optimization

Identify the limiting resource before modifying topology. A fill-rate problem, material switch or large texture set can dominate a mesh with few triangles. Capture the target platform, viewing distance and expected number of visible copies. Use the project budget when available.

## Measure a baseline

```bash
python skills/blender-core/scripts/run_in_blender.py --blend prop.blend --tool mesh_stats -- --objects SM_Case --budget mobile
```

Read `total_tris`, `draw_calls_est`, `unique_materials`, `texture_vram_mb_uncompressed`, `bones` and `budget.over`. With `--budget`, the top-level `pass` reflects this preset only. The estimates cover the selected meshes. Geometry Nodes instances, renderer batching, shadows, passes, compression and screen coverage can change actual cost.

| Preset | Prop triangles | Character triangles | Materials | Texture edge |
|---|---:|---:|---:|---:|
| mobile | 3,000 | 15,000 | 2 | 1024 |
| web | 10,000 | 30,000 | 2 | 2048 |
| vr | 10,000 | 40,000 | 3 | 2048 |
| console | 30,000 | 80,000 | 4 | 4096 |
| pc | 50,000 | 150,000 | 6 | 4096 |

These are tool defaults for planning. For `roblox`, distinguish a MeshPart, accessory and segmented avatar and check `blender-export-pipelines/references/roblox.md` for the applicable limits. A single aggregate number cannot validate the avatar.

The report separates LOD1+ and recognized collision names from the render total when primary meshes are present. Inspect `role` and `excluded_tris`. Use `--include-extras` for total stored geometry. Asking only for lower LODs measures those meshes.

## Build static LODs

```bash
python skills/blender-core/scripts/run_in_blender.py --blend prop.blend --tool make_lods -- --objects SM_Case --mode planar --angles 3 8 15 --rename --save lods.blend
python skills/blender-core/scripts/run_in_blender.py --blend lods.blend --tool mesh_stats -- --objects SM_Case_LOD1 --budget mobile
```

1. Remove hidden surfaces only when they cannot become visible. Inspect silhouettes and normal-map seams. `--cleanup` edits the source by merging near vertices, dissolving degenerates and deleting loose geometry. Avoid intentional unwelded seams and shape-key meshes.
2. Use `--mode planar` for rigid flat panels. It protects sharp, material, UV and seam borders and may produce n-gons. `--mode collapse --ratios 0.5 0.25 0.125` suits organic props or scans. `--mode unsubdiv` suits meshes made from regular subdivided grids.
3. `--rename` gives the source an `_LOD0` suffix. Check the returned names and counts. Copies are hidden for rendering and viewport review by default. List them explicitly for export. The script replaces its own named LODs. A collision with an existing user mesh needs a different base name.
4. Copies are **evaluated static snapshots**. For a character, preserve the bind pose, vertex groups, armature and required morphs in a separate skeletal LOD workflow. Check each level through extreme poses.
5. Inspect each level at its planned screen size with `review_shots` or the target engine. Watch for a visible switch in pivot, silhouette, highlights or texture alignment. Re-run `qa_check` and compare counts with the baseline.

## Reduce the actual cost

- Keep silhouette loops and dissolve redundant interior edges before aggressive decimation. Bake small relief to normals. A GPU vertex is a unique position, normal, UV and other attribute combination. Inspect post-export vertex counts for splits.
- Merge nearby static pieces when they share materials and visibility. Keep independently culled areas separate. Compare draw calls after instancing repeats and consolidating materials through trim sheets or atlases.
- RGBA8 plus mipmaps uses about 5.3 MiB at 1024², 21.3 MiB at 2048² and 85.3 MiB at 4096². Measure target compression. Pack scalar maps only when they share coordinates, resolution and sampling.
- Separate collision from visible geometry. Use primitives or simple convex hulls for moving objects. Keep the project's collision naming, such as `UCX_<Mesh>_00` or `-colonly`.
- For animation, compare deform-bone and influence counts with the platform contract. Normalize after pruning and bake constraints for the target. Re-import the file with `blender-export-pipelines`.
