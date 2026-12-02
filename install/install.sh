#!/usr/bin/env bash
# Install blender-agent-skills for your AI agent(s).
#   ./install/install.sh [--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto]...
#                        [--scope user|project] [--project DIR] [--copy] [--uninstall] [--skills a,b]
#   curl -fsSL https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.sh | bash -s -- --agent codex
# Defaults: --agent claude --agent agents  --scope user  (symlinks; --copy to copy)
# "agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
# "auto" detects OpenCode/Claude/Codex/Cursor/Gemini/Copilot from env/project dirs; falls back to agents.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ ! -d "$ROOT/skills" ] || [ ! -f "$ROOT/agents.json" ]; then
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL https://github.com/EL4CTEO/blender-skills/archive/refs/heads/main.tar.gz \
    | tar -xz --strip-components=1 -C "$tmp"
  # The checkout is temporary, so always copy its skills before removing it.
  # Do not exec: the EXIT trap must remove the temporary checkout afterwards.
  "$tmp/install/install.sh" --copy "$@"
  exit $?
fi
# shellcheck source=install/agents.sh
source "$ROOT/install/agents.sh"
is_managed_target() {
  local target="$1" source="$2"
  if [ -L "$target" ] && [ "$(readlink "$target")" = "$source" ]; then return 0; fi
  if [ -f "$target/.blender-agent-skills-managed" ] \
     && [ "$(cat "$target/.blender-agent-skills-managed")" = "@el4cteo/blender-skills" ]; then return 0; fi
  # Adopt legacy copies from pre-marker installers only when byte-for-byte identical.
  [ -d "$target" ] && [ ! -L "$target" ] \
    && diff -qr -x '.blender-agent-skills-managed' -x '__pycache__' -x '*.pyc' "$source" "$target" >/dev/null 2>&1
}
AGENTS=() SCOPE=user PROJECT="$PWD" MODE=link UNINSTALL=0 ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --agent|--scope|--project|--skills)
      option="$1"
      if [ $# -lt 2 ] || [ -z "$2" ] || [[ "$2" == --* ]]; then
        echo "missing value for $option" >&2
        exit 2
      fi
      case "$option" in
        --agent) AGENTS+=("$2") ;;
        --scope) SCOPE="$2" ;;
        --project) PROJECT="$2"; SCOPE=project ;;
        --skills) ONLY="$2" ;;
      esac
      shift 2 ;;
    --copy) MODE=copy; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown arg $1"; exit 1 ;;
  esac
done
[ ${#AGENTS[@]} -eq 0 ] && AGENTS=("${AGENTS_DEFAULT[@]}")

detect_agents() {  # $1 project root -> agent names, one per line
  local root="$1" h="$HOME" cfg out=()
  cfg="${XDG_CONFIG_HOME:-$h/.config}"
  if [ -n "${OPENCODE_SESSION_ID:-}${OPENCODE:-}${OPENCODE_CONFIG:-}" ] \
     || [ -d "$root/.opencode" ] || [ -f "$root/opencode.json" ] || [ -f "$root/opencode.jsonc" ] \
     || [ -d "$cfg/opencode" ]; then
    echo opencode; return
  fi
  if [ -n "${CLAUDECODE:-}${CLAUDE_CODE:-}${CLAUDE_CONFIG_DIR:-}" ] \
     || [ -d "$root/.claude" ] || [ -f "$root/CLAUDE.md" ] || [ -d "$h/.claude" ]; then out+=(claude); fi
  if [ -n "${CODEX_HOME:-}${CODEX_SESSION_ID:-}${CODEX_ENV:-}" ] \
     || [ -d "$root/.codex" ] || [ -d "$h/.codex" ]; then out+=(codex); fi
  if [ -n "${CURSOR_AGENT:-}${CURSOR_SESSION_ID:-}${CURSOR_HOME:-}" ] \
     || [ -d "$root/.cursor" ] || [ -d "$h/.cursor" ]; then out+=(cursor); fi
  if [ -n "${GEMINI_CLI:-}${GEMINI_SESSION_ID:-}${GEMINI_HOME:-}" ] \
     || [ -d "$root/.gemini" ] || [ -d "$h/.gemini" ]; then out+=(gemini); fi
  if [ -n "${COPILOT_HOME:-}${GITHUB_COPILOT_SESSION:-}" ] \
     || [ -d "$root/.github/skills" ] || [ -d "$h/.copilot" ]; then out+=(copilot); fi
  if [ -d "$root/.agents" ] || [ -d "$h/.agents" ]; then out+=(agents); fi
  [ ${#out[@]} -eq 0 ] && out=(agents)
  printf '%s\n' "${out[@]}"
}

EXPANDED=()
for a in "${AGENTS[@]}"; do
  case "$a" in
    all) EXPANDED+=("${AGENTS_ALL[@]}") ;;
    auto) while IFS= read -r d; do [ -n "$d" ] && EXPANDED+=("$d"); done < <(detect_agents "$PROJECT") ;;
    *) EXPANDED+=("$a") ;;
  esac
done

for a in "${EXPANDED[@]}"; do
  agent_rel "$a" "$SCOPE" >/dev/null || {
    if [ "$a" = opencodde ]; then
      echo "unknown agent '$a'; did you mean 'opencode'?" >&2
    else
      echo "unknown agent '$a'. Supported agents: ${AGENTS_KNOWN[*]} (or all, auto)." >&2
    fi
    exit 1
  }
done
if [ -n "$ONLY" ]; then
  found=0
  IFS=',' read -r -a requested_skills <<< "$ONLY"
  for requested in "${requested_skills[@]}"; do
    [ -n "$requested" ] || { echo "empty skill name in --skills" >&2; exit 2; }
    match=0
    for s in "$ROOT"/skills/*/; do
      [ "$(basename "$s")" = "$requested" ] && match=1 && found=1
    done
    [ "$match" -eq 1 ] || { echo "unknown skill '$requested'" >&2; exit 1; }
  done
fi
if [ "$SCOPE" = project ]; then
  mkdir -p "$PROJECT"
  PROJECT="$(cd "$PROJECT" && pwd)"
fi

# Preflight every selected agent destination before changing any of them.
PREFLIGHT_SEEN="|"
for a in "${EXPANDED[@]}"; do
  rel="$(agent_rel "$a" "$SCOPE")"
  base="$HOME"; [ "$SCOPE" = project ] && base="$PROJECT"
  dst="$base/$rel"
  case "$PREFLIGHT_SEEN" in *"|$dst|"*) continue ;; esac
  PREFLIGHT_SEEN="$PREFLIGHT_SEEN$dst|"
  for s in "$ROOT"/skills/*/; do
    name="$(basename "$s")"
    [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue
    target="$dst/$name"
    if [ -e "$target" ] || [ -L "$target" ]; then
      if ! is_managed_target "$target" "${s%/}"; then
        echo "refusing to replace unowned target: $target (move it or back it up first)" >&2
        exit 1
      fi
    fi
  done
done

SEEN="|"
for a in "${EXPANDED[@]}"; do
  rel="$(agent_rel "$a" "$SCOPE")" || {
    if [ "$a" = opencodde ]; then
      echo "unknown agent '$a'; did you mean 'opencode'?" >&2
    else
      echo "unknown agent '$a'. Supported agents: ${AGENTS_KNOWN[*]} (or all, auto)." >&2
    fi
    exit 1
  }
  base="$HOME"; [ "$SCOPE" = project ] && base="$PROJECT"
  dst="$base/$rel"
  case "$SEEN" in *"|$dst|"*) continue ;; esac
  SEEN="$SEEN$dst|"
  mkdir -p "$dst"; n=0
  for s in "$ROOT"/skills/*/; do
    name="$(basename "$s")"
    [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue
    target="$dst/$name"
    if [ -e "$target" ] || [ -L "$target" ]; then
      if ! is_managed_target "$target" "${s%/}"; then
        echo "refusing to replace unowned target: $target (move it or back it up first)" >&2
        exit 1
      fi
      rm -rf "${target:?}"
    fi
    if [ $UNINSTALL -eq 0 ]; then
      if [ $MODE = link ]; then
        ln -s "${s%/}" "$target"
      else
        cp -R "${s%/}" "$target"
        printf '%s\n' '@el4cteo/blender-skills' > "$target/.blender-agent-skills-managed"
      fi
    fi
    n=$((n+1))
  done
  echo "$([ $UNINSTALL -eq 1 ] && echo removed || echo installed) $n skills -> $dst ($a)"
done
