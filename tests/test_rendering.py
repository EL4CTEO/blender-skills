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


def test_detail_region_preserves_full_frame_scale_and_existing_border():
    import struct

    fx.cube("Block")
    cam = _camera()
    rb = skill_module("blender-rendering", "render_batch")
    r = bpy.context.scene.render
    r.use_border, r.use_crop_to_border = True, False
    r.border_min_x, r.border_max_x = .75, .875
    r.border_min_y, r.border_max_y = .25, .75

    def settings():
        return (r.use_border, r.use_crop_to_border, r.border_min_x, r.border_max_x,
                r.border_min_y, r.border_max_y, r.resolution_percentage, r.resolution_x,
                r.resolution_y, bpy.context.scene.camera, cam.data.lens, cam.matrix_world.copy())

    bpy.context.view_layer.update()
    initial = settings()
    path = TMP / "detail.png"
    original_images = set(bpy.data.images)
    result = rb.run(engine="CYCLES", res=(128, 96), percent=50, device="CPU", samples=2,
                    region=(0, .25, .5, 1), frames="3", out=str(path))
    assert result["full_res"] == [64, 48] and result["res"] == [32, 36], result
    assert struct.unpack(">II", path.read_bytes()[16:24]) == (32, 36)
    assert result["region"] == [0, .25, .5, 1], result
    assert settings() == initial, (settings(), initial)
    assert not [img for img in bpy.data.images if img not in original_images and img.source == "FILE"]


def test_invalid_or_failed_region_restores_settings():
    from unittest import mock

    _camera()
    rb = skill_module("blender-rendering", "render_batch")
    r = bpy.context.scene.render
    before = (r.use_border, r.use_crop_to_border, r.border_max_x, r.border_min_y, r.engine)
    for region, fmt in [((0, 0, 0, 1), "PNG"), ((0, 1, 1, 0), "PNG"), ((0, 0, .001, 1), "PNG"),
                        ((0, 0, 1.1, 1), "PNG"), ((0, 0, 1, 1), "MP4"), ((0, 0, 1, 1), "EXR_MULTI"),
                        ((0, 0, float("nan"), 1), "JPEG")]:
        try:
            rb.run(res=(64, 48), region=region, format=fmt, out=str(TMP / "bad_region"))
        except ValueError as exc:
            assert "region" in str(exc), exc
        else:
            raise AssertionError((region, fmt))
    with mock.patch.object(rb, "_render", side_effect=RuntimeError("cancelled")):
        try:
            rb.run(res=(64, 48), region=(0, .25, .5, 1), out=str(TMP / "cancelled.png"))
        except RuntimeError as exc:
            assert "cancelled" in str(exc)
        else:
            raise AssertionError("a cancelled crop should fail")
    assert before == (r.use_border, r.use_crop_to_border, r.border_max_x, r.border_min_y, r.engine)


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
