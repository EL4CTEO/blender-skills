import bpy
import fixtures as fx
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from run_all import skill_module


def _check_fit(projection, width, height):
    tool = skill_module("blender-camera-framing", "camera_frame")
    scene = bpy.context.scene
    r = scene.render
    r.resolution_x, r.resolution_y, r.pixel_aspect_x = width, height, 1.15
    a = fx.cube("Panel", location=(-1, 0, 0.1))
    a.scale = (1.3, 0.2, 1.5)
    a.rotation_euler = (0.25, 0.1, 0.6)
    b = fx.cube("Button", size=0.8, location=(1.2, -1.5, 1))
    b.keyframe_insert("location", frame=1)
    b.location.z += 3
    b.keyframe_insert("location", frame=14)
    scene.frame_set(5, subframe=0.25)
    safe = (0.07, 0.23, 0.63, 0.96)
    out = tool.run(objects=["Panel", "Button"], create="Layout", projection=projection,
                   lens=80, safe=safe, frames="1-14:4", activate=True)
    assert out["pass"] and out["samples"] == 5 and not out["failures"], out
    assert out["tightest_frames"]["top"] == 14, out
    assert (scene.frame_current, scene.frame_subframe) == (5, 0.25)
    cam = scene.camera
    assert cam.name == "Layout" and cam.data.type == projection
    coords = []
    for frame in (1, 5, 9, 13, 14):
        scene.frame_set(frame)
        for obj in (a, b):
            for corner in obj.bound_box:
                x, y, depth = world_to_camera_view(scene, cam, obj.matrix_world @ Vector(corner))
                assert safe[0]-1e-5 <= x <= safe[2]+1e-5 and safe[1]-1e-5 <= y <= safe[3]+1e-5, (x, y)
                assert cam.data.clip_start < depth < cam.data.clip_end
                coords.append((x, y))
    xs, ys = zip(*coords)
    expected = (min(xs), min(ys), max(xs), max(ys))
    assert all(abs(a - b) < 1e-5 for a, b in zip(out["bounds"], expected)), out
    assert max(max(xs) - min(xs) - (safe[2] - safe[0]), max(ys) - min(ys) - (safe[3] - safe[1])) > -1e-5
    audit = tool.run(objects=["Panel", "Button"], camera="Layout", frames="1-14:4", safe=safe)
    assert audit["pass"] and audit["bounds"] == out["bounds"], audit
    assert audit["tightest_frames"] == out["tightest_frames"], audit
    cam.data.shift_x = 1.5
    audit = tool.run(objects=["Panel"], camera="Layout")
    assert not audit["pass"] and "left" in audit["failures"][0]["issues"], audit


def test_perspective_portrait_with_animated_subjects():
    _check_fit("PERSP", 1080, 1920)


def test_ortho_landscape_reserves_copy_space():
    _check_fit("ORTHO", 1920, 1080)


def test_clip_errors_at_endpoints_and_non_destructive_audit():
    tool = skill_module("blender-camera-framing", "camera_frame")
    scene = bpy.context.scene
    cam = bpy.data.objects.new("Main", bpy.data.cameras.new("Main"))
    scene.collection.objects.link(cam)
    cam.data.clip_end = 10
    scene.camera = cam
    a = fx.cube("Subject")
    for frame, z in ((1, -7), (12, -30), (24, 5)):
        a.location.z = z
        a.keyframe_insert("location", frame=frame)
    scene.frame_set(1)
    out = tool.run(objects=["Subject"], frames="1,12,24")
    assert out["failed_count"] == 2, out
    assert out["failures"][0]["issues"] == ["far_clip"] and out["failures"][1]["issues"] == ["behind"]
    assert out["failures"][1]["bounds"] is None
    assert set(out["tightest_frames"].values()) == {1}, out
    assert tool.run(objects=["Subject"], frames="24")["tightest_frames"] is None
    assert scene.camera == cam and scene.frame_current == 1
    tool.run(objects=["Subject"], create="Alternate")
    assert scene.camera == cam
    for kwargs in ({"create": "Main"}, {"safe": (0.4, 0.2, 0.1, 0.9)}, {"frames": "10-1"}):
        try:
            tool.run(objects=["Subject"], **kwargs)
        except ValueError:
            continue
        raise AssertionError(kwargs)
    assert len(bpy.data.cameras) == 2


def test_evaluated_modifier_increases_bounds():
    tool = skill_module("blender-camera-framing", "camera_frame")
    a = fx.cube("Subject")
    tool.run(objects=["Subject"], create="Before", activate=True, azimuth=0)
    mod = a.modifiers.new("Array", "ARRAY")
    mod.count = 8
    report = tool.run(objects=["Subject"])
    assert not report["pass"] and "right" in report["failures"][0]["issues"], report
