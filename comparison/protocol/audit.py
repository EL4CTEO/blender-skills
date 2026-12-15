"""Independent Blender measurements. No import from the skills, no agent-generated code.
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P audit.py -- TASK RUN_DIRECTORY OUTPUT.json
The run directory holds hero.png, final.blend and, where applicable, input.blend or radio.glb.
"""

import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector

TASK, directory, output = sys.argv[sys.argv.index("--") + 1 :]
ROOT = Path(directory).resolve()
OUT = Path(output).resolve()
report = {"task": TASK, "blender": bpy.app.version_string, "checks": {}, "measures": {}}
measures = report["measures"]


def check(label, passed):
    report["checks"][label] = bool(passed)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_blend(file):
    loaded = bpy.ops.wm.open_mainfile(filepath=str(ROOT / file), load_ui=False, use_scripts=False)
    if loaded != {"FINISHED"}:
        raise ValueError(f"Unable to load {file}")
    return bpy.context.scene


def world_points(mesh, matrix):
    xyz = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    transform = np.asarray(matrix, dtype=float)
    return xyz @ transform[:3, :3].T + transform[:3, 3]


def geometry(objects):
    graph = bpy.context.evaluated_depsgraph_get()
    for ob in objects:
        if ob.type not in {"MESH", "CURVE", "FONT", "SURFACE"} or ob.hide_render:
            continue
        ev = ob.evaluated_get(graph)
        mesh = ev.to_mesh()
        try:
            if mesh is not None and mesh.polygons:
                yield ob, mesh, world_points(mesh, ev.matrix_world)
        finally:
            ev.to_mesh_clear()


def project(scene, objects):
    """Project evaluated vertices with Blender's camera matrix, including lens shift."""
    graph = bpy.context.evaluated_depsgraph_get()
    cam = scene.camera.evaluated_get(graph)
    r = scene.render
    p = cam.calc_matrix_camera(
        graph,
        x=r.resolution_x,
        y=r.resolution_y,
        scale_x=r.pixel_aspect_x,
        scale_y=r.pixel_aspect_y,
    )
    vp = np.asarray(p @ cam.matrix_world.normalized().inverted(), dtype=float)
    coords = np.concatenate([xyz for _, _, xyz in geometry(objects)])
    clip = coords @ vp[:, :3].T + vp[:, 3]
    if np.min(clip[:, 3]) <= 0:
        return None
    ndc = clip[:, :3] / clip[:, 3:4]
    if np.abs(ndc[:, 2]).max() > 1 + 1e-6:
        return None
    uv = (ndc[:, :2] + 1) / 2
    return np.concatenate([uv.min(axis=0), uv.max(axis=0)])


def contains(box, safe):
    return box is not None and np.min((box - safe) * [1, 1, -1, -1]) >= -1e-5


def camera():
    sc = bpy.context.scene
    sc.frame_set(1)
    group = bpy.data.collections.get("Product")
    body = sc.objects.get("Body")
    check("Product collection", group and body and body.name in group.all_objects)
    error = float("inf")
    if body and body.type == "MESH":
        for _, _, xyz in geometry([body]):
            dims = np.ptp(xyz, axis=0) * (1000 * sc.unit_settings.scale_length)
            measures["chassis_mm"] = dims.tolist()
            error = float(np.max(np.abs(dims / [138, 38, 80] - 1)))
            measures["size_error_pct"] = error * 100
    check("Body within 2% on all axes", error <= 0.02)
    box = project(sc, group.all_objects) if group else None
    if box is not None:
        measures["framing"] = box.tolist()
        measures["width_pct"] = 100 * (box[2] - box[0])
        measures["margin_pct"] = 100 * min(*box[:2], *(1 - box[2:]))
    check("At least 5% clear at every edge", contains(box, [0.05, 0.05, 0.95, 0.95]))
    check(
        "Product fills 72–90% of width",
        box is not None and 0.72 - 1e-5 <= box[2] - box[0] <= 0.9 + 1e-5,
    )


def headphones():
    sc = bpy.context.scene
    group = bpy.data.collections["Product"]
    rows = []
    safe = [0.055, 0.085, 0.625, 0.915]
    bad, matrices, lenses, angles = [], [], [], []
    turns = []
    az, el = map(math.radians, [24, 12])
    direction = Vector((-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el)))
    for f in range(1, 49):
        sc.frame_set(f)
        cam = sc.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        matrices.append(np.array(cam.matrix_world))
        lenses.append([cam.data.lens, cam.data.shift_x, cam.data.shift_y])
        angles.append(
            math.degrees((cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))).angle(direction))
        )
        box = project(sc, group.all_objects)
        if not contains(box, safe):
            bad.append(f)
        if box is not None:
            rows.append(box)
        turns.append({ob.name: np.array(ob.matrix_world) for ob in group.all_objects})
    check(
        "Active static 65 mm Campaign camera",
        sc.camera.name == "Campaign"
        and sc.camera.data.type == "PERSP"
        and np.max(np.ptp(matrices, axis=0)) < 1e-5
        and np.max(np.ptp(lenses, axis=0)) < 1e-5
        and abs(lenses[0][0] - 65) <= 0.001,
    )
    check("View direction within 0.1°", max(angles) <= 0.1)
    measures["angle_error_deg"] = max(angles)
    measures["failed_frames"] = bad
    measures["safe_frames"] = 48 - len(bad)
    check("Inside safe area on all 48 frames", not bad)
    if rows:
        a = np.array(rows)
        union = np.r_[a.min(axis=0)[:2], a.max(axis=0)[2:]]
        measures["framing"] = union.tolist()
        measures["fill_pct"] = float(
            max((union[2] - union[0]) / 0.57, (union[3] - union[1]) / 0.83) * 100
        )
        measures["right_clear_pct"] = 100 * (1 - union[2])
    check("At least 90% of safe width or height", measures.get("fill_pct", 0) >= 89.999)
    orig = sc.objects.get("Original")
    saved_camera = np.array(orig.matrix_world) if orig else None
    timing = (sc.frame_start, sc.frame_end, sc.render.fps, sc.render.fps_base)
    sc = read_blend("input.blend")
    check(
        "Original camera transform retained",
        saved_camera is not None and np.allclose(sc.camera.matrix_world, saved_camera, atol=1e-6),
    )
    same = timing == (sc.frame_start, sc.frame_end, sc.render.fps, sc.render.fps_base)
    product = bpy.data.collections["Product"]
    for f, turn in enumerate(turns, 1):
        sc.frame_set(f)
        same &= set(turn) == set(product.all_objects.keys()) and all(
            np.allclose(turn[ob.name], ob.matrix_world, atol=1e-6) for ob in product.all_objects
        )
    check("Product motion and timing preserved", same)


def lamp():
    sc = bpy.context.scene
    check(
        "24 fps, playback frames 1–48",
        sc.frame_start == 1
        and sc.frame_end == 48
        and abs(sc.render.fps / sc.render.fps_base - 24) < 0.001,
    )
    names = ("BasePin", "ElbowA", "ElbowB", "WristA", "WristB")
    pins = [sc.objects.get(k) for k in names]
    check("Five parented joint markers", all(p and p.type == "EMPTY" and p.parent for p in pins))
    if not all(pins):
        measures["missing_markers"] = [s for s, p in zip(names, pins) if not p]
        return
    xyz, ends = [], []
    for frame in range(1, 50):
        sc.frame_set(frame)
        xyz.append([p.matrix_world.translation[:] for p in pins])
        if frame in (1, 49):
            ends.append({ob.name: pts for ob, mesh, pts in geometry(sc.objects)})
    coords = np.asarray(xyz) * (1000 * sc.unit_settings.scale_length)
    dist = lambda x: np.linalg.norm(x, axis=-1)
    base, ea, eb, wa, wb = np.moveaxis(coords, 1, 0)
    lengths = [np.ptp(dist(base - ea)), np.ptp(dist(eb - wa))]
    measures.update(
        elbow_gap_mm=float(max(dist(ea - eb))),
        wrist_gap_mm=float(max(dist(wa - wb))),
        base_drift_mm=float(max(dist(base - base[0]))),
        arm_drift_mm=float(max(lengths)),
        wrist_travel_mm=float(np.max(dist(wa[:, None] - wa[None, :]))),
        seam_delta_mm=float(dist((wa[1] - wa[0]) - (wa[-1] - wa[-2]))),
    )
    check(
        "Elbow and wrist gaps ≤ 0.5 mm",
        max(measures["elbow_gap_mm"], measures["wrist_gap_mm"]) <= 0.5,
    )
    check(
        "Base and arm lengths stable to 0.5 mm",
        max(measures["base_drift_mm"], measures["arm_drift_mm"]) <= 0.5,
    )
    check("Wrist travels at least 120 mm", measures["wrist_travel_mm"] >= 119.999)
    a, b = ends
    if a and a.keys() == b.keys() and all(a[k].shape == b[k].shape for k in a):
        measures["closure_mm"] = float(
            max(dist(a[k] - b[k]).max() for k in a) * 1000 * sc.unit_settings.scale_length
        )
    check("Frames 1 and 49 agree within 0.5 mm", measures.get("closure_mm", 1) <= 0.5)


def radio_meshes(objects):
    parts, used, uv_valid = [], set(), True
    for ob, mesh, xyz in geometry(objects):
        mesh.calc_loop_triangles()
        idx = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", idx.ravel())
        parts.append(xyz[idx] * bpy.context.scene.unit_settings.scale_length)
        for i in {face.material_index for face in mesh.polygons}:
            used.add(
                ob.material_slots[i].material.name
                if i < len(ob.material_slots) and ob.material_slots[i].material
                else None
            )
        if mesh.uv_layers.active:
            uv = np.empty((len(mesh.loops), 2), dtype=np.float32)
            mesh.uv_layers.active.uv.foreach_get("vector", uv.ravel())
            mesh.loop_triangles.foreach_get("loops", idx.ravel())
            a, b, c = uv[idx].astype(float).transpose(1, 0, 2)
            v, w = b - a, c - a
            area = v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0]
            uv_valid &= bool(
                np.isfinite(uv).all()
                and uv.min() >= -1e-6
                and uv.max() <= 1.000001
                and np.abs(area).min() > 1e-12
            )
        else:
            uv_valid = False
    return np.concatenate(parts), used, uv_valid


def silhouette(triangles, axes, offset, scale):
    """Orthographic occupancy at pixel centers, with shared origin and scale."""
    size = 1024
    xy = (triangles[:, :, axes] - offset[list(axes)]) * scale + size / 2
    mask = np.zeros((size, size), dtype=bool)
    # Paint scanline intervals of each projected triangle.
    for tri in xy:
        (x0, y0), (x1, y1), (x2, y2) = tri[tri[:, 1].argsort()]
        if y2 - y0 < 1e-9:
            continue
        for xa, ya, xb, yb in ((x0, y0, x1, y1), (x1, y1, x2, y2)):
            start = max(0, math.ceil(ya - 0.5))
            stop = min(size, math.ceil(yb - 0.5))
            if stop <= start:
                continue
            ys = np.arange(start, stop) + 0.5
            l = x0 + (x2 - x0) * (ys - y0) / (y2 - y0)
            r = xa + (xb - xa) * (ys - ya) / (yb - ya)
            lo = np.maximum(0, np.ceil(np.minimum(l, r) - 0.5).astype(int))
            hi = np.minimum(size, np.ceil(np.maximum(l, r) - 0.5).astype(int))
            for y, i, j in zip(range(start, stop), lo, hi):
                if j > i:
                    mask[y, i:j] = True
    return mask


def game():
    sc = bpy.context.scene
    group = bpy.data.collections.get("Delivery")
    check(
        "Delivery collection with meshes",
        group and any(o.type == "MESH" for o in group.all_objects),
    )
    read_blend("input.blend")
    source, _, _ = radio_meshes(bpy.data.collections["Product"].all_objects)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    glb = ROOT / "radio.glb"
    check("Binary radio.glb delivered", glb.is_file() and glb.read_bytes()[:4] == b"glTF")
    if not glb.is_file():
        return
    data = glb.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    external = any(
        x.get("uri", "").strip() and not x["uri"].startswith("data:")
        for key in ["images", "buffers"]
        for x in doc.get(key, [])
    )
    check(
        "Self-contained, no cameras or lights",
        not external
        and not doc.get("cameras")
        and not doc.get("extensions", {}).get("KHR_lights_punctual"),
    )
    if bpy.ops.import_scene.gltf(filepath=str(glb)) != {"FINISHED"}:
        raise ValueError("GLB import failed")
    actual, used, uv = radio_meshes(bpy.context.scene.objects)
    measures.update(
        source_tris=len(source), triangles=len(actual), materials=len(used - {None}), uv_valid=uv
    )
    check("At most 5,000 imported triangles", 0 < len(actual) <= 5000)
    check("One to four assigned materials", None not in used and 0 < len(used) <= 4)
    check("Active UVs in range, no collapsed triangles", uv)
    dims = np.ptp(source, axis=(0, 1))
    center = source.min(axis=(0, 1)) + dims / 2
    dims2 = np.ptp(actual, axis=(0, 1))
    center2 = actual.min(axis=(0, 1)) + dims2 / 2
    measures["size_error_pct"] = float(100 * np.max(np.abs(dims2 / dims - 1)))
    measures["offset_mm"] = float(1000 * np.linalg.norm(center - center2))
    check("Dimensions within 1% on all axes", measures["size_error_pct"] <= 1)
    check("Center within 2 mm", measures["offset_mm"] <= 2)
    for axis, view in [((0, 2), "front"), ((1, 2), "right"), ((0, 1), "top")]:
        factor = 960 / max(dims[list(axis)])
        a, b = (silhouette(tris, axis, center, factor) for tris in (source, actual))
        measures[view + "_iou_pct"] = 100 * int((a & b).sum()) / int((a | b).sum())
    check(
        "At least 97% silhouette IoU in each view",
        min(measures[v + "_iou_pct"] for v in ("front", "right", "top")) >= 97,
    )


def bed():
    sc = bpy.context.scene
    blanket = sc.objects.get("Blanket")
    mattress = sc.objects.get("Mattress")
    check(
        "24 fps, frames 1–96",
        sc.frame_start == 1
        and sc.frame_end == 96
        and abs(sc.render.fps / sc.render.fps_base - 24) < 0.001,
    )
    check(
        "Named blanket and mattress meshes",
        blanket and blanket.type == "MESH" and mattress and mattress.type == "MESH",
    )
    cloth = [m for ob in sc.objects for m in ob.modifiers if m.type == "CLOTH"]
    measures["cloth_modifiers"] = len(cloth)
    measures["collision_surfaces"] = sum(
        m.type == "COLLISION" for ob in sc.objects for m in ob.modifiers
    )
    check("Editable cloth setup and collision surfaces", cloth and measures["collision_surfaces"])
    if not blanket or not mattress:
        return
    internal = any(m.point_cache.is_baked and not m.point_cache.use_disk_cache for m in cloth)
    shapes = getattr(blanket.data, "shape_keys", None)
    measures["internal_bake"] = internal
    measures["shape_keys"] = len(shapes.key_blocks) if shapes else 0
    check("Internal bake or mesh pose sequence", internal or measures["shape_keys"] >= 2)
    sc.frame_set(1)
    scale = sc.unit_settings.scale_length
    mattress_points = next(geometry([mattress]))[2] * scale
    low, high = mattress_points.min(axis=0), mattress_points.max(axis=0)
    top = high[2]
    samples = []
    for frame in range(1, 97):
        sc.frame_set(frame)
        if frame not in {1, 12, 24, 48, 72, 95, 96}:
            continue
        xyz = next(geometry([blanket]))[2] * scale
        samples.append(xyz)
    start, prev, end = samples[0], samples[-2], samples[-1]
    clearance = start[:, 2].min() - top
    descent = start[:, 2].mean() - end[:, 2].mean()
    outside = np.any((end[:, :2] < low[:2]) | (end[:, :2] > high[:2]), axis=1)
    overhang = float(max(0, top - end[outside, 2].min())) if outside.any() else 0
    measures.update(
        clearance_cm=100 * float(clearance),
        descent_cm=100 * float(descent),
        edge_drop_cm=100 * overhang,
        final_vertices=len(end),
        sample_height_cm=[100 * float(x[:, 2].mean() - top) for x in samples],
    )
    if prev.shape == end.shape:
        measures["last_step_mm"] = float(np.linalg.norm(end - prev, axis=1).mean() * 1000)
    check("Starts at least 35 cm above mattress", clearance >= 0.35 - 1e-5)
    check("Mean blanket height decreases", descent > 0)
    check("Hangs below the mattress top outside its footprint", overhang > 0)
    check("Final surface has vertical folds", np.ptp(end[:, 2]) > np.ptp(start[:, 2]) + 1e-4)


def rts():
    sc = bpy.context.scene
    measures["playback_end"] = sc.frame_end
    rig = sc.objects.get("MedicRig")
    feet = [sc.objects.get(k) for k in ("FootL", "FootR")]
    check(
        "24 fps, frames 1–48",
        sc.frame_start == 1
        and sc.frame_end == 48
        and abs(sc.render.fps / sc.render.fps_base - 24) < 0.001,
    )
    check("MedicRig armature", rig and rig.type == "ARMATURE")
    if not rig or rig.type != "ARMATURE":
        return
    deform = {b.name for b in rig.data.bones if b.use_deform}
    meshes = [ob for ob in sc.objects if ob.type == "MESH" and not ob.hide_render]
    skinned = []
    for ob in meshes:
        if not any(
            m.type == "ARMATURE" and m.object == rig and m.show_render for m in ob.modifiers
        ):
            continue
        groups = {g.index for g in ob.vertex_groups if g.name in deform}
        if any(g.group in groups and g.weight > 0 for v in ob.data.vertices for g in v.groups):
            skinned.append(ob)
    measures["bones"] = len(rig.data.bones)
    measures["weighted_meshes"] = len(skinned)
    check("Weighted mesh using the rig", skinned)
    check(
        "Active action or NLA track",
        rig.animation_data and (rig.animation_data.action or rig.animation_data.nla_tracks),
    )
    sc.frame_set(1)
    attached = set(rig.children_recursive)
    parts = [o for o in meshes if o in skinned or o in attached]
    scale = sc.unit_settings.scale_length
    pieces = [v for _, _, v in geometry(parts)]
    if pieces:
        measures["height_m"] = float(np.ptp(np.concatenate(pieces)[:, 2]) * scale)
    check(
        "Rigged geometry is 1.65–2 m tall at frame 1",
        1.65 - 1e-5 <= measures.get("height_m", 0) <= 2.00001,
    )
    check("Both sole markers exist", all(ob and ob.type == "EMPTY" for ob in feet))
    poses, heights = [], []
    for frame in range(1, 50):
        sc.frame_set(frame)
        poses.append(
            np.array(
                [tuple(rig.matrix_world @ p.head) for p in rig.pose.bones]
                + [tuple(rig.matrix_world @ p.tail) for p in rig.pose.bones]
            )
            * scale
        )
        if all(feet):
            heights.append([ob.matrix_world.translation.z * scale for ob in feet])
    poses = np.array(poses)
    measures["seam_mm"] = float(np.linalg.norm(poses[0] - poses[-1], axis=1).max() * 1000)
    measures["midpoint_mm"] = float(np.linalg.norm(poses[0] - poses[24], axis=1).max() * 1000)
    check("First and closing joint positions within 1 mm", measures["seam_mm"] <= 1)
    if not heights:
        return
    z = np.array(heights)[:-1]
    for i, side in enumerate(("left", "right")):
        curve = z[:, i]
        measures[side + "_lift_cm"] = float(curve.max() * 100)
        measures[side + "_low_cm"] = float(curve.min() * 100)
        measures[side + "_contact_frames"] = int((np.abs(curve) <= 0.01).sum())
        check(
            side.capitalize() + " sole reaches 5 cm and plants within 1 cm of ground",
            curve.max() >= 0.05 - 1e-5 and (np.abs(curve) <= 0.01).any(),
        )
    check(
        "Both feet lift in each 24-frame cycle",
        np.all(z.reshape(2, 24, 2).max(axis=1) >= 0.05 - 1e-5),
    )


def main():
    report["sha256"] = {
        name: digest(ROOT / name)
        for name in ("input.blend", "final.blend", "hero.png", "radio.glb")
        if (ROOT / name).is_file()
    }
    png = ROOT / "hero.png"
    check(
        "1440 × 960 PNG",
        png.is_file()
        and png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        and struct.unpack(">II", png.read_bytes()[16:24]) == (1440, 960),
    )
    if not (ROOT / "final.blend").exists():
        check("Scene reopens with a camera", False)
        return
    scene = read_blend("final.blend")
    check("Scene reopens with a camera", scene.camera is not None)
    if scene.camera:
        measures["engine"] = scene.render.engine
        {
            "camera": camera,
            "headphones": headphones,
            "lamp": lamp,
            "game": game,
            "bed": bed,
            "rts": rts,
        }[TASK]()


if __name__ == "__main__":
    main()
    OUT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", "utf8")
