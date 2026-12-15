# Blender comparison protocol

[Open the comparison](https://el4cteo.github.io/blender-skills/comparison/) · [Exact prompts](briefs.json) · [Measurements and file hashes](../results.json)

We ran each of six tasks once per condition on December 15, 2026. A fresh Claude Code session received a single prompt. It could preview, inspect and revise its own work within 30 minutes. We gave no feedback during a run. The gallery presents this set of tasks, with no ranking or average across tasks. An earlier pilot used different command instructions and is excluded.

## Inputs and conditions

| Task key | Starting point | What to inspect |
|---|---|---|
| `camera` | Empty scene | Body size, image margins, metal, glass and controls |
| `lamp` | Empty scene | Base stability, joint gaps, reach and the loop seam |
| `bed` | Empty scene | Cloth setup, bake, drape and movement at the end |
| `rts` | Empty scene | Weighted rig, boot contact, walk cycles and playback range |
| `headphones` | [Animated product](../../../examples/studio/headphones.blend) | Camera direction, product motion and framing over 48 frames |
| `game` | [Radio](../../../examples/studio/game.blend) | Imported GLB geometry, material count, UVs and silhouette overlap |

Use separate fresh folders outside the repository. For the two existing scenes, copy the same source into each as `input.blend`. The **without skills** folder has no other starting files. For **with skills**, also copy the [skills directory at 0ccf5df](https://github.com/EL4CTEO/blender-skills/tree/0ccf5df775b912a7902666ae3ee232e849bf45dc/skills) into the folder. The pack had 28 skills and 45 tools. A session could read a guide without executing a packaged tool.

Join the `common`, `conditions[condition]` and `tasks[task]` strings in [briefs.json](briefs.json) with two newlines. Use `plain` or `skills` for the condition. The comparison page also lets you copy each complete prompt.

## Run settings

Claude Code 2.1.348 ran locally on Windows with Blender 5.3.1 and a GeForce RTX 3050 with 6 GB VRAM. Blender was on PATH, `BLENDER_EXE` pointed to that build and `PYTHONUTF8`, `CLAUDE_CODE_DISABLE_AUTO_MEMORY` and `DISABLE_AUTOUPDATER` were set to `1`. The launcher passed these arguments directly to Claude Code and imposed a 1,800-second process timeout.

```text
claude -p --model claude-sonnet-5-5 --effort high
  --safe-mode --restricted --strict-mcp-config
  --disable-slash-commands --no-session-persistence
  --tools Read,Write,Edit,Glob,Grep,Bash
  --disallowedTools Agent,Task,TeamCreate,Skill,WebSearch,WebFetch
  --permission-mode dontAsk --allowedTools <permissions>
  --output-format stream-json --verbose -- <prompt>
```

The permissions argument for both sessions started with

```text
Read,Write,Edit,Glob,Grep,Bash(blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P *)
```

The skills condition appended `,Bash(python skills/blender-core/scripts/run_in_blender.py *)`. The prompt prohibited delegation, other AI, network access and external assets. We checked the recorded model, prompts, tool names, nested calls, input hashes and skill files. No subagent calls appeared in the logs. These are CLI controls and log checks. Blender Python can still access local files. Use an isolated environment for generated scripts.

Elapsed time comes from each CLI result and includes model responses, inspection and rendering. Sessions overlapped on shared hardware, so small differences in time can reflect contention. Tool calls count all requests, including failed or denied requests. The results list these separately. One pair per task cannot establish typical speed or visual quality.

## Inspect the outputs

The [independent audit](audit.py) opens the saved files in a fresh Blender process. For example, from this directory, with the corresponding files in `RUN_DIRECTORY`, run

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P audit.py -- headphones RUN_DIRECTORY measurements.json
```

Each folder contains `final.blend` and `hero.png`. Keep `input.blend` for the supplied scenes and `radio.glb` for the radio. The published data contains hashes and measurements. Session logs and generated project directories stay local.

- Framing uses the evaluated product vertices. Headphone fill is the larger of the width and height ratios of the 48-frame union to the permitted rectangle.
- Radio overlap is the intersection divided by the union of two filled, orthographic silhouette masks on a shared 1,024-pixel grid. It cannot measure small internal details. [Wire views](wire.py) use the actual reimported GLBs.
- Lamp and boot checks use named markers. They cannot establish natural motion or proper deformation. Both medic scenes set playback through the repeated pose at frame 49. Both missed the 1–48 playback check.
- The cloth test reads the internal bake or mesh poses, compares heights and measures the average vertex movement between frames 95 and 96. Passing the structural checks does not guarantee that the fabric has stopped moving or that every fold is free of intersections.

Gallery stills are lossless WebP copies. We compared SHA-256 hashes of the decoded RGBA pixels with the source PNGs. The [animation renderer](motion.py) reads the saved scenes with their own cameras and renders at 960 × 640, 16 samples and 24 fps. The blanket uses frames 1–96. All other clips use 1–48, excluding any duplicate closing key. Rendering these previews and running the independent checks happened outside the measured session time.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P motion.py -- final.blend frames
ffmpeg -framerate 24 -start_number 1 -i frames/frame-%04d.png -an -map_metadata -1 -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p -movflags +faststart preview.mp4
```
