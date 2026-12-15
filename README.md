<p align="center">
  <img src="assets/banner.png" width="620" alt="Blender Agent Skills">
</p>

Give your coding agent **28 Blender skills** and **45 headless tools** to build scenes, animate, render and verify exports. Works with Blender 5.2 LTS and 5.3.

[Compare renders](https://el4cteo.github.io/blender-skills/comparison/) · [Browse skills](AGENTS.md#skills) · [Installation guide](docs/install.md) · [Changelog](CHANGELOG.md)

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

**Other agents** · [npm, OpenCode, Gemini CLI, Copilot, Cursor, Hermes and manual installs](docs/install.md)

Start a new session. For saved files, you need Blender and Python 3.9+. A live Blender bridge is optional.

## Try it

> Frame the animated headphones for a product ad. Leave the right third clear for a headline. Check every frame and save a copy with the new camera.

Start with [Blender Core](skills/blender-core/SKILL.md) to find installed tools. From a checkout, try this read-only check on the default cube.

```bash
python skills/blender-core/scripts/run_in_blender.py --tool qa_check --require-pass -- --objects Cube
```

[Development](AGENTS.md#working-on-this-repo) · [Contributors](https://github.com/EL4CTEO/blender-skills/graphs/contributors) · [Sponsor](https://github.com/sponsors/EL4CTEO) · [MIT](LICENSE)
