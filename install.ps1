param(
    [switch]$IncludeAgents
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$skillsSrc = Join-Path $repoRoot 'skills'
$codexDest = Join-Path $env:USERPROFILE '.codex\skills'

if (-not (Test-Path $codexDest)) {
    New-Item -ItemType Directory -Force -Path $codexDest | Out-Null
}

$skillNames = @('tripo-blender-contour-refine', '3d-visual-aesthetic-critic', 'blender-aesthetic-auto-pipeline')
foreach ($name in $skillNames) {
    $src = Join-Path $skillsSrc $name
    $dst = Join-Path $codexDest $name
    if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
    Copy-Item -Path $src -Destination $dst -Recurse -Force
    Write-Output "Installed $name -> $dst"
}

if ($IncludeAgents) {
    $agentsDest = Join-Path $env:USERPROFILE '.agents\skills'
    if (-not (Test-Path $agentsDest)) {
        New-Item -ItemType Directory -Force -Path $agentsDest | Out-Null
    }
    foreach ($name in $skillNames) {
        $src = Join-Path $skillsSrc $name
        $dst = Join-Path $agentsDest $name
        if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
        Copy-Item -Path $src -Destination $dst -Recurse -Force
        Write-Output "Installed $name -> $dst"
    }
}
