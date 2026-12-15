[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9-]{8,64}(,[A-Za-z0-9-]{8,64})*$')]
    [string]$DeviceUdid,

    [string]$AptProxy = '',

    [ValidatePattern('^.+:\d{1,5}$')]
    [string]$FridaRemote = '127.0.0.1:27045',

    [ValidateRange(1, 65535)]
    [int]$FridaDevicePort = 27045,

    [switch]$SkipDependencies,
    [switch]$SkipKeyGeneration,
    [switch]$SkipAnalysis,
    [switch]$InstallIdaPlugin,
    [switch]$SkipClientMirrors
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvRoot = Join-Path $root '.venv'
$venvPython = Join-Path $venvRoot 'Scripts\python.exe'
$wheelDir = Join-Path $root 'wheels'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Write-Utf8([string]$Path, [string]$Text) {
    [System.IO.File]::WriteAllText($Path, $Text, $utf8NoBom)
}

function Assert-Exit([string]$What) {
    if ($LASTEXITCODE -ne 0) {
        throw "$What failed with exit code $LASTEXITCODE"
    }
}

function Test-Python313([string]$Exe) {
    $out = & $Exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    if ($LASTEXITCODE -ne 0) { return $false }
    return ($out.Trim() -eq '3.13')
}

function Find-Python313 {
    $candidates = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $venvPython) { $candidates.Add($venvPython) }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $out = & $py.Source -3.13 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { $candidates.Add($out.Trim()) }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) { $candidates.Add($python.Source) }
    foreach ($candidate in $candidates) {
        if (Test-Python313 $candidate) { return $candidate }
    }
    throw 'Python 3.13.x is required: this bundle ships cp313 wheels. Install Python 3.13 from runtime\python-3.13.5-amd64.exe (or python.org), then rerun setup.ps1.'
}

if (-not (Test-Path -LiteralPath $wheelDir)) {
    throw "Offline wheel directory is missing: $wheelDir"
}
if (-not (Test-Path -LiteralPath (Join-Path $root 'requirements.txt'))) {
    throw 'requirements.txt is missing.'
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    $basePython = Find-Python313
    Write-Host "Creating .venv with $basePython"
    & $basePython -m venv $venvRoot
    Assert-Exit 'venv creation'
}
if (-not (Test-Python313 $venvPython)) {
    throw "Existing .venv is not Python 3.13. Remove .venv and rerun, or install Python 3.13."
}

if (-not $SkipDependencies) {
    Write-Host 'Installing build tools from wheels (offline)...'
    & $venvPython -m pip install --no-index --find-links $wheelDir setuptools wheel
    Assert-Exit 'build tool installation'

    Write-Host 'Installing MCP runtime dependencies from wheels (offline)...'
    & $venvPython -m pip install --no-index --find-links $wheelDir --no-build-isolation -r (Join-Path $root 'requirements.txt')
    Assert-Exit 'runtime dependency installation'

    if (-not $SkipAnalysis) {
        Write-Host 'Installing analysis dependencies from wheels (offline)...'
        & $venvPython -m pip install --no-index --find-links $wheelDir -r (Join-Path $root 'requirements-analysis.txt')
        Assert-Exit 'analysis dependency installation'
    }

    Write-Host 'Installing bundled ida-pro-mcp (no deps; idapro comes from IDA)...'
    & $venvPython -m pip install --no-index --find-links $wheelDir --no-build-isolation --no-deps -e (Join-Path $root 'mcp\ida-pro-mcp')
    Assert-Exit 'ida-pro-mcp installation'

    if ($InstallIdaPlugin) {
        $idaPlugin = Join-Path $venvRoot 'Scripts\ida-pro-mcp.exe'
        if (-not (Test-Path -LiteralPath $idaPlugin)) { throw 'ida-pro-mcp.exe was not installed.' }
        Write-Host 'Installing the IDA-side plugin...'
        & $idaPlugin --install
        if ($LASTEXITCODE -ne 0) {
            Write-Warning 'IDA plugin installation returned a non-zero status. Open IDA and check the plugin manually.'
        }
    }
} elseif (-not (Test-Path -LiteralPath $venvPython)) {
    throw '-SkipDependencies requires an existing .venv\Scripts\python.exe'
}

$keyDir = Join-Path $root 'frida-mod\keys'
$keyPath = Join-Path $keyDir 'id_ios'
$pubKeyPath = "$keyPath.pub"
$null = New-Item -ItemType Directory -Path $keyDir -Force

if (-not $SkipKeyGeneration) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        $sshKeygen = Get-Command ssh-keygen -ErrorAction Stop
        & $sshKeygen.Source -q -t ed25519 -N '""' -f $keyPath
        Assert-Exit 'SSH key generation'
    }
    if (-not (Test-Path -LiteralPath $pubKeyPath)) {
        $sshKeygen = Get-Command ssh-keygen -ErrorAction Stop
        $pub = (& $sshKeygen.Source -y -f $keyPath) -join "`n"
        if (-not $pub.StartsWith('ssh-ed25519 ')) { throw 'Could not derive the SSH public key.' }
        Write-Utf8 $pubKeyPath ($pub + "`n")
    }
} elseif (-not (Test-Path -LiteralPath $keyPath) -or -not (Test-Path -LiteralPath $pubKeyPath)) {
    throw '-SkipKeyGeneration requires frida-mod\keys\id_ios and id_ios.pub to exist.'
}

$fridaExe = Join-Path $venvRoot 'Scripts\frida-mcp.exe'
$idaExe = Join-Path $venvRoot 'Scripts\ida-pro-mcp.exe'
$iosServer = Join-Path $root 'mcp\ios-device-mcp\server.py'

if (-not (Test-Path -LiteralPath $fridaExe)) {
    Write-Warning "frida-mcp.exe is missing: $fridaExe (run without -SkipDependencies)."
}
if (-not (Test-Path -LiteralPath $idaExe)) {
    Write-Warning "ida-pro-mcp.exe is missing: $idaExe (run without -SkipDependencies)."
}

$iosEnv = [ordered]@{
    COMMENT = 'Built-in iOS device MCP, 16 tools. setup.ps1 writes the UDID and ports; 27045 is the anti-detection entry.'
    IOS_DEVICE_UDID = $DeviceUdid
    FRIDA_REMOTE = $FridaRemote
    FRIDA_DEVICE_PORT = [string]$FridaDevicePort
    FRIDA_RELAY_TIMEOUT = '20'
    FRIDA_CONNECT_TIMEOUT = '20'
}
if ($AptProxy) { $iosEnv['IOS_APT_PROXY'] = $AptProxy }

$servers = [ordered]@{
    'frida-mcp' = [ordered]@{
        command = $fridaExe
        env = [ordered]@{
            COMMENT = 'Generic Frida MCP on USB 27042; compatibility entry only. Daily device work uses ios-device / ios_frida on 27045.'
        }
    }
    'ida-pro-mcp' = [ordered]@{
        command = $idaExe
        env = [ordered]@{
            COMMENT = 'IDA Pro MCP. Needs IDA Pro and the IDA-side plugin (setup.ps1 -InstallIdaPlugin). Do not run parallel decompiles.'
        }
    }
    'ios-device' = [ordered]@{
        command = $venvPython
        args = @($iosServer)
        env = $iosEnv
    }
}

$config = [ordered]@{ mcpServers = $servers }
$configJson = $config | ConvertTo-Json -Depth 12
Write-Utf8 (Join-Path $root '.mcp.json') $configJson
Write-Host "Wrote .mcp.json (UDID: $DeviceUdid)"

if (-not $SkipClientMirrors) {
    $jsonMirrors = @(
        '.cursor\mcp.json',
        '.agents\mcp.json',
        '.kimi-code\mcp.json'
    )
    foreach ($rel in $jsonMirrors) {
        $path = Join-Path $root $rel
        $null = New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force
        Write-Utf8 $path $configJson
    }

    $zcode = [ordered]@{ mcp = [ordered]@{ servers = $servers } }
    $zcodePath = Join-Path $root '.zcode\config.json'
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $zcodePath) -Force
    Write-Utf8 $zcodePath ($zcode | ConvertTo-Json -Depth 12)

    $toml = New-Object System.Text.StringBuilder
    foreach ($name in $servers.Keys) {
        $s = $servers[$name]
        [void]$toml.AppendLine("[mcp_servers.$name]")
        [void]$toml.AppendLine("command = '" + ($s.command -replace "'", "''") + "'")
        if ($s.Contains('args') -and $s.args) {
            $argList = @()
            foreach ($a in $s.args) { $argList += "'" + ($a -replace "'", "''") + "'" }
            [void]$toml.AppendLine("args = [" + ($argList -join ', ') + "]")
        }
        if ($s.Contains('env') -and $s.env) {
            [void]$toml.AppendLine("[mcp_servers.$name.env]")
            foreach ($k in $s.env.Keys) {
                [void]$toml.AppendLine("$k = '" + ($s.env[$k] -replace "'", "''") + "'")
            }
        }
        [void]$toml.AppendLine('')
    }
    $codexPath = Join-Path $root '.codex\config.toml'
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $codexPath) -Force
    Write-Utf8 $codexPath $toml.ToString()

    $claudeSettings = [ordered]@{
        enabledMcpjsonServers = @('frida-mcp', 'ida-pro-mcp', 'ios-device')
    }
    $claudeSettingsPath = Join-Path $root '.claude\settings.local.json'
    Write-Utf8 $claudeSettingsPath ($claudeSettings | ConvertTo-Json -Depth 5)
    Write-Host 'Wrote client MCP mirrors (.cursor / .agents / .kimi-code / .zcode / .codex).'
}

$verify = Join-Path $root 'verify_bundle.py'
if (Test-Path -LiteralPath $verify) {
    Write-Host 'Running offline verification...'
    & $venvPython $verify
    if ($LASTEXITCODE -ne 0) {
        throw "verify_bundle.py failed with exit code $LASTEXITCODE"
    }
}

Write-Host ''
Write-Host 'Setup complete.'
Write-Host "Project root : $root"
Write-Host "MCP config   : $(Join-Path $root '.mcp.json')"
Write-Host "SSH key      : $keyPath"
Write-Host 'Next steps:'
Write-Host '  1. Open this folder in Claude Code (or the client you use).'
Write-Host '  2. Check that ios-device / frida-mcp / ida-pro-mcp are listed.'
Write-Host '  3. Run ios_info. Then authorize the generated public key on the device with ios_setup_auth or manually.'
Write-Host '  4. Read README.md for device-side Frida requirements and excluded binaries.'
