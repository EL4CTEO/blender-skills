#!/usr/bin/env python3
"""Optional Mesh Repair MCP handoff on a generated, textureless hollow collar.

Host Python 3.10+: install mesh-repair-mcp==0.6.0 and mcp>=1.12,<2 separately.
No user scene is opened. The output directory must not exist. A needs_review
verdict blocks writeback unless --accept-needs-review requests a review copy.

Usage:
  python mesh_repair_mcp.py --blender /path/to/blender --out /new/output
  Add --accept-needs-review only to produce a labeled review copy.
"""
import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys


COUNT = 16
SOURCE = "Collar_Source"
TARGET = "Collar_Repaired"
CONTRACT = {"require_closed": True, "expected_components": 1,
            "expected_genus": 1, "expected_euler_characteristic": 0,
            "expected_dimensions": [2, 2, 2], "dimension_tolerance": 0.00001}

# Explicit trusted fixture/readback code, run only in a fresh background process.
# Keep QA usable when this specialist is installed without blender-core.
BLENDER_JOB = r'''
import bpy, hashlib, json, math, sys
from pathlib import Path
p = json.loads(sys.argv[sys.argv.index("--") + 1])
sys.path.insert(0, p["scripts"])
import qa_check

def snapshot(ob):
    value = [[list(v.co) for v in ob.data.vertices],
             [list(f.vertices) for f in ob.data.polygons]]
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()

if p["action"] == "fixture":
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    profile = [(1,-1),(1,-.25),(1,.25),(1,1),
               (.5,1),(.5,.25),(.5,-.25),(.5,-1)]
    vertices = [(r*math.cos(2*math.pi*j/16), r*math.sin(2*math.pi*j/16), z)
                for r,z in profile for j in range(16)]
    faces = []
    for row in range(8):
        if row in (1, 5):
            continue
        for j in range(16):
            a, b = row*16+j, row*16+(j+1)%16
            c, d = ((row+1)%8)*16+(j+1)%16, ((row+1)%8)*16+j
            faces.extend([(a,b,c),(a,c,d)])
    data = bpy.data.meshes.new("Collar_Mesh")
    data.from_pydata(vertices, [], faces)
    data.update()
    source = bpy.data.objects.new("Collar_Source", data)
    bpy.context.collection.objects.link(source)
    marker = bpy.data.objects.new("Untouched_Marker", None)
    marker.location = (7,11,13)
    bpy.context.collection.objects.link(marker)
    bpy.context.scene.unit_settings.system = "NONE"
    bpy.context.scene.unit_settings.scale_length = 1
    bpy.ops.wm.save_as_mainfile(filepath=p["path"])
    result = {"blender": bpy.app.version_string, "source_snapshot": snapshot(source),
              "qa": qa_check.run(objects=[source.name], profile="print")}
else:
    bpy.ops.wm.open_mainfile(filepath=p["path"])
    source = bpy.data.objects["Collar_Source"]
    target = bpy.data.objects["Collar_Repaired"]
    old = {tuple(sorted(f.vertices)) for f in source.data.polygons}
    new = {tuple(sorted(f.vertices)) for f in target.data.polygons}
    added = new - old
    same_vertices = (len(source.data.vertices) == len(target.data.vertices) == 128
                     and all((a.co-b.co).length < 1e-6
                             for a,b in zip(source.data.vertices,target.data.vertices)))
    bands_only = len(added) == 64 and old <= new
    for triangle in added:
        points = [target.data.vertices[i].co for i in triangle]
        radii = [math.hypot(v.x,v.y) for v in points]
        sectors = sorted({i % 16 for i in triangle})
        bands_only = bands_only and (max(radii)-min(radii) < 1e-6
            and min(abs(radii[0]-.5),abs(radii[0]-1)) < 1e-6
            and len(sectors) == 2 and sectors[1]-sectors[0] in (1,15)
            and abs(min(v.z for v in points)+.25) < 1e-6
            and abs(max(v.z for v in points)-.25) < 1e-6)
    result = {"qa": qa_check.run(objects=[target.name], profile="print"),
              "source_snapshot": snapshot(source), "vertices_unchanged": same_vertices,
              "original_faces_preserved": old <= new, "added_band_triangles": len(added),
              "through_bore_preserved": bool(bands_only and same_vertices),
              "marker_unchanged": list(bpy.data.objects["Untouched_Marker"].location) == [7,11,13]}
print("@@REPAIR@@" + json.dumps(result))
'''


def blender_job(blender, output, action):
    payload = {"action": action, "path": str(output),
               "scripts": str(Path(__file__).resolve().parents[1] / "scripts")}
    command = [str(blender), "--background", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "1", "--python-expr", BLENDER_JOB,
               "--", json.dumps(payload)]
    process = subprocess.run(command, capture_output=True, text=True, timeout=120)
    records = [line[len("@@REPAIR@@"): ] for line in process.stdout.splitlines()
               if line.startswith("@@REPAIR@@")]
    if process.returncode or len(records) != 1:
        raise RuntimeError("Blender fixture/readback failed:\n" +
                           (process.stdout + process.stderr)[-4000:])
    return json.loads(records[0])


def bridge_operations(loops, vertices):
    """Select this fixture's two wall bands; never guess arbitrary asset intent."""
    if (loops.get("fingerprint") != vertices.get("fingerprint")
            or loops.get("version") != vertices.get("version")):
        raise ValueError("Element inventories describe different revisions")
    if (loops.get("total") != 4 or loops.get("next_offset") is not None
            or vertices.get("next_offset") is not None or loops.get("warnings")):
        raise ValueError("Expected exactly four complete fixture boundary loops")
    positions = {v["index"]: v["position"] for v in vertices["elements"]}
    selected = {}
    for loop in loops["elements"]:
        ids = loop["vertex_indices"]
        if not loop.get("complete") or not loop.get("closed") or len(ids) != COUNT:
            raise ValueError("Incomplete fixture boundary loop")
        points = [positions[i] for i in ids]
        radius = round(math.hypot(*points[0][:2]), 5)
        z = round(points[0][2], 5)
        if ((radius, z) not in {(1, -.25), (1, .25), (.5, -.25), (.5, .25)}
                or any(abs(math.hypot(*v[:2])-radius) > 1e-5 or abs(v[2]-z) > 1e-5
                       for v in points) or (radius, z) in selected):
            raise ValueError("Boundary does not match the declared collar band")
        selected[radius, z] = loop
    operations = []
    for radius in (1, .5):
        a, b = selected[radius, -.25], selected[radius, .25]
        if {a["incident_winding"], b["incident_winding"]} != {"same", "opposite"}:
            raise ValueError("Boundary winding needs explicit review")
        if any(math.dist(positions[i][:2], positions[j][:2]) > 1e-5
               for i, j in zip(a["vertex_indices"], b["vertex_indices"])):
            raise ValueError("Boundary angular correspondence needs explicit review")
        operations.append({"operation": "bridge_boundaries", "parameters": {
            "loop_a": a["vertex_indices"], "loop_b": b["vertex_indices"]}})
    return operations


def delivery_allowed(status, accept_needs_review):
    """An explicit opt-in cannot turn failure or an unrecognized verdict into success."""
    return status == "ready" or (status == "needs_review" and accept_needs_review)


def error_message(exc):
    children = getattr(exc, "exceptions", ())
    return "; ".join(error_message(child) for child in children) if children else str(exc)


async def repair(blender, directory, accept_needs_review, report):
    # Optional client imports stay out of --help and unit-test discovery.
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    source = directory / "source.blend"
    initial = blender_job(blender, source, "fixture")
    report.update(blender=initial["blender"], qa_before=initial["qa"],
                  source_snapshot=initial["source_snapshot"])
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    report["source_sha256"] = source_hash
    before = initial["qa"]["objects"][SOURCE]
    if initial["qa"]["pass"] or before["boundary_edges"] != 64:
        raise RuntimeError("The broken fixture did not fail native print QA as expected")
    server = StdioServerParameters(command=sys.executable,
        args=["-m", "agentic_mesh", "mcp", "--workspace", str(directory / "workspace")],
        env={**os.environ, "AGENTIC_MESH_BLENDER": str(blender)})
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        names = {tool.name for tool in (await client.list_tools()).tools}
        required_tools = {"blender_open_object", "mesh_branch", "mesh_elements", "mesh_apply_batch",
                          "mesh_finalize", "blender_apply_candidate"}
        if required_tools - names:
            raise RuntimeError("Missing MCP tools: " + ", ".join(sorted(required_tools - names)))

        async def call(tool_name, **arguments):
            response = await client.call_tool(tool_name, arguments)
            if response.isError:
                raise RuntimeError(f"{tool_name}: {response.content}")
            value = response.structuredContent
            if value is None:
                value = json.loads(next(x.text for x in response.content if x.type == "text"))
            return value

        # The intended 0.5-unit gap adds surface 0.25 / sqrt(12) = 0.0722 from the input.
        # Fix the 0.1 shape budget now; readback must still preserve every source vertex.
        opened = await call("blender_open_object", blend_path=str(source), object_name=SOURCE,
            profile="solid", evaluated=False, acceptance=CONTRACT,
            policy={"allow_topology_change": True, "allow_union": True,
                    "allow_fill_holes": False, "geometry_only": True,
                    "max_displacement_ratio": 0.1})
        branch = await call("mesh_branch", session_id=opened["session_id"], version=0,
                            label="Restore only the two missing collar wall bands")
        session, version = branch["session_id"], branch["version"]
        report["session_id"] = session
        loops = await call("mesh_elements", session_id=session, kind="boundary_loops",
                           expected_version=version)
        vertices = await call("mesh_elements", session_id=session, kind="vertices",
                              limit=1000, expected_version=version)
        operations = bridge_operations(loops, vertices)
        changed = await call("mesh_apply_batch", session_id=session, operations=operations,
                             expected_version=version)
        version = changed["version"]
        report["repair_event"] = changed["event"]
        if changed["event"]["status"] != "accepted":
            raise RuntimeError("The requested repair was rejected; inspect repair_event")
        evidence = await call("mesh_finalize", session_id=session, expected_version=version)
        report.update(evidence=evidence, version=version,
                      delivery_status=evidence["delivery"]["status"])
        status = report["delivery_status"]
        report["candidate_only"] = status != "ready"
        if not delivery_allowed(status, accept_needs_review):
            report["status"] = "blocked"
            return
        checks = evidence["verification"]["checks"]
        required = ("topology", "closed", "components", "genus", "euler_characteristic", "dimensions")
        if any(checks.get(key, {}).get("status") != "pass" for key in required):
            raise RuntimeError("The collar failed its declared geometry checks")
        output = directory / ("review-copy.blend" if status == "needs_review" else "repaired.blend")
        receipt = await call("blender_apply_candidate", session_id=session,
            output_blend=str(output), name=TARGET, hide_original=True,
            expected_version=version, accept_needs_review=accept_needs_review)
        report.update(writeback=receipt, output_path=str(output))
    readback = blender_job(blender, output, "readback")
    report.update(qa_after=readback.pop("qa"), fixture_readback=readback,
                  source_file_unchanged=hashlib.sha256(source.read_bytes()).hexdigest() == source_hash)
    if (not report["qa_after"]["pass"] or not readback["through_bore_preserved"]
            or not readback["marker_unchanged"] or not report["source_file_unchanged"]
            or readback["source_snapshot"] != initial["source_snapshot"]):
        raise RuntimeError("Saved-copy QA, bore preservation or source preservation failed")
    report["status"] = "review_copy" if report["candidate_only"] else "complete"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", type=Path, required=True, help="Explicit Blender executable")
    parser.add_argument("--out", type=Path, required=True, help="New output directory; never overwritten")
    parser.add_argument("--accept-needs-review", action="store_true",
                        help="Permit only a labeled review copy; keep the original needs_review verdict")
    args = parser.parse_args(argv)
    blender = args.blender.expanduser().resolve()
    if not blender.is_file():
        parser.error("--blender must name an existing executable file")
    directory = args.out.expanduser().resolve()
    if directory.exists():
        parser.error("--out must not already exist")
    directory.mkdir(parents=True, exist_ok=False)
    report = {"status": "running", "contract": CONTRACT,
              "accept_needs_review": args.accept_needs_review,
              "scope": "Generated static geometry only; no appearance, rig, texture or printer certification"}
    try:
        asyncio.run(repair(blender, directory, args.accept_needs_review, report))
    except Exception as exc:
        report.update(status="error", error=error_message(exc))
    report["report_path"] = str(directory / "report.json")
    (directory / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "delivery_status", "candidate_only",
                      "output_path", "report_path", "error") if key in report}, indent=2))
    return 3 if report["status"] == "blocked" else 1 if report["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
