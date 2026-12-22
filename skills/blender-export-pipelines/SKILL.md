---
name: blender-export-pipelines
description: Export assets to Unity, Unreal, Roblox, Godot or the web in FBX, glTF/GLB and USD. Choose axes, clips and scale. Re-import the delivery to compare dimensions, UVs, materials, skin, morph targets and animated vertex positions. Diagnose broken deformation or round-trip losses.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.2"
---

# Export and verify a delivery

Identify the receiving application, importer, format, intended unit, pivot, clip policy and exact object scope. Inspect a representative import before converting a library. Use `blender-pipeline-automation` for folders of separate inputs.

If you already have the delivery, go directly to [re-import checks and motion comparison](references/verify-delivery.md). Keep the file under test intact. Use a disposable background process because `check_export` replaces its scene during import.

## Select the destination

| Target | Preset | Details |
|---|---|---|
| Roblox | `roblox` for FBX, `roblox_gltf` for GLB | [MeshParts, avatars, accessories and cages](references/roblox.md) |
| Unity | `unity` for static or `unity_skeletal` for skinned FBX | [Axis conversion, humanoid rigs and mask maps](references/unity.md) |
| Unreal | `unreal` or `unreal_skeletal` for FBX | [Collision, sockets, skeleton and normals](references/unreal.md) |
| Godot and web | `godot`, `web` or `gltf` for GLB | [Import hints, extensions and compression](references/godot-web.md) |
| Scene interchange | `usd` with .usd, .usda, .usdc or .usdz | Check the receiving application's shader, curve and animation support. |

## Scope the export

```bash
python skills/blender-core/scripts/run_in_blender.py --blend delivery.blend --tool export_asset -- --preset godot --objects SM_Crate --out //export/Crate.glb
python skills/blender-core/scripts/run_in_blender.py --blend delivery.blend --tool export_asset -- --preset unity --objects Desk Chair --batch --out //export/
python skills/blender-core/scripts/run_in_blender.py --blend baked.blend --tool export_asset -- --preset unreal_skeletal --objects GameRig --out //export/Hero.fbx
```

- Choose `--objects` or `--collection`. Named objects can include mesh, armature and empty descendants. A mesh's armature parent may be added. Check independent skins that are bound only by modifiers. Collections include nested contents. Inspect the resolved set for construction helpers.
- Named hidden LODs are temporarily revealed. Excluded collections and objects outside the active view layer may be omitted. Read `warnings` and each `files[].objects` entry. Selection is the requested exporter input, not a parsed inventory.
- `--batch` exports a file per root, temporarily moving each root to the origin. Compare world pivots after import. A scene arranged in world space may need one combined export instead.
- Keep export geometry separate from the editable source. Confirm triangle diagonals match the normal bake, materials use supported image chains, and transforms are consistent with the unit settings. Test a known-length edge after import. Avoid applying transforms to animated hierarchies.

## Preserve animation and material data

Inspect `rig_check` before exporting a character. Bake constrained motion, inspect the target slot and choose explicit clip ranges. The FBX presets default to active animation with all-actions and NLA strip export off. An armature with several clips needs an explicit take policy. `--no-anim` is appropriate for a static delivery. Avoid `bake_space_transform` on rigs.

The glTF presets use ACTIONS. Other rigs in the file can cause the exporter to restrict selection to active and NLA-backed actions. Inspect `summary.animation_names` and `skins`. Morph targets and topology-changing modifiers need a round trip, particularly on a skinned head.

The web preset requests mesh compression and WebP. Confirm that your loader has the decoders. Use plain `gltf` first when diagnosing a missing mesh. For Blender 5.3 the optional compressed-image controls are `export_image_add_compressed_images`, `export_compressed_images_type` and `export_compressed_images_fallback`. Check the installed operator before adding `--set key=value` overrides.

## Verify the artifact

```bash
python skills/blender-core/scripts/run_in_blender.py --blend delivery.blend --tool check_export --require-pass -- --file //export/Crate.glb --source-objects SM_Crate --require materials uv
```

Read the exact file path, byte count and GLB summary, then compare the independently imported asset. Inspect missing files, extents, orientation, materials, UVs and required clips. A Blender re-import shows what that importer could reconstruct. Verify engine-specific results such as collisions, root motion and texture channels in the destination when it is available.

- Use `--source-objects` for an unchanged mesh. For an optimized LOD, compare the target `--dimensions`, `--center`, `--max-tris` and `--max-materials` instead. Matching dimensions alone can hide a shifted object.
- `--require uv materials` checks presence and face assignments. Use `uv01` for an active UV set inside one tile with no collapsed triangles. Inspect seams and texture placement separately.
- For animation, use [sampled poses](references/verify-delivery.md#compare-motion). Include joint bends and facial expressions. A passing rest pose can conceal swapped weights.
