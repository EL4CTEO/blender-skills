import bpy
import fixtures as fx
from run_all import skill_module


def test_uv_pack_and_texel_density_set():
    fx.cube("SM_Crate", size=1)
    up = skill_module("blender-retopology-uv", "uv_pack")
    r = up.run(objects=["SM_Crate"], method="seams", seams_from_sharp=60, lightmap=True)
    assert r["objects"]["SM_Crate"]["seams_marked"] == 12
    assert r["objects"]["SM_Crate"]["uv_maps"] == ["UVMap", "UVMap_Lightmap"]
    td = skill_module("blender-retopology-uv", "texel_density")
    m = td.run(objects=["SM_Crate"], res=1024)["objects"]["SM_Crate"]
    assert m["px_per_m"] > 0 and m["spread"] < 1.3, m
    assert not r["warnings"], r
    s = td.run(objects=["SM_Crate"], res=1024, set=200)["objects"]["SM_Crate"]
    assert abs(s["after"]["px_per_m"] - 200) < 5 and s["after"]["fits_0_1"], s
    s = td.run(objects=["SM_Crate"], res=1024, set=5000)["objects"]["SM_Crate"]
    assert not s["after"]["fits_0_1"]


def test_uv_pack_warns_without_seams():
    fx.cube("SM_Bare", size=1)
    up = skill_module("blender-retopology-uv", "uv_pack")
    r = up.run(objects=["SM_Bare"], method="min_stretch")
    assert any("no seams" in w and "SM_Bare" in w for w in r["warnings"]), r
    assert not up.run(objects=["SM_Bare"], method="smart")["warnings"]


def test_density_in_meters_and_shared_tile_across_two_meshes():
    a = fx.plane("Panel", size=100)
    b = bpy.data.objects.new("Shared", a.data)
    bpy.context.scene.collection.objects.link(b)
    b.location.x = 150
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01
    uv = skill_module("blender-retopology-uv", "uv_pack")
    uv.run(objects=["Panel", "Shared"])
    assert a.data != b.data
    density = skill_module("blender-retopology-uv", "texel_density")
    report = density.run(objects=["Panel", "Shared"], res=1024, set=256)
    assert report["pass"], report
    boxes = []
    for ob in (a, b):
        assert abs(report["objects"][ob.name]["after"]["px_per_m"] - 256) < 1, report
        coords = [item.uv for item in ob.data.uv_layers.active.data]
        boxes.append([(min(v[i] for v in coords), max(v[i] for v in coords)) for i in range(2)])
        # A one-meter panel must occupy one quarter of a 1024-pixel tile along both axes.
        assert all(abs(hi - lo - 0.25) < 0.001 for lo, hi in boxes[-1]), boxes
    assert any(first[1] < second[0] or second[1] < first[0] for first, second in zip(*boxes)), boxes


def test_auto_retopo_methods():
    rt = skill_module("blender-retopology-uv", "auto_retopo")
    fx.uv_sphere("Dense", segs=96, rings=48)
    r = rt.run(objects=["Dense"], method="decimate", tris=1600)
    o = r["objects"]["Dense"]
    assert o["tris_after"] <= 1700 and "Dense_low" in bpy.data.objects
    bpy.data.objects.remove(bpy.data.objects["Dense_low"])
    bpy.data.objects["Dense"].hide_set(False)
    r = rt.run(objects=["Dense"], method="quadriflow", tris=1200)
    o = r["objects"]["Dense"]
    assert 300 < o["faces_after"] < 1200, o


def test_auto_retopo_quadriflow_voxel_first():
    # voxel remesh runs before quadriflow (fast on dense meshes); no orphan mesh copies leak
    fx.uv_sphere("Dense2", segs=96, rings=48)
    rt = skill_module("blender-retopology-uv", "auto_retopo")
    calls, ops = [], bpy.ops.object

    class _Obj:
        def __getattr__(self, n):
            return lambda *a, **k: (calls.append(n), getattr(ops, n)(*a, **k))[1]

    class _Ops:
        object = _Obj()

    class _Bpy:
        ops = _Ops()

        def __getattr__(self, n):
            return getattr(bpy, n)

    meshes = len(bpy.data.meshes)
    rt.bpy = _Bpy()
    try:
        rt.run(objects=["Dense2"], method="quadriflow", tris=800)
    finally:
        rt.bpy = bpy
    remesh = [c for c in calls if c.endswith("remesh")]
    assert remesh[:2] == ["voxel_remesh", "quadriflow_remesh"], calls
    assert len(bpy.data.meshes) == meshes + 1


def test_decimate_drops_shape_keys_instead_of_failing():
    s = fx.uv_sphere("Keyed", segs=64, rings=32)
    s.shape_key_add(name="Basis")
    s.shape_key_add(name="Smile")
    r = skill_module("blender-retopology-uv", "auto_retopo").run(objects=["Keyed"], method="decimate", tris=500)
    o = r["objects"]["Keyed"]
    assert o["shape_keys_dropped"] and o["tris_after"] <= 550 and s.data.shape_keys, r


def test_uv_tools_reach_hidden_faces_and_objects_and_keep_the_selection():
    shown, hidden, other = fx.cube("Shown"), fx.cube("Hidden"), fx.cube("Other")
    for face in list(shown.data.polygons)[:3]:
        face.hide = True
    hidden.hide_set(True)
    shown.select_set(False)
    other.select_set(True)
    bpy.context.view_layer.objects.active = other
    skill_module("blender-retopology-uv", "uv_pack").run(objects=["Shown", "Hidden"])
    qa = skill_module("blender-asset-qa", "qa_check")
    for ob in (shown, hidden):
        assert qa.run(objects=[ob.name])["objects"][ob.name]["uv_overlap_pct"] == 0, ob.name
    assert sum(f.hide for f in shown.data.polygons) == 3 and hidden.hide_get()
    assert [o.name for o in bpy.context.selected_objects] == ["Other"]
    density = skill_module("blender-retopology-uv", "texel_density").run(objects=["Hidden"], set=64)
    assert density["pass"] and hidden.hide_get(), density


def test_uv_pack_refuses_an_excluded_collection():
    ob = fx.cube("Away")
    col = bpy.data.collections.new("Excluded")
    bpy.context.scene.collection.children.link(col)
    col.objects.link(ob)
    bpy.context.scene.collection.objects.unlink(ob)
    bpy.context.view_layer.layer_collection.children["Excluded"].exclude = True
    try:
        skill_module("blender-retopology-uv", "uv_pack").run(objects=["Away"])
    except ValueError as exc:
        assert "Away" in str(exc)
    else:
        raise AssertionError("an unreachable object was reported as unwrapped")


def test_lightmap_method_keeps_authored_uvs():
    ob = fx.cube("Trim")
    fx.unwrap(ob)
    for loop in ob.data.uv_layers[0].data:
        loop.uv *= 0.25
    before = [tuple(loop.uv) for loop in ob.data.uv_layers[0].data]
    up = skill_module("blender-retopology-uv", "uv_pack")
    row = up.run(objects=["Trim"], method="lightmap")["objects"]["Trim"]
    assert row["uv_maps"][-1] == "UVMap_Lightmap" and ob.data.uv_layers.active_index == 0
    assert [tuple(loop.uv) for loop in ob.data.uv_layers[0].data] == before


def test_retopo_density_does_not_depend_on_object_scale():
    ob = fx.uv_sphere("Ball")
    ob.scale = (20, 20, 20)
    row = skill_module("blender-retopology-uv", "auto_retopo").run(objects=["Ball"], tris=1000)["objects"]["Ball"]
    low = bpy.data.objects[row["low"]]
    assert low.data.remesh_voxel_size < 0.2 and 600 < row["tris_after"] < 1400, row
