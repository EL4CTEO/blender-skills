<p align="center"><img src="assets/banner.png" width="420" alt="Blender Agent Skills"></p>

<p align="center"><strong>Blender Agent Skills 2.0.0 · 32 skills · 45 headless tools</strong><br>Blender workflows for Codex, Claude Code, OpenCode, Gemini CLI, Copilot, Cursor and Hermes Agent.</p>

<p align="center"><a href="https://trendshift.io/repositories/309530" target="_blank"><img src="https://trendshift.io/api/badge/trendshift/repositories/309530/daily?language=Python" alt="EL4CTEO/blender-skills on Trendshift" style="width: 250px; height: 55px;" width="250" height="55"/></a></p>

<p align="center">
  <a href="https://github.com/EL4CTEO/blender-skills/releases"><img src="https://img.shields.io/github/v/release/EL4CTEO/blender-skills" alt="release"></a>
  <a href="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml"><img src="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.npmjs.com/package/@el4cteo/blender-skills"><img src="https://img.shields.io/npm/v/@el4cteo/blender-skills?color=cb3837&label=npm" alt="npm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/EL4CTEO/blender-skills" alt="MIT"></a>
</p>

Give an agent a Blender scene and a measurable goal. It can inspect the scene, change a working copy, render evidence and check what survived export. Start with [blender-core](skills/blender-core/SKILL.md) and load the specialist for the next step.

**Blender 5.2 LTS and 5.3** are supported. Native Gaussian splats require 5.3. On 5.3, prefer 5.3.1 and review [what changed in the patch](skills/blender-core/references/api-changes-5x.md#blender-531), especially if a Geometry Nodes graph samples a color image.

Work on a saved file in the background with Python 3.9+ and Blender. An optional Blender MCP bridge can work in a live scene, including unsaved edits. The runner needs no external Python packages.

## What's new in 2.0.0

| Ask your agent to… | Skill | Evidence to expect |
|---|---|---|
| Reserve space for a headline across a moving shot | [Camera framing](skills/blender-camera-framing/SKILL.md) | The tightest frame at each edge, clipping and safe-area failures |
| Add a background plate or grade a render | [Compositing](skills/blender-compositing/SKILL.md) | Effect order and a preview with the original stack preserved |
| Inspect a Gaussian PLY or SPZ capture | [Gaussian splats](skills/blender-gaussian-splats/SKILL.md) | Point counts, attribute checks and a separately filtered copy |
| Find where a rig bends incorrectly after export | [Interchange QA](skills/blender-interchange-qa/SKILL.md) | A clean re-import, clip ranges and the worst sampled deformation error |

Agents can discover installed commands with `--list`, query their JSON argument schemas and enforce checks with `--require-pass`. The [extension checker](skills/blender-addon-development/SKILL.md) also tests packaged add-ons through two registration cycles when requested.

**Upgrading from 1.x** — update the core and specialist skills together. Positional script paths still work. Pass explicit names after `--objects` and give `--save` a `.blend` filename. Automation should handle a nonzero exit for missing results, failed scripts and rejected checks. Older generated objects without ownership records may need a new output name. See the [changelog](CHANGELOG.md) for migration details.

## Install

Choose one method per project. Check the installed version before using the 2.0 commands. To use the exact release regardless of the npm dist-tag, [download the tagged source](https://github.com/EL4CTEO/blender-skills/releases/tag/v2.0.0).

**Codex**

```bash
codex plugin marketplace add EL4CTEO/blender-skills
codex plugin add blender-agent-skills@blender-agent-skills
```

For an existing Codex CLI installation, refresh just this marketplace and check the installed version. If the installed plugin still shows 1.x, run the `plugin add` command above again. Start a new session to load the updated catalog.

```bash
codex plugin marketplace upgrade blender-agent-skills
codex plugin list --marketplace blender-agent-skills
```

**Claude Code**

```text
/plugin marketplace add EL4CTEO/blender-skills
/plugin install blender-agent-skills@blender-agent-skills
```

**npm** · Node.js 18+

The commands below use the current public version. Check it with `npm view @el4cteo/blender-skills version`. A staged package becomes available to `npx` after approval.

```bash
npx @el4cteo/blender-skills list
npx @el4cteo/blender-skills --agent codex --project .
npx @el4cteo/blender-skills --project . --skills blender-core,blender-asset-qa
npx @el4cteo/blender-skills uninstall --agent codex --project .
```

With no flags, the installer writes to `~/.claude/skills` and `~/.agents/skills`. Choose `--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto` to control scope. Use the same project and agent options to uninstall. For a minimal installation include `blender-core` alongside the desired specialists.

**From a checkout**

```bash
git clone https://github.com/EL4CTEO/blender-skills
cd blender-skills
./install/install.sh --agent codex --project .
```

On Windows run `.\install\install.ps1 -Agent codex -Project .` from the checkout. The shell installer supports `--agent`, `--project`, `--skills` and `--uninstall`. PowerShell equivalents are `-Agent`, `-Project`, `-Skills` and `-Uninstall`.

**Hermes Agent**

Hermes loads the repo as a plugin, so all 32 skills are registered at once as
`blender-agent-skills:<skill>` — no installer, no copying. Link the checkout and enable it:

```bash
# macOS / Linux
ln -s "$PWD" ~/.hermes/plugins/blender-skills
hermes plugins enable blender-skills/.hermes-plugin
```

```powershell
# Windows (no admin)
cmd /c mklink /J "$env:LOCALAPPDATA\hermes\plugins\blender-skills" "$PWD"
hermes plugins enable blender-skills/.hermes-plugin
```

Start a new session and ask for a Blender task: the agent opens `blender-core` first and reads
the specialist it needs with `skill_view("blender-agent-skills:blender-…")`. Check the install
with `hermes plugins show blender-agent-skills`.

## Run a first check

Run these commands from the repository root. For a project installation, replace `skills/` with `.agents/skills/` or `.claude/skills/`. Set `BLENDER_EXE` to select a specific Blender binary.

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

In a test scene, swapping joint assignments passed a rest-pose check. Sampling the motion caught the error on **23 of 25 frames**. Read `positions.worst_frame` and `positions.max_error_m` to decide which pose to inspect. For coincident source vertices, see [how the two comparison modes differ](skills/blender-interchange-qa/SKILL.md#compare-motion).

## Try a complete task

> Frame the animated radio for a portrait ad. Reserve the top quarter for a headline. Keep the existing grade and show the tightest frames.

Use [camera framing](skills/blender-camera-framing/SKILL.md) to check every frame, [compositing](skills/blender-compositing/SKILL.md) to inspect existing effects and [rendering](skills/blender-rendering/SKILL.md) for proof images.

> The character looks fine at rest but bends incorrectly after GLB export. Compare the source and delivery across the full clip.

Use [interchange QA](skills/blender-interchange-qa/SKILL.md) to check the imported take, compare vertex trajectories and report the worst frame. Test the final asset in its destination engine separately.

## Skills

| Skill | When to use it |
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

## With vs without skills

[Compare renders from the same model and prompts](https://el4cteo.github.io/blender-skills/comparison/).

<a href="https://el4cteo.github.io/blender-skills/comparison/"><img src="docs/comparison/media/preview.jpg" alt="Concrete wall: without skills (left) vs with skills (right)"></a>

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

MIT License
