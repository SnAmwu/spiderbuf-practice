$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$skills = Join-Path $root '.claude\skills'
$memory = Join-Path $root '.claude\memory'

if (-not (Test-Path -LiteralPath $skills)) { throw "Missing source: $skills" }

foreach ($rel in @('.agents\skills', '.dsh\skills', '.cursor\skills')) {
    $target = Join-Path $root $rel
    $parent = Split-Path -Parent $target
    if ($parent) { $null = New-Item -ItemType Directory -Path $parent -Force }
    & robocopy $skills $target /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $rel (exit $LASTEXITCODE)" }
    Write-Host "Synced: $rel"
}

if (Test-Path -LiteralPath $memory) {
    $target = Join-Path $root '.zcode\memory'
    $parent = Split-Path -Parent $target
    if ($parent) { $null = New-Item -ItemType Directory -Path $parent -Force }
    & robocopy $memory $target /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for .zcode\memory (exit $LASTEXITCODE)" }
    Write-Host 'Synced: .zcode\memory'
}
