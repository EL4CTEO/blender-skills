import bpy
import fixtures as fx
from run_all import skill_module


def test_lods_halve_and_cleanup():
    fx.uv_sphere("SM_Rock", segs=64, rings=32)
    r = skill_module("blender-game-optimization", "make_lods").run(objects=["SM_Rock"], do_cleanup=True, rename=True)
    lods = r["lods"]["SM_Rock_LOD0"]
    assert lods["LOD1"] < lods["LOD0"] * 0.6 and lods["LOD3"] < lods["LOD0"] * 0.2, lods
    assert {"SM_Rock_LOD1", "SM_Rock_LOD2", "SM_Rock_LOD3"} <= set(bpy.data.objects.keys())


def test_mesh_stats_budget():
    ob = fx.uv_sphere("SM_Ball", segs=128, rings=64)
    for i in range(3):
        ob.data.materials.append(bpy.data.materials.new(f"M{i}"))
    r = skill_module("blender-game-optimization", "mesh_stats").run(objects=["SM_Ball"], budget="mobile")
    assert not r["budget"]["pass"] and any("tris" in o for o in r["budget"]["over"])
    assert any("materials" in o for o in r["budget"]["over"])


def test_mesh_stats_ignores_lod1_and_collision_meshes():
    fx.uv_sphere("SM_Prop_LOD0", segs=32, rings=16)
    ms = skill_module("blender-game-optimization", "mesh_stats")
    base = ms.run(objects=["SM_Prop_LOD0"])
    skill_module("blender-game-optimization", "make_lods").run(objects=["SM_Prop_LOD0"], ratios=[0.5, 0.25])
    fx.cube("UCX_SM_Prop_00")
    fx.cube("SM_Prop_Collision")
    fx.cube("Concrete_Col")  # ambiguous suffix: a render mesh, must stay counted
    for o in bpy.data.objects:
        o.hide_set(False)  # visible LODs + proxies: the scene a user sees and measures
    r = ms.run()
    assert r["total_tris"] == base["total_tris"] + 12 and r["draw_calls_est"] == base["draw_calls_est"] + 1, r
    roles = {k: v["role"] for k, v in r["objects"].items()}
    assert roles == {"SM_Prop_LOD0": "render", "SM_Prop_LOD1": "lod", "SM_Prop_LOD2": "lod",
                     "UCX_SM_Prop_00": "collision", "SM_Prop_Collision": "collision",
                     "Concrete_Col": "render"}, roles
    assert any("not counted" in n for n in r["notes"]), r
    assert r["excluded_tris"] > 0
    full = ms.run(include_extras=True)
    assert full["total_tris"] > r["total_tris"]
    only_lods = ms.run(objects=["SM_Prop_LOD1", "SM_Prop_LOD2"])  # nothing else asked for: measure them
    assert only_lods["total_tris"] > 0, only_lods


def test_make_lods_planar_dissolves_hard_surface():
    ob = fx.cube("SM_Box_LOD0", size=2)
    bpy.context.view_layer.objects.active = ob
    ob.modifiers.new("Sub", "SUBSURF").levels = 0
    # a flat, over-tessellated grid dissolves completely; the planar mode must not touch the borders
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    bm.to_mesh(ob.data)
    bm.free()
    r = skill_module("blender-game-optimization", "make_lods").run(objects=["SM_Box_LOD0"], mode="planar",
                                                                    angles=[5, 20])
    lods = r["lods"]["SM_Box_LOD0"]
    assert r["mode"] == "planar" and lods["LOD1"] < lods["LOD0"] // 4, lods
    assert not bpy.data.objects["SM_Box_LOD1"].modifiers
    four = skill_module("blender-game-optimization", "make_lods").run(
        objects=["SM_Box_LOD0"], mode="planar", ratios=[0.5, 0.25, 0.125, 0.06])
    assert sorted(k for k in four["lods"]["SM_Box_LOD0"] if k != "LOD0") == ["LOD1", "LOD2", "LOD3", "LOD4"], four


def test_viewport_disabled_mesh_is_measured_with_its_modifiers():
    ob = fx.cube("Dense")
    ob.modifiers.new("Subd", "SUBSURF").levels = 3
    ob.hide_viewport = True
    stats = skill_module("blender-game-optimization", "mesh_stats").run(objects=["Dense"])
    assert stats["total_tris"] == 768 and ob.hide_viewport, stats
    assert skill_module("blender-asset-qa", "qa_check").run(objects=["Dense"])["objects"]["Dense"]["tris"] == 768
    lods = skill_module("blender-game-optimization", "make_lods")
    assert lods.run(objects=["Dense"])["lods"]["Dense"]["LOD0"] == 768 and ob.hide_viewport
    assert any("Dense_LOD3" in w for w in lods.run(objects=["Dense"], ratios=[0.5])["warnings"])


def test_textures_inside_node_groups_count_toward_the_budget():
    ob = fx.cube("Grouped")
    mat = bpy.data.materials.new("M_Grouped")
    ob.data.materials.append(mat)
    group = bpy.data.node_groups.new("Layer", "ShaderNodeTree")
    group.nodes.new("ShaderNodeTexImage").image = bpy.data.images.new("Huge", 8192, 8)
    mat.node_tree.nodes.new("ShaderNodeGroup").node_tree = group
    stats = skill_module("blender-game-optimization", "mesh_stats").run(objects=["Grouped"], budget="mobile")
    assert not stats["pass"] and stats["textures"][0]["name"] == "Huge", stats
