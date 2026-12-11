import os

import bpy
import fixtures as fx
from run_all import TMP, requires_gpu, skill_module


def _camera():
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (0, -6, 1), (1.5708, 0, 0)
    bpy.context.scene.camera = cam
    return cam


def test_render_stills_cycles_eevee_workbench():
    requires_gpu()
    fx.cube("Box")
    _camera()
    rb = skill_module("blender-rendering", "render_batch")
    r = rb.run(engine="CYCLES", preset="preview", res=(64, 64), samples=4, device="CPU",
               out=str(TMP / "r" / "c_####"), frames="1,2", view="Khronos PBR Neutral")
    assert r["ok"] and len(r["files"]) == 2 and r["view"] == "Khronos PBR Neutral", r
    r = rb.run(engine="BLENDER_WORKBENCH", res=(64, 64), out=str(TMP / "r" / "w_####"), format="EXR")
    assert r["ok"] and r["files"][0].endswith(".exr")
    r = rb.run(engine="BLENDER_EEVEE", res=(64, 64), samples=1, out=str(TMP / "r" / "e_####"), transparent=True)
    assert r["ok"] and os.path.getsize(r["files"][0]) > 0


def test_lookdev_turntable_and_studio():
    requires_gpu()
    fx.uv_sphere("Hero", radius=0.5, location=(0, 0, 0.5))
    lk = skill_module("blender-lighting-lookdev", "turntable")
    r = lk.run(objects=["Hero"], rig="studio", frames=24, hdri=None)
    assert r["camera"] in bpy.data.objects and r["lights"] >= 3, r
    cam = bpy.data.objects[r["camera"]]
    assert bpy.context.scene.frame_end == 24 and cam.parent is not None
    rb = skill_module("blender-rendering", "render_batch")
    out = rb.run(engine="BLENDER_WORKBENCH", res=(48, 48), out=str(TMP / "tt" / "t_####"), frames="1,12")
    assert len(out["files"]) == 2


def test_movie_paths_duration_and_restored_render_settings():
    sc = bpy.context.scene
    cam = _camera()
    fx.cube("Block")
    rb = skill_module("blender-rendering", "render_batch")
    sc.frame_start, sc.frame_end, sc.frame_step = 4, 42, 3
    sc.frame_set(9, subframe=0.5)
    sc.render.filepath = "//original/####"
    previous = (sc.render.engine, sc.render.image_settings.file_format, sc.cycles.device)
    for name in ("action.mp4", "shot_####", "movie"):
        out = rb.run(engine="CYCLES", format="MP4", res=(64, 48), percent=100,
                     frames="1-3", device="CPU", samples=1, out=str(TMP / name))
        path, = out["files"]
        assert os.path.isfile(path) and os.path.getsize(path) > 0, out
        expected = {"action.mp4": "action.mp4", "shot_####": "shot_0001-0003.mp4", "movie": "movie.mp4"}
        assert os.path.basename(path) == expected[name], out
        clip = bpy.data.movieclips.load(path)
        assert clip.frame_duration == 3 and tuple(clip.size) == (64, 48), out
        bpy.data.movieclips.remove(clip)
        assert (sc.frame_start, sc.frame_end, sc.frame_step) == (4, 42, 3)
        assert sc.frame_current == 9 and sc.frame_subframe == 0.5 and sc.camera == cam
        assert sc.render.filepath == "//original/####"
        assert (sc.render.engine, sc.render.image_settings.file_format, sc.cycles.device) == previous


def test_invalid_ranges_and_failed_renders_are_not_successes():
    sc = bpy.context.scene
    _camera()
    rb = skill_module("blender-rendering", "render_batch")
    for frames in ("8-4", "1,4", "1-9:2", ""):
        try:
            rb.run(frames=frames, format="MP4", out=str(TMP / "bad.mp4"))
        except ValueError:
            continue
        raise AssertionError(frames)
    original = sc.render.engine, sc.render.filepath, sc.frame_current
    from unittest import mock
    for result in ({"CANCELLED"}, {"FINISHED"}):
        target = TMP / "stale.png"
        target.write_bytes(b"old")
        with mock.patch.object(rb, "bpy", wraps=bpy) as wrapped:
            wrapped.context = bpy.context
            wrapped.path = bpy.path
            wrapped.ops.render.render.return_value = result
            try:
                rb.run(engine="CYCLES", frames="2", out=str(target), device="CPU")
            except RuntimeError as err:
                assert "stale.png" in str(err)
            else:
                raise AssertionError("an old file must not count as a successful render")
        assert (sc.render.engine, sc.render.filepath, sc.frame_current) == original


def test_still_filenames_multi_camera_and_frame_stride():
    sc = bpy.context.scene
    a = _camera()
    b = _camera()
    rb = skill_module("blender-rendering", "render_batch")
    result = rb.run(engine="CYCLES", frames="0-3:2", out=str(TMP / "take_##.png"), res=(64, 48),
                    samples=1, device="CPU", cameras=[a.name, b.name])
    assert len(result["files"]) == 6 and sc.camera == b
    assert {os.path.basename(p) for p in result["files"]} == {
        f"{bpy.path.clean_name(cam.name)}_take_{f:02d}.png" for cam in (a, b) for f in (0, 2, 3)}
