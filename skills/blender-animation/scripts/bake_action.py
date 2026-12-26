"""Bake animation clips from a control rig onto an export skeleton (visual keying), one action per
clip, optional root motion, clean curves, NLA strips for exporters; or list clips.

Typical: Rigify RIG_Body (animated) -> GAME_RIG_Body (from rigify_build --game-skeleton).
After baking, the target's constraints are MUTED so exporters play the baked actions
(--follow unmutes them to drive the target from the control rig again).
Usage:
  blender -b f.blend -P bake_action.py -- --list
  blender -b f.blend -P bake_action.py -- --source RIG_Body --target GAME_RIG_Body
      [--actions Walk Run] [--root-motion xy|xyz] [--hips spine] [--step 1] [--no-clean] [--save out.blend]
  blender -b f.blend -P bake_action.py -- --target GAME_RIG_Body --follow
  MCP: import bake_action; print(bake_action.run(source="RIG_Body", target="GAME_RIG_Body", root_motion="xy"))
Self-bake (constraints/IK/drivers -> keys on the same rig): --source X --target X.
"""
import os
import sys

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def list_actions():
    out = []
    for a in bpy.data.actions:
        cbs = [cb for layer in a.layers for strip in layer.strips for cb in strip.channelbags]
        out.append({"name": a.name, "range": [round(a.frame_range[0], 2), round(a.frame_range[1], 2)],
                    "slots": [f"{s.target_id_type}:{s.name_display}" for s in a.slots],
                    "fcurves": sum(len(cb.fcurves) for cb in cbs), "users": a.users,
                    "fake_user": a.use_fake_user, "cyclic": a.use_cyclic})
    return out


def _assign(ob, act):
    ob.animation_data_create()
    ob.animation_data.action = act
    if ob.animation_data.action_slot is None:
        slot = next(iter(ob.animation_data.action_suitable_slots), None) or act.slots.new(
            id_type="OBJECT", name=ob.name)
        ob.animation_data.action_slot = slot


def _belongs_to(action, source):
    """Include assigned, stashed or source-named clips. A fake user alone is not ownership."""
    ad = source.animation_data
    if ad and (ad.action == action or any(strip.action == action for t in ad.nla_tracks for strip in t.strips)):
        return True
    return any(s.target_id_type == "OBJECT" and
               (source in s.users() or (not s.users() and s.name_display == source.name))
               for s in action.slots)


def _mute(ob, state):
    for pb in ob.pose.bones:
        for c in pb.constraints:
            c.mute = state


def _root_motion(tgt, act, frames, hips, axes):
    root = next((b for b in tgt.pose.bones if b.parent is None), None)
    hp = tgt.pose.bones.get(hips) if hips else None
    if hp is None:  # first child chain bone under root
        hp = next((b for b in root.children), None) if root else None
    if root is None or hp is None or root == hp:
        return "skipped (need root bone with a hips child)"
    _assign(tgt, act)
    sc = bpy.context.scene
    start = None
    samples = []
    for f in frames:
        sc.frame_set(f)
        samples.append((f, hp.matrix.copy()))
    for f, m_h in samples:
        sc.frame_set(f)
        p = m_h.translation.copy()
        start = start or p.copy()
        d = p - start
        delta = Vector((d.x, d.y, d.z if axes == "xyz" else 0.0))
        placed = root.matrix.copy()  # its baked rotation keys stay, so the hips must be solved under them
        placed.translation = root.bone.matrix_local.translation + delta
        root.matrix = placed
        bpy.context.view_layer.update()
        hp.matrix = m_h  # keep hips where they were in armature space
        bpy.context.view_layer.update()
        root.keyframe_insert("location", frame=f)
        hp.keyframe_insert("location", frame=f)
    return f"{root.name} carries {axes} motion from {hp.name}"


def run(source=None, target=None, actions=None, root_motion=None, hips=None, step=1, clean=True,
        follow=False, list=False, **_):  # noqa: A002
    bx.object_mode()
    if list:
        return {"ok": True, "actions": list_actions()}
    if not target or not source and not follow:
        raise ValueError("use --source and --target to bake, or --target with --follow")
    if step <= 0:
        raise ValueError("--step must be at least 1")
    tgt = bx.resolve_object(target)
    if tgt.type != "ARMATURE":
        raise ValueError("target must be an armature")
    if follow:
        _mute(tgt, False)
        if tgt.animation_data:
            tgt.animation_data.action = None
        return {"ok": True, "following": True}
    src = bx.resolve_object(source)
    if src.type != "ARMATURE":
        raise ValueError("source must be an armature")
    same = src == tgt
    missing = [a for a in actions or [] if a not in bpy.data.actions]
    if missing:
        raise ValueError(f"actions not found: {missing}")
    acts = [bpy.data.actions[a] for a in actions] if actions else [
        a for a in bpy.data.actions if not a.is_empty and _belongs_to(a, src)
        and not a.name.startswith(("QA_", f"{tgt.name}|"))]
    if not acts:
        raise ValueError("no source actions to bake. Assign a clip or pass --actions explicitly")
    if any(a.is_empty or not any(s.target_id_type == "OBJECT" for s in a.slots) for a in acts):
        raise ValueError("choose non-empty actions with object slots")
    if not same:
        for a in acts:
            existing = bpy.data.actions.get(f"{tgt.name}|{a.name}")
            if existing and not bx.owns(existing, "bake_action"):
                raise ValueError(f"action {existing.name!r} belongs to another clip. Rename it before baking")
    opts = anim_utils.BakeOptions(only_selected=False, do_pose=True, do_object=False, do_visual_keying=True,
                                  do_constraint_clear=False, do_parents_clear=False, do_clean=clean,
                                  do_location=True, do_rotation=True, do_scale=True, do_bbone=False,
                                  do_custom_props=False)
    prev = src.animation_data.action if src.animation_data else None
    baked = []
    tgt.animation_data_create()
    scene = bpy.context.scene
    frame = scene.frame_current, scene.frame_subframe
    pose = {pb.name: pb.matrix_basis.copy() for pb in src.pose.bones}
    animated = {fc.data_path.split('"')[1] for a in acts for layer in a.layers for strip in layer.strips
                for cb in strip.channelbags for fc in cb.fcurves if fc.data_path.startswith('pose.bones["')}
    for a in acts:
        for name in animated.intersection(pose):  # bones this clip does not key must not inherit the last clip
            src.pose.bones[name].matrix_basis = Matrix()
        _assign(src, a)
        f0, f1 = int(round(a.frame_range[0])), int(round(a.frame_range[1]))
        frames = [*range(f0, f1, step), f1]
        _mute(tgt, False) if not same else None
        name = a.name if same else f"{tgt.name}|{a.name}"
        old = bpy.data.actions.get(name)
        if old and old != a:
            bpy.data.actions.remove(old)
        new = a if same else bx.tag(bpy.data.actions.new(name), "bake_action")
        new.use_fake_user = True
        if not same:
            _assign(tgt, new)
        anim_utils.bake_action(tgt, action=new, frames=frames, bake_options=opts)
        rec = {"clip": a.name, "action": new.name, "frames": [f0, f1]}
        if root_motion and not same:
            _mute(tgt, True)
            rec["root_motion"] = _root_motion(tgt, new, frames, hips, root_motion)
        elif root_motion:
            rec["root_motion"] = "skipped (needs a separate --target rig)"
        new.use_cyclic = a.use_cyclic
        baked.append(rec)
    for name, basis in pose.items():
        src.pose.bones[name].matrix_basis = basis
    if same:  # only now: every clip needed the constraints while it was baked
        for pb in tgt.pose.bones:
            for c in pb.constraints[:]:
                pb.constraints.remove(c)
    else:
        _mute(tgt, True)
        # one NLA track per clip (muted) so exporters can find every clip
        ad = tgt.animation_data
        for t in [t for t in ad.nla_tracks if t.name.startswith("CLIP_")
                  and all(st.action is None or bx.owns(st.action, "bake_action") for st in t.strips)]:
            ad.nla_tracks.remove(t)
        for rec in baked:
            act = bpy.data.actions[rec["action"]]
            tr = ad.nla_tracks.new()
            tr.name = f"CLIP_{rec['clip']}"
            st = tr.strips.new(rec["clip"], int(act.frame_range[0]), act)
            tr.mute = True
            st.name = rec["clip"]
        ad.action = bpy.data.actions[baked[0]["action"]]
    if prev is not None:
        _assign(src, prev)
    elif not same:
        src.animation_data.action = None
    scene.frame_set(frame[0], subframe=frame[1])
    return {"ok": True, "baked": baked, "target_constraints_muted": not same}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--list", action="store_true")
    p.add_argument("--source", default=None)
    p.add_argument("--target", default=None)
    p.add_argument("--actions", nargs="+", default=None)
    p.add_argument("--root-motion", choices=["xy", "xyz"], default=None)
    p.add_argument("--hips", default=None)
    p.add_argument("--step", type=int, default=1)
    p.add_argument("--no-clean", dest="clean", action="store_false")
    p.add_argument("--follow", action="store_true")
    p.add_argument("--save", default=None)
    bx.cli(run, p)
