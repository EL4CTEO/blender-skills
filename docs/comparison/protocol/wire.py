"""Inspect the actual imports and the input in a common three-quarter view.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P wire.py -- REPOSITORY INPUT OUTPUT.png
"""

from pathlib import Path
import sys
import bpy

repository, source, out = (Path(arg).resolve() for arg in sys.argv[sys.argv.index("--") + 1 :])
sys.path.insert(0, str(repository / "skills/blender-asset-qa/scripts"))
import review_shots

if source.suffix == ".glb":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    objects = list(bpy.context.scene.objects)
elif source.suffix == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    objects = list(bpy.data.collections["Product"].all_objects)
else:
    raise ValueError("Expected the input .blend or a delivered .glb")
sc = bpy.context.scene
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.view_settings.exposure = 0
sc.display.shading.background_type = "WORLD"
sc.world = bpy.data.worlds.new("Review")
sc.world.color = (0.15, 0.17, 0.20)
# Evaluate the existing modifiers, including bevels, before displaying the edges.
bpy.context.view_layer.update()
graph = bpy.context.evaluated_depsgraph_get()
meshes = []
for ob in objects:
    if ob.type != "MESH":
        continue
    ev = ob.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(ev)
    item = bpy.data.objects.new("Inspection", mesh)
    item.matrix_world = ev.matrix_world.copy()
    sc.collection.objects.link(item)
    meshes.append(item.name)
review_shots.DIRS["product"] = (0.36, -1, 0.29)
review_shots.run(objects=meshes, views=["product"], mode="wire", res=1280, out=str(out))
