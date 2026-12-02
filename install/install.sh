#!/usr/bin/env bash
# Install blender-agent-skills for your AI agent(s).
#   ./install/install.sh [--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto]...
#                        [--scope user|project] [--project DIR] [--copy] [--uninstall] [--skills a,b]
# Defaults: --agent claude --agent agents  --scope user  (symlinks; --copy to copy)
# "agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
# "auto" detects OpenCode/Claude/Codex/Cursor/Gemini/Copilot from env/project dirs; falls back to agents.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=install/agents.sh
source "$ROOT/install/agents.sh"
AGENTS=() SCOPE=user PROJECT="$PWD" MODE=link UNINSTALL=0 ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --agent) AGENTS+=("$2"); shift 2 ;;
    --scope) SCOPE="$2"; shift 2 ;;
    --project) mkdir -p "$2"; PROJECT="$(cd "$2" && pwd)"; SCOPE=project; shift 2 ;;
    --copy) MODE=copy; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --skills) ONLY="$2"; shift 2 ;;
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

SEEN="|"
for a in "${EXPANDED[@]}"; do
  rel="$(agent_rel "$a" "$SCOPE")" || { echo "unknown agent $a" >&2; exit 1; }
  base="$HOME"; [ "$SCOPE" = project ] && base="$PROJECT"
  dst="$base/$rel"
  case "$SEEN" in *"|$dst|"*) continue ;; esac
  SEEN="$SEEN$dst|"
  mkdir -p "$dst"; n=0
  for s in "$ROOT"/skills/*/; do
    name="$(basename "$s")"
    [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue
    rm -rf "${dst:?}/$name"
    if [ $UNINSTALL -eq 0 ]; then
      if [ $MODE = link ]; then ln -s "${s%/}" "$dst/$name"; else cp -R "${s%/}" "$dst/$name"; fi
    fi
    n=$((n+1))
  done
  echo "$([ $UNINSTALL -eq 1 ] && echo removed || echo installed) $n skills -> $dst ($a)"
done
