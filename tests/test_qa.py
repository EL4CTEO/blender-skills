import os

import bmesh
import bpy
import fixtures as fx
import numpy as np
from run_all import TMP, requires_gpu, skill_module


def _qa():
    return skill_module("blender-asset-qa", "qa_check")


def test_clean_cube_passes():
    c = fx.cube("SM_Box", location=(0, 0, 1))
    fx.unwrap(c)
    c.data.materials.append(bpy.data.materials.new("M_Box"))
    r = _qa().run(objects=["SM_Box"])
    assert r["pass"], r
    assert r["objects"]["SM_Box"]["tris"] == 12 and r["ground_z"] == 0


def test_detects_zfighting_between_objects_and_within_mesh():
    fx.zfight_pair()
    r = _qa().run(objects=["ZF_A", "ZF_B"], uv=False)
    assert any("ZF_A<->ZF_B" in z["where"] for z in r["zfighting"]), r["zfighting"]
    r = _qa().run(objects=["ZF_Self"], uv=False)
    assert any(z["where"] == "ZF_Self" for z in r["zfighting"]), r
    assert not r["pass"]


def test_slightly_offset_coplanar_is_zfighting_but_far_is_not():
    fx.plane("P1")
    fx.plane("P2", location=(0.3, 0, 0.0004))
    fx.plane("P3", location=(0, 0, 0.05))
    r = _qa().run(objects=["P1", "P2"], uv=False)
    assert r["zfighting"], r
    r = _qa().run(objects=["P1", "P3"], uv=False)
    assert not r["zfighting"], r


def test_detects_floating_parts_and_objects():
    fx.detached_part()
    r = _qa().run(objects=["Body", "Floater"], uv=False)
    objs = sorted(f["object"] for f in r["floating"])
    assert objs == ["Body", "Floater"], r["floating"]


def test_touching_parts_are_not_floating():
    fx.cube("Base", size=2, location=(0, 0, 1))
    fx.cube("Top", size=1, location=(0, 0, 2.5))   # rests exactly on Base
    fx.cube("Pierce", size=0.5, location=(1, 0, 1))  # intersects Base
    r = _qa().run(objects=["Base", "Top", "Pierce"], uv=False)
    assert not r["floating"], r["floating"]


def test_enclosed_part_is_not_floating():
    fx.uv_sphere("Head", radius=1, location=(0, 0, 1))
    fx.uv_sphere("Eye", radius=0.2, location=(0, -0.6, 1.2))
    r = _qa().run(objects=["Head", "Eye"], uv=False)
    assert not r["floating"] and r["enclosed"], r


def test_detects_inverted_and_inconsistent_normals_and_back_to_back():
    c = fx.cube("Inv", location=(0, 0, 1))
    bm = bmesh.new()
    bm.from_mesh(c.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(c.data)
    bm.free()
    r = _qa().run(objects=["Inv"], uv=False)
    assert r["objects"]["Inv"]["inside_out_islands"] == 1
    d = fx.cube("Inc", location=(4, 0, 1))
    bm = bmesh.new()
    bm.from_mesh(d.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:1])
    bm.to_mesh(d.data)
    bm.free()
    r = _qa().run(objects=["Inc"], uv=False)
    assert r["objects"]["Inc"]["inconsistent_normals_edges"] == 4
    fx.cube("BB1", size=1, location=(10, 0, 0.5))
    fx.cube("BB2", size=1, location=(11, 0, 0.5))
    r = _qa().run(objects=["BB1", "BB2"], uv=False)
    assert r["back_to_back"] and not r["zfighting"], r


def test_small_part_far_from_origin_is_not_inside_out():
    # 3 mm joint spheres ~2.4 m out: origin-based float32 volume used to come out negative
    for k in range(12):
        fx.uv_sphere(f"Joint{k}", radius=0.003, segs=5, rings=4, location=(2.37 + 0.011 * k, 0.81, 0.97))
    r = _qa().run(objects=[f"Joint{k}" for k in range(12)], uv=False)
    assert sum(o["inside_out_islands"] for o in r["objects"].values()) == 0, r["objects"]


def test_stacked_uvs_are_overlap_and_stay_cheap():
    import time
    ob = fx.plane("Grid")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=59, use_grid_fill=True)   # 3600 quads
    bm.to_mesh(ob.data)
    bm.free()
    lay = ob.data.uv_layers.new(name="UVMap")   # per-face "reset" UVs: every quad covers 0-1
    for p in ob.data.polygons:
        for i, li in enumerate(p.loop_indices):
            lay.data[li].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[i]
    t = time.time()
    m = _qa().run(objects=["Grid"])["objects"]["Grid"]
    assert m["uv_overlap_pct"] == 100.0 and m["uv_coverage_pct"] == 100.0, m
    assert time.time() - t < 60, time.time() - t


def test_roblox_profile_flags_open_mesh_and_ngons():
    p = fx.plane("Flat")
    r = _qa().run(objects=["Flat"], profile="roblox", uv=False)
    assert r["objects"]["Flat"]["boundary_edges"] == 4
    assert any("watertight" in error for error in r["errors"])
    assert p


def test_incomplete_qa_and_extra_roblox_uv_sets_fail_review():
    c = fx.unwrap(fx.cube("SM_Box", location=(0, 0, 1)))
    c.data.materials.append(bpy.data.materials.new("M_Box"))
    r = _qa().run(objects=[c.name], max_tris=1)
    assert r["ok"] and not r["pass"] and not r["errors"] and "zfighting" in r["skipped"], r
    c.data.uv_layers.new(name="Lightmap")
    r = _qa().run(objects=[c.name], profile="roblox")
    assert not r["pass"] and any("one UV set" in e for e in r["errors"]), r


def test_review_shots_renders_sheet():
    requires_gpu()
    fx.cube("SM_Box", location=(0, 0, 1))
    r = skill_module("blender-asset-qa", "review_shots").run(out=str(TMP / "qa.png"), res=128, mode="wire")
    assert os.path.getsize(r["sheet"]) > 1000 and len(r["views"]) == 4
    assert "QA_Cam" not in bpy.data.objects and len(bpy.data.objects) == 1
    rs = skill_module("blender-asset-qa", "review_shots")
    assert rs.run(out=str(TMP / "qa3.png"), res=64, views=["front", "right", "top"])["layout"] == "3x1"
    r = rs.run(out=str(TMP / "qa5.png"), res=64, views=["front", "right", "back", "left", "top"])
    assert r["layout"] == "3x2", r
    im = bpy.data.images.load(r["sheet"])
    px = im.pixels[:]
    bpy.data.images.remove(im)
    corner = px[(64 * 3 - 1) * 4:(64 * 3 - 1) * 4 + 3]  # bottom-right cell is the unused one
    assert max(corner) < 0.99, corner  # background, not white


def test_review_shots_wire_stays_near_skinny_triangles():
    from unittest import mock

    def wedge(bm):
        a, b, c, d = [bm.verts.new(p) for p in ((-1, 0, 0), (1, 0, 0), (0, 0.001, 0), (0, 0, 1))]
        for face in ((a, c, b), (a, b, d), (b, c, d), (c, a, d)):
            bm.faces.new(face)

    source = fx.mesh_object("Wedge", wedge)

    def measure_wire(**_):
        wire, = (o for o in bpy.context.scene.objects if o.type == "MESH" and o != source)
        mesh = wire.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        thickness = wire.modifiers[-1].thickness
        gap = max((v.co - source.closest_point_on_mesh(v.co)[1]).length for v in mesh.vertices)
        assert 0 < gap <= thickness, gap / thickness
        return {"CANCELLED"}

    # Inspect the temporary geometry at render time without requiring a GPU.
    rs = skill_module("blender-asset-qa", "review_shots")
    with mock.patch.object(bpy.ops, "render") as render:
        render.render.side_effect = measure_wire
        try:
            rs.run(objects=[source.name], mode="wire", views=["front"], out=str(TMP / "wedge.png"))
        except RuntimeError as err:
            assert "review render failed" in str(err)
        render.render.assert_called_once()


def test_review_wire_thickness_accounts_for_parent_scale_and_restores_state():
    from unittest import mock
    ob = fx.cube("Scaled")
    parent = bpy.data.objects.new("Parent", None)
    bpy.context.scene.collection.objects.link(parent)
    ob.parent = parent
    ob.scale = (5, 2, 1)
    parent.scale = (4, 4, 4)
    parent.hide_render = True
    mesh, color = ob.data, tuple(ob.color)
    review = skill_module("blender-asset-qa", "review_shots")
    expected = review._bounds([ob])[1] * 0.006

    def measure(**_):
        wire, = (o for o in bpy.context.scene.objects if o.type == "MESH" and o != ob)
        assert abs(20 * wire.modifiers[-1].thickness - expected) < 1e-6
        return {"CANCELLED"}

    with mock.patch.object(bpy.ops, "render") as op:
        op.render.side_effect = measure
        for _ in range(2):
            try:
                review.run(objects=[ob.name], mode="wire", views=["right"], out=str(TMP / "scaled.png"))
            except RuntimeError as err:
                assert "review render failed" in str(err)
            else:
                raise AssertionError("cancelled render returned success")
            assert tuple(ob.color) == color and ob.data == mesh and not ob.modifiers
            assert parent.hide_render and len(bpy.context.scene.objects) == 2
            assert not bpy.data.cameras
        assert op.render.call_count == 2


def test_reviews_reject_partial_scope_and_unsafe_output():
    ob = fx.cube("Part")
    helper = bpy.data.objects.new("Pivot", None)
    bpy.context.scene.collection.objects.link(helper)
    review = skill_module("blender-asset-qa", "review_shots")
    for fn, kwargs in [(_qa().run, {"objects": [ob.name, helper.name]}),
                       (_qa().run, {"objects": [ob.name], "eps": float("nan")}),
                       (review.run, {"objects": [ob.name, helper.name]}),
                       (review.run, {"objects": [ob.name], "out": str(TMP / "source.blend")})]:
        try:
            fn(**kwargs)
        except ValueError:
            continue
        raise AssertionError(kwargs)


def test_material_and_texture_delivery_checks():
    ob = fx.unwrap(fx.cube("Crate"))
    good, bad = bpy.data.materials.new("M_Good"), bpy.data.materials.new("M_Bad")
    ob.data.materials.append(good)
    ob.data.materials.append(bad)
    ob.data.materials.append(None)  # unused empty slot
    for p in ob.data.polygons:
        p.material_index = 0 if p.index < 3 else 1
    nt = bad.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    rough = nt.nodes.new("ShaderNodeTexImage")
    rough.image = bpy.data.images.new("T_Crate_R", 8, 8)  # generated image, default sRGB
    nt.links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    nrm, nmap = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
    nrm.image = bpy.data.images.load(__file__)  # any existing file, then point it at a missing one
    nrm.image.filepath = "//textures/T_Crate_N_missing.png"
    nrm.image.colorspace_settings.is_data = True
    nt.links.new(nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    qa = skill_module("blender-asset-qa", "qa_check")
    r = qa.run(objects=["Crate"])
    errs, warns = " | ".join(r["errors"]), " | ".join(r["warnings"])
    assert "T_Crate_R feeds ['Roughness'] but is sRGB" in errs, errs
    assert "missing texture file" in errs and "material slot(s) ['2'] unused on source faces" in warns, (errs, warns)
    rough.image.colorspace_settings.is_data = True
    nt.nodes.remove(nrm)
    ob.data.materials.pop(index=2)
    r = qa.run(objects=["Crate"])
    assert not any("M_" in e or "slot" in e for e in r["errors"] + r["warnings"]), r
    ob.data.polygons[0].material_index = 1
    ob.data.materials[1] = None
    r = qa.run(objects=["Crate"])
    assert any("empty/missing material slot" in e for e in r["errors"]), r["errors"]


def test_unused_material_warning_is_scoped_to_source_faces():
    ob = fx.plane("Panel")
    for name in ("Outer", "Lining", "Spare"):
        ob.data.materials.append(bpy.data.materials.new(name))
    solidify = ob.modifiers.new("Solidify", "SOLIDIFY")
    solidify.thickness = 0.1
    solidify.material_offset = 1

    r = _qa().run(objects=[ob.name], profile="render")
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert {p.material_index for p in mesh.polygons} == {0, 1}
    assert r["pass"] and r["objects"][ob.name]["faces"] > 1, r
    expected = "Panel: material slot(s) ['Lining', 'Spare'] unused on source faces"
    assert sum(expected in w for w in r["warnings"]) == 1, r["warnings"]


def test_mirrored_object_is_not_inside_out_and_empty_mesh_is_flagged():
    c = fx.cube("Mirror", location=(0, 0, 1))
    c.scale = (-1, 1, 1)
    r = _qa().run(objects=["Mirror"], uv=False)
    assert r["objects"]["Mirror"]["inside_out_islands"] == 0, r
    assert any("negative scale" in e for e in r["errors"]), r
    fx.mesh_object("Hollow", lambda bm: None)
    r = _qa().run(objects=["Hollow"], uv=False)
    assert r["errors"] == ["Hollow: mesh has no faces"], r


def test_review_shots_material_mode_shows_image_textures():
    requires_gpu()
    ob = fx.unwrap(fx.cube("SM_Box", location=(0, 0, 0)))
    img = bpy.data.images.new("Green", 8, 8)
    img.generated_color = (0, 1, 0, 1)
    mat = bpy.data.materials.new("M_Tex")  # viewport color stays default grey: only the texture is green
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    ob.data.materials.append(mat)
    r = skill_module("blender-asset-qa", "review_shots").run(out=str(TMP / "qa_tex.png"), res=64, mode="material",
                                                             views=["three_quarter"])
    im = bpy.data.images.load(r["sheet"])
    px = np.array(im.pixels[:]).reshape(-1, 4)
    bpy.data.images.remove(im)
    green = int(((px[:, 1] > px[:, 0] + 0.2) & (px[:, 1] > px[:, 2] + 0.2)).sum())
    assert green > 300, f"texture colour not shown ({green} green pixels)"


def test_parts_touching_only_each_other_still_float():
    fx.cube("Main", size=4)
    fx.cube("Loose", size=1, location=(8, 0, 0))
    fx.cube("Loose_Cap", size=1, location=(8, 0, 1))
    r = skill_module("blender-asset-qa", "qa_check").run(objects=["Main", "Loose", "Loose_Cap"], uv=False)
    assert not r["pass"] and len(r["floating"]) == 1 and r["floating"][0]["touching_parts"] == 2, r


def test_touching_parts_enclosed_together_are_not_floating():
    fx.cube("Shell", size=6)
    fx.cube("Core", size=1)
    fx.cube("Core_Cap", size=1, location=(0, 0, 1))
    r = skill_module("blender-asset-qa", "qa_check").run(objects=["Shell", "Core", "Core_Cap"], uv=False)
    assert not r["floating"] and len(r["enclosed"]) == 1, r
