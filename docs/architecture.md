# Project architecture and contributor guide

This guide explains how the repository fits together, where changes belong, and how Blender Skills relate to a Blender MCP server. It is for contributors, maintainers, and coding agents who need a reliable mental model before changing the project.

## The short version

This repository is an **Agent Skills package for Blender**, not a Blender add-on and not an MCP server. It combines:

1. **Skills**: task knowledge, routing, constraints, and tested workflows in `skills/<name>/SKILL.md`.
2. **Python scripts**: reusable `bpy` operations shipped alongside relevant skills.
3. **Execution options**: an optional MCP connection to an open Blender session, or a headless Blender process started by `run_in_blender.py`.
4. **Repository tooling**: shared helper synchronization, agent installer generation, validation, and tests.

Start Blender work with [`blender-core`](../skills/blender-core/SKILL.md). It chooses a domain skill and describes the live and headless execution paths. A task can use an MCP when the agent needs the user's open Blender session; MCP is not required for the skills or headless workflows to work.

## Repository map

| Path | Responsibility | Change the source here? |
|---|---|---|
| `skills/<name>/SKILL.md` | Skill metadata, routing, instructions, and workflow | Yes |
| `skills/<name>/references/` | Longer supporting material linked from a skill | Yes; load only when the skill points to it |
| `skills/<name>/scripts/` | Runnable Blender operations and supporting modules; operation scripts expose `run(...)` and return a result dictionary | Yes, for skill-specific behavior |
| `shared/_bpyx.py`, `shared/_proto.py` | Canonical shared Blender helpers and CLI result protocol | Yes; edit these shared sources only |
| `skills/*/scripts/_bpyx.py`, `skills/*/scripts/_proto.py` | Copies of shared helpers needed to keep each skill self-contained | No; regenerate with `tools/sync_shared.py` |
| `agents.json` | Canonical user/project install targets and default agent sets | Yes |
| `install/agents.sh`, `install/agents.ps1` | Generated installer target maps | No; regenerate with `tools/sync_agents.py` |
| `install/` | Install and uninstall entry points for supported agents | Yes, following the source-of-truth rules above |
| `tools/` | Repository maintenance, validation, and test launchers | Yes |
| `tests/` | Unit and Blender-backed regression coverage | Yes |
| `skills/`, `plugin.json`, `gemini-extension.json`, `.claude-plugin/`, `.codex-plugin/` | Canonical skill content and native distribution metadata for compatible clients | Edit skill content in `skills/`; edit only the metadata for the distribution surface being changed |
| `docs/` | Contributor and project-level documentation | Yes |

The `shared/` files and `agents.json` are deliberate source-of-truth boundaries. Generated copies should not be edited by hand because the next sync will replace them.

## Packaging and independence

Each skill directory ships its own `SKILL.md`, references, operation scripts, and local copies of `_bpyx.py` / `_proto.py`; installed operation scripts must not import Python modules from another skill. The shared copies are synchronized from `shared/` at repository development time, so runtime use of one installed skill does not require access to the repository checkout.

Some workflows intentionally compose multiple skills. A batch pipeline may invoke QA or LOD scripts by explicit path, and a workflow recipe may route through modeling, materials, animation, export, and QA. These are workflow dependencies, not hidden runtime imports. Instructions must name the required sibling skill and make subset-install requirements clear. The installer does not resolve a dependency graph or automatically install sibling skills; a user installing a subset must include the dependencies of the workflow they plan to run.

`docs/` is contributor/research material and is not copied by the skill installers. Do not link from an installed `SKILL.md` to a repo-level `docs/` file as a required runtime instruction. Runtime references belong under that skill's own `references/`; repo-only material should be labeled as such.

## How a skill runs

### Headless path

Use this for repeatable work, batch processing, CI, export, and QA that does not need the currently open UI session.

```text
Agent → blender-core instructions → run_in_blender.py
      → Blender background process → skill script → JSON result
```

`skills/blender-core/scripts/run_in_blender.py` discovers Blender, prepares the command, applies path conversion where needed, runs Blender in the background, and forwards the script's compact result. Its helper modules `blender_env.py` and `paths.py` contain discovery and path-translation logic. The CLI supports Blender executable overrides such as `BLENDER_EXE`; consult the runner's own help/docstring for current flags.

Operation scripts expose `run(...)` and return a result dictionary. Their CLI arguments go after `--`; support modules and the host-side runner are not operation scripts and do not share that entry-point contract. Script results use the `@@JSON@@` marker so Blender's other output can be ignored. That marker belongs to this repository's CLI protocol; it is not the MCP JSON-RPC envelope.

### Live MCP path

Use this when the task depends on the user's open scene, interactive state, or quick visual inspection and iteration.

```text
Agent → MCP client tool → MCP server/add-on → open Blender session
  └── uses the relevant skill's instructions and, where appropriate, its script
```

The MCP supplies a live connection and whatever tools that particular server exposes. The Skills project supplies Blender-specific guidance, safe workflow choices, and reusable scripts. An agent can invoke a skill script through a live Python-execution tool when that MCP supports it; the Python script itself does not implement MCP or own the connection. MCP servers differ in their tool names, features, and safety controls, so do not assume every server has the same capabilities.

Keep MCP optional. A skill should still have a useful headless route when the operation can run in background Blender. Avoid adding a private socket client or server-specific transport implementation to shared helpers. If guidance depends on a particular MCP capability, describe the capability the agent needs and keep the headless alternative clear.

## Responsibility boundary: Skills and MCP

| Concern | Skills project | MCP server / client |
|---|---|---|
| Domain knowledge and task routing | Owns Blender workflows, API guidance, conventions, version notes, and QA expectations | Does not replace domain guidance |
| Reusable operations | Owns deterministic scripts and their arguments/results when the operation is worth maintaining and testing | May expose overlapping primitives or Python execution |
| Access to an open Blender session | Explains how an agent can use an available live tool | Owns the connection, dispatch, and live tool surface |
| Interactive feedback | Describes when visual inspection is needed and how to evaluate it | Can provide screenshots, renders, scene inspection, or other live capabilities if implemented |
| Headless, batch, and CI | Owns the fallback runner and repeatable workflows | Optional; some servers may also support headless operation, but do not make that a universal assumption |
| Safety and verification | Sets workflow-level safeguards, backups, result checks, and asset QA | Provides whatever server-level controls it implements; these vary by server |

Prefer MCP for **how the agent reaches Blender live** and Skills for **what the agent should do and how to do it consistently**. Do not duplicate a generic live transport that a suitable MCP already supplies. Do keep tested scripts for valuable repeatable workflows, tricky Blender API operations, batch jobs, and tasks where a stable result contract matters.

The live or headless transport does not change who owns operation semantics. Skills own the operation's arguments, generated-data ownership, repeat-call behavior, safeguards, and verification. MCP tools may provide overlapping primitives, but they must not become a hidden prerequisite for a skill or silently change whether an operation replaces, updates, or adds scene data. Keep transport-specific setup, discovery, authentication, and live-session dispatch in the MCP client/server layer.

MCP execution can run arbitrary Python in the Blender process depending on the server. Treat live scenes as user data: follow the safety rules in `blender-core`, preserve work, avoid touching data the task did not create, and check operation results. An MCP safe mode, when present, is server-specific and should not be described as a general sandbox unless its implementation guarantees that.

## Skill organization and boundaries

Each skill should have one recognizable job. `blender-core` is the entry point and common execution contract; domain skills cover specialized work; `blender-workflow-recipes` joins multiple domains into end-to-end playbooks; `blender-pipeline-automation` covers repeatable batch/headless work; and `blender-asset-qa` is the review gate for geometry work.

The current catalog is grouped below for orientation. The groups describe the main emphasis, not exclusive ownership; a workflow can use several skills.

| Group | Skills |
|---|---|
| Core, scene, pipeline, and review | `blender-core`, `blender-scene-setup`, `blender-pipeline-automation`, `blender-asset-qa`, `blender-workflow-recipes` |
| Modeling and asset construction | `blender-hardsurface-modeling`, `blender-sculpting`, `blender-retopology-uv`, `blender-geometry-nodes`, `blender-environment-kits`, `blender-clothing` |
| Materials, look development, and rendering | `blender-pbr-materials`, `blender-texturing`, `blender-texture-baking`, `blender-stylized-npr`, `blender-lighting-lookdev`, `blender-rendering`, `blender-time-of-day`, `blender-weather-fx` |
| Characters, animation, and simulation | `blender-character-rigging`, `blender-facial-shapekeys`, `blender-animation`, `blender-hair-grooming`, `blender-simulation` |
| Delivery and adjacent workflows | `blender-game-optimization`, `blender-export-pipelines`, `blender-video-editing`, `blender-addon-development` |

When adding a skill, check whether an existing skill should own the topic or link to it. Update the core routing table and the public skill catalog when the new skill is user-facing. Keep each skill concise (about 2,500 tokens maximum) and its description under 400 characters, as required by the repository guidance.

## Sources of truth and change workflow

### Shared Python helpers

1. Edit `shared/_bpyx.py` or `shared/_proto.py`.
2. Run `python3 tools/sync_shared.py` to refresh the self-contained copies.
3. Run `python3 tools/sync_shared.py --check` to confirm no copies are stale.

Do not fix a generated copy in isolation. The synchronization tool finds script directories that ship Blender code and copies the canonical shared modules there.

### Installer targets

1. Edit `agents.json`.
2. Run `python3 tools/sync_agents.py` to regenerate the shell and PowerShell target maps.
3. Run `python3 tools/sync_agents.py --check` to confirm they match.

Do not edit the generated `install/agents.sh` or `install/agents.ps1` target maps directly.

### Skill or script changes

1. Check `blender-core` and the relevant domain skill before changing behavior.
2. Keep operation scripts self-contained and preserve the `run(...)` result-dictionary contract. Document CLI flags in the script docstring; support modules need not expose `run()`.
3. Use Blender data APIs where possible. If a Blender operator is needed, follow `blender-core` context and `FINISHED` rules.
4. Verify Blender API claims in a running Blender 5.3 and keep code compatible with Blender 5.2 LTS.
5. Update routing, catalog, references, and this architecture guide when those structures or boundaries change.
6. Run `python3 tools/validate_skills.py`. Run relevant tests with `python3 tools/run_tests.py [filter]`; Blender 5.2/5.3 is required, and `BAS_SKIP_GPU=1` is available on machines without a GPU.
7. Geometry work must finish with `blender-asset-qa`: numerical checks and a visual review.

## Validation and CI

The main local checks are:

```bash
python3 tools/sync_shared.py --check
python3 tools/sync_agents.py --check
python3 tools/validate_skills.py
python3 tools/run_tests.py [filter]
```

The CI workflow runs the sync checks and skill validation, then Blender-backed tests. Use the checks relevant to a change locally; a change to a shared helper should include its synchronization check, and a change to installer targets should include its generated-file check.

## Compatibility and maintenance rules

- The project targets Blender 5.2 LTS and newer, with Blender 5.3 used for verification. Keep version-sensitive claims explicit.
- Do not assume a particular MCP is installed. The live route is optional, and each server's available tools must be discovered from that server.
- Keep the repository's CLI result protocol separate from MCP protocol messages.
- Keep generated files traceable to their source of truth.
- When a structural convention or the Skills/MCP boundary changes, update this guide and the relevant `AGENTS.md` or skill instructions in the same change.
- For user-facing Blender work, preserve user data, report concrete results, and complete the required QA workflow.

## Where to go next

- [README](../README.md): installation and skill catalog.
- [Contributing a skill](CONTRIBUTING.md): ownership, change workflow, validation, and PR checklist.
- [Script test coverage map](test-coverage.md): which current tests exercise each shipped script and which cases CI skips without a GPU/window.
- [Skill ownership audit](skill-audit.md): the 28-skill rubric for ownership, script inputs/outputs, effects, execution paths, QA, and external capabilities.
- [AGENTS.md](../AGENTS.md): concise instructions for agents working in this repository.
- [blender-core](../skills/blender-core/SKILL.md): Blender execution rules and routing.
- [blender-pipeline-automation](../skills/blender-pipeline-automation/SKILL.md): headless and batch patterns.
- [CI workflow](../.github/workflows/ci.yml): automated repository checks.
