import os
import pathlib
import re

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
    r = skill_module("blender-core", "env_report").run()
    assert r["ok"] and r["blender"].startswith(("5.", "6."))
    assert "CYCLES" in r["engines"] and "BLENDER_EEVEE" in r["engines"]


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
