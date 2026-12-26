import os

import bpy
import fixtures as fx
import numpy as np
from run_all import TMP, skill_module


def _pixels(path):
    im = bpy.data.images.load(path)
    a = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(-1, 4)


def test_high_to_low_bake_normal_ao_curv_orm_basecolor():
    hi = fx.uv_sphere("Ball_high", radius=1, segs=64, rings=32)
    hi.modifiers.new("D", "DISPLACE").strength = 0.05
    tex = bpy.data.textures.new("N", "CLOUDS")
    tex.noise_scale = 0.2
    hi.modifiers["D"].texture = tex
    mat = bpy.data.materials.new("M_Red")
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (1, 0, 0, 1)
    hi.data.materials.append(mat)
    lo = fx.uv_sphere("SM_Ball", radius=1, segs=16, rings=8)
    fx.unwrap(lo)
    bake = skill_module("blender-texture-baking", "bake_maps")
    r = bake.run(low="SM_Ball", high=["Ball_high"], maps=["normal", "ao", "basecolor", "curvature"],
                 res=128, samples=4, device="CPU", out=str(TMP / "bake"), pack_orm=True)
    for k in ("normal", "ao", "basecolor", "curvature", "orm"):
        assert os.path.getsize(r["maps"][k]) > 0, k
    assert "warnings" not in r, r["warnings"]  # detailed high mesh: Pointiness curvature is used as is
    assert _pixels(r["maps"]["curvature"])[:, 0].std() > 0.01
    n = _pixels(r["maps"]["normal"])
    assert n[:, 2].mean() > 0.6 and n[:, 0].std() > 0.01      # tangent normal, with detail
    bc = _pixels(r["maps"]["basecolor"])
    assert bc[:, 0].max() > 0.9 and bc[:, 1].max() < 0.1          # red came through
    assert not any(n.label == "BAKE_TARGET" for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes)
    out = next(n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    assert out.inputs["Surface"].links[0].from_node.type == "BSDF_PRINCIPLED"  # restored


def test_self_bake_procedural_roughness():
    lo = fx.cube("SM_Box")
    fx.unwrap(lo)
    mat = bpy.data.materials.new("M_Box")
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Roughness"].default_value = 0.25
    lo.data.materials.append(mat)
    r = skill_module("blender-texture-baking", "bake_maps").run(
        low="SM_Box", maps=["roughness", "metallic"], res=64, samples=1, device="CPU", out=str(TMP / "bake2"))
    px = _pixels(r["maps"]["roughness"])
    assert abs(np.median(px[:, 0]) - 0.25) < 0.02


def test_hidden_high_source_is_baked_and_visibility_restored():
    hi = fx.uv_sphere("Hidden_high", radius=1.0, segs=32, rings=16)
    lo = fx.unwrap(fx.uv_sphere("Visible_low", radius=1.0, segs=16, rings=8))
    hi.hide_set(True)
    hi.hide_render = True
    hi.hide_select = True
    mat = bpy.data.materials.new("Green")
    hi.data.materials.append(mat)
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0, 1, 0, 1)
    sc = bpy.context.scene
    sc.cycles.samples = 123
    out = skill_module("blender-texture-baking", "bake_maps").run(
        low=lo.name, high=[hi.name], maps=["basecolor"], res=32, samples=1, device="CPU",
        pack_orm=True, out=str(TMP / "hidden"))
    px = _pixels(out["maps"]["basecolor"])
    assert px[:, 1].max() > 0.9 and px[:, 0].max() < 0.05, out
    assert hi.hide_render and hi.hide_select and hi.hide_get() and sc.cycles.samples == 123
    assert out["orm_defaults"] == {"ao": 1.0, "roughness": 0.5, "metallic": 0.0}


def test_ao_ignores_objects_outside_the_bake_set_and_curvature_from_high_has_no_seam_lines():
    bake = skill_module("blender-texture-baking", "bake_maps")
    fx.cube("SM_Prop", size=1)
    fx.cube("SM_Prop_COL", size=3)  # collision proxy surrounding the asset: must not occlude
    lo = bpy.data.objects["SM_Prop"]
    fx.unwrap(lo)
    r = bake.run(low="SM_Prop", maps=["ao"], res=64, samples=8, device="CPU", out=str(TMP / "bake_ao"))
    assert _pixels(r["maps"]["ao"])[:, 0].mean() > 0.3 and r["ao_ignored_objects"] == ["SM_Prop_COL"], r
    assert not bpy.data.objects["SM_Prop_COL"].hide_render  # restored

    hi = fx.uv_sphere("Ball_high", radius=1, segs=64, rings=32)
    lo2 = fx.uv_sphere("SM_Ball", radius=1, segs=16, rings=8)
    fx.unwrap(lo2)
    r = bake.run(low="SM_Ball", high=["Ball_high"], maps=["curvature"], res=64, samples=4, device="CPU",
                 out=str(TMP / "bake_curv"))
    c = _pixels(r["maps"]["curvature"])[:, 0]
    covered = c[c > 0]
    assert abs(float(np.median(covered)) - 0.5) < 0.1, np.median(covered)  # smooth sphere: flat, no seam edges
    assert not hi.data.materials, "temporary curvature material left behind"
    # a smooth, coarse high mesh has no Pointiness signal: fall back to the normal-derived map and say so
    assert any("too coarse" in w for w in r["warnings"]) and os.path.exists(r["maps"]["curvature"]), r
    assert os.path.exists(r["maps"]["curvature"]) and "normal" in r["maps"]


def test_curvature_bake_restores_shared_materials_and_overwrites_its_file():
    import tempfile
    high = fx.uv_sphere("Bolt_A", segs=48, rings=24)
    mat = bpy.data.materials.new("M_Bolt")
    high.data.materials.append(mat)
    twin = high.copy()
    twin.name = "Bolt_B"
    bpy.context.scene.collection.objects.link(twin)
    low = fx.uv_sphere("Bolt_Low", segs=12, rings=6)
    fx.unwrap(low)
    bake = skill_module("blender-texture-baking", "bake_maps")
    with tempfile.TemporaryDirectory() as out:
        for _ in range(2):
            r = bake.run(low="Bolt_Low", high=["Bolt_A", "Bolt_B"], maps=["curvature"], res=32, samples=1,
                         device="CPU", out=out, extrusion=0.2)
            assert [s.material for ob in (high, twin) for s in ob.material_slots] == [mat, mat]
        assert sorted(os.listdir(out)) == sorted(os.path.basename(p) for p in r["maps"].values()), os.listdir(out)
        assert not any(".001" in name for name in os.listdir(out))
