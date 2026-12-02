# Blender Agent Skills: agent instructions

This repo contains Agent Skills (`skills/<name>/SKILL.md`, agentskills.io format) for **Blender 5.2 LTS+**, verified on 5.3. Codex, OpenCode, Gemini CLI, Copilot and Cursor read them from `.agents/skills`; Claude Code reads them from `.claude/skills` (see `install/`).

## Using the skills
- Start any Blender task with `skills/blender-core/SKILL.md`. It routes to the specialized skill and defines how to run code: live through an available MCP Python-execution tool (the server and tool name vary by setup), or headless with `python skills/blender-core/scripts/run_in_blender.py <script.py> -- <args>`.
- Run the relevant skill operation script; don't read its implementation unless you are changing it. Operation scripts document their CLI flags and emit a compact JSON result. Core helpers and the runner under `blender-core/scripts/` are support modules and don't all expose that CLI contract.
- Load a skill's `references/*.md` only when the SKILL.md points you there.
- Always finish geometry work with `skills/blender-asset-qa` (numbers + a visual check).

| Skill | Use for |
|---|---|
| blender-core | execution, 5.x API rules, routing (start here) |
| blender-scene-setup | units, naming, collections, linking, asset libraries |
| blender-hardsurface-modeling | bevels, booleans, weighted normals, props |
| blender-sculpting | organic forms, multires, procedural sculpt ops |
| blender-retopology-uv | retopo, UVs, texel density |
| blender-pbr-materials | Principled BSDF, texture sets, color spaces |
| blender-texturing | wear/grime/dust layers, decals, trims, painting |
| blender-texture-baking | normal/AO/curvature/ID bakes, ORM |
| blender-geometry-nodes | procedural modeling, JSON node-tree builder |
| blender-character-rigging | Rigify, skinning, game skeletons |
| blender-facial-shapekeys | ARKit 52, visemes, correctives |
| blender-animation | actions/slots, NLA, mocap retarget, loops, bake, root motion |
| blender-clothing | garments, weights, body masking, morphs, poke check |
| blender-hair-grooming | hair curves, node assets, hair cards |
| blender-game-optimization | budgets, LODs, draw calls |
| blender-export-pipelines | Roblox, Unity, Unreal, Godot, web, USD |
| blender-rendering | Cycles/EEVEE, color management, batch |
| blender-lighting-lookdev | lights, HDRI, cameras, turntables |
| blender-stylized-npr | toon shading, outlines, Line Art, Grease Pencil |
| blender-environment-kits | terrain, scatter, modular kit checks |
| blender-video-editing | VSE edits, motion tracking |
| blender-simulation | rigid body, cloth (classic + 5.2 nodes), fluids |
| blender-time-of-day | sky/sun/moon by time, night, fog, moods |
| blender-weather-fx | rain, snow, wetness, puddles, lightning |
| blender-addon-development | extensions, operators, UI |
| blender-pipeline-automation | headless batch, conversion, CI |
| blender-asset-qa | review gate: z-fighting, floating parts, normals, UVs, weights |
| blender-workflow-recipes | end-to-end playbooks |

## Working on this repo
- For the project map, contribution workflow, sources of truth, and the Skills/MCP boundary, see [docs/architecture.md](docs/architecture.md).
- For user install/update/uninstall paths across supported agents and optional MCP setup, see [docs/installation.md](docs/installation.md).
- For the step-by-step skill change workflow and PR checklist, see [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).
- Shared helper: edit `shared/_bpyx.py` or `shared/_proto.py` only, then run `python3 tools/sync_shared.py`.
- Installer targets: edit `agents.json` only, then run `python3 tools/sync_agents.py`.
- Checkout entry points: `install/install.sh` and `install/install.ps1`; edit these when changing install/uninstall behavior.
- Validate: `python3 tools/validate_skills.py` (metadata, token budgets, links, script references, syntax, shared copies, and catalog coverage; see the contribution guide for its limits).
- Test: `python3 tools/run_tests.py [filter]` (needs Blender 5.3 or 5.2 LTS; set `BLENDER_EXE` if it isn't found). Set `BAS_SKIP_GPU=1` on machines without a GPU.
- Keep each SKILL.md ≤ ~2.5k tokens and each description ≤ 400 chars. Verify every API claim against a running Blender 5.3 before writing it, and keep scripts working on 5.2 LTS.
- `run_in_blender.py` is a thin CLI; Blender discovery + path translation are in `blender_env.py`, skill-path conversion in `paths.py`, wire protocol in `shared/_proto.py`.
