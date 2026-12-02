#!/usr/bin/env python3
"""Path handling for skill CLI args (host-side, no bpy).

- unmangle(): undo Git Bash (MSYS) path rewriting.
- convert_rest_paths(): rewrite filesystem-path arguments to Windows form when a
  Windows Blender is driven from WSL, using the declarative PATH_ARGS table.
  Object names, enums, and literal keywords (e.g. `--map auto`) are left alone.

Usage:
  from paths import convert_rest_paths, unmangle
"""
import os
import re

from blender_env import needs_windows_paths, to_windows_path

# Skill CLI arguments whose values are filesystem paths and may need a Windows
# form when a Windows blender.exe is driven from WSL. "single" takes one value,
# "many" takes values until the next flag, "path-or-keyword" leaves literals
# such as retarget's `--map auto` alone. Object names (--objects, --cameras,
# --cage, --ground) and enums must stay out of this table.
PATH_ARGS = {
    "--save": "single",
    "--output": "single",
    "--output-dir": "single",
    "--out": "single",
    "--out-dir": "single",
    "--filepath": "single",
    "--output-path": "single",
    "--save-as": "single",
    "--save-to": "single",
    "--script": "single",
    "--audio": "single",
    "--hdri": "single",
    "--image": "single",
    "--heightmap": "single",
    "--export-heightmap": "single",
    "--export-splat": "single",
    "--export-points": "single",
    "--spec": "single",
    "--curvature-map": "single",
    "--ao-map": "single",
    "--map": "path-or-keyword",
    "--textures": "many",
    "--clips": "many",
    "--in": "many",
}
PATH_KEYWORDS = {"auto"}


def unmangle(arg):
    """Undo Git Bash (MSYS) path rewriting, so no MSYS_NO_PATHCONV prefix is needed.

    MSYS turns a one-part blend-relative path `//out.png` into `/out.png`; every real
    Unix-style absolute path is already rewritten to `C:/...`, so a leftover `/name` can
    only have been `//name`. With MSYS_NO_PATHCONV=1 set anyway,
    `/c/Users/...` arrives untouched, so it becomes `C:/Users/...`.
    """
    if not os.environ.get("MSYSTEM") or not isinstance(arg, str):
        return arg
    m = re.match(r"^/([A-Za-z])/(.*)$", arg)
    if m:
        return f"{m.group(1).upper()}:/{m.group(2)}"
    if re.match(r"^/[^/]", arg):
        return "/" + arg
    return arg


def convert_rest_paths(rest, exe):
    """Convert path-valued skill args, leaving names, enums and keywords alone."""
    if not needs_windows_paths(exe):
        return rest
    out = list(rest)
    i = 0
    while i < len(out):
        kind = PATH_ARGS.get(out[i])
        if not kind:
            i += 1
            continue
        j = i + 1
        if kind == "many":
            while j < len(out) and isinstance(out[j], str) and not out[j].startswith("-"):
                out[j] = to_windows_path(out[j], exe, force_absolute=True)
                j += 1
        else:
            if j < len(out) and isinstance(out[j], str) and out[j]:
                if not (kind == "path-or-keyword" and out[j] in PATH_KEYWORDS):
                    out[j] = to_windows_path(out[j], exe, force_absolute=True)
            j += 1
        i = j
    return out
