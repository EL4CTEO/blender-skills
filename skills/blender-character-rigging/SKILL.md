---
name: blender-character-rigging
description: Build and fit Blender armatures, Rigify metarigs and game skeletons. Use for IK/FK, skinning, weight painting, deform bones and stress poses when a mesh collapses at the joints.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.2"
---

# Rigging and skinning

Identify the working skeleton, deform skeleton, rest pose and target profile. Reuse an existing rig when the job is weight repair or animation. Generating a new skeleton changes how meshes, constraints and actions refer to bones.

## Fit a Rigify character

```bash
python skills/blender-core/scripts/run_in_blender.py --blend body.blend --tool rigify_build -- --add basic_human --fit Body --save metarig.blend
```

`--fit` scales a metarig. It cannot infer anatomical pivots. Check feet, knee bend, femoral heads, pelvis, shoulders, elbows and wrists in orthogonal X-ray views. Place joints inside the volume and give elbows and knees a slight bend in the desired IK plane. Preserve a matching A or T rest pose for the intended retargeter. Use `human` for a detailed face or `basic_human` with separate facial shapes.

Save the fitted edits as `fitted.blend` before generating.

```bash
python skills/blender-core/scripts/run_in_blender.py --blend fitted.blend --tool rigify_build -- --metarig META_Body --generate --save control.blend
```

Read the returned `rig` name. The examples below assume the generated rig is named `rig`. Use the actual value. Keep the metarig for regeneration. Rigify uses control bones for animation, `DEF-` for deformation and `ORG-` and `MCH-` for internal functions. Rigify generation requires the metarig to be selected and active.

## Bind and check weights

```bash
python skills/blender-core/scripts/run_in_blender.py --blend control.blend --tool bind_mesh -- --armature rig --meshes Body --limit 4 --save skinned.blend
python skills/blender-core/scripts/run_in_blender.py --blend skinned.blend --tool rig_check -- --armature rig --meshes Body --profile game
python skills/blender-core/scripts/run_in_blender.py --blend skinned.blend --tool stress_poses -- --armature rig --save stress.blend
```

`bind_mesh` replaces existing Armature modifiers on named meshes. Preserve painted weights before rebinding. Auto uses bone heat and falls back to voxel-proxy transfer when too many vertices remain unweighted. `--method proxy` requests transfer directly. Check the returned method, unweighted vertices, maximum influences and actual joint motion.

`rig_check --fix` cleans, limits and normalizes deform groups. It preserves unrelated masks and reports groups without bones. Verify that your character has the right armature before applying it. A sampled symmetry warning can reflect an intentional asymmetry.

| Pose | Inspect | Typical correction |
|---|---|---|
| 1, rest | Double transforms or detached clothing | Check parent inverse, scale and Armature modifier order |
| 10, arms raised | Shoulder collapse, moving chest | Spread clavicle and upper-arm influence across support loops |
| 20, elbows bent | Creasing, forearm twist | Adjust outer bend falloff, twist distribution or a corrective |
| 30 and 40, knee lift and crouch | Pinched knee, hip volume, feet | Move the pivot and refine the thigh-to-pelvis transition |
| 50, torso and head turn | Neck shear and sliding accessories | Check spine roll and rigid attachment weights |

Read `missing_roles`. A missing bone means the corresponding motion was never tested. Review the actual evaluated mesh. Keep stress poses in a separate file. `--clear` removes the generated test action and restores the previous action, recorded IK/FK controls and original range if unchanged. Do production work from `skinned.blend`.

## Prepare a destination skeleton

- For `--rig rig --game-skeleton` use a copy of the validated bind. The script creates a constrained root and deform hierarchy, strips `DEF-` unless `--keep-prefix`, redirects Armature modifiers and may reparent the meshes. It refuses to delete an existing game rig. Use the returned `game_skeleton.name`.
- Check one intended root, rest transforms, roll and consistent side suffixes. The local Y axis follows the bone. Use bone collections and `pose_bone.select` or `edit_bone.select` in 5.x.
- For Unity inspect `profile.humanoid_map`. For Unreal verify retarget chains and root motion. For Roblox R15 use the target template and `blender-export-pipelines/references/roblox.md`. A generic generated hierarchy does not establish compliance.
- Drive correctives from local joint rotation where needed. Verify zero influence at rest, full influence at the extreme and interpolation between. Recreate drivers in the destination or bake supported channels.

Bake from controls with `blender-animation`. Run `rig_check` on the game skeleton, inspect constraint warnings and visually compare deformation on the same poses. Verify delivered skin and motion with `blender-export-pipelines`.
