<#
Install blender-agent-skills for your AI agent(s) on Windows.
  .\install\install.ps1 [-Agent claude,agents,codex,opencode,gemini,copilot,cursor,all,auto]
                        [-Scope user|project] [-Project DIR] [-Link] [-Uninstall] [-Skills a,b]
Defaults: -Agent claude,agents  -Scope user  (copies; -Link makes junctions, no admin needed)
"agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
"auto" detects the agent/environment (same rules as cli/blender-skills.js); falls back to agents.
An explicit -Scope wins; -Project implies project scope only when -Scope is absent.
#>
param(
    [string[]]$Agent = @("claude", "agents"),
    [ValidateSet("user", "project")][string]$Scope = "user",
    [string]$Project = (Get-Location).Path,
    [switch]$Link,
    [switch]$Uninstall,
    [string[]]$Skills = @()
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if ($PSBoundParameters.ContainsKey("Project") -and -not $PSBoundParameters.ContainsKey("Scope")) { $Scope = "project" }
$Agent = @($Agent -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
if (-not $Agent.Count) { throw "--agent needs a value" }
foreach ($a in $Agent) {
    if ($a -notin @("claude", "agents", "codex", "opencode", "gemini", "copilot", "cursor", "all", "auto")) { throw "unknown agent '$a'" }
}
if ($Agent -contains "all") { $Agent = @("claude", "agents", "opencode", "gemini", "copilot", "cursor") }
function Get-DetectedAgents([string]$root) {
    # Mirrors detectAgents in cli/blender-skills.js (env + project/home markers).
    $xdg = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME ".config" }
    if ($env:OPENCODE_SESSION_ID -or $env:OPENCODE -or $env:OPENCODE_CONFIG -or
        (Test-Path -LiteralPath (Join-Path $root ".opencode")) -or
        (Test-Path -LiteralPath (Join-Path $root "opencode.json")) -or
        (Test-Path -LiteralPath (Join-Path $root "opencode.jsonc")) -or
        (Test-Path -LiteralPath (Join-Path $root ".opencode/opencode.json")) -or
        (Test-Path -LiteralPath (Join-Path $root ".opencode/opencode.jsonc")) -or
        (Test-Path -LiteralPath (Join-Path $xdg "opencode"))) { return @("opencode") }
    $found = @()
    if ($env:CLAUDECODE -or $env:CLAUDE_CODE -or $env:CLAUDE_CONFIG_DIR -or
        (Test-Path -LiteralPath (Join-Path $root ".claude")) -or
        (Test-Path -LiteralPath (Join-Path $root "CLAUDE.md")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".claude"))) { $found += "claude" }
    if ($env:CODEX_HOME -or $env:CODEX_SESSION_ID -or $env:CODEX_ENV -or
        (Test-Path -LiteralPath (Join-Path $root ".codex")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".codex"))) { $found += "codex" }
    if ($env:CURSOR_AGENT -or $env:CURSOR_SESSION_ID -or $env:CURSOR_HOME -or
        (Test-Path -LiteralPath (Join-Path $root ".cursor")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".cursor"))) { $found += "cursor" }
    if ($env:GEMINI_CLI -or $env:GEMINI_SESSION_ID -or $env:GEMINI_HOME -or
        (Test-Path -LiteralPath (Join-Path $root ".gemini")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".gemini"))) { $found += "gemini" }
    if ($env:COPILOT_HOME -or $env:GITHUB_COPILOT_SESSION -or
        (Test-Path -LiteralPath (Join-Path $root ".github/skills")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".copilot"))) { $found += "copilot" }
    if ((Test-Path -LiteralPath (Join-Path $root ".agents")) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".agents"))) { $found += "agents" }
    if (-not $found.Count) { return @("agents") }
    return $found
}
if ($Agent -contains "auto") {
    $Agent = @(@($Agent | Where-Object { $_ -ne "auto" }) + @(Get-DetectedAgents $Project) |
        Select-Object -Unique)
}
$Skills = @($Skills -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
# An empty selection must not fall through to "all skills", least of all with -Uninstall.
if ($PSBoundParameters.ContainsKey("Skills") -and -not $Skills.Count) { throw "--skills needs at least one skill name" }
$aliasesByName = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $Root "skills/blender-core/scripts/skill_aliases.txt")) {
    if ($line -notmatch '^(blender-[a-z0-9-]+) (blender-[a-z0-9-]+)$') { throw "Invalid skill alias" }
    $aliasesByName[$Matches[1]] = $Matches[2]
}
$selected = @(Get-ChildItem -Directory -LiteralPath (Join-Path $Root "skills") | Where-Object {
    Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf
})
if ($Uninstall) {
    foreach ($oldName in $aliasesByName.Keys) {
        $selected += [pscustomobject]@{Name = $oldName}
    }
} else {
    $Skills = @($Skills | ForEach-Object { if ($aliasesByName.ContainsKey($_)) { $aliasesByName[$_] } else { $_ } })
}
foreach ($name in $Skills) {
    if ($selected.Name -notcontains $name) { throw "unknown skill '$name'" }
}
if ($Skills.Count) { $selected = @($selected | Where-Object { $Skills -contains $_.Name }) }

function Get-Target([string]$a) {
    $u = $HOME; $p = $Project
    $claude = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { "$u\.claude" }
    $xdg = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { "$u\.config" }
    $map = @{
        "claude:user" = "$claude\skills";               "claude:project" = "$p\.claude\skills"
        "agents:user" = "$u\.agents\skills";            "agents:project" = "$p\.agents\skills"
        "codex:user" = "$u\.agents\skills";             "codex:project" = "$p\.agents\skills"
        "opencode:user" = "$xdg\opencode\skills";       "opencode:project" = "$p\.opencode\skills"
        "gemini:user" = "$u\.gemini\skills";            "gemini:project" = "$p\.gemini\skills"
        "copilot:user" = "$u\.copilot\skills";          "copilot:project" = "$p\.github\skills"
        "cursor:user" = "$u\.cursor\skills";            "cursor:project" = "$p\.cursor\skills"
    }
    $k = "${a}:$Scope"
    if (-not $map.ContainsKey($k)) { throw "unknown agent $a" }
    return $map[$k]
}

function Get-RealPath([string]$path) {
    # Follows links in every part of the path. Windows PowerShell 5.1 has no built-in for this.
    $item = Get-Item -LiteralPath $path -Force
    if ($item.LinkType -in @("Junction", "SymbolicLink")) {
        $to = @($item.Target)[0]
        if (-not [IO.Path]::IsPathRooted($to)) { $to = Join-Path (Split-Path -Parent $item.FullName) $to }
        return Get-RealPath $to
    }
    $parent = Split-Path -Parent $item.FullName
    if (-not $parent) { return $item.FullName }
    return Join-Path (Get-RealPath $parent) $item.Name
}

$source = Get-RealPath (Join-Path $Root "skills")
$seen = @{}
foreach ($a in $Agent) {
    $dst = Get-Target $a
    if ($seen.ContainsKey($dst)) { continue }
    $seen[$dst] = $true
    # Linked to this checkout: removing a skill there would delete the source.
    if ((Test-Path -LiteralPath $dst) -and (Get-RealPath $dst) -eq $source) {
        Write-Warning "$dst is this checkout's own skills folder. Left unchanged ($a)"
        continue
    }
    if (-not $Uninstall) { New-Item -ItemType Directory -Force -Path $dst | Out-Null }
    foreach ($oldName in $aliasesByName.Keys) {
        if (-not $Uninstall -and $selected.Name -contains $aliasesByName[$oldName] -and
            (Test-Path -LiteralPath (Join-Path $dst "$oldName/SKILL.md"))) {
            Write-Warning "$oldName is now in $($aliasesByName[$oldName]). Review the old copy before using -Uninstall -Skills $oldName."
        }
    }
    $n = 0
    foreach ($s in $selected) {
        $target = Join-Path $dst $s.Name
        $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
        if ($item) {
            if ($item.LinkType) { $item.Delete() } else { Remove-Item -LiteralPath $target -Recurse -Force }
        } elseif ($Uninstall) {
            continue
        }
        if (-not $Uninstall) {
            if ($Link) { New-Item -ItemType Junction -Path $target -Target $s.FullName | Out-Null }
            else {
                Copy-Item -LiteralPath $s.FullName -Destination $target -Recurse -Exclude "__pycache__", "*.pyc"
                # -Exclude skips the cached files but still creates their empty folders.
                Get-ChildItem -LiteralPath $target -Directory -Recurse -Filter "__pycache__" |
                    Remove-Item -Recurse -Force
            }
        }
        $n++
    }
    $verb = if ($Uninstall) { "removed" } else { "installed" }
    Write-Output "$verb $n skills -> $dst ($a)"
}
