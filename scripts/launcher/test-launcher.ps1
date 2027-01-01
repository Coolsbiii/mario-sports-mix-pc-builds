# Checks the launcher the way a player's PC runs it: Windows PowerShell 5.1 (what Launch.bat
# starts), building the window with -SelfTest, keeping pictures of it and reading back the
# choices it shows - once with no settings file (the defaults) and once with settings set.
#
#   powershell -NoProfile -File scripts\launcher\test-launcher.ps1
param([string]$Out = 'build\launcher')
$ErrorActionPreference = 'Stop'
# This file lives in scripts\launcher: the repository root is two folders up.
$here = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$stage = Join-Path $here $Out
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force $stage | Out-Null
Copy-Item "$here\scripts\launcher\Launch.ps1" $stage
Copy-Item "$here\scripts\launcher\Launch.bat" $stage
Copy-Item "$here\scripts\Saves.ps1" $stage

$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path $ps)) { throw "Windows PowerShell 5.1 not found at $ps" }
$launcher = Join-Path $stage 'Launch.ps1'

function Invoke-SelfTest([string]$name, [string]$ini) {
  $iniPath = Join-Path $stage 'launcher.ini'
  if ($ini) { Set-Content $iniPath $ini -Encoding ASCII } elseif (Test-Path $iniPath) { Remove-Item $iniPath -Force }
  $png = Join-Path $stage "$name.png"
  $outFile = Join-Path $stage "$name.out"
  $errFile = Join-Path $stage "$name.err"
  $proc = Start-Process -FilePath $ps -NoNewWindow -PassThru `
    -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$launcher`"", '-SelfTest', '-Shot', "`"$png`"") `
    -RedirectStandardOutput $outFile -RedirectStandardError $errFile
  if (-not $proc.WaitForExit(90000)) {
    try { $proc.Kill() } catch { }
    throw "launcher -SelfTest ($name) timed out after 90 s"
  }
  $lines = @()
  if (Test-Path $outFile) { $lines += Get-Content $outFile }
  if (Test-Path $errFile) { $lines += Get-Content $errFile }
  $lines | ForEach-Object { Write-Host $_ }
  if ($proc.ExitCode) { throw "launcher -SelfTest ($name) exited with code $($proc.ExitCode)" }
  $ok = $lines | Where-Object { $_ -match 'selftest: ok' } | Select-Object -First 1
  if (-not $ok) { throw "launcher -SelfTest ($name) did not say ok" }
  if (-not (Test-Path $png)) { throw "no picture at $png" }
  $length = (Get-Item $png).Length
  if ($length -lt 3000) { throw "picture too small ($name): $length bytes" }
  return $ok
}

$defaults = Invoke-SelfTest 'launcher' ''
if ($defaults -notmatch 'picture=3/1 framelimit=60 fullscreen=False sound=True players=nunchuk,nunchuk,nunchuk,nunchuk') {
  throw "defaults not as built: $defaults"
}

$ini = @(
  'picture = 4',
  'fullscreen = yes',
  'sound = no',
  'framelimit = 0',
  'player1 = nunchuk',
  'player2 = classic',
  'player3 = none',
  'player4 = nunchuk'
) -join "`r`n"
$chosen = Invoke-SelfTest 'launcher-settings' $ini
if ($chosen -notmatch 'picture=4 framelimit=0 fullscreen=True sound=False players=nunchuk,classic,none,nunchuk') {
  throw "settings not loaded: $chosen"
}
Remove-Item (Join-Path $stage 'launcher.ini') -Force

# The starters must open the launcher, and play\Play.bat (when the build made one) too.
$launchBat = Get-Content (Join-Path $stage 'Launch.bat') -Raw
if ($launchBat -notmatch 'Launch\.ps1') { throw 'Launch.bat does not start Launch.ps1' }
$playBat = Join-Path $here 'play\Play.bat'
if (Test-Path $playBat) {
  $text = Get-Content $playBat -Raw
  if ($text -notmatch 'Launch\.bat') { throw 'play\Play.bat does not open the launcher' }
}
Write-Host 'launcher selftest ok'
