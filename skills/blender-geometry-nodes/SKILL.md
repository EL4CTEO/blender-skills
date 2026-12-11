---
name: blender-geometry-nodes
description: Build or debug Blender Geometry Nodes tools, procedural modifiers, fields and attributes. Use to inspect sockets, wire a node tree from JSON, instance geometry, or work with repeat and simulation zones.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Geometry Nodes

Choose the representation first. Keep repeated parts as instances for distribution and layout. Realize a small sample before per-vertex operations or when the destination requires one mesh. For a preset terrain or biome layer use `blender-environment-kits`. For a trained point cloud use `blender-gaussian-splats`.

## Inspect and build

```bash
python skills/blender-core/scripts/run_in_blender.py --tool gn_builder -- --describe GeometryNodeSubdivideMesh GeometryNodeSetShadeSmooth
```

Read socket names, property choices and errors from the installed build. Inspect dynamic sockets **after** setting the node's mode or data type. The following complete `subdivide.json` works on a mesh named Panel.

```json
{
  "name": "GN_PanelResolution",
  "inputs": [["Geometry", "GEOMETRY"], ["Steps", "INT", 1, {"min": 0, "max": 4}]],
  "outputs": [["Geometry", "GEOMETRY"]],
  "nodes": {"sub": ["GeometryNodeSubdivideMesh"]},
  "links": [["in.Geometry", "sub.Mesh"], ["in.Steps", "sub.Level"], ["sub.Mesh", "out.Geometry"]]
}
```

```bash
python skills/blender-core/scripts/run_in_blender.py --blend panel.blend --tool gn_builder -- --spec subdivide.json --apply Panel --set Steps=2 --save procedural.blend
```

`--apply` attaches an editable modifier. In Python the keyword is `apply_to`. Check `evaluated`, `node_warnings` and a visual sample. A single input quad at Steps=2 should become 16 faces. Check a second value and verify the source mesh stayed intact. Empty mesh counts can be valid for instance-only or curve outputs.

## Author a specification

- Choose `tree` as `geometry`, `shader` or `compositor`. For a shader material supply `material`. For a node group supply `name`. The builder stages a candidate before replacing a generated tree. A new spec needs a unique name. Reusing the name of a managed group can affect all its users.
- Each node is `[type, properties, input_defaults, item_collections]`. Trailing fields are optional. Link `node.socket` references. Use stable IDs without dots, and use `in` and `out` for group I/O. Prefer enabled socket names or identifiers. Numeric indices depend on the exact build and mode.
- Set interface values with `--set Density=20 Seed=3 Mask=@paint_mask` only when those sockets exist. Object, material, image and collection names resolve to typed datablocks. Quote assignments containing spaces.
- Since 5.2, get an exposed input with `getattr(mod.properties.inputs, socket.identifier)`. Assign `.value` or, for a field, `.type = "ATTRIBUTE"` and `.attribute_name`. Indexing the modifier with a guessed `Socket_2` key can leave the actual value unchanged.
- See [tested JSON recipes](references/recipes.md) for scatter, a cable profile, a repeat zone, a height attribute and a material. Use `blender-compositing` to add a scene effect to a compositor stack.

## Diagnose the data flow

| Observation | Check |
|---|---|
| A mask changes after subdivision | A field evaluates in the consuming node's context. Capture it before changing topology or explicitly evaluate on the original domain. |
| UVs or colors disappear | Store the intended attribute by name and domain. UVs belong on face corners. Verify the evaluated result and importer support. |
| Instances jump when density changes | Use stable IDs and an exposed seed. Index alone changes when elements reorder. |
| The graph consumes too much memory | Estimate generated elements before realization. Bound repeat counts, crop grids and isolate one branch at a time. |
| A node input appears missing | Check the selected mode and enabled sockets. Compare and Random Value changed in 5.2. Import PLY outputs `Geometry` in 5.3. |
| Sampled image values differ between builds | Check color space and compare with 5.3.1, which fixes the Geometry Nodes Image Texture color-space issue. |

Use repeat zones for bounded iterations and simulation zones for previous-frame state. Pair input and output via `pairs`. Declare evolving values on the output with `repeat_items` or `state_items`. For temporal state, bake and reopen the cache. Use lists for explicit collections of values, bundles for grouped data, and SDF grids for volume operations when their resolution cost is justified. Verify supported node types with `--describe` before composing an unfamiliar graph.
