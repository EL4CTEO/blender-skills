---
name: blender-hair-grooming
description: Groom hair, fur or a beard on a Blender surface. Use for scalp masks, guide curves, interpolated children, curl, clumping, strand materials or game hair cards and their texture atlas.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Hair, fur and cards

Choose a deliverable before setting density. Native curves keep editable guides and children. Cards trade strand detail for a texture atlas and explicit overdraw cost. Decide how close the nearest camera gets and whether the hair must follow deformation, simulate, or remain static.

## Start with the scalp

The emitter needs usable UVs and a density mask. Paint a scalp or beard vertex group with soft boundaries. Check non-overlap, head scale and normals. Inspect the topology before attaching guides. Changing the emitter after grooming can detach roots.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend head.blend --tool groom -- --surface Head --mask Scalp --name Hair --length 0.15 --density 2000 --children 150000 --viewport 0.15 --clump 0.5 --seed 7 --save groom.blend
```

Read `hair`, `surface_modifiers`, `modifiers`, `curves`, `length_mean_m` and `root_gap_max_m`. Use the returned hair name. The counts reflect the evaluated viewport amount. Inspect a final-density patch before estimating render memory. A zero count suggests an empty mask, wrong surface, attachment UVs or too few guides for the area.

## Direct the shape

1. Set the silhouette with a few broad guide masses. `--density` and `--children` are densities per area. Check real head size before scaling either. Vary density by growth region. Keep strands off eyelids and ears.
2. Style guides with Curves Sculpt using Comb, Puff, Slide, Grow/Shrink and Smooth in a live 3D View. Groom roots along the growth direction. A uniform procedural droop cannot describe a part, a curl break or a swept fringe by itself.
3. Inspect the editable Generate, Interpolate, Clump, Curl, Displace, Shrinkwrap, Noise and Profile stages. Toggle one at a time to locate a kink. The helper uses a guide distance near 10% of hair length with a 0.004 minimum. A clump radius too large for the emitter collapses the hair into sparse bundles.
4. Tune the strand radius against actual pixel coverage. At scale 1, `--radius 0.00005` gives a fine strand. Balance fewer children with thickness and check the silhouette against both light and dark backgrounds. For short fur start with `--length 0.025 --droop 0.3 --clump 0.3`.
5. The generated Principled Hair material uses Chiang and melanin. Increase melanin for darker hair and vary roughness to widen highlights. Judge under a rim light and the actual key, then scrub a turn or head movement to catch floating roots.

## Convert to game hair

```bash
python skills/blender-core/scripts/run_in_blender.py --blend groom.blend --tool groom -- --cards Hair --card-count 150 --card-width 0.012 --atlas-columns 8 --atlas-res 2048 --out //textures --save cards.blend
```

The tool samples spatially separated evaluated strands and builds tapered ribbons. V runs from root 0 to tip 1. The atlas uses generated strand clumps, with color and alpha in `BC` plus linear `RootTip` and `ID` data. Inspect the actual atlas before matching color to the groom. Use `card_count`, `tris` and the written paths to verify the result.

Build coverage first with broad underlayers, then break the outline with finer locks. Inspect lateral views for edge-on gaps, flips, alpha fringes and excessive overlap. Validate the target's alpha test, two-sided shading and texture mips. Parenting cards alone will not reproduce every scalp deformation. Transfer appropriate weights and check them in motion.

For strand delivery verify the target's Alembic or USD curve representation, expected attributes and guide requirements by re-importing. For dynamics, bake and reopen the simulation cache before reviewing the animation with `blender-simulation`.
