# Changelog

## [2.1.4] - 2026-12-30

### Installers

- Installing or uninstalling into a skills folder linked to the checkout leaves it unchanged. It used to delete the source skills (#64).
- A failed PowerShell update keeps the previously installed skill (#68).

### Tools

- `vse_edit` imports numbered frames from a folder in numeric order (#70).
- `env_report` skips GPU device enumeration when `BAS_SKIP_GPU=1`, which avoids a native crash on some headless machines (#67).
- The `qa_check` unused material slot warning says it covers source faces only (#66).

## [2.1.3] - 2026-12-26

### Runner and installers

- User installs honor `CLAUDE_CONFIG_DIR` and `XDG_CONFIG_HOME` (#62).
- An invalid `BLENDER_EXE` is an error. The runner used to pick another Blender without saying so. An unknown tool name now suggests close matches.
- `--help` omits redundant keyword names and empty defaults, which saves agents tokens on every tool lookup.

### Animation and rigging

- `bake_action` keeps constraints until every clip of a self-bake is done, stops one clip from leaking its pose into the next, and keeps the hips on their path when the root also turns.
- `loop_check` measures in world space, so scaled and Y-up rigs get correct distances and ground travel.
- `retarget` replaces its own earlier clip on a repeated run.
- `rig_check` detects quaternion rotation and pairs `_l`/`_r` names correctly. `bind_mesh` refuses hidden meshes before removing their old binding. The game skeleton no longer gets two roots.
- `shapekeys --mirror` reports vertices that have no partner across X=0.

### Modeling, UVs and QA

- `uv_pack --method lightmap` adds a lightmap UV set and keeps the authored UVs.
- Bevel width, voxel size and texel density stay correct on scaled, parented and mirrored objects. `kit_check --fix` and garment shells keep normals outward on mirrored ones.
- Meshes disabled in the viewport are measured with their modifiers. `qa_check` finds missing textures inside node groups.

### Materials, rendering and effects

- `bake_maps` restores materials and settings reliably and uses stable file names. Repeated `build_pbr_material` runs no longer pile up copies.
- `render_batch --cameras` wins over cameras bound to timeline markers, and transparent EXR keeps its alpha.
- `turntable` frames the children of an empty. `vse_edit` warns when a clip and the edit have different frame rates.
- Snow settles along world up on rotated and scaled objects. Repeated lightning runs replace the sky flash. `scene_mood --time` wins over the sun angle of the mood. Rain covers the view of an orthographic camera.
- `toon_setup` skips the outline on meshes without a material, and `--remove` restores the original look.

### Export and batches

- `export_asset` writes the extension of the chosen format, includes curves in FBX and handles parented origins. `batch_process` accepts file names with brackets.

### Development

- `tools/run_tests.py --jobs N` runs test files in parallel Blender processes.

Thanks to xfurqan0 for #62.

## [2.1.2] - 2026-12-22

### Tools

- `batch_process --op convert --set` accepts numbers. Integer and decimal exporter options such as `export_image_quality=85` used to fail on every file (#58).
- `rig_check` names the problem when `--armature` is missing or not an armature, or when `--meshes` holds something else than a mesh, instead of stopping on an internal error (#59).

Thanks to tannn86 for #58 and #59.

## [2.1.1] - 2026-12-16

### Runner and installers

- The runner picks the newest Blender patch release, reads the version from the Blender folder name, finds two more Windows install locations and rejects an empty `--blend` or `--expr` (#51).
- `install.sh` and `install.ps1` accept the same agent and skill lists as the npm CLI, including `--agent auto`. An explicit `--scope` now wins over `--project` (#49).

### Tools

- `export_asset` refuses `--set` values that turn off selection-only export. They wrote the whole scene while reporting only the chosen objects (#55).
- `bake_action`, `loop_check` and `retarget` name the missing object in their error (#54).

### Guidance

- Rendering covers what to do without a usable GPU: estimate from one frame and get approval before an off-machine render (#56).

Thanks to sandikodev for #49, #51, #52, #54 and #55, and to jasmylab-admin for #56.

## [2.1.0] - 2026-12-15

### Agent workflows

- Combined four related workflows into 28 skills. Core includes project recipes, PBR materials includes surface detail, weather includes sky lighting, and export includes delivery checks. All 45 headless tool names still work. See the [migration table](docs/install.md#upgrading) for renamed skills and direct script paths.
- Added an optional [Hermes Agent plugin](docs/install.md#hermes-agent) with access to the local runner, scripts and references. Thanks to DrGekoz for #40.

### Framing and delivery

- `render_batch --region` renders a detail at the intended pixel scale, reports the saved crop dimensions and restores the original render border.
- `camera_frame` can fit a nested collection, measure evaluated mesh vertices and enforce a minimum fraction of the safe area across a shot.
- `check_export` can check the world bounds center, count distinct materials assigned to faces and reject out-of-range or collapsed UVs on a single tile.
- Wire reviews avoid spikes on acute triangles (#38 by dennev) and account for parent scale. Mesh checks reject mixed or excluded targets instead of reporting a partial success.

### Comparisons

- [Compare six tasks with Sonnet 5.5](https://el4cteo.github.io/blender-skills/comparison/) using image sliders, synchronized playback, full prompts and measurements from the saved scenes.
- Added two editable [source scenes](examples/studio) for framing an animated product and optimizing a radio for export.

## [2.0.0] - 2026-12-12

### Agent workflows

- Reworked all 32 skill guides with task-specific examples, checks and recovery steps. Added Codex interface metadata and starter prompts for each skill.
- Added four specialists for camera framing, compositor effects, Gaussian splats and interchange QA. Added a packaged extension checker with an optional registration test.
- The runner discovers 45 installed background tools by name. Use `--list` for the catalog, `--tool NAME -- --help` for a JSON schema, and `--empty` to start without the factory objects.
- Re-import checks compare geometry and animation in a fresh process. For stable topology, `--frames` with `--track-vertices` measures deformation across a clip while allowing splits at UV seams.

### Upgrading from 1.x

- Update installed specialists and the core together. Existing positional script paths remain valid. An explicitly empty `--objects` list is rejected and `--save` requires a `.blend` path.
- Scripts that fail, return `ok=false` or produce no marked result now cause a nonzero runner exit. Add `--require-pass` to enforce acceptance checks. Exit 3 means the final result lacked `pass=true`. Batch tools stream per-file JSON followed by a summary.
- Run `batch_process` and `check_export` in background processes. Both replace the open file. Batch output collisions and input overwrites are rejected.
- Several generators now recognize their own output by recorded ownership. If an older object occupies the requested name, inspect it and choose a fresh name. Remove stacked material effects in reverse order. Mesh and material edits may make local copies to protect other users.

### Blender compatibility

- Verified locally on Blender 5.2.5 LTS, 5.3.0 and 5.3.1. Native Gaussian splat import requires 5.3. The scanner can inspect file headers on 5.2.
- Added a regression test for Geometry Nodes Image Texture color sampling. Recheck sRGB graphs created on 5.3.0 after upgrading to 5.3.1. See [the measured values](skills/blender-core/references/api-changes-5x.md#blender-531).
- Improved render output checks, texture baking, animation handoffs, asset budgets, unit conversions, shared-data protection and repeatable edits. CI now covers four Blender builds and a temporary project installed from the npm archive.

## [1.4.3] - 2026-12-07
- Marketplace: claude.ai no longer rejects the plugin with "1 plugin failed validation". It refuses a plugin that has a `bin/` folder, so the npm CLI moved to `cli/` (the `blender-skills` command is unchanged) (#26).
- `export_asset`: hidden, viewport-disabled, render-disabled or unselectable objects you list (for example the LODs `make_lods` hides) are revealed for the export and restored after, instead of silently dropping out of the file. `objects` in the report now lists what was really written, and objects outside the active view layer are reported in `warnings` (#27, thanks @jaredt1564).
- `smart_material`: no more `KeyError: 'Result_Color'` when a Mix node drives Base Color; the original links are restored by socket identifier (#27).
- `bake_maps`: AO and thickness hide every object outside the bake set (collision proxies, props, ground) so they cannot occlude; the all-black AO is gone, and ignored objects are listed in `ao_ignored_objects`. With `--high`, curvature is baked from the high mesh's Pointiness, which removes the false edges along UV seams; a high mesh too coarse for Pointiness falls back to the normal-derived map with a warning (#27).
- `mesh_stats`: LOD1+ and collision meshes are listed with a `role` but no longer inflate `total_tris`, `draw_calls_est` or materials; `--include-extras` restores the old count (#27).
- `make_lods`: `--mode planar` (Decimate dissolve, hard-surface) and `--mode unsubdiv`, with `--angles`. `review_shots --mode material` shows image textures when the materials have them (#27).

## [1.4.2] - 2026-12-04
- The Blender runner converts more file arguments for WSL, including texture lists, batch inputs, and inline `--flag=value` paths. Invalid runner arguments show usage, and Blender starts with factory preferences before opening an input file.
- The npm, Bash, and PowerShell installers validate selections before writing to the target. Uninstall counts actual removals. The npm installer restores the previous skill if a replacement fails.
- The documented `./install/install.sh` command works directly from a fresh clone, and npm packages exclude Python bytecode and installer tests.
- Batch conversion rejects outputs that would overwrite an input or collide across shards, reports failed loads, and gives clearer errors for empty inputs and invalid shards.
- Added Windows installer smoke checks and regression tests for WSL paths, installer rollback, and batch conversion collisions.

## [1.4.1] - 2026-12-03
- `run_in_blender`: finds a Windows Blender from WSL2, converts WSL paths for `blender.exe`; `BLENDER_EXE` still overrides (#22, thanks @sandikodev).
- npm installer: `--agent auto` detects the agent in use (#22).

## [1.4.0] - 2026-12-01
- npm: `npx @el4cteo/blender-skills` installs the skills for Claude Code, Codex, OpenCode, Gemini CLI, Copilot and Cursor (`--agent`, `--project`, `--skills`, `uninstall`, `list`).

## [1.3.5] - 2026-12-01
- Codex: installable via marketplace (#21, thanks @GamerDubz).
- `run_in_blender`: undoes Git Bash path rewriting; `MSYS_NO_PATHCONV` and `cygpath` no longer needed (#20, thanks @sabotdrill).

## [1.3.4] - 2026-11-27
- `review_shots`: no longer crashes on Blender 4.2 with `'ImageFormatSettings' object has no attribute 'media_type'` (#16, thanks @1915rising).

## [1.3.3] - 2026-11-21
- `bind_mesh`: rigs a few mm or km tall (unit-mismatched imports) got rigid single-bone weights; now bound at human size and restored.
- `export_asset`: static props no longer get an empty animation take in FBX.
- `qa_check`: mirrored (negative-scale) objects no longer reported inside out; meshes with no faces are flagged.
- `apply_stack --apply`: works on multi-user meshes; skips (instead of crashing) meshes with shape keys.
- `auto_retopo`: decimate/planar no longer crash on meshes with shape keys (dropped on the low copy).
- `toon_setup --remove`: no leftover empty material slot.
- Clearer errors: `turntable` with nothing to frame, `shapekeys` missing key, `stress_poses` with no recognised bones.

## [1.3.2] - 2026-11-17
- `rig_check`: no longer crashes with `slice steps not supported` on skinned meshes with 4000+ vertices (#11, thanks @JairAgu).

## [1.3.1] - 2026-11-14
- Fixes from end-to-end prop and rigged-character runs (#8, thanks @Sebiria): `loop_check` no longer flags smooth reversals as hitches (now reports `kink`/`dip`), glTF export drops other rigs' actions, `rig_check` ignores muted constraints and maps Rigify bones to Unity Humanoid correctly, PBR presets set the viewport color, Git Bash path note.
- Retopo: Quadriflow voxel-remeshes first again (≈4x faster on dense meshes) and retries on the source mesh only if that fails.
- `review_shots`: 1–3 views fit on one row; unused grid cells use the background instead of white.
- `uv_pack`: warns when `seams`/`min_stretch` runs on a mesh with no seams.

## [1.3.0] - 2026-11-13
- Blender 5.3 support (5.2 LTS still works). All 69 tests pass on 5.3.0; CI tests both 5.2.3 and 5.3.0.
- Core: 5.3 migration table (compositor effects stack, glTF compressed-image options, VSE `RIPPLE`, LoopTools ops, Gaussian-splat point clouds, rotation-mode conversion).
- Export: KTX2 textures from Blender via the `web` preset (`--set export_compressed_images_type=KTX2`), plus the new glTF options and collection centers.
- Notes for 5.3 in rendering, time of day (sky table re-checked, sun disc now emits light), geometry nodes, rigging, modeling, retopo, video, animation, PBR, add-ons and pipeline.

## [1.2.0] - 2026-10-30
- New skills: `blender-texturing` (wear/grime/dust, decals), `blender-stylized-npr` (toon shading, outlines), `blender-hair-grooming` (hair, fur, hair cards), `blender-environment-kits` (terrain, scatter, modular kits), `blender-clothing` (garments, no clipping), `blender-video-editing` (VSE edits, camera tracking).
- Animation: mocap retargeting with auto bone maps (`retarget.py`), loop pop/hitch checker (`loop_check.py`).
- Asset QA: catches faces on empty material slots, missing textures, and data maps set to sRGB.
- Sculpting: proportions, hard-surface and bake-source reference.
- Fix: re-running `surface_weather.py` no longer disconnects the weather layer.
- Validator flags script names that don't exist. Verified on Blender 5.2.3.

## [1.1.0] - 2026-10-16
- New `blender-time-of-day`: sky + sun measured from Blender's sky model, night with moon/stars, fog from visibility, moods (cyberpunk, horror, underwater, desert).
- New `blender-weather-fx`: looping rain/snow/dust/embers, wet surfaces, puddles with ripples, snow cover, lightning.
- With vs without skills comparison page, README banner and icon.

## [0.1.0] - 2026-10-14
- 20 Blender 5.2 skills for AI agents (Claude Code, Codex, OpenCode, Gemini CLI, Copilot, Cursor).
- 26 tested scripts (MCP + headless): QA, baking, UV/texel density, retopo, LODs, export presets, Rigify, skinning, animation bake, GN builder, render, lookdev, simulation, batch.
- Installers for every agent, Claude Code plugin/marketplace, validator, headless test suite, CI.
