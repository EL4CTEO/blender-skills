#!/usr/bin/env python3
"""Run the headless Blender test suite.

Usage: python tools/run_tests.py [name-filter] [--jobs N]     (BLENDER_EXE overrides discovery)

--jobs runs up to N test files at once, each in its own Blender process (about 0.5 GB RAM each).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "blender-core" / "scripts"))
from run_in_blender import find_blender, to_windows_path  # noqa: E402

KEEP = ("TESTING", "PASS", "FAIL", "SKIP", "Traceback", "  ", "AssertionError", "KeyError", "ValueError", "RuntimeError")
SUMMARY = re.compile(r"(\d+) passed, (\d+) failed, (\d+) skipped")


def run_blender(exe, *args):
    """Return (exit code, report lines, summary counts or None) for one Blender process."""
    script = to_windows_path(str(ROOT / "tests" / "run_all.py"), exe, force_absolute=True)
    p = subprocess.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "-P", script, "--", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = p.stdout.splitlines()
    start = next((i for i, ln in enumerate(out) if ln.startswith(("TESTING", "PASS", "FAIL", "SKIP"))), len(out))
    lines = [ln for ln in out[start:] if ln.startswith(KEEP)]
    counts = next((tuple(map(int, m.groups())) for ln in out[start:] if (m := SUMMARY.fullmatch(ln))), None)
    if counts is None:
        lines += ["Blender exited without a test summary", p.stdout[-3000:], p.stderr[-3000:]]
        return p.returncode or 1, lines, None
    return p.returncode, lines, counts


def main():
    parser = argparse.ArgumentParser(description="Run the headless Blender test suite.")
    parser.add_argument("filter", nargs="?", default="", help="substring of test_file::test_name")
    parser.add_argument("--jobs", type=int, default=1, help="test files to run at once (default 1)")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    try:
        exe = find_blender()
    except FileNotFoundError as exc:
        print(exc)
        return 2
    if not exe:
        print("Blender not found; set BLENDER_EXE")
        return 2
    if args.jobs == 1:
        shards = [(args.filter,)]
    else:
        shards = [(args.filter, f.stem) for f in sorted((ROOT / "tests").glob("test_*.py"))]
    failed, totals = False, [0, 0, 0]
    with ThreadPoolExecutor(args.jobs) as pool:
        for i, (code, lines, counts) in enumerate(pool.map(lambda shard: run_blender(exe, *shard), shards)):
            # Every shard reports the same Blender build. Print it once.
            lines = [ln for ln in lines if i == 0 or not ln.startswith("TESTING")]
            if lines:
                print("\n".join(lines), flush=True)
            failed |= bool(code)
            totals = [a + b for a, b in zip(totals, counts or (0, 0, 0))]
    print("{} passed, {} failed, {} skipped".format(*totals))
    if not sum(totals) and not failed:
        print(f"FAIL no tests matched {args.filter!r}")
    return 1 if failed or not sum(totals) else 0


if __name__ == "__main__":
    sys.exit(main())
