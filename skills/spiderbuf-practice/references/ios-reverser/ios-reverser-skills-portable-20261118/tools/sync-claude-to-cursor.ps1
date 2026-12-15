#Requires -Version 5.1
<#
.SYNOPSIS
  以 .claude 为准，同步 Cursor 可加载的 skills / MCP / rules / memory。
.DESCRIPTION
  - .cursor/skills  -> junction -> .claude/skills
  - .mcp.json -> .cursor/mcp.json（剔除已在用户全局 ~/.cursor/mcp.json 中的同名 server，避免重复）
  - 校验 .zcode/memory junction（不上拉用户目录、不建 .cursor/memory）
  - 从当前协议 Skill 刷新 .cursor/rules/reverse-signature-principles.mdc 薄入口（经 tools/write-cursor-signature-rule.py，UTF-8）；其他 Rules 摘要须人工语义对齐
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
$writeRule = Join-Path $Root "tools\write-cursor-signature-rule.py"
if (-not (Test-Path -LiteralPath $writeRule -PathType Leaf)) {
  throw "Missing required Skill rule writer: $writeRule"
}

$claudeSkills = Join-Path $Root ".claude\skills"
$claudeMemory = Join-Path $Root ".claude\memory"
$cursorDir = Join-Path $Root ".cursor"
$cursorSkills = Join-Path $cursorDir "skills"
$mcpSrc = Join-Path $Root ".mcp.json"
$mcpDst = Join-Path $cursorDir "mcp.json"
$userMcp = Join-Path $env:USERPROFILE ".cursor\mcp.json"

New-Item -ItemType Directory -Force -Path $cursorDir | Out-Null
New-Item -ItemType Directory -Force -Path $claudeMemory | Out-Null

# 1) skills junction
if (-not (Test-Path $claudeSkills)) {
  throw "Missing source: $claudeSkills"
}
if (Test-Path $cursorSkills) {
  $item = Get-Item $cursorSkills -Force
  $isLink = $item.LinkType -eq "Junction"
  if (-not $isLink) {
    throw ".cursor/skills exists but is not a junction. Remove it manually, then re-run."
  }
  $actualTarget = [IO.Path]::GetFullPath([string]$item.Target).TrimEnd('\')
  $expectedTarget = [IO.Path]::GetFullPath($claudeSkills).TrimEnd('\')
  if (-not [string]::Equals($actualTarget, $expectedTarget, [StringComparison]::OrdinalIgnoreCase)) {
    throw ".cursor/skills points to '$actualTarget', expected '$expectedTarget'. Repair it manually, then re-run."
  }
  Write-Host "[ok] skills junction exists -> $($item.Target)"
} else {
  New-Item -ItemType Junction -Path $cursorSkills -Target $claudeSkills | Out-Null
  Write-Host "[ok] created skills junction"
}

# 2) MCP：用 venv Python 去重写盘（跳过 ~/.cursor/mcp.json 已有同名 server，保 UTF-8）
if (-not (Test-Path $mcpSrc)) { throw "Missing $mcpSrc" }
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$dedupePy = @'
import json, os, sys
root_mcp, cursor_mcp, user_mcp = sys.argv[1], sys.argv[2], sys.argv[3]
with open(root_mcp, encoding="utf-8") as f:
    proj = json.load(f)
if not isinstance(proj.get("mcpServers"), dict) or not proj["mcpServers"]:
    raise ValueError("root .mcp.json must contain a non-empty mcpServers object")
user_names = set()
if os.path.isfile(user_mcp):
    with open(user_mcp, encoding="utf-8") as f:
        user = json.load(f)
    user_names = set((user.get("mcpServers") or {}).keys())
servers = proj.get("mcpServers") or {}
kept, skipped = {}, []
for name, cfg in servers.items():
    if name in user_names:
        skipped.append(name)
        continue
    kept[name] = cfg
out = {"mcpServers": kept}
tmp = cursor_mcp + ".tmp"
with open(tmp, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.replace(tmp, cursor_mcp)
print("kept=" + ",".join(kept.keys()))
print("skipped=" + ",".join(skipped))
'@
$tmpPy = Join-Path ([IO.Path]::GetTempPath()) ("sync-mcp-dedupe-" + [guid]::NewGuid().ToString("N") + ".py")
try {
  [IO.File]::WriteAllText($tmpPy, $dedupePy, [Text.UTF8Encoding]::new($false))
  & $py $tmpPy $mcpSrc $mcpDst $userMcp
  if ($LASTEXITCODE -ne 0) { throw "MCP dedupe python failed" }
} finally {
  Remove-Item -LiteralPath $tmpPy -Force -ErrorAction SilentlyContinue
}
Write-Host "[ok] wrote .cursor/mcp.json (deduped vs user global)"

# 3) ZCode memory junction (cwd is repo root). Do not pull user dirs; do not create .cursor/memory.
$zMemRel = ".zcode/memory"
if (Test-Path $zMemRel) {
  $zm = Get-Item $zMemRel -Force
  if ($zm.LinkType -eq "Junction") {
    $actualTarget = [IO.Path]::GetFullPath([string]$zm.Target).TrimEnd('\')
    $expectedTarget = [IO.Path]::GetFullPath($claudeMemory).TrimEnd('\')
    if (-not [string]::Equals($actualTarget, $expectedTarget, [StringComparison]::OrdinalIgnoreCase)) {
      throw ".zcode/memory points to '$actualTarget', expected '$expectedTarget'."
    }
    Write-Host "[ok] zcode memory junction exists -> $($zm.Target)"
  } else {
    throw ".zcode/memory exists but is not a junction. Refusing to continue."
  }
} else {
  New-Item -ItemType Directory -Force -Path ".zcode" | Out-Null
  New-Item -ItemType Junction -Path $zMemRel -Target ".claude/memory" | Out-Null
  Write-Host "[ok] created .zcode/memory junction"
}

# 4) refresh the protocol Skill router (dedicated UTF-8 .py; other Rules need semantic review)
& $py $writeRule
if ($LASTEXITCODE -ne 0) { throw "signature rule python failed" }
Write-Host "[ok] refreshed reverse-signature-principles.mdc (UTF-8, requestable)"

Write-Host ""
Write-Host "Sync done. Reload Cursor window / MCP if servers were just added."
Write-Host "  skills : $cursorSkills"
Write-Host "  mcp    : $mcpDst"
Write-Host "  memory : $claudeMemory"
