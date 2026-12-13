---
name: blender-asset-qa
description: Inspect a Blender mesh for z-fighting, floating parts, flipped normals, holes, UV defects, skin weights, missing textures, text objects and font glyph coverage. Use to review geometry or produce multi-angle visual checks before delivery.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Mesh and asset review

Inspect one coherent asset at a time. Include parts whose contacts matter. Exclude unused high-poly sources, cages, cutters and alternate LODs. A book and its cover can be checked together. A row of unrelated props will produce meaningless separation reports.

## Get measurements and images

```bash
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool qa_check --require-pass -- --objects Body Handle --profile game
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool review_shots -- --objects Body Handle --mode material --res 512 --out //review/material.png
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool review_shots -- --objects Body Handle --mode wire --views front right three_quarter --out //review/wire.png
```

Read `ok`, `pass`, `errors`, `warnings`, `skipped` and the per-object counts. `ok` reports execution. A successful review requires no errors and no automatic skips. With `--require-pass` a completed but rejected review exits 3. If asked only to audit, return findings without editing the asset.

| Profile | Intended interpretation |
|---|---|
| `game` | Evaluated topology and geometric contact, source UVs, weights, scale and materials. Open boundaries can be intentional. |
| `render` | Visual problems and missing materials. Tolerates some topology that an engine or printer cannot use. |
| `print` | Closed, consistent shells with no open boundaries, wire edges or degenerate faces. Separately check wall thickness, clearances and slicer output. |
| `roblox` | Per-mesh budget, closed topology, one in-range UV set, no n-gons and influence limits. Check avatar or accessory rules separately. |

Inspect the returned `sheet` and individual `views`. Use `random` for part boundaries, `wire` for topology, `solid` for silhouette and `material` for image placement. Workbench material previews do not evaluate the full shader. Compare the final lighting in a real render when appearance matters. Use a live viewport if available.

## Check text and fonts

Use `font_coverage` to confirm a TTF or OTF font contains every glyph a text object needs. Pass a font file, sample text and the exact text objects:

```bash
python skills/blender-core/scripts/run_in_blender.py --blend asset.blend --tool font_coverage -- --font FONT.ttf --text "Tiếng Việt" --objects Label
```

`pass` is true only when a font was checked and none of the requested characters is missing. Read each `fonts` entry: `checked` counts the requested characters, `missing` lists absent glyphs with their codepoints, and `codepoints` counts the font's mapped characters. Only TTF and OTF are accepted. WOFF, WOFF2 and TTC collections are rejected with a message in `errors`. A packed font is read from its packed bytes, so `--font` is not needed when passing `--objects`. Without `--objects` every text object in the scene is checked against its own font.

## Prioritize defects

| Finding | What to check before editing |
|---|---|
| `zfighting` | Locate same-facing overlapping planes. Remove duplicates, change the panel construction or give a decal deliberate clearance. |
| `back_to_back` | Opposite faces can be a valid contact. Delete only hidden surfaces whose removal will not open a required closed shell. |
| `floating` or `enclosed` | Check intended attachment, origin, parent and gap. Inspect the reported center and part from several angles. Separate eyes, buttons or internal parts can be valid. |
| `inside_out_islands` or `inconsistent_normals_edges` | Inspect winding, face orientation and internal walls. Correct the affected region and recheck tangents. |
| Boundary, non-manifold or wire edges | Distinguish an intentional open sheet from a hole or duplicate interior face. Inspect caps before filling. |
| Duplicate vertices, loose geometry or zero area | Find the smallest intentional gap before choosing a merge distance. Preserve authored seams, split normals and morphs. |
| Unapplied or negative scale | Check parent and armature transforms before baking. Mirrored transforms can change winding downstream. |
| Zero-area, missing or overlapping UVs | Check the active layer and whether the set is unique, tiled, mirrored or a lightmap. See `blender-retopology-uv`. |
| Empty material slot or missing image | Check face assignments, packed images and library-relative paths. Verify scalar maps and normal data are Non-Color. |
| Unweighted vertices or excessive influences | Inspect deform groups and the Armature modifier with `rig_check`. Confirm weights in extreme poses. |

## State coverage precisely

Geometry checks use evaluated meshes unless `--no-modifiers` is set. UV, material and vertex-group diagnostics use source data. The UV overlap estimate uses a coarse per-mesh raster. It cannot certify a shared atlas. Proximity tests sample triangles and islands, so inspect near-tangent details manually.

`--eps` controls near-coplanar distance and `--tol` controls attachment tolerance in scene units. Match the physical scale of the asset. Above `--max-tris` (300,000 by default) overlap and detachment checks are skipped. Inspect individual parts and neighboring interfaces, or deliberately raise the threshold with sufficient memory. Avoid claiming full coverage from a partial check.

Report concrete defects by object, measured size or triangle count, supported exceptions and residual uncertainty. If repair was requested, rerun on the **saved** result. For exported files use `blender-interchange-qa` as well.
