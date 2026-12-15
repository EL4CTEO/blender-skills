"""Hermes Agent adapter for Blender Agent Skills (https://github.com/EL4CTEO/blender-skills).

The repo ships first-class manifests for Claude Code (``.claude-plugin/``), Codex
(``.codex-plugin/``), and an npm installer for Gemini CLI, Copilot, Cursor and
OpenCode. This folder is the Hermes equivalent:

  * registers every ``skills/<name>/SKILL.md`` with Hermes' native skill loader, so
    each skill is addressable as ``blender-agent-skills:<name>`` and its scripts and
    references are readable through
    ``skill_view(name="blender-agent-skills:blender-core", file_path="scripts/run_in_blender.py")``;
  * registers the repo's "start at blender-core, work on a saved file, inspect the
    JSON result" routing rule (``AGENTS.md``) as a system prompt section, so a session
    that touches Blender opens the right skill before acting.

Install (Windows): junction ``%LOCALAPPDATA%\\hermes\\plugins\\blender-skills`` at the
repo root, then ``hermes plugins enable blender-skills/.hermes-plugin``. On macOS or
Linux symlink ``~/.hermes/plugins/blender-skills`` at the repo root and enable the
same key.
"""

from __future__ import annotations

import re
from pathlib import Path

NUDGE_SECTION_ID = "blender-agent-skills"
#: The skill every Blender task starts from; registered like the rest.
ENTRY_SKILL = "blender-core"

DEFAULT_NUDGE = (
    "For any Blender work (modeling, UVs, materials, baking, rigging, animation, shots, "
    "rendering, export QA) load the blender-core skill first: "
    'skill_view("blender-agent-skills:blender-core") routes to the 32 blender-agent-skills '
    "specialists. Work on a saved .blend with the headless runner "
    "`python skills/blender-core/scripts/run_in_blender.py --list` and "
    "`--tool NAME -- --help`; read the JSON result (ok = ran, pass = accepted, "
    "--require-pass enforces it). Never reset a user's live Blender session to get a "
    "clean context."
)
#: The sentence above mirrors the "Working in Blender" rules in AGENTS.md (and the repo's
#: CLAUDE.md pointer to it); rewrite both together if that routing advice changes.

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.DOTALL)
_KEY_RE = re.compile(r"^(\s*)([A-Za-z0-9_.-]+)\s*:\s*(.*)$")


def _plugin_dir() -> Path:
    """The .hermes-plugin directory this module lives in."""
    return Path(__file__).resolve().parent


def _skills_root() -> Path:
    """The repo's skills/ directory, beside .hermes-plugin/."""
    return _plugin_dir().parent / "skills"


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1].strip()
    return value


def _parse_frontmatter(text: str) -> dict:
    """Parse the small YAML subset a SKILL.md frontmatter uses: scalars, one nested
    mapping level (``metadata:``), quoted strings and ``|`` / ``>`` block scalars.

    Deliberately dependency-free: the plugin must register even in a Hermes install
    where no YAML library is importable from plugin code.
    """
    match = _FRONTMATTER_RE.match(text.lstrip("\ufeff"))
    if not match:
        return {}
    data: dict = {}
    stack: list[tuple[int, dict]] = [(-1, data)]
    lines = match.group(1).splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key_match = _KEY_RE.match(line)
        if not key_match:
            continue
        indent = len(key_match.group(1).expandtabs())
        key = key_match.group(2)
        raw = key_match.group(3).strip()
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if raw in ("|", ">"):
            block: list[str] = []
            while index < len(lines) and (not lines[index].strip() or len(lines[index]) - len(lines[index].lstrip()) > indent):
                block.append(lines[index].strip())
                index += 1
            parent[key] = ("\n" if raw == "|" else " ").join(part for part in block if part).strip()
            continue
        if not raw:
            child: dict = {}
            parent[key] = child
            stack.append((indent, child))
            continue
        parent[key] = _unquote(raw)
    return data


def _read_skill(skill_md: Path) -> tuple[str, dict]:
    """``(description, frontmatter)`` for one SKILL.md; empty description on failure."""
    try:
        text = skill_md.read_text(encoding="utf-8-sig")
    except OSError:
        return "", {}
    frontmatter = _parse_frontmatter(text)
    return str(frontmatter.get("description") or "").strip(), frontmatter


def _nudge_text() -> str:
    """The routing rule registered as this plugin's system prompt section."""
    return DEFAULT_NUDGE


def register(ctx) -> None:
    skills_root = _skills_root()
    if not skills_root.is_dir():
        raise RuntimeError(
            "blender-agent-skills plugin: cannot find %s — install (or link) the plugin at "
            "the repo root so skills/ sits beside .hermes-plugin/" % skills_root
        )
    registered: list[str] = []
    for skill_md in sorted(skills_root.glob("*/SKILL.md")):
        name = skill_md.parent.name
        description, frontmatter = _read_skill(skill_md)
        ctx.register_skill(name, skill_md, description=description, frontmatter=frontmatter)
        registered.append(name)
    if not registered:
        raise RuntimeError(
            "blender-agent-skills plugin: no skills/*/SKILL.md found under %s" % skills_root
        )
    if ENTRY_SKILL not in registered:
        raise RuntimeError(
            "blender-agent-skills plugin: the %r entry skill is missing from %s"
            % (ENTRY_SKILL, skills_root)
        )
    ctx.register_system_prompt_section(NUDGE_SECTION_ID, _nudge_text(), max_chars=900)
