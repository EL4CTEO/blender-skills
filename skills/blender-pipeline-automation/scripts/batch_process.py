"""Batch over many files in one Blender process: convert formats, inventory report, or run any
skill script's run(**kwargs) per file and save. Sharding for parallel processes.

Inputs: .blend .fbx .glb .gltf .obj .stl .ply .usd .usda .usdc .usdz .abc (folder, glob, or list)
Usage:
  blender -b -P batch_process.py -- --in "assets/**/*.fbx" --op convert --to glb --out export/
  blender -b -P batch_process.py -- --in assets/ --op report
  blender -b -P batch_process.py -- --in "src/*.blend" --op script --script skills/blender-asset-qa/scripts/qa_check.py
      --kwargs '{"profile":"game"}' [--save-to out/]
  parallel: run N processes with --shard 0/4, 1/4, 2/4, 3/4
  Background only. Each input replaces the current file.
Prints one JSON line per file (@@JSON@@ when run via run_in_blender.py) and a summary.
"""
import glob
import importlib.util
import json
import os
import sys
import time
from collections import Counter

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

EXPORTERS = {
    "glb": lambda p, kw: bpy.ops.export_scene.gltf(filepath=p, export_format="GLB", **kw),
    "fbx": lambda p, kw: bpy.ops.export_scene.fbx(filepath=p, **({"add_leaf_bones": False} | kw)),
    "obj": lambda p, kw: bpy.ops.wm.obj_export(filepath=p, **kw),
    "stl": lambda p, kw: bpy.ops.wm.stl_export(filepath=p, **kw),
    "usd": lambda p, kw: bpy.ops.wm.usd_export(filepath=p, **kw),
    "usdz": lambda p, kw: bpy.ops.wm.usd_export(filepath=p, **kw),
    "blend": lambda p, kw: bpy.ops.wm.save_as_mainfile(filepath=p, copy=True),
}


def gather(inp):
    items = inp if isinstance(inp, (list, tuple)) else [inp]
    files = []
    for it in items:
        it = bpy.path.abspath(it)
        if os.path.isfile(it):  # brackets in a real name are not a glob pattern
            files.append(it)
        elif os.path.isdir(it):
            files += [os.path.join(r, f) for r, _, fs in os.walk(it) for f in fs]
        else:
            files += glob.glob(it, recursive=True)
    exts = bx.IMPORT_EXTENSIONS | {".blend"}
    return sorted({f for f in files if os.path.splitext(f)[1].lower() in exts})


def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        result = bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        result = bx.import_asset(path)
    if result != {"FINISHED"}:
        raise RuntimeError(f"could not load {path}: {sorted(result)}")


def inventory():
    tris, mats = 0, set()
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH":
            tris += bx.mesh_tris(ob)
            mats |= {s.material.name for s in ob.material_slots if s.material}
    missing = [i.name for i in bpy.data.images if i.source == "FILE" and not i.packed_file
               and not os.path.exists(bpy.path.abspath(i.filepath, library=i.library))]
    kinds = {}
    for ob in bpy.context.scene.objects:
        kinds[ob.type] = kinds.get(ob.type, 0) + 1
    return {"objects": kinds, "tris": tris, "materials": len(mats), "images": len(bpy.data.images),
            "missing_images": missing[:10], "actions": len(bpy.data.actions)}


def _module(path):
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec = importlib.util.spec_from_file_location("batch_target", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _coerce(v):
    """Exporter operators reject strings for int/float/bool properties, so convert --set values."""
    for t in (int, float):
        try:
            return t(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def run(inp=None, op="report", to="glb", out="", script=None, kwargs=None, save_to=None, shard=None,
        set=None, stream=False, **_):  # noqa: A002
    if not bpy.app.background:
        raise RuntimeError("batch_process replaces the open file. Run in a separate background Blender.")
    if op not in {"report", "convert", "script"}:
        raise ValueError(f"unknown batch operation: {op}")
    if op == "script" and not script:
        raise ValueError("--op script needs --script")
    if save_to and op != "script":
        raise ValueError("--save-to only applies to --op script")
    if not inp:
        raise ValueError("--in needs at least one path")
    files = list(dict.fromkeys(os.path.abspath(path) for path in gather(inp)))
    if not files:
        raise ValueError("no supported input files matched --in")
    # Resolve relative paths once, before open_mainfile changes the base directory.
    dest_dir = save_to if op == "script" else out
    out_dir = os.path.abspath(bpy.path.abspath(dest_dir)) if dest_dir else None
    destinations, conflicts = {}, {}
    if op == "convert" or save_to:
        if op == "convert" and to not in EXPORTERS:
            raise ValueError(f"unknown export format: {to}")
        suffix = to if op == "convert" else "blend"
        destinations = {
            path: os.path.join(out_dir or os.path.dirname(path),
                               os.path.splitext(os.path.basename(path))[0] + "." + suffix)
            for path in files
        }
        # Check the whole batch before sharding so two workers cannot claim the same output.
        inputs = {os.path.normcase(os.path.realpath(path)) for path in files}
        output_keys = {src: os.path.normcase(os.path.realpath(dst)) for src, dst in destinations.items()}
        counts = Counter(output_keys.values())
        for src, key in output_keys.items():
            if key in inputs:
                conflicts[src] = "output would overwrite an input file"
            elif counts[key] > 1:
                conflicts[src] = "multiple inputs map to the same output path"
    if shard:
        try:
            i, n = (int(x) for x in shard.split("/"))
            if not 0 <= i < n:
                raise ValueError
        except ValueError:
            raise ValueError("--shard must be i/n with 0 <= i < n") from None
        files = files[i::n]
    if out_dir and op == "convert" and any(path not in conflicts for path in files):
        os.makedirs(out_dir, exist_ok=True)
    kw = json.loads(kwargs) if isinstance(kwargs, str) else (kwargs or {})
    if not isinstance(kw, dict):
        raise ValueError("--kwargs must be a JSON object")
    exp_kw = dict(bx.key_values(set))
    exp_kw = {k: _coerce(v) for k, v in exp_kw.items()}
    mod = _module(bpy.path.abspath(script)) if op == "script" else None
    results, failed, t0 = [], [], time.time()
    checked, rejected = 0, []
    for f in files:
        rec = {"file": f}
        t = time.time()
        try:
            if f in conflicts:
                raise ValueError(f"{conflicts[f]}: {destinations[f]}")
            load(f)
            if op == "report":
                rec.update(inventory())
            elif op == "convert":
                dst = destinations[f]
                res = EXPORTERS[to](dst, exp_kw)
                if res != {"FINISHED"} or not os.path.isfile(dst) or not os.path.getsize(dst):
                    raise RuntimeError(f"export failed: {dst} ({sorted(res)})")
                rec["out"] = dst
            elif op == "script":
                result = rec["result"] = mod.run(**kw)
                if result.get("ok") is False:
                    rec.update(ok=False, error=result.get("error", "script returned ok=false"))
                if "pass" in result:
                    checked += 1
                    if result["pass"] is not True:
                        rejected.append(f)
                if save_to and rec.get("ok", True):
                    os.makedirs(out_dir, exist_ok=True)
                    dst = destinations[f]
                    status = bpy.ops.wm.save_as_mainfile(filepath=dst, copy=True)
                    if status != {"FINISHED"} or not os.path.isfile(dst) or not os.path.getsize(dst):
                        raise RuntimeError(f"save failed: {dst} ({sorted(status)})")
                    rec["saved"] = dst
            rec.setdefault("ok", True)
        except Exception as e:
            rec.update(ok=False, error=f"{type(e).__name__}: {e}")
        rec["sec"] = round(time.time() - t, 2)
        if not rec.get("ok"):
            failed.append(f)
        if stream:  # CLI: one JSON line per file as it finishes
            bx.emit(rec)
        else:
            results.append(rec)
    summary = {"ok": not failed, "op": op, "files": len(files),
               "failed": failed, "sec": round(time.time() - t0, 1),
               "results": "streamed" if stream else results}
    if checked:
        summary.update({"pass": summary["ok"] and checked == len(files) and not rejected, "rejected": rejected})
    return summary


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--in", dest="inp", nargs="+", required=True)
    p.add_argument("--op", default="report", choices=["report", "convert", "script"])
    p.add_argument("--to", default="glb", choices=list(EXPORTERS))
    p.add_argument("--out", default="")
    p.add_argument("--script", default=None)
    p.add_argument("--kwargs", default=None, help="JSON dict passed to the script's run()")
    p.add_argument("--save-to", default=None)
    p.add_argument("--shard", default=None, help="i/n")
    p.add_argument("--set", nargs="*", default=None, help="exporter kwargs key=value")
    p.set_defaults(stream=True)
    bx.cli(run, p)
