"""font_coverage tests: Vietnamese coverage, missing emoji, text object scope, WOFF2 rejection."""
import pathlib
import tempfile

import bpy

from run_all import skill_module

HERE = pathlib.Path(__file__).parent
FONT = HERE / "assets" / "fonts" / "BeVietnamPro-Regular.ttf"
OFL = HERE / "assets" / "fonts" / "OFL.txt"


def test_fixture_has_vietnamese_glyphs():
    font_coverage = skill_module("blender-asset-qa", "font_coverage")
    assert FONT.is_file(), FONT
    assert OFL.is_file(), OFL
    result = font_coverage.run(font=str(FONT), text="Tiếng Việt", no_object_scan=True)
    assert result["pass"], result
    assert result["fonts"][0]["missing"] == [], result["fonts"][0]


def test_missing_emoji_is_reported():
    font_coverage = skill_module("blender-asset-qa", "font_coverage")
    result = font_coverage.run(font=str(FONT), text="Tiếng Việt 😀", no_object_scan=True)
    assert not result["pass"], result
    missing = {item["codepoint"] for item in result["fonts"][0]["missing"]}
    assert "U+1F600" in missing, result["fonts"][0]


def test_text_object_font_is_checked():
    font_coverage = skill_module("blender-asset-qa", "font_coverage")
    cu = bpy.data.curves.new("Label", "FONT")
    ob = bpy.data.objects.new("Label", cu)
    try:
        cu.body = "Tiếng Việt"
        cu.font = bpy.data.fonts.load(str(FONT))
        bpy.context.scene.collection.objects.link(ob)
        result = font_coverage.run(objects=["Label"])
        assert result["pass"], result
        assert "Label" in result["objects"], result["objects"]
    finally:
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.curves.remove(cu)


def test_woff2_is_rejected():
    font_coverage = skill_module("blender-asset-qa", "font_coverage")
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "font.woff2"
        path.write_bytes(b"wOF2" + b"\x00" * 28)
        result = font_coverage.run(font=str(path), text="A", no_object_scan=True)
        assert result["ok"] is False, result
        assert any("WOFF2" in error for error in result["errors"]), result["errors"]
