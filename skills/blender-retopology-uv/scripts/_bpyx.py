"""_bpyx - tiny shared helpers for blender-agent-skills scripts (Blender 5.2 LTS+, verified on 5.3).

Source of truth: shared/_bpyx.py. Copies in skills/*/scripts/ are synced by
tools/sync_shared.py - never edit a copy.

Skill operation scripts expose a run(...) entry point returning a result dict.
Their documented CLI flags follow '--' and the CLI prints one "@@JSON@@{...}" line.
Core support modules and the runner do not all expose the operation-script contract.
"""
import argparse
import json
import os
import re
import sys
from contextlib import contextmanager

import bpy

from _proto import MARK


def argv():
    """Arguments after '--' (Blender ignores them)."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _default(o):
    if hasattr(o, "__len__") and not isinstance(o, str):
        try:
            return [round(v, 5) if isinstance(v, float) else v for v in o]
        except TypeError:
            pass
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    return str(o)


def emit(data):
    """Print compact JSON on one marked line (parsed by run_in_blender.py)."""
    print(MARK + json.dumps(data, separators=(",", ":"), default=_default), flush=True)
    return data


def parser(doc):
    """ArgumentParser whose help is the script docstring's first line."""
    return argparse.ArgumentParser(description=(doc or "").strip().splitlines()[0])


def cli(run, p):
    """CLI entry: parse args after '--', run, emit JSON. Exit 1 on failure."""
    args = p.parse_args(argv())
    try:
        result = run(**vars(args))
        save = getattr(args, "save", None)
        if save:
            path = bpy.path.abspath(save)
            ensure_dir(os.path.dirname(path) or ".")
            run_finished(bpy.ops.wm.save_as_mainfile(filepath=path), "save .blend")
            result["saved"] = save
        emit(result)
    except Exception as e:  # report, don't dump a traceback into agent context
        emit({"ok": False, "error": f"{type(e).__name__}: {e}"})
        if bpy.app.background:
            sys.exit(1)


def add_common(p, save=True):
    """--objects / --save flags shared by most scripts."""
    p.add_argument("--objects", nargs="*", default=None,
                   help="object names (default: selected, else all meshes)")
    if save:
        p.add_argument("--save", default=None, help="save .blend to this path after run")
    return p


def objects(names=None, types=("MESH",)):
    """Resolve names -> objects. No names: selected of `types`, else all visible of `types`."""
    if names:
        return resolve_objects(names)
    pool = [o for o in bpy.context.scene.objects if not types or o.type in types]
    sel = [o for o in pool if o.select_get()]
    return sel or [o for o in pool if o.visible_get()]


def object_mode():
    """Leave edit/sculpt/pose modes; most data API work needs OBJECT mode."""
    ob = bpy.context.view_layer.objects.active
    if ob and ob.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def select_only(objs, active=None):
    """Select exactly `objs` and make `active` (default first) active."""
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def node(tree, type_):
    """First node of `type_` (e.g. 'BSDF_PRINCIPLED'). Names are localized - never look up by name."""
    return next((n for n in tree.nodes if n.type == type_), None)


def enum_ids(owner, prop):
    """Valid identifiers of an enum property, including runtime/dynamic ones.

    RNA's enum_items can under-report (render.engine lists only EEVEE in
    background), but Blender's TypeError on a bad value names every option.
    Probe once, restore the previous value, and fall back to the static list.
    """
    ids = [i.identifier for i in owner.bl_rna.properties[prop].enum_items]
    current = getattr(owner, prop, None)
    # Always probe: a dynamic enum can report a stale subset that still
    # contains the current value, so completeness is not detectable.
    try:
        setattr(owner, prop, "__probe__")
    except TypeError as e:
        found = re.findall(r"'([^']+)'", str(e))
        if found:
            ids = found
    except Exception:
        pass
    finally:
        if current is not None:
            try:
                setattr(owner, prop, current)
            except Exception:
                pass
    return ids


def set_enum(owner, prop, value):
    """Assign an enum; on failure raise listing valid values (dynamic enums under-report)."""
    try:
        setattr(owner, prop, value)
    except TypeError as e:
        raise ValueError(f"{prop}={value!r} invalid: {e}") from None


def resolve_object(name):
    """One object by name, with an actionable error instead of a bare KeyError."""
    try:
        return bpy.data.objects[name]
    except KeyError:
        raise KeyError(f"object not found: {name}") from None


def resolve_objects(names):
    """Resolve a list of object names; see resolve_object()."""
    return [resolve_object(n) for n in names]


def resolve_collection(name):
    """One collection by name, with an actionable error instead of a bare KeyError."""
    try:
        return bpy.data.collections[name]
    except KeyError:
        raise KeyError(f"collection not found: {name}") from None


def run_finished(result, what="operator"):
    """Blender operators return a set; fail loudly unless it contains FINISHED."""
    if "FINISHED" not in result:
        raise RuntimeError(f"{what} failed: {sorted(result)}")
    return result


def ensure_dir(path):
    """Create a directory (accepts blend-relative // paths) and return its absolute form."""
    resolved = bpy.path.abspath(path)
    os.makedirs(resolved, exist_ok=True)
    return resolved


def gpu_backend(sc, device="GPU"):
    """Select a Cycles GPU backend, falling back to CPU. Returns the backend name."""
    if device == "CPU":
        sc.cycles.device = "CPU"
        return "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
            except TypeError:
                continue
            prefs.refresh_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                sc.cycles.device = "GPU"
                return backend
    except Exception:
        pass
    sc.cycles.device = "CPU"
    return "CPU"


@contextmanager
def clip_editor_override(clip, mode="TRACKING"):
    """Borrow the largest area as a Clip Editor and restore its previous state.

    Yields the temp_override context; motion-tracking operators need it.
    """
    win = bpy.context.window or (bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None)
    if win is None:
        raise RuntimeError("this needs a window: run in a live Blender session (UI or MCP), not -b")
    area = max(win.screen.areas, key=lambda a: a.width * a.height)
    saved_type = area.ui_type
    saved = area.spaces.active
    saved_clip = getattr(saved, "clip", None)
    saved_mode = getattr(saved, "mode", None)
    area.ui_type = "CLIP_EDITOR"
    try:
        space = area.spaces.active
        space.clip, space.mode = clip, mode
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        if region is None:
            raise RuntimeError("clip editor area has no WINDOW region")
        yield dict(window=win, screen=win.screen, area=area, region=region,
                   space_data=space, edit_movieclip=clip)
    finally:
        area.ui_type = saved_type
        space = area.spaces.active
        if hasattr(space, "clip"):
            space.clip = saved_clip
        if hasattr(space, "mode") and saved_mode is not None:
            space.mode = saved_mode


def mesh_tris(ob, evaluated=True):
    """Triangle count (evaluated = with modifiers)."""
    if evaluated:
        eo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = eo.to_mesh()
        try:
            me.calc_loop_triangles()
            return len(me.loop_triangles)
        finally:
            eo.to_mesh_clear()
    me = ob.data
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def r(v, n=4):
    """Round a float or a vector for compact JSON."""
    if isinstance(v, float):
        return round(v, n)
    return [round(x, n) for x in v]
