"""Build the two original benchmark inputs using Blender 5.3.1.
blender -b --factory-startup --python-exit-code 1 -P fixtures.py -- OUTPUT_DIRECTORY
"""

import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

if not bpy.app.background:
    raise SystemExit("Run in background mode to keep your current scene intact.")
if "--" not in sys.argv or len(sys.argv[sys.argv.index("--") + 1 :]) != 1:
    raise SystemExit("Pass -- OUTPUT_DIRECTORY to write the two example scenes.")
OUT = Path(sys.argv[-1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
if any((OUT / name).exists() for name in ("headphones.blend", "game.blend")):
    raise SystemExit("Use a fresh output directory to avoid overwriting a scene.")
TAU = 2 * pi


def start(label):
    global scene, product, set_, root
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = label
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1440, 960
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 48
    scene.unit_settings.system = "METRIC"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get("Background")
    sky.inputs[0].default_value = (0.78, 0.87, 1, 1)
    sky.inputs[1].default_value = 0.35
    product, set_ = (bpy.data.collections.new(n) for n in ("Product", "Studio"))
    for c in (product, set_):
        scene.collection.children.link(c)
    root = bpy.data.objects.new("Turn", None)
    root.empty_display_size = 0.02
    scene.collection.objects.link(root)


def mat(name, rgb, rough=0.35, metal=0, grain=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    p = n.get("Principled BSDF")
    for key, value in (("Base Color", (*rgb, 1)), ("Roughness", rough), ("Metallic", metal)):
        p.inputs[key].default_value = value
    if grain:
        texture = n.new("ShaderNodeTexNoise")
        texture.location = (-610, 30)
        texture.inputs["Scale"].default_value = grain
        texture.inputs["Detail"].default_value = 2
        bump = n.new("ShaderNodeBump")
        bump.location = (-310, -10)
        bump.inputs["Strength"].default_value = 0.42
        bump.inputs["Distance"].default_value = 0.00026
        links.new(texture.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs[0], p.inputs["Normal"])
    return m


def add(ob, name, material, width=0, segments=4, studio=False):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    (set_ if studio else product).objects.link(ob)
    ob.name = ob.data.name = name
    ob.data.materials.append(material)
    if not studio:
        ob.parent = root
    if width:
        for face in ob.data.polygons:
            face.use_smooth = True
        bevel = ob.modifiers.new("Edge radius", "BEVEL")
        bevel.width = width
        bevel.segments = segments
        bevel.harden_normals = True
        normals = ob.modifiers.new("Panel normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True
    return ob


def box(name, pos, size, material, bevel=0, **kwargs):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    ob = bpy.context.object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return add(ob, name, material, bevel, **kwargs)


def cyl(name, pos, radius, depth, material, bevel=0, axis="Y", n=96):
    rot = {"X": (0, pi / 2, 0), "Y": (pi / 2, 0, 0), "Z": (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=n, radius=radius, depth=depth, location=pos, rotation=rot
    )
    ob = bpy.context.object
    if not bevel:
        for face in ob.data.polygons:
            face.use_smooth = len(face.vertices) == 4
    return add(ob, name, material, bevel)


def surface(name, rows, material, closed=False):
    count, width = len(rows), len(rows[0])
    faces = []
    for i in range(count if closed else count - 1):
        a, b = i * width, ((i + 1) % count) * width
        for j in range(width):
            j1 = (j + 1) % width
            faces.append((a + j, a + j1, b + j1, b + j))
    if not closed:
        faces.extend([tuple(range(width)), tuple(range((count - 1) * width, count * width))])
    data = bpy.data.meshes.new(name)
    data.from_pydata([v for row in rows for v in row], [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    for f in data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return add(bpy.data.objects.new(name, data), name, material)


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio(camera, target, floor_z, color, lens=58):
    backdrop = mat("Cyclorama", color, 0.78)
    box("Seamless", (0, 0, floor_z - 0.02), (100, 100, 0.04), backdrop, studio=True)
    for name, pos, energy, w, h, rgb in [
        ("Window", (-0.36, -0.38, 0.54), 8, 0.44, 0.55, (1, 0.89, 0.76)),
        ("Silver card", (0.42, -0.22, 0.31), 4, 0.24, 0.52, (0.77, 0.86, 1)),
        ("Edge", (-0.14, 0.36, 0.48), 10, 0.43, 0.12, (1, 0.93, 0.82)),
    ]:
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.color = energy, rgb
        light.shape = "RECTANGLE"
        light.size, light.size_y = w, h
        ob = bpy.data.objects.new(name, light)
        set_.objects.link(ob)
        ob.location = pos
        aim(ob, target)
    data = bpy.data.cameras.new("Original")
    data.lens = lens
    data.clip_start = 0.005
    ob = bpy.data.objects.new("Original", data)
    set_.objects.link(ob)
    ob.location = camera
    aim(ob, target)
    scene.camera = ob


def finish(key):
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    print(
        "SOURCE",
        key,
        len(product.objects),
        sum(
            len(f.vertices) - 2
            for ob in product.objects
            for f in ob.evaluated_get(dg).data.polygons
        ),
        flush=True,
    )
    scene.render.filepath = "//preview.png"
    # Avoid embedding a local Documents path from the startup Shading workspace.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"/" * len(space.params.directory)
                    space.params.directory = b"//"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")))


def headphones():
    start("Orbit")
    ink = mat("Midnight anode", (0.022, 0.038, 0.057), 0.28, 0.6)
    copper = mat("Champagne", (0.68, 0.384, 0.156), 0.27, 0.85)
    cream = mat("Sandstone", (0.72, 0.605, 0.452), 0.37, 0.12, 180)
    pad = mat("Woven cushion", (0.41, 0.309, 0.21), 0.67, 0.02, 119)
    black = mat("Acoustic foam", (0.007, 0.009, 0.012), 0.56, 0.02, 180)

    def supercos(x, exponent=0.6):
        return (1 if x >= 0 else -1) * abs(x) ** exponent

    # Dimensional band, two edge rails and a continuous softer inner contact.
    def band(name, rx, rz, start, end, y, half_width, depth, material):
        rows = []
        for i in range(91):
            t = radians(start + (end - start) * i / 90)
            rows.append(
                [
                    (
                        (rx + depth * supercos(cos(a))) * cos(t),
                        y + half_width * supercos(sin(a)),
                        0.004 + (rz + depth * supercos(cos(a))) * sin(t),
                    )
                    for a in [TAU * j / 16 for j in range(16)]
                ]
            )
        surface(name, rows, material)

    band("Arch", 0.094, 0.109, 7, 173, 0, 0.014, 0.003, ink)
    band("Inner pad", 0.088, 0.103, 31, 149, 0, 0.0144, 0.0059, pad)
    for s in (-1, 1):
        band("Trim", 0.095, 0.110, 25, 155, s * 0.0134, 0.0008, 0.00085, copper)
        span = (-13, 15) if s == 1 else (165, 193)
        band("Slider", 0.094, 0.109, *span, 0, 0.010, 0.0019, copper)
        z = -0.043

        def shell(name, x, radius, length, m, ratio=1.18, b=0.0015, *, s=s, z=z):
            ob = cyl(name, (s * x, 0, z), radius, length, m, b, "X")
            ob.scale.x = ratio
            return ob

        def ring(name, x, r, w, h, m, ratio=1.18, exp=0.7, *, s=s, z=z):
            rows = []
            for i in range(96):
                a = TAU * i / 96
                rows.append(
                    [
                        (
                            s * (x + w * supercos(cos(t), exp)),
                            (r + h * supercos(sin(t), exp)) * cos(a),
                            z + ratio * (r + h * supercos(sin(t), exp)) * sin(a),
                        )
                        for t in (TAU * j / 20 for j in range(20))
                    ]
                )
            surface(name, rows, m, closed=True)

        ring("Cushion", 0.052, 0.036, 0.012, 0.010, pad)
        ring("Welt", 0.049, 0.0458, 0.00057, 0.00055, cream)
        shell("Screen", 0.062, 0.037, 0.005, black)
        shell("Driver", 0.068, 0.046, 0.010, ink, b=0.003)
        shell("Separator", 0.073, 0.045, 0.0024, copper, b=0.0006)
        shell("Housing", 0.080, 0.044, 0.014, cream, b=0.005)
        shell("Cap", 0.086, 0.034, 0.007, ink, b=0.003)
        ring("Lathe cut", 0.089, 0.030, 0.00055, 0.00055, copper)
        shell("Hub", 0.090, 0.010, 0.005, copper, 1, 0.001)
        box("Fork", (s * 0.093, 0, -0.021), (0.005, 0.016, 0.055), ink, 0.0024)
        box("Slide lock", (s * 0.093, 0, 0.014), (0.009, 0.030, 0.017), cream, 0.0035)
        shell("Pivot", 0.095, 0.012, 0.008, ink, 1, 0.002)
        shell("Emblem", 0.099, 0.009, 0.001, copper, 1, 0.00038)
        for ky in [-1, 0, 1]:
            ob = box(
                "Notch",
                (s * 0.0996, 0.0032 * ky, z),
                (0.0004, 0.0014, 0.006 if ky else 0.011),
                ink,
                0.00019,
            )
            ob.rotation_euler.x = -0.30
        for j in range(9):
            a = radians(12 + j * 4.8)
            vent = box(
                "Vent",
                (s * 0.085, 0.039 * cos(a), z - 0.046 * sin(a)),
                (0.005, 0.0015, 0.0029),
                ink,
                0.0005,
            )
            vent.rotation_euler.x = -a
    for frame, rot, tilt, loc in [
        (1, -46, -6, (-0.025, 0.002, 0.147)),
        (13, -6, 6, (0.008, -0.011, 0.169)),
        (24, 27, -10, (0.026, -0.019, 0.15)),
        (35, 47, 5, (0.011, 0.013, 0.141)),
        (42, 23, 11, (-0.012, 0.003, 0.164)),
        (49, -46, -6, (-0.025, 0.002, 0.147)),
    ]:
        root.rotation_euler = (radians(4), radians(tilt), radians(rot))
        root.location = loc
        for data in ("location", "rotation_euler"):
            root.keyframe_insert(data_path=data, frame=frame)
    studio((0.23, -0.695, 0.320), (0, 0, 0.159), 0, (0.34, 0.43, 0.52), 62)
    finish("headphones")


def game():
    start("Field radio")
    teal = mat("Petrol enamel", (0.018, 0.138, 0.139), 0.32, 0.19)
    metal = mat("Machined brass", (0.78, 0.45, 0.16), 0.29, 0.83)
    cream = mat("Ivory", (0.84, 0.72, 0.48), 0.36, 0.06)
    dark = mat("Graphite", (0.009, 0.014, 0.019), 0.44, 0.24)
    box("Case", (0, 0, 0.094), (0.300, 0.084, 0.173), teal, 0.016, segments=12)
    box("Lip", (0, -0.038, 0.094), (0.291, 0.016, 0.164), metal, 0.007)
    box("Baffle", (0, -0.043, 0.094), (0.286, 0.012, 0.159), cream, 0.005)
    for s in (-1, 1):
        box("Foot", (s * 0.103, 0, 0.006), (0.046, 0.060, 0.012), dark, 0.004)
        box("Mount", (s * 0.099, 0, 0.181), (0.026, 0.034, 0.011), metal, 0.004)
        box("Handle post", (s * 0.099, 0, 0.205), (0.012, 0.018, 0.047), teal, 0.004)
    box("Bail", (0, 0, 0.226), (0.210, 0.019, 0.016), teal, 0.006)
    box("Grip", (0, 0, 0.227), (0.150, 0.023, 0.019), dark, 0.007)
    x, z = -0.059, 0.094
    cyl("Rim", (x, -0.049, z), 0.072, 0.009, metal, 0.002, n=144)
    cyl("Speaker", (x, -0.054, z), 0.067, 0.006, dark, 0.0015, n=144)
    for j in range(-10, 11):
        y = j * 0.006
        w = 2 * (0.065 * 0.065 - y * y) ** 0.5
        box("Louvre", (x, -0.058, z + y), (w, 0.004, 0.0033), teal, 0.00145, segments=5)
    box("Dial surround", (0.074, -0.050, 0.130), (0.112, 0.007, 0.048), metal, 0.0032)
    box("Dial", (0.074, -0.054, 0.130), (0.106, 0.004, 0.042), dark, 0.0018)
    for j in range(33):
        h = 0.013 if j % 4 == 0 else 0.006
        box("Scale", (0.026 + 0.003 * j, -0.0561, 0.144 - h / 2), (0.0008, 0.0006, h), cream)
    box("Needle", (0.083, -0.0567, 0.128), (0.0018, 0.001, 0.031), metal)
    box("Scale base", (0.074, -0.0565, 0.119), (0.098, 0.001, 0.001), cream)
    for x in (0.046, 0.103):
        cyl("Boss", (x, -0.051, 0.065), 0.023, 0.008, teal, 0.002)
        cyl("Knob", (x, -0.061, 0.065), 0.020, 0.017, metal, 0.002)
        cyl("Knob inset", (x, -0.069, 0.065), 0.0165, 0.0024, dark, 0.001)
        ob = box("Index", (x + 0.004, -0.0705, 0.075), (0.002, 0.0008, 0.009), cream)
        ob.rotation_euler.y = 0.38
    for j in range(3):
        box(
            "Button",
            (0.032 + j * 0.018, -0.015, 0.184),
            (0.011, 0.018, 0.009),
            cream if j < 2 else metal,
            0.001,
        )
    for s in (-1, 1):
        for v in (-1, 1):
            cyl(
                "Screw", (s * 0.133, -0.049, 0.094 + v * 0.069), 0.0032, 0.0027, metal, 0.0009, n=48
            )
    studio((0.28, -0.73, 0.337), (0, -0.01, 0.108), 0, (0.42, 0.335, 0.245), 61)
    scene.frame_end = 1
    finish("game")


headphones()
game()
