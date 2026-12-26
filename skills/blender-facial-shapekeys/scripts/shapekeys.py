"""Shape-key toolkit for faces: create ARKit-52 / viseme sets, split symmetric keys L/R,
mirror keys, report sculpt status, and wire driver controls.

Usage:
  blender -b f.blend -P shapekeys.py -- --mesh Head --create arkit|visemes
  blender -b f.blend -P shapekeys.py -- --mesh Head --split eyeBlink [--falloff 0.02] [--style arkit|dot]
  blender -b f.blend -P shapekeys.py -- --mesh Head --mirror browDownLeft
  blender -b f.blend -P shapekeys.py -- --mesh Head --report
  blender -b f.blend -P shapekeys.py -- --mesh Head --drivers FaceCtrl   (custom props 0..1 per key)
  MCP: import shapekeys; print(shapekeys.run(mesh="Head", create="arkit"))
"""
import os
import sys

import bpy
import numpy as np
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

ARKIT = [
    "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
    "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
    "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft",
    "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight",
    "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight",
    "jawForward", "jawLeft", "jawOpen", "jawRight",
    "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight",
    "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft",
    "mouthPressRight", "mouthPucker", "mouthRight", "mouthRollLower", "mouthRollUpper",
    "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft",
    "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight", "noseSneerLeft", "noseSneerRight",
    "tongueOut",
]
VISEMES = ["viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH",
           "viseme_SS", "viseme_nn", "viseme_RR", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U"]


def _keys(ob):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name="Basis", from_mix=False)
    return ob.data.shape_keys.key_blocks


def _co(kb):
    a = np.empty(len(kb.data) * 3, dtype=np.float32)
    kb.data.foreach_get("co", a)
    return a.reshape(-1, 3)


def _get(kbs, name):
    kb = kbs.get(name) if kbs else None
    if kb is None:
        raise KeyError(f"shape key {name!r} not found; have {[k.name for k in kbs] if kbs else []}")
    return kb


def _unmatched(basis_key, key):
    """(moved vertices without a mirrored partner, moved vertices). Blender skips the former silently."""
    basis = _co(basis_key)
    moved = np.flatnonzero(np.linalg.norm(_co(key) - basis, axis=1) > 1e-6)
    tree = KDTree(len(basis))
    for i, co in enumerate(basis):
        tree.insert(co, i)
    tree.balance()
    return sum(tree.find(basis[i] * (-1, 1, 1))[2] > 1e-4 for i in moved), len(moved)


def run(mesh=None, create=None, split=None, mirror=None, report=False, drivers=None, falloff=0.02,
        style="arkit", **_):
    bx.object_mode()
    ob = bx.resolve_object(mesh)
    if ob.type != "MESH":
        raise ValueError(f"{mesh} is not a mesh")
    if not ob.data.shape_keys and not any((create, split, mirror, drivers)):
        return {"ok": True, "mesh": ob.name, "keys": 0, "unsculpted": [], "max_offset": {}}
    kbs = _keys(ob)
    out = {"ok": True, "mesh": ob.name}
    if create:
        names = ARKIT if create == "arkit" else VISEMES
        made = [n for n in names if n not in kbs]
        for n in made:
            ob.shape_key_add(name=n, from_mix=False).value = 0.0
        out["created"] = len(made)
    if split:
        src = _get(kbs, split)
        basis = _co(kbs[0])
        delta = _co(src) - basis
        x = basis[:, 0]
        w_left = np.clip(0.5 + x / (2 * max(falloff, 1e-6)), 0, 1)  # character left = +X
        names = ((f"{split}Left", f"{split}Right") if style == "arkit" else (f"{split}.L", f"{split}.R"))
        for nm, w in zip(names, (w_left, 1 - w_left)):
            kb = kbs.get(nm)
            if kb is None:
                kb = ob.shape_key_add(name=nm, from_mix=False)
                kb.value = 0.0
            kb.data.foreach_set("co", (basis + delta * w[:, None]).ravel())
        out["split"] = list(names)
    if mirror:
        src = _get(kbs, mirror)
        target = mirror.replace("Left", "Right") if "Left" in mirror else mirror.replace("Right", "Left") \
            if "Right" in mirror else mirror.replace(".L", ".R") if ".L" in mirror else mirror.replace(".R", ".L")
        if target == mirror:
            raise ValueError("key name has no Left/Right/.L/.R side")
        unmatched, moved = _unmatched(kbs[0], src)
        if moved and unmatched == moved:
            raise ValueError(f"{mesh}: no vertex of {mirror} has a partner across X=0. Symmetrize the basis first")
        previous = ob.active_shape_key_index
        new = kbs.get(target)
        if new is None:
            new = ob.shape_key_add(name=target, from_mix=False)
            new.value = 0.0
        new.data.foreach_set("co", _co(src).ravel())
        ob.active_shape_key_index = list(kbs).index(new)
        try:
            with bpy.context.temp_override(object=ob, active_object=ob):
                res = bpy.ops.object.shape_key_mirror(use_topology=False)
                if res != {"FINISHED"}:
                    raise RuntimeError(f"mirror failed on {mesh}")
        finally:
            ob.active_shape_key_index = previous
        out["mirrored"] = {"from": mirror, "to": target, "op": list(res)}
        if unmatched:
            out["warnings"] = [f"{unmatched} of {moved} moved vertices have no partner across X=0 and were not mirrored"]
    if drivers:
        ctrl = bpy.data.objects.get(drivers) or bpy.data.objects.new(drivers, None)
        if ctrl.name not in bpy.context.scene.objects:
            bpy.context.scene.collection.objects.link(ctrl)
        n, skipped = 0, []
        ad = ob.data.shape_keys.animation_data
        driven = {fc.data_path for fc in ad.drivers} if ad else set()
        for kb in list(kbs)[1:]:
            if kb.path_from_id("value") in driven:
                skipped.append(kb.name)
                continue
            if kb.name not in ctrl:
                ctrl[kb.name] = 0.0
            ui = ctrl.id_properties_ui(kb.name)
            ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)
            fc = kb.driver_add("value")
            d = fc.driver
            d.type = "AVERAGE"
            v = d.variables.new()
            v.type = "SINGLE_PROP"
            v.targets[0].id = ctrl
            v.targets[0].data_path = f'["{bpy.utils.escape_identifier(kb.name)}"]'
            n += 1
        out["drivers"] = {"controller": ctrl.name, "count": n, "already_driven": skipped}
    if report or not any((create, split, mirror, drivers)):
        basis = _co(kbs[0])
        rows = {}
        for kb in list(kbs)[1:]:
            d = np.linalg.norm(_co(kb) - basis, axis=1)
            rows[kb.name] = round(float(d.max(initial=0)), 7)
        out["keys"] = len(kbs) - 1
        out["unsculpted"] = [k for k, v in rows.items() if v < 1e-6]
        out["max_offset"] = {k: v for k, v in rows.items() if v >= 1e-6}
        if create == "arkit" or any(k in kbs for k in ARKIT):
            out["arkit_missing"] = [n for n in ARKIT if n not in kbs]
    return out


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--mesh", required=True)
    p.add_argument("--create", choices=["arkit", "visemes"], default=None)
    p.add_argument("--split", default=None)
    p.add_argument("--mirror", default=None)
    p.add_argument("--report", action="store_true")
    p.add_argument("--drivers", default=None, help="controller object name")
    p.add_argument("--falloff", type=float, default=0.02, help="blend width across X=0 (m)")
    p.add_argument("--style", choices=["arkit", "dot"], default="arkit")
    p.add_argument("--save", default=None)
    bx.cli(run, p)
