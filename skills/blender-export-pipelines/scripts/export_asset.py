"""Export objects/collections with engine presets, then verify the file.

Presets: roblox (FBX), roblox_gltf, unity (FBX), unity_skeletal, unreal (FBX), unreal_skeletal,
godot (GLB), web (GLB + meshopt + WebP), gltf (plain GLB), usd (USDZ/USD).
Selection: --objects (children included) or --collection; default = selected/visible meshes+armatures.
Hidden / viewport-disabled / unselectable members (e.g. LODs from make_lods) are shown for the export and
restored after; `objects` in the report lists what was really written.
--batch exports each top-level object to its own file at the world origin.
Usage:
  blender -b f.blend -P export_asset.py -- --preset unreal --objects SM_Crate --out //export/SM_Crate.fbx
      [--collection Export] [--batch] [--no-anim] [--draco] [--set key=value ...]
  MCP: import export_asset; print(export_asset.run(preset="godot", objects=["Hero"], out="//export/Hero.glb"))
GLB results include a parsed summary (meshes, materials, images, animations, skins, extensions).
"""
import json
import os
import struct
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

FBX_BASE = dict(use_selection=True, object_types={"MESH", "ARMATURE", "EMPTY", "OTHER"}, use_mesh_modifiers=True,
                mesh_smooth_type="FACE", add_leaf_bones=False, use_armature_deform_only=True,
                armature_nodetype="NULL", use_triangles=True, use_tspace=True, use_custom_props=False,
                bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0, path_mode="AUTO")
GLTF_BASE = dict(use_selection=True, export_format="GLB", export_yup=True, export_apply=True,
                 export_texcoords=True, export_normals=True, export_tangents=False,
                 export_materials="EXPORT", export_image_format="AUTO", export_animations=True,
                 export_animation_mode="ACTIONS", export_skins=True, export_morph=True,
                 export_influence_nb=4, export_def_bones=True, export_leaf_bone=False,
                 export_extras=False, export_cameras=False, export_lights=False)

PRESETS = {
    # Roblox: FBX Unit Scale imports at the same scale (Creator Hub); embed textures; no leaf bones
    "roblox": ("fbx", dict(apply_scale_options="FBX_SCALE_UNITS", path_mode="COPY", embed_textures=True,
                           use_tspace=False)),
    "roblox_gltf": ("gltf", dict(export_influence_nb=4)),
    # Unity: FBX All + Apply Transform -> scale 1, no -90 X rotation on import
    "unity": ("fbx", dict(apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                          axis_forward="-Z", axis_up="Y")),
    "unity_skeletal": ("fbx", dict(apply_scale_options="FBX_SCALE_ALL", bake_space_transform=False,
                                   axis_forward="-Z", axis_up="Y")),
    # Unreal: unit scale in the FBX header (no 100x root scale); smoothing groups; deform bones only
    "unreal": ("fbx", dict(apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y")),
    "unreal_skeletal": ("fbx", dict(apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                                    primary_bone_axis="Y", secondary_bone_axis="X")),
    "godot": ("gltf", dict(export_extras=True)),
    "web": ("gltf", dict(export_image_format="WEBP", export_image_quality=85,
                         export_meshopt_compression_enable=True)),
    "gltf": ("gltf", {}),
    "usd": ("usd", dict(selected_objects_only=True, export_materials=True, generate_preview_surface=True,
                        export_armatures=True, only_deform_bones=True, export_shapekeys=True,
                        export_textures_mode="NEW", relative_paths=True, convert_orientation=False)),
}
EXT = {"fbx": ".fbx", "gltf": ".glb", "usd": ".usdz"}


def glb_summary(path):
    """Parse the JSON chunk of a .glb (no import needed)."""
    with open(path, "rb") as f:
        magic, version, length = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF" or version != 2 or length != os.path.getsize(path):
            raise ValueError(f"{path}: invalid or truncated GLB 2.0 header")
        clen, ctype = struct.unpack("<II", f.read(8))
        if ctype != 0x4E4F534A or clen > length - 20:
            raise ValueError(f"{path}: invalid GLB JSON chunk")
        doc = json.loads(f.read(clen))
    tris = 0
    for m in doc.get("meshes", []):
        for p in m.get("primitives", []):
            mode = p.get("mode", 4)
            index = p.get("indices", p.get("attributes", {}).get("POSITION"))
            if index is None:
                continue
            count = doc["accessors"][index]["count"]
            if mode == 4:
                tris += count // 3
            elif mode in (5, 6):
                tris += max(count - 2, 0)
    return {k: len(doc.get(k, [])) for k in ("nodes", "meshes", "materials", "images", "animations", "skins")} | {
        "tris": tris, "extensions": doc.get("extensionsUsed", []),
        "animation_names": [a.get("name") for a in doc.get("animations", [])][:20]}


def _gather(objects, collection):
    if collection:
        col = bpy.data.collections.get(collection)
        if col is None:
            raise ValueError(f"collection not found: {collection}")
        return [o for o in col.all_objects if o.type in {"MESH", "ARMATURE", "EMPTY", "CURVE"}]
    obs = bx.objects(objects, types=("MESH", "ARMATURE", "EMPTY"))
    out = []
    for o in obs:
        out.append(o)
        out += [c for c in o.children_recursive if c.type in {"MESH", "ARMATURE", "EMPTY"}]
        if o.parent and o.parent.type == "ARMATURE":
            out.append(o.parent)
    return list(dict.fromkeys(out))


def _export(fmt, path, kw):
    if fmt == "fbx":
        return bpy.ops.export_scene.fbx(filepath=path, **kw)
    if fmt == "gltf":
        return bpy.ops.export_scene.gltf(filepath=path, **kw)
    return bpy.ops.wm.usd_export(filepath=path, **kw)


def _coerce(v):
    for t in (int, float):
        try:
            return t(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def _animated(o):
    """True if exporting o could carry animation (keys, NLA, drivers, constraints, shape-key anim, rigs)."""
    ad = o.animation_data
    sk = getattr(o.data, "shape_keys", None)
    return (o.type == "ARMATURE" or bool(o.constraints) or bool(ad and (ad.action or ad.nla_tracks or ad.drivers))
            or bool(sk and sk.animation_data))


def run(preset="gltf", objects=None, collection=None, out="", batch=False, no_anim=False,
        draco=False, set=None, **_):  # noqa: A002
    if objects and collection:
        raise ValueError("use one export scope: --objects or --collection")
    bx.object_mode()
    fmt, extra = PRESETS[preset]
    kw = dict(FBX_BASE if fmt == "fbx" else GLTF_BASE if fmt == "gltf" else {})
    kw.update(extra)
    if no_anim:
        kw.update({"bake_anim": False} if fmt == "fbx" else {"export_animations": False} if fmt == "gltf"
                  else {"export_animation": False})
    if draco and fmt == "gltf":
        kw.update(export_draco_mesh_compression_enable=True, export_meshopt_compression_enable=False)
    kw.update((k, _coerce(v)) for k, v in bx.key_values(set))
    for key in ("use_selection", "selected_objects_only"):  # FBX/glTF and USD names
        if key in kw and not kw[key]:  # also catches 0, which the exporters accept as false
            raise ValueError(f"--set {key}={kw[key]} would export the whole scene and misreport the "
                             "objects list; narrow the export with --objects/--collection instead")
    obs = _gather(objects, collection)
    if not obs:
        raise ValueError("nothing to export")
    warn = [f"{o.name}: unapplied scale {tuple(round(s, 3) for s in o.scale)}" for o in obs
            if o.type == "MESH" and any(abs(s - 1) > 1e-4 for s in o.scale)]
    warn += [f"{o.name}: n-gons present; tangents need tris/quads" for o in obs
             if o.type == "MESH" and fmt == "fbx" and kw.get("use_tspace") and not kw.get("use_triangles")
             and any(len(p.vertices) > 4 for p in o.data.polygons)]
    if kw.get("use_mesh_modifiers" if fmt == "fbx" else "export_apply"):
        for o in obs:
            live = [m.name for m in o.modifiers if m.type != "ARMATURE" and m.show_render]
            if o.type == "MESH" and o.data.shape_keys and live:
                warn.append(f"{o.name}: applying modifiers {live} can drop its shape keys. Verify with "
                            "check_export --require morphs, or apply them before adding the keys")
    # glTF single-armature mode adds EVERY armature action in the file, even ones driving other rigs
    # (e.g. the Rigify control rig's clip baked onto GAME_*): it lands as a bogus extra clip.
    if fmt == "gltf" and kw.get("export_animations") and "export_anim_single_armature" not in kw:
        names = {o.name for o in obs}
        foreign = []
        for a in bpy.data.actions:
            users = [u.name for s in a.slots if s.target_id_type == "OBJECT" for u in s.users()]
            if users and not names.intersection(users):
                foreign.append(a.name)
        if foreign:
            kw["export_anim_single_armature"] = False
            warn.append(f"skipped actions that animate non-exported objects: {foreign[:10]}; only the "
                        "exported objects' active action + NLA strips are exported (bake_action adds strips)")
    ext = ".gltf" if fmt == "gltf" and kw["export_format"] != "GLB" else EXT[fmt]
    default_name = bpy.path.clean_name(obs[0].name) + ext
    out = bpy.path.abspath(out) if out else os.path.join(
        os.path.dirname(bpy.data.filepath) or os.getcwd(), "export", default_name)
    if out.endswith(("/", os.sep)) or os.path.isdir(out):
        out = os.path.join(out, default_name)
    out = os.path.abspath(out)
    if not out.lower().endswith((".usd", ".usda", ".usdc", ".usdz") if fmt == "usd" else ext):
        out += ext  # the exporters append it anyway, and the report must name the file they write
    jobs = []
    if batch:
        roots = [o for o in obs if o.parent is None or o.parent not in obs]
        for r in roots:
            members = [r] + [c for c in r.children_recursive if c in obs]
            filename = bpy.path.clean_name(r.name) + ext
            jobs.append((os.path.join(os.path.dirname(out), filename), members, r))
    else:
        jobs.append((out, obs, None))
    if len({os.path.normcase(path) for path, _, _ in jobs}) != len(jobs):
        raise ValueError("batch names resolve to the same output file. Rename the conflicting roots")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    files = []
    for path, members, root in jobs:
        loc = None
        with bx.keep_selection(), bx.revealed(members):
            vl = bpy.context.view_layer  # objects of other scenes / excluded collections are not in it
            present = [m for m in members if vl.objects.get(m.name) == m]
            bx.select_only(present)
            exported = [m for m in present if m.select_get()]
            if not exported:
                raise ValueError(f"none of {[m.name for m in members]} can be selected for export "
                                 "(excluded collection or not in the active scene?)")
            vl.objects.active = exported[0]
            lost = [m.name for m in members if m not in exported]
            if lost:
                warn.append(f"not exported (cannot be selected: excluded collection or other scene): {lost}")
            if root is not None:
                loc = root.location.copy()
                # world = parent * basis: cancel the translation of an unexported parent too
                bpy.context.view_layer.update()
                parent = root.matrix_world @ root.matrix_basis.inverted() if root.parent else Matrix()
                root.location = parent.inverted().translation - root.delta_location
            jkw = kw
            if fmt == "fbx" and kw.get("bake_anim") and not any(_animated(m) for m in exported):
                jkw = dict(kw, bake_anim=False)  # static props: no baked transform "take" in the FBX
            try:
                res = _export(fmt, path, jkw)
            finally:
                if loc is not None:
                    root.location = loc
        rec = {"file": path, "ok": res == {"FINISHED"} and os.path.isfile(path) and os.path.getsize(path) > 0,
               "kb": round(os.path.getsize(path) / 1024, 1) if os.path.exists(path) else 0,
               "objects": [m.name for m in exported]}
        if path.lower().endswith(".glb") and rec["ok"]:
            rec["summary"] = glb_summary(path)
        files.append(rec)
    return {"ok": all(f["ok"] for f in files), "preset": preset, "format": fmt, "files": files,
            "warnings": warn}


if __name__ == "__main__":
    p = bx.add_common(bx.parser(__doc__), save=False)
    p.add_argument("--preset", default="gltf", choices=list(PRESETS))
    p.add_argument("--collection", default=None)
    p.add_argument("--out", default="")
    p.add_argument("--batch", action="store_true")
    p.add_argument("--no-anim", action="store_true")
    p.add_argument("--draco", action="store_true")
    p.add_argument("--set", nargs="*", default=None, help="extra exporter kwargs key=value")
    bx.cli(run, p)
