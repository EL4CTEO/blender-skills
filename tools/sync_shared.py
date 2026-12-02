#!/usr/bin/env python3
"""Copy shared/_bpyx.py and shared/_proto.py into every skills/*/scripts/ folder.

Usage: python3 tools/sync_shared.py [--check]   (--check: exit 1 if any copy is stale)
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARED = ("_bpyx.py", "_proto.py")


def targets():
    """scripts/ dirs that ship Blender code (they import bpy and use _bpyx)."""
    for d in sorted((ROOT / "skills").glob("*/scripts")):
        if any(p.name != "_bpyx.py" and re.search(r"^import bpy", p.read_text("utf-8"), re.M) for p in d.glob("*.py")):
            yield d


def copies():
    for name in SHARED:
        src = ROOT / "shared" / name
        for d in targets():
            yield src, d / name


def main():
    stale = [(src, dst) for src, dst in copies()
             if not dst.exists() or dst.read_bytes() != src.read_bytes()]
    if "--check" in sys.argv:
        for _, dst in stale:
            print(f"stale: {dst.relative_to(ROOT)}")
        return 1 if stale else 0
    for src, dst in stale:
        dst.write_bytes(src.read_bytes())
        print(f"synced {dst.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
