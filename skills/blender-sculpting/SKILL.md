---
name: blender-sculpting
description: Sculpt organic forms and creatures in Blender. Use for multires detail, voxel remesh, dyntopo, masks, face sets and procedural sculpt operations before retopology or high-to-low baking.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Sculpting and high-poly preparation

Work from the largest readable volume down to the smallest feature visible in the final shot. Compare silhouette, balance and negative space from multiple viewpoints before increasing density. For characters and bake sources, use [forms and bake preparation](references/forms-and-bake-sources.md) for landmarks, face sets, Multires recovery and projection setup.

## Choose the surface

| Goal | Use | Main risk |
|---|---|---|
| Fuse a rough blockout | Voxel remesh on a disposable joined mesh | Thin details disappear and neighboring parts can fuse |
| Move a local form while exploring | Dynamic topology or a localized procedural displacement | Changing topology breaks vertex correspondence |
| Preserve a clean deforming base | Multires on a retopologized mesh | Editing the base topology invalidates higher levels |
| Add pores or small textile detail | Normal or displacement maps | Excess geometry and aliasing at delivery distance |

## Work headlessly

```bash
python skills/blender-core/scripts/run_in_blender.py --blend blockout.blend --tool sculpt_ops -- --objects Rock --ops remesh=0.02 smooth=2 apply detail=0.003,0.08 --save rock_detail.blend
```

Operations run left to right on each named object separately. Distances are local to the mesh. Use the actual scale and smallest feature to choose voxel size. Take a working copy before a topology change. Check whether the mesh data is shared, rigged, keyed or already subdivided.

- `remesh=SIZE` applies the existing stack **including Multires**, then voxel-remeshes. Join only pieces that should become one volume. Preserve separate eyelids, clothing and nearby fingers when fusion would destroy a gap.
- `symmetrize=+X` uses the local object axis. Check the source side and symmetry plane first. Restore asymmetry intentionally near the end.
- `inflate=DIST`, `detail=STRENGTH,SCALE` and `smooth=ITERATIONS` add modifiers. Check for scale drift, visible repetition and collapsed concave edges. `apply` applies **all** modifiers except Multires.
- `multires=N` adds N levels to an existing or new Multires modifier. Each subdivision can roughly quadruple the face count. Start low and inspect `base_faces`, `evaluated_tris`, `multires_levels` and `stack` before adding more.

Avoid viewport brush operators in background mode. Use the mesh and modifier path above for reproducibility. A live stroke needs a real 3D View, region, brush asset, view orientation and intentional stroke coordinates. Verify the resulting surface after a short pass.

## Direct a live sculpt

Build the plane changes first with Grab or Clay Strips, then sharpen selected transitions. Use masks and face sets to isolate adjoining forms. Check under broad light and rotate the light to reveal lumps without relying on cavity shading.

| Need | Brush types or controls |
|---|---|
| Mass and gesture | `GRAB`, `CLAY_STRIPS`, `SNAKE_HOOK`, `ELASTIC_DEFORM`, `POSE` |
| Planes and folds | `PLANE`, `MULTIPLANE_SCRAPE`, `CREASE`, `PINCH`, `DRAW_SHARP` |
| Cleanup and isolation | `SMOOTH`, `MASK`, `DRAW_FACE_SETS`, `sculpt.expand` |
| Subdivision detail | `DISPLACEMENT_ERASER` and the current Multires level |

In 5.x inspect `brush.sculpt_brush_type`, `brush.stroke_method` and `brush.mesh_automasking_settings`. Load the appropriate Essentials asset before relying on brush settings.

For a game handoff retain the high source, create a separate low mesh with `blender-retopology-uv`, check shoulder and joint deformation, then bake with `blender-texture-baking`. Use `blender-asset-qa` for topology and visual checks. If dense geometry exceeds the overlap threshold, inspect smaller regions explicitly.
