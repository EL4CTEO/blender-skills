#!/usr/bin/env python3
"""Run a skill script in headless Blender and print only its JSON result.

Host-side (system Python 3.9+, no bpy). Finds Blender automatically:
$BLENDER_EXE > PATH > standard install dirs (newest version wins), including
WSL2 + Windows Blender. On WSL2, WSL paths passed to a Windows blender.exe are
converted with wslpath.

Usage:
  python3 run_in_blender.py [--blend FILE] [--user-prefs] SCRIPT.py [-- script args]
  python3 run_in_blender.py --expr "import bpy; print(bpy.app.version_string)"
  python3 run_in_blender.py --which          # print the Blender path it would use
Exit code: 0 ok, 1 script error, 2 Blender not found.
"""
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys

from _proto import MARK


def _ver(path):
    m = re.search(r"(\d+)\.(\d+)", path)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _wslpath(style, value):
    """Run WSL's path converter; return None when unavailable or invalid."""
    if not isinstance(value, str) or not value:
        return None
    try:
        p = subprocess.run(["wslpath", style, value], capture_output=True, text=True, check=True)
        return p.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def is_wsl():
    """Detect WSL2/WSL1 without requiring user-provided environment hints."""
    if os.name != "posix" or sys.platform.startswith("win"):
        return False
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    release = platform.release().lower()
    if "microsoft" in release or "wsl" in release:
        return True
    return os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop") or os.path.exists("/run/WSL")


def _windows_to_wsl(value):
    """Best-effort conversion of a Windows drive path to a WSL path."""
    if not isinstance(value, str) or not value:
        return value
    converted = _wslpath("-u", value)
    if converted and os.path.exists(converted):
        return converted
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", value)
    if m:
        drive = m.group(1).lower()
        rest = m.group(2).replace("\\", "/").lstrip("/")
        return f"/mnt/{drive}/{rest}"
    return value


def _wsl_windows_roots(mount_root="/mnt"):
    """Windows drive mounts exposed by WSL, normally /mnt/c, /mnt/d, ..."""
    roots = [p for p in glob.glob(os.path.join(mount_root, "*")) if os.path.isdir(p)]
    roots = [p for p in roots if re.match(r"^[A-Za-z]$", os.path.basename(p))]
    return sorted(roots)


def _native_windows_patterns():
    return [
        r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\Blender *\blender.exe"),
        r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
    ]


def _wsl_windows_patterns(mount_root="/mnt"):
    pats = []
    for root in _wsl_windows_roots(mount_root):
        pats.extend([
            os.path.join(root, "Program Files", "Blender Foundation", "Blender *", "blender.exe"),
            os.path.join(root, "Program Files (x86)", "Blender Foundation", "Blender *", "blender.exe"),
            os.path.join(root, "Program Files (x86)", "Steam", "steamapps", "common", "Blender", "blender.exe"),
            os.path.join(root, "Program Files", "Steam", "steamapps", "common", "Blender", "blender.exe"),
            os.path.join(root, "Users", "*", "AppData", "Local", "Programs", "Blender Foundation", "Blender *", "blender.exe"),
        ])
    return pats


def find_blender():
    env = os.environ.get("BLENDER_EXE")
    if env:
        if os.path.isfile(env):
            return env
        if is_wsl():
            converted = _windows_to_wsl(env)
            if os.path.isfile(converted):
                return converted
    hit = shutil.which("blender") or shutil.which("blender.exe")
    if hit:
        return hit
    if sys.platform == "win32":
        pats = _native_windows_patterns()
    elif sys.platform == "darwin":
        pats = ["/Applications/Blender*.app/Contents/MacOS/Blender",
                os.path.expanduser("~/Applications/Blender*.app/Contents/MacOS/Blender")]
    else:
        pats = ["/usr/bin/blender", "/opt/blender*/blender", "/snap/bin/blender",
                os.path.expanduser("~/blender*/blender")]
    if is_wsl():
        mount_root = os.environ.get("WSL_MOUNT_ROOT", "/mnt")
        pats = pats + _wsl_windows_patterns(mount_root)
    found = [p for pat in pats for p in glob.glob(pat) if os.path.isfile(p)]
    return max(found, key=_ver) if found else None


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


def needs_windows_paths(exe):
    """WSL -> Windows blender.exe needs Windows-visible paths, not raw /home or /mnt."""
    return bool(exe) and is_wsl() and isinstance(exe, str) and exe.lower().endswith(".exe")


def to_windows_path(arg, exe, force_absolute=False):
    """Convert a WSL path to a Windows path for a Windows Blender executable."""
    if not needs_windows_paths(exe) or not isinstance(arg, str) or not arg:
        return arg
    value = os.path.expanduser(arg)
    # Blend-relative `//...` and already-Windows paths must not be rewritten.
    if value.startswith("//") or value.startswith("\\\\"):
        return value
    if re.match(r"^[A-Za-z]:[\\/]", value):
        return value
    absolute = os.path.abspath(value) if force_absolute or not os.path.isabs(value) else value
    converted = _wslpath("-w", absolute)
    return converted or absolute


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
