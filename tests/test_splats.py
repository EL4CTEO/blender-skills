import gzip
import struct

import bpy
import fixtures as fx
from run_all import TMP, skill_module


def _ply():
    path = TMP / "Scan.ply"
    cols = ("x y z nx ny nz f_dc_0 f_dc_1 f_dc_2 opacity scale_0 scale_1 scale_2 "
            "rot_0 rot_1 rot_2 rot_3").split()
    header = "ply\nformat ascii 1.0\nelement vertex 4\n"
    header += "".join(f"property float {c}\n" for c in cols) + "end_header\n"
    rows = [f"{i} 0 0 0 0 0 1 0 0 {i} -1 -2 -1 1 0 0 0\n" for i in range(4)]
    path.write_text(header + "".join(rows), encoding="ascii", newline="\n")
    return str(path)


def test_splat_header_budget_and_regular_ply():
    tool = skill_module("blender-gaussian-splats", "splat")
    path = _ply()
    report = tool.run(file=path, header_only=True, max_points=3)
    assert not report["pass"] and report["header"]["points"] == 4, report
    assert report["native"] == (bpy.app.version >= (5, 3, 0))
    assert tool.run(file=path, header_only=True, max_points=4)["pass"]
    ordinary = TMP / "ordinary.ply"
    ordinary.write_text("ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nend_header\n0\n")
    r = tool.run(file=str(ordinary), header_only=True)
    assert not r["pass"] and "opacity" in r["header"]["missing_fields"], r
    for filepath in (path, str(ordinary)):
        try:
            tool.run(file=filepath, max_points=3)
        except ValueError:
            continue
        raise AssertionError("invalid input should not import")
    assert len(bpy.data.objects) == 0


def test_native_splats_crop_preserves_point_attributes_and_selection():
    tool = skill_module("blender-gaussian-splats", "splat")
    if bpy.app.version < (5, 3, 0):
        try:
            tool.run(file=_ply())
        except RuntimeError as err:
            assert "5.3" in str(err)
            return
        raise AssertionError("native import must be gated on LTS")
    active = fx.cube("Keep selected")
    bpy.context.view_layer.update()
    active.select_set(True)
    bpy.context.view_layer.objects.active = active
    r = tool.run(file=_ply())
    assert r["pass"] and r["points"] == 4 and r["opacity_range"][0] == 0.5, r
    assert bpy.context.selected_objects == [active] and bpy.context.object == active
    cloud = bpy.data.objects[r["object"]]
    sh = cloud.data.attributes.new("radiance:sh_0", "FLOAT_VECTOR", "POINT")
    sh.data[2].vector = [0.1, 0.2, 0.3]
    cloud.location.x = 8
    bpy.context.view_layer.update()
    opts = dict(object=cloud.name, min_opacity=0.7, bounds=[0, -1, -1, 2.5, 1, 1])
    preview = tool.run(**opts)
    assert preview["kept"] == 2 and "hidden_copy" not in preview, preview
    result = tool.run(**opts, copy="Trimmed")
    copy = bpy.data.objects[result["hidden_copy"]]
    assert copy.hide_render and copy.hide_get() and copy.matrix_world == cloud.matrix_world
    assert len(copy.data.points) == 2 and len(cloud.data.points) == 4
    for layer in ("position", "radiance:base", "radiance:sh_0", "scale", "rotation"):
        prop = "value" if layer == "rotation" else "vector"
        for i in range(2):
            assert tuple(getattr(copy.data.attributes[layer].data[i], prop)) == tuple(
                getattr(cloud.data.attributes[layer].data[i+1], prop)), layer
    cloud.data.attributes["scale"].data[0].vector = (0, 0, 0)
    r = tool.run(object=cloud.name)
    assert not r["pass"] and r["invalid_points"] == 1, r
    assert tool.run(object=copy.name)["pass"]


def test_spz_v2_header_and_import():
    path = TMP / "single.spz"
    with gzip.open(path, "wb") as f:
        f.write(struct.pack("<4sII4B", b"NGSP", 2, 1, 0, 12, 0, 0))
        f.write(bytes([0]*9 + [240, 255, 128, 64, 100, 100, 100, 128, 128, 128]))
    tool = skill_module("blender-gaussian-splats", "splat")
    h = tool.run(file=str(path), header_only=True)
    assert h["pass"] and h["header"]["sh_degree"] == 0 and h["header"]["version"] == 2
    if h["native"]:
        r = tool.run(file=str(path))
        assert r["pass"] and r["points"] == 1 and abs(r["opacity_range"][0] - 240/255) < 1e-5, r
