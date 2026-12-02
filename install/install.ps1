<#
Install blender-agent-skills for your AI agent(s) on Windows.
  .\install\install.ps1 [-Agent claude,agents,codex,opencode,gemini,copilot,cursor,all,auto]
                        [-Scope user|project] [-Project DIR] [-Link] [-Uninstall] [-Skills a,b]
Defaults: -Agent claude,agents  -Scope user  (copies; -Link makes junctions, no admin needed)
"agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
"auto" detects OpenCode/Claude/Codex/Cursor/Gemini/Copilot from env/project dirs; falls back to agents.
#>
param(
    [string[]]$Agent = @(),
    [ValidateSet("user", "project")][string]$Scope = "user",
    [string]$Project = (Get-Location).Path,
    [switch]$Link,
    [switch]$Uninstall,
    [string[]]$Skills = @()
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "agents.ps1")
if ($PSBoundParameters.ContainsKey("Project")) { $Scope = "project" }
if (-not $Agent.Count) { $Agent = $script:AgentsDefault }

function Get-DetectedAgents([string]$RootPath) {
    $h = $HOME
    $cfg = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $h ".config" }
    if ($env:OPENCODE_SESSION_ID -or $env:OPENCODE -or $env:OPENCODE_CONFIG -or
        (Test-Path (Join-Path $RootPath ".opencode")) -or
        (Test-Path (Join-Path $RootPath "opencode.json")) -or
        (Test-Path (Join-Path $RootPath "opencode.jsonc")) -or
        (Test-Path (Join-Path $cfg "opencode"))) {
        return @("opencode")
    }
    $out = @()
    if ($env:CLAUDECODE -or $env:CLAUDE_CODE -or $env:CLAUDE_CONFIG_DIR -or
        (Test-Path (Join-Path $RootPath ".claude")) -or (Test-Path (Join-Path $RootPath "CLAUDE.md")) -or
        (Test-Path (Join-Path $h ".claude"))) { $out += "claude" }
    if ($env:CODEX_HOME -or $env:CODEX_SESSION_ID -or $env:CODEX_ENV -or
        (Test-Path (Join-Path $RootPath ".codex")) -or (Test-Path (Join-Path $h ".codex"))) { $out += "codex" }
    if ($env:CURSOR_AGENT -or $env:CURSOR_SESSION_ID -or $env:CURSOR_HOME -or
        (Test-Path (Join-Path $RootPath ".cursor")) -or (Test-Path (Join-Path $h ".cursor"))) { $out += "cursor" }
    if ($env:GEMINI_CLI -or $env:GEMINI_SESSION_ID -or $env:GEMINI_HOME -or
        (Test-Path (Join-Path $RootPath ".gemini")) -or (Test-Path (Join-Path $h ".gemini"))) { $out += "gemini" }
    if ($env:COPILOT_HOME -or $env:GITHUB_COPILOT_SESSION -or
        (Test-Path (Join-Path $RootPath ".github\skills")) -or (Test-Path (Join-Path $h ".copilot"))) { $out += "copilot" }
    if ((Test-Path (Join-Path $RootPath ".agents")) -or (Test-Path (Join-Path $h ".agents"))) { $out += "agents" }
    if (-not $out.Count) { $out = @("agents") }
    return $out
}

$expanded = @()
foreach ($a in $Agent) {
    switch ($a) {
        "all" { $expanded += $script:AgentsAll }
        "auto" { $expanded += Get-DetectedAgents $Project }
        default { $expanded += $a }
    }
}

$seen = @{}
foreach ($a in $expanded) {
    $rel = Get-AgentRel $a $Scope
    $base = if ($Scope -eq "project") { $Project } else { $HOME }
    $dst = Join-Path $base $rel
    $key = $dst.ToLowerInvariant()
    if ($seen.ContainsKey($key)) { continue }
    $seen[$key] = $true
    New-Item -ItemType Directory -Force $dst | Out-Null
    $n = 0
    foreach ($s in Get-ChildItem -Directory (Join-Path $Root "skills")) {
        if ($Skills.Count -and -not ($Skills -contains $s.Name)) { continue }
        $target = Join-Path $dst $s.Name
        if (Test-Path $target) {
            $item = Get-Item $target -Force
            if ($item.LinkType) { $item.Delete() } else { Remove-Item -Recurse -Force $target }
        }
        if (-not $Uninstall) {
            if ($Link) { New-Item -ItemType Junction -Path $target -Target $s.FullName | Out-Null }
            else { Copy-Item -Recurse $s.FullName $target -Exclude "__pycache__" }
        }
        $n++
    }
    $verb = if ($Uninstall) { "removed" } else { "installed" }
    Write-Output "$verb $n skills -> $dst ($a)"
}
