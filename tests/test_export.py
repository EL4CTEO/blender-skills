import os

import bpy
import fixtures as fx
from run_all import TMP, fresh, skill_module


def _reimport_dims(path):
    fresh()
    if path.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    elif path.endswith(".glb"):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        bpy.ops.wm.usd_import(filepath=path)
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    return {o.name: tuple(round(d, 3) for d in o.dimensions) for o in meshes}, \
        {o.name: tuple(round(s, 3) for s in o.scale) for o in bpy.data.objects if o.type == "ARMATURE"}


def test_all_presets_roundtrip_scale():
    ex = skill_module("blender-export-pipelines", "export_asset")
    for preset in ex.PRESETS:
        fresh()
        fx.cube("SM_Box", size=2, location=(0, 0, 1))
        body, arm = fx.simple_character()
        r = ex.run(preset=preset, objects=["SM_Box", "Char"], out=str(TMP / "exp" / f"{preset}{ex.EXT[ex.PRESETS[preset][0]]}"))
        assert r["ok"], (preset, r)
        f = r["files"][0]
        assert f["kb"] > 0
        if "summary" in f:
            assert f["summary"]["meshes"] == 2 and f["summary"]["skins"] == 1, (preset, f["summary"])
        dims, arm_scales = _reimport_dims(f["file"])
        box = next(v for k, v in dims.items() if k.startswith("SM_Box"))
        assert all(abs(d - 2) < 0.01 for d in box), (preset, dims)
        for s in arm_scales.values():  # no 100x armature scale (Unreal/Roblox symptom)
            assert all(abs(x - 1) < 0.01 or abs(x - 0.01) < 1e-4 for x in s), (preset, s)


def test_batch_export_at_origin():
    ex = skill_module("blender-export-pipelines", "export_asset")
    fx.cube("SM_A", location=(5, 0, 0))
    fx.cube("SM_B", location=(-5, 0, 0))
    r = ex.run(preset="gltf", objects=["SM_A", "SM_B"], out=str(TMP / "batch" / "x.glb"), batch=True)
    names = sorted(os.path.basename(f["file"]) for f in r["files"])
    assert names == ["SM_A.glb", "SM_B.glb"]
    assert tuple(bpy.data.objects["SM_A"].location) == (5, 0, 0)  # restored


def test_static_fbx_has_no_animation_take():
    c = fx.unwrap(fx.cube("SM_Static"))
    path = str(TMP / "SM_Static.fbx")
    assert skill_module("blender-export-pipelines", "export_asset").run(
        preset="unreal", objects=[c.name], out=path)["files"][0]["ok"]
    fresh()
    bpy.ops.import_scene.fbx(filepath=path)
    assert not bpy.data.actions, [a.name for a in bpy.data.actions]


def test_hidden_lods_are_exported_and_flags_restored():
    ex = skill_module("blender-export-pipelines", "export_asset")
    for preset in ("unity", "gltf", "usd"):
        fresh()
        fx.uv_sphere("SM_Rock_LOD0", segs=16, rings=8)
        skill_module("blender-game-optimization", "make_lods").run(objects=["SM_Rock_LOD0"], ratios=[0.5])
        lod1 = bpy.data.objects["SM_Rock_LOD1"]
        assert lod1.hide_get() and lod1.hide_render
        lod1.hide_select = True   # also unselectable and disabled in viewports
        lod1.hide_viewport = True
        r = ex.run(preset=preset, objects=["SM_Rock_LOD0", "SM_Rock_LOD1"],
                   out=str(TMP / "exp_lod" / f"{preset}{ex.EXT[ex.PRESETS[preset][0]]}"))
        assert r["ok"] and r["files"][0]["objects"] == ["SM_Rock_LOD0", "SM_Rock_LOD1"], (preset, r)
        assert lod1.hide_get() and lod1.hide_select and lod1.hide_viewport and lod1.hide_render
        dims, _ = _reimport_dims(r["files"][0]["file"])
        assert len(dims) == 2, (preset, dims)  # LOD1 really is in the file


def test_objects_outside_the_view_layer_are_reported_not_listed_as_exported():
    ex = skill_module("blender-export-pipelines", "export_asset")
    fresh()
    fx.cube("SM_Keep", size=1)
    gone = fx.cube("SM_Gone", size=1, location=(3, 0, 0))
    col = bpy.data.collections.new("Excluded")
    bpy.context.scene.collection.children.link(col)
    for c in list(gone.users_collection):
        c.objects.unlink(gone)
    col.objects.link(gone)
    bpy.context.view_layer.layer_collection.children["Excluded"].exclude = True
    r = ex.run(preset="unity", objects=["SM_Keep", "SM_Gone"], out=str(TMP / "exp_excl" / "keep.fbx"))
    assert r["ok"] and r["files"][0]["objects"] == ["SM_Keep"], r
    assert any("SM_Gone" in w for w in r["warnings"]), r["warnings"]


def test_set_selection_off_fails_instead_of_exporting_everything():
    ex = skill_module("blender-export-pipelines", "export_asset")
    fresh()
    fx.cube("SM_Keep", size=1)
    fx.cube("SM_Other", size=1, location=(3, 0, 0))
    for preset, name, flag in (("unity", "sel.fbx", "use_selection=false"),
                               ("gltf", "sel.glb", "use_selection=0"),
                               ("usd", "sel.usda", "selected_objects_only=false")):
        out = str(TMP / "exp_sel" / name)
        try:
            ex.run(preset=preset, objects=["SM_Keep"], out=out, set=[flag])
        except ValueError as e:
            assert flag.split("=")[0] in str(e), e
        else:
            raise AssertionError(f"{flag} unexpectedly exported")
        assert not os.path.exists(out), out
