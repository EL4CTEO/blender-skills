<p align="center">
  <img src="assets/blender-agent-skills.png" width="620" alt="Blender Agent Skills">
</p>

<p align="center"><a href="https://trendshift.io/repositories/309530" target="_blank"><img src="https://trendshift.io/api/badge/trendshift/repositories/309530/daily?language=Python" alt="EL4CTEO/blender-skills on Trendshift" style="width: 250px; height: 55px;" width="250" height="55"/></a></p>

<p align="center">
  <a href="https://github.com/EL4CTEO/blender-skills/releases"><img src="https://img.shields.io/github/v/release/EL4CTEO/blender-skills" alt="release"></a>
  <a href="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml"><img src="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.npmjs.com/package/@el4cteo/blender-skills"><img src="https://img.shields.io/npm/v/@el4cteo/blender-skills?color=cb3837&label=npm" alt="npm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/EL4CTEO/blender-skills" alt="MIT"></a>
</p>

Give your coding agent **28 Blender skills** and **45 headless tools** to build scenes, animate, render and verify exports in **Blender 5.2 LTS and 5.3**.

Each skill teaches the agent how to approach a Blender task, which tools to run and how to check the result. Work on a saved `.blend` in the background or connect a live Blender session to include unsaved edits.

[Compare renders](https://el4cteo.github.io/blender-skills/comparison/) · [Browse skills](AGENTS.md#skills) · [Installation guide](docs/install.md) · [Changelog](CHANGELOG.md)

## What can I ask for?

| Start with | Ask your agent | Review |
|---|---|---|
| An empty scene | “Make a lighthouse at blue hour. Let me change the forest density and seed.” | An editable Geometry Nodes setup and a lit preview |
| A moving product | “Leave room on the right for a headline. Check all 48 frames.” | A new camera, a saved copy and the frames closest to each edge |
| A high-poly prop | “Preserve the silhouette with at most 5,000 triangles. Export a GLB and open it again.” | The game asset, its imported triangle count, UVs and dimensions |
| A character rig | “Find the first frame where the exported elbow stops matching the source.” | A comparison of the evaluated meshes over the animation |

## Install

**Claude Code** · Run inside Claude Code.

```text
/plugin marketplace add EL4CTEO/blender-skills
/plugin install blender-agent-skills@blender-agent-skills
```

**Codex** · Run in your terminal.

```bash
codex plugin marketplace add EL4CTEO/blender-skills
codex plugin add blender-agent-skills@blender-agent-skills
```

**npm** · Install selected skills in the current project with Node.js 18+.

```bash
npx @el4cteo/blender-skills --project . --agent cursor --skills blender-core,blender-asset-qa
```

See the [installation guide](docs/install.md) for OpenCode, Gemini CLI, Copilot, Cursor, [Hermes Agent](docs/install.md#hermes-agent), manual installs and updates. The npm release can lag behind this checkout.

Choose one method and start a new session. The background runner needs Python 3.9+ and Blender. Native Gaussian splats require Blender 5.3.

## Try a sample scene

These are the original inputs. Download a scene, open your agent in the same folder and try the prompt below it.

| [Download headphones.blend](https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/examples/studio/headphones.blend) | [Download game.blend](https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/examples/studio/game.blend) |
|---|---|
| ![Animated ivory and navy headphones](examples/studio/headphones.webp) | ![A teal radio with a brass grille and tuning dial](examples/studio/game.webp) |
| Frame the animated headphones with a new 65 mm camera. Leave the right third clear for a headline. Check all 48 frames and save a copy. | Reduce the radio from 37,032 to at most 5,000 triangles. Keep the handle, knobs and grille. Reimport the GLB and report its size and material count. |

Both scenes were built in Blender 5.3.1. You can [rebuild them from source](examples/studio/fixtures.py) or open the [camera framing](skills/blender-camera-framing/SKILL.md) and [game optimization](skills/blender-game-optimization/SKILL.md) guides.

<details>
<summary>Run the headphone framing example from a checkout</summary>

From the repository root, create a camera named `Campaign` and save a separate file.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend examples/studio/headphones.blend --tool camera_frame --require-pass -- --collection Product --vertices --frames 1-48 --safe 0.055 0.085 0.625 0.915 --min-fill 0.9 --create Campaign --lens 65 --azimuth 24 --elevation 12 --activate --save campaign.blend
```

Open `campaign.blend` and scrub the shot. The safe area ends at 62.5% of the frame width, leaving at least 37.5% clear on the right. Check `pass`, `bounds` and `fill` in the JSON output.

</details>

## With vs without skills

[Compare renders from the same model and prompts](https://el4cteo.github.io/blender-skills/comparison/).

<a href="https://el4cteo.github.io/blender-skills/comparison/"><img src="docs/comparison/media/preview.jpg" alt="Concrete wall without skills on the left and with skills on the right"></a>

## Skills

| Skill | Use for |
|---|---|
| [`blender-core`](skills/blender-core/SKILL.md) | Inspect the build, run tools and plan multi-stage handoffs |
| [`blender-scene-setup`](skills/blender-scene-setup/SKILL.md) | Audit transforms, units, collections, links and libraries |
| [`blender-hardsurface-modeling`](skills/blender-hardsurface-modeling/SKILL.md) | Choose a bevel, boolean and normals stack for mechanical forms |
| [`blender-sculpting`](skills/blender-sculpting/SKILL.md) | Shape organic forms and manage multiresolution detail |
| [`blender-retopology-uv`](skills/blender-retopology-uv/SKILL.md) | Retopologize, unwrap, pack and measure texel density |
| [`blender-pbr-materials`](skills/blender-pbr-materials/SKILL.md) | Build Principled materials, paint surfaces, add wear and place decals |
| [`blender-texture-baking`](skills/blender-texture-baking/SKILL.md) | Bake normals, AO, curvature, IDs and packed maps |
| [`blender-geometry-nodes`](skills/blender-geometry-nodes/SKILL.md) | Build and inspect procedural modifiers from JSON |
| [`blender-gaussian-splats`](skills/blender-gaussian-splats/SKILL.md) | Inspect PLY or SPZ scans and filter a copy with native 5.3 splats |
| [`blender-character-rigging`](skills/blender-character-rigging/SKILL.md) | Build Rigify rigs, bind meshes and test joint deformation |
| [`blender-facial-shapekeys`](skills/blender-facial-shapekeys/SKILL.md) | Check actual deformation of expressions, visemes and corrective keys |
| [`blender-animation`](skills/blender-animation/SKILL.md) | Retarget motion, bake actions and test loop boundaries |
| [`blender-clothing`](skills/blender-clothing/SKILL.md) | Fit clothing, transfer weights and check penetration across poses |
| [`blender-hair-grooming`](skills/blender-hair-grooming/SKILL.md) | Groom hair and fur or prepare cards for a game |
| [`blender-game-optimization`](skills/blender-game-optimization/SKILL.md) | Measure geometry and texture budgets, build and compare LODs |
| [`blender-export-pipelines`](skills/blender-export-pipelines/SKILL.md) | Export FBX, GLB or USD and verify the imported mesh, skin and motion |
| [`blender-camera-framing`](skills/blender-camera-framing/SKILL.md) | Fit or audit a camera over multiple frames with asymmetric safe areas |
| [`blender-lighting-lookdev`](skills/blender-lighting-lookdev/SKILL.md) | Light a product, build an HDRI setup or make a turntable |
| [`blender-rendering`](skills/blender-rendering/SKILL.md) | Render stills and sequences with EEVEE, Cycles or Workbench |
| [`blender-compositing`](skills/blender-compositing/SKILL.md) | Inspect the effect stack, composite a plate and add a removable grade |
| [`blender-stylized-npr`](skills/blender-stylized-npr/SKILL.md) | Create cel bands, contours, ink and Grease Pencil Line Art |
| [`blender-environment-kits`](skills/blender-environment-kits/SKILL.md) | Generate terrain, scatter prototypes and test modular seams |
| [`blender-weather-fx`](skills/blender-weather-fx/SKILL.md) | Light the sky and add fog, precipitation, wet surfaces and lightning |
| [`blender-simulation`](skills/blender-simulation/SKILL.md) | Prepare rigid bodies, cloth, fluids and caches |
| [`blender-video-editing`](skills/blender-video-editing/SKILL.md) | Sequence clips and sound, or solve camera motion in a live Clip Editor |
| [`blender-addon-development`](skills/blender-addon-development/SKILL.md) | Build an extension and check registration and teardown |
| [`blender-pipeline-automation`](skills/blender-pipeline-automation/SKILL.md) | Convert or audit a folder with per-file JSON results |
| [`blender-asset-qa`](skills/blender-asset-qa/SKILL.md) | Check topology, UVs, weights, missing textures and multi-angle previews |

## Run a first check

Start with [Blender Core](skills/blender-core/SKILL.md). Run these commands from the repository root. For a project installation, replace `skills/` with `.agents/skills/` or `.claude/skills/`. Set `BLENDER_EXE` to select a specific Blender binary.

```bash
python skills/blender-core/scripts/run_in_blender.py --list
python skills/blender-core/scripts/run_in_blender.py --which
python skills/blender-core/scripts/run_in_blender.py --tool env_report -- --limit 5
python skills/blender-core/scripts/run_in_blender.py --tool qa_check -- --help
python skills/blender-core/scripts/run_in_blender.py --tool qa_check --require-pass -- --objects Cube
```

The last command checks the factory cube without editing a project. Use `--empty` for a new scene without startup objects or `--blend input.blend` for a saved scene. Each invocation starts a new process. Pass `--save` to an editing tool and use the returned `saved` path for the next step.

The runner accepts its flags before `--`. After the separator, `--help` prints the tool's actual JSON argument schema. Read both the process status and the result.

| Exit | Meaning |
|---|---|
| 0 | The command ran. Read `pass` for checks without `--require-pass`. |
| 1 | The script or Blender failed, or a required result was missing. |
| 2 | The runner could not resolve the request or start Blender. |
| 3 | `--require-pass` was set and the final record did not have `pass=true`. |

## Check an animated delivery

Suppose `character.blend` contains a mesh called `Body` and the matching GLB has one clip spanning frames 1–25. Start on a matching pose and keep vertex order stable within each scene.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend character.blend --tool check_export --require-pass -- --file //character.glb --source-objects Body --require skin animation --frames 1-25 --track-vertices --position-tol 0.0001
```

In a test scene, swapping joint assignments passed a rest-pose check. Sampling the motion caught the error on **23 of 25 frames**. Read `positions.worst_frame` and `positions.max_error_m` to decide which pose to inspect. For coincident source vertices, see [how the two comparison modes differ](skills/blender-export-pipelines/references/verify-delivery.md#compare-motion).

## Development

Edit the shared helper in `shared/_bpyx.py` and run `python tools/sync_shared.py` after changes. See [AGENTS.md](AGENTS.md) for the execution contract and test guidance.

```bash
python tools/sync_shared.py --check
python tools/validate_skills.py --strict
python tools/trigger_check.py
python -m unittest discover -s tests/unit
node --test cli/blender-skills.test.js
python tools/run_tests.py
python tools/smoke_agent.py
```

The routing test is a lexical regression check. The Blender suite executes real scenes and validates CLI examples against both argument parsers. The smoke test uses a local package in a temporary project and checks a saved scene, a rendered PNG and a re-imported GLB. Set `BAS_SKIP_GPU=1` on machines without a graphics context.

## Star History

<a href="https://star-history.com/#EL4CTEO/blender-skills&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=EL4CTEO/blender-skills&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=EL4CTEO/blender-skills&type=Date" />
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=EL4CTEO/blender-skills&type=Date" />
  </picture>
</a>

## Contributors

<a href="https://github.com/EL4CTEO/blender-skills/graphs/contributors"><img src="https://contrib.rocks/image?repo=EL4CTEO/blender-skills" alt="Contributors"></a>

## Sponsors

Free and open source. If it saves you time, [sponsoring](https://github.com/sponsors/EL4CTEO) keeps it maintained. Company sponsors get a logo and link here, no paid recommendations.

[MIT License](LICENSE)
