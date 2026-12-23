# Optional repair with Mesh Repair MCP

[Mesh Repair MCP](https://github.com/alphadl/mesh-repair-mcp) is an external project maintained by `alphadl`. It provides local repair sessions, geometric checks and revision-bound evidence. This recipe connects those sessions to Blender Skills' existing QA. The server and its Python client are optional; the ordinary QA tools have no MCP dependency.

Use this recipe only for static, untextured, unrigged triangle geometry whose intended shape is known. Keep the original `.blend` and work on copies. This example does not establish preservation of UVs, materials, custom normals, vertex weights, shape keys, animation or modifiers. Inspect those channels before choosing a repair route for an authored asset.

## Run the collar example

The [host-side example](../examples/mesh_repair_mcp.py) creates a new synthetic collar with a missing band in both the outer wall and the bore wall. It identifies the four boundary loops, pairs the matching walls and bridges them through MCP. Filling every opening with a cap would change the intended through-bore.

The fixture has an outer radius of 1, a bore radius of 0.5 and a height of 2 in model units. Its expected repair changes 64 boundary edges to 0 and two components to one. The intended closed surface has genus 1 and Euler characteristic 0. These targets belong to this fixture; use the intended design when setting requirements for another asset.

Use a dedicated host Python 3.10+ environment with Blender installed separately. Install the optional server and client into that same environment:

```bash
python -m pip install "mesh-repair-mcp==0.6.0" "mcp>=1.12,<2"
python skills/blender-asset-qa/examples/mesh_repair_mcp.py --help
python skills/blender-asset-qa/examples/mesh_repair_mcp.py --blender "/absolute/path/to/blender" --out "collar-check"
```

Run the example with host Python, outside Blender. For an installed skill, replace `skills/blender-asset-qa` with its actual installation path. A QA-only installation includes the reference, example and local QA scripts. No sibling skill is required for the example's own checks. The output directory must be new on each run.

The example starts a local stdio server with the same Python interpreter and sets `AGENTIC_MESH_BLENDER` from `--blender`. It discovers tools before calling them. It generates its own `source.blend`; it does not take arbitrary user assets or connect to a running artist session.

Inspect `report.json` and the recorded delivery reasons. If the result is `needs_review`, the default run leaves the candidate unexported. To create a clearly identified review copy, rerun into a new directory with an explicit opt-in:

```bash
python skills/blender-asset-qa/examples/mesh_repair_mcp.py --blender "/absolute/path/to/blender" --out "collar-review" --accept-needs-review
```

The flag permits a review copy only. It does not change the delivery verdict or permit an export after a failed required check.

| Artifact | Purpose |
|---|---|
| `source.blend` | Newly generated fixture and the unchanged baseline for comparisons. |
| `workspace/` | Local repair sessions, operation records and evidence. |
| `report.json` | Delivery status and baseline QA; saved candidates also include independent readback QA and preservation results. |
| `repaired.blend` | Saved candidate when the server returns `ready`. |
| `review-copy.blend` | Saved candidate only when `needs_review` is explicitly accepted for review. |

The example reads the saved candidate back and runs the local `qa_check` with the `print` profile. It separately checks the intended bore, original mesh content, an unrelated scene marker and the unchanged source file. Its loop pairing uses the known collar construction; it is not a general classifier for unknown holes.

| Exit | Meaning |
|---|---|
| `0` | The example's workflow checks completed, including a labelled review copy if explicitly requested. Read `delivery_status` and `candidate_only`; this is not visual or design acceptance. |
| `3` | The delivery gate blocks export: the verdict is `failed` or unrecognized, or `needs_review` has not been accepted for a review copy. Read the report. |
| `1` | Execution or a required fixture/readback assertion failed. Inspect the diagnostic and any partial output before retrying into a fresh directory. |
| `2` | Invalid command arguments, an unavailable Blender executable path or an existing output directory. |

Open the saved candidate and inspect several angles. The example does not render or judge the result's appearance. Use this skill's `review_shots` on `Collar_Repaired`, or inspect it in Blender. When Blender Core is installed, its runner can invoke `review_shots` against the returned `.blend` path. A QA-only installation can use the local script directly; substitute the actual installation and returned candidate paths:

```bash
"/absolute/path/to/blender" --background "collar-review/review-copy.blend" --python-exit-code 1 --python "skills/blender-asset-qa/scripts/review_shots.py" -- --objects Collar_Repaired --mode wire --views front right three_quarter --res 256 --out "//review-wire.png"
```

Inspect the returned `sheet` and individual `views`. Return the actual images and state what was visually checked. Printed wall thickness, clearance and slicer behavior require separate checks.

## Use an already configured server

An agent with an existing Mesh Repair MCP connection can use the same handoff without running the fixture script or installing another server. Query the available tools and their current schemas first. The tool names below follow version 0.6.0; do not assume a different configured server exposes the same API.

1. **Establish intent and baseline.** Run `qa_check` for explicit object names and inspect the relevant views. Decide which openings are defects and which are intentional. A through-bore can be fully manifold and have no boundary edges. Preserve the original file and record units, dimensions and intended component/topology targets.
2. **Open a bounded repair session.** Use `blender_open_object` for a named mesh in a saved `.blend`, or `mesh_session_open` for a supported geometry file. Choose `backend: "blender"` where the selected operation requires it. Supply only the needed edit permissions and fix the `acceptance` requirements at session creation. Keep the returned session ID and revision. If selection is ambiguous, inspect the returned objects before choosing one.
3. **Select the intended region on a branch.** Use `mesh_branch`, then `mesh_elements` with `kind: "boundary_loops"` on the child. Read the current ordered vertex indices and version. For a missing wall between matching boundaries, inspect the pairing and use `bridge_boundaries`; for one missing face, `fill_patch` takes its specific ordered loop. Avoid applying `fill_holes` indiscriminately to every boundary. Reinspect if the geometry or version changes.
4. **Apply and inspect.** Call `mesh_apply` for one operation or `mesh_apply_batch` for an atomic sequence, using the inspected `expected_version`. Read the operation event, acceptance and revision as well as the MCP error field. A successful tool call can return a rejected edit. Retain the baseline or restore a prior version when the change is unsuitable.
5. **Verify against the original goal.** Run `mesh_session_inspect`, `mesh_verify` and `mesh_finalize` on the exact candidate revision. For the collar, closure, one component, genus 1 and Euler characteristic 0 are useful targets. They do not by themselves prove the bore's location or size. Read individual checks, search coverage and review reasons. Do not lower acceptance requirements to obtain a passing result.
6. **Save the permitted candidate and check it independently.** A `ready` candidate can proceed to export. A `needs_review` result requires an explicit decision to create a labelled review copy; a `failed` result blocks delivery. Use `blender_apply_candidate` for supported scene writeback or `mesh_session_export` for geometry files, with a new path and the inspected revision. Reopen the saved output, rerun `qa_check` and inspect visual previews. A local QA pass cannot clear the server's unresolved review reasons. For exported assets, continue with `blender-export-pipelines`.

Record the server verdict and Blender Skills QA separately. Distinguish a rejected edit, an execution error, incomplete coverage and a candidate awaiting design review. Provide the source and candidate paths, accepted revision, measured change, evidence location and remaining checks. If the optional server is unavailable, continue with the existing Blender QA and report the identified defects; the integration does not add an automatic installation step.

Upstream details: [tool workflow](https://github.com/alphadl/mesh-repair-mcp/blob/v0.6.0/docs/tools.md), [delivery evidence](https://github.com/alphadl/mesh-repair-mcp/blob/v0.6.0/docs/delivery.md) and [attribute limits](https://github.com/alphadl/mesh-repair-mcp/blob/v0.6.0/docs/attribute-audit.md).
