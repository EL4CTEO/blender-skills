---
name: blender-animation
description: Animate Blender objects and rigs with keyframes, F-curves, action slots and NLA clips. Retarget Mixamo or BVH mocap, bake a control rig to a game skeleton, extract root motion or check a walk cycle for pops and hitches.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.1.2"
---

# Animation, retargeting and clip delivery

Decide which ID owns the keys, the intended action and slot, the clip's fps and range, and whether travel belongs on the root or stays in place. Inspect the active action, NLA tracks and constraints before assigning anything. Use `blender-character-rigging` for a missing skeleton or bad bind.

## Establish readable motion

1. Set timing from `scene.render.fps / scene.render.fps_base` before importing motion. Key the main poses. For a walk, start with contact, weight acceptance, passing and push-off. Keep contact feet planted in world space.
2. Add breakdowns to define arcs and spacing. Review the silhouette in flat shading. Switch stepped blocking to curves and inspect overshoot, knee flips and foot drift. Offset secondary motion only after the main action carries weight.
3. Scrub several cycles and render frames around contacts. Check the first and last poses, the velocity through the seam and the camera crop. Use `blender-camera-framing` if moving geometry approaches the frame edges.

## Write keys in Blender 5.x

Call `scene.frame_set(frame)` **before** assigning the pose. Use `pb.keyframe_insert("rotation_quaternion", frame=frame)` on a quaternion bone, or the matching Euler property for Euler controls. Choose representations per control and preserve quaternion sign continuity.

An action can animate multiple IDs through slots. Resolve the actual slot before editing curves. This example creates a curve only when authoring. Use `action_get_channelbag_for_slot` for inspection.

```python
from bpy_extras import anim_utils
ad = rig.animation_data
assert ad and ad.action and ad.action_slot
bag = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
path = rig.pose.bones["root"].path_from_id("location")
curve = bag.fcurves.ensure(path, index=0, group_name="root")
```

Use channelbags instead of `action.fcurves`. For NLA, specify `strip.action_slot` on a multi-slot action. Key facial values on the Key datablock. Keep separate clips alive through a real user, NLA strip or intentional fake user. On 5.3, rotation conversion can use `pose_bone.convert_rotation_mode("QUATERNION", bake=False)`. Avoid converting empty actions on 5.3.0, addressed in 5.3.1.

## Retarget a take

```bash
python skills/blender-core/scripts/run_in_blender.py --blend mocap.blend --tool retarget -- --source Mocap --target Actor --show-map
python skills/blender-core/scripts/run_in_blender.py --blend mocap.blend --tool retarget -- --source Mocap --target Actor --name Walk --frames 1 25 --save retargeted.blend
```

- Match rest poses, ground plane and forward orientation first. Check left/right pairs, hips, spine count and `unmapped_key_parts`. For a custom mapping file use `--map bones.json` with **target to source** entries such as `{"upper_arm.L":"mixamorig:LeftArm"}`.
- The script transfers world rotation change from rest to an FK-style target. It keys quaternions and scales translation by the hip-height ratio. `--in-place` suppresses hip translation, including vertical movement. Verify that controls or live constraints do not override the written channels.
- Review wrists, toes, planted feet, contact height and hand-to-object alignment. `max_error_deg` measures the rotation mapping calculation. A small value alone says little about foot sliding or a mismatch between T and A poses.

## Bake, loop and export

```bash
python skills/blender-core/scripts/run_in_blender.py --blend rig.blend --tool bake_action -- --list
python skills/blender-core/scripts/run_in_blender.py --blend rig.blend --tool bake_action -- --source Control --target Game --actions Walk --root-motion xy --hips spine --save baked.blend
python skills/blender-core/scripts/run_in_blender.py --blend baked.blend --tool loop_check --require-pass -- --object Game --action "Game|Walk" --root-motion root
```

- First inspect slot owners, ranges and F-curve counts. Specify the intended clips for rigs with many actions. The game skeleton should follow the control rig before baking. The tool visually samples evaluated poses, creates actions and muted `CLIP_` tracks, and mutes target constraints. `--target Game --follow` unmutes pose constraints and clears the active action. Self-baking clears constraints, so use a separate copy.
- `--root-motion xy` transfers horizontal hip motion to the root. `xyz` includes height. Use an unconnected hips bone that can translate. Compare the hip's world trajectory before and after the bake.
- `loop_check` samples the start and end plus two neighboring frames at each side. `pops` measure pose discontinuities. `hitches` flag angular kinks or speed dips. `loops` describes endpoints alone. `pass` requires both checks to be clean. The root-motion option ignores designated horizontal travel.
- `--fix` writes first-frame curve values at the end on a working copy. It cannot repair timing or foot placement. Review interpolation again. If frames 1 and 25 match, frames 1–24 make one 24-frame playback cycle. Confirm the target importer's endpoint convention.
- Check every intended take after export. An NLA track, driver or cyclic modifier in the source does not prove a clip reached FBX or GLB. Use `blender-export-pipelines` for counts, then play the imported result.
