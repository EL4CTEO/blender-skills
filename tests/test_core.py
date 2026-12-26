import contextlib
import inspect
import io
import json
import os
import pathlib
import re
import runpy
import shlex
import sys
from unittest import mock

import bpy
from run_all import ROOT, fresh, skill_module

FENCE = re.compile(r"```python\n(.*?)```", re.S)


def _run_md_blocks(md):
    """Execute every ```python block of a reference doc on a fresh scene."""
    blocks = FENCE.findall(pathlib.Path(md).read_text("utf-8"))
    assert blocks, f"no python blocks in {md}"
    for i, code in enumerate(blocks):
        if "render.render(" in code and os.environ.get("BAS_SKIP_GPU") == "1":
            continue  # needs a GPU context (CI without GPU)
        fresh()
        try:
            exec(compile(code, f"{pathlib.Path(md).name}[{i}]", "exec"), {"__name__": "__snippet__"})
        except Exception as e:
            raise AssertionError(f"{md} block {i} failed: {e}\n{code}") from e


def test_bpy_patterns_snippets_run():
    _run_md_blocks(ROOT / "skills/blender-core/references/bpy-patterns.md")


def test_env_report():
    settings = bpy.context.scene.render
    settings.resolution_x, settings.resolution_y = 1081, 1920
    settings.resolution_percentage, settings.pixel_aspect_y = 50, 1.15
    r = skill_module("blender-core", "env_report").run()
    assert r["ok"] and r["blender"].startswith(("5.", "6."))
    assert "CYCLES" in r["engines"] and "BLENDER_EEVEE" in r["engines"]
    assert r["render"] == {"resolution": [1081, 1920], "percentage": 50, "effective_px": [540, 960],
                           "pixel_aspect": [1.0, 1.15], "border": False, "crop": False}, r


def test_env_inventory_is_bounded_and_filterable():
    for name in ("Panel 2", "Panel 1", "Other"):
        ob = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    report = skill_module("blender-core", "env_report")
    assert "inventory" not in report.run()
    r = report.run(match="Panel*", limit=1)
    assert r["matches"] == 2 and r["inventory"][0]["name"] == "Panel 1", r
    assert r["build"] == bpy.app.build_hash.decode() and r["scene"] == bpy.context.scene.name


def test_all_headless_tools_describe_their_actual_arguments_without_running():
    runner = skill_module("blender-core", "run_in_blender")
    for name, path in runner.catalog().items():
        with mock.patch.object(sys, "argv", ["blender", "-P", str(path), "--", "--help"]), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            ns = runpy.run_path(str(path), run_name="__main__")
        rows = [json.loads(line[8:]) for line in out.getvalue().splitlines() if line.startswith("@@JSON@@")]
        assert len(rows) == 1 and rows[0]["ok"] and rows[0]["tool"] == path.name, (path, rows)
        params = inspect.signature(ns["run"]).parameters
        opts = rows[0]["options"]
        for flag, option in opts.items():
            keyword = option.get("dest", flag.lstrip("-").replace("-", "_"))
            assert keyword in params or flag == "--save", (path, flag, option)
            assert "default" not in option or option["default"] is not None, (path, flag)
        if name == "qa_check":
            assert opts["--no-uv"]["sets"] is False and opts["--no-uv"]["dest"] == "uv"
            assert "print" in opts["--profile"]["choices"]
            assert "--save" not in opts
    assert len(bpy.context.scene.objects) == 0


def test_documented_commands_parse_against_installed_tools():
    """Run both argparse layers on the examples. Do not execute Blender edits in the examples."""
    import _bpyx as bx
    runner = skill_module("blender-core", "run_in_blender")
    paths = runner.catalog()
    parsers = {}
    prefix = "python skills/blender-core/scripts/run_in_blender.py "
    for doc in [ROOT / "README.md", ROOT / "docs/install.md", *sorted((ROOT / "skills").glob("*/SKILL.md")),
                *sorted((ROOT / "skills").glob("*/references/*.md"))]:
        for line_no, line in enumerate(doc.read_text("utf-8").splitlines(), 1):
            if not line.startswith(prefix):
                continue
            argv = shlex.split(line[len(prefix):])
            end = argv.index("--") if "--" in argv else len(argv)
            try:
                options = runner.argument_parser().parse_args(argv[:end])
                if not options.tool:
                    continue
                tool = options.tool
                if tool not in parsers:
                    with mock.patch.object(bx, "cli") as cli:
                        runpy.run_path(str(paths[tool]), run_name="__main__")
                        parsers[tool] = cli.call_args.args[1]
                args = argv[end+1:]
                if args != ["--help"]:
                    parsers[tool].parse_args(args)
            except (KeyError, SystemExit) as exc:
                raise AssertionError(f"{doc}:{line_no}: {line}") from exc
    assert parsers, "no documented examples were exercised"


def test_documented_geometry_nodes_example():
    import fixtures as fx
    doc = (ROOT / "skills/blender-geometry-nodes/SKILL.md").read_text("utf-8")
    spec = json.loads(re.search(r"```json\n(.*?)```", doc, re.S).group(1))
    panel = fx.plane("Panel")
    result = skill_module("blender-geometry-nodes", "gn_builder").run(
        spec=spec, apply_to=panel.name, set=["Steps=2"])
    assert result["evaluated"]["faces"] == 16 and len(panel.data.polygons) == 1, result


def test_explicit_empty_scope_never_falls_back_to_all_visible_meshes():
    import _bpyx as bx
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    assert bx.objects(cube.name) == [cube] and bx.objects([cube.name, cube.name]) == [cube]
    with mock.patch.object(sys, "argv", ["blender", "--", "--objects"]), \
         contextlib.redirect_stdout(io.StringIO()) as out:
        called = mock.Mock()
        try:
            bx.cli(called, bx.add_common(bx.parser("Scope")))
        except SystemExit as exc:
            assert exc.code != 0
        called.assert_not_called()
    assert not json.loads(out.getvalue()[8:])["ok"]


def test_snippet_docs_across_skills():
    """Any reference doc tagged '(runs standalone)' must execute cleanly."""
    for md in sorted((ROOT / "skills").glob("*/references/*.md")):
        if "bpy-patterns" in md.name:
            continue
        head = md.read_text("utf-8").splitlines()[0]
        if "runs standalone" in head:
            _run_md_blocks(md)
    fresh()
    assert bpy.data.filepath == ""


def test_run_in_blender_undoes_git_bash_paths():
    """Under Git Bash (MSYSTEM set), MSYS turns `//out.png` into `/out.png`; the runner restores it."""
    rib = skill_module("blender-core", "run_in_blender")
    old = os.environ.get("MSYSTEM")
    try:
        os.environ["MSYSTEM"] = "MINGW64"
        assert rib.unmangle("/out.png") == "//out.png"
        assert rib.unmangle("/a") == "//a"
        assert rib.unmangle("//renders/x.png") == "//renders/x.png"
        assert rib.unmangle("/c/Users/me/x.blend") == "C:/Users/me/x.blend"
        assert rib.unmangle("C:/Users/me/x.blend") == "C:/Users/me/x.blend"
        assert rib.unmangle("--objects") == "--objects"
        os.environ.pop("MSYSTEM")
        assert rib.unmangle("/out.png") == "/out.png"  # macOS/Linux absolute paths are left alone
    finally:
        if old is None:
            os.environ.pop("MSYSTEM", None)
        else:
            os.environ["MSYSTEM"] = old
