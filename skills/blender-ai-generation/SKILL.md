---
name: blender-ai-generation
description: AI 3D generation into Blender with the Meshy API - text-to-3D or image-to-3D (latest model, Meshy 7.5) as a textured GLB, imported clean - transforms applied, real-world height, bottom on the origin, own collection. Use to generate a mesh, prop, character base or placeholder from a text prompt or reference image instead of modeling it from scratch.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# AI 3D generation (Meshy)

The execution model is in `blender-core`. Generated meshes are a starting point: always run `blender-asset-qa` afterwards, and follow the [generated asset workflow](../blender-core/references/workflows.md#downloaded-or-generated-asset) to clean them up.

## Setup
- An API key from https://www.meshy.ai/settings/api in `MESHY_API_KEY` (environment of the Blender process). Never write the key into a script or `.blend`.
- Each task costs credits (https://docs.meshy.ai/api/pricing). Mesh only (`--no-texture`) is cheaper. Iterate on the prompt with `--no-texture`, then texture the one you keep.

## One call each
```
scripts/meshy_generate.py -- --prompt "a weathered wooden treasure chest with iron bands" --height 0.6 --name SM_Chest --save //chest.blend
scripts/meshy_generate.py -- --image //ref/robot.png --height 1.8 --pose a-pose --name Robot_src
scripts/meshy_generate.py -- --prompt "a low poly pine tree" --ai-model meshy-t2.5 --polycount 3000 --no-texture
scripts/meshy_generate.py -- --model //meshy/chest.glb --height 0.6     # re-import a download, no API call
```
```python
import meshy_generate; print(meshy_generate.run(prompt="a red mailbox", height=1.2, name="SM_Mailbox"))  # live/MCP
```
Outside Blender, `python scripts/meshy_api.py --prompt "..." --out model.glb` only downloads the file.

## meshy_generate.py
- Sends one task to `POST /openapi/v2/text-to-3d` (`--prompt`) or `/image-to-3d` (`--image`: local file, URL or data URI), polls `GET /openapi/v2/tasks/{id}` until it finishes (usually 1-3 min, `--timeout`), and downloads the GLB to `--out` (default `//meshy/<prompt>.glb`). Meshy deletes task files after 3 days, so keep the download.
- Import: bakes every transform into the mesh data, drops the glTF empties, scales to `--height` meters, centers X/Y and puts the bottom at Z=0, then links the meshes into a collection named `--name`. It returns task id, credits, file, objects, tris and dimensions.
- Defaults: `--ai-model latest` (Meshy 7.5) and `--texture-model meshy-7` (PBR with `--pbr`, `--texture-prompt` for the look). `meshy-6-lite` is cheaper for drafts; `meshy-t2.5` builds a clean triangle mesh at `--polycount`. `--topology quad` remeshes to quads (not with Smart Topology models).
- Standard models return the raw mesh, which is dense (a test chest from `latest` had 2.27M tris). `--polycount` (or `--topology`) on a standard model also remeshes it to that face count (100-300000).
- Errors come back as `{"ok": false, "error": ...}` with the API message, e.g. `HTTP 402` (out of credits) or a failed task's `task_error`.

## Prompting
- Describe one object: shape, material, style, and condition ("a rusty sci-fi crate with glowing blue panels, game asset"). Leave out the background, lighting and camera.
- Image-to-3D works best with one object on a plain background, seen from the front or 3/4. Use `--pose a-pose` or `t-pose` for characters you will rig.

## After generating
1. `qa_check.py --profile game` (in `blender-asset-qa`). Typical findings are floating debris, inverted islands, and duplicate verts.
2. Over budget: `make_lods.py` or `auto_retopo.py` (see `blender-game-optimization`, `blender-retopology-uv`). Characters: retopo, then `blender-character-rigging`.
3. Materials import as Principled BSDF with the baked maps. Check color spaces per `blender-pbr-materials`.
