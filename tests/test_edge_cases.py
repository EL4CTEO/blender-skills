"""Transforms, drivers, markers and repeated runs that once gave a wrong result with ok=true."""
import math

import bpy
import fixtures as fx
from bpy_extras import anim_utils
from mathutils import Matrix, Vector
from run_all import TMP, skill_module


def _tool(skill, name):
    return skill_module(f"blender-{skill}", name)


def _rig(name, bones):
    """bones: (name, head, tail, parent or None)."""
    ob = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, head, tail, parent in bones:
        eb = ob.data.edit_bones.new(bone)
        eb.head, eb.tail = head, tail
        eb.parent = ob.data.edit_bones[parent] if parent else None
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def _clip(rig, name, bone, path, keys):
    rig.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    pb = rig.pose.bones[bone]
    pb.rotation_mode = "XYZ"
    for frame, value in keys:
        setattr(pb, path, value)
        pb.keyframe_insert(path, frame=frame)
    return act


def _play(rig, action, frame):
    act = bpy.data.actions[action]
    rig.animation_data.action = act
    rig.animation_data.action_slot = act.slots[0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


ROOT = ("root", (0, 0, 0), (0, 0, 0.2), None)


def _object(name):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def test_self_bake_keeps_constraints_for_every_clip():
    rig = _rig("Rig", [ROOT, ("b", (0, 0, 1), (0, 0, 2), None)])
    goal = _object("Goal")
    goal.location = (3, 0, 0)
    rig.pose.bones["b"].constraints.new("COPY_LOCATION").target = goal
    for name in "AB":
        _clip(rig, name, "root", "location", ((1, (0, 0, 0)), (10, (1, 0, 0))))
    r = _tool("animation", "bake_action").run(source="Rig", target="Rig", actions=["A", "B"], root_motion="xy")
    assert not rig.pose.bones["b"].constraints and "skipped" in r["baked"][0]["root_motion"], r
    for name in "AB":
        _play(rig, name, 5)
        assert abs(rig.pose.bones["b"].matrix.translation.x - 3) < 1e-4, name


def test_baked_clip_does_not_inherit_the_previous_pose():
    bones = [ROOT, ("arm", (0, 0, 1), (1, 0, 1), "root")]
    src, tgt = _rig("Src", bones), _rig("Tgt", bones)
    for bone in ("root", "arm"):
        con = tgt.pose.bones[bone].constraints.new("COPY_TRANSFORMS")
        con.target, con.subtarget = src, bone
    _clip(src, "Wave", "arm", "rotation_euler", ((1, (0, 0, 0)), (10, (1.5, 0, 0))))
    _clip(src, "Walk", "root", "location", ((1, (0, 0, 0)), (10, (1, 0, 0))))
    bpy.context.scene.frame_set(10)
    _tool("animation", "bake_action").run(source="Src", target="Tgt", actions=["Wave", "Walk"])
    assert bpy.context.scene.frame_current == 10
    _play(tgt, "Tgt|Walk", 5)
    arm = tgt.pose.bones["arm"]
    assert arm.matrix.to_quaternion().rotation_difference(arm.bone.matrix_local.to_quaternion()).angle < 1e-3


def test_root_motion_keeps_hips_in_place_under_a_turning_root():
    bones = [ROOT, ("hips", (0, 0, 1), (0, 0, 1.3), "root")]
    src, tgt = _rig("Src", bones), _rig("Tgt", bones)
    for bone in ("root", "hips"):
        con = tgt.pose.bones[bone].constraints.new("COPY_TRANSFORMS")
        con.target, con.subtarget = src, bone
    act = _clip(src, "Turn", "root", "rotation_euler", ((1, (0, 0, 0)), (20, (0, 1.2, 0))))
    hips = src.pose.bones["hips"]
    for frame, x in ((1, 0), (20, 2)):
        hips.location = (x, 0, 0)
        hips.keyframe_insert("location", frame=frame)
    assert src.animation_data.action == act
    bpy.context.scene.frame_set(20)
    want = hips.matrix.translation.copy()
    _tool("animation", "bake_action").run(source="Src", target="Tgt", actions=["Turn"], root_motion="xy", hips="hips")
    _play(tgt, "Tgt|Turn", 20)
    assert (tgt.pose.bones["hips"].matrix.translation - want).length < 1e-3


def test_loop_check_measures_in_world_space():
    rig = _rig("Rig", [("root", (0, 0, 0), (0, 0, 10), None), ("hips", (0, 0, 100), (0, 0, 120), "root")])
    rig.scale = (0.01, 0.01, 0.01)
    _clip(rig, "Idle", "hips", "location", ((1, (0, 0, 0)), (10, (0.05, 0, 0))))
    loop = _tool("animation", "loop_check")
    assert loop.run(object="Rig")["loops"]  # 0.5 mm in the world
    rig.scale = (1, 1, 1)
    assert not loop.run(object="Rig")["loops"]
    # a Y-up rig stood upright by its object rotation still travels along the ground
    rig.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.view_layer.update()
    act = bpy.data.actions.new("Travel")
    rig.animation_data.action = act
    root, rest = rig.pose.bones["root"], rig.data.bones["root"].matrix_local
    for frame, distance in ((1, 0), (24, 2.4)):
        root.matrix = rig.matrix_world.inverted() @ Matrix.Translation((0, -distance, 0)) @ rig.matrix_world @ rest
        root.keyframe_insert("location", frame=frame)
    r = loop.run(object="Rig", action="Travel", root_motion="root")
    assert r["loops"], r


def test_retarget_rerun_replaces_its_clip():
    bones = [("Hips", (0, 0, 1), (0, 0, 1.2), None), ("Spine", (0, 0, 1.2), (0, 0, 1.6), "Hips")]
    src = _rig("Src", bones)
    _rig("Tgt", bones)
    _clip(src, "Mocap", "Spine", "rotation_euler", ((1, (0, 0, 0)), (10, (1, 0, 0))))
    tool = _tool("animation", "retarget")
    names = [tool.run(source="Src", target="Tgt", name="Walk")["action"] for _ in range(3)]
    assert names == ["Tgt|Walk"] * 3 and len(bpy.data.actions) == 2, list(bpy.data.actions)


def test_rig_check_quaternion_transform_and_side_names():
    names = ("upper_leg", "lower_leg")
    bones = [ROOT, ("ik_foot_root", (0, 0, 0), (0, 0.1, 0), "root")]
    for side, x in (("l", 0.1), ("r", -0.1)):
        for i, name in enumerate(names):
            bones.append((f"{name}_{side}", (x, 0, 1 - i / 2), (x, 0, 0.5 - i / 2), "root"))
    rig = _rig("Rig", bones)
    check = _tool("character-rigging", "rig_check")
    r = check.run(armature="Rig")
    assert not any("mirror" in w for w in r["warnings"]), r["warnings"]
    rig.rotation_mode, rig.rotation_quaternion = "QUATERNION", (0.7071068, 0.7071068, 0, 0)
    bpy.context.view_layer.update()
    assert any("transform not applied" in e for e in check.run(armature="Rig")["errors"])


def test_binding_a_hidden_mesh_fails_before_touching_it():
    rig, body = _rig("Rig", [ROOT]), fx.cube("Body")
    body.modifiers.new("Armature", "ARMATURE").object = rig
    body.hide_set(True)
    try:
        _tool("character-rigging", "bind_mesh").run(armature="Rig", meshes=["Body"])
    except ValueError as exc:
        assert "Body" in str(exc)
    else:
        raise AssertionError("a hidden mesh was reported as bound")
    assert [m.name for m in body.modifiers] == ["Armature"]


def test_game_skeleton_has_one_root():
    rig = _rig("Hand", [ROOT, ("hips", (0, 0, 1), (0, 0, 1.3), "root")])
    g = _tool("character-rigging", "rigify_build").run(rig="Hand", game_skel=True)["game_skeleton"]
    assert rig.data.bones["root"].use_deform
    assert [b.name for b in bpy.data.objects[g["name"]].data.bones if b.parent is None] == ["root"]


def test_kit_fix_keeps_mirrored_pieces_outward():
    ob = fx.cube("SM_Wall")
    ob.scale.x = -1
    bpy.context.view_layer.update()
    _tool("environment-kits", "kit_check").run(objects=["SM_Wall"], fix=True)
    qa = _tool("asset-qa", "qa_check").run(objects=["SM_Wall"], uv=False)
    assert qa["objects"]["SM_Wall"]["inside_out_islands"] == 0 and ob.scale.x == 1, qa


def test_requested_cameras_win_over_marker_bindings_and_alpha_is_kept():
    scene = bpy.context.scene
    lamp = fx.cube("Lamp")
    mat = bpy.data.materials.new("M_Lamp")
    lamp.data.materials.append(mat)
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 1, 1, 1)
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1
    for name, angle in (("Front", 0), ("Away", math.pi)):
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.location, cam.rotation_euler = (0, 0, 8), (angle, 0, 0)
        scene.collection.objects.link(cam)
    marker = scene.timeline_markers.new("Cut", frame=1)
    marker.camera = bpy.data.objects["Front"]
    scene.render.image_settings.color_mode = "RGB"
    r = _tool("rendering", "render_batch").run(
        engine="CYCLES", device="CPU", samples=1, res=[16, 16], percent=100, format="EXR", transparent=True,
        cameras=["Front", "Away"], frames="1", out=str(TMP / "marker_####"))
    peaks = []
    for path in r["files"]:
        img = bpy.data.images.load(path)
        px = list(img.pixels)
        peaks.append((max(px[0::4]), min(px[3::4])))
    assert peaks[0][0] > 0.5 and peaks[1][0] == 0, peaks
    assert peaks[0][1] == 0 and peaks[1][1] == 0, "alpha was lost"
    assert marker.camera.name == "Front"


def test_garment_morphs_follow_driven_body_keys():
    body, _ = fx.simple_character()
    body.shape_key_add(name="Basis")
    fat = body.shape_key_add(name="Fat")
    fat.value = 0
    for i, v in enumerate(body.data.vertices):
        fat.data[i].co = v.co * Vector((1.3, 1.3, 1))
    _tool("facial-shapekeys", "shapekeys").run(mesh="Char", drivers="Controls")
    _tool("clothing", "garment").run(body="Char", zmin=0.7, zmax=1.6, name="Shirt", morphs=True)
    keys = bpy.data.objects["Shirt"].data.shape_keys.key_blocks
    assert max((a.co - b.co).length for a, b in zip(keys["Fat"].data, keys[0].data)) > 0.02
    assert not any(fc.mute for fc in body.data.shape_keys.animation_data.drivers)


def test_outline_skips_bare_meshes_and_remove_restores_the_look():
    ob = fx.cube("Bare")
    view = bpy.context.scene.view_settings
    view.view_transform, view.look = "AgX", "AgX - Punchy"
    toon = _tool("stylized-npr", "toon_setup")
    r = toon.run(objects=["Bare"])
    assert "Bare" in r["warning"] and not ob.data.materials and not ob.modifiers, r
    toon.run(objects=["Bare"], remove=True)
    assert (view.view_transform, view.look) == ("AgX", "AgX - Punchy")


def test_lightning_rerun_replaces_the_sky_flash():
    scene = bpy.context.scene
    world = scene.world = bpy.data.worlds.new("Sky")
    strength = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Strength"]
    strength.default_value = 1.0
    tool = _tool("weather-fx", "lightning")
    tool.run(frames=[24])
    scene.frame_set(24)
    tool.run(frames=[72])
    ad = world.node_tree.animation_data
    curve = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves[0]
    frames = [k.co.x for k in curve.keyframe_points]
    assert min(frames) > 60 and abs(curve.evaluate(1) - 1) < 1e-4, frames


def test_snow_settles_along_world_up():
    def top(name):
        dg = bpy.context.evaluated_depsgraph_get()
        eo = bpy.data.objects[name].evaluated_get(dg)
        return [(eo.matrix_world @ v.co).z for v in eo.data.vertices]
    flipped, wide = fx.cube("Flipped"), fx.plane("Wide", size=2)
    flipped.rotation_euler.x = math.pi
    wide.scale = (25, 25, 25)
    bpy.context.view_layer.update()
    _tool("weather-fx", "surface_weather").run(objects=["Flipped", "Wide"], snow=1.0, snow_depth=0.06)
    bpy.context.view_layer.update()
    heights = top("Flipped")
    assert min(heights) > -1.001 and 1.02 < max(heights) < 1.12, (min(heights), max(heights))
    assert 0.02 < max(top("Wide")) < 0.12, max(top("Wide"))


def test_explicit_time_beats_the_mood():
    mood = _tool("weather-fx", "scene_mood")
    desert = mood.run(mood="desert")["key"]["elevation"]
    sunset = mood.run(mood="desert", time="sunset")["key"]["elevation"]
    assert desert > 30 and sunset < 5, (desert, sunset)


def test_mirror_reports_vertices_without_a_partner():
    ob = fx.uv_sphere("Head")
    for v in ob.data.vertices:
        v.co.x += 0.4 + (0.013 * v.index % 0.1)
    ob.shape_key_add(name="Basis")
    key = ob.shape_key_add(name="browDownLeft")
    for i in range(20):
        key.data[i].co.z += 1
    try:
        _tool("facial-shapekeys", "shapekeys").run(mesh="Head", mirror="browDownLeft")
    except ValueError as exc:
        assert "partner" in str(exc)
    else:
        raise AssertionError("an impossible mirror was reported as finished")
    assert "browDownRight" not in ob.data.shape_keys.key_blocks


def test_turntable_frames_the_children_of_an_empty():
    group, part = _object("Prop"), fx.cube("Part")
    part.parent = group
    tool = _tool("lighting-lookdev", "turntable")
    assert tool.run(objects=["Prop"])["distance"] > 3
    try:
        tool.run(objects=[_object("Nothing").name])
    except ValueError:
        pass
    else:
        raise AssertionError("an empty subject was framed")


def test_unassigned_material_is_replaced_on_rerun():
    tool = _tool("pbr-materials", "build_pbr_material")
    names = {tool.run(name="M_Gold", preset="gold")["material"] for _ in range(3)}
    assert names == {"M_Gold"} and [m.name for m in bpy.data.materials] == ["M_Gold"]


def test_orthographic_camera_gets_a_matching_rain_box():
    cam = bpy.data.objects.new("Ortho", bpy.data.cameras.new("Ortho"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", 40
    cam.location, cam.rotation_euler = (0, -10, 3), (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    bpy.context.view_layer.update()
    a, b = _tool("weather-fx", "precipitation")._camera_box(cam, 18, 0, (1, 2))
    assert abs((b - a).x - 40) < 1e-3


def test_names_and_flags_fail_with_a_readable_message():
    fx.cube("Cube")
    for skill, name, kwargs, text in (
            ("export-pipelines", "export_asset", {"collection": "Nope"}, "collection not found"),
            ("export-pipelines", "export_asset", {"objects": ["Cube"], "set": ["oops"]}, "key=value"),
            ("hardsurface-modeling", "apply_stack", {"objects": ["Cube"], "cutters": ["Nope"]}, "object not found: Nope"),
            ("environment-kits", "scatter", {"target": "Cube", "collection": "Nope"}, "collection not found")):
        try:
            _tool(skill, name).run(**kwargs)
        except (KeyError, ValueError) as exc:
            assert text in str(exc), exc
        else:
            raise AssertionError(name)
