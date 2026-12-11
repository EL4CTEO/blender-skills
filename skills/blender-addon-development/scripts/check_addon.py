"""Build a Blender extension in a temporary directory, check the archive and optionally exercise registration.

Usage:
  blender -b --factory-startup -P check_addon.py -- --source-dir ./my_tool
  blender -b --factory-startup -P check_addon.py -- --source-dir ./my_tool --exercise

Background only. --exercise imports the packaged Python with normal process permissions.
Use it only for reviewed code. No user installation or preference writes by the checker.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import zipfile

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402


def _snapshot():
    """Catch common unregister leaks while excluding unrelated runtime values."""
    state = {f"type {name}" for name in dir(bpy.types)}
    for owner in ("Scene", "Object", "Mesh", "Material", "World", "WindowManager", "Armature", "Bone"):
        state.update(f"property {owner}.{key}" for key in getattr(bpy.types, owner).bl_rna.properties.keys())
    for name in dir(bpy.app.handlers):
        handlers = getattr(bpy.app.handlers, name)
        if isinstance(handlers, list):
            for i, fn in enumerate(handlers):
                state.add(f"handler {name}[{i}] {getattr(fn, '__module__', '')}.{getattr(fn, '__name__', '?')}")
    return state


def _exercise(folder, name, result):
    if name in sys.modules:
        raise ValueError(f"{name!r} is already imported. Test in a clean process or resolve the package name")
    before = _snapshot()
    spec = importlib.util.spec_from_file_location(name, folder / "__init__.py")
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    try:
        spec.loader.exec_module(package)
        for cycle in (1, 2):
            package.register()
            package.unregister()
            result["cycles"] = cycle
            after = _snapshot()
            if before != after:
                result["added"] = sorted(after - before)[:30]
                result["removed"] = sorted(before - after)[:30]
                raise ValueError(f"registration state changed after cycle {cycle}")
    finally:
        for module in list(sys.modules):
            if module == name or module.startswith(name + "."):
                del sys.modules[module]


def run(source_dir=None, exercise=False):
    if not bpy.app.background or not bpy.app.binary_path:
        raise RuntimeError("run check_addon with a dedicated background Blender executable")
    if not source_dir:
        raise ValueError("specify an extension directory with --source-dir")
    source = Path(bpy.path.abspath(source_dir)).resolve()
    if not source.is_dir():
        raise ValueError(f"missing extension directory: {source}")
    result = {"ok": True, "pass": False, "source": str(source), "stage": "manifest",
              "blender": bpy.app.version_string, "cycles": 0}
    try:
        manifest = tomllib.loads((source / "blender_manifest.toml").read_text("utf-8"))
        if manifest.get("type") != "add-on":
            raise ValueError("expected an add-on extension manifest")
        name = manifest["id"]
        result.update(id=name, version=manifest.get("version"), permissions=sorted(manifest.get("permissions", {})))
        with tempfile.TemporaryDirectory(prefix="blender extension ") as tmp:
            result["stage"] = "build"
            build = subprocess.run([bpy.app.binary_path, "--factory-startup", "--command", "extension", "build",
                                    "--source-dir", str(source), "--output-dir", tmp],
                                   text=True, encoding="utf-8", errors="replace", capture_output=True)
            archives = list(Path(tmp).glob("*.zip"))
            if build.returncode or len(archives) != 1:
                result["log_tail"] = (build.stdout + build.stderr).splitlines()[-12:]
                raise ValueError("Blender could not build one extension archive")
            result["stage"] = "archive"
            folder = Path(tmp) / "unpacked"
            with zipfile.ZipFile(archives[0]) as bundle:
                members = bundle.namelist()
                if not {"__init__.py", "blender_manifest.toml"} <= set(members):
                    raise ValueError("archive root needs __init__.py and blender_manifest.toml")
                scripts = [item for item in members if item.endswith(".py")]
                for item in scripts:
                    compile(bundle.read(item), item, "exec")
                result.update(files=len(members), scripts=len(scripts), bytes=archives[0].stat().st_size)
                if exercise:
                    bundle.extractall(folder)
            if exercise:
                result["stage"] = "registration"
                _exercise(folder, name, result)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    result.update({"pass": True, "stage": "complete"})
    return result


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--source-dir", required=True, help="directory containing blender_manifest.toml")
    p.add_argument("--exercise", action="store_true", help="import reviewed code and test two register/unregister cycles")
    bx.cli(run, p)
