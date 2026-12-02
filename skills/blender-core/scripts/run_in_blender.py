#!/usr/bin/env python3
"""Run a skill script in headless Blender and print only its JSON result.

Host-side (system Python 3.9+, no bpy). Blender discovery + WSL->Windows path
translation live in `blender_env.py`; skill-path conversion in `paths.py`.

Finds Blender automatically:
$BLENDER_EXE > PATH > standard install dirs (newest version wins), including
WSL2 + Windows Blender. On WSL2, WSL paths passed to a Windows blender.exe are
converted with wslpath.

Usage:
  python3 run_in_blender.py [--blend FILE] [--user-prefs] SCRIPT.py [-- script args]
  python3 run_in_blender.py --expr "import bpy; print(bpy.app.version_string)"
  python3 run_in_blender.py --which          # print the Blender path it would use
Exit code: 0 ok, 1 script error, 2 Blender not found.
"""
import json
import subprocess
import sys

from _proto import MARK

# Re-exported helpers (single source in blender_env / paths).
from blender_env import (  # noqa: F401
    _windows_to_wsl,
    _wslpath,
    find_blender,
    is_wsl,
    needs_windows_paths,
    to_windows_path,
)
from paths import PATH_ARGS, PATH_KEYWORDS, convert_rest_paths, unmangle  # noqa: F401


def main():
    a = sys.argv[1:]
    rest = []
    if "--" in a:
        i = a.index("--")
        a, rest = a[:i], a[i + 1:]
    expr = a[a.index("--expr") + 1] if "--expr" in a and a.index("--expr") + 1 < len(a) else None
    a = [x if x is expr else unmangle(x) for x in a]
    rest = [unmangle(x) for x in rest]
    exe = find_blender()
    if not exe:
        print(json.dumps({"ok": False, "error": "Blender not found; set BLENDER_EXE"}))
        return 2
    if "--which" in a:
        print(exe)
        return 0
    cmd = [exe, "-b"]
    if "--blend" in a:
        blend = a[a.index("--blend") + 1]
        cmd.append(to_windows_path(blend, exe, force_absolute=True))
    if "--user-prefs" not in a:
        cmd.append("--factory-startup")
    cmd += ["--python-exit-code", "1"]
    if "--expr" in a:
        cmd += ["--python-expr", a[a.index("--expr") + 1]]
    else:
        scripts = [x for x in a if x.endswith(".py")]
        if not scripts:
            print(__doc__)
            return 1
        cmd += ["-P", to_windows_path(scripts[0], exe, force_absolute=True)]
    cmd += ["--"] + convert_rest_paths(rest, exe)
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = [ln[len(MARK):] for ln in p.stdout.splitlines() if ln.startswith(MARK)]
    if out:
        print("\n".join(out))
    elif "--expr" in a:
        # free-form expression: show stdout minus Blender banner noise
        noise = ("Blender ", "Read prefs", "Read blend", "Blender quit", "Color management")
        print("\n".join(ln for ln in p.stdout.splitlines() if ln and not ln.startswith(noise)))
    if p.returncode != 0 and not out:
        tail = (p.stderr or p.stdout).strip().splitlines()[-15:]
        print(json.dumps({"ok": False, "returncode": p.returncode, "log_tail": tail}))
    return 0 if p.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
