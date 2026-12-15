#!/usr/bin/env python3
"""Exercise the published-style npm install and JSON CLI in a clean project with spaces.

Usage: python tools/smoke_agent.py [--archive package.tgz]
Requires a host Python, Node.js, npm (unless --archive) and Blender. No registry writes.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def command(args, cwd, expected=0):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True, encoding="utf-8", errors="replace")
    if p.returncode != expected:
        raise RuntimeError(f"{args} returned {p.returncode} (expected {expected})\n{p.stdout[-3000:]}\n{p.stderr[-1500:]}")
    return p.stdout


def unpack(archive, dest):
    """Only copy regular files from the local package. Never install to the user profile."""
    with tarfile.open(archive, mode="r:gz") as tgz:
        for member in tgz:
            path = (dest / member.name).resolve()
            if not member.isfile() or not path.is_relative_to(dest / "package"):
                raise ValueError(f"unexpected package member: {member.name}")
            if "__pycache__" in path.parts or path.suffix == ".pyc" or path.name.endswith(".test.js"):
                raise ValueError(f"unexpected build artifact: {member.name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with tgz.extractfile(member) as src, path.open("wb") as target:
                shutil.copyfileobj(src, target)
    return dest / "package"


def exercise(project, package):
    cli = package / "cli" / "blender-skills.js"
    expected_version = json.loads((ROOT / "package.json").read_text("utf-8"))["version"]
    actual_version = command(["node", str(cli), "--version"], ROOT).strip()
    if actual_version != expected_version:
        raise ValueError(f"archive version {actual_version} differs from checkout {expected_version}")
    command(["node", str(cli), "--agent", "codex", "--project", str(project)], ROOT)
    skills = project / ".agents" / "skills"
    runner = skills / "blender-core" / "scripts" / "run_in_blender.py"
    source = ROOT / "skills"
    for path in source.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        installed = skills / path.relative_to(source)
        if not installed.is_file() or installed.read_bytes() != path.read_bytes():
            raise ValueError(f"missing or changed installed file: {path.relative_to(source)}")

    def invoke(*args, expected=0):
        # A Windows helper may inherit Blender's working directory beyond its lifetime.
        # Keep the working directory stable and put every generated file under the disposable project.
        line = command([sys.executable, str(runner), *args], ROOT, expected=expected)
        return json.loads(line)

    tools = invoke("--list")["tools"]
    info = invoke("--tool", "env_report", "--", "--limit", "3")
    if not any(row["name"] == "Cube" for row in info["inventory"]):
        raise AssertionError(info)
    print(f"Installed {len(list(skills.glob('*/SKILL.md')))} skills, {len(tools)} tools. "
          f"Blender {info['blender']} ({info['build']})", flush=True)
    spec = invoke("--tool", "uv_pack", "--", "--help")
    empty = invoke("--empty", "--expr", "import bpy, json; print(json.dumps(len(bpy.context.scene.objects)))")
    assert empty == 0, empty
    assert spec["options"]["--method"]["choices"] and "--save" in spec["options"]
    error = invoke("--tool", "uv_pack", "--", "--objects", expected=1)
    assert not error["ok"] and "--objects" in error["error"]

    def stage(tool, *args, scene=None, save=None, gate=False, expected=0):
        before = ["--blend", str(project / scene)] if scene else []
        after = ["--save", str(project / save)] if save else []
        flags = ["--require-pass"] if gate else []
        result = invoke(*before, "--tool", tool, *flags, "--", *args, *after, expected=expected)
        assert result["ok"] and (not gate or result["pass"] == (expected == 0)), result
        if save:
            assert Path(result["saved"]).is_file() and (project / save).stat().st_size > 0
        return result

    # A real handoff. Every stage must read the previous file in a new Blender process.
    stage("uv_pack", "--objects", "Cube", "--method", "seams", "--seams-from-sharp", "60", save="uv.blend")
    stage("build_pbr_material", "--objects", "Cube", "--name", "M_Ceramic", "--preset", "ceramic",
          scene="uv.blend", save="cup base.blend")
    stage("camera_frame", "--objects", "Cube", "--create", "Packshot", "--activate",
          scene="cup base.blend", save="framed.blend")
    stage("composite", "--apply", "--exposure", "0.5", scene="framed.blend", save="final.blend")
    qa = stage("qa_check", "--objects", "Cube", scene="final.blend", gate=True)
    assert qa["objects"]["Cube"]["tris"] == 12, qa
    render = stage("render_batch", "--engine", "CYCLES", "--device", "CPU", "--samples", "1",
                   "--res", "96", "54", "--percent", "100", "--out", "//preview.png", scene="final.blend")
    with (project / "preview.png").open("rb") as f:
        header = f.read(24)
    assert header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:]) == (96, 54), render
    delivery = str(project / "product.glb")
    output = stage("export_asset", "--objects", "Cube", "--out", delivery, scene="final.blend")
    assert output["files"][0]["summary"]["tris"] == 12, output
    checked = stage("check_export", "--file", delivery, "--source-objects", "Cube",
                    "--frames", "1,3", "--track-vertices", "--require", "uv01", "materials",
                    "--center-tol", "0.001", "--max-materials", "1", scene="final.blend", gate=True)
    assert checked["imported"]["dimensions_m"] == [2.0, 2.0, 2.0], checked
    assert checked["positions"]["samples"] == 2, checked
    assert checked["imported"]["uv_issues"] == {}, checked
    rejected = stage("check_export", "--file", delivery, "--max-tris", "10", gate=True, expected=3)
    assert rejected["errors"], rejected
    print("OK: installed CLI, JSON errors, saved scenes, PNG, GLB re-import, positive and negative gates")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=Path, help="test an existing local npm tarball")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="blender skills ") as tmp:
        dest = Path(tmp).resolve()
        archive = args.archive
        if archive is None:
            npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
            result = command([npm, "pack", "--offline", "--ignore-scripts", "--json",
                              "--pack-destination", str(dest)], ROOT)
            packed = json.loads(result)
            # npm 12 keys the result by package name. Older npm versions return a list.
            entry = next(iter(packed.values())) if isinstance(packed, dict) else packed[0]
            archive = dest / entry["filename"]
        exercise(dest / "agent project", unpack(archive, dest))


if __name__ == "__main__":
    main()
