# Contributing a Blender Skill

This guide is for adding or improving a skill in this repository. The project has 28 Agent Skills for Blender 5.2 LTS and newer; Blender 5.3 is the verification target. See [the architecture guide](architecture.md) for the repository map, source-of-truth rules, and Skills/MCP boundary.

## 1. Choose the right owner

Before creating a skill, find the closest existing owner in the [skill catalog](../README.md), read its `SKILL.md`, and consult the [28-skill ownership audit](skill-audit.md). Extend that skill when the task belongs to its domain. Create a new skill only when it has a distinct user goal, reusable workflow, and clear routing trigger. Avoid splitting a workflow just to give one operation a separate name.

Use these boundaries:

- `blender-core` owns execution guidance, shared Blender conventions, API/version caveats, and routing to domain skills.
- Domain skills own Blender knowledge and reusable operations for one area of work.
- `blender-workflow-recipes` connects existing skills into end-to-end playbooks; it should not duplicate their implementation.
- `blender-pipeline-automation` owns repeatable batch/headless workflows.
- `blender-asset-qa` owns review steps and asset checks. Geometry work should finish with numerical checks and visual review.
- MCP servers own live-session transport and the tools they expose. Skills own task guidance, recipes, reusable logic, verification, and a headless route where possible. Keep MCP optional and describe needed capabilities without assuming a server name, tool name, port, or socket protocol.

Common overlap checks before adding files:

- [Clothing](../skills/blender-clothing/SKILL.md) owns garment construction, fit, and garment-specific weights; [simulation](../skills/blender-simulation/SKILL.md) owns physical cloth behavior and simulation setup.
- [Environment kits](../skills/blender-environment-kits/SKILL.md) owns environment assembly and its production checks; [geometry nodes](../skills/blender-geometry-nodes/SKILL.md) owns reusable procedural node workflows and node-tree construction.
- [Time of day](../skills/blender-time-of-day/SKILL.md) owns time-driven sky, sun, and mood setup; [lighting/lookdev](../skills/blender-lighting-lookdev/SKILL.md) owns lighting and visual development; [rendering](../skills/blender-rendering/SKILL.md) owns render engines, settings, and output.
- [Game optimization](../skills/blender-game-optimization/SKILL.md) owns budgets and optimization checks; [export pipelines](../skills/blender-export-pipelines/SKILL.md) owns target-specific packaging and export.
- [Asset QA](../skills/blender-asset-qa/SKILL.md) reports defects and review results; the domain skill that owns the asset or operation should implement the fix.
- Use [workflow recipes](../skills/blender-workflow-recipes/SKILL.md) to compose these owners into production workflows instead of creating another skill that duplicates their steps.

If ownership is unclear, propose the skill, its trigger, and its boundary in the PR description before adding files.

## 2. Make a small, reviewable change

1. State the user problem and the expected result in one or two sentences.
2. Identify the owning skill and the files that need to change. Prefer one workflow or behavior per PR.
3. Keep `SKILL.md` focused on routing and the steps an agent needs. Put longer explanations in `references/` and link them from the skill.
4. Put reusable Blender operations in the owning skill's `scripts/`. Keep a script's `run(...)` entry point returning a result dictionary, and document CLI usage and flags in its docstring. Use keyword arguments where they make the operation easier to call from both Python and CLI wrappers. Scene-changing behavior is valid; make its effects, required inputs, and safeguards explicit.

### Operation script contract

For each new or behaviorally changed operation script, its module docstring and owning `SKILL.md` must let a contributor answer these questions without reverse-engineering the implementation:

- What does the operation do, and which workflow owns it?
- What arguments does `run(...)` accept? Which CLI flags map to them?
- What result fields does it return, and what does success or partial failure mean?
- What Blender data or files can it read, create, update, or delete? What are the defaults?
- Which prerequisites or context apply (Blender version, add-on/extension, GPU, UI area, Object Mode, input files)?
- Can it run headless, live, or both? If live-only, what capability or context is needed?
- Which effects are destructive, and what explicit option, backup, or confirmation protects them?
- What happens when the same call is repeated with the same inputs: replace, update in place, add another result, or read only?

Keep this descriptive rather than forcing every script to use identical argument names or return keys. Put exact flags and result details in the script docstring; keep routing and the user-facing procedure in `SKILL.md`. Update the ownership audit and test map when the script changes its workflow boundary or test entry point.

Suggested docstring shape (adapt sections that do not apply):

```python
"""Short description of the operation.

Usage:
  blender -b file.blend -P operation.py -- [flags]

Parameters:
  objects: Objects to process; defaults to ...
  mode: ...

Returns:
  {"ok": bool, ...}; explain partial failures or warnings.

Effects:
  Reads ...; creates/updates ...; writes ...; deletes ... only when ...

Requirements:
  Blender 5.2+; live UI / add-on / GPU requirements, if any.

Safety:
  Read-only by default; mutations require ...; backup behavior ...
"""
```

Do not document an operation as read-only merely because its common invocation is; state which flags change that. If a field is intentionally omitted, the skill should still make the behavior clear.

### Repeat-call contract (idempotency)

Every scene-changing operation must define its repeat behavior. Idempotency means that repeating the same request reaches the same intended state without accumulating unintended objects, modifiers, node groups, actions, strips, files, or other datablocks. Not every useful operation must be idempotent: explicitly additive operations (for example, placing another decal) may add output, but must say so and expose a stable naming/ownership choice. Prefer `replace` or `update` for deterministic named outputs.

- Give generated data a narrow ownership marker or stable namespace. Clean up only data owned by that operation; never delete user data solely because its name shares a broad prefix.
- Before replacing a named object, material, action, or file, verify that it is owned by the operation. If it is not, fail clearly or require an explicit overwrite option.
- Repeated calls must not accumulate generated modifiers, node groups, animation tracks, or orphan datablocks. Preserve unrelated user links, data, and scene settings.
- State which inputs are intentionally non-repeatable (simulation bake, random seed, export destination, destructive apply) and whether repeating them overwrites or adds output.
- Add a regression check that invokes the same operation twice and compares the relevant scene/data counts and values. Also test that an unrelated user object with a colliding name is preserved or causes a clear refusal.

Classify the operation in its docstring and `SKILL.md` as one of: `read-only`, `replace`, `update`, or `additive`. `replace` and `update` should be idempotent for identical inputs; `additive` must describe how each invocation is distinguished and how the user can replace/remove its output.
5. Update `blender-core` routing and the public catalog when a new user-facing skill is added. Do not change `agents.json` for a skill-only change; it is for installer targets. Change it only when supported agent destinations or defaults change, then regenerate its maps.

Keep descriptions under 400 characters and skill bodies near or below 2,500 tokens. The validator enforces a larger hard ceiling, but that is not the writing target.

## 3. Preserve source-of-truth boundaries

- Edit `shared/_bpyx.py` or `shared/_proto.py` for common Blender helpers or the CLI wire marker. Then run `python3 tools/sync_shared.py`; never repair generated copies by hand.
- Edit `agents.json` only when installer destinations/defaults change. Then run `python3 tools/sync_agents.py`; do not edit generated installer target maps directly.
- Keep `@@JSON@@` as the repository's headless CLI result marker. It is not MCP JSON-RPC. A live MCP call should return its result through that server's tool contract.
- Do not implement an MCP server, client, or private socket transport in a skill. An agent can call an available MCP tool; the skill should still explain the headless path when the operation supports it.
- Do not make installed skill instructions depend on repo-level `docs/` files; installers ship skill directories, not contributor docs. Keep runtime references inside the owning skill's `references/`.
- Do not import scripts from a sibling skill. If a workflow composes skills, call their documented operations through explicit paths and name the required skill in the workflow instructions. Do not silently assume an optional skill is installed.
- Treat an open Blender scene as user data. Avoid changing unrelated data; back up before destructive work and describe any live-session requirements.

## 4. Verify the change

Run the checks that match the changed files:

```bash
python3 tools/validate_skills.py
python3 tools/sync_shared.py --check
python3 tools/sync_agents.py --check
python3 tools/run_tests.py core
```

The sync checks are needed when their corresponding sources change. Replace `core` with the relevant test-name filter. The validator checks skill metadata, descriptions and token budgets, local links, script references, Python syntax, presence of `run()` in scripts that import `bpy`, a direct test reference for every operation script, shared-copy synchronization, manifest versions, and catalog coverage. It does not prove a particular `run()` signature or behavioral coverage; consult the [script test coverage map](test-coverage.md) to find existing test entry points. The test runner uses Blender; report any skipped tests. Use Blender 5.3 for verification and keep changes compatible with Blender 5.2 LTS. Set `BLENDER_EXE` if Blender discovery needs an override; use `BAS_SKIP_GPU=1` on machines without a GPU when relevant.

Add or update focused tests for behavior changes. Include negative cases that match the operation, for example: missing object, invalid enum, missing file or path tool, no GPU, absent Clip Editor for tracking, or refusal of a destructive live operation without its explicit safeguard. Do not add irrelevant negative cases to every skill.

For geometry changes, finish with `blender-asset-qa` numerical checks and a visual review. For MCP-specific guidance, state which capability and server/version were actually tested; do not make one MCP a requirement for unrelated skills.

## 5. PR checklist

- [ ] The change has one clear user problem and a named owning skill.
- [ ] Existing skills were checked for overlap; routing and catalog are updated if needed.
- [ ] `SKILL.md` is concise, its trigger is distinct, and linked references/scripts exist.
- [ ] Operation scripts document usage, expose `run(...)` returning a result dictionary, and state scene effects and safeguards.
- [ ] Shared helpers or installer maps were changed only at their source of truth and regenerated.
- [ ] MCP remains optional; any live capability is described generically and the headless alternative is clear where applicable.
- [ ] Relevant validation, sync checks, and focused tests were run; Blender/API claims were checked against 5.3 and remain compatible with 5.2 LTS.
- [ ] Geometry work includes asset QA and visual review.
- [ ] The PR description lists user-visible behavior, verification performed, and known limitations.
