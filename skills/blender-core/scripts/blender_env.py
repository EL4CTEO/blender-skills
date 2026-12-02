#!/usr/bin/env python3
"""Find a Blender executable and translate paths for it (host-side, no bpy).

Single home for "where is Blender" + "what path form does this executable want".
Auto-detects $BLENDER_EXE > PATH > standard install dirs (newest version wins),
including WSL2 driving a Windows blender.exe. No user wrappers required.

Usage:
  from blender_env import find_blender, to_windows_path, needs_windows_paths
"""
import glob
import os
import platform
import re
import shutil
import subprocess
import sys


def _ver(path):
    """Version key from a directory name like 'Blender 4.2' (newest wins)."""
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
    return sorted(p for p in roots if re.match(r"^[A-Za-z]$", os.path.basename(p)))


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
    """Path to a Blender executable, or None. See module docstring for search order."""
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
