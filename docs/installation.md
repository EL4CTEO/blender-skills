# Install Blender Agent Skills

This project contains **Agent Skills**, not a Blender add-on. Install the skills into an AI agent that can run shell commands and Blender Python. Blender itself must be installed separately. A Blender MCP server is optional; it connects an agent to an already open Blender session.

## Choose an installation method

| Method | Best for | What it installs |
|---|---|---|
| Native plugin or extension | Users who prefer the agent's marketplace and update controls | This repository's skill collection through that agent's package system |
| First-party one-line installer | Users who want a direct install without npm or a persistent clone | Skills copied into the selected agent's standard location |
| `@el4cteo/blender-skills` npm command | Users who want this project's tested install, update, and uninstall behavior | Skills copied or linked to the project's configured destinations |
| `npx skills` | Users who already use the community Skills CLI for multiple repositories | Selected skills from this repository into a supported agent's standard location |
| Checkout installer | Contributors, forks, and unreleased branches | Skills from the local checkout |

Pick one installation path per target directory. Avoid installing the same skill twice through different methods; it can create duplicate discovery or make updates unclear.

## First-party one-line install (no npm, no persistent clone)

The scripts below download the current `main` source archive to a temporary directory, install managed copies, and remove the temporary files when finished. They do not install a third-party CLI or leave a repository checkout behind. For a pinned release or fork, use the checkout method below.

macOS, Linux, or WSL:

```sh
curl -fsSL https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.sh | bash -s -- --agent codex
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.ps1'))) -Agent codex
```

Replace `codex` with `opencode`, `claude`, `gemini`, `copilot`, `cursor`, `agents`, `all`, or `auto`. To install selected skills, pass `--skills blender-core,blender-asset-qa` in Bash or `-Skills blender-core,blender-asset-qa` in PowerShell. Rerun the install command to update. Add `--uninstall` or `-Uninstall` with the same agent and skill selection to remove managed copies.

The one-line command executes installer source fetched from this repository. Review the script URL or download the script first if you want to inspect it before running.

## Community Skills CLI

Install all skills interactively with the independent community CLI:

```sh
npx skills add EL4CTEO/blender-skills --all
```

Install selected skills instead:

```sh
npx skills add EL4CTEO/blender-skills --skill blender-core --skill blender-asset-qa
```

The CLI can ask which supported agent and scope to target. Its supported clients and exact options may change; check `npx skills add --help` if a flag differs in your installed version. List, update, and remove installed skills with:

```sh
npx skills list
npx skills update
npx skills remove blender-core
```

The Skills CLI is independent and not maintained by this repository. Its supported clients and exact options may change; check its current help output.

## Native agent packages

The repository includes native metadata for Codex, Claude, and Gemini CLI. A portable root `plugin.json` supports Agent Plugins clients such as Codex and compatible Copilot/VS Code surfaces. Native packages install the Skills collection; **they do not install or start a Blender MCP server**.

### Codex

Install through the marketplace:

```text
codex plugin marketplace add EL4CTEO/blender-skills
codex plugin add blender-agent-skills@blender-agent-skills
```

Alternatively, install one skill with GitHub CLI:

```sh
gh skill install EL4CTEO/blender-skills blender-core --agent codex --scope user
```

Use Codex's plugin browser or marketplace commands to manage the plugin. Use the GitHub CLI's skill management commands for individually installed skills. Native package commands can vary by Codex release; verify with `codex plugin --help` and `gh skill --help`.

### Claude Desktop and Claude web

Claude Desktop can install a plugin from the Claude marketplace UI. Open **Customize → Plugins → Add marketplace**, enter `EL4CTEO/blender-skills`, then add **Blender Agent Skills**. To remove it, open **Customize → Plugins**, select the plugin, and choose **Remove**. Skills in the account plugin can also sync to Claude Code when both are signed in to the same account. This package adds workflow skills; it does not install a Blender add-on or MCP server.

### Claude Code

```text
/plugin marketplace add EL4CTEO/blender-skills
/plugin install blender-agent-skills@blender-agent-skills
```

Remove the plugin with `/plugin uninstall` in Claude Code or `claude plugin uninstall blender-agent-skills@blender-agent-skills` in the shell. Choose the same scope used at installation. For standalone skills, use the npm or Skills CLI installer, or remove the relevant skill directory from the location where it was installed.

### Gemini CLI

```sh
gemini extensions install https://github.com/EL4CTEO/blender-skills
gemini extensions list
gemini extensions update blender-agent-skills
```

The extension contains the `skills/` directory and does not register an MCP server. Remove it with `gemini extensions uninstall blender-agent-skills`. Restart Gemini CLI after extension changes.

### OpenCode

The project installer supports OpenCode directly:

```sh
npx @el4cteo/blender-skills --agent opencode
npx @el4cteo/blender-skills uninstall --agent opencode
```

OpenCode also discovers skills in `.agents/skills` and `.opencode/skills`, among other documented locations. Use one destination only. For individual skills, the `npx skills` CLI can target OpenCode when supported by its current version.

### GitHub Copilot and VS Code

The portable plugin package can be installed from a compatible Agent Plugins marketplace in VS Code or Copilot. For Copilot CLI, use its plugin dashboard or:

```text
/plugin install EL4CTEO/blender-skills
```

Remove a plugin with `/plugin uninstall <name>`. Copilot CLI can also install individual skills with `/skills add` and remove them with `/skills remove`; plugin-provided skills are removed by uninstalling the plugin. In VS Code, use **Chat: Open Customizations** to browse/install plugins and manage MCP servers.

### Cursor and other Skills-compatible clients

Use the standard Skills CLI or this repository's installer:

```sh
npx @el4cteo/blender-skills --agent cursor
npx @el4cteo/blender-skills uninstall --agent cursor
```

Other clients that support Agent Skills can use `npx skills` or copy the selected `skills/<name>/` folders into their documented skill directory. Check the [Agent Skills client showcase](https://agentskills.io/clients); client coverage and folder conventions evolve.

## Project's npm installer

Install for a specific client:

```sh
npx @el4cteo/blender-skills --agent codex
npx @el4cteo/blender-skills --agent opencode
npx @el4cteo/blender-skills --agent all
```

Install a subset into a project:

```sh
npx @el4cteo/blender-skills --agent codex --project . --skills blender-core,blender-asset-qa
```

Update by rerunning the same install command. Uninstall using the same agent, project, and subset options:

```sh
npx @el4cteo/blender-skills uninstall --agent codex
```

Updates replace managed copies and refresh links to the source package. Back up local edits before updating. The installer refuses to replace skill directories it cannot identify as its own.

## Install from a checkout

Use this for a fork, local development, or an unpublished branch:

```sh
./install/install.sh --agent opencode
./install/install.sh --agent opencode --uninstall
```

On Windows PowerShell:

```powershell
.\install\install.ps1 -Agent codex
.\install\install.ps1 -Agent codex -Uninstall
```

The checkout entry points are `install/install.sh` and `install/install.ps1`. They use the local checkout and default to links on Unix and copies on Windows. Normal users can use the first-party one-line installer above to avoid keeping a clone.

## Blender MCP is a separate, optional setup

First install and start a Blender MCP add-on/extension in Blender. Then register the **matching MCP server** with the chosen agent. MCP implementations are not interchangeable: the server process must match the Blender add-on's protocol. Do not add a random `blender-mcp` package just because its name looks right.

These are client registration shapes, not a promise that a particular Blender MCP distribution supports every transport:

| Client | Local stdio registration shape | Remove registration |
|---|---|---|
| Codex | `codex mcp add blender -- <server-command> <args>` | `codex mcp remove blender` |
| OpenCode | `opencode mcp add blender -- <server-command> <args>` | Remove the named server from `opencode.json` / `opencode.jsonc` and restart the client; the documented CLI currently covers add/list/auth, not a remove subcommand |
| Gemini CLI | `gemini mcp add blender <server-command> <args>` | `gemini mcp remove blender` |
| Claude Code | `claude mcp add blender <server-command> <args>` | `claude mcp remove blender` |

For HTTP servers, use each client's documented URL/transport options. In VS Code, use **MCP: Add Server** and manage the connection in **Chat: Open Customizations → MCP Servers**. In Cursor, use the MCP Marketplace or `mcp.json` and manage it from Customize. Always verify the server and tools in the client before relying on a live Blender connection.

These commands remove the client's registration only. They do not necessarily remove a downloaded package, Blender add-on, or Blender preference. MCP tools can have different names, permissions, safety controls, and Blender-version support. Review the chosen server's own installation and security documentation. A server that accepts arbitrary Python can change or delete data in the open scene; save a copy and treat the open `.blend` as user data.

## Verify the skills are available

Start a new agent session if required by the client. Ask it to list or use `blender-core`, then ask it to run `env_report.py` or describe whether the Blender MCP tool is available. The skills can run headlessly even when no MCP server is configured.

## Official client references

- [Agent Skills format and client showcase](https://agentskills.io/home)
- [Codex plugins](https://developers.openai.com/plugins/build/plugins) and [Codex MCP](https://developers.openai.com/learn/docs-mcp)
- [Claude plugins in Claude Desktop](https://support.claude.com/en/articles/13837440-use-plugins-in-claude) and [Claude Code plugin install/manage](https://code.claude.com/docs/en/plugins/install)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [Gemini CLI extensions](https://geminicli.com/docs/extensions/reference/) and [MCP CLI](https://geminicli.com/docs/cli/cli-reference/)
- [OpenCode skills](https://opencode.ai/docs/skills) and [MCP CLI](https://opencode.ai/docs/cli/commands)
- [GitHub Copilot plugins](https://docs.github.com/en/copilot/concepts/customizations/plugins) and [Copilot CLI skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
- [VS Code agent plugins](https://code.visualstudio.com/docs/agent-customization/agent-plugins) and [MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)
- [Cursor MCP](https://cursor.com/docs/mcp)
