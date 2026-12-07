import bpy
import fixtures as fx
from run_all import TMP, fresh, skill_module


def test_meshy_generate_imports_clean():
    src = TMP / "meshy_src.glb"
    fresh()
    root = bpy.data.objects.new("Root", None)
    bpy.context.scene.collection.objects.link(root)
    ob = fx.cube("Body")
    ob.parent = root
    root.location = (3, -2, 1)
    ob.scale = (0.5, 1, 2)
    bpy.ops.export_scene.gltf(filepath=str(src), export_format="GLB")
    fresh()
    gen = skill_module("blender-ai-generation", "meshy_generate")
    res = gen.run(model=str(src), height=1.5, name="SM_Gen")
    assert res["ok"] and res["objects"] == ["SM_Gen"] and res["collection"] == "SM_Gen", res
    assert res["tris"] == 12, res
    ob = bpy.data.objects["SM_Gen"]
    assert ob.parent is None and not [o for o in bpy.data.objects if o.type == "EMPTY"]
    assert tuple(ob.matrix_world.to_translation()) == (0, 0, 0) and tuple(ob.scale) == (1, 1, 1)
    zs = [v.co.z for v in ob.data.vertices]
    xs = [v.co.x for v in ob.data.vertices]
    assert abs(min(zs)) < 1e-4 and abs(max(zs) - 1.5) < 1e-4, (min(zs), max(zs))
    assert abs(min(xs) + max(xs)) < 1e-4
    assert abs(res["dimensions"][2] - 1.5) < 1e-3, res


def test_meshy_generate_needs_a_source():
    fresh()
    gen = skill_module("blender-ai-generation", "meshy_generate")
    try:
        gen.run()
    except ValueError as e:
        assert "--prompt" in str(e)
    else:
        raise AssertionError("run() without a source should fail")
