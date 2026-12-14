param(
  [switch]$Rebuild,
  [switch]$NoBrowser,
  [int]$PreferredPort = 3000,
  [string]$RootOverride = "",
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ExtraArgs
)

$ErrorActionPreference = "Stop"
$env:NEXT_TELEMETRY_DISABLED = "1"
$env:npm_config_offline = "true"

foreach ($arg in $ExtraArgs) {
  if ($arg -eq "--rebuild") { $Rebuild = $true }
  elseif ($arg -eq "--no-browser") { $NoBrowser = $true }
}

$RepoRoot = if ($RootOverride) { (Resolve-Path $RootOverride).Path } else { Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path) }
$DashDir = Join-Path $RepoRoot "dashboard"
$ServerStatePath = Join-Path $DashDir ".next\aichd-server.json"
$BuildIdPath = Join-Path $DashDir ".next\BUILD_ID"

$normRoot = ((Resolve-Path $RepoRoot).Path -replace '\\', '/').TrimEnd('/').ToLowerInvariant()
$sha = [System.Security.Cryptography.SHA256]::Create()
$WorkspaceId = ([System.BitConverter]::ToString($sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($normRoot))) -replace '-', '').ToLowerInvariant().Substring(0, 16)

function Test-PortInUse {
  param([int]$Port)
  try {
    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    return ($listeners.Port -contains $Port)
  } catch {}
  try {
    $client = New-Object System.Net.Sockets.TcpClient
    $ar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
    $ok = $ar.AsyncWaitHandle.WaitOne(200, $false)
    if ($ok -and $client.Connected) {
      $client.Close()
      return $true
    }
    $client.Close()
  } catch {}
  return $false
}

function Get-OwnedHealth {
  param([int]$Port)
  try {
    $resp = Invoke-RestMethod -Uri ("http://127.0.0.1:{0}/api/health" -f $Port) -TimeoutSec 2 -ErrorAction Stop
    if ($resp.ok -eq $true -and $resp.app -eq "aichd-circuit-canvas" -and $resp.workspaceId -eq $WorkspaceId) {
      return $resp
    }
  } catch {}
  return $null
}

function Stop-OwnedServer {
  if (-not (Test-Path -LiteralPath $ServerStatePath)) { return }
  try {
    $state = Get-Content -LiteralPath $ServerStatePath -Raw | ConvertFrom-Json
    if ($state.workspaceId -ne $WorkspaceId) { return }
    $port = [int]$state.port
    $health = Get-OwnedHealth -Port $port
    if ($null -eq $health) { return }
    # Only terminate the recorded PID (and its node child tree) when confirmed owned by this workspace
    if ($state.pid) {
      $proc = Get-Process -Id ([int]$state.pid) -ErrorAction SilentlyContinue
      if ($proc) {
        & taskkill /PID ([int]$state.pid) /T /F *> $null
        Start-Sleep -Milliseconds 300
      }
    }
    $still = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($still -and (Get-OwnedHealth -Port $port)) {
      $ownerProc = Get-Process -Id $still.OwningProcess -ErrorAction SilentlyContinue
      if ($ownerProc -and $ownerProc.ProcessName -eq "node") {
        Stop-Process -Id $ownerProc.Id -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 300
      }
    }
  } catch {}
}

function Find-OwnedRunningInstance {
  $portsToCheck = @()
  if (Test-Path -LiteralPath $ServerStatePath) {
    try {
      $st = Get-Content -LiteralPath $ServerStatePath -Raw | ConvertFrom-Json
      if ($st.workspaceId -eq $WorkspaceId -and $st.port) { $portsToCheck += [int]$st.port }
    } catch {}
  }
  $portsToCheck += $PreferredPort
  $portsToCheck += ($PreferredPort + 1)..($PreferredPort + 20)
  foreach ($p in ($portsToCheck | Select-Object -Unique)) {
    if (Test-PortInUse -Port $p) {
      $h = Get-OwnedHealth -Port $p
      if ($null -ne $h) {
        return @{ Port = $p; Health = $h }
      }
    }
  }
  return $null
}

function Test-BuildStale {
  if ($Rebuild -or -not (Test-Path -LiteralPath $BuildIdPath)) { return $true }
  $bt = (Get-Item -LiteralPath $BuildIdPath).LastWriteTimeUtc
  $watchRoots = @(
    (Join-Path $DashDir "app"),
    (Join-Path $DashDir "components"),
    (Join-Path $DashDir "lib"),
    (Join-Path $DashDir "data"),
    (Join-Path $DashDir "public"),
    (Join-Path $DashDir "next.config.ts"),
    (Join-Path $DashDir "package.json"),
    (Join-Path $RepoRoot "examples\streaming_daq\reviews")
  ) | Where-Object { Test-Path -LiteralPath $_ }
  $newer = Get-ChildItem -Path $watchRoots -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTimeUtc -gt $bt } | Select-Object -First 1
  if ($newer) {
    Write-Output ("Stale dashboard build detected relative to: {0}" -f $newer.FullName)
    return $true
  }
  return $false
}

Push-Location $DashDir
try {
  $needsBuild = Test-BuildStale
  if ($needsBuild) {
    Write-Output "Building FPGA Build Review..."
    Stop-OwnedServer
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & npm.cmd run build
    $buildEc = $LASTEXITCODE
    $ErrorActionPreference = $prevPref
    if ($buildEc -ne 0) {
      [Console]::Error.WriteLine("ERROR: Dashboard production build failed (exit code $buildEc). No server was started or opened.")
      exit $buildEc
    }
  }

  if (-not (Test-Path -LiteralPath $BuildIdPath)) {
    [Console]::Error.WriteLine("ERROR: Missing .next\BUILD_ID after build step.")
    exit 1
  }
  $localBuildId = (Get-Content -LiteralPath $BuildIdPath -Raw).Trim()

  $existing = Find-OwnedRunningInstance
  if ($existing -and $existing.Health.buildId -eq $localBuildId) {
    $url = "http://127.0.0.1:{0}/compare" -f $existing.Port
    Write-Output ("Reusing healthy AICHD server on port {0} (buildId={1})." -f $existing.Port, $localBuildId)
    Write-Output ("AICHD_DASHBOARD_URL={0}" -f $url)
    if (-not $NoBrowser) { Start-Process $url }
    exit 0
  } elseif ($existing) {
    Write-Output ("Stopping outdated owned AICHD server on port {0} (buildId={1} != {2})." -f $existing.Port, $existing.Health.buildId, $localBuildId)
    Stop-OwnedServer
  }

  $selectedPort = $null
  foreach ($candPort in $PreferredPort..($PreferredPort + 20)) {
    if (-not (Test-PortInUse -Port $candPort)) {
      $selectedPort = $candPort
      break
    } elseif ($candPort -eq $PreferredPort) {
      Write-Output ("Notice: Port {0} is already occupied by another process; leaving it untouched and trying next free loopback port." -f $candPort)
    }
  }

  if ($null -eq $selectedPort) {
    [Console]::Error.WriteLine(("ERROR: No free loopback port available in range {0}..{1}." -f $PreferredPort, ($PreferredPort + 20)))
    exit 1
  }

  $logOut = Join-Path $DashDir ".next\aichd-server.out.log"
  $logErr = Join-Path $DashDir ".next\aichd-server.err.log"
  $cmdArgs = "/c cd /d `"$DashDir`" && npm.cmd run start -- --hostname 127.0.0.1 --port $selectedPort"
  $proc = Start-Process -FilePath "cmd.exe" -ArgumentList $cmdArgs -WindowStyle Hidden -RedirectStandardOutput $logOut -RedirectStandardError $logErr -PassThru

  $readyHealth = $null
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    if ($proc.HasExited) {
      [Console]::Error.WriteLine("ERROR: Dashboard server exited prematurely with code $($proc.ExitCode).")
      if (Test-Path -LiteralPath $logErr) { Get-Content -LiteralPath $logErr -Tail 20 | ForEach-Object { [Console]::Error.WriteLine($_) } }
      exit 1
    }
    $h = Get-OwnedHealth -Port $selectedPort
    if ($h -and $h.buildId -eq $localBuildId) {
      $readyHealth = $h
      break
    }
  }

  if ($null -eq $readyHealth) {
    try { & taskkill /PID $proc.Id /T /F *> $null } catch {}
    [Console]::Error.WriteLine("ERROR: Dashboard server on port $selectedPort failed /api/health verification within timeout.")
    exit 1
  }

  $url = "http://127.0.0.1:{0}/compare" -f $selectedPort
  @{
    app = "aichd-circuit-canvas"
    workspaceId = $WorkspaceId
    port = $selectedPort
    pid = $proc.Id
    buildId = $localBuildId
    url = $url
  } | ConvertTo-Json | Set-Content -LiteralPath $ServerStatePath -Encoding UTF8

  Write-Output ("AICHD_DASHBOARD_URL={0}" -f $url)
  if (-not $NoBrowser) {
    Start-Process $url
  }
  exit 0
} finally {
  Pop-Location
}
