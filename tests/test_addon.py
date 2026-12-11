import os
import shutil
import subprocess
import sys

import bpy
import fixtures as fx
from run_all import ROOT, TMP, skill_module


def test_template_validates_builds_and_registers():
    src = ROOT / "skills/blender-addon-development/assets/addon_template"
    exe = bpy.app.binary_path
    r = subprocess.run([exe, "--factory-startup", "--command", "extension", "validate", str(src)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    out = TMP / "ext_build"
    out.mkdir(exist_ok=True)
    r = subprocess.run([exe, "--factory-startup", "--command", "extension", "build", "--source-dir", str(src),
                        "--output-dir", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and any(p.suffix == ".zip" for p in out.iterdir()), r.stdout + r.stderr
    # register as a package in-process (what Blender does for an installed extension)
    pkg = TMP / "pkgs" / "my_tool"
    shutil.rmtree(pkg, ignore_errors=True)
    shutil.copytree(src, pkg)
    sys.path.insert(0, str(pkg.parent))
    import my_tool
    my_tool.register()
    try:
        ob = fx.cube("C")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(selected_objects=[ob], object=ob, active_object=ob):
            assert bpy.ops.my_tool.offset_selected(distance=2.0, axis="X") == {"FINISHED"}
            ob.lock_location[0] = True
            assert bpy.ops.my_tool.offset_selected(distance=2.0, axis="X") == {"CANCELLED"}
        assert ob.location.x == 2.0
        assert abs(bpy.context.scene.my_tool.distance - 0.1) < 1e-6
    finally:
        my_tool.unregister()
    assert os.path.isdir(pkg)
    assert not hasattr(bpy.types.Scene, "my_tool")
    bpy.types.Scene.my_tool = bpy.props.IntProperty(default=27)
    try:
        my_tool.register()
    except RuntimeError as err:
        assert "already registered" in str(err) and bpy.context.scene.my_tool == 27
    else:
        raise AssertionError("an unrelated property must not be overwritten")
    finally:
        del bpy.types.Scene.my_tool


def test_packaged_extension_checks_registration_and_detects_leaks():
    check = skill_module("blender-addon-development", "check_addon")
    src = ROOT / "skills/blender-addon-development/assets/addon_template"
    work = TMP / "extension example"
    shutil.copytree(src, work)
    manifest = work / "blender_manifest.toml"
    manifest.write_text(manifest.read_text("utf-8").replace('id = "my_tool"', 'id = "test_built_tool"'),
                        encoding="utf-8")
    ok = check.run(source_dir=str(work), exercise=True)
    assert ok["pass"] and ok["cycles"] == 2 and ok["scripts"] == 3, ok
    assert "test_built_tool" not in sys.modules and not hasattr(bpy.types.Scene, "my_tool")
    init = work / "__init__.py"
    init.write_text("import bpy\ndef register(): bpy.types.Scene.bas_leak = bpy.props.BoolProperty()\n"
                    "def unregister(): pass\n", encoding="utf-8")
    static = check.run(source_dir=str(work))
    assert static["pass"] and not static["cycles"] and not hasattr(bpy.types.Scene, "bas_leak"), static
    try:
        leak = check.run(source_dir=str(work), exercise=True)
        assert leak["ok"] and not leak["pass"] and leak["cycles"] == 1, leak
        assert "property Scene.bas_leak" in leak["added"], leak
    finally:
        if hasattr(bpy.types.Scene, "bas_leak"):
            del bpy.types.Scene.bas_leak
    (work / "ui.py").write_text("def broken(", encoding="utf-8")
    broken = check.run(source_dir=str(work))
    assert not broken["pass"] and broken["stage"] == "archive" and "SyntaxError" in broken["error"], broken
