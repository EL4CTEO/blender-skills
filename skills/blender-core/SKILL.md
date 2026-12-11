---
name: blender-core
description: Foundation for any Blender 5.2+ task an agent drives - MCP-first execution in the user's open Blender (Blender Lab blender-mcp) with a headless CLI fallback, context overrides, locale-safe node lookup, enum discovery, 5.x API changes, verification. Use first for any Blender, bpy, .blend or 3D-asset request; routes to the specialized blender-* skills.
license: MIT
compatibility: Blender 5.2 LTS or newer, verified on 5.3. Blender Lab blender-mcp for live sessions; the headless CLI is the fallback.
metadata:
  author: blender-agent-skills
  version: "1.2.0"
---

# Blender Core (5.2 LTS+, 5.3)

## Route to the specialized skill
| Task | Skill |
|---|---|
| Units, collections, naming, linking, asset libraries | `blender-scene-setup` |
| Hard-surface modeling, bevels, booleans, normals | `blender-hardsurface-modeling` |
| Sculpting, multires, remesh | `blender-sculpting` |
| Retopology, UV unwrap, texel density | `blender-retopology-uv` |
| PBR materials, color spaces, texture sets | `blender-pbr-materials` |
| Wear, grime, dust, decals, trim sheets, texture painting | `blender-texturing` |
| Baking high→low maps (normal, AO, curvature, ...) | `blender-texture-baking` |
| Geometry Nodes, procedural modeling | `blender-geometry-nodes` |
| Body rigging, Rigify, weight painting | `blender-character-rigging` |
| Face rig, shape keys, ARKit, visemes | `blender-facial-shapekeys` |
| Keyframes, actions, NLA, mocap retarget, loops, root motion | `blender-animation` |
| Garments, layered clothing, body poke-through | `blender-clothing` |
| Hair, fur, grooming, hair cards | `blender-hair-grooming` |
| Poly budgets, LODs, draw calls, cleanup | `blender-game-optimization` |
| Export: glTF/FBX/USD to Roblox, Unity, Unreal, Godot, web | `blender-export-pipelines` |
| Cycles/EEVEE settings, compositor, batch render | `blender-rendering` |
| Lighting, HDRI, camera, turntable | `blender-lighting-lookdev` |
| Toon/cel/anime shading, outlines, Line Art, Grease Pencil | `blender-stylized-npr` |
| Terrain, biome scatter, modular kits | `blender-environment-kits` |
| Video editing (VSE), motion tracking, camera solve | `blender-video-editing` |
| Time of day, night, sunset, fog, mood (cyberpunk, horror...) | `blender-time-of-day` |
| Rain, snow, wet surfaces, puddles, lightning, dust/embers | `blender-weather-fx` |
| Cloth, rigid body, fluids, hair, GN physics | `blender-simulation` |
| Writing add-ons / extensions | `blender-addon-development` |
| Batch/headless pipelines, file conversion | `blender-pipeline-automation` |
| Checking a mesh/asset before delivery (always) | `blender-asset-qa` |
| End-to-end playbooks (prop, character, Roblox, product shot) | `blender-workflow-recipes` |

## Execute
Runtime order for every task: **MCP first → CLI fallback → stop and ask.**
1. **MCP first** — the Blender Lab `blender-mcp` server drives the user's open Blender. Prefer it: the user sees the work, and viewport screenshots are available.
2. **CLI fallback** — only when no MCP server is connected, or the MCP call fails with a connection/tool error. Say so out loud before switching ("no live MCP session, running headless"). Headless edits are invisible in an open Blender.
3. **Stop and ask** — anything else (MCP connected but the tool failed for another reason, no Blender found, ambiguous target): don't guess and don't fall back silently.
Never run the headless runner while a live session is attached, unless the user asks for a separate background job.

| Need | `blender-mcp` tools |
|---|---|
| Inspect the scene | `get_objects_summary`, `get_object_detail_summary`, `get_blendfile_summary_*` |
| See it | `jump_to_view3d_object_by_name` → `get_screenshot_of_area_as_image`; `render_viewport_to_path` for a file |
| Run code | `execute_blender_code` — last resort, after the inspect tools and the skill scripts |

**Live**: work in small steps. `execute_blender_code` runs in a **fresh namespace** (re-`import` every call; modules stay cached in `sys.modules`, `reload` only after editing a script) and expects `result = {...}`:
```python
import sys, importlib; sys.path.insert(0, r"<skills_dir>/blender-asset-qa/scripts")
import qa_check; importlib.reload(qa_check)
result = qa_check.run(objects=["Chair"])
```
Save with `bx.save(path)` (`_bpyx`, **(1.5.0)**); until then `bpy.ops.wm.save_as_mainfile(filepath=..., copy=True)`. `--save` belongs to the headless runner only.
**Headless fallback** (any agent with a shell): prints only the script's JSON (`@@JSON@@` lines):
```
python3 <skills_dir>/blender-core/scripts/run_in_blender.py --blend in.blend <script.py> -- --objects Chair --save out.blend
python3 <skills_dir>/blender-core/scripts/run_in_blender.py --expr "import bpy; print(len(bpy.data.objects))"
```
Runner flags **(1.5.0)**: `--disable-autoexec` (opt-in; use it for an untrusted `.blend`) and `--timeout` (default 1800 s, `0` disables — raise or disable it for long bakes/renders). Until then, pass `--disable-autoexec` to `blender` yourself (raw form below).
**Windows + Git Bash**: call `run_in_blender.py` normally, with no `MSYS_NO_PATHCONV=1` prefix and no `cygpath`: it undoes Git Bash's path rewriting itself (`//out.png` → `/out.png`), so `~/.claude/skills/...` paths and `//` blend-relative paths both work. Calling `blender` directly from Git Bash is not covered: write `//out.png` as `//./out.png` there, or go through `run_in_blender.py`.
**WSL2 + Windows Blender**: `python3`; auto-finds `blender.exe` under Windows `Program Files`, `Steam`, and `%LOCALAPPDATA%` on `/mnt/<drive>`. `BLENDER_EXE` remains an override (`/mnt/c/...` or `C:\...`). WSL paths passed to Windows `blender.exe` are converted with `wslpath`; no user wrapper is needed.
Raw form: `blender -b --factory-startup in.blend --python-exit-code 1 -P x.py -- args` (put `--disable-autoexec` before the blend path for an untrusted file). Every script here exposes `run(**kw) -> dict` and the same flags after `--`.
**First call in a session**: `scripts/env_report.py`, which returns the version, engines, GPU, add-ons, units, color management and scene counts.

## Visual check
1. Quick viewport screenshot (live): `jump_to_view3d_object_by_name`, then `get_screenshot_of_area_as_image` of the 3D Viewport.
2. Review sheets (live or headless): `blender-asset-qa/scripts/review_shots.py` with `--mode solid|random|wire|material` (`solid` = shading, `random` = one color per part, `wire` = topology, `material` = textures/slots). Live: call it through `execute_blender_code` and read `result["sheet"]`; headless: through `run_in_blender.py`. Open the returned PNG.

## Rules
Rules marked **(1.5.0)** are enforced by the 1.5.0 hardening; until it ships nothing stops you, so follow them by hand.
- **Data API over operators**: use `bpy.data`, `bmesh`, `mesh.attributes`, and `foreach_get/set` with numpy. Operators depend on context and selection, and many need a 3D View, which background mode doesn't have.
- If an operator is unavoidable: `with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]): bpy.ops...`. Check that the result is `{'FINISHED'}`.
- **Edit mode isolation**: `ob.data` isn't updated while in Edit Mode. Use `bmesh.from_edit_mesh` + `bmesh.update_edit_mesh`, or switch to OBJECT mode before reading.
- **Nodes**: find them by `type` (`n.type == "BSDF_PRINCIPLED"`), never by `name`, because names are localized. Sockets by English name or `identifier` are fine.
- **Enums**: read the valid values with `[i.identifier for i in T.bl_rna.properties[p].enum_items]`. Dynamic enums (`render.engine`, `view_transform`, `scene.view_settings.look`) under-report, so assign them inside `try/except TypeError` (the message lists the valid values).
- **Engines**: `BLENDER_EEVEE`, `CYCLES`, `BLENDER_WORKBENCH`. Cycles device: `scene.cycles.device = "GPU"` + preferences `compute_device_type`.
- **Evaluated data**: use `ob.evaluated_get(depsgraph)`, then `.to_mesh()`, then always `.to_mesh_clear()`. Call `view_layer.update()` before reading `matrix_world` after a change.
- **Freed data**: applying or removing a modifier, or removing an object or ID, frees it. Collect names first (`[m.name for m in ob.modifiers]`) and never touch the old Python reference afterward, because it returns garbage or crashes.
- **Never trust default names** ("Cube.001"). Keep object references, rename explicitly, and look objects up via `bpy.data.objects[name]`.
- **Scale**: 1 unit = 1 m. Apply rotation/scale (`transform_apply`) before bevels, modifiers with distances, rigging, physics, baking and export.
- **Paths**: `bpy.path.abspath("//textures/x.png")` resolves relative to the .blend. Save explicitly; use `save_as_mainfile(filepath=..., copy=True)` for backups.
- **Live sessions are the user's work**: never `read_factory_settings`, never delete data you didn't create, and save a backup copy before destructive batch edits.
- **No installs during a task**: never install Python packages, add-ons or Blender builds (package managers, downloads). That is host/CI setup, done by the user.
- **Explicit targets** **(1.5.0)**: mutating scripts refuse to run without `objects=[...]` or `all=True`; read-only scripts keep "selected, else every visible object". Until then, always pass `objects` yourself: an omitted target set still means "selected, else every visible object".
- **Guard flags** **(1.5.0)**: scripts refuse to delete or replace data they didn't create unless `force=True`, and refuse to overwrite an existing output file unless `overwrite=True`. Until then, check what you delete and what you write, and pass the flag the error names once it exists.
- **Untrusted `.blend`**: open it headless with `--disable-autoexec` in the raw `blender` command (the runner flag arrives in 1.5.0).
- **GPU module in background**: call `gpu.init()` first (5.2+). `bgl` no longer exists.
- **Big meshes**: no per-vertex `bpy.ops`. Use numpy `foreach_get` (see references/bpy-patterns.md).

## 5.x API changes that break old tutorials/LLM memory
`action.fcurves` → channelbags · `scene.node_tree` → `scene.compositing_node_group` · `material.use_nodes` is deprecated (new materials already have nodes) · `mod["Socket_2"]` → `mod.properties.inputs.Socket_2.value` (5.2) · `BLENDER_EEVEE_NEXT` → `BLENDER_EEVEE` · Boolean `FAST` → `FLOAT` · bone layers → bone collections · `bl_info` add-ons → extensions (`blender_manifest.toml`) · `bpy.props` values are no longer dict-accessible (`scene["cycles"]`) · 5.3: compositor effects stack, glTF WebP options → compressed-image options, VSE `EXPAND` → `RIPPLE`. Full table: [references/api-changes-5x.md](references/api-changes-5x.md).

## Verify (required before saying "done")
1. Numbers, not adjectives: report tris, objects, materials, dimensions (`ob.dimensions`) and the output files written.
2. Geometry changed → run `blender-asset-qa` `qa_check.py` (z-fighting, detached parts, non-manifold, flipped normals, scale).
3. Look at it: follow **Visual check** above (viewport screenshot live, `review_shots.py` sheets in both modes).
4. Re-read your own output: confirm that exported files exist and that their size is non-zero.

## References
- [references/api-changes-5x.md](references/api-changes-5x.md): 4.x→5.3 migration table. Load it when code fails with AttributeError/KeyError.
- [references/bpy-patterns.md](references/bpy-patterns.md): verified snippets for bmesh, attributes, numpy, temp_override, depsgraph, drivers, append/link, handlers and timers.
