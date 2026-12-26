#!/usr/bin/env python3
"""Lint skills against the Agent Skills spec + this repo's token budgets.

Checks: frontmatter (name/description rules, name == dir), SKILL.md <= 500 lines and
token budget, relative links and mentioned *.py scripts resolve, scripts compile, Blender scripts expose run()
and a Usage docstring, _bpyx copies in sync.
Usage: python tools/validate_skills.py [--strict]   (--strict: warnings fail too)
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DESC_TARGET, DESC_MAX = 400, 1024
TOK_WARN, TOK_MAX, LINES_MAX = 2500, 5000, 500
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


def check_interface(d, errs):
    """Validate the three quoted strings produced by the skill creator without a YAML dependency."""
    path = d / "agents" / "openai.yaml"
    if not path.is_file():
        errs.append(f"{d.name}: missing agents/openai.yaml")
        return
    content = path.read_text("utf-8")
    values = {}
    for key in ("display_name", "short_description", "default_prompt"):
        match = re.search(rf"^  {key}: (.+)$", content, re.M)
        try:
            values[key] = json.loads(match[1]) if match else None
        except ValueError:
            values[key] = None
        if not isinstance(values[key], str) or not values[key].strip():
            errs.append(f"{d.name}: expected a quoted interface.{key}")
            return
    if not 25 <= len(values["short_description"]) <= 64:
        errs.append(f"{d.name}: short_description must have 25–64 characters")
    if f"${d.name}" not in values["default_prompt"].split():
        errs.append(f"{d.name}: default_prompt must invoke this skill by name")


def check_catalog(skills, errs):
    """Protect agent routing and package counts when a skill or executable is added."""
    docs = {name: (ROOT / name).read_text("utf-8") for name in
            ("README.md", "AGENTS.md", "skills/blender-core/SKILL.md")}
    tools = {}
    names = {skill.name for skill in skills}
    aliases = set()
    for row in (ROOT / "skills/blender-core/scripts/skill_aliases.txt").read_text("utf-8").splitlines():
        match = re.fullmatch(r"(blender-[a-z0-9-]+) (blender-[a-z0-9-]+)", row)
        if not match or match[1] in names or match[1] in aliases or match[2] not in names:
            errs.append(f"invalid or duplicate skill alias: {row}")
        else:
            aliases.add(match[1])
    if "AGENTS.md#skills" not in docs["README.md"]:
        errs.append("README.md: link the skill catalog in AGENTS.md#skills")
    for d in skills:
        for doc, content in docs.items():
            if doc == "README.md":
                continue  # The README links to the maintained catalog.
            if f"`{d.name}`" not in content and f"name: {d.name}\n" not in content:
                errs.append(f"{doc}: missing skill {d.name}")
        for script in (d / "scripts").glob("*.py"):
            if script.name.startswith("_") or script.stem == "run_in_blender":
                continue
            if f"`{script.stem}`" not in docs["skills/blender-core/SKILL.md"]:
                errs.append(f"blender-core: missing route for {script.stem}")
            if script.stem == "track_camera":
                continue  # live Clip Editor only
            if script.stem in tools:
                errs.append(f"duplicate tool name: {script.stem}")
            tools[script.stem] = d.name
    package, codex, claude = (json.loads((ROOT / path).read_text("utf-8")) for path in
                              ("package.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"))
    hermes, _ = frontmatter("---\n" + (ROOT / ".hermes-plugin/plugin.yaml").read_text("utf-8") + "\n---\n")
    if len({m.get("version") for m in (package, codex, claude, hermes)}) != 1:
        errs.append("codex, claude, hermes and npm versions differ")
    if len({m.get("name") for m in (codex, claude, hermes)}) != 1:
        errs.append("codex, claude and hermes plugin names differ")
    for d in skills:
        entry = d / "SKILL.md"
        if entry.is_file():
            header = entry.read_text("utf-8").split("\n---\n", 1)[0]
            if f'  version: "{package["version"]}"' not in header.splitlines():
                errs.append(f"{d.name}: metadata.version differs from package.json")
    for name, description in (("package.json", package["description"]), ("README.md", docs["README.md"]),
                              (".hermes-plugin/plugin.yaml", hermes.get("description", ""))):
        if not re.search(rf"\b{len(skills)} (?:Blender )?skills\b", description):
            errs.append(f"{name}: skill count is stale")
        if not re.search(rf"\b{len(tools)} headless tools\b", description):
            errs.append(f"{name}: headless tool count is stale")
    print(f"{len(tools)} unique headless tools")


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
    check_interface(d, errs)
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
            elif d.resolve() not in target.parents:
                errs.append(f"{f.relative_to(ROOT)}: link escapes the skill dir {link} "
                            "(skills must install standalone)")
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
        if imports_bpy and not (d / "scripts" / "_bpyx.py").is_file():
            errs.append(f"{d.name}: missing the standalone helper (run tools/sync_shared.py)")
        if imports_bpy and not any(
                isinstance(n, ast.FunctionDef) and n.name == "run" for n in tree.body):
            errs.append(f"{py.relative_to(ROOT)}: Blender script without run()")
    return n_tok


def check_mark_parity(errs):
    """The @@JSON@@ marker is defined in shared/_bpyx.py and run_in_blender.py; keep them equal."""
    def mark_of(path):
        try:
            tree = ast.parse(path.read_text("utf-8"))
        except (OSError, SyntaxError):
            return None
        for node in tree.body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "MARK"
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                return node.value.value
        return None

    shared = mark_of(ROOT / "shared" / "_bpyx.py")
    runner = mark_of(ROOT / "skills" / "blender-core" / "scripts" / "run_in_blender.py")
    if shared is None or runner is None or shared != runner:
        errs.append(f"@@JSON@@ marker mismatch: shared/_bpyx.py={shared!r} run_in_blender.py={runner!r}")


def main():
    errs, warns, rows = [], [], []
    # Git leaves __pycache__ behind when a skill is renamed. Only real content makes a skill folder.
    skills = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir()
                    and any(f.is_file() and "__pycache__" not in f.parts for f in p.rglob("*")))
    for d in skills:
        rows.append((d.name, check_skill(d, errs, warns)))
    check_catalog(skills, errs)
    check_mark_parity(errs)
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
