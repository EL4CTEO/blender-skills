# Changelog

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
