---
name: blender-texturing
description: Add wear, grime, dust, rust or roughness variation to Blender materials. Place a decal or sticker, build trim sheets and tileable surfaces, blend with vertex colors or prepare a painted finish for baking.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Surface detail and decals

Start from an established base material. Decide where the object is touched, exposed to weather, assembled or repeatedly cleaned. Choose a few places where surface history changes with use. Preserve quiet areas that make the changes readable.

## Build a controlled layer

```bash
python skills/blender-core/scripts/run_in_blender.py --blend painted.blend --tool smart_material -- --objects Crate --wear 0.3 --grime 0.2 --dust 0.1 --edge-width 0.008 --save worn.blend
```

Check the mesh's material users and normal directions. The tool separates mesh and material data shared with unselected objects. Check the returned names if the source had linked duplicates. The tool inserts a `TX_Layers` group before Principled inputs for base color, roughness and metallic. Inspect `objects`, `materials`, `curvature`, `warning` and `note`.

| Layer | Where it belongs | Signal to verify |
|---|---|---|
| Edge wear | Handling points and exposed corners | The correct substrate appears under damaged paint. Use `--under-metallic 0` for wood or primer. |
| Rust | Exposed ferrous surfaces with moisture | Oxidized areas become rougher and dielectric. Reduce uniform orange noise. |
| Grime | Protected recesses and fastener bases | Cavities accumulate more dirt than contact surfaces. |
| Dust | Up-facing surfaces shielded from wiping | Change roughness as well as color. Inspect underside leakage. |
| Breakup | Local changes in surface finish | Broad highlights reveal scale and repetition more reliably than flat albedo. |

Live curvature is a point attribute named `TX_Curvature`. Set `--edge-width` near the intended band width and match object scale. Sparse meshes can smear wear across whole faces. Recompute it after topology changes. Use `--scale` to control the feature size of the object-space noise.

For sparse geometry, prefer a high-to-low curvature and AO bake. The layer can then sample these data maps through the active or explicitly chosen UV layer.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend low.blend --tool smart_material -- --objects SM_Crate --curvature-map //tex/T_Crate_CURV.png --ao-map //tex/T_Crate_AO.png --uv UVMap --wear 0.35 --grime 0.25 --save layered.blend
```

`--remove` restores the recorded links and values and removes its generated curvature attribute. Remove any newer layers first. If the original shader was rewired, inspect the material before retrying.

## Place a decal

```bash
python skills/blender-core/scripts/run_in_blender.py --blend wall.blend --tool decal -- --target Wall --at 0 -0.1 1.5 --image //decals/label.png --size 0.4 --rotation 5 --save labeled.blend
```

`--at` is a world-space point near the target surface. Width sets the decal size and the image supplies the aspect ratio. The plane aligns to the nearest surface normal and uses a projected Shrinkwrap. Inspect the returned `decal`, `gap_min_m` and `gap_max_m`, especially around convex edges. If corners lift, split the label or reduce its footprint. Keep a small positive clearance and check the result from grazing angles.

## Prepare a transferable finish

Inspect the result in neutral lighting and a close reflection. For a game export use `blender-texture-baking` to flatten procedural channels and `blender-pbr-materials` to wire the new maps. Separate mesh decals need their own export selection or projection into the texture. Verify the target's alpha handling and draw calls.

Load [trim sheets, tiling and painting](references/trims-tiling-painting.md) for UV strips, vertex-color blends, paint brushes or direct pixel edits.
