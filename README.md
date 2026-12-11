<p align="center">
  <img src="assets/banner.png" width="310" alt="Blender Agent Skills">
</p>

<p align="center">
  Build, animate and render Blender scenes with your AI coding agent.<br>
  <strong>32 skills</strong> · <strong>45 headless tools</strong> · Blender 5.2 LTS and 5.3
</p>

<p align="center">
  <a href="https://github.com/EL4CTEO/blender-skills/releases/latest"><img src="https://img.shields.io/github/v/release/EL4CTEO/blender-skills" alt="Latest release"></a>
  <a href="https://www.npmjs.com/package/@el4cteo/blender-skills"><img src="https://img.shields.io/npm/v/@el4cteo/blender-skills?color=cb3837&amp;label=npm" alt="npm version"></a>
  <a href="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml"><img src="https://github.com/EL4CTEO/blender-skills/actions/workflows/ci.yml/badge.svg" alt="Tests"></a>
</p>

## Install

Run this in your project folder with Node.js 18+.

```bash
npx @el4cteo/blender-skills --project .
```

This installs the skills in `.agents/skills` and `.claude/skills`. For a single agent, add a flag such as `--agent codex`.

<details>
<summary>Codex CLI and Claude Code plugins</summary>

**Codex CLI**

```bash
codex plugin marketplace add EL4CTEO/blender-skills
codex plugin add blender-agent-skills@blender-agent-skills
```

To update an existing installation, run `codex plugin marketplace upgrade blender-agent-skills`.

**Claude Code**

```text
/plugin marketplace add EL4CTEO/blender-skills
/plugin install blender-agent-skills@blender-agent-skills
```

</details>

<details>
<summary>Other agents, manual installation and removal</summary>

Use `--agent opencode` for OpenCode, `--agent gemini` for Gemini CLI, `--agent copilot` for GitHub Copilot or `--agent cursor` for Cursor. Codex and Claude Code use `codex` and `claude`.

From the root of a [source checkout](https://github.com/EL4CTEO/blender-skills/releases/latest), run the installer for your platform. Replace `path/to/project` with your project directory.

- macOS and Linux — `./install/install.sh --agent codex --project path/to/project`
- Windows — `.\install\install.ps1 -Agent codex -Project path\to\project`

To remove a source installation, repeat the command with `--uninstall` or `-Uninstall` in PowerShell. For npm, run `npx @el4cteo/blender-skills uninstall --project .` from the same folder and repeat any `--agent` option.

</details>

## Try it

Start a new session and ask your agent to build a model.

> Make a ceramic mug with a loop handle and a speckled blue glaze. Save the editable scene as `mug.blend` and render a three-quarter view on a warm gray background.

Then check the exported file.

> Export the mug as `mug.glb` and re-import it in a clean scene. Report any changes in size, triangle count, UVs or materials.

Your agent can work on saved files with Blender and Python 3.9+. Connect a Blender MCP bridge to work in an open scene with unsaved edits.

[Compare renders with and without the skills →](https://el4cteo.github.io/blender-skills/comparison/)

## Reference

<details>
<summary>Browse all 32 skills by task</summary>

**Scene setup and modeling**

[`blender-core`](skills/blender-core/SKILL.md) · [`blender-scene-setup`](skills/blender-scene-setup/SKILL.md) · [`blender-hardsurface-modeling`](skills/blender-hardsurface-modeling/SKILL.md) · [`blender-sculpting`](skills/blender-sculpting/SKILL.md) · [`blender-retopology-uv`](skills/blender-retopology-uv/SKILL.md) · [`blender-geometry-nodes`](skills/blender-geometry-nodes/SKILL.md)

**Materials and textures**

[`blender-pbr-materials`](skills/blender-pbr-materials/SKILL.md) · [`blender-texturing`](skills/blender-texturing/SKILL.md) · [`blender-texture-baking`](skills/blender-texture-baking/SKILL.md) · [`blender-stylized-npr`](skills/blender-stylized-npr/SKILL.md)

**Characters and animation**

[`blender-character-rigging`](skills/blender-character-rigging/SKILL.md) · [`blender-facial-shapekeys`](skills/blender-facial-shapekeys/SKILL.md) · [`blender-animation`](skills/blender-animation/SKILL.md) · [`blender-clothing`](skills/blender-clothing/SKILL.md) · [`blender-hair-grooming`](skills/blender-hair-grooming/SKILL.md)

**Environments and effects**

[`blender-environment-kits`](skills/blender-environment-kits/SKILL.md) · [`blender-time-of-day`](skills/blender-time-of-day/SKILL.md) · [`blender-weather-fx`](skills/blender-weather-fx/SKILL.md) · [`blender-simulation`](skills/blender-simulation/SKILL.md) · [`blender-gaussian-splats`](skills/blender-gaussian-splats/SKILL.md)

**Cameras and rendering**

[`blender-camera-framing`](skills/blender-camera-framing/SKILL.md) · [`blender-lighting-lookdev`](skills/blender-lighting-lookdev/SKILL.md) · [`blender-rendering`](skills/blender-rendering/SKILL.md) · [`blender-compositing`](skills/blender-compositing/SKILL.md) · [`blender-video-editing`](skills/blender-video-editing/SKILL.md)

**Game assets and delivery**

[`blender-game-optimization`](skills/blender-game-optimization/SKILL.md) · [`blender-asset-qa`](skills/blender-asset-qa/SKILL.md) · [`blender-export-pipelines`](skills/blender-export-pipelines/SKILL.md) · [`blender-interchange-qa`](skills/blender-interchange-qa/SKILL.md)

**Development and workflows**

[`blender-addon-development`](skills/blender-addon-development/SKILL.md) · [`blender-pipeline-automation`](skills/blender-pipeline-automation/SKILL.md) · [`blender-workflow-recipes`](skills/blender-workflow-recipes/SKILL.md)

</details>

<details>
<summary>Run the tools directly from a checkout</summary>

```bash
python skills/blender-core/scripts/run_in_blender.py --list
python skills/blender-core/scripts/run_in_blender.py --tool env_report -- --limit 5
python skills/blender-core/scripts/run_in_blender.py --tool qa_check --require-pass -- --objects Cube
```

The last command checks the default cube without changing your project. Set `BLENDER_EXE` to choose a Blender build. See the [runner guide](skills/blender-core/SKILL.md) for live calls, tool arguments and JSON results.

</details>

[Changelog](CHANGELOG.md) · [Developer guide](AGENTS.md) · [Contributors](https://github.com/EL4CTEO/blender-skills/graphs/contributors) · [Star history](https://star-history.com/#EL4CTEO/blender-skills&Date) · [Trendshift](https://trendshift.io/repositories/309530) · [Sponsor](https://github.com/sponsors/EL4CTEO) · [MIT](LICENSE)
