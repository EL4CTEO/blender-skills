# Script test coverage map

This page maps shipped Python modules to tests that currently exercise them. It is a navigation aid for contributors, not a coverage percentage or a claim that every branch is tested. A module appearing in a test means the test calls or imports it; read the test to see which behavior and conditions are actually checked.

## Current test setup

- `tests/run_all.py` discovers `tests/test_*.py` and runs each `test_*` function in a fresh empty Blender scene. `tools/run_tests.py` launches that suite in background Blender.
- `tests/run_all.py` discovers test functions from `tests/test_*.py`; use its output as the current count instead of maintaining a duplicate number here. CI runs the suite against Blender **5.2.3** and **5.3.0**.
- CI sets `BAS_SKIP_GPU=1`. Five tests guarded by `requires_gpu()` are skipped in that CI environment; those tests can run locally where the needed render/window context is available.
- `tests/unit/test_run_in_blender.py` runs with host Python and mocks platform/path discovery. It covers the runner's WSL and path handling without launching Blender.
- `tests/test_core.py` also executes selected Python examples from references. These snippet checks are useful documentation checks, but are not counted as direct coverage of a skill script unless the test loads that script.

## Skill script map

| Skill | Script modules | Tests that call them |
|---|---|---|
| `blender-animation` | `bake_action`, `loop_check`, `retarget` | `tests/test_animation.py` |
| `blender-asset-qa` | `qa_check` | `tests/test_qa.py`, `tests/test_texturing.py` |
| `blender-asset-qa` | `review_shots` | `tests/test_qa.py` — GPU-gated; skipped in CI with `BAS_SKIP_GPU=1` |
| `blender-character-rigging` | `bind_mesh`, `rig_check`, `rigify_build`, `stress_poses` | `tests/test_rigging.py` |
| `blender-clothing` | `garment` | `tests/test_clothing.py` |
| `blender-core` | `env_report` | `tests/test_core.py` |
| `blender-core` | `run_in_blender` | `tests/test_core.py`, `tests/unit/test_run_in_blender.py` |
| `blender-environment-kits` | `kit_check`, `scatter`, `terrain` | `tests/test_environment.py` |
| `blender-export-pipelines` | `export_asset` | `tests/test_export.py`, `tests/test_animation.py` |
| `blender-facial-shapekeys` | `shapekeys` | `tests/test_facial.py` |
| `blender-game-optimization` | `make_lods`, `mesh_stats` | `tests/test_optimization.py` |
| `blender-geometry-nodes` | `gn_builder` | `tests/test_geonodes.py` |
| `blender-hair-grooming` | `groom` | `tests/test_hair.py` |
| `blender-hardsurface-modeling` | `apply_stack` | `tests/test_modeling.py` |
| `blender-lighting-lookdev` | `turntable` | `tests/test_rendering.py` — GPU-gated; skipped in CI with `BAS_SKIP_GPU=1` |
| `blender-pbr-materials` | `build_pbr_material` | `tests/test_materials.py` |
| `blender-pipeline-automation` | `batch_process` | `tests/test_pipeline.py` — conversion/report/sharding and refusal of live processing without `allow_live=True` |
| `blender-rendering` | `render_batch` | `tests/test_rendering.py` — GPU-gated; skipped in CI with `BAS_SKIP_GPU=1` |
| `blender-retopology-uv` | `auto_retopo`, `texel_density`, `uv_pack` | `tests/test_retopo_uv.py` |
| `blender-scene-setup` | `scene_audit` | `tests/test_scene.py` |
| `blender-sculpting` | `sculpt_ops` | `tests/test_sculpt.py` |
| `blender-simulation` | `sim_setup` | `tests/test_simulation.py` |
| `blender-stylized-npr` | `toon_setup` | `tests/test_npr.py` |
| `blender-texture-baking` | `bake_maps` | `tests/test_baking.py`, `tests/test_texturing.py` |
| `blender-texturing` | `decal`, `smart_material` | `tests/test_texturing.py` |
| `blender-time-of-day` | `scene_mood` | `tests/test_atmosphere.py`, `tests/test_weather.py` |
| `blender-video-editing` | `track_camera` | `tests/test_video.py` — GPU/window-gated; skipped in CI with `BAS_SKIP_GPU=1` |
| `blender-video-editing` | `vse_edit` | `tests/test_video.py` |
| `blender-weather-fx` | `lightning`, `precipitation`, `surface_weather` | `tests/test_weather.py` |

`blender-workflow-recipes` and `blender-addon-development` currently ship no `scripts/*.py` modules. Their documentation and examples may be covered elsewhere, but they do not have a direct script-to-test mapping in this table.

## Core helper modules

| Module | Current evidence |
|---|---|
| `blender_env` (`skills/blender-core/scripts/blender_env.py`) | Imported and exercised by `tests/unit/test_run_in_blender.py` through `run_in_blender`'s helper calls, with platform and `wslpath` behavior mocked. |
| `paths` (`skills/blender-core/scripts/paths.py`) | Its exported path-conversion and MSYS-unmangling functions are exercised through `run_in_blender` in `tests/unit/test_run_in_blender.py` and `tests/test_core.py`; the helper module itself is not imported directly by a test. |

The `_bpyx.py` and `_proto.py` files under skill script directories are synchronized copies of `shared/` sources. Their consistency is checked by `tools/validate_skills.py` and `tools/sync_shared.py --check`; those checks do not replace behavior tests for the shared helpers.

## How to use this map

When changing a script, first read the listed test and check whether it covers the changed behavior, not just whether it imports the module. Add or extend a focused test when behavior changes. If a test requires a GPU, UI window, add-on, or optional Blender extension, make that requirement explicit and preserve a useful non-GPU test for the remaining behavior where possible.

Keep this map updated when adding or renaming scripts or moving test cases. The repository validator requires each operation script with a top-level `run()` to be referenced by a test through `skill_module()`. That check catches missing test links; it does **not** prove that the test covers meaningful behavior, exercises all branches, or runs in the default CI environment.
