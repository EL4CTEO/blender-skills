---
name: blender-scene-setup
description: Organize a Blender scene by units, naming conventions, origins and collections. Audit transforms and missing files, append or link libraries, manage overrides and build asset library catalogs.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.0"
---

# Scene setup and handoff

Inspect the file before imposing a collection scheme. Preserve the project's naming, unit convention and library boundaries. Ask for a physical reference only when scale affects the result and the file gives no reliable anchor.

## Audit without editing geometry

```bash
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool env_report -- --limit 25
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool scene_audit -- --objects Seat Frame
```

Read `units`, `issues`, `images`, `linked_libraries` and `orphans`. Object checks use explicit names or the selected/visible fallback. Images, libraries and orphan counts are file-wide. A numbered duplicate or an off-center pivot can be intentional. The audit exits Edit Mode. In a live modeling session, first account for uncommitted edits.

- A new real-world scene can start at metric scale 1. Existing unit scale changes the conversion from scene distances to meters. Changing unit settings alone does not resize geometry. Evaluate dimensions against a known feature such as a product specification or a measured doorway.
- Keep a door's origin at the hinge, modular pieces at a shared snap point, a standing character between its feet and a freestanding prop on its contact plane unless the destination requires another pivot.
- Inspect non-uniform and negative scale before beveling, simulating, rigging or baking. Applying transforms changes local coordinates, animation, distances and sometimes winding. Check parents, constraints, linked data and shape keys.

## Scope corrections

```bash
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool scene_audit -- --objects Seat Frame --fix scale --save adjusted.blend
python skills/blender-core/scripts/run_in_blender.py --blend adjusted.blend --tool scene_audit -- --objects Seat Frame
```

`--fix scale` bakes **rotation and scale** on eligible static single-user meshes. Inspect `skipped_scale`. The first report lists pre-edit findings. Reopen to check dimensions, child transforms, shading and alignment. `--fix paths` changes file-wide paths. `--fix purge` recursively discards unused data, including potentially valuable unassigned actions and materials. Reserve it for an approved cleanup on a copy.

## Organize for reuse

For a self-contained prop, partition source, export and helpers. An example layout is

```text
ASSET_Crate
├── Source       Crate_high and construction cutters
├── Delivery     SM_Crate_LOD0, SM_Crate_LOD1
├── Collision    UCX_SM_Crate_00
├── Bake         cages and matching helpers
└── Reference    scale proxy, reference planes
```

Exclude helpers from export as well as rendering. `export_asset` includes children and may temporarily reveal explicitly requested objects. Check which collection owns the actual delivery. Keep stable names across reimports. Common conventions include `SM_` for static meshes, `SK_` for skeletal meshes, `M_` for materials and `T_Crate_BC`, `_N` and `_ORM` for textures. Preserve bone side suffixes `.L` and `.R`.

For a new collection exporter, use the actual collection reference and a resolved destination. On reruns reuse its existing exporter.

```python
with bpy.context.temp_override(collection=col):
    assert bpy.ops.collection.exporter_add(name="IO_FH_gltf2") == {"FINISHED"}
    ex = col.exporters[-1]
    ex.export_properties.filepath = bpy.path.abspath("//export/Crate.glb")
    assert bpy.ops.collection.exporter_export(index=len(col.exporters) - 1) == {"FINISHED"}
```

## Libraries and dependencies

- Append for an independent local copy. Link for source updates. Use a library override for editable poses and permitted properties. See `blender-core/references/bpy-patterns.md` for loading examples.
- Resolve linked image paths with `bpy.path.abspath(image.filepath, library=image.library)`. Check tiled images, sequences, external caches and missing libraries separately. Packing images alone does not guarantee portability.
- Use `ob.asset_mark()` and `ob.asset_generate_preview()` for an asset. Set the description, license, author, tags and catalog UUID on `ob.asset_data`. Preserve existing UUIDs in `blender_assets.cats.txt` at the library root. Its catalog records use `UUID:Path/Sub:Simple Name`.
- Register a library in preferences only when requested. A file handoff can include its catalog without changing the recipient's preferences.

Reopen from a clean session and check the intended scene, active camera or asset collection, linked paths and exported file. Use `blender-asset-qa` for geometry and `blender-export-pipelines` for an exported mesh.
