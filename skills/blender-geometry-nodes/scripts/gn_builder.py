"""Build node trees (Geometry Nodes, shader, compositor) from a compact JSON spec, apply them as
modifiers with input values (5.2 RNA API), and describe node types' sockets.

Spec (JSON file or dict):
{ "name": "Scatter", "tree": "geometry" | "shader" | "compositor",
  "material": "M_X",                          # shader: build inside this material
  "inputs":  [["Geometry","GEOMETRY"], ["Density","FLOAT",10,{"min":0}]],
  "outputs": [["Geometry","GEOMETRY"]],
  "nodes": { "dist": ["GeometryNodeDistributePointsOnFaces", {"distribute_method":"RANDOM"},
                      {"Density": 5.0}],                  # [type, props, input defaults]
             "rep_in": ["GeometryNodeRepeatInput"], "rep_out": ["GeometryNodeRepeatOutput", {},
                      {}, {"repeat_items": [["GEOMETRY","Geometry"]]}] },  # 4th: item collections
  "pairs": [["rep_in","rep_out"]],            # zones: repeat / simulation / foreach / closure
  "links": [["in.Geometry","dist.Mesh"], ["dist.Points","inst.Points"], ["math.0","x.1"]] }
Socket refs: node.SocketName or node.<index>; "in"/"out" = group input/output.
Usage:
  blender -b f.blend -P gn_builder.py -- --spec tree.json [--apply Plane] [--set Density=20] [--save out.blend]
  blender -b -P gn_builder.py -- --describe GeometryNodeDistributePointsOnFaces [ShaderNodeMix ...]
  MCP: import gn_builder as g; print(g.run(spec={...}, apply_to="Plane", set=["Density=20"]))
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

SOCK = {k: f"NodeSocket{v}" for k, v in {
    "GEOMETRY": "Geometry", "FLOAT": "Float", "INT": "Int", "BOOLEAN": "Bool", "BOOL": "Bool",
    "VECTOR": "Vector", "COLOR": "Color", "RGBA": "Color", "STRING": "String", "OBJECT": "Object",
    "COLLECTION": "Collection", "MATERIAL": "Material", "IMAGE": "Image", "ROTATION": "Rotation",
    "MATRIX": "Matrix", "MENU": "Menu", "SHADER": "Shader", "BUNDLE": "Bundle", "CLOSURE": "Closure"}.items()}
TREE = {"geometry": "GeometryNodeTree", "shader": "ShaderNodeTree", "compositor": "CompositorNodeTree"}


def describe(types):
    """Inputs/outputs (name, type, default) of node types, from a throwaway tree."""
    out = {}
    for t in types:
        kind = ("GeometryNodeTree" if t.startswith("GeometryNode") or t.startswith(("FunctionNode", "Node"))
                else "CompositorNodeTree" if t.startswith("CompositorNode") else "ShaderNodeTree")
        ng = bpy.data.node_groups.new("__describe__", kind)
        try:
            n = ng.nodes.new(t)

            def sock(s):
                d = getattr(s, "default_value", None)
                if d is not None and hasattr(d, "__len__") and not isinstance(d, str):
                    d = [round(x, 4) for x in d]
                elif isinstance(d, float):
                    d = round(d, 4)
                return [s.name, s.type, d] if d is not None and not isinstance(d, bpy.types.ID) else [s.name, s.type]
            props = {p.identifier: [i.identifier for i in p.enum_items] if p.type == "ENUM" else p.type
                     for p in n.bl_rna.properties if not p.is_readonly
                     and p.identifier not in bpy.types.Node.bl_rna.properties}
            out[t] = {"inputs": [sock(s) for s in n.inputs if s.enabled],
                      "outputs": [sock(s) for s in n.outputs if s.enabled], "props": props}
        except RuntimeError as e:
            out[t] = {"error": str(e)}
        finally:
            bpy.data.node_groups.remove(ng)
    return out


def _sock(nodes, ref, outputs):
    name, _, key = ref.partition(".")
    if name not in nodes:
        raise ValueError(f"unknown node {name!r} in spec, defined: {sorted(nodes)}")
    n = nodes[name]
    coll = n.outputs if outputs else n.inputs
    if key.isdigit():
        return coll[int(key)]
    s = next((s for s in coll if s.enabled and s.identifier == key), None)
    if s is None:
        s = next((s for s in coll if s.enabled and s.name == key), None)
    if s is None:
        raise KeyError(f"{ref}: no {'output' if outputs else 'input'} '{key}' on {n.bl_idname}; "
                       f"have {[s.name for s in coll if s.enabled]}")
    return s


def _id_value(kind, value):
    """JSON names select datablocks only on typed sockets. A string field stays a string."""
    lookup = {"OBJECT": bpy.data.objects, "COLLECTION": bpy.data.collections,
              "MATERIAL": bpy.data.materials, "IMAGE": bpy.data.images}
    if kind in lookup and isinstance(value, str):
        if value not in lookup[kind]:
            raise ValueError(f"{kind.lower()} {value!r} not found")
        return lookup[kind][value]
    return value


def _populate(nt, spec, material):
    kind = spec.get("tree", "geometry")
    if material:
        if spec.get("clear", True):
            nt.nodes.clear()
    else:
        for io, key in (("INPUT", "inputs"), ("OUTPUT", "outputs")):
            for item in spec.get(key, []):
                s = nt.interface.new_socket(item[0], in_out=io, socket_type=SOCK[item[1].upper()])
                if len(item) > 2 and item[2] is not None and hasattr(s, "default_value"):
                    s.default_value = _id_value(item[1].upper(), item[2])
                for k, v in (item[3] if len(item) > 3 else {}).items():
                    setattr(s, {"min": "min_value", "max": "max_value"}.get(k, k), v)
        if kind == "geometry":
            nt.is_modifier = True
    nodes = {}
    if kind != "shader" or not spec.get("material"):
        nodes["in"] = nt.nodes.new("NodeGroupInput")
        nodes["out"] = nt.nodes.new("NodeGroupOutput")
    for key, val in spec.get("nodes", {}).items():
        val = [val] if isinstance(val, str) else val
        n = nt.nodes.new(val[0])
        n.name = n.label = key
        for k, v in (val[1] if len(val) > 1 else {}).items():
            if k == "data_type" and hasattr(n, "data_type"):
                n.data_type = v
            else:
                setattr(n, k, _id_value(k.upper(), v))
        for coll_name, items in (val[3] if len(val) > 3 else {}).items():
            coll = getattr(n, coll_name)
            coll.clear()
            for it in items:
                coll.new(*it)
        nodes[key] = n
    for a, b in spec.get("pairs", []):
        nodes[a].pair_with_output(nodes[b])
    for key, val in spec.get("nodes", {}).items():  # defaults after pairing (zone sockets exist now)
        val = [val] if isinstance(val, str) else val
        for k, v in (val[2] if len(val) > 2 else {}).items():
            s = _sock(nodes, f"{key}.{k}", outputs=False)
            s.default_value = _id_value(s.type, v)
    for a, b in spec.get("links", []):
        source, target = _sock(nodes, a, True), _sock(nodes, b, False)
        if target.is_linked and not target.is_multi_input:
            raise ValueError(f"{b} has more than one incoming link")
        nt.links.new(source, target)
    _layout(nt)
    return nt


def _layout(nt):
    """Column layout by longest path from inputs (readable trees for humans)."""
    depth = {n: 0 for n in nt.nodes}
    for _ in range(len(nt.nodes)):
        changed = False
        for link in nt.links:
            d = depth[link.from_node] + 1
            if d > depth[link.to_node]:
                depth[link.to_node], changed = d, True
        if not changed:
            break
    rows = {}
    for n, d in sorted(depth.items(), key=lambda kv: kv[1]):
        r = rows.get(d, 0)
        n.location = (d * 260, -r * 220)
        rows[d] = r + 1


def _set_inputs(mod, values):
    inputs = {i.name: i for i in mod.node_group.interface.items_tree
              if getattr(i, "in_out", "") == "INPUT" and i.socket_type != "NodeSocketGeometry"}
    for k, v in values.items():
        if k not in inputs:
            raise ValueError(f"unknown modifier input {k!r}. Available: {list(inputs)}")
        socket = inputs[k]
        item = getattr(mod.properties.inputs, socket.identifier)
        kind = socket.socket_type.removeprefix("NodeSocket").upper()
        if v.startswith("@") and kind != "STRING":
            item.type, item.attribute_name = "ATTRIBUTE", v[1:]
        else:
            raw = v if kind in {"STRING", "OBJECT", "COLLECTION", "MATERIAL", "IMAGE"} else _parse_val(v)
            item.value = _id_value(kind, raw)


def _parse_val(s):
    for t in (int, float):
        try:
            return t(s)
        except ValueError:
            pass
    if "," in s:
        return tuple(float(x) for x in s.split(","))
    return {"true": True, "false": False}.get(s.lower(), s)


def build(spec, apply_to=None, values=None):
    """Build a candidate tree first. Only swap a previous managed tree after all links and inputs work."""
    if not isinstance(spec, dict):
        raise ValueError("--spec needs a JSON object")
    kind = spec.get("tree", "geometry")
    if kind not in TREE:
        raise ValueError(f"unknown tree kind: {kind}")
    if apply_to and kind != "geometry":
        raise ValueError("--apply requires a geometry tree")
    material = kind == "shader" and bool(spec.get("material"))
    name = spec.get("material" if material else "name")
    if not name:
        raise ValueError("spec needs a name (or a material for a shader)")
    storage = bpy.data.materials if material else bpy.data.node_groups
    old = storage.get(name)
    if old and not bx.owns(old, "gn_builder"):
        raise ValueError(f"{name!r} is an existing artist datablock. Give the spec a new name")
    target = bx.resolve_object(apply_to) if apply_to else None
    if material:
        candidate = old.copy() if old and not spec.get("clear", True) else storage.new(name)
        nt = candidate.node_tree
    else:
        nt = candidate = storage.new(name, TREE[kind])
    trial = None
    try:
        _populate(nt, spec, material)
        if target:
            # Validate the input values without changing the existing modifier on an invalid spec.
            trial = target.modifiers.new(name, "NODES")
            trial.show_viewport = False
            trial.node_group = nt
            _set_inputs(trial, values or {})
    except Exception:
        if trial is not None:
            target.modifiers.remove(trial)
        storage.remove(candidate)
        raise
    if target:
        previous = next((m for m in target.modifiers if m.type == "NODES" and old and m.node_group == old), None)
        if previous:
            target.modifiers.remove(trial)
            previous.node_group = nt
            _set_inputs(previous, values or {})
        else:
            trial.show_viewport = True
    if old:
        # Repoint other users of a shared generated tree without clearing a live graph in place.
        old.user_remap(candidate)
        storage.remove(old)
        candidate.name = name
    candidate.use_fake_user = not candidate.users
    bx.tag(candidate, "gn_builder")
    return nt


def run(spec=None, apply_to=None, set=None, describe_types=None):  # noqa: A002
    if describe_types:
        details = describe(describe_types)
        return {"ok": all("error" not in entry for entry in details.values()), "nodes": details}
    if isinstance(spec, str):
        with open(bpy.path.abspath(spec), encoding="utf-8") as f:
            spec = json.load(f)
    if set and not apply_to:
        raise ValueError("--set needs --apply OBJECT")
    values = dict(bx.key_values(set))
    nt = build(spec, apply_to, values)
    res = {"ok": True, "tree": nt.name, "nodes": len(nt.nodes), "links": len(nt.links)}
    warn = []
    if bpy.app.version == (5, 3, 0) and any(n.bl_idname == "GeometryNodeImageTexture" for n in nt.nodes):
        warn.append("Blender 5.3.0 can sample sRGB as raw data (#166995). Recheck this graph on 5.3.1")
    if apply_to:
        ob = bx.resolve_object(apply_to)
        mod = next(m for m in ob.modifiers if m.type == "NODES" and m.node_group == nt)
        bpy.context.view_layer.update()
        eo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = eo.to_mesh()
        try:
            res["evaluated"] = {"verts": len(me.vertices), "faces": len(me.polygons)} if me else None
        finally:
            eo.to_mesh_clear()
        res["modifier"] = mod.name
        warn.extend(w.message for w in getattr(mod, "node_warnings", []))
    if warn:
        res["node_warnings"] = warn[:10]
    return res


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--spec", default=None)
    p.add_argument("--apply", dest="apply_to", default=None)
    p.add_argument("--set", nargs="*", default=None)
    p.add_argument("--describe", dest="describe_types", nargs="+", default=None)
    p.add_argument("--save", default=None)
    bx.cli(run, p)
