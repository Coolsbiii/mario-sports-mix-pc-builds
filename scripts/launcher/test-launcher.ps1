# Checks the launcher the way a player's PC runs it: Windows PowerShell 5.1 (what Launch.bat
# starts), building the window with -SelfTest, keeping pictures of it and reading back the
# choices it shows: the play page with no settings file (the defaults) and with settings
# set, the controllers page, and the controls page with a changed key written to
# controllers.ini.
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
Copy-Item "$here\scripts\launcher\assets" (Join-Path $stage 'assets') -Recurse
Copy-Item "$here\scripts\Saves.ps1" $stage
Copy-Item "$here\scripts\controllers.ini" (Join-Path $stage 'controllers.ini')

$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path $ps)) { throw "Windows PowerShell 5.1 not found at $ps" }
$launcher = Join-Path $stage 'Launch.ps1'

function Invoke-SelfTest([string]$name, [string]$ini, [string]$page = '', [string]$keyEdit = '') {
  $iniPath = Join-Path $stage 'launcher.ini'
  if ($ini) { Set-Content $iniPath $ini -Encoding ASCII } elseif (Test-Path $iniPath) { Remove-Item $iniPath -Force }
  $png = Join-Path $stage "$name.png"
  $result = "$png.txt"
  if (Test-Path $result) { Remove-Item $result -Force }
  $psArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $launcher, '-SelfTest', '-Shot', $png)
  if ($page) { $psArgs += @('-Page', $page) }
  if ($keyEdit) { $psArgs += @('-KeyEdit', $keyEdit) }
  $log = @(& $ps @psArgs 2>&1 | ForEach-Object { "$_" })
  $code = $LASTEXITCODE
  $log | ForEach-Object { Write-Host $_ }
  if ($code) { throw "launcher -SelfTest ($name) exited with code $code" }
  # The form writes its summary beside the picture as well as to the console.
  $said = if (Test-Path $result) { (Get-Content -LiteralPath $result -Raw).Trim() } else { '' }
  if (-not $said) { $said = ($log | Where-Object { $_ -match 'selftest:' } | Select-Object -First 1) }
  Write-Host "result: $said"
  if (-not $said -or $said -notmatch 'selftest: ok') { throw "launcher -SelfTest ($name) did not say ok: $said" }
  if (-not (Test-Path $png)) { throw "no picture at $png" }
  $length = (Get-Item $png).Length
  if ($length -lt 3000) { throw "picture too small ($name): $length bytes" }
  return $said
}

$defaults = Invoke-SelfTest 'launcher' ''
if ($defaults -notmatch 'picture=3/1 framelimit=60 fullscreen=False sound=True players=nunchuk,nunchuk,nunchuk,nunchuk') {
  throw "defaults not as built: $defaults"
}
if ($defaults -notmatch 'p1source=both') { throw "default player 1 source not as built: $defaults" }
if ($defaults -notmatch 'p2on=yes,yes,yes') { throw "default players 2-4 not as built: $defaults" }
if ($defaults -notmatch 'keys=29') { throw "default key count not as built: $defaults" }
if ($defaults -notmatch 'art=8') { throw "official art not loaded: $defaults" }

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

$ctl = Invoke-SelfTest 'launcher-controllers' '' 'controllers'
if ($ctl -notmatch 'page=controllers') { throw "controllers page not shown: $ctl" }

$keys = Invoke-SelfTest 'launcher-controls' '' 'controls' 'a=r'
if ($keys -notmatch 'page=controls' -or $keys -notmatch 'key_a=r') { throw "controls page not shown with the new key: $keys" }
$iniLines = Get-Content (Join-Path $stage 'controllers.ini')
if (-not ($iniLines | Where-Object { $_ -match '^a\s*=\s*r\s*$' })) { throw 'controllers.ini has no a = r after -KeyEdit' }
if (-not ($iniLines | Where-Object { $_ -match '^b\s*=\s*backspace\s*$' })) { throw 'controllers.ini lost another key binding' }

# The starters must open the launcher, and play\Play.bat (when the build made one) too.
$launchBat = Get-Content (Join-Path $stage 'Launch.bat') -Raw
if ($launchBat -notmatch 'Launch\.ps1') { throw 'Launch.bat does not start Launch.ps1' }
$playBat = Join-Path $here 'play\Play.bat'
if (Test-Path $playBat) {
  $text = Get-Content $playBat -Raw
  if ($text -notmatch 'Launch\.bat') { throw 'play\Play.bat does not open the launcher' }
}
Write-Host 'launcher selftest ok'
