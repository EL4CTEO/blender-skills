"""Inspect scene compositing or add a reversible grade, background plate and highlight bloom.

Usage:
  blender -b shot.blend -P composite.py -- [--apply | --remove] [--name Finish]
      [--plate //plate.png] [--fit Crop|Fit] [--exposure 0.3] [--saturation 0.9]
      [--bloom 0.08] [--threshold 2] [--save graded.blend]
  MCP: composite.run(apply=True, name="Finish", exposure=0.25, saturation=0.95)
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

OWNER = "bas_composite_name"


def _effects(scene):
    if hasattr(scene, "compositor_effects"):
        return [(fx.name, fx.node_group, fx.enable_for_render, fx.enable_for_preview)
                for fx in scene.compositor_effects]
    group = scene.compositing_node_group
    return [(group.get(OWNER, group.name), group, True, True)] if group else []


def _report(scene):
    entries, warnings = [], []
    for name, group, render, preview in _effects(scene):
        nodes = list(group.nodes) if group else []
        output = next((n for n in nodes if n.type == "GROUP_OUTPUT" and n.is_active_output), None)
        connected = bool(output and output.inputs and output.inputs[0].is_linked)
        files = [os.path.join(n.directory, n.file_name) for n in nodes if n.type == "OUTPUT_FILE" and not n.mute]
        entries.append({"name": name, "group": group.name if group else None,
                        "managed": bool(group and group.get(OWNER) == name),
                        "render": render, "preview": preview, "output_linked": connected,
                        "nodes": len(nodes), "file_outputs": files})
        if render and not connected:
            warnings.append(f"{name}: no linked primary Group Output")
        if render and files:
            warnings.append(f"{name}: check File Output paths before rendering")
    if not scene.render.use_compositing:
        warnings.append("Render compositing is disabled")
    return {"ok": True, "stack": hasattr(scene, "compositor_effects"), "effects": entries,
            "enabled": scene.render.use_compositing, "warnings": warnings}


def _build(group, scene, plate, fit, exposure, saturation, bloom, threshold):
    """Build off-scene first so a bad image or socket never breaks the previous graph."""
    def node(kind, x, y=0):
        n = group.nodes.new(kind)
        n.location = (x, y)
        n.width = 190
        return n

    link = group.links.new
    group.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    if hasattr(scene, "compositor_effects"):
        group.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
        image = node("NodeGroupInput", 0).outputs["Image"]
    else:
        source = node("CompositorNodeRLayers", 0)
        source.scene = scene
        source.layer = bpy.context.view_layer.name
        image = source.outputs["Image"]
    x = 260
    if plate:
        background = node("CompositorNodeImage", 0, -360)
        background.image = bpy.data.images.load(plate, check_existing=True)
        scale = node("CompositorNodeScale", x, -360)
        scale.inputs["Type"].default_value = "Render Size"
        scale.inputs["Frame Type"].default_value = fit
        link(background.outputs["Image"], scale.inputs["Image"])
        x += 260
        over = node("CompositorNodeAlphaOver", x)
        link(scale.outputs["Image"], over.inputs["Background"])
        link(image, over.inputs["Foreground"])
        image = over.outputs["Image"]
        x += 260
    if exposure:
        ev = node("CompositorNodeExposure", x)
        ev.inputs["Exposure"].default_value = exposure
        link(image, ev.inputs["Image"])
        image = ev.outputs["Image"]
        x += 260
    if saturation != 1.0:
        sat = node("CompositorNodeHueSat", x)
        sat.inputs["Saturation"].default_value = saturation
        link(image, sat.inputs["Image"])
        image = sat.outputs["Image"]
        x += 260
    if bloom:
        glare = node("CompositorNodeGlare", x)
        for key, value in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", threshold),
                           ("Strength", bloom)):
            glare.inputs[key].default_value = value
        link(image, glare.inputs["Image"])
        image = glare.outputs["Image"]
        x += 260
    link(image, node("NodeGroupOutput", x).inputs["Image"])


def run(apply=False, remove=False, name="Finish", plate=None, fit="Crop", exposure=0.0,
        saturation=1.0, bloom=0.0, threshold=1.0):
    scene = bpy.context.scene
    if apply and remove:
        raise ValueError("choose either --apply or --remove")
    if not apply and (plate or exposure or saturation != 1 or bloom or threshold != 1 or fit != "Crop"):
        raise ValueError("use --apply to change the composite")
    if not apply and not remove:
        return _report(scene)
    if not name.strip() or len(name.encode("utf-8")) > 63:
        raise ValueError("use a non-empty effect name up to 63 UTF-8 bytes")
    if not all(math.isfinite(x) for x in (exposure, saturation, bloom, threshold)):
        raise ValueError("all grade controls must be finite")
    if not 0 <= saturation <= 2 or bloom < 0 or threshold < 0:
        raise ValueError("saturation must be in [0,2], bloom and threshold must be non-negative")
    if plate:
        plate = os.path.abspath(bpy.path.abspath(plate))
        if not os.path.isfile(plate):
            raise FileNotFoundError(plate)
    stack = getattr(scene, "compositor_effects", None)
    if stack is not None:
        effect = stack.get(name)
        previous = effect.node_group if effect else None
        if effect and (not previous or previous.get(OWNER) != name):
            raise ValueError(f"{name!r} belongs to another effect. Choose a different --name")
    else:
        previous = scene.compositing_node_group
        if previous and previous.get(OWNER) != name:
            raise ValueError("5.2 has a single compositor tree. Preserve the existing graph and edit it manually")
    if remove:
        if previous is not None:
            if stack is not None:
                stack.remove(effect)
            else:
                scene.compositing_node_group = None
    else:
        group = bpy.data.node_groups.new(f"BAS {name}", "CompositorNodeTree")
        group[OWNER] = name
        try:
            _build(group, scene, plate, fit, exposure, saturation, bloom, threshold)
            if stack is not None:
                active = stack.active
                slot = effect or stack.new(name)
                try:
                    slot.node_group = group
                except Exception:
                    if effect is None:
                        stack.remove(slot)
                    raise
                finally:
                    if active is not None:
                        stack.active = active
            else:
                scene.compositing_node_group = group
        except Exception:
            if group.users == 0:
                bpy.data.node_groups.remove(group)
            raise
    if previous is not None and previous.users == 0:
        bpy.data.node_groups.remove(previous)
    report = _report(scene)
    report["changed"] = name if apply or previous is not None else None
    if plate and not scene.render.film_transparent:
        report["warnings"].append("An opaque foreground hides the plate. Render a transparent film or supply alpha.")
    if apply and stack is not None and not stack[name].enable_for_render:
        report["warnings"].append(f"{name} remains disabled for final renders")
    return report


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--apply", action="store_true", help="build or update a named effect")
    p.add_argument("--remove", action="store_true", help="remove only this tool's named effect")
    p.add_argument("--name", default="Finish")
    p.add_argument("--plate", help="still image behind the incoming alpha")
    p.add_argument("--fit", default="Crop", choices=["Crop", "Fit"])
    p.add_argument("--exposure", type=float, default=0.0, help="scene-linear exposure in stops")
    p.add_argument("--saturation", type=float, default=1.0)
    p.add_argument("--bloom", type=float, default=0.0, help="glare strength, zero disables bloom")
    p.add_argument("--threshold", type=float, default=1.0, help="highlight threshold after grade")
    p.add_argument("--save", help="save the resulting .blend")
    bx.cli(run, p)
