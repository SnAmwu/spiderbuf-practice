#Requires -Version 5.1
<#
.SYNOPSIS
  以 .claude 为准，同步 ZCode workspace 可加载的 skills / MCP（仅项目内写入）。
.DESCRIPTION
  对标 sync-claude-to-cursor.ps1，目标改为 ZCode：
  - .zcode/skills  -> junction -> .claude/skills
  - .mcp.json (顶层 mcpServers) -> .zcode/config.json (mcp.servers 嵌套结构)
    只保留【用户全局没有同名】的 server，避免与全局冲突/冗余。
  仅【读取】 ~/.zcode/cli/config.json 用于判断同名，绝不写入或修改全局。
  所有写操作都落在项目内 .zcode/。
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$claudeSkills = Join-Path $Root ".claude\skills"
$zcodeDir     = Join-Path $Root ".zcode"
$zcodeSkills  = Join-Path $zcodeDir "skills"
$mcpSrc       = Join-Path $Root ".mcp.json"
$zcodeConfig  = Join-Path $zcodeDir "config.json"
$userConfig   = Join-Path $env:USERPROFILE ".zcode\cli\config.json"

New-Item -ItemType Directory -Force -Path $zcodeDir | Out-Null

# 1) skills junction -> .claude/skills
if (-not (Test-Path $claudeSkills)) {
  throw "Missing source: $claudeSkills"
}
if (Test-Path $zcodeSkills) {
  $item = Get-Item $zcodeSkills -Force
  $isLink = $item.LinkType -eq "Junction"
  if (-not $isLink) {
    throw ".zcode/skills exists but is not a junction. Remove it manually, then re-run."
  }
  $actualTarget = [IO.Path]::GetFullPath([string]$item.Target).TrimEnd('\')
  $expectedTarget = [IO.Path]::GetFullPath($claudeSkills).TrimEnd('\')
  if (-not [string]::Equals($actualTarget, $expectedTarget, [StringComparison]::OrdinalIgnoreCase)) {
    throw ".zcode/skills points to '$actualTarget', expected '$expectedTarget'. Repair it manually, then re-run."
  }
  Write-Host "[ok] skills junction exists -> $($item.Target)"
} else {
  New-Item -ItemType Junction -Path $zcodeSkills -Target $claudeSkills | Out-Null
  Write-Host "[ok] created skills junction -> $claudeSkills"
}

# 2) MCP: 读 .mcp.json，剔除【全局已有同名】，写 .zcode/config.json
if (-not (Test-Path $mcpSrc)) { throw "Missing $mcpSrc" }
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$convPy = @'
import json, os, sys
root_mcp, zcode_config, user_config = sys.argv[1], sys.argv[2], sys.argv[3]
with open(root_mcp, encoding="utf-8") as f:
    proj = json.load(f)
if not isinstance(proj.get("mcpServers"), dict) or not proj["mcpServers"]:
    raise ValueError("root .mcp.json must contain a non-empty mcpServers object")

# 只读用户全局用于判断同名；文件不存在则一个都不剔，JSON 损坏则 fail-closed。
user_names = set()
if os.path.isfile(user_config):
    with open(user_config, encoding="utf-8") as f:
        user = json.load(f)
    user_names = set(((user.get("mcp") or {}).get("servers") or {}).keys())

servers = proj.get("mcpServers") or {}
kept, skipped = {}, []
for name, cfg in servers.items():
    if name in user_names:
        skipped.append(name)
        continue
    kept[name] = cfg

# 保留 .zcode/config.json 已有其它字段（如 hooks），只覆盖 mcp
existing = {}
if os.path.isfile(zcode_config):
    with open(zcode_config, encoding="utf-8") as f:
        existing = json.load(f)
    if not isinstance(existing, dict):
        raise ValueError(".zcode/config.json root must be an object")
existing["mcp"] = {"servers": kept}

tmp = zcode_config + ".tmp"
with open(tmp, "w", encoding="utf-8", newline="\n") as f:
    json.dump(existing, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.replace(tmp, zcode_config)

print("kept=" + (",".join(kept.keys()) or "(none)"))
print("skipped=" + (",".join(skipped) or "(none)"))
'@
$tmpPy = Join-Path ([IO.Path]::GetTempPath()) ("sync-zcode-mcp-" + [guid]::NewGuid().ToString("N") + ".py")
try {
  [IO.File]::WriteAllText($tmpPy, $convPy, [Text.UTF8Encoding]::new($false))
  & $py $tmpPy $mcpSrc $zcodeConfig $userConfig
  if ($LASTEXITCODE -ne 0) { throw "MCP convert python failed" }
} finally {
  Remove-Item -LiteralPath $tmpPy -Force -ErrorAction SilentlyContinue
}
Write-Host "[ok] wrote .zcode/config.json (mcp.servers, deduped vs user global; global only read)"

Write-Host ""
Write-Host "Sync done. Reload ZCode window (or restart MCP) for new servers to connect."
Write-Host "  skills : $zcodeSkills"
Write-Host "  mcp    : $zcodeConfig"
