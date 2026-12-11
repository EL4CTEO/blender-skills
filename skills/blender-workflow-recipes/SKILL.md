---
name: blender-workflow-recipes
description: Plan complete multi-stage Blender projects such as a game-ready character from an AI generated mesh, a baked prop with LODs, a Roblox accessory, a procedural environment, or a finished product shot. Sequence specialist tools and verify handoffs.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Plan multi-stage Blender work

Use this skill when the deliverable crosses several specialties. For one operation go directly to the relevant specialist through `blender-core`. Identify the final file or shot, the target importer or camera, the constraints that can invalidate the result and which source must remain editable. Load one specialist at a time.

## Hand off a real file

Each headless call uses its own process. Save a distinct checkpoint after editing, read the returned `saved` path, then use that file as the next input. In a live scene, save a copy before irreversible changes. Record any untested requirement explicitly.

For example, this sequence assumes a static unwrapped mesh named `Chair` with assigned materials. The 10,000 triangle budget is illustrative. Use the actual target budget.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend chair.blend --tool env_report -- --match "Chair*" --limit 12
python skills/blender-core/scripts/run_in_blender.py --blend chair.blend --tool qa_check --require-pass -- --objects Chair --profile game
python skills/blender-core/scripts/run_in_blender.py --blend chair.blend --tool export_asset -- --objects Chair --preset gltf --out //Chair.glb
python skills/blender-core/scripts/run_in_blender.py --blend chair.blend --tool check_export --require-pass -- --file //Chair.glb --source-objects Chair --require uv materials --max-tris 10000
```

Read `ok`, `pass`, warnings and skipped checks. Resolve failed requirements at the earliest affected checkpoint. Review the actual render or imported asset. A passing count cannot show shading seams or an inverted normal map.

## Decide the next step from evidence

### Downloaded or generated asset

1. Preserve an untouched source. Inspect scene units, dependencies, evaluated geometry and material assignments. Route SPZ or Gaussian PLY captures through `blender-gaussian-splats`. A point capture and a triangle mesh have different delivery paths.
2. Use `blender-asset-qa` for multiple views and measured defects. Distinguish intentional shells, separate parts, transparent cards and mirrored UVs from faults. Protect rigs, shape keys and valid texture coordinates.
3. For an acceptable silhouette and usable topology, repair only documented issues. For an unusable surface, rebuild with `blender-retopology-uv` and transfer detail. Compare silhouette and texture alignment against the source before discarding anything.

### Static game prop, web or AR asset

- Establish dimensions and pivot with `blender-scene-setup`. Block the main silhouette and joinery in `blender-hardsurface-modeling`. Check bevel width and shading under a grazing light.
- For a mid-poly prop keep intentional bevel geometry. For a detailed high-poly source, freeze the low mesh's UVs, normals and triangulation before `blender-texture-baking`. Check projection misses, seams and tangent convention. Changes to the low mesh can invalidate a bake.
- Build the intended channels with `blender-pbr-materials`. Add localized wear in `blender-texturing` only where use supports it. Measure texture memory and each LOD at its intended screen size with `blender-game-optimization`.
- Choose the format in `blender-export-pipelines`. Compare the delivered file against the correct LOD. Test dimensions, alpha, material channels and loading behavior in the target viewer when available.

### Animated character or wearable

- Fit deformation loops before rigging. In `blender-character-rigging` test shoulders, wrists, hips and knees at motion extremes. Keep the control rig separate from the exported skeleton.
- Finalize vertex order before `blender-facial-shapekeys`. Use `blender-clothing` and `blender-hair-grooming` on the posed character. Check combined expressions and garments at contact frames.
- In `blender-animation` check planted feet, loop boundaries, root travel and the active take. Export one diagnostic clip before the full set. Re-import with `check_export --frames` across a rest pose, joint bend and facial expression. Compare active take, rate and root position before changing weights.
- For Roblox, choose rigid accessory, layered item or avatar first. Validate the appropriate attachment, cage, naming and body requirements in `blender-export-pipelines`. Include Studio validation status in the handoff.

### Product shot or environment sequence

Set camera aspect and shot length first. For modular scenery check a paired seam and one scatter patch with `blender-environment-kits`. For product animation use `blender-lighting-lookdev`. Check framing across motion with `blender-camera-framing`.

Render a baseline before changing sky, fog or weather. Review a peak effect frame and a quiet frame. Check transparency and the effect order with `blender-compositing`. Render a recoverable sequence through `blender-rendering`. Decode the beginning, cut points and end of any `blender-video-editing` output. Report actual frame range, rate, resolution and file locations.
