#!/usr/bin/env python3
"""Lint skills against the Agent Skills spec + this repo's token budgets.

Checks: frontmatter (name/description rules, name == dir), SKILL.md <= 500 lines and
token budget, relative links and mentioned *.py scripts resolve, scripts compile, Blender scripts expose run()
and a Usage docstring, _bpyx copies in sync, plus the runtime contract lints L1-L3:
L1 no MCP tool names the Blender Lab blender-mcp server does not expose (every non-binary file under skills/),
L2 the "## Execute" section of blender-core states the steps MCP first -> CLI fallback -> stop and ask, in that
order, and names blender-mcp + execute_blender_code,
L3 no runtime installs under skills/ (pip/pipx install, apt/apt-get install|update|upgrade, curl/wget invocations
with a flag, variable, quoted or URL/path argument) unless the line carries HOST-SETUP-ONLY.
Usage: python3 tools/validate_skills.py [--strict]   (--strict: warnings fail too)
"""
import ast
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
FORBIDDEN_TOOLS = (
    ("look(", re.compile(r"\blook\s*\(")),
    ("`look`", re.compile(r"`look`")),
    ("search_assets", re.compile(r"\bsearch_assets\b")),
    ("import_asset", re.compile(r"\bimport_asset\b")),
    ("generate_3d", re.compile(r"\bgenerate_3d\b")),
    ("world_bounding_box", re.compile(r"\bworld_bounding_box\b")),
)
CORE_SECTION = "Execute"
CORE_ORDER = ("mcp first", "cli fallback", "stop and ask")
CORE_TOOLS = ("blender-mcp", "execute_blender_code")
INSTALL_RE = re.compile(r"\bpip(?:3|x)?\s+install"
                        r"|\bapt(?:-get)?\s+(?:install|update|upgrade)"
                        r"|(?<![\w-])(?:curl|wget)\s+"
                        r"(?:-|[\"'$]|\S+://|\S+/\S*|\S+\.(?:sh|tar|zip|gz|xz|tgz|whl|deb|rpm))")
HOST_SETUP_MARK = "HOST-SETUP-ONLY"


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
            if not (f.parent / link).resolve().exists():
                errs.append(f"{f.relative_to(ROOT)}: broken link {link}")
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
        if py.name == "_bpyx.py":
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


def skill_files():
    """Every non-binary file under skills/ (pyc and other binary assets are skipped), with its text."""
    for p in sorted((ROOT / "skills").rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        data = p.read_bytes()
        if b"\x00" in data:
            continue
        yield p, data.decode("utf-8", errors="ignore")


def section(text, title):
    """Lowercased body of a '## <title>' section, or '' when the section is missing."""
    m = re.search(rf"^##\s+{re.escape(title)}\s*$", text, re.MULTILINE)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(r"^##\s", rest, re.MULTILINE)
    return (rest[:nxt.start()] if nxt else rest).lower()


def check_contract(errs):
    """L1 forbidden MCP tool names, L2 blender-core runtime order, L3 no runtime installs."""
    for p, text in skill_files():
        rel = p.relative_to(ROOT)
        for n, line in enumerate(text.splitlines(), 1):
            for label, rx in FORBIDDEN_TOOLS:
                if rx.search(line):
                    errs.append(f"L1 {rel}:{n}: forbidden MCP tool name {label!r} "
                                "(the Blender Lab blender-mcp server does not expose it)")
            if INSTALL_RE.search(line) and HOST_SETUP_MARK not in line:
                errs.append(f"L3 {rel}:{n}: install/download command without the {HOST_SETUP_MARK} marker")
    core = ROOT / "skills" / "blender-core" / "SKILL.md"
    if not core.exists():
        errs.append("L2 skills/blender-core/SKILL.md: file missing")
        return
    sec = section(core.read_text("utf-8"), CORE_SECTION)
    if not sec:
        errs.append(f"L2 skills/blender-core/SKILL.md: no '## {CORE_SECTION}' section")
        return
    prev, prev_step = -1, ""
    for step in CORE_ORDER:
        i = sec.find(step)
        if i < 0:
            errs.append(f"L2 skills/blender-core/SKILL.md: '## {CORE_SECTION}' lacks the {step!r} step")
        elif i < prev:
            errs.append(f"L2 skills/blender-core/SKILL.md: {step!r} must come after {prev_step!r}")
        else:
            prev, prev_step = i, step
    for tool in CORE_TOOLS:
        if tool not in sec:
            errs.append(f"L2 skills/blender-core/SKILL.md: '## {CORE_SECTION}' does not name {tool!r}")


def main():
    errs, warns, rows = [], [], []
    skills = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    for d in skills:
        rows.append((d.name, check_skill(d, errs, warns)))
    check_contract(errs)
    shared = (ROOT / "shared" / "_bpyx.py").read_bytes()
    for c in (ROOT / "skills").glob("*/scripts/_bpyx.py"):
        if c.read_bytes() != shared:
            errs.append(f"{c.relative_to(ROOT)}: out of sync (run tools/sync_shared.py)")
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
