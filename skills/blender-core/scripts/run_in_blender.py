#!/usr/bin/env python3
"""Run a skill script in headless Blender and print only its JSON result.

Host-side (system Python 3.9+, no bpy). Finds Blender automatically:
$BLENDER_EXE > PATH > standard install dirs (newest version wins), including
WSL2 + Windows Blender. On WSL2, WSL paths passed to a Windows blender.exe are
converted with wslpath.

Usage:
  python run_in_blender.py --list
  python run_in_blender.py --empty --tool splat -- --file scan.spz --save scan.blend
  python run_in_blender.py --tool qa_check -- --help
  python run_in_blender.py --blend FILE --tool qa_check --require-pass -- --objects Chair
  python run_in_blender.py [--blend FILE] [--user-prefs] SCRIPT.py [-- script args]
  python run_in_blender.py --expr "import bpy; print(bpy.app.version_string)"
  python run_in_blender.py --which          # print the Blender path it would use
Exit codes: 0 ran, 1 execution failed, 2 invalid request or Blender unavailable,
3 --require-pass was requested and the last result did not have pass=true.
"""
import argparse
from collections import deque
import difflib
import glob
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

MARK = "@@JSON@@"


def skill_aliases():
    """Names used before related skills were combined. Also read by the installers."""
    path = Path(__file__).with_name("skill_aliases.txt")
    if not path.is_file():
        return {}
    aliases = {}
    for line in path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"invalid skill alias line: {line!r}")
        aliases[parts[0]] = parts[1]
    return aliases


def migrated_script(value):
    """Redirect an old positional script path only within its original installation."""
    path = Path(value)
    if path.parent.name == "scripts":
        replacement = skill_aliases().get(path.parent.parent.name)
        if replacement:
            target = path.parents[2] / replacement / "scripts" / path.name
            if target.is_file() and (target.parents[1] / "SKILL.md").is_file():
                return str(target)
    return value


def catalog():
    """Only discover installed siblings. Keep symlinked partial installs scoped to their root."""
    root = Path(__file__).absolute().parents[2]
    aliases = skill_aliases()
    tools = {}
    for path in sorted(root.glob("blender-*/scripts/*.py")):
        if path.name.startswith("_") or path.stem in {"run_in_blender", "track_camera"}:
            continue
        if (path.parents[1] / "SKILL.md").is_file():
            # A copied 2.0 installation may still contain the former skill.
            replacement = aliases.get(path.parents[1].name)
            if (replacement and (root / replacement / "SKILL.md").is_file()
                    and (root / replacement / "scripts" / path.name).is_file()):
                continue
            if path.stem in tools:
                raise ValueError(f"ambiguous tool {path.stem}: use a script path")
            tools[path.stem] = path
    return tools


def _ver(path):
    m = (re.search(r"blender[- ]?(\d+)\.(\d+)(?:\.(\d+))?", path, re.I)
         or re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", path))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else (0, 0, 0)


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
        r"C:\Program Files (x86)\Blender Foundation\Blender *\blender.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\Blender *\blender.exe"),
        r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        r"C:\Program Files\Steam\steamapps\common\Blender\blender.exe",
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
    """Locate Blender. An explicit BLENDER_EXE that does not resolve is an error, never another version."""
    env = os.path.expanduser(os.environ.get("BLENDER_EXE", "").strip().strip("\"'"))
    if env:
        if os.path.isfile(env):
            return env
        if is_wsl():
            converted = _windows_to_wsl(env)
            if os.path.isfile(converted):
                return converted
        raise FileNotFoundError(f"BLENDER_EXE is not a file: {env}. Fix or unset it")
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


def convert_rest_paths(rest, exe):
    """Convert known file-path args passed to skill scripts, not names/enums."""
    if not needs_windows_paths(exe) and not os.environ.get("MSYSTEM"):
        return rest
    path_flags = {
        "--save", "--output", "--output-dir", "--out", "--out-dir",
        "--filepath", "--output-path", "--save-as",
        "--save-to", "--script", "--audio", "--hdri", "--image", "--spec",
        "--heightmap", "--export-heightmap", "--export-splat", "--export-points",
        "--curvature-map", "--ao-map", "--map", "--file", "--plate", "--source-dir",
    }
    list_flags = {"--in", "--clips", "--textures"}
    value_flags = path_flags | list_flags

    def convert(flag, value):
        if flag == "--map" and value == "auto":
            return value
        return to_windows_path(value, exe)

    out, pending = [], None
    for arg in rest:
        if arg == "--":
            out.extend(rest[len(out):])
            break
        if arg.startswith("-"):
            flag, equals, value = arg.partition("=")
            if equals and flag in value_flags:
                arg = flag + equals + convert(flag, unmangle(value))
            pending = flag if not equals and flag in value_flags else None
        elif pending:
            arg = convert(pending, arg)
            if pending in path_flags:
                pending = None
        out.append(arg)
    return out


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    scene = parser.add_mutually_exclusive_group()
    scene.add_argument("--blend", metavar="FILE")
    scene.add_argument("--empty", action="store_true", help="start without the factory cube, camera or light")
    parser.add_argument("--user-prefs", action="store_true")
    parser.add_argument("--require-pass", action="store_true", help="exit 3 unless the final check returns pass=true")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="list installed headless tools without launching Blender")
    mode.add_argument("--tool", metavar="NAME", help="run an installed tool by name (use -- --help for JSON options)")
    mode.add_argument("--which", action="store_true", help="print the Blender executable path")
    mode.add_argument("--expr", help="run a Python expression")
    mode.add_argument("script", metavar="SCRIPT.py", nargs="?", help="skill script to run")
    return parser


def main():
    argv = sys.argv[1:]
    end = argv.index("--") if "--" in argv else len(argv)
    parser = argument_parser()
    args = parser.parse_args(argv[:end])
    if args.empty and args.user_prefs:
        parser.error("--empty uses factory settings and cannot be combined with --user-prefs")
    if args.blend == "":
        parser.error("--blend requires a FILE")
    if args.expr == "":
        parser.error("--expr requires an expression")
    rest = [unmangle(arg) for arg in argv[end + 1:]]
    if args.list or args.tool is not None:
        try:
            tools = catalog()
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}))
            return 2
        if args.list:
            print(json.dumps({"ok": True, "tools": {name: p.parents[1].name for name, p in tools.items()}}))
            return 0
        if args.tool not in tools:
            close = difflib.get_close_matches(args.tool, tools, n=3)
            hint = f"Did you mean {' or '.join(close)}?" if close else "Check --list."
            print(json.dumps({"ok": False, "error": f"Unknown headless tool {args.tool!r}. {hint}"}))
            return 2
        args.script = str(tools[args.tool])
    try:
        exe = find_blender()
    except FileNotFoundError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    if not exe:
        print(json.dumps({"ok": False, "error": "Blender not found; set BLENDER_EXE"}))
        return 2
    if args.which:
        print(exe)
        return 0
    cmd = [exe, "-b"]
    if not args.user_prefs:
        cmd.append("--factory-startup")
    if args.blend:
        cmd.append(to_windows_path(unmangle(args.blend), exe))
    cmd += ["--python-exit-code", "1"]
    if args.empty:
        cmd += ["--python-expr", "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)"]
    if args.expr is not None:
        cmd += ["--python-expr", args.expr]
    else:
        try:
            script = migrated_script(unmangle(args.script))
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}))
            return 2
        cmd += ["-P", to_windows_path(script, exe)]
    cmd += ["--"] + convert_rest_paths(rest, exe)
    try:
        # Keep a bounded diagnostic tail and forward each completed record immediately.
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace") as process:
            return _forward(process, args)
    except OSError as exc:
        print(json.dumps({"ok": False, "error": f"Blender process error: {exc}"}))
        return 2


def _forward(process, args):
    tail = deque(maxlen=15)
    free_text = [] if args.expr is not None else None
    noise = ("Blender ", "Read prefs", "Read blend", "Blender quit", "Color management")
    last = None
    failed = False
    for raw in process.stdout:
        line = raw.rstrip("\r\n")
        if not line.startswith(MARK):
            if line:
                tail.append(line[-1000:])
                if free_text is not None and not line.startswith(noise):
                    free_text.append(line)
            continue
        payload = line[len(MARK):]
        try:
            last = json.loads(payload)
            if not isinstance(last, dict):
                raise ValueError("expected an object")
        except ValueError:
            last = {"ok": False, "error": "Expected a JSON object after @@JSON@@", "line": payload[:200]}
            payload = json.dumps(last)
        failed |= last.get("ok") is False
        print(payload, flush=True)
    code = process.wait()
    if free_text is not None and last is None:
        print("\n".join(free_text))
    if code and (last is None or last.get("ok") is not False):
        print(json.dumps({"ok": False, "returncode": code, "log_tail": list(tail)}))
    if code or failed:
        return 1
    if last is None and args.expr is None:
        print(json.dumps({"ok": False, "error": "Script emitted no @@JSON@@ result",
                          "log_tail": list(tail)[-8:]}))
        return 1
    if args.require_pass and (not last or last.get("pass") is not True):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
