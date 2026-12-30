"""Shared helpers for Blender Agent Skills (Blender 5.2 LTS and 5.3).

Source of truth: shared/_bpyx.py. Copies in skills/*/scripts/ are synced by
tools/sync_shared.py - never edit a copy.

Every skill script follows one contract:
  run(**kwargs) -> dict          # call from MCP / Python (import the module)
  blender -b f.blend -P x.py -- --arg v   # CLI: prints one line "@@JSON@@{...}"
"""
import argparse
import contextlib
import json
import os
import re
import sys

import bpy

MARK = "@@JSON@@"
IMPORT_EXTENSIONS = {".fbx", ".glb", ".gltf", ".obj", ".stl", ".ply", ".abc",
                     ".usd", ".usda", ".usdc", ".usdz"}


def import_asset(path):
    """Import an interchange file into the current scene and check operator completion."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORT_EXTENSIONS:
        raise ValueError(f"unsupported import format: {ext}")
    ops = {".fbx": bpy.ops.import_scene.fbx, ".glb": bpy.ops.import_scene.gltf,
           ".gltf": bpy.ops.import_scene.gltf, ".obj": bpy.ops.wm.obj_import,
           ".stl": bpy.ops.wm.stl_import, ".ply": bpy.ops.wm.ply_import,
           ".abc": bpy.ops.wm.alembic_import}
    result = ops.get(ext, bpy.ops.wm.usd_import)(filepath=path)
    if result != {"FINISHED"}:
        raise RuntimeError(f"could not import {path}: {sorted(result)}")
    return result


def argv():
    """Arguments after '--' (Blender ignores them)."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _default(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if hasattr(o, "__len__") and not isinstance(o, str):
        try:
            return [round(v, 5) if isinstance(v, float) else v for v in o]
        except TypeError:
            pass
    return str(o)


def emit(data):
    """Print compact JSON on one marked line (parsed by run_in_blender.py)."""
    print(MARK + json.dumps(data, separators=(",", ":"), default=_default, allow_nan=False), flush=True)
    return data


class SkillParser(argparse.ArgumentParser):
    def error(self, message):
        emit({"ok": False, "error": message, "usage": self.format_usage().strip()})
        self.exit(2)

    def describe(self):
        """Expose the actual CLI. To save tokens, `dest` appears only when the run() keyword differs from
        the flag (--game-skeleton -> game_skel) and `default` only when there is one."""
        options = {}
        for action in self._actions:
            if action.dest == "help":
                continue
            entry = {}
            if action.dest != action.option_strings[0].lstrip("-").replace("-", "_"):
                entry["dest"] = action.dest
            if action.default is not None:
                entry["default"] = action.default
            if action.nargs == 0:
                entry["sets"] = action.const
            else:
                entry["type"] = getattr(action.type, "__name__", "str")
                if action.nargs is not None:
                    entry["nargs"] = action.nargs
            if action.required:
                entry["required"] = True
            if action.choices is not None:
                entry["choices"] = list(action.choices)
            if action.help:
                entry["help"] = action.help
            options[action.option_strings[0]] = entry
        return {"ok": True, "tool": self.prog, "description": self.description, "options": options}


def parser(doc):
    """Use the first paragraph of the module docstring as the tool description."""
    description = " ".join((doc or "").strip().split("\n\n")[0].split())
    return SkillParser(description=description, allow_abbrev=False)


def cli(run, p):
    """A completed check can return ok=true and pass=false. Only execution errors exit 1."""
    p.prog = os.path.basename(getattr(sys.modules["__main__"], "__file__", p.prog))
    flags = argv()
    if "--help" in flags or "-h" in flags:
        emit(p.describe())
        return
    args = p.parse_args(flags)
    try:
        kwargs = vars(args)
        save = kwargs.pop("save", None)
        if save and not save.lower().endswith(".blend"):
            raise ValueError("--save needs a .blend filename")
        result = run(**kwargs)
        if save and result.get("ok", True):
            path = os.path.abspath(bpy.path.abspath(save))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            status = bpy.ops.wm.save_as_mainfile(filepath=path)
            if status != {"FINISHED"} or not os.path.isfile(path) or not os.path.getsize(path):
                raise RuntimeError(f"could not save {path}: {sorted(status)}")
            result["saved"] = path
        emit(result)
        if result.get("ok") is False and bpy.app.background:
            sys.exit(1)
    except Exception as e:  # report, don't dump a traceback into agent context
        emit({"ok": False, "error": f"{type(e).__name__}: {e}"})
        if bpy.app.background:
            sys.exit(1)


def add_common(p, save=True):
    """--objects / --save flags shared by most scripts."""
    p.add_argument("--objects", nargs="+", default=None,
                   help="exact object names (omit for the tool's default scope)")
    if save:
        p.add_argument("--save", default=None, help="CLI only: save .blend after a successful run")
    return p


def objects(names=None, types=("MESH",)):
    """Resolve names -> objects. No names: selected of `types`, else all visible of `types`."""
    if names is not None:
        if isinstance(names, str):
            names = [names]
        names = list(dict.fromkeys(names))
        if not names:
            raise ValueError("empty object list: pass names or omit objects for default scope")
        missing = [n for n in names if n not in bpy.data.objects]
        if missing:
            raise KeyError(f"objects not found: {missing}")
        return [bpy.data.objects[n] for n in names]
    bpy.context.view_layer.update()
    pool = [o for o in bpy.context.view_layer.objects if not types or o.type in types]
    sel = [o for o in pool if o.select_get()]
    return sel or [o for o in pool if o.visible_get()]


def resolve_object(name):
    """One object by name, with an actionable error instead of a bare KeyError."""
    try:
        return bpy.data.objects[name]
    except KeyError:
        raise KeyError(f"object not found: {name}") from None


def key_values(items):
    """Split repeated key=value flags."""
    pairs = []
    for item in items or []:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"expected key=value, got {item!r}")
        pairs.append((key.strip(), value))
    return pairs


def image_nodes(tree, _seen=None):
    """Image Texture nodes of a material tree, including those inside node groups."""
    seen = _seen if _seen is not None else set()
    if tree is None or tree in seen:
        return
    seen.add(tree)
    for n in tree.nodes:
        if n.type == "TEX_IMAGE":
            yield n
        elif n.type == "GROUP":
            yield from image_nodes(n.node_tree, seen)


def tag(block, tool):
    """Track outputs explicitly. A prefix alone does not establish ownership."""
    block["_bas_created_by"] = f"{tool}:{block.name}"
    return block


def owns(block, tool):
    """A renamed or duplicated block, or linked library data, is no longer ours to replace."""
    return (block is not None and not block.id_data.library
            and block.get("_bas_created_by") == f"{tool}:{block.name}")


def layer_materials(objects, key, remove=False, attribute=None):
    """Keep per-object layers off unrelated users, even if they share the mesh or material."""
    if not objects or any(not ob.is_editable for ob in objects):
        raise ValueError("choose at least one editable mesh")
    if attribute and not remove:
        for ob in objects:
            if attribute in ob.data.attributes and not ob.data.get("_bas_" + attribute):
                raise ValueError(f"{ob.name}: attribute {attribute} already exists. Preserve it under another name")
    targets = set(objects)
    external = {s.material for ob in bpy.data.objects if ob not in targets for s in ob.material_slots}
    copies, mats = {}, set()
    for ob in objects:
        if remove and not any(s.material and key in s.material for s in ob.material_slots) and not (
                attribute and ob.data.get("_bas_" + attribute)):
            continue
        if ob.data.users > 1 or ob.data.library:
            ob.data = ob.data.copy()
        for slot in ob.material_slots:
            mat = slot.material
            if not mat or not mat.node_tree or (remove and key not in mat):
                continue
            if mat in external or mat.library:
                if mat not in copies:
                    copies[mat] = mat.copy()
                slot.material = mat = copies[mat]
            mats.add(mat)
    return mats


def layer_node(tree, name, node_type, key):
    """Re-use one recorded node without claiming an artist node with a matching name."""
    current = tree.nodes.get(name)
    if current:
        if current.bl_idname != node_type or not owns(current, key):
            raise ValueError(f"{name} already exists outside this layer. Check the original material")
        return current
    node = tree.nodes.new(node_type)
    node.name = name
    return tag(node, key)


def check_layer_links(materials, key, prefix):
    """Only update or peel off the outer layer. Protect edits made since it was applied."""
    for mat in materials:
        tree = mat.node_tree
        record = json.loads(mat.get(key, "{}"))
        for bsdf in (n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"):
            group = tree.nodes.get(prefix + bsdf.name)
            if group and (bsdf.name not in record or not owns(group, key)):
                raise ValueError(f"{mat.name}: {group.name} is not a recorded layer")
        for name, sources in record.items():
            bsdf = tree.nodes.get(name)
            group = tree.nodes.get(prefix + name)
            if not bsdf or not group or not owns(group, key):
                raise ValueError(f"{mat.name}: recorded layer for {name} has changed")
            for dest, src in sources.items():
                links = bsdf.inputs[dest].links
                if not links or links[0].from_node != group:
                    raise ValueError(f"{mat.name}: {dest} was rewired. Remove newer layers first")
                if "node" in src and src["node"] not in tree.nodes:
                    raise ValueError(f"{mat.name}: original source {src['node']} is missing")


def output_socket(node, identifier):
    """Mix and similar nodes expose multiple sockets with the same display name."""
    return next((s for s in node.outputs if s.identifier == identifier), None) or node.outputs[identifier]


def remove_layer(mat, key):
    tree = mat.node_tree
    for name, sources in json.loads(mat[key]).items():
        for dest, src in sources.items():
            sock = tree.nodes[name].inputs[dest]
            if "node" in src:
                tree.links.new(output_socket(tree.nodes[src["node"]], src["out"]), sock)
            else:
                sock.default_value = src["value"]
    for node in [n for n in tree.nodes if owns(n, key)]:
        tree.nodes.remove(node)
    del mat[key]


def remove_attribute(mesh, name):
    marker = "_bas_" + name
    if mesh.get(marker):
        if name in mesh.attributes:
            mesh.attributes.remove(mesh.attributes[name])
        del mesh[marker]


def clear_generated(tool):
    """Remove only this generator's unshared objects from the active scene."""
    objects = [o for o in bpy.context.scene.objects if owns(o, tool) and len(o.users_scene) == 1]
    for ob in objects:
        if any(c not in objects for c in ob.children):
            raise ValueError(f"{ob.name} has children outside the generated rig. Reparent them before rebuilding")
    for ob in objects:
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data and not data.users and not data.library:
            bpy.data.batch_remove(ids=[data])
    for mat in list(bpy.data.materials):
        if owns(mat, tool) and not mat.users:
            bpy.data.materials.remove(mat)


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


@contextlib.contextmanager
def revealed(members):
    """Temporarily reveal `members` for export or baking (hidden LODs, viewport-disabled, unselectable, render-disabled).

    select_set() silently does nothing on such objects (and USD skips render-hidden ones), so they would
    drop out of the file while the report still listed them. Every flag is put back on exit, also after
    an error. Members outside the active view layer (excluded collection, other scene) cannot be
    revealed: they are left out of the export with a warning.
    """
    saved = []
    try:
        for m in members:
            try:
                hid = m.hide_get()
            except RuntimeError:  # not in the active view layer
                hid = None
            saved.append((m, hid, m.hide_viewport, m.hide_select, m.hide_render))
            m.hide_viewport = m.hide_select = m.hide_render = False
            if hid:
                m.hide_set(False)
        yield
    finally:
        for m, hid, hv, hs, hr in saved:
            if hid:
                m.hide_set(True)
            m.hide_viewport, m.hide_select, m.hide_render = hv, hs, hr


@contextlib.contextmanager
def keep_selection():
    """Restore the active view layer's selection after temporary operator work in Object Mode."""
    layer = bpy.context.view_layer
    active = layer.objects.active
    selected = [o for o in layer.objects if o.select_get()]
    try:
        yield
    finally:
        select_only(selected, active)
        layer.objects.active = active


@contextlib.contextmanager
def evaluable(objs):
    """Let viewport-disabled objects evaluate. Otherwise Blender returns their raw mesh without modifiers."""
    disabled = [o for o in objs if o.hide_viewport]
    try:
        for o in disabled:
            o.hide_viewport = False
        bpy.context.view_layer.update()
        active = {o.original for o in bpy.context.evaluated_depsgraph_get().objects}
        raw = [o.name for o in objs if o not in active
               and (o.modifiers or getattr(o.data, "shape_keys", None))]
        if raw:
            raise ValueError(f"modifiers cannot be evaluated on {raw}: enable their collection in the active view layer")
        yield
    finally:
        for o in disabled:
            o.hide_viewport = True


@contextlib.contextmanager
def editable_faces(objs):
    """Select meshes for Edit Mode operators, which silently skip hidden objects and hidden faces."""
    object_mode()
    layer = bpy.context.view_layer
    with keep_selection(), revealed(objs):
        missing = [o.name for o in objs if layer.objects.get(o.name) != o or not o.visible_get()]
        if missing:
            raise ValueError(f"cannot edit {missing}: enable their collection in the active view layer")
        select_only(objs)
        hidden = []
        for me in {o.data for o in objs}:
            for part in (me.vertices, me.edges, me.polygons):
                flags = [False] * len(part)
                part.foreach_get("hide", flags)
                if any(flags):
                    hidden.append((me, part, flags))
                    part.foreach_set("hide", [False] * len(part))
        try:
            yield
        finally:
            object_mode()
            for me, part, flags in hidden:
                part.foreach_set("hide", flags)
                me.update()


@contextlib.contextmanager
def keep_settings(*groups):
    """Temporarily change RNA scalars. Restore in declaration order (media_type before file_format)."""
    saved = [(owner, name, getattr(owner, name)) for owner, names in groups for name in names.split()]
    try:
        yield
    finally:
        for owner, name, value in saved:
            if getattr(owner, name) != value:
                setattr(owner, name, value)


@contextlib.contextmanager
def cycles_device(scene, requested):
    """Pick a usable device for this operation. Device entries may span multiple backends."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    original = prefs.compute_device_type
    enabled = {(d.type, d.id): d.use for d in prefs.devices}
    old_device = scene.cycles.device
    backend = "CPU"
    try:
        if requested == "GPU":
            for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                try:
                    prefs.compute_device_type = kind
                except TypeError:
                    continue
                # Query this backend, ignoring stale preference entries from a different machine.
                devices = prefs.get_devices_for_type(kind)
                for d in devices:
                    enabled.setdefault((d.type, d.id), d.use)
                    d.use = d.type == kind and getattr(d, "meets_driver_requirement", True)
                if prefs.has_active_device():
                    backend = kind
                    break
        scene.cycles.device = "CPU" if backend == "CPU" else "GPU"
        yield backend
    finally:
        scene.cycles.device = old_device
        for d in prefs.devices:
            if (d.type, d.id) in enabled:
                d.use = enabled[d.type, d.id]
        prefs.compute_device_type = original


def node(tree, type_):
    """First node of `type_` (e.g. 'BSDF_PRINCIPLED'). Names are localized - never look up by name."""
    return next((n for n in tree.nodes if n.type == type_), None)


def enum_ids(owner, prop):
    """Valid identifiers of an enum property (works on types or instances)."""
    return [i.identifier for i in owner.bl_rna.properties[prop].enum_items]


def set_enum(owner, prop, value):
    """Assign an enum; on failure raise listing valid values (dynamic enums under-report)."""
    try:
        setattr(owner, prop, value)
    except TypeError as e:
        raise ValueError(f"{prop}={value!r} invalid: {e}") from None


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


def frame_numbers(spec, scene):
    """Parse comma-separated frames and inclusive ranges. A stride still samples the endpoint."""
    if spec is None:
        return [scene.frame_current]
    frames = []
    for token in str(spec).split(","):
        match = re.fullmatch(r"(-?\d+)(?:-(-?\d+)(?::(\d+))?)?", token.strip())
        if not match:
            raise ValueError(f"invalid frame {token!r}: use 1,4,8 or 1-48:4")
        start, end, step = match.groups()
        start, end, step = int(start), int(end or start), int(step or 1)
        if not -1048574 <= start <= end <= 1048574 or step < 1:
            raise ValueError(f"invalid frame range or stride: {token}")
        frames.extend(range(start, end + 1, step))
        if frames[-1] != end:
            frames.append(end)
    return list(dict.fromkeys(frames))
