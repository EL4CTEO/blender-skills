"""Audit license/provenance files for assets under a folder and block forbidden licenses.

Walks assets recursively, finds the nearest LICENSE/COPYING/NOTICE/README file in the
asset's directory or an ancestor up to the root, and flags copyleft/non-commercial
terms (AGPL, SSPL, GPL without LGPL, CC-BY-NC, NonCommercial). A forbidden term on a
line that also offers a permissive OR option (MIT/BSD/Apache) is only a warning.
Usage:
  blender -b -P license_audit.py -- [--root assets/] [--exts fbx,glb,png] [--strict]
      [--max-report 50]
  MCP: import license_audit; license_audit.run(root="assets/", strict=True)
Returns {"ok", "pass", "root", "assets", "missing", "forbidden", "warnings", "errors",
"truncated"}. Missing sidecars are warnings; --strict makes them fail the audit.
"""
import os
import re
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

ASSET_EXTS = {".fbx", ".glb", ".gltf", ".obj", ".blend", ".usd", ".usdz", ".abc",
              ".stl", ".ply", ".png", ".jpg", ".jpeg", ".tga", ".exr", ".hdr",
              ".ttf", ".otf", ".wav", ".ogg", ".mp3"}
SKIP_DIRS = {".git", "__pycache__", "node_modules"}
SIDECAR_PREFIXES = ("LICENSE", "COPYING", "NOTICE", "README")
MAX_BYTES = 1024 * 1024
FORBIDDEN = [
    ("agpl", re.compile(r"\bAGPL", re.IGNORECASE)),
    ("sspl", re.compile(r"\bSSPL", re.IGNORECASE)),
    ("cc-by-nc", re.compile(r"CC-BY-NC", re.IGNORECASE)),
    ("noncommercial", re.compile(r"NonCommercial", re.IGNORECASE)),
    ("gpl", re.compile(r"\bGPL", re.IGNORECASE)),
    ("gnu-gpl", re.compile(r"GNU General Public License", re.IGNORECASE)),
]
LGPL = re.compile(r"LGPL|Lesser General Public License", re.IGNORECASE)
OR_ALT = re.compile(r"\bOR\b", re.IGNORECASE)
PERMISSIVE = re.compile(r"\b(MIT|BSD|Apache)", re.IGNORECASE)


def _default_root():
    """Blend directory when a file is open, otherwise the current working directory."""
    return os.path.dirname(bpy.data.filepath) if bpy.data.filepath else os.getcwd()


def _ext_set(exts):
    """Normalize a comma string or list to lowercase dotted suffixes."""
    if not exts:
        return set(ASSET_EXTS)
    items = exts.split(",") if isinstance(exts, str) else list(exts)
    out = set()
    for item in items:
        if not isinstance(item, str):
            continue
        ext = item.strip().lower()
        if not ext:
            continue
        out.add(ext if ext.startswith(".") else "." + ext)
    return out or set(ASSET_EXTS)


def _rel(path, root):
    """Report paths relative to the root, always with forward slashes."""
    return os.path.relpath(path, root).replace(os.sep, "/")


def _listing(directory, cache):
    if directory not in cache:
        try:
            cache[directory] = sorted(os.listdir(directory))
        except OSError:
            cache[directory] = []
    return cache[directory]


def _find_license(asset_dir, root, cache):
    """Nearest sidecar walking up to the root; LICENSE beats COPYING beats NOTICE beats README."""
    current = os.path.abspath(asset_dir)
    stop = os.path.abspath(root)
    while True:
        best = None
        for name in _listing(current, cache):
            if not os.path.isfile(os.path.join(current, name)):
                continue
            upper = name.upper()
            for rank, prefix in enumerate(SIDECAR_PREFIXES):
                if upper.startswith(prefix):
                    key = (rank, name.lower())
                    if best is None or key < best[0]:
                        best = (key, os.path.join(current, name))
                    break
        if best is not None:
            return best[1]
        parent = os.path.dirname(current)
        if os.path.normcase(current) == os.path.normcase(stop) or parent == current:
            return None
        current = parent


def _read_text(path, cache):
    """Read at most 1 MB as UTF-8 with a latin-1 fallback; cache decoded sidecars."""
    if path not in cache:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES)
        try:
            cache[path] = raw.decode("utf-8")
        except UnicodeDecodeError:
            cache[path] = raw.decode("latin-1")
    return cache[path]


def _forbidden_in_line(line):
    """First forbidden term on a line; GPL-family hits are skipped when the line is LGPL."""
    lesser = LGPL.search(line) is not None
    for name, pattern in FORBIDDEN:
        match = pattern.search(line)
        if not match:
            continue
        if name in ("gpl", "gnu-gpl") and lesser:
            continue
        return match.group(0)
    return None


def _classify(text):
    """(hard match, permissive-OR warning match) across lines; forbidden wins."""
    hard = soft = None
    for line in text.splitlines():
        match = _forbidden_in_line(line)
        if match is None:
            continue
        if OR_ALT.search(line) and PERMISSIVE.search(line):
            soft = soft or match
        else:
            hard = hard or match
    return hard, soft


def run(root="", exts=None, strict=False, max_report=50, **_):
    """Audit asset licenses under `root`. `pass` is false on any forbidden license or, in strict mode, any missing sidecar."""
    root_abs = os.path.abspath(root or _default_root())
    result = {"ok": True, "pass": False, "root": root_abs, "assets": [], "missing": [],
              "forbidden": [], "warnings": [], "errors": [], "truncated": False}
    if not os.path.isdir(root_abs):
        result["ok"] = False
        result["errors"].append(f"root not found: {root_abs}")
        return result

    wanted = _ext_set(exts)
    listing_cache, text_cache = {}, {}
    files = []
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if os.path.splitext(name)[1].lower() in wanted:
                files.append(os.path.join(dirpath, name))

    assets, missing, forbidden, warnings, errors = [], [], [], [], []
    for path in files:
        rel = _rel(path, root_abs)
        license_path = _find_license(os.path.dirname(path), root_abs, listing_cache)
        entry = {"file": rel, "license_file": None, "verdict": "ok"}
        if license_path is None:
            entry["verdict"] = "warn"
            missing.append(rel)
            assets.append(entry)
            continue
        license_rel = _rel(license_path, root_abs)
        entry["license_file"] = license_rel
        try:
            hard, soft = _classify(_read_text(license_path, text_cache))
        except OSError as exc:
            entry["verdict"] = "warn"
            errors.append(f"{license_rel}: {exc.strerror or exc}")
            assets.append(entry)
            continue
        if hard:
            entry["verdict"] = "forbidden"
            forbidden.append({"file": rel, "license_file": license_rel, "match": hard})
        elif soft:
            entry["verdict"] = "warn"
            warnings.append(f"{rel}: {license_rel}: forbidden term {soft!r} has a permissive OR option")
        assets.append(entry)

    result["pass"] = not forbidden and (not strict or not missing)
    limit = max(0, int(max_report))
    result["assets"] = assets[:limit]
    result["missing"] = missing[:limit]
    result["forbidden"] = forbidden[:limit]
    result["warnings"] = warnings[:limit]
    result["errors"] = errors[:limit]
    result["truncated"] = any(len(items) > limit for items in (assets, missing, forbidden, warnings, errors))
    return result


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--root", default="", help="folder to audit (default: blend directory or cwd)")
    p.add_argument("--exts", default=None, help="comma-separated extensions (default: all asset types)")
    p.add_argument("--strict", action="store_true", help="fail when an asset has no license sidecar")
    p.add_argument("--max-report", type=int, default=50, help="cap each reported list")
    bx.cli(run, p)
