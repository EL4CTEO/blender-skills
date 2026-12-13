---
name: blender-core
description: Run bpy in Blender 5.2 LTS or 5.3 through live MCP or a headless CLI. Inspect a .blend, find installed tools, resolve context and API errors, or route a Blender task to a specialist.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Blender for agents

Supports Blender 5.2 LTS and 5.3. Prefer 5.3.1 for work in the 5.3 series. [Patch guidance](references/api-changes-5x.md#blender-531) covers differences from 5.3.0. Choose one execution path and load only the specialist relevant to the next decision.

## Establish the target

- **Open scene with unsaved edits** — use the available Blender bridge. Confirm scene, frame, mode and exact object names before edits. A background process sees only the last saved file. Never reset a user's live scene to obtain a clean context.
- **File or reproducible job** — from a checkout, use the commands below. In an installation, substitute the actual path of [run_in_blender.py](scripts/run_in_blender.py) from this skill. No MCP dependency. Host Python 3.9+ starts Blender's bundled Python. `BLENDER_EXE` selects an executable, `--which` prints the resolved path.

```bash
python skills/blender-core/scripts/run_in_blender.py --list
python skills/blender-core/scripts/run_in_blender.py --blend input.blend --tool env_report -- --limit 20
python skills/blender-core/scripts/run_in_blender.py --tool qa_check -- --help
```

`--list` reports installed headless tools. For a partial install, use a sibling tool if present or run the equivalent bpy operation directly. `-- --help` returns JSON options from the real parser, including `choices`, `nargs`, Python keyword `dest` and the value a switch `sets`. `env_report` includes the build, scene, camera, full-frame render size after scaling, pixel aspect, effective fps and units. Filter large inventories with `--match "Hero*" --limit 10`.

## Route by deliverable

| Work | Skill | Entry points |
|---|---|---|
| Scene units, paths, libraries | `blender-scene-setup` | `scene_audit` |
| Mechanical forms, shading | `blender-hardsurface-modeling` | `apply_stack` |
| Organic detail | `blender-sculpting` | `sculpt_ops` |
| Topology and UVs | `blender-retopology-uv` | `auto_retopo`, `uv_pack`, `texel_density` |
| Principled texture sets | `blender-pbr-materials` | `build_pbr_material` |
| Wear, painting, stickers | `blender-texturing` | `smart_material`, `decal` |
| Transfer detail to maps | `blender-texture-baking` | `bake_maps` |
| Procedural node trees | `blender-geometry-nodes` | `gn_builder` |
| PLY/SPZ captures | `blender-gaussian-splats` | `splat` |
| Armatures and weights | `blender-character-rigging` | `rigify_build`, `bind_mesh`, `stress_poses`, `rig_check` |
| Facial rigs and morphs | `blender-facial-shapekeys` | `shapekeys` |
| Clips, mocap and cycles | `blender-animation` | `retarget`, `bake_action`, `loop_check` |
| Garments and penetration | `blender-clothing` | `garment` |
| Curves, fur, cards | `blender-hair-grooming` | `groom` |
| Budgets and LODs | `blender-game-optimization` | `mesh_stats`, `make_lods` |
| Engine formats | `blender-export-pipelines` | `export_asset` |
| Re-import and compare | `blender-interchange-qa` | `check_export` |
| Sampling, color and files | `blender-rendering` | `render_batch` |
| Camera crop and motion | `blender-camera-framing` | `camera_frame` |
| Studio light, HDRI, orbit | `blender-lighting-lookdev` | `turntable` |
| Plates, grade, bloom | `blender-compositing` | `composite` |
| Cel shading and outlines | `blender-stylized-npr` | `toon_setup` |
| Terrain and modular kits | `blender-environment-kits` | `terrain`, `scatter`, `kit_check` |
| Sequencing and tracking | `blender-video-editing` | `vse_edit`, `track_camera` (live only) |
| Sun, night and fog | `blender-time-of-day` | `scene_mood` |
| Precipitation and wetness | `blender-weather-fx` | `precipitation`, `surface_weather`, `lightning` |
| Physics and caches | `blender-simulation` | `sim_setup` |
| Operators and panels | `blender-addon-development` | `check_addon`, extension template |
| Folders and conversion | `blender-pipeline-automation` | `batch_process`, `license_audit` |
| Mesh checks and images | `blender-asset-qa` | `qa_check`, `review_shots`, `font_coverage` |
| Multi-stage jobs | `blender-workflow-recipes` | stage selection and handoffs |

## Run and check each handoff

```bash
python skills/blender-core/scripts/run_in_blender.py --blend input.blend --tool uv_pack -- --objects Chair --method smart --save mapped.blend
python skills/blender-core/scripts/run_in_blender.py --blend mapped.blend --tool qa_check --require-pass -- --objects Chair --profile game
```

1. Runner arguments precede `--`. Script arguments follow it. The original positional script path still works in place of `--tool NAME`. For a new asset use `--empty` to omit the factory cube, camera and light. For an existing file use `--blend`. Use exact targets. Many tools fall back to selected objects, then visible objects. Check shared data, linked libraries, rigs and existing animation before applying transforms or editing a shared material.
2. Each process exits after one job. Where supported, `--save` writes a working copy. Feed its returned `saved` path to the next invocation. File-producing tools usually use `--out`. A path beginning with `//` resolves beside the **input** blend. Use an absolute output path for an unsaved scene.
3. Read the exit status and JSON. `ok` reports execution. `pass` reports a check. `--require-pass` exits 3 unless the last result has `pass=true`. Read warnings, skipped work and domain fields such as `loops` or `solved`. For a failure, resolve the reported name, context or option before retrying.
4. For geometry, run `qa_check` and inspect the target from several angles using a viewport tool or the actual `review_shots` PNG. For deliveries, reopen the saved scene, import the export or decode rendered frames. Give measured results, paths and any checks still outstanding. Preserve the source when fixing issues.

## Live calls and custom code

```python
import sys
scripts = r"<installed skills>/blender-asset-qa/scripts"
if scripts not in sys.path:
    sys.path.insert(0, scripts)
import qa_check
print(qa_check.run(objects=["Chair"], profile="game"))
```

Re-import in each bridge call. Keep calls small and check the returned state. `run()` edits the current session where applicable. Saving is separate. Use `bpy.ops.wm.save_as_mainfile(filepath=absolute_path, copy=True)` for a checkpoint. `batch_process` and `check_export` use disposable background processes because they replace the open file.

Prefer data APIs. In Edit Mode use `bmesh.from_edit_mesh` and `bmesh.update_edit_mesh`. For operators check `poll()`, context and `{'FINISHED'}`. After evaluation or ID removal, reacquire references. Use node types and enabled sockets instead of localized display names. Check scene unit scale before assuming meters.

For WSL and Git Bash, the runner translates known path flags. Nested JSON values and raw expressions still need Blender-visible paths. Use `--user-prefs` only when user preferences or additional add-ons are part of the task.

- [Working bpy examples](references/bpy-patterns.md) cover context overrides, evaluated meshes, arrays, actions, links and handlers.
- [API migration](references/api-changes-5x.md) covers version-sensitive properties and replacements.
