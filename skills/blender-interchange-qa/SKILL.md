---
name: blender-interchange-qa
description: Re-import a delivered GLB, FBX, USDZ or other mesh export in a clean Blender process. Compare dimensions, triangles, UVs, materials, skin, morph targets and animated vertex positions with the source or a specification. Diagnose round-trip losses or broken deformation.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Verify the delivered file

Run this after exporting geometry or when diagnosing an import complaint. `blender-asset-qa` checks the working mesh. `blender-export-pipelines` writes the file. This check reads the **actual delivery** using Blender's importer. For a character, request the skin, morphs and animation separately. One can survive while the others go missing.

## Choose a comparison

**Known specification.** The following asset should measure 0.6 × 0.5 × 0.9 meters, stay within its triangle budget and have UVs and assigned materials.

```bash
python skills/blender-core/scripts/run_in_blender.py --tool check_export --require-pass -- --file Chair.glb --dimensions 0.6 0.5 0.9 --tolerance 0.01 --max-tris 10000 --max-materials 3 --require uv materials --names Chair
```

**Same asset before and after transfer.** Supply the saved source file and the exact source meshes that should appear together in one export. Use a matched pose. For a rig, give the skinned mesh names, not the armature name.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend rig.blend --tool check_export --require-pass -- --file //export/Hero.glb --source-objects Body Shirt --frame 1 --require uv skin morphs animation
```

`check_export.py` runs **only in a disposable background process**. It measures the source if requested and then resets that process before importing. It never saves. Use a fresh invocation per delivery. Formats include GLB/glTF, FBX, USD/USDZ, OBJ, STL, PLY and Alembic with mesh content.

## Compare motion

A rig with swapped bone weights can pass a rest-pose check. Include a pose in which the joint bends and any frame with an active facial expression. Use a single take with aligned start times. For a short clip, sample every frame.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend rig.blend --tool check_export --require-pass -- --file //export/Hero.glb --source-objects Body --require skin animation --frames 1-25 --track-vertices --position-tol 0.0001
```

- `--frames` replaces `--frame`. Counts and dimensions refer to the first sample. The tool sets source fps before import. Check the resulting `fps`, `clips`, `clip_ranges` and `morph_names` before blaming skinning. The importer may choose another take or offset its keys.
- By default each frame compares the two sets of world positions in both directions. The largest nearest-vertex distance must stay within the absolute tolerance in meters. This tolerates UV splits and vertex reordering. Symmetric motion can hide a correspondence error.
- `--track-vertices` keeps the pairing from the first frame. Start at matching rest poses. Each imported vertex must have exactly one source vertex within tolerance and every source vertex must be represented. This needs stable vertex order over time in each scene. For coincident source vertices, inspect the seam and use the per-frame check with its weaker guarantee.
- Read `positions.worst_frame`, `max_error_m` and the first 20 failures. Only sampled deformations are tested. Exercise each relevant joint or morph. For long clips start with `1-240:10`. Source samples use temporary disk space of roughly 24 bytes per vertex per sample.

## Interpret the result

- `ok` means the import and measurements completed. `pass` is the acceptance decision. `--require-pass` exits 3 for a rejected check. Inspect `errors` and `imported` before changing anything.
- `--source-objects` compares summed evaluated triangle count, skinned mesh count, non-Basis morph count and world-space XYZ extents in meters. It uses exactly those meshes. Explicit `--dimensions` overrides the size target. For intentional LODs, changed topology or merged objects use a specification instead.
- Dimensions come from transformed vertices at the evaluated frame. Tolerance is relative per axis with a 0.00001 m absolute floor. For placement, `--center-tol 0.002` compares the world bounding box center against the source within 2 mm. Supply `--center X Y Z` to specify a target in meters (default tolerance 0.0001 m). Check pivot and orientation separately.
- `--max-materials` counts distinct materials assigned to imported faces. Unused slots do not consume this budget. Request `materials` as well to reject missing assignments.
- For a single texture tile, `--require uv01` checks the active UV set for finite coordinates within 0–1 and collapsed UV triangles. `imported.uv_issues` names up to 20 affected meshes. Overlaps, padding and distortion need a separate inspection. For tiled textures or UDIMs use `uv`.
- `--require uv materials` checks layer and face assignment presence across meshes. `textures` requires an imported file image. Missing external files fail the check. None of these prove the right image is wired to the right channel.
- `skin` needs an armature and a nonzero deform weight. `morphs` needs a non-Basis key. `animation` needs a keyed action. Check influence limits, weight normalization, morph response and root motion in the target application.

| Symptom | Next check |
|---|---|
| All axes differ by 100× | Compare source unit scale with exporter unit metadata and importer settings before applying any scale. |
| X and Y swap or height becomes depth | Check forward/up conversion and the reference frame. |
| Extra or missing geometry | Compare the explicit source list, export children, hidden LODs, collection visibility, modifiers and instances. |
| Rest pose passes, motion drifts | Check clip selection, frame rate, key offsets, root transforms and deform weights at the worst frame. |
| Missing skin or morph | Inspect deform groups and the Armature modifier. Check whether applying other modifiers discarded shape keys. |
| Correct Blender re-import, wrong engine result | Reproduce in the target importer and check its version, compression support, material conventions and retargeting. |

Report the checked file, counts, tolerance, actual dimensions, failed requirements and which importer was used. When only Blender was tested, leave engine acceptance open.
