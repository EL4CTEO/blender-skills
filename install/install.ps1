<#
Install blender-agent-skills for your AI agent(s) on Windows.
  .\install\install.ps1 [-Agent claude,agents,codex,opencode,gemini,copilot,cursor,all]
                        [-Scope user|project] [-Project DIR] [-Link] [-Uninstall] [-Skills a,b]
Defaults: -Agent claude,agents  -Scope user  (copies; -Link makes junctions, no admin needed)
"agents" = ~/.agents/skills, read by Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor.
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
if ($PSBoundParameters.ContainsKey("Project")) { $Scope = "project" }
$Agent = @($Agent -split "," | ForEach-Object { $_.Trim() })
foreach ($a in $Agent) {
    if ($a -notin @("claude", "agents", "codex", "opencode", "gemini", "copilot", "cursor", "all")) { throw "unknown agent '$a'" }
}
if ($Agent -contains "all") { $Agent = @("claude", "agents", "opencode", "gemini", "copilot", "cursor") }
$Skills = @($Skills -split "," | ForEach-Object { $_.Trim() })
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
    $map = @{
        "claude:user" = "$u\.claude\skills";            "claude:project" = "$p\.claude\skills"
        "agents:user" = "$u\.agents\skills";            "agents:project" = "$p\.agents\skills"
        "codex:user" = "$u\.agents\skills";             "codex:project" = "$p\.agents\skills"
        "opencode:user" = "$u\.config\opencode\skills"; "opencode:project" = "$p\.opencode\skills"
        "gemini:user" = "$u\.gemini\skills";            "gemini:project" = "$p\.gemini\skills"
        "copilot:user" = "$u\.copilot\skills";          "copilot:project" = "$p\.github\skills"
        "cursor:user" = "$u\.cursor\skills";            "cursor:project" = "$p\.cursor\skills"
    }
    $k = "${a}:$Scope"
    if (-not $map.ContainsKey($k)) { throw "unknown agent $a" }
    return $map[$k]
}

$seen = @{}
foreach ($a in $Agent) {
    $dst = Get-Target $a
    if ($seen.ContainsKey($dst)) { continue }
    $seen[$dst] = $true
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
            else { Copy-Item -LiteralPath $s.FullName -Destination $target -Recurse -Exclude "__pycache__" }
        }
        $n++
    }
    $verb = if ($Uninstall) { "removed" } else { "installed" }
    Write-Output "$verb $n skills -> $dst ($a)"
}
