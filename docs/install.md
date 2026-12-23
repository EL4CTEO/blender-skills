# Install Blender Agent Skills

For the Codex or Claude Code plugin, use the [two commands in the README](../README.md#install). Restart the agent to refresh its catalog. Use one installation method per project.

The background runner needs Python 3.9+ and Blender 5.2 LTS or 5.3. On 5.3, prefer [5.3.1](../skills/blender-core/references/api-changes-5x.md#blender-531). Native Gaussian splats require 5.3. Use a live Blender bridge for a scene with unsaved edits.

## npm

With Node.js 18+, run these from your project. The npm release can lag behind this checkout. Check its catalog with `list`.

```bash
npx @el4cteo/blender-skills list
npx @el4cteo/blender-skills --agent codex --project .
```

Choose `claude`, `agents`, `codex`, `opencode`, `gemini`, `copilot`, `cursor`, `all` or `auto`. Without flags the installer writes to both `~/.claude/skills` and `~/.agents/skills`. If `CLAUDE_CONFIG_DIR` is set, Claude Code skills go to its `skills` folder. OpenCode follows `XDG_CONFIG_HOME` the same way. For a minimal installation include core and the specialists you need.

```bash
npx @el4cteo/blender-skills --project . --agent cursor --skills blender-core,blender-asset-qa
npx @el4cteo/blender-skills uninstall --project . --agent cursor --skills blender-core,blender-asset-qa
```

## From a checkout

```bash
git clone https://github.com/EL4CTEO/blender-skills
cd blender-skills
```

Replace the example project path with your project. The shell installer creates links by default. Add `--copy` for a standalone copy. PowerShell copies by default and supports `-Link` for junctions.

```bash
./install/install.sh --agent codex --project ../my-project
```

```powershell
.\install\install.ps1 -Agent codex -Project ..\my-project
```

Use the same agent, project and skill options with `--uninstall` or `-Uninstall` to remove that selection. The shell installers also accept `auto` (`--agent auto` / `-Agent auto`), detected the same way as the npm CLI. An explicit `--scope`/`-Scope` wins; `--project`/`-Project` implies project scope only when scope is absent.

## Hermes Agent

From the checkout root, link the entire checkout to your Hermes profile so the plugin can open its sibling skills. Use the profile's actual plugins directory if you have a custom home.

```bash
plugins="${HERMES_HOME:-$HOME/.hermes}/plugins"
mkdir -p "$plugins"
ln -s "$PWD" "$plugins/blender-skills"
hermes plugins enable blender-skills/.hermes-plugin
```

On Windows use PowerShell.

```powershell
$base = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA 'hermes' }
$plugins = New-Item -ItemType Directory -Force -Path (Join-Path $base 'plugins')
New-Item -ItemType Junction -Path (Join-Path $plugins.FullName 'blender-skills') -Target $PWD.Path
hermes plugins enable blender-skills/.hermes-plugin
```

Check `hermes plugins show blender-agent-skills`. Start a new session and open `skill_view("blender-agent-skills:blender-core")`. Pull updates in the linked checkout.

## Upgrading

For a Codex marketplace installation run `codex plugin marketplace upgrade blender-agent-skills` and check `codex plugin list --marketplace blender-agent-skills`. Re-run the plugin add command if needed. Update core and specialists together. See the [changelog](../CHANGELOG.md) for the 1.x migration.

Four former skills now live in related workflows. All headless tool names are unchanged. Use these names in prompts, imports and direct file paths.

| Earlier name | Current skill | Where to start |
|---|---|---|
| `blender-workflow-recipes` | `blender-core` | [Multi-stage jobs](../skills/blender-core/references/workflows.md) |
| `blender-texturing` | `blender-pbr-materials` | [Surface layers and decals](../skills/blender-pbr-materials/references/surface-detail.md) |
| `blender-time-of-day` | `blender-weather-fx` | [Sky and fog](../skills/blender-weather-fx/references/sky-and-fog.md) |
| `blender-interchange-qa` | `blender-export-pipelines` | [Delivery checks](../skills/blender-export-pipelines/references/verify-delivery.md) |

The installers in this checkout accept earlier names for installation. The runner resolves moved scripts and prefers the current copy if both exist. An upgrade leaves old folders intact. Review any local edits before removing stale copies. For example, after installing `blender-pbr-materials`, running `node cli/blender-skills.js uninstall --project . --agent codex --skills blender-texturing` removes only the old folder. Use the original project and agent options.

## Check the runner

From the repository root, try the following commands. For a project copy, substitute the actual skills folder such as `.agents/skills` or `.claude/skills`. Set `BLENDER_EXE` to select a specific Blender binary.

```bash
python skills/blender-core/scripts/run_in_blender.py --list
python skills/blender-core/scripts/run_in_blender.py --which
python skills/blender-core/scripts/run_in_blender.py --tool env_report -- --limit 5
python skills/blender-core/scripts/run_in_blender.py --tool qa_check -- --help
```

Runner options go before `--` and tool arguments after it. Use `--empty` for a new scene or `--blend input.blend` for an existing one. Each invocation gets its own process. Save a working copy with `--save` where supported and use the returned `saved` path next.

| Exit | Meaning |
|---|---|
| 0 | Execution completed. Read `pass` for checks. |
| 1 | Script or Blender failure, or missing result. |
| 2 | Invalid runner request or Blender unavailable. |
| 3 | `--require-pass` was set and the final record lacked `pass=true`. |
