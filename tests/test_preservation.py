"""Regression checks for live-style calls on a scene that already contains artist data."""
import bpy
import fixtures as fx
from run_all import TMP, requires_gpu, skill_module


def _refuses(call, **kwargs):
    try:
        call(**kwargs)
    except ValueError:
        return
    raise AssertionError(f"expected rejection of {kwargs}")


def test_shader_layers_preserve_unselected_users_artist_nodes_and_other_groups():
    from run_all import fresh
    for skill, script, prefix, group, options in (
            ("blender-weather-fx", "surface_weather", "ENV_W_", "ENV_Weather", {"wetness": 0.6}),
            ("blender-pbr-materials", "smart_material", "TX_", "TX_Layers", {"wear": 0.6}),
            ("blender-stylized-npr", "toon_setup", "NPR_", "NPR_Toon", {"bands": 3})):
        fresh()
        tool = skill_module(skill, script)
        obj = fx.cube("Selected")
        mat = bpy.data.materials.new("Enamel")
        obj.data.materials.append(mat)
        untouched = obj.copy()
        bpy.context.scene.collection.objects.link(untouched)
        marker = prefix + "Artist"
        mat.node_tree.nodes.new("ShaderNodeValue").name = marker
        original_nodes = sorted(mat.node_tree.nodes.keys())
        original_group = bpy.data.node_groups.new(group, "ShaderNodeTree")
        original_group.nodes.new("ShaderNodeValue").name = marker
        tool.run(objects=[obj.name], **options)
        assert obj.data != untouched.data and obj.active_material != mat, script
        assert untouched.active_material == mat and sorted(mat.node_tree.nodes.keys()) == original_nodes
        assert list(original_group.nodes.keys()) == [marker]
        # A second material must not lose links when another object uses this tool.
        used = obj.material_slots[0].material.node_tree
        before = sorted((link.from_node.name, link.to_node.name) for link in used.links)
        second = fx.cube("Second")
        second.data.materials.append(bpy.data.materials.new("SecondMat"))
        tool.run(objects=[second.name], **options)
        assert sorted((link.from_node.name, link.to_node.name) for link in used.links) == before, script
        tool.run(objects=[obj.name], remove=True)
        assert sorted(used.nodes.keys()) == original_nodes and marker in used.nodes, script


def test_removing_layers_in_order_preserves_mix_socket_and_existing_mask():
    obj = fx.cube("Panel")
    mat = bpy.data.materials.new("Paint")
    obj.data.materials.append(mat)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    color = next(s for s in mix.outputs if s.identifier == "Result_Color")
    nt.links.new(color, bsdf.inputs["Base Color"])
    obj.data.color_attributes.new("ENV_Weather", "FLOAT_COLOR", "POINT")
    layers = skill_module("blender-pbr-materials", "smart_material")
    wet = skill_module("blender-weather-fx", "surface_weather")
    _refuses(wet.run, objects=[obj.name], vertex_mask=True)
    layers.run(objects=[obj.name], wear=0.5)
    wet.run(objects=[obj.name], wetness=0.5)
    _refuses(layers.run, objects=[obj.name], remove=True)
    wet.run(objects=[obj.name], remove=True)
    layers.run(objects=[obj.name], remove=True)
    assert bsdf.inputs["Base Color"].links[0].from_socket == color
    wet.run(objects=[obj.name], wetness=1)
    wet.run(objects=[obj.name], remove=True)
    assert bsdf.inputs["Base Color"].links[0].from_socket == color
    assert "ENV_Weather" in obj.data.color_attributes


def test_lod_name_collision_is_checked_before_any_cleanup_or_rename():
    source = fx.cube("Desk")
    other = fx.cube("Desk_LOD2")
    lods = skill_module("blender-game-optimization", "make_lods")
    _refuses(lods.run, objects=["Desk"], rename=True, do_cleanup=True)
    assert source.name == "Desk" and bpy.data.objects["Desk_LOD2"] == other
    assert "Desk_LOD1" not in bpy.data.objects
    _refuses(lods.run, objects=[other.name])
    assert len(bpy.data.objects) == 2


def test_generators_only_replace_their_own_objects():
    names = ("LD_Pivot", "ENV_Mood_Sun", "ENV_Storm_Bolt", "ENV_Weather_Rain")
    keep = [fx.cube(name) for name in names]
    product = fx.cube("Chair")
    world = bpy.data.worlds.new("ENV_World")
    bpy.context.scene.world = world
    material = bpy.data.materials.new("ENV_Storm_Bolt")
    product.data.materials.append(material)
    lights = skill_module("blender-lighting-lookdev", "turntable")
    for _ in range(2):
        report = lights.run(objects=[product.name], frames=12, backdrop=True)
        assert report["pivot"] != "LD_Pivot"
        assert len([ob for ob in bpy.data.objects if ob.type == "CAMERA"]) == 1
        assert bpy.context.scene.world != world
    mood = skill_module("blender-weather-fx", "scene_mood")
    for _ in range(2):
        r = mood.run(time="noon", fog_visibility=50)
        assert bpy.data.objects[r["key"]["light"]].type == "LIGHT"
        assert bpy.context.scene.world != world
    storm = skill_module("blender-weather-fx", "lightning")
    for _ in range(2):
        r = storm.run(sky=False)
        assert r["bolt"] != "ENV_Storm_Bolt"
    rain = skill_module("blender-weather-fx", "precipitation")
    _refuses(rain.run, type="rain")
    assert product.data.materials[0] == material and bpy.data.worlds["ENV_World"] == world
    assert all(bpy.data.objects[name] == ob for name, ob in zip(names, keep))


def test_edit_scene_and_previous_sequence_survive_bad_inputs():
    from test_video import _png
    edit = skill_module("blender-video-editing", "vse_edit")
    path = str(TMP / "single_still.png")
    _png(path, (0.25, 0.1, 0.4))
    existing = bpy.data.scenes.new("Edit")
    _refuses(edit.run, clips=[path])
    assert existing.sequence_editor is None
    r = edit.run(clips=[path], scene="Review")
    _refuses(edit.run, clips=[path, "//missing-file.png"], scene="Review")
    assert len(bpy.data.scenes["Review"].sequence_editor.strips) == r["strips"] == 1


def test_wire_review_restores_color_and_movie_settings():
    requires_gpu()
    ob = fx.cube("Review")
    ob.color = (0.8, 0.2, 0.6, 1)
    color = tuple(ob.color)
    r = bpy.context.scene.render
    r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.use_border = r.use_compositing = r.use_sequencer = True
    r.pixel_aspect_x = 1.5
    review = skill_module("blender-asset-qa", "review_shots")
    review.run(objects=[ob.name], mode="wire", views=["right"], res=64, out=str(TMP / "wire.png"))
    assert tuple(ob.color) == color
    assert r.image_settings.media_type == "VIDEO" and r.image_settings.file_format == "FFMPEG"
    assert r.use_border and r.use_compositing and r.use_sequencer and r.pixel_aspect_x == 1.5
    assert len(bpy.context.scene.objects) == 1


def test_export_restores_selection_and_rejects_batch_path_collision():
    a, b = fx.cube("A:B"), fx.cube("A/B")
    active = fx.cube("Keep")
    bpy.context.view_layer.update()
    active.select_set(True)
    bpy.context.view_layer.objects.active = active
    export = skill_module("blender-export-pipelines", "export_asset")
    export.run(objects=[a.name], out=str(TMP / "selection.glb"))
    assert bpy.context.selected_objects == [active] and bpy.context.object == active
    _refuses(export.run, objects=[a.name, b.name], batch=True, out=str(TMP / "collision" / "asset.glb"))
    assert not (TMP / "collision").exists()


def test_scale_fix_skips_deformed_and_animated_meshes():
    a, b = fx.cube("Keyed"), fx.cube("Morph")
    a.scale = b.scale = (2, 2, 2)
    a.keyframe_insert("scale", frame=1)
    b.shape_key_add(name="Basis")
    r = skill_module("blender-scene-setup", "scene_audit").run(objects=[a.name, b.name], fix=["scale"])
    assert sorted(r["skipped_scale"]) == ["Keyed", "Morph"]
    assert a.scale.x == b.scale.x == 2
