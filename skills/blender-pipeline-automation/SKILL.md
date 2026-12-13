---
name: blender-pipeline-automation
description: Batch convert a folder of FBX, GLB, OBJ, USD or .blend files in headless Blender. Inventory a library, run a skill over multiple files, shard a job, audit asset licenses and provenance or diagnose CLI and CI automation.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Batch jobs in Blender

Use `batch_process` in a **separate background process**. It replaces the open scene per input. Run a small representative subset first, including one difficult asset with external textures, linked data or a rig. Record `env_report` build and version alongside the job.

## Select the operation

Run from the checkout or substitute installed script paths. Quote globs so the tool expands them. Directories are recursive. The default inventory accepts .blend, FBX, glTF/GLB, OBJ, STL, PLY, USD variants and Alembic.

```bash
python skills/blender-core/scripts/run_in_blender.py --tool batch_process -- --in library/ --op report
python skills/blender-core/scripts/run_in_blender.py --tool batch_process -- --in "source/**/*.fbx" --op convert --to glb --out converted/
python skills/blender-core/scripts/run_in_blender.py --tool batch_process --require-pass -- --in "source/*.blend" --op script --script skills/blender-asset-qa/scripts/qa_check.py --kwargs '{"profile":"game"}'
```

- **Report** — compare file count with the requested scope. The inventory includes triangles, material count, images, missing image paths and actions. Open a representative file to investigate unusual values.
- **Convert** — target `glb`, `fbx`, `obj`, `stl`, `usd`, `usdz` or `blend`. Use `--set key=value` for exporter booleans or strings. These are Blender exporter arguments. For engine-specific settings use `blender-export-pipelines`. Open a result with `check_export` before processing the full library.
- **Script** — use a trusted module with `run(**kwargs)` returning a dictionary. Query its `-- --help` and use `dest` keys in the JSON object. Set `objects` explicitly when a file's saved selection could narrow the scope. Without `--save-to` scene edits disappear. A script may still write files itself.

## Preserve inputs and evidence

1. Give each source a unique basename. Choose a separate empty output directory outside the input tree. Conversions without `--out` write beside the input. The tool rejects paths that collide with collected inputs or another planned output, across all shards. Existing unrelated outputs may be replaced. Check nested script destinations separately.
2. Use absolute paths for batch roots, scripts and shared resources. Inside per-file operations, `//` resolves against the opened .blend. An interchange import starts with an empty unsaved scene. WSL users targeting a Windows Blender must supply Windows-visible paths inside JSON.
3. Read one JSON record per file and the final summary. `failed` lists execution errors. `rejected` lists failed checks. An executed check with `pass=false` may still produce a working copy. Treat that copy as diagnostic. With `--require-pass`, exit 3 means the final check did not pass. Missing summary or a nonzero process status means the job needs review.
4. For parallel work give each process the same frozen input list and one distinct `--shard 0/2` or `--shard 1/2`. Start with two workers and watch RAM, VRAM and disk. Compare the union of completed file paths with the input inventory. Retry failed paths separately after resolving the cause.

## Audit asset provenance

Use `license_audit` to walk a folder and check that each asset has a license sidecar. It reads the nearest `LICENSE`, `COPYING`, `NOTICE` or `README` in the asset's directory or an ancestor up to the root.

```bash
python skills/blender-core/scripts/run_in_blender.py --tool license_audit -- --root library/ --strict
```

Read `missing` for assets without a sidecar, `forbidden` for AGPL, SSPL, plain GPL, CC-BY-NC or NonCommercial terms, and `warnings` for missing sidecars or a forbidden term that also offers a permissive MIT, BSD or Apache `OR` option. Missing sidecars are warnings unless `--strict` is set, which makes them fail `pass`. `--exts` narrows the asset types and `--max-report` caps each reported list; `truncated` marks a capped result.

## Reproduce a failure

Run just that input under the same `BLENDER_EXE`, OCIO configuration and device. Place Blender flags before the script and tool flags after the separator.

```bash
blender -b --factory-startup sample.blend --python-exit-code 1 -P skills/blender-asset-qa/scripts/qa_check.py -- --profile game
```

For custom code, discard all datablock references after file changes. Resolve linked files with `bpy.path.abspath(path, library=id.library)`. Use `bpy.data.libraries.write` for selected datablocks or `bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)` for a checkpoint. Verify the saved file in a fresh process. For jobs with persistent handlers, expensive caches or different dependencies, isolate each input in its own Blender process.
