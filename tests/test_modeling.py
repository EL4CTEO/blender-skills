import bpy
import fixtures as fx
from run_all import skill_module


def test_midpoly_stack_with_boolean_and_apply():
    m = skill_module("blender-hardsurface-modeling", "apply_stack")
    fx.cube("Body", size=2, location=(0, 0, 1))
    fx.cube("Cut", size=0.6, location=(0, -1, 1.2))
    r = m.run(objects=["Body"], cutters=["Cut"], preset="midpoly")
    o = r["objects"]["Body"]
    assert o["tris_final"] > o["tris_base"] and o["stack"][:3] == ["HS_Bool_Cut", "HS_Bevel", "HS_WeightedNormal"]
    assert bpy.data.objects["Cut"].hide_render
    r = m.run(objects=["Body"], cutters=["Cut"], preset="midpoly", triangulate=True, apply=True)
    assert not bpy.data.objects["Body"].modifiers and all("FAILED" not in a for a in r["objects"]["Body"]["applied"])
    assert bpy.data.objects["Body"].data.has_custom_normals


def test_subd_preset_adds_smooth_by_angle():
    m = skill_module("blender-hardsurface-modeling", "apply_stack")
    fx.cube("Box")
    r = m.run(objects=["Box"], preset="subd", solver="MANIFOLD")
    assert "HS_SmoothByAngle" in r["objects"]["Box"]["stack"]


def test_stack_preserves_unrelated_modifiers_and_shared_shading():
    mod = skill_module("blender-hardsurface-modeling", "apply_stack")
    a = fx.cube("Case")
    twin = bpy.data.objects.new("Other", a.data)
    bpy.context.scene.collection.objects.link(twin)
    a.modifiers.new("HS_Bevel", "WELD")
    for _ in range(2):
        mod.run(objects=["Case"])
        assert [m.type for m in a.modifiers] == ["WELD", "BEVEL", "WEIGHTED_NORMAL"]
    assert twin.data != a.data and not twin.modifiers


def test_hardsurface_snippet_attributes():
    ob = fx.cube("Attr")
    me = ob.data
    bw = me.attributes.get("bevel_weight_edge") or me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
    sh = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    bw.data[0].value = 1.0
    sh.data[0].value = True
    mod = ob.modifiers.new("B", "BEVEL")
    mod.limit_method = "WEIGHT"
    assert bpy.context.evaluated_depsgraph_get() and len(me.edges) == 12


def test_apply_keeps_shape_keys_and_handles_multi_user():
    m = skill_module("blender-hardsurface-modeling", "apply_stack")
    a = fx.cube("Keyed")
    a.shape_key_add(name="Basis")
    a.shape_key_add(name="Open")
    r = m.run(objects=["Keyed"], apply=True)
    assert r["objects"]["Keyed"]["applied"][0].startswith("SKIPPED") and len(a.data.shape_keys.key_blocks) == 2
    b = fx.cube("Shared", location=(4, 0, 0))
    twin = bpy.data.objects.new("Twin", b.data)
    bpy.context.scene.collection.objects.link(twin)
    r = m.run(objects=["Shared"], apply=True)
    assert not b.modifiers and len(b.data.polygons) > 6 and len(twin.data.polygons) == 6, r


def test_bevel_width_ignores_mirrored_and_parent_scale():
    stack = skill_module("blender-hardsurface-modeling", "apply_stack")
    mirrored, child = fx.cube("Mirrored"), fx.cube("Child", size=200)
    mirrored.scale = (-1, -1, -1)
    parent = bpy.data.objects.new("Root", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.scale = (0.01, 0.01, 0.01)
    child.parent = parent
    rows = stack.run(objects=["Mirrored", "Child"])["objects"]
    assert abs(rows["Mirrored"]["bevel_width"] - 0.02) < 1e-4, rows
    assert abs(rows["Child"]["bevel_width"] - 2) < 1e-3, rows


def test_apply_never_reorders_the_stack_before_an_existing_modifier():
    ob = fx.cube("Half")
    ob.modifiers.new("Mirror", "MIRROR")
    row = skill_module("blender-hardsurface-modeling", "apply_stack").run(objects=["Half"], apply=True)["objects"]["Half"]
    assert "Mirror" in row["applied"][0] and row["applied"][0].startswith("SKIPPED"), row
    assert row["stack"][0] == "Mirror" and len(row["stack"]) > 1, row
