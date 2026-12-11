# Blender Agent Skills

These Agent Skills support Blender 5.2 LTS and 5.3. Prefer 5.3.1 for 5.3 projects. Start at [blender-core](skills/blender-core/SKILL.md), then open the specialist for the next decision. Load references on demand.

## Working in Blender

- Use the live bridge for an open scene with unsaved edits. Inspect scene, mode, selection, units and targets. Never reset a user's live session to get a clean context.
- For a reproducible job run `python skills/blender-core/scripts/run_in_blender.py --list`. Query the actual flags with `--tool NAME -- --help`. A saved input uses `--blend`. A clean scene uses `--empty`. The original positional script path still works.
- Prefer the documented tools and inspect their JSON results. `ok` means execution, `pass` means acceptance. Use `--require-pass` for checks. Each background process ends after one invocation. Save a working copy and pass its path to the next command.
- Finish geometry work with `blender-asset-qa` and a visual review. For exported files verify the delivery using `blender-interchange-qa`. State which render, import and target-engine checks were actually performed.

## Skills

| Skill | Use for |
|---|---|
| [`blender-core`](skills/blender-core/SKILL.md) | Discover tools, inspect the current build and route a task |
| [`blender-scene-setup`](skills/blender-scene-setup/SKILL.md) | Audit transforms, units, collections, links and libraries |
| [`blender-hardsurface-modeling`](skills/blender-hardsurface-modeling/SKILL.md) | Choose a bevel, boolean and normals stack for mechanical forms |
| [`blender-sculpting`](skills/blender-sculpting/SKILL.md) | Shape organic forms and manage multiresolution detail |
| [`blender-retopology-uv`](skills/blender-retopology-uv/SKILL.md) | Retopologize, unwrap, pack and measure texel density |
| [`blender-pbr-materials`](skills/blender-pbr-materials/SKILL.md) | Build Principled materials from texture sets and measured values |
| [`blender-texturing`](skills/blender-texturing/SKILL.md) | Add wear, grime, rust and conforming decals |
| [`blender-texture-baking`](skills/blender-texture-baking/SKILL.md) | Bake normals, AO, curvature, IDs and packed maps |
| [`blender-geometry-nodes`](skills/blender-geometry-nodes/SKILL.md) | Build and inspect procedural modifiers from JSON |
| [`blender-gaussian-splats`](skills/blender-gaussian-splats/SKILL.md) | Inspect PLY or SPZ scans and filter a copy with native 5.3 splats |
| [`blender-character-rigging`](skills/blender-character-rigging/SKILL.md) | Build Rigify rigs, bind meshes and test joint deformation |
| [`blender-facial-shapekeys`](skills/blender-facial-shapekeys/SKILL.md) | Check actual deformation of expressions, visemes and corrective keys |
| [`blender-animation`](skills/blender-animation/SKILL.md) | Retarget motion, bake actions and test loop boundaries |
| [`blender-clothing`](skills/blender-clothing/SKILL.md) | Fit clothing, transfer weights and check penetration across poses |
| [`blender-hair-grooming`](skills/blender-hair-grooming/SKILL.md) | Groom hair and fur or prepare cards for a game |
| [`blender-game-optimization`](skills/blender-game-optimization/SKILL.md) | Measure geometry and texture budgets, build and compare LODs |
| [`blender-export-pipelines`](skills/blender-export-pipelines/SKILL.md) | Choose FBX, glTF or USD settings for game engines, web and AR |
| [`blender-interchange-qa`](skills/blender-interchange-qa/SKILL.md) | Re-import the delivery and compare dimensions, morphs and animated vertices |
| [`blender-camera-framing`](skills/blender-camera-framing/SKILL.md) | Fit or audit a camera over multiple frames with asymmetric safe areas |
| [`blender-lighting-lookdev`](skills/blender-lighting-lookdev/SKILL.md) | Light a product, build an HDRI setup or make a turntable |
| [`blender-rendering`](skills/blender-rendering/SKILL.md) | Render stills and sequences with EEVEE, Cycles or Workbench |
| [`blender-compositing`](skills/blender-compositing/SKILL.md) | Inspect the effect stack, composite a plate and add a removable grade |
| [`blender-stylized-npr`](skills/blender-stylized-npr/SKILL.md) | Create cel bands, contours, ink and Grease Pencil Line Art |
| [`blender-environment-kits`](skills/blender-environment-kits/SKILL.md) | Generate terrain, scatter prototypes and test modular seams |
| [`blender-time-of-day`](skills/blender-time-of-day/SKILL.md) | Balance sky, sunlight, moonlight and volumetric fog |
| [`blender-weather-fx`](skills/blender-weather-fx/SKILL.md) | Layer precipitation, wetness, snow cover and lightning |
| [`blender-simulation`](skills/blender-simulation/SKILL.md) | Prepare rigid bodies, cloth, fluids and caches |
| [`blender-video-editing`](skills/blender-video-editing/SKILL.md) | Sequence clips and sound, or solve camera motion in a live Clip Editor |
| [`blender-addon-development`](skills/blender-addon-development/SKILL.md) | Build an extension and check registration and teardown |
| [`blender-pipeline-automation`](skills/blender-pipeline-automation/SKILL.md) | Convert or audit a folder with per-file JSON results |
| [`blender-asset-qa`](skills/blender-asset-qa/SKILL.md) | Check topology, UVs, weights, missing textures and multi-angle previews |
| [`blender-workflow-recipes`](skills/blender-workflow-recipes/SKILL.md) | Plan complete assets and shots with checks between stages |

## Working on this repo

- Edit `shared/_bpyx.py` only, then propagate it with `python tools/sync_shared.py`. Keep each specialist usable when installed independently.
- Keep SKILL.md bodies near or below 2,500 tokens and descriptions at most 400 characters. Add routing prompts and update the catalog in this file, README and blender-core. Include executable examples, meaningful verification and failure recovery.
- Verify API claims on a running Blender 5.3 build. Keep 5.2 LTS working with explicit feature checks. Track patch-specific behavior separately from API changes.
- Run `python tools/validate_skills.py --strict`, `python tools/sync_shared.py --check`, `python tools/trigger_check.py`, `python -m unittest discover -s tests/unit` and `node --test cli/blender-skills.test.js`.
- Run `python tools/run_tests.py [filter]` with `BLENDER_EXE` set for each target build. Use `BAS_SKIP_GPU=1` only without a graphics context. Include tests that fail on broken inputs, and check unrelated users, shared data and repeated runs.
- Run `python tools/smoke_agent.py` to test the packaged skills in a temporary project. This requires local Node.js, npm and Blender.
