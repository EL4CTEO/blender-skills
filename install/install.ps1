<#
Install blender-agent-skills for your AI agent(s) on Windows.
  .\install\install.ps1 [-Agent claude,agents,codex,opencode,gemini,copilot,cursor,all,auto]
                        [-Scope user|project] [-Project DIR] [-Link] [-Uninstall] [-Skills a,b]
  & ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/EL4CTEO/blender-skills/main/install/install.ps1'))) -Agent codex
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
$ScriptRoot = $PSScriptRoot
$Root = if ($ScriptRoot) { Split-Path -Parent $ScriptRoot } else { $null }
if (-not $Root -or -not (Test-Path (Join-Path $Root "skills")) -or -not (Test-Path (Join-Path $Root "agents.json"))) {
    $tempRoot = Join-Path ([IO.Path]::GetTempPath()) ("blender-skills-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $tempRoot | Out-Null
    try {
        $archive = Join-Path $tempRoot "source.zip"
        $extract = Join-Path $tempRoot "source"
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -Uri "https://github.com/EL4CTEO/blender-skills/archive/refs/heads/main.zip" -OutFile $archive
        Expand-Archive -LiteralPath $archive -DestinationPath $extract
        $checkout = Get-ChildItem -LiteralPath $extract -Directory | Where-Object {
            (Test-Path (Join-Path $_.FullName "skills")) -and (Test-Path (Join-Path $_.FullName "agents.json"))
        } | Select-Object -First 1
        if (-not $checkout) { throw "Downloaded archive does not contain a Blender Skills checkout." }

        # Forward only caller-supplied options so installer defaults stay intact.
        $forward = @{}
        foreach ($name in @("Agent", "Scope", "Project", "Link", "Uninstall", "Skills")) {
            if ($PSBoundParameters.ContainsKey($name)) { $forward[$name] = $PSBoundParameters[$name] }
        }
        & (Join-Path $checkout.FullName "install\install.ps1") @forward
    }
    finally {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    return
}
. (Join-Path $PSScriptRoot "agents.ps1")
$Root = Split-Path -Parent $PSScriptRoot
if ($PSBoundParameters.ContainsKey("Project")) { $Scope = "project" }
if (-not $Agent.Count) { $Agent = $script:AgentsDefault }

function Test-LegacyCopy([string]$Target, [string]$Source) {
    try {
        $srcFiles = Get-ChildItem -LiteralPath $Source -File -Recurse | Where-Object {
            $_.Name -ne ".blender-agent-skills-managed" -and $_.Extension -ne ".pyc" -and $_.FullName -notmatch '[\\/]__pycache__([\\/]|$)'
        }
        $dstFiles = Get-ChildItem -LiteralPath $Target -File -Recurse | Where-Object {
            $_.Name -ne ".blender-agent-skills-managed" -and $_.Extension -ne ".pyc" -and $_.FullName -notmatch '[\\/]__pycache__([\\/]|$)'
        }
        if (@($srcFiles).Count -ne @($dstFiles).Count) { return $false }
        $sourceHashes = @{}
        foreach ($file in $srcFiles) {
            $rel = $file.FullName.Substring($Source.Length).TrimStart([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
            $sourceHashes[$rel] = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
        }
        foreach ($file in $dstFiles) {
            $rel = $file.FullName.Substring($Target.Length).TrimStart([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
            if (-not $sourceHashes.ContainsKey($rel) -or $sourceHashes[$rel] -ne (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash) { return $false }
        }
        return $true
    } catch { return $false }
}

function Test-ManagedTarget([string]$Target, [string]$Source) {
    $item = Get-Item -LiteralPath $Target -Force -ErrorAction SilentlyContinue
    if (-not $item) { return $false }
    if ($item.LinkType -in @("Junction", "SymbolicLink")) {
        $linkTarget = @($item.Target)[0]
        if ($linkTarget -and [IO.Path]::GetFullPath($linkTarget) -eq [IO.Path]::GetFullPath($Source)) { return $true }
    }
    $marker = Join-Path $Target ".blender-agent-skills-managed"
    return ((Test-Path -LiteralPath $marker) -and
        ((Get-Content -Raw -LiteralPath $marker).Trim() -eq "@el4cteo/blender-skills")) -or
        (Test-LegacyCopy $Target $Source)
}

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

$availableSkills = @(Get-ChildItem -Directory (Join-Path $Root "skills") | ForEach-Object Name)
foreach ($skill in $Skills) {
    if ($availableSkills -notcontains $skill) { throw "unknown skill '$skill'" }
}
# Reject an invalid later agent before installing to an earlier agent's target.
foreach ($a in $expanded) { $null = Get-AgentRel $a $Scope }

$preflight = @{}
foreach ($a in $expanded) {
    $rel = Get-AgentRel $a $Scope
    $base = if ($Scope -eq "project") { $Project } else { $HOME }
    $dst = Join-Path $base $rel
    $key = $dst.ToLowerInvariant()
    if ($preflight.ContainsKey($key)) { continue }
    $preflight[$key] = $true
    foreach ($s in Get-ChildItem -Directory (Join-Path $Root "skills")) {
        if ($Skills.Count -and -not ($Skills -contains $s.Name)) { continue }
        $target = Join-Path $dst $s.Name
        $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
        if ($item -and -not (Test-ManagedTarget $target $s.FullName)) {
            throw "refusing to replace unowned target: $target (move it or back it up first)"
        }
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
    # Recheck immediately before mutation in case the target changed after preflight.
    foreach ($s in Get-ChildItem -Directory (Join-Path $Root "skills")) {
        if ($Skills.Count -and -not ($Skills -contains $s.Name)) { continue }
        $target = Join-Path $dst $s.Name
        $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
        if ($item -and -not (Test-ManagedTarget $target $s.FullName)) {
            throw "refusing to replace unowned target: $target (move it or back it up first)"
        }
    }
    New-Item -ItemType Directory -Force $dst | Out-Null
    $n = 0
    foreach ($s in Get-ChildItem -Directory (Join-Path $Root "skills")) {
        if ($Skills.Count -and -not ($Skills -contains $s.Name)) { continue }
        $target = Join-Path $dst $s.Name
        $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
        if ($item) {
            if (-not (Test-ManagedTarget $target $s.FullName)) { throw "refusing to replace unowned target: $target (move it or back it up first)" }
            if ($item.LinkType -in @("Junction", "SymbolicLink")) { Remove-Item -Force $target }
            else { Remove-Item -Recurse -Force $target }
        }
        if (-not $Uninstall) {
            if ($Link) { New-Item -ItemType Junction -Path $target -Target $s.FullName | Out-Null }
            else {
                Copy-Item -Recurse $s.FullName $target -Exclude "__pycache__"
                Set-Content -NoNewline -Path (Join-Path $target ".blender-agent-skills-managed") -Value "@el4cteo/blender-skills"
            }
        }
        $n++
    }
    $verb = if ($Uninstall) { "removed" } else { "installed" }
    Write-Output "$verb $n skills -> $dst ($a)"
}
