#!/usr/bin/env python3
"""Lint skills against the Agent Skills spec + this repo's token budgets.

Checks: frontmatter (name/description rules, name == dir), SKILL.md <= 500 lines and
token budget, relative links and mentioned *.py scripts resolve, scripts compile, Blender scripts expose run()
and a Usage docstring, _bpyx/_proto copies in sync, manifest versions and advertised skill count match.
Usage: python3 tools/validate_skills.py [--strict]   (--strict: warnings fail too)
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DESC_TARGET, DESC_MAX = 400, 1024
TOK_WARN, TOK_MAX, LINES_MAX = 3000, 5000, 500
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
SCRIPT_RE = re.compile(r"\b([a-z][a-z0-9_]*\.py)\b")
# file names used as examples (add-on layout, generic CLI placeholders, this repo's test runner)
PLACEHOLDER_PY = {"__init__.py", "operators.py", "ui.py", "script.py", "x.py", "run_all.py"}


def tokens(text):
    return len(text) // 4  # rough, model-agnostic


def frontmatter(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    fm, body = {}, text[end + 4:].lstrip("\n")
    key = None
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            key, val = m.group(1), m.group(2).strip()
            fm[key] = val.strip("\"'") if val not in (">", "|", ">-", "|-") else ""
        elif key and line.startswith(" ") and fm.get(key) is not None and key != "metadata":
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, body


def known_py():
    """Script names a SKILL.md or reference may mention (any skill's scripts, repo tools)."""
    return {p.name for p in (*ROOT.glob("skills/*/scripts/*.py"), *ROOT.glob("tools/*.py"))}


def check_skill(d, errs, warns):
    rel = d.relative_to(ROOT)
    md = d / "SKILL.md"
    if not md.exists():
        errs.append(f"{rel}: missing SKILL.md")
        return
    text = md.read_text("utf-8")
    fm, body = frontmatter(text)
    if fm is None:
        errs.append(f"{rel}: no YAML frontmatter")
        return
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not NAME_RE.match(name) or len(name) > 64:
        errs.append(f"{rel}: invalid name {name!r}")
    if name != d.name:
        errs.append(f"{rel}: name {name!r} != dir {d.name!r}")
    raw = next((ln for ln in text.splitlines() if ln.startswith("description:")), "")
    if ": " in raw[len("description: "):] or " #" in raw:
        errs.append(f"{rel}: description has ': ' or ' #' (breaks YAML plain scalars; quote it)")
    if not 1 <= len(desc) <= DESC_MAX:
        errs.append(f"{rel}: description length {len(desc)} (1-{DESC_MAX})")
    elif len(desc) > DESC_TARGET:
        warns.append(f"{rel}: description {len(desc)} chars > target {DESC_TARGET}")
    n_lines, n_tok = body.count("\n") + 1, tokens(body)
    if n_lines > LINES_MAX:
        errs.append(f"{rel}: SKILL.md body {n_lines} lines > {LINES_MAX}")
    if n_tok > TOK_MAX:
        errs.append(f"{rel}: SKILL.md ~{n_tok} tokens > {TOK_MAX}")
    elif n_tok > TOK_WARN:
        warns.append(f"{rel}: SKILL.md ~{n_tok} tokens > {TOK_WARN}")
    for f in [md, *d.glob("references/*.md")]:
        for link in LINK_RE.findall(f.read_text("utf-8")):
            if "://" in link or link.startswith("mailto:"):
                continue
            target = (f.parent / link).resolve()
            if not target.exists():
                errs.append(f"{f.relative_to(ROOT)}: broken link {link}")
            elif (ROOT / "docs").resolve() in target.parents:
                errs.append(f"{f.relative_to(ROOT)}: installed skill links to repo-only docs: {link}")
        for name in sorted(set(SCRIPT_RE.findall(f.read_text("utf-8"))) - PLACEHOLDER_PY - known_py()):
            if not name.startswith("test_"):
                errs.append(f"{f.relative_to(ROOT)}: mentions {name}, which no skill ships")
    for py in d.glob("scripts/*.py"):
        src = py.read_text("utf-8")
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            errs.append(f"{py.relative_to(ROOT)}: syntax error {e}")
            continue
        if py.name in {"_bpyx.py", "_proto.py"}:
            continue
        doc = ast.get_docstring(tree) or ""
        if "Usage" not in doc:
            errs.append(f"{py.relative_to(ROOT)}: docstring lacks 'Usage'")
        imports_bpy = any(isinstance(n, ast.Import) and any(a.name == "bpy" for a in n.names)
                          for n in tree.body)
        if imports_bpy and not any(
                isinstance(n, ast.FunctionDef) and n.name == "run" for n in tree.body):
            errs.append(f"{py.relative_to(ROOT)}: Blender script without run()")
    return n_tok


def check_metadata(errs, skills):
    """Keep manifest versions, advertised counts, and contributor catalogs aligned."""
    skill_count = len(skills)
    pkg = json.loads((ROOT / "package.json").read_text("utf-8"))
    version = pkg.get("version")
    for rel in (
        "plugin.json",
        "gemini-extension.json",
        ".claude-plugin/plugin.json",
        ".codex-plugin/plugin.json",
    ):
        path = ROOT / rel
        if not path.exists():
            continue
        found = json.loads(path.read_text("utf-8")).get("version")
        if found != version:
            errs.append(f"{rel}: version {found!r} != package.json {version!r}")
    for rel in ("README.md", ".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
        path = ROOT / rel
        if not path.exists():
            continue
        for n in re.findall(r"(\d+)\s+tested Blender skills", path.read_text("utf-8")):
            if int(n) != skill_count:
                errs.append(f"{rel}: says {n} tested Blender skills, found {skill_count}")

    # These hand-maintained views are the main discovery/routing points for contributors.
    # Catch an added/renamed skill that was not added to every catalog.
    expected = {d.name for d in skills}
    for rel in ("README.md", "AGENTS.md", "skills/blender-core/SKILL.md"):
        path = ROOT / rel
        text = path.read_text("utf-8")
        found = set(re.findall(r"`(blender-[a-z0-9-]+)`", text))
        found.update(re.findall(r"^\|\s*(blender-[a-z0-9-]+)\s*\|", text, re.M))
        found.update(re.findall(r"^name:\s*(blender-[a-z0-9-]+)\s*$", text, re.M))
        missing = sorted(expected - found)
        if missing:
            errs.append(f"{rel}: missing skills from catalog/routing: {', '.join(missing)}")


def check_script_test_references(errs, skills):
    """Require each operation script to be referenced by a test via skill_module()."""
    references = set()
    for test in sorted((ROOT / "tests").glob("test_*.py")):
        try:
            tree = ast.parse(test.read_text("utf-8"))
        except SyntaxError as e:
            errs.append(f"{test.relative_to(ROOT)}: syntax error {e}")
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "skill_module" and len(node.args) >= 2):
                continue
            skill_arg, script_arg = node.args[:2]
            if (isinstance(skill_arg, ast.Constant) and isinstance(skill_arg.value, str)
                    and isinstance(script_arg, ast.Constant) and isinstance(script_arg.value, str)):
                references.add((skill_arg.value, script_arg.value))

    for skill in skills:
        for script in sorted((skill / "scripts").glob("*.py")):
            if script.name in {"_bpyx.py", "_proto.py"}:
                continue
            try:
                tree = ast.parse(script.read_text("utf-8"))
            except SyntaxError:
                continue  # check_skill already reports the syntax error.
            has_run = any(isinstance(node, ast.FunctionDef) and node.name == "run"
                          for node in tree.body)
            key = (skill.name, script.stem)
            if has_run and key not in references:
                errs.append(f"{script.relative_to(ROOT)}: run() script has no direct test reference via skill_module()")


def main():
    errs, warns, rows = [], [], []
    skills = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    for d in skills:
        rows.append((d.name, check_skill(d, errs, warns)))
    check_metadata(errs, skills)
    check_script_test_references(errs, skills)
    shared = ROOT / "shared"
    for d in sorted((ROOT / "skills").glob("*/scripts")):
        if not (d / "_bpyx.py").exists():
            continue
        for name in ("_bpyx.py", "_proto.py"):
            copy = d / name
            if not copy.exists() or copy.read_bytes() != (shared / name).read_bytes():
                errs.append(f"{copy.relative_to(ROOT)}: out of sync (run tools/sync_shared.py)")
    total = sum(t or 0 for _, t in rows)
    print(f"{len(skills)} skills, SKILL.md bodies ~{total} tokens total")
    for n, t in rows:
        print(f"  {n:<32} ~{t} tok")
    for w in warns:
        print("WARN ", w)
    for e in errs:
        print("ERROR", e)
    fail = errs or ("--strict" in sys.argv and warns)
    print("FAIL" if fail else "OK")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
