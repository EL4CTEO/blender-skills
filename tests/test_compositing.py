import bpy
import numpy as np
from run_all import TMP, skill_module


def _setup():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.cycles.use_denoising = False
    sc.render.resolution_percentage = 100
    sc.render.resolution_x, sc.render.resolution_y = 32, 24
    sc.render.image_settings.media_type = "IMAGE"
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.render.filepath = str(TMP / "grade.exr")
    sc.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(sc.camera)
    sc.world = bpy.data.worlds.new("Sky")
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.25, 0.125, 0.0625, 1)
    return sc, skill_module("blender-compositing", "composite")


def _pixels(sc):
    assert bpy.ops.render.render(write_still=True) == {"FINISHED"}
    im = bpy.data.images.load(sc.render.filepath)
    try:
        assert tuple(im.size) == (32, 24)
        return np.array(im.pixels[:]).reshape((-1, 4))
    finally:
        bpy.data.images.remove(im)


def test_composite_linear_pixels_order_and_removal():
    scene, tool = _setup()
    original = _pixels(scene)
    assert original[:, 0].mean() > 0.2
    assert not tool.run()["effects"]
    result = tool.run(apply=True, name="Base", exposure=1)
    assert result["effects"][0]["output_linked"], result
    assert np.allclose(_pixels(scene)[:, :3], 2 * original[:, :3], atol=1e-4)
    if result["stack"]:
        active = scene.compositor_effects.active
        tool.run(apply=True, name="Extra", exposure=1)
        assert scene.compositor_effects.active == active
        assert np.allclose(_pixels(scene)[:, :3], 4 * original[:, :3], atol=1e-4)
        tool.run(remove=True, name="Extra")
    tool.run(apply=True, name="Base", saturation=0.0, bloom=0.03, threshold=2)
    assert len(tool.run()["effects"]) == 1
    pixels = _pixels(scene)
    assert np.allclose(pixels[:, 0], pixels[:, 1], atol=1e-4)
    assert tool.run(remove=True, name="Base")["effects"] == []
    assert not tool.run(remove=True, name="Base")["changed"]
    assert np.allclose(_pixels(scene), original, atol=1e-4)


def test_composite_preserves_unmanaged_graph_and_active_effect():
    sc, tool = _setup()
    tree = bpy.data.node_groups.new("Artist graph", "CompositorNodeTree")
    out = tree.nodes.new("CompositorNodeOutputFile")
    out.directory, out.file_name = "//plates/", "take"
    if hasattr(sc, "compositor_effects"):
        slot = sc.compositor_effects.new("Finish")
        slot.node_group = tree
    else:
        sc.compositing_node_group = tree
    out = tool.run()
    assert out["effects"][0]["file_outputs"] and not out["effects"][0]["output_linked"], out
    for kwargs in ({"apply": True}, {"remove": True}, {"apply": True, "plate": "//no-image-here.png"}):
        try:
            tool.run(**kwargs)
        except (ValueError, FileNotFoundError):
            continue
        raise AssertionError(kwargs)
    assert tool.run() == out
    if hasattr(sc, "compositor_effects"):
        tool.run(apply=True, name="Added", exposure=-0.75)
        assert sc.compositor_effects[0] == slot and slot.node_group == tree
        assert sc.compositor_effects.active == slot
        assert tool.run(remove=True, name="Added") == {**out, "changed": "Added"}


def test_plate_reaches_transparent_pixels_at_render_size():
    sc, tool = _setup()
    plate = bpy.data.images.new("Plate", width=16, height=16, float_buffer=True, alpha=True)
    plate.pixels[:] = [0.125, 0.5, 0.25, 1.0] * 256
    path = str(TMP / "plate.exr")
    plate.file_format, plate.filepath_raw = "OPEN_EXR", path
    plate.save()
    bpy.data.images.remove(plate)
    sc.render.film_transparent = True
    result = tool.run(apply=True, plate=path)
    assert not result["warnings"], result
    pixels = _pixels(sc)
    assert np.allclose(pixels[len(pixels) // 2 + 16], [0.125, 0.5, 0.25, 1.0], atol=1e-3), pixels
