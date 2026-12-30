"""Generate a 3D model with Meshy (text or image prompt) and import it clean: transforms applied,
scaled to a real height, bottom-centered on the world origin, in its own collection.

Needs MESHY_API_KEY. Model: --ai-model latest (default); texture: --texture-model meshy-7.
Usage:
  blender -b -P meshy_generate.py -- --prompt "a wooden treasure chest" --height 0.6 --name SM_Chest --save chest.blend
  blender -b -P meshy_generate.py -- --image ref.png --no-texture --height 1.8 --name Hero_src
  blender -b -P meshy_generate.py -- --model //meshy/chest.glb --height 0.6        # re-import, no API call
  MCP: import meshy_generate; meshy_generate.run(prompt="a red mailbox", height=1.2, name="SM_Mailbox")
Prints one JSON line: task id, credits, file, objects, tris, dimensions.
"""
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402
import meshy_api  # noqa: E402

IMPORTERS = {
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
    ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
    ".usdz": lambda p: bpy.ops.wm.usd_import(filepath=p),
}


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "model").lower()).strip("_")[:40] or "model"


def normalize(meshes, height=None):
    """Bake world transforms into the mesh data, scale to height, bottom-center on the origin."""
    mws = {ob: ob.matrix_world.copy() for ob in meshes}
    for ob in meshes:
        if ob.data.users > 1:  # glTF instances share data; bake each copy once
            ob.data = ob.data.copy()
        ob.parent = None
        ob.data.transform(mws[ob])
        ob.matrix_world = Matrix.Identity(4)
    pts = [v.co for ob in meshes for v in ob.data.vertices]
    if not pts:
        raise ValueError("imported model has no vertices")
    lo = Vector(min(p[i] for p in pts) for i in range(3))
    hi = Vector(max(p[i] for p in pts) for i in range(3))
    s = height / (hi.z - lo.z) if height and hi.z > lo.z else 1.0
    offset = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    m = Matrix.Scale(s, 4) @ Matrix.Translation(-offset)
    for ob in meshes:
        ob.data.transform(m)
        ob.data.update()
    return (hi - lo) * s


def run(prompt=None, image=None, model=None, out=None, name=None, height=None, ai_model="latest",
        texture=True, texture_model="meshy-7", texture_prompt=None, pbr=False, polycount=None,
        topology=None, pose=None, timeout=900, **_):
    res = {"ok": True}
    if model:
        path = bpy.path.abspath(model)
    else:
        if not (prompt or image):
            raise ValueError("give --prompt, --image or --model")
        path = bpy.path.abspath(out or f"//meshy/{_slug(prompt or os.path.basename(image))}.glb")
        if path.startswith("//"):  # unsaved file: relative to the working directory
            path = os.path.abspath(path[2:])
        res.update(meshy_api.generate(out=path, prompt=prompt, image=image, ai_model=ai_model,
                                      texture=texture, texture_model=texture_model,
                                      texture_prompt=texture_prompt, pbr=pbr, polycount=polycount,
                                      topology=topology, pose=pose, timeout=timeout))
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORTERS:
        raise ValueError(f"unsupported model file {ext}; use {', '.join(IMPORTERS)}")
    bx.object_mode()
    before = set(bpy.data.objects)
    IMPORTERS[ext](path)
    new = [ob for ob in bpy.data.objects if ob not in before]
    meshes = [ob for ob in new if ob.type == "MESH"]
    if not meshes:
        raise ValueError(f"no mesh in {path}")
    dims = normalize(meshes, height)
    name = name or "SM_" + _slug(prompt or os.path.basename(path).rsplit(".", 1)[0]).title().replace("_", "")
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    for i, ob in enumerate(meshes):
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        col.objects.link(ob)
        ob.name = name if i == 0 else f"{name}_{i:02d}"
    bx.select_only(meshes, meshes[0])
    for ob in new:
        if ob.type == "EMPTY":
            bpy.data.objects.remove(ob)
    res.update(file=path, collection=col.name, objects=[ob.name for ob in meshes],
               tris=sum(bx.mesh_tris(ob) for ob in meshes), dimensions=[bx.r(v, 3) for v in dims])
    return res


if __name__ == "__main__":
    p = bx.parser(__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt", help="text prompt (text-to-3d)")
    src.add_argument("--image", help="local image, URL or data URI (image-to-3d)")
    src.add_argument("--model", help="existing model file: import + normalize only, no API call")
    p.add_argument("--out", default=None, help="where to save the downloaded model (default //meshy/<prompt>.glb)")
    p.add_argument("--name", default=None, help="object + collection name (default SM_<Prompt>)")
    p.add_argument("--height", type=float, default=None, help="scale to this height in meters")
    p.add_argument("--ai-model", default="latest", help="latest | meshy-7.5 | meshy-6 | meshy-6-lite | meshy-t2.5 ...")
    p.add_argument("--no-texture", dest="texture", action="store_false", help="mesh only (cheaper)")
    p.add_argument("--texture-model", default="meshy-7", help="meshy-7 | meshy-n1 | meshy-6-lite")
    p.add_argument("--texture-prompt", default=None)
    p.add_argument("--pbr", action="store_true", help="metallic/roughness/normal maps (meshy-7)")
    p.add_argument("--polycount", type=int, default=None, help="target face count")
    p.add_argument("--topology", choices=("triangle", "quad"), default=None)
    p.add_argument("--pose", choices=("a-pose", "t-pose"), default=None, help="characters")
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--save", default=None, help="save .blend to this path after run")
    bx.cli(run, p)
