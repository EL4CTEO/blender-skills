import bpy
import fixtures as fx
from run_all import TMP, fresh, skill_module


def _modules():
    return (skill_module("blender-export-pipelines", "export_asset"),
            skill_module("blender-export-pipelines", "check_export"))


def test_reimport_rejects_missing_channels_and_wrong_scale():
    exporter, check = _modules()
    ob = fx.cube("Block")
    ob.rotation_euler.z = 0.3
    path = str(TMP / "roundtrip.glb")
    exporter.run(objects=[ob.name], out=path)
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "source.blend"))
    report = check.run(file=path, source_objects=["Block"], max_tris=12, names=["Block"])
    assert report["pass"] and report["imported"]["tris"] == report["source"]["tris"] == 12, report
    r = check.run(file=path, dimensions=[0.02, 0.02, 0.02], max_tris=10, names=["NotHere"],
                  require=["skin", "morphs", "animation", "materials", "uv", "textures"])
    assert r["ok"] and not r["pass"] and len(r["errors"]) == 11, r
    assert r["imported"]["missing_uv"] == ["Block"], r


def test_reimport_measures_static_mesh_across_formats():
    exporter, check = _modules()
    for preset, suffix in (("unity", ".fbx"), ("gltf", ".glb"), ("usd", ".usdz")):
        fresh()
        chair = fx.unwrap(fx.cube("Chair"))
        chair.data.materials.append(bpy.data.materials.new("Oak"))
        chair.scale = (1, 0.5, 0.25)
        path = str(TMP / f"static{suffix}")
        assert exporter.run(objects=["Chair"], preset=preset, out=path)["ok"]
        r = check.run(file=path, dimensions=(2, 1, 0.5), require=["materials", "uv"])
        assert r["pass"] and r["imported"]["materials"] == 1, (preset, r)


def test_reimport_detects_skinned_animation_and_morphs():
    exporter, check = _modules()
    body, arm = fx.simple_character()
    body.shape_key_add(name="Basis")
    key = body.shape_key_add(name="Wider")
    for v in key.data:
        v.co.x *= 1.2
    arm.keyframe_insert("location", frame=1)
    arm.location.x += 1
    arm.keyframe_insert("location", frame=12)
    path = str(TMP / "motion.glb")
    bpy.context.scene.frame_set(1)
    result = exporter.run(objects=[arm.name], out=path)
    assert result["ok"], result
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "character.blend"))
    r = check.run(file=path, source_objects=["Char"], require=["skin", "animation", "morphs"], frame=1)
    assert r["pass"] and r["imported"]["morphs"] == 1 and r["imported"]["skinned"] == 1, r
    assert r["imported"]["morph_names"] == ["Wider"] and r["imported"]["clip_ranges"], r


def test_pose_samples_reject_swapped_weights_that_pass_in_rest_pose():
    exporter, check = _modules()
    body, arm = fx.simple_character()
    fx.unwrap(body)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 13
    bone = arm.pose.bones["chest"]
    bone.rotation_mode = "XYZ"
    for frame, angle in ((1, 0), (7, 0.6), (13, 0)):
        bone.rotation_euler.x = angle
        bone.keyframe_insert("rotation_euler", frame=frame)
    scene.frame_set(1)
    source = str(TMP / "skinned.blend")
    good, bad = (str(TMP / name) for name in ("bend.glb", "wrong-weights.glb"))
    bpy.ops.wm.save_as_mainfile(filepath=source)
    assert exporter.run(objects=[arm.name], out=good)["ok"]
    groups = body.vertex_groups
    groups["root"].name = "Temp"
    groups["chest"].name = "root"
    groups["Temp"].name = "chest"
    assert exporter.run(objects=[arm.name], out=bad)["ok"]
    for path, frames, track, expected in ((good, "1-13:5", True, True), (bad, "1,13", True, True),
                                          (bad, "1,7,13", False, False), (bad, "1,7,13", True, False)):
        bpy.ops.wm.open_mainfile(filepath=source)
        result = check.run(file=path, source_objects=["Char"], require=["skin", "animation"],
                           frames=frames, track_vertices=track)
        assert result["pass"] == expected and result["imported"]["fps"] == 30, result
        pos = result["positions"]
        if path == good:
            assert pos["samples"] == 4 and pos["max_error_m"] < 1e-5, result
        if not expected:
            assert pos["failed_count"] == 1 and pos["worst_frame"] == 7 and pos["max_error_m"] > 0.01, result


def test_position_sampling_requires_source_and_unambiguous_frames():
    exporter, check = _modules()
    ob = fx.cube("Block")
    path = str(TMP / "args.glb")
    exporter.run(objects=[ob.name], out=path)
    for kwargs in ({"track_vertices": True}, {"frames": "1-5"}, {"frames": "1-5", "frame": 1, "source_objects": ["Block"]},
                   {"position_tol": float("nan")}, {"center": [0, 0, float("inf")]},
                   {"center_tol": 0.2}, {"center_tol": -1, "center": [0, 0, 0]},
                   {"max_materials": -1}):
        try:
            check.run(file=path, **kwargs)
        except ValueError:
            assert "Block" in bpy.context.scene.objects
        else:
            raise AssertionError(kwargs)


def test_check_export_measures_placement_materials_and_active_uvs():
    exporter, check = _modules()
    ob = fx.unwrap(fx.cube("Crate", location=(1, -2, 0)))
    for name in ("Wood", "Metal", "Unused"):
        ob.data.materials.append(bpy.data.materials.new(name))
    ob.data.polygons[1].material_index = 1
    valid, invalid = (str(TMP / name) for name in ("valid-uv.glb", "invalid-uv.glb"))
    exporter.run(objects=[ob.name], out=valid)
    uv = ob.data.uv_layers.active
    for i in ob.data.polygons[0].loop_indices:
        uv.uv[i].vector = (1.5, 0.5)
    exporter.run(objects=[ob.name], out=invalid)
    ob.location.x += 0.003
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "moved.blend"))
    moved = check.run(file=valid, source_objects=["Crate"], center_tol=0.002)
    assert not moved["pass"] and len(moved["errors"]) == 1 and "center" in moved["errors"][0], moved
    good = check.run(file=valid, center=[1, -2, 0], max_materials=2, require=["uv01", "materials"])
    assert good["pass"] and good["imported"]["materials"] == 2, good
    assert good["imported"]["uv_issues"] == {}, good
    bad = check.run(file=invalid, center=[1, -2, 0.1], max_materials=1, require=["uv01"])
    assert not bad["pass"] and len(bad["errors"]) == 3, bad
    assert len(bad["imported"]["uv_issues"]["Crate"]) == 2, bad
    # Presence alone remains useful for intentional tiling.
    assert check.run(file=invalid, require=["uv"])["pass"]
