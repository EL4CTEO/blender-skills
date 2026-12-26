"""Check that a cycle loops: the pose at the last frame equals the first (no pop), and the motion
across the seam keeps its speed (no hitch). --fix keys every F-curve's first-frame value onto the
last frame. Root-motion clips: --root-motion BONE ignores that bone's X/Y travel.

Compares evaluated poses (constraints, drivers included) per bone in armature space; works on
plain objects too (object transform). Engines drop the duplicate last frame on import ("loop pose").
Usage:
  blender -b f.blend -P loop_check.py -- --object GAME_RIG [--action Walk] [--frames 1 25]
      [--tol-deg 0.5] [--tol-m 0.001] [--root-motion root] [--fix] [--save out.blend]
  MCP: import loop_check; print(loop_check.run(object="GAME_RIG", action="Walk", fix=True))
"""
import math
import os
import sys

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def _poses(ob, f, root=None, world=None):
    bpy.context.scene.frame_set(f)
    if ob.type != "ARMATURE":
        return {"<object>": ob.matrix_world.copy()}
    pose = {pb.name: world @ pb.matrix for pb in ob.pose.bones}  # meters and a true ground plane
    if root in pose:  # remove the root's ground travel from it and its children (they inherit it)
        t = pose[root].translation.copy()
        t.z = 0.0
        off = Matrix.Translation(-t)
        moved = {root, *(c.name for c in ob.pose.bones[root].children_recursive)}
        pose = {k: (off @ m if k in moved else m) for k, m in pose.items()}
    return pose


def _diff(a, b):
    rot = math.degrees(a.to_quaternion().rotation_difference(b.to_quaternion()).angle)
    return min(rot, 360.0 - rot), (a.translation - b.translation).length


def _w(a, b):
    """Signed angular velocity a -> b (deg, as a vector) so direction reversals are visible."""
    q = a.to_quaternion().rotation_difference(b.to_quaternion())
    if q.w < 0:
        q.negate()
    return Vector(q.to_exponential_map()) * (180.0 / math.pi)


def _check(ob, f0, f1, tol_deg, tol_m, root):
    bpy.context.scene.frame_set(f0)
    world = ob.matrix_world.copy()  # one object transform for all samples: only the pose is compared
    p0, p1, n0, n1, m0, m1 = (_poses(ob, f, root, world) for f in (f0, f1, f0 + 1, f1 - 1, f0 + 2, f1 - 2))
    pops, hitch = [], []
    for k in p0:
        r, t = _diff(p0[k], p1[k])
        if r > tol_deg or t > tol_m:
            pops.append({"bone": k, "rot_deg": round(r, 3), "loc_m": round(t, 5)})
        # velocities over the 4 frame steps around the seam (f1-2 .. f1 == f0 .. f0+2)
        v1, v2, v3, v4 = _w(m1[k], n1[k]), _w(n1[k], p1[k]), _w(p0[k], n0[k]), _w(n0[k], m0[k])
        a_before, a_seam, a_after = v2 - v1, v3 - v2, v4 - v3
        jerk = (a_seam - (a_before + a_after) / 2).length  # seam accel unlike its neighbours
        kink = jerk > tol_deg and jerk > max(a_before.length, a_after.length)
        # ease-out/ease-in at the seam: speed dips without the motion reversing
        same_dir = v1.dot(v2) > 0 and v2.dot(v3) > 0 and v3.dot(v4) > 0
        lo, hi = min(v2.length, v3.length), min(v1.length, v4.length)
        dip = same_dir and hi - lo > tol_deg and lo < 0.5 * hi
        if kink or dip:
            hitch.append({"bone": k, "deg_per_frame_in": round(v2.length, 3),
                          "deg_per_frame_out": round(v3.length, 3), "kind": "kink" if kink else "dip"})
    pops.sort(key=lambda x: -x["rot_deg"] - 100 * x["loc_m"])
    hitch.sort(key=lambda x: -abs(x["deg_per_frame_in"] - x["deg_per_frame_out"]))
    return pops, hitch


def run(object=None, action=None, frames=None, tol_deg=0.5, tol_m=0.001, root_motion=None, fix=False, **_):
    if not object:
        raise ValueError("--object is required")
    ob = bx.resolve_object(object)
    sc = bpy.context.scene
    before = sc.frame_current, sc.frame_subframe
    original = ob.animation_data
    old_action = original.action if original else None
    old_slot = original.action_slot if original else None
    try:
        return _inspect(ob, action, frames, tol_deg, tol_m, root_motion, fix)
    finally:
        if action and ob.animation_data:
            if original is None:
                ob.animation_data_clear()
            else:
                original.action = old_action
                if old_slot is not None:
                    original.action_slot = old_slot
        sc.frame_set(before[0], subframe=before[1])


def _inspect(ob, action, frames, tol_deg, tol_m, root_motion, fix):
    ad = ob.animation_data
    if action:
        if action not in bpy.data.actions:
            raise ValueError(f"action not found: {action}")
        ob.animation_data_create()
        ob.animation_data.action = bpy.data.actions[action]
        ad = ob.animation_data
        if ad.action_slot is None:
            ad.action_slot = next(iter(ad.action_suitable_slots), None)
    if ad is None or ad.action is None:
        raise ValueError(f"{ob.name} has no action")
    act = ad.action
    if not ad.action_slot or act.is_empty:
        raise ValueError(f"{act.name}: no usable animation slot on {ob.name}")
    if root_motion and (ob.type != "ARMATURE" or root_motion not in ob.pose.bones):
        raise ValueError(f"unknown root-motion bone: {root_motion}")
    f0, f1 = (int(frames[0]), int(frames[1])) if frames else (int(round(v)) for v in act.frame_range)
    if f1 <= f0:
        raise ValueError("the loop end must follow the start frame")
    pops, hitch = _check(ob, f0, f1, tol_deg, tol_m, root_motion)
    res = {"ok": True, "object": ob.name, "action": act.name, "frames": [f0, f1], "loops": not pops,
           "pops": pops[:10], "hitches": hitch[:10]}
    if fix and pops:
        cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
        ground = set()
        if root_motion and ob.type == "ARMATURE":  # local location axes that point along the ground
            ml = (ob.matrix_world @ ob.data.bones[root_motion].matrix_local).to_3x3()
            ground = {i for i in range(3) if abs(ml.col[i].normalized().z) < 0.5}
        n = 0
        for fc in cb.fcurves:
            if fc.data_path == f'pose.bones["{root_motion}"].location' and fc.array_index in ground:
                continue  # root travel is the point of a root-motion clip
            fc.keyframe_points.insert(f1, fc.evaluate(f0), options={"FAST"})
            fc.update()
            n += 1
        pops2, hitch2 = _check(ob, f0, f1, tol_deg, tol_m, root_motion)
        res.update(fixed_curves=n, loops=not pops2, pops=pops2[:10], hitches=hitch2[:10])
    if res["hitches"]:
        res["note"] = "speed changes across the seam: match the tangents (Graph Editor, auto-clamped/cyclic) or re-pose frame 2/N-1"
    res["pass"] = res["loops"] and not res["hitches"]
    return res


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--object", required=True)
    p.add_argument("--action", default=None)
    p.add_argument("--frames", type=int, nargs=2, default=None)
    p.add_argument("--tol-deg", type=float, default=0.5)
    p.add_argument("--tol-m", type=float, default=0.001)
    p.add_argument("--root-motion", default=None, help="bone whose X/Y travel is ignored")
    p.add_argument("--fix", action="store_true")
    p.add_argument("--save", default=None)
    bx.cli(run, p)
