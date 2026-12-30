#!/usr/bin/env python3
"""Heuristic trigger check: do skill descriptions win for prompts they should own?

Scores each prompt against every description (token overlap, IDF weighted) and checks that the
expected skill is in the top 2. A cheap regression guard when editing descriptions; real agents
use richer matching.
Usage: python tools/trigger_check.py
"""
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = [
    ("paint chipped edges and grime over a Principled metal material", "blender-pbr-materials"),
    ("light a rainy street at blue hour with wet surfaces and lightning", "blender-weather-fx"),
    ("verify UVs and material counts on a re-imported GLB with a triangle budget", "blender-export-pipelines"),
    ("check camera framing and product coverage while reserving copy space", "blender-camera-framing"),
    ("generate a 3d model of a treasure chest from a text prompt with AI", "blender-ai-generation"),
    ("turn this reference image into a 3d mesh with meshy", "blender-ai-generation"),
    ("rig my character with rigify and fix the weight painting", "blender-character-rigging"),
    ("bake a normal map from the high poly sculpt onto the low poly", "blender-texture-baking"),
    ("export this skeletal mesh to unreal engine", "blender-export-pipelines"),
    ("my model has z-fighting and floating parts, review it", "blender-asset-qa"),
    ("make LODs and reduce draw calls for mobile", "blender-game-optimization"),
    ("unwrap the uvs and set texel density to 512 px/m", "blender-retopology-uv"),
    ("set up a PBR material from these texture maps, metal roughness", "blender-pbr-materials"),
    ("scatter rocks on the terrain by slope and height", "blender-environment-kits"),
    ("build a procedural geometry nodes tool with a repeat zone", "blender-geometry-nodes"),
    ("create ARKit blendshapes for lip-sync visemes", "blender-facial-shapekeys"),
    ("bake the walk cycle with root motion and export clips", "blender-animation"),
    ("render a turntable with studio lighting and an HDRI", "blender-lighting-lookdev"),
    ("render the animation with cycles on the GPU and denoise", "blender-rendering"),
    ("cloth draping over a table and rigid body crates falling", "blender-simulation"),
    ("write a blender add-on with an operator and a panel", "blender-addon-development"),
    ("batch convert a folder of fbx files to glb headless", "blender-pipeline-automation"),
    ("bevel and boolean a hard-surface equipment case with weighted normals", "blender-hardsurface-modeling"),
    ("sculpt a creature with multires and voxel remesh", "blender-sculpting"),
    ("organize collections, naming conventions and asset library", "blender-scene-setup"),
    ("make a complete game-ready character from an AI generated mesh", "blender-core"),
    ("run bpy code in blender headless via the cli", "blender-core"),
    ("roblox layered clothing cage and R15 export", "blender-export-pipelines"),
    ("golden hour sunset lighting with volumetric fog", "blender-weather-fx"),
    ("make it a moonlit night scene with stars", "blender-weather-fx"),
    ("rainy street with puddles, wet surfaces and lightning", "blender-weather-fx"),
    ("snow falling and snow cover on the roofs", "blender-weather-fx"),
    ("add edge wear, grime and dust to this crate material", "blender-pbr-materials"),
    ("place a decal sticker on the wall", "blender-pbr-materials"),
    ("anime cel shading with outlines for my character", "blender-stylized-npr"),
    ("groom hair on the head and make hair cards for the game", "blender-hair-grooming"),
    ("generate a mountain terrain heightmap for unreal", "blender-environment-kits"),
    ("check my modular wall kit pieces snap to the grid", "blender-environment-kits"),
    ("make a shirt for my character that doesn't clip through the body", "blender-clothing"),
    ("edit the rendered shots together with crossfades and music into an mp4", "blender-video-editing"),
    ("track the camera from this footage and solve it", "blender-video-editing"),
    ("retarget mixamo mocap onto my rig", "blender-animation"),
    ("check the walk cycle loops without a pop", "blender-animation"),
    ("the bag gets cropped in portrait frames, check camera safe areas", "blender-camera-framing"),
    ("fit an orthographic camera with copy space for the headline", "blender-camera-framing"),
    ("check near clipping and lens shift while the subject moves", "blender-camera-framing"),
    ("composite this still background plate behind the render using alpha", "blender-compositing"),
    ("my compositor Viewer has bloom but the final render is different", "blender-compositing"),
    ("adjust saturation in scene-linear space without changing the existing grade", "blender-compositing"),
    ("open an SPZ capture and inspect the point budget and opacity", "blender-gaussian-splats"),
    ("clean up a gaussian splat scan in a PLY file without losing spherical harmonics", "blender-gaussian-splats"),
    ("re-import my delivered GLB and compare its dimensions with the original mesh", "blender-export-pipelines"),
    ("find why the character has broken deformation after a round-trip FBX export", "blender-export-pipelines"),
    ("did morph targets and animated vertex positions survive the export", "blender-export-pipelines"),
    ("which tools can I use to inspect the open blend via MCP", "blender-core"),
    ("debug a manifest error and registration when I reload this extension", "blender-addon-development"),
    ("check missing textures and flipped normals before delivery", "blender-asset-qa"),
    ("the elbows collapse at the joints during IK stress poses", "blender-character-rigging"),
    ("transfer weights to pants and check poke-through at the knees", "blender-clothing"),
    ("do my facial shape keys actually deform the cheeks", "blender-facial-shapekeys"),
    ("measure mobile texture memory and triangle budgets", "blender-game-optimization"),
    ("inspect sockets in a procedural modifier built from JSON", "blender-geometry-nodes"),
    ("curl and clump the beard guide curves", "blender-hair-grooming"),
    ("fix pinching around the bevel on this mechanical part", "blender-hardsurface-modeling"),
    ("light a product backdrop with a three-point rig", "blender-lighting-lookdev"),
    ("check the ORM color spaces on a Principled BSDF material", "blender-pbr-materials"),
    ("shard a library inventory across multiple Blender processes", "blender-pipeline-automation"),
    ("use multi-camera EXR passes for the animation", "blender-rendering"),
    ("retopologize a scanned object and pack UV islands for a lightmap", "blender-retopology-uv"),
    ("link asset libraries and organize overrides", "blender-scene-setup"),
    ("use dyntopo masks and face sets to sculpt organic forms", "blender-sculpting"),
    ("pin the cloth corners and bake the cache with colliders", "blender-simulation"),
    ("draw ink contours with Grease Pencil Line Art", "blender-stylized-npr"),
    ("bake curvature and thickness from the high-poly source", "blender-texture-baking"),
    ("plan a complete baked prop with LODs from blockout through handoff", "blender-core"),
]


def toks(s):
    return [t for t in re.findall(r"[a-z0-9]+", s.lower()) if len(t) > 2]


def main():
    descs = {}
    for md in sorted((ROOT / "skills").glob("*/SKILL.md")):
        m = re.search(r"^description: (.*)$", md.read_text("utf-8"), re.M)
        descs[md.parent.name] = set(toks(m.group(1)) + toks(md.parent.name))
    n = len(descs)
    idf = {}
    for d in descs.values():
        for t in d:
            idf[t] = idf.get(t, 0) + 1
    idf = {t: math.log(n / c) + 0.1 for t, c in idf.items()}
    coverage = {name: sum(target == name for _, target in CASES) for name in descs}
    missing = [name for name, count in coverage.items() if count < 2]
    if missing:
        print(f"Need at least two routing examples for {missing}")
    fails = 0
    for prompt, want in CASES:
        q = set(toks(prompt))
        scores = {name: math.fsum(idf[t] for t in q & terms) for name, terms in descs.items()}
        ranked = sorted(descs, key=lambda name: (-scores[name], name))
        ok = want in ranked[:2] and scores[want] > 0
        fails += not ok
        print(f"{'ok ' if ok else 'MISS'} {want:<30} top: {ranked[0]}, {ranked[1]}  <- {prompt}")
    print(f"{len(CASES) - fails}/{len(CASES)} in top-2 across {len(descs)} skills (lexical heuristic)")
    return 1 if fails or missing else 0


if __name__ == "__main__":
    sys.exit(main())
