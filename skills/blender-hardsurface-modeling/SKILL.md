---
name: blender-hardsurface-modeling
description: Model hard-surface props, furniture, vehicles and mechanical parts in Blender. Choose a bevel, boolean, subdivision and weighted normals stack, tune the silhouette and resolve pinching or shading seams.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.1"
---

# Hard-surface modeling

Establish the dominant shapes from the front, side and three-quarter views at the intended viewing distance. Record at least one known dimension. Resolve proportions and contact points before cutting panels or adding fasteners.

For a close product shot, choose a construction detail the viewer can follow. Seat each control on a collar with a visible gap, give openings a rim and a recessed interior, and let a real edge catch the light at material transitions. Check the visible side as carefully as the front. Align repeating grooves with the mechanism and keep their spacing readable at delivery size. A feature that disappears in the preview needs a full-scale check before adding more geometry.

| Surface and destination | Construction |
|---|---|
| Real-time, broad planes and crisp edge highlights | Editable booleans, bevels and weighted normals with tiled textures or trim strips |
| Limited triangle budget, detailed close-up | Separate high and low meshes, matching silhouette and tangent-space bake |
| Curved product, close camera | Subdivision with deliberate support loops and uninterrupted reflection lines |

## Build on a working copy

```bash
python skills/blender-core/scripts/run_in_blender.py --blend blockout.blend --tool apply_stack -- --objects Housing --preset midpoly --width 0.003 --segments 3 --cutters VentCut --solver EXACT --save detailed.blend
```

Measure the narrowest gap and visible edge radius. `--width` is a modifier distance in local units. Apply scale on a suitable static copy, or account for it explicitly. The automatic width is about 1% of the largest dimension and can be excessive for thin parts. Match the light-catching radius across parts made by the same process.

- `apply_stack` replaces its recorded modifiers. Existing Mirror or construction modifiers should already be in the desired order. It smooths the target faces, makes shared mesh data independent and sets cutters to wire display with render visibility and shadows off.
- `midpoly` adds optional booleans, an angle-limited bevel with hardened normals, then Weighted Normal. `render` defaults to four bevel segments. `subd` uses a support bevel, two subdivision levels and Smooth by Angle. Use `--triangulate` when finalizing a bake or export copy.
- `--apply` applies the newly built stack. Include all cutters and settings again. Check `applied` for skipped shape-key meshes and `stack` for what remains editable. Keep the live construction file.
- For a mid-poly unwrap, mark seams on the base before bevels remove the large edge angles. Recheck new boolean faces after evaluation. A cutter's UVs can be unsuitable for a unique bake.

## Control the result

| Symptom | Inspect and correct |
|---|---|
| Cut disappears or leaves slivers | Intersect the surface decisively, avoid tangent faces and verify winding. Try `EXACT`. Use `MANIFOLD` on closed manifold operands. `FLOAT` is sensitive to coplanar faces. |
| Bevel vanishes near a notch | Locate the shortest neighboring edge and the clamp-overlap limit. Move the cut, simplify a corner or reduce the radius. |
| A flat panel has a gradient | Inspect smooth faces, sharp boundaries, weighted normals and the triangulated diagonal. Split a non-planar n-gon deliberately. |
| Pinching under subdivision | Move poles off the highlight path. Space support loops evenly and transition density on flat sections. |
| Round edges look faceted | Increase segments where the silhouette is visible. For a projected radius `r` pixels, radial error is `r × (1 − cos(π/n))` for an inscribed n-gon. Use that error at delivery size to choose the segment count. |

For a selective bevel, set the modifier's `limit_method` to `WEIGHT`. Edge attributes in Object Mode use

```python
me = ob.data
bw = me.attributes.get("bevel_weight_edge") or me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
bw.data[edge_index].value = 1.0
sharp = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
sharp.data[edge_index].value = True
me.edges[edge_index].use_seam = True
me.update()
```

Use `crease_edge` for subdivision crease weights. Blender 5.3 adds `mesh.relax_edge_loops` and `mesh.space_edge_loops_evenly`. Test operator context before using them.

Compare `tris_base` and `tris_final`. Inspect the wire overlay for thin triangles and the shaded result under a broad moving reflection. Verify reveals, parallel panels, pivots, clearance and contact shadows. Run `blender-asset-qa` on the evaluated delivery mesh, keeping cutters out of its target list.
