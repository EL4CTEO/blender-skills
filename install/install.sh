#!/usr/bin/env bash
# Install blender-agent-skills for your AI agent(s).
#   ./install/install.sh [--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto]...
#                        [--scope user|project] [--project DIR] [--copy] [--uninstall] [--skills a,b]
# Defaults: --agent claude --agent agents  --scope user  (symlinks; --copy to copy)
# "agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
# "auto" detects the agent/environment (same rules as cli/blender-skills.js); falls back to agents.
# An explicit --scope wins; --project implies project scope only when --scope is absent.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AGENTS=() SCOPE=user PROJECT="$PWD" MODE=link UNINSTALL=0 ONLY="" SCOPE_SET=0 PROJECT_SET=0
fail() { printf '%s\n' "blender-skills: $*" >&2; exit 1; }
trim_token() {
  local t="$1"
  t="${t#"${t%%[![:space:]]*}"}"
  t="${t%"${t##*[![:space:]]}"}"
  printf '%s' "$t"
}
while [ $# -gt 0 ]; do
  case "$1" in
    --agent|--scope|--project|--skills)
      [[ -n "${2:-}" && "$2" != -* ]] || fail "$1 needs a value" ;;
  esac
  case "$1" in
    --agent) AGENTS+=("$2"); shift 2 ;;
    --scope)
      [[ "$2" == user || "$2" == project ]] || fail "unknown scope '$2'"
      SCOPE="$2"; SCOPE_SET=1; shift 2 ;;
    --project) PROJECT="$2"; PROJECT_SET=1; shift 2 ;;
    --copy) MODE=copy; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --skills) ONLY="${ONLY:+$ONLY,}$2"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) fail "unknown argument '$1'" ;;
  esac
done
if [ "$SCOPE_SET" -eq 0 ] && [ "$PROJECT_SET" -eq 1 ]; then SCOPE=project; fi
if [[ -n "${AGENTS[*]:-}" ]]; then
  SPLIT_AGENTS=()
  for agent in "${AGENTS[@]}"; do
    IFS=, read -r -a parts <<< "$agent"
    for part in "${parts[@]}"; do
      part="$(trim_token "$part")"
      [ -n "$part" ] && SPLIT_AGENTS+=("$part")
    done
  done
  [ ${#SPLIT_AGENTS[@]} -gt 0 ] || fail "--agent needs a value"
  AGENTS=("${SPLIT_AGENTS[@]}")
fi
[[ -n "${AGENTS[*]:-}" ]] || AGENTS=(claude agents)
for agent in "${AGENTS[@]}"; do
  case "$agent" in
    claude|agents|codex|opencode|gemini|copilot|cursor|all|auto) ;;
    *) fail "unknown agent '$agent'" ;;
  esac
done
[[ " ${AGENTS[*]} " == *" all "* ]] && AGENTS=(claude agents opencode gemini copilot cursor)
detect_agents() {  # $1 project root -> agent names, one per line (mirrors cli detectAgents)
  local root="$1" h="${HOME:-}" cfg out=()
  [ -n "$h" ] || [ -n "${XDG_CONFIG_HOME:-}" ] || return 1
  cfg="${XDG_CONFIG_HOME:-$h/.config}"
  if [ -n "${OPENCODE_SESSION_ID:-}${OPENCODE:-}${OPENCODE_CONFIG:-}" ] \
     || [ -e "$root/.opencode" ] || [ -e "$root/opencode.json" ] || [ -e "$root/opencode.jsonc" ] \
     || [ -e "$root/.opencode/opencode.json" ] || [ -e "$root/.opencode/opencode.jsonc" ] \
     || [ -e "$cfg/opencode" ]; then
    echo opencode; return
  fi
  if [ -n "${CLAUDECODE:-}${CLAUDE_CODE:-}${CLAUDE_CONFIG_DIR:-}" ] \
     || [ -e "$root/.claude" ] || [ -e "$root/CLAUDE.md" ] || [ -e "$h/.claude" ]; then out+=(claude); fi
  if [ -n "${CODEX_HOME:-}${CODEX_SESSION_ID:-}${CODEX_ENV:-}" ] \
     || [ -e "$root/.codex" ] || [ -e "$h/.codex" ]; then out+=(codex); fi
  if [ -n "${CURSOR_AGENT:-}${CURSOR_SESSION_ID:-}${CURSOR_HOME:-}" ] \
     || [ -e "$root/.cursor" ] || [ -e "$h/.cursor" ]; then out+=(cursor); fi
  if [ -n "${GEMINI_CLI:-}${GEMINI_SESSION_ID:-}${GEMINI_HOME:-}" ] \
     || [ -e "$root/.gemini" ] || [ -e "$h/.gemini" ]; then out+=(gemini); fi
  if [ -n "${COPILOT_HOME:-}${GITHUB_COPILOT_SESSION:-}" ] \
     || [ -e "$root/.github/skills" ] || [ -e "$h/.copilot" ]; then out+=(copilot); fi
  if [ -e "$root/.agents" ] || [ -e "$h/.agents" ]; then out+=(agents); fi
  [ ${#out[@]} -eq 0 ] && out=(agents)
  printf '%s\n' "${out[@]}"
}
if [[ " ${AGENTS[*]} " == *" auto "* ]]; then
  # Match cli/blender-skills.js: explicit agents first (in order), detected appended.
  detected_text="$(detect_agents "$PROJECT")" || fail "could not detect agent (is HOME set?)"
  [ -n "$detected_text" ] || fail "could not detect agent"
  EXPANDED=()
  for a in "${AGENTS[@]}"; do
    [[ "$a" == auto ]] || EXPANDED+=("$a")
  done
  while IFS= read -r d; do [ -n "$d" ] && EXPANDED+=("$d"); done <<< "$detected_text"
  AGENTS=("${EXPANDED[@]}")
fi
aliases="$ROOT/skills/blender-core/scripts/skill_aliases.txt"
names=()
for s in "$ROOT"/skills/*/; do
  if [[ -f "$s/SKILL.md" ]]; then names+=("$(basename "$s")"); fi
done
while read -r old current; do
  [[ "$old" =~ ^blender-[a-z0-9-]+$ && "$current" =~ ^blender-[a-z0-9-]+$ ]] || fail "invalid skill alias"
  if [[ $UNINSTALL -eq 1 ]]; then names+=("$old"); fi
done < "$aliases"
if [[ -n "$ONLY" ]]; then
  IFS=, read -r -a selected <<< "$ONLY"
  [[ -n "${selected[*]:-}" ]] || fail "--skills needs at least one skill name"
  ONLY=""
  for name in "${selected[@]}"; do
    name="$(trim_token "$name")"
    [ -n "$name" ] || continue
    if [[ $UNINSTALL -eq 0 ]]; then
      while read -r old current; do
        if [[ "$name" == "$old" ]]; then name="$current"; break; fi
      done < "$aliases"
    fi
    [[ "$name" =~ ^blender-[a-z0-9-]+$ && " ${names[*]} " == *" $name "* ]] || fail "unknown skill '$name'"
    ONLY="${ONLY:+$ONLY,}$name"
  done
  [ -n "$ONLY" ] || fail "--skills needs at least one skill name"
fi

if [ "$SCOPE" = user ] && [ -z "${HOME:-}" ]; then
  fail "HOME is not set (needed for user scope)"
fi

target() {  # $1 agent -> skills dir
  local u="${HOME:-}" p="$PROJECT"
  case "$1:$SCOPE" in
    claude:user) echo "${CLAUDE_CONFIG_DIR:-$u/.claude}/skills" ;; claude:project) echo "$p/.claude/skills" ;;
    agents:user|codex:user) echo "$u/.agents/skills" ;; agents:project|codex:project) echo "$p/.agents/skills" ;;
    opencode:user) echo "${XDG_CONFIG_HOME:-$u/.config}/opencode/skills" ;; opencode:project) echo "$p/.opencode/skills" ;;
    gemini:user) echo "$u/.gemini/skills" ;;      gemini:project) echo "$p/.gemini/skills" ;;
    copilot:user) echo "$u/.copilot/skills" ;;    copilot:project) echo "$p/.github/skills" ;;
    cursor:user) echo "$u/.cursor/skills" ;;      cursor:project) echo "$p/.cursor/skills" ;;
    *) fail "unknown agent '$1'" ;;
  esac
}

SEEN=" "
for a in "${AGENTS[@]}"; do
  display="$a"
  [[ "$a" != codex ]] || a=agents
  [[ "$SEEN" != *" $a "* ]] || continue
  SEEN="$SEEN$a "
  dst="$(target "$a")"; n=0
  if [[ "$dst" -ef "$ROOT/skills" ]]; then  # linked to this checkout: rm would delete the source
    echo "$dst is this checkout's own skills folder. Left unchanged ($display)" >&2
    continue
  fi
  if [ $UNINSTALL -eq 0 ]; then
    mkdir -p -- "$dst"
    while read -r old current; do
      if [[ -f "$dst/$old/SKILL.md" && ( -z "$ONLY" || ",$ONLY," == *",$current,"* ) ]]; then
        echo "$old is now in $current. Review the old copy before using --uninstall --skills $old." >&2
      fi
    done < "$aliases"
  fi
  for name in "${names[@]}"; do
    s="$ROOT/skills/$name"
    [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue
    if [ $UNINSTALL -eq 1 ] && [[ ! -e "$dst/$name" && ! -L "$dst/$name" ]]; then continue; fi
    rm -rf -- "${dst:?}/$name"
    if [ $UNINSTALL -eq 0 ]; then
      if [ $MODE = link ]; then
        ln -s -- "${s%/}" "$dst/$name"
      else
        cp -R -- "${s%/}" "$dst/$name"
        find "$dst/$name" -type d -name __pycache__ -prune -exec rm -rf -- {} +
        find "$dst/$name" -type f -name '*.pyc' -delete
      fi
    fi
    n=$((n+1))
  done
  echo "$([ $UNINSTALL -eq 1 ] && echo removed || echo installed) $n skills -> $dst ($display)"
done
