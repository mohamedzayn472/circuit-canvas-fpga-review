$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$CliScript = Join-Path $RepoRoot "rtl_gate_estimator\scripts\rtl_review.py"

$Candidates = @()
if ($env:AICHD_PYTHON_BIN -and $env:AICHD_PYTHON_BIN.Trim()) {
  $Candidates += @{ Exe = $env:AICHD_PYTHON_BIN.Trim(); Prefix = @() }
}
$Candidates += @(
  @{ Exe = (Join-Path $RepoRoot ".venv\Scripts\python.exe"); Prefix = @() },
  @{ Exe = (Join-Path $RepoRoot ".venv\portable\python.exe"); Prefix = @() },
  @{ Exe = (Join-Path $RepoRoot "venv\Scripts\python.exe"); Prefix = @() },
  @{ Exe = "python"; Prefix = @() },
  @{ Exe = "py"; Prefix = @("-3") }
)

$Selected = $null
$Tried = @()

foreach ($Cand in $Candidates) {
  $Exe = $Cand.Exe
  $Prefix = $Cand.Prefix
  $LooksLikePath = $Exe.Contains("\") -or $Exe.Contains("/")
  if ($LooksLikePath -and -not (Test-Path -LiteralPath $Exe)) {
    $Tried += "$Exe (missing)"
    continue
  }
  $ProbeOk = $false
  $PrevErrPref = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    & $Exe @Prefix -c "import sys, yaml" 1>$null 2>$null
    if ($LASTEXITCODE -eq 0) {
      $ProbeOk = $true
    }
  } catch {
    $ProbeOk = $false
  } finally {
    $ErrorActionPreference = $PrevErrPref
  }

  if ($ProbeOk) {
    $Selected = $Cand
    break
  }
  $Tried += "$Exe (failed probe)"
}

if ($null -eq $Selected) {
  [Console]::Error.WriteLine("ERROR: Could not launch any Python interpreter with required package 'pyyaml' for AICHD rtl-review.")
  [Console]::Error.WriteLine("Checked candidates in order: $($Tried -join '; ')")
  [Console]::Error.WriteLine("Set AICHD_PYTHON_BIN or ensure .venv\portable\python.exe is intact.")
  exit 3
}

$PrevExecPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  & $Selected.Exe @($Selected.Prefix) $CliScript @args
  $CliExit = $LASTEXITCODE
} finally {
  $ErrorActionPreference = $PrevExecPref
}
exit $CliExit
