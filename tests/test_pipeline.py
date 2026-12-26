import os

import bpy
import fixtures as fx
from run_all import ROOT, TMP, fresh, skill_module


def test_batch_convert_report_script_shard():
    src = TMP / "batch_src"
    src.mkdir(exist_ok=True)
    for i, ext in enumerate(("fbx", "glb", "blend")):
        fresh()
        fx.cube(f"SM_Item{i}")
        p = str(src / f"item{i}.{ext}")
        if ext == "fbx":
            bpy.ops.export_scene.fbx(filepath=p)
        elif ext == "glb":
            bpy.ops.export_scene.gltf(filepath=p, export_format="GLB")
        else:
            bpy.ops.wm.save_as_mainfile(filepath=p)
    bp = skill_module("blender-pipeline-automation", "batch_process")
    assert len(bp.gather(str(src))) == 3
    r = bp.run(inp=str(src), op="convert", to="obj", out=str(TMP / "batch_out"))
    assert r["ok"] and r["files"] == 3, r
    assert {"item0.obj", "item1.obj", "item2.obj"} <= set(os.listdir(TMP / "batch_out"))
    r = bp.run(inp=str(src / "*.glb"), op="report")
    assert r["results"][0]["tris"] == 12
    qa = str(ROOT / "skills/blender-asset-qa/scripts/qa_check.py")
    r = bp.run(inp=str(src), op="script", script=qa, kwargs={"uv": False}, shard="0/2")
    assert r["files"] == 2 and all("pass" in x["result"] for x in r["results"]), r
    assert r["pass"] == all(x["result"]["pass"] for x in r["results"]), r


def test_batch_convert_coerces_numeric_set_values():
    fx.cube("SM_Coerce")
    path = TMP / "batch_coerce.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
    bp = skill_module("blender-pipeline-automation", "batch_process")
    out = TMP / "batch_coerce_out"
    r = bp.run(inp=str(path), op="convert", to="glb", out=str(out), set=["export_image_quality=85"])
    assert r["ok"] and (out / "batch_coerce.glb").exists(), r
    r = bp.run(inp=str(path), op="convert", to="fbx", out=str(out), set=["global_scale=2.0", "use_mesh_modifiers=false"])
    assert r["ok"] and (out / "batch_coerce.fbx").exists(), r


def test_batch_conversion_rejects_input_overwrites_and_output_collisions():
    first = TMP / "batch_collision_a"
    second = TMP / "batch_collision_b"
    first.mkdir(exist_ok=True)
    second.mkdir(exist_ok=True)
    fx.cube("SM_Original")
    files = [first / "same.blend", second / "same.blend"]
    for path in files:
        bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
    originals = [path.read_bytes() for path in files]
    bp = skill_module("blender-pipeline-automation", "batch_process")

    result = bp.run(inp=[str(path) for path in files], op="convert", to="blend")
    assert not result["ok"] and len(result["failed"]) == 2, result
    assert all("overwrite an input" in item["error"] for item in result["results"])
    assert [path.read_bytes() for path in files] == originals

    out = TMP / "batch_collision_output"
    for shard in ("0/2", "1/2"):
        result = bp.run(inp=[str(path) for path in files], op="convert", to="glb", out=str(out), shard=shard)
        assert not result["ok"] and len(result["failed"]) == 1, result
        assert "same output path" in result["results"][0]["error"]
    assert not out.exists()

    qa = str(ROOT / "skills/blender-asset-qa/scripts/qa_check.py")
    for folder in (first, out):
        r = bp.run(inp=[str(path) for path in files], op="script", script=qa, save_to=str(folder))
        assert not r["ok"] and len(r["failed"]) == 2, r
        assert [path.read_bytes() for path in files] == originals
    assert not out.exists()


def test_batch_propagates_check_rejection_and_does_not_save_execution_failures():
    fx.cube("SM_Box")
    path = TMP / "batch_rejected.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
    module = TMP / "batch_probe.py"
    module.write_text("def run(ok=True): return {'ok': ok, 'pass': False}", encoding="utf-8")
    bp = skill_module("blender-pipeline-automation", "batch_process")
    r = bp.run(inp=str(path), op="script", script=str(module))
    assert r["ok"] and not r["pass"] and r["rejected"] == [str(path)], r
    dest = TMP / "batch_failed"
    r = bp.run(inp=str(path), op="script", script=str(module), kwargs={"ok": False}, save_to=str(dest))
    assert not r["ok"] and r["failed"] == [str(path)] and not dest.exists(), r


def test_batch_accepts_a_real_file_name_with_brackets():
    folder = TMP / "in [old]"
    folder.mkdir(exist_ok=True)
    fx.cube("SM_Crate")
    path = str(folder / "crate.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
    assert skill_module("blender-pipeline-automation", "batch_process").gather(path) == [path]
