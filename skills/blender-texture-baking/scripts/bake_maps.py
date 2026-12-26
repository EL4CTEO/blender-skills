"""Bake texture maps with Cycles: high->low (selected-to-active) or self-bake procedural materials.

Maps: normal, ao, roughness, basecolor, metallic, opacity, emit, id, thickness, curvature, combined.
Curvature: with --high it is baked from the high mesh's Pointiness (no false edges along UV seams);
without --high it is derived from the baked tangent normal map (seams can show as thin lines).
AO/thickness: objects outside the bake set (collision proxies, props, ground) are hidden from render
for those bakes so they cannot occlude; the report lists them under "ao_ignored_objects".
--pack-orm writes T_<name>_ORM (R=AO, G=Roughness, B=Metallic) from the baked maps.
Usage:
  blender -b f.blend -P bake_maps.py -- --low SM_Crate --high Crate_high [Crate_bolts]
      [--maps normal ao curvature] [--res 2048] [--samples 64] [--margin-px 16]
      [--extrusion 0.02] [--cage Crate_cage] [--directx] [--out //textures] [--name Crate]
      [--pack-orm] [--device GPU|CPU] [--save out.blend]
  Self-bake (no --high): bakes the low object's own materials (procedurals -> textures).
  MCP: import bake_maps; print(bake_maps.run(low="SM_Crate", high=["Crate_high"], maps=["normal","ao"]))
"""
import contextlib
import hashlib
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

NATIVE = {"normal": "NORMAL", "ao": "AO", "roughness": "ROUGHNESS", "emit": "EMIT",
          "combined": "COMBINED", "position": "POSITION"}
OVERRIDE = {"basecolor": "Base Color", "metallic": "Metallic", "opacity": "Alpha"}
OCCLUSION = ("ao", "thickness")
OCCLUDERS = {"MESH", "CURVE", "SURFACE", "FONT", "META", "CURVES", "POINTCLOUD", "VOLUME"}
FLAT_CURVATURE_STD = 0.01  # Pointiness of a too-coarse high mesh bakes as uniform 0.5
SUFFIX = {"normal": "N", "ao": "AO", "roughness": "R", "basecolor": "BC", "metallic": "M",
          "opacity": "A", "emit": "E", "id": "ID", "thickness": "TH", "curvature": "CURV",
          "combined": "C", "position": "POS"}


def _signal_override(mats, key):
    """Route a per-material signal into an Emission shader. Returns an undo list."""
    undo = []
    for mat in mats:
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
            or bx.node(nt, "OUTPUT_MATERIAL")
        if out is None:
            continue
        prev = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        bsdf = bx.node(nt, "BSDF_PRINCIPLED")
        col = em.inputs["Color"]
        if key in OVERRIDE and bsdf:
            s = bsdf.inputs[OVERRIDE[key]]
            if s.is_linked:
                nt.links.new(s.links[0].from_socket, col)
            else:
                v = s.default_value
                col.default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
        elif key == "id":
            h = hashlib.md5(mat.name.encode()).digest()
            col.default_value = (h[0] / 255, h[1] / 255, h[2] / 255, 1)
        elif key == "thickness":
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.inside, ao.samples = True, 16
            ao.inputs["Distance"].default_value = _thick_dist
            nt.links.new(ao.outputs["AO"], col)
            undo.append((nt, ao, None, None))
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        undo.append((nt, em, out, prev))
    return undo


def _pointiness_override(objs, gain=4.0):
    """Give every slot of `objs` an emission of Geometry > Pointiness (0.5 flat, >0.5 convex, <0.5 concave),
    centred and boosted by `gain`. Returns a function that puts the original materials back."""
    mat = bpy.data.materials.new("__BAKE_CURV__")
    nt = mat.node_tree
    nt.nodes.clear()
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = 0.5
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = gain
    add = nt.nodes.new("ShaderNodeMath")
    add.operation, add.use_clamp = "ADD", True
    add.inputs[1].default_value = 0.5
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    for a, b in ((geo.outputs["Pointiness"], sub.inputs[0]), (sub.outputs[0], mul.inputs[0]),
                 (mul.outputs[0], add.inputs[0]), (add.outputs[0], em.inputs["Color"]),
                 (em.outputs["Emission"], out.inputs["Surface"])):
        nt.links.new(a, b)
    saved = []
    for ob in objs:
        if ob.type != "MESH":
            continue
        if not ob.material_slots:
            ob.data.materials.append(mat)
            saved.append((ob, None))
        else:
            saved.append((ob, [s.material for s in ob.material_slots]))
            for s in ob.material_slots:
                s.material = mat

    def restore():
        for ob, mats in reversed(saved):  # objects sharing a mesh: the first record holds the originals
            if mats is None:
                ob.data.materials.clear()
            else:
                for s, m in zip(ob.material_slots, mats):
                    s.material = m
        bpy.data.materials.remove(mat)

    return restore


def _restore(undo):
    for nt, node, out, prev in reversed(undo):
        nt.nodes.remove(node)
        if out is not None and prev is not None:
            nt.links.new(prev, out.inputs["Surface"])


def _target_node(low, img):
    """Ensure every low material has an active Image node pointing at img."""
    nodes = []
    if not low.data.materials:
        low.data.materials.append(bpy.data.materials.new(f"M_{low.name}"))
    for slot in low.material_slots:
        if slot.material is None:
            slot.material = bpy.data.materials.new(f"M_{low.name}")
        nt = slot.material.node_tree
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image, n.label = img, "BAKE_TARGET"
        for o in nt.nodes:
            o.select = False
        n.select = True
        nt.nodes.active = n
        nodes.append((nt, n))
    return nodes


@contextlib.contextmanager
def _isolated(keep, hide_from_rays=()):
    """Only `keep` occludes: every other object is hidden from render (collision proxies, props, ground),
    and `hide_from_rays` (the low mesh in high->low) stops casting shadow/AO rays onto the high mesh."""
    keep = set(keep)
    saved = [(o, o.hide_render) for o in bpy.context.scene.objects
             if o not in keep and o.type in OCCLUDERS]  # lights, cameras, empties never occlude
    rays = [(o, o.visible_shadow, o.visible_diffuse, o.visible_glossy, o.visible_transmission)
            for o in hide_from_rays]
    try:
        for o, _ in saved:
            o.hide_render = True
        for o in hide_from_rays:
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = o.visible_transmission = False
        yield [o.name for o, was_hidden in saved if not was_hidden]
    finally:
        for o, h in saved:
            try:
                o.hide_render = h
            except ReferenceError:  # object deleted during the bake
                pass
        for o, *flags in rays:
            o.visible_shadow, o.visible_diffuse, o.visible_glossy, o.visible_transmission = flags


def _write(img, stem, out_dir, suffix=".png", fmt="PNG"):
    """Save under the intended name. A second bake in one session gets a .001 datablock, not a new file."""
    path = os.path.join(out_dir, stem + suffix)
    img.filepath_raw, img.file_format = path, fmt
    img.save()
    for other in bpy.data.images:
        if (other != img and other.source == "FILE" and not other.packed_file and other.filepath
                and os.path.abspath(bpy.path.abspath(other.filepath, library=other.library)) == os.path.abspath(path)):
            other.reload()
    return path


def _blur(x, r):
    for axis in (0, 1):
        x = sum(np.roll(x, k, axis=axis) for k in range(-r, r + 1)) / (2 * r + 1)
    return x


def _curvature_from_normal(img_n, res, strength=1.5, directx=False):
    """Divergence of the tangent normal field: convex > 0.5 (white), concave < 0.5 (dark)."""
    a = np.empty(res * res * 4, dtype=np.float32)
    img_n.pixels.foreach_get(a)
    a = a.reshape(res, res, 4)
    r = max(1, res // 512)  # smooth 8-bit stepping; scale with resolution
    nx, ny = _blur(a[..., 0] * 2 - 1, r), _blur(a[..., 1] * 2 - 1, r)
    if directx:
        ny = -ny
    dx = np.roll(nx, -1, axis=1) - np.roll(nx, 1, axis=1)
    dy = np.roll(ny, -1, axis=0) - np.roll(ny, 1, axis=0)
    c = np.clip(0.5 + _blur(dx + dy, r) * strength * res / 512, 0, 1)
    out = np.stack([c, c, c, np.ones_like(c)], -1)
    return out.ravel()


_thick_dist = 0.1


def run(low=None, high=None, maps=None, res=2048, samples=64, margin_px=16, extrusion=None,
        cage=None, directx=False, out="//textures", name=None, pack_orm=False, device="GPU",
        uv_layer=None, **_):
    global _thick_dist
    bx.object_mode()
    if not low:
        raise ValueError("--low is required")
    lo = bx.resolve_object(low)
    his = [bx.resolve_object(h) for h in (high or [])]
    if lo in his or any(ob.type != "MESH" for ob in [lo, *his]):
        raise ValueError("use distinct high and low mesh objects")
    if res < 1 or samples < 1 or margin_px < 0:
        raise ValueError("use positive resolution and samples with a non-negative margin")
    if not lo.data.uv_layers:
        raise ValueError(f"{low} has no UVs (see blender-retopology-uv)")
    maps = maps or (["normal", "ao"] if his else ["basecolor", "roughness", "metallic", "normal"])
    maps = list(maps)
    warnings = []
    if "curvature" in maps and "normal" not in maps and not his:
        maps = ["normal"] + maps  # no high mesh: curvature is derived from the normal map
    name = bpy.path.clean_name(name or low.removeprefix("SM_"))
    out_dir = bpy.path.abspath(out)
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    bake = sc.render.bake
    settings = [(sc.render, "engine"), (sc.cycles, "samples use_denoising"),
                (bake, "margin margin_type use_selected_to_active cage_extrusion max_ray_distance "
                       "use_cage cage_object normal_space normal_r normal_g normal_b target use_clear"),
                (lo.data.uv_layers, "active_index")]
    with bx.keep_selection(), bx.revealed([lo, *his]), bx.keep_settings(*settings), bx.cycles_device(sc, device) as backend:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = False
        bpy.context.view_layer.update()
        diag = max(lo.dimensions.length, 1e-3)
        _thick_dist = diag * 0.1
        ext = extrusion if extrusion is not None else diag * 0.02
        bake.margin, bake.margin_type = margin_px, "EXTEND"
        bake.use_selected_to_active = bool(his)
        bake.cage_extrusion = ext
        bake.max_ray_distance = ext * 2 if his else 0.0
        bake.use_cage = bool(cage)
        if cage:
            bake.cage_object = bx.resolve_object(cage)
        bake.normal_space = "TANGENT"
        bake.normal_r, bake.normal_g, bake.normal_b = "POS_X", ("NEG_Y" if directx else "POS_Y"), "POS_Z"
        bake.target = "IMAGE_TEXTURES"
        bake.use_clear = True
        if uv_layer:
            lo.data.uv_layers.active = lo.data.uv_layers[uv_layer]
        src_objs = his or [lo]
        src_mats = {s.material for o in src_objs for s in o.material_slots if s.material}
        bx.select_only(his + [lo], active=lo)
        if any(not ob.select_get() for ob in [lo, *his]):
            raise ValueError("one or more bake targets cannot be selected in this view layer")
        plain = sorted(m.name for m in src_mats if not bx.node(m.node_tree, "BSDF_PRINCIPLED"))
        unread = [k for k in maps if k in OVERRIDE]
        if plain and unread:
            warnings.append(f"{plain} have no Principled BSDF at material level: {unread} bake as a constant there")
        results, images = {}, {}
        isolated, fallback = set(), set()
        for key in maps:
            from_high = key == "curvature" and bool(his) and "curvature" not in fallback
            if key == "curvature" and not from_high:
                continue
            data = key not in ("basecolor", "emit", "combined", "id")
            img = bpy.data.images.new(f"T_{name}_{SUFFIX[key]}", res, res, alpha=False,
                                      float_buffer=key in ("position",), is_data=data)
            img.colorspace_settings.name = "Non-Color" if data else "sRGB"
            if key == "normal":
                img.generated_color = (0.5, 0.5, 1, 1)
            targets = _target_node(lo, img)
            undo, give_back = [], None
            try:
                if key in NATIVE:
                    btype, pf = NATIVE[key], set()
                elif from_high:
                    give_back = _pointiness_override(his)
                    btype, pf = "EMIT", set()
                else:
                    undo = _signal_override(src_mats, key)
                    btype = "EMIT"
                    pf = set()
                kw = {"type": btype}
                if pf:
                    kw["pass_filter"] = pf
                if key in OCCLUSION:  # AO/thickness measure occlusion: nothing outside the bake set may occlude
                    with _isolated(his + [lo], [lo] if his else ()) as hidden:
                        isolated.update(hidden)
                        r = bpy.ops.object.bake(**kw)
                else:
                    r = bpy.ops.object.bake(**kw)
                if r != {"FINISHED"}:
                    raise RuntimeError(f"bake {key} failed")
            finally:
                _restore(undo)
                if give_back:
                    give_back()
                for nt, n in targets:
                    nt.nodes.remove(n)
            if from_high:
                px = np.empty(res * res * 4, dtype=np.float32)
                img.pixels.foreach_get(px)
                covered = px.reshape(-1, 4)[:, 0]
                covered = covered[covered > 0.001]
                if covered.size == 0 or float(covered.std()) < FLAT_CURVATURE_STD:
                    # too-coarse high mesh: Pointiness is flat. Fall back to the normal-derived map.
                    bpy.data.images.remove(img)
                    fallback.add("curvature")
                    if "normal" not in maps:
                        maps.append("normal")
                    warnings.append("curvature: the high mesh is too coarse for Pointiness (flat map); used the "
                                    "normal-derived curvature instead. Subdivide the high mesh for cleaner edges.")
                    continue
            suffix, fmt = (".exr", "OPEN_EXR") if key == "position" else (".png", "PNG")
            images[key] = img
            results[key] = _write(img, f"T_{name}_{SUFFIX[key]}", out_dir, suffix, fmt)
        if "curvature" in maps and (not his or "curvature" in fallback):
            img = bpy.data.images.new(f"T_{name}_CURV", res, res, alpha=False, is_data=True)
            img.colorspace_settings.name = "Non-Color"
            img.pixels.foreach_set(_curvature_from_normal(images["normal"], res, directx=directx))
            results["curvature"] = _write(img, f"T_{name}_CURV", out_dir)
        if pack_orm:
            chans = []
            for k, default in (("ao", 1.0), ("roughness", 0.5), ("metallic", 0.0)):
                if k in images:
                    a = np.empty(res * res * 4, dtype=np.float32)
                    images[k].pixels.foreach_get(a)
                    chans.append(a.reshape(-1, 4)[:, 0])
                else:
                    chans.append(np.full(res * res, default, dtype=np.float32))
            orm = np.stack(chans + [np.ones(res * res, dtype=np.float32)], -1).ravel()
            img = bpy.data.images.new(f"T_{name}_ORM", res, res, alpha=False, is_data=True)
            img.colorspace_settings.name = "Non-Color"
            img.pixels.foreach_set(orm)
            results["orm"] = _write(img, f"T_{name}_ORM", out_dir)
    rep = {"ok": True, "device": backend, "extrusion": round(ext, 5), "res": res,
           "maps": {k: bpy.path.relpath(v) if bpy.data.filepath else v for k, v in results.items()}}
    if isolated:
        rep["ao_ignored_objects"] = sorted(isolated)  # hidden from AO/thickness rays so they cannot occlude
    if pack_orm:
        rep["orm_defaults"] = {k: v for k, v in (("ao", 1.0), ("roughness", 0.5), ("metallic", 0.0))
                               if k not in images}
    if warnings:
        rep["warnings"] = warnings
    return rep


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--low", required=True)
    p.add_argument("--high", nargs="*", default=None)
    p.add_argument("--maps", nargs="*", default=None,
                   choices=sorted(set(NATIVE) | set(OVERRIDE) | {"id", "thickness", "curvature"}))
    p.add_argument("--res", type=int, default=2048)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--margin-px", type=int, default=16)
    p.add_argument("--extrusion", type=float, default=None)
    p.add_argument("--cage", default=None)
    p.add_argument("--directx", action="store_true")
    p.add_argument("--out", default="//textures")
    p.add_argument("--name", default=None)
    p.add_argument("--pack-orm", action="store_true")
    p.add_argument("--device", default="GPU", choices=["GPU", "CPU"])
    p.add_argument("--uv-layer", default=None)
    p.add_argument("--save", default=None)
    bx.cli(run, p)
