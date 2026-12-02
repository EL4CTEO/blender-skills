<p align="center"><img src="assets/banner.png" width="420" alt="Blender Agent Skills"></p>

<p align="center">28 tested Blender skills for AI coding agents: Claude Code, Codex, OpenCode, Gemini CLI, Copilot, Cursor.</p>

<p align="center"><a href="https://trendshift.io/repositories/309530" target="_blank"><img src="https://trendshift.io/api/badge/trendshift/repositories/309530/daily?language=Python" alt="EL4CTEO/blender-skills on Trendshift" style="width: 250px; height: 55px;" width="250" height="55"/></a></p>

<p align="center">
  <a href="https://github.com/EL4CTEO/blender-skills/releases"><img src="https://img.shields.io/github/v/release/EL4CTEO/blender-skills" alt="release"></a>
  <a href="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml"><img src="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.npmjs.com/package/@el4cteo/blender-skills"><img src="https://img.shields.io/npm/v/@el4cteo/blender-skills?color=cb3837&label=npm" alt="npm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/EL4CTEO/blender-skills" alt="MIT"></a>
</p>

The full 3D pipeline as Agent Skills: modeling, UVs, texturing, baking, rigging, animation, clothing, hair, environments, toon, optimization, export, rendering, video, weather, simulation and QA. The repository includes Blender-backed regression tests for core workflows.

**Requires** Blender 5.2 LTS or newer (verified on 5.3). A Blender MCP server is optional: with one, agents work in your open Blender; without, they run Blender in the background.

## Install

Choose the installation route that matches your agent. Use a native plugin or extension when available, or use the first-party installer for a direct install without npm or a persistent clone:

```bash
curl -fsSL https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.sh | bash -s -- --agent opencode
```

On Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.ps1'))) -Agent codex
```

For an agent's native package, use the [Claude plugin](docs/installation.md#claude-desktop-and-claude-web), [Codex plugin](docs/installation.md#codex), or [Gemini CLI extension](docs/installation.md#gemini-cli). For explicit target/scope control, use the project's npm installer:

```bash
npx @el4cteo/blender-skills --agent opencode
npx @el4cteo/blender-skills --agent codex --project . --skills blender-core,blender-asset-qa
npx @el4cteo/blender-skills uninstall --agent opencode
```

The project installer supports `claude|agents|codex|opencode|gemini|copilot|cursor|all|auto`, `--project DIR`, and `--skills a,b`. Native installs, MCP setup, verification, and uninstall instructions are in the [installation guide](docs/installation.md).

The [community Skills CLI](docs/installation.md#community-skills-cli) is another option for users who already use it. Contributors, fork users, or anyone installing an unpublished branch can use the [checkout installer](docs/installation.md#install-from-a-checkout).

For normal installs, prefer a native package, the first-party one-line installer, or the npm command above; use the community Skills CLI if you already use it, and use the checkout method for a fork or unpublished branch. Options: `--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto`, `--project DIR`, `--skills a,b`, `--uninstall` (PowerShell: `-Agent`, `-Project`, `-Skills`, `-Uninstall`). `auto` detects the agent from the environment and project files.

Installers update/remove their own symlinks and marked copies. Updates replace the contents of a marked copy, so keep local edits in the source repository or back them up before updating. Legacy unmarked copies are adopted only when their files exactly match this repository; unrelated or customized unmarked skill directories are left untouched and reported as conflicts.

## Skills

| Skill | What it does |
|---|---|
| `blender-core` | Start here: runs code, routes tasks, 5.x API rules |
| `blender-scene-setup` | Units, naming, collections, asset libraries |
| `blender-hardsurface-modeling` | Bevels, booleans, weighted normals |
| `blender-sculpting` | Organic sculpting |
| `blender-retopology-uv` | Retopology, UVs, texel density |
| `blender-pbr-materials` | Correct PBR materials from textures |
| `blender-texturing` | Edge wear, grime, decals, trim sheets |
| `blender-texture-baking` | Normal, AO, curvature, ORM |
| `blender-geometry-nodes` | Procedural modeling from JSON |
| `blender-character-rigging` | Rigify, skinning, game skeletons |
| `blender-facial-shapekeys` | ARKit 52 blendshapes, visemes |
| `blender-animation` | Actions, mocap retargeting, loop checks, root motion |
| `blender-clothing` | Clothes that follow the body without clipping |
| `blender-hair-grooming` | Hair, fur, game hair cards |
| `blender-game-optimization` | Budgets, LODs, draw calls |
| `blender-export-pipelines` | Roblox, Unity, Unreal, Godot, web, USD |
| `blender-rendering` | Cycles, EEVEE, batch rendering |
| `blender-lighting-lookdev` | Studio lighting, HDRI, turntables |
| `blender-stylized-npr` | Toon/anime shading, outlines |
| `blender-environment-kits` | Terrain, forests, modular kits |
| `blender-video-editing` | Video editing, camera tracking |
| `blender-simulation` | Rigid bodies, cloth, fluids |
| `blender-time-of-day` | Golden hour, night, fog, mood lighting |
| `blender-weather-fx` | Rain, snow, wet streets, puddles, lightning |
| `blender-addon-development` | Blender extensions |
| `blender-pipeline-automation` | Batch jobs, file conversion |
| `blender-asset-qa` | Z-fighting, floating parts, normals, weights, textures |
| `blender-workflow-recipes` | Complete asset playbooks |

## Try it

> "Make a game-ready crate for Unreal with baked normals and LODs."
> "Rig this character with Rigify and export it to Unity with a walk cycle."
> "Make this street a rainy night with puddles and lightning."

## With vs without skills

Same model, same prompts: **[see the comparison](https://el4cteo.github.io/blender-skills/comparison/)**.

<a href="https://el4cteo.github.io/blender-skills/comparison/"><img src="docs/comparison/media/preview.jpg" alt="Concrete wall: without skills (left) vs with skills (right)"></a>

## Development

Start with the [architecture guide](docs/architecture.md) for the project map and Skills/MCP boundary, then use the [contribution guide](docs/CONTRIBUTING.md) for ownership, checks, and the PR checklist. The [skill ownership audit](docs/skill-audit.md) maps the 28 workflow owners, and the [test coverage map](docs/test-coverage.md) shows which scripts have behavioral tests.

```bash
python3 tools/validate_skills.py   # spec + token budget checks
python3 tools/run_tests.py         # headless Blender test suite (BLENDER_EXE to override)
```

## Sponsors

Free and open source. If it saves you time, [sponsoring](https://github.com/sponsors/EL4CTEO) keeps it maintained. Company sponsors get a logo and link here, no paid recommendations.

MIT License
