# Mario Sports Mix launcher: one dark, friendly window with a big PLAY button, pages for
# controllers and an editor for every key binding, then the game with the chosen settings.
# Settings live in launcher.ini beside this script; controller attachments, sources and key
# bindings are written into controllers.ini, so nothing is hand-edited.
# The defaults work out of the box: 3x (how the build was made), windowed, sound on,
# 60 fps (the game's own timing), a Nunchuk on every remote, mouse and keyboard on player 1.
#   -SelfTest [-Shot <png>] [-Page play|controllers|controls] [-KeyEdit <control>=<key>]
# opens the window, saves a picture of it, prints what the window shows and closes without
# starting the game (CI's launcher check uses this).
param([switch]$SelfTest, [string]$Shot = '', [string]$Page = 'play', [string]$KeyEdit = '')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$play = $PSScriptRoot
$configPath = Join-Path $play 'launcher.ini'
$controllersPath = Join-Path $play 'controllers.ini'

# The save tool (Saves.ps1 beside this script): lists, backs up and restores the game's
# saves. Older builds don't carry it, so the save rows only show when it's here.
$savesScript = Join-Path $play 'Saves.ps1'
if (Test-Path -LiteralPath $savesScript) { . $savesScript }

# ------------------------------------------------------------------ option tables

# Graphics quality: a scale the runtime accepts, from 1 (the Wii's own) to 4, or a
# fraction such as 5/2 (gx_draw.c's WII_RECOMP_SCALE). The labels say what they mean.
$pictures = @(
  @{ Label = '1x'; Value = '1'; Desc = 'Wii size - fastest' },
  @{ Label = '2x'; Value = '2'; Desc = 'Fast, a little sharper' },
  @{ Label = '2.5x'; Value = '5/2'; Desc = 'Lighter than 3x' },
  @{ Label = '3x'; Value = '3/1'; Desc = 'Recommended - as built' },
  @{ Label = '4x'; Value = '4'; Desc = 'Sharper - needs a fast graphics card' }
)
# Frame rate: the runtime's WII_RECOMP_FPS_LIMIT (vi.c). 60 is the game's own timing; 0
# unlocks the frame rate so the game runs as fast as the PC draws, with the fps and frame
# time shown in the window's title each second (gx_draw.c, window.c).
$frameRates = @(
  @{ Label = '60'; Value = '60'; Desc = 'Normal - smooth, the game''s own timing' },
  @{ Label = '30'; Value = '30'; Desc = 'Power saver - half the frames' },
  @{ Label = 'Unlimited'; Value = '0'; Desc = 'As fast as the PC can draw' }
)
# Each player's remote: the attachment written into controllers.ini, and its plain name.
$attachValues = @('nunchuk', 'none', 'classic')
$attachLabels = @('Nunchuk', 'Remote', 'Classic')

# The keyboard controls the runtime knows (recomp/runtime/controllers.c), in the order the
# controls page lists them, with the shipped defaults and what each one does in the game.
$keyDefs = @(
  @{ Name = 'a'; Label = 'A'; Group = 'Buttons'; Desc = 'Confirm, pass, shoot' },
  @{ Name = 'b'; Label = 'B'; Group = 'Buttons'; Desc = 'Cancel, back' },
  @{ Name = 'one'; Label = '1'; Group = 'Buttons'; Desc = 'Button 1' },
  @{ Name = 'two'; Label = '2'; Group = 'Buttons'; Desc = 'Button 2' },
  @{ Name = 'shake'; Label = 'Shake'; Group = 'Buttons'; Desc = 'Super shot, recover balance' },
  @{ Name = 'l'; Label = 'L'; Group = 'Buttons'; Desc = 'Classic L' },
  @{ Name = 'r'; Label = 'R'; Group = 'Buttons'; Desc = 'Classic R' },
  @{ Name = 'zl'; Label = 'ZL'; Group = 'Buttons'; Desc = 'Classic ZL' },
  @{ Name = 'zr'; Label = 'ZR'; Group = 'Buttons'; Desc = 'Classic ZR' },
  @{ Name = 'c'; Label = 'C'; Group = 'Buttons'; Desc = 'Nunchuk C' },
  @{ Name = 'z'; Label = 'Z'; Group = 'Buttons'; Desc = 'Nunchuk Z' },
  @{ Name = 'plus'; Label = '+'; Group = 'Buttons'; Desc = 'Pause / menu' },
  @{ Name = 'minus'; Label = '-'; Group = 'Buttons'; Desc = 'Minus' },
  @{ Name = 'home'; Label = 'Home'; Group = 'Buttons'; Desc = 'Home button' },
  @{ Name = 'up'; Label = 'Up'; Group = 'Movement'; Desc = 'D-pad up' },
  @{ Name = 'down'; Label = 'Down'; Group = 'Movement'; Desc = 'D-pad down' },
  @{ Name = 'left'; Label = 'Left'; Group = 'Movement'; Desc = 'D-pad left' },
  @{ Name = 'right'; Label = 'Right'; Group = 'Movement'; Desc = 'D-pad right' },
  @{ Name = 'stick_up'; Label = 'Stick up'; Group = 'Movement'; Desc = 'Analog stick up' },
  @{ Name = 'stick_down'; Label = 'Stick down'; Group = 'Movement'; Desc = 'Analog stick down' },
  @{ Name = 'stick_left'; Label = 'Stick left'; Group = 'Movement'; Desc = 'Analog stick left' },
  @{ Name = 'stick_right'; Label = 'Stick right'; Group = 'Movement'; Desc = 'Analog stick right' },
  @{ Name = 'next_attachment'; Label = 'Next remote'; Group = 'Extras'; Desc = 'Switch remote type in game' },
  @{ Name = 'motionplus'; Label = 'MotionPlus'; Group = 'Extras'; Desc = 'Toggle Wii MotionPlus' },
  @{ Name = 'board'; Label = 'Board step'; Group = 'Extras'; Desc = 'Step on the Balance Board' },
  @{ Name = 'lean_left'; Label = 'Lean left'; Group = 'Extras'; Desc = 'Balance Board lean left' },
  @{ Name = 'lean_right'; Label = 'Lean right'; Group = 'Extras'; Desc = 'Balance Board lean right' },
  @{ Name = 'lean_forward'; Label = 'Lean forward'; Group = 'Extras'; Desc = 'Balance Board lean forward' },
  @{ Name = 'lean_back'; Label = 'Lean back'; Group = 'Extras'; Desc = 'Balance Board lean back' }
)
$keyDefaults = @{
  up = 'w, up'; down = 's, down'; left = 'a, left'; right = 'd, right'
  a = 'e, enter'; b = 'backspace'; one = '1'; two = '2'; plus = 'equal'; minus = 'minus'; home = 'h'
  l = 'x'; r = 'c'; zl = 'z'; zr = 'v'; c = 'c'; z = 'z'
  stick_up = 'w, up'; stick_down = 's, down'; stick_left = 'a, left'; stick_right = 'd, right'
  shake = 'q'; next_attachment = 'f2'; motionplus = 'f3'; board = 'space'
  lean_left = 'none'; lean_right = 'none'; lean_forward = 'none'; lean_back = 'none'
}

# The controller's buttons by position (SDL's standard layout, pads.c) and what each one
# does in the game for a Wii Remote (upright, with or without a Nunchuk) and a Classic
# Controller (pad_map.c). The pad mapping is the runtime's, by position: every pad works,
# whatever its buttons print on it - the labels below follow the chosen family.
$padControls = @(
  @{ Id = 'face_right'; Face = 'FaceRight'; Remote = 'A - confirm, pass, shoot'; Classic = 'A - confirm, pass, shoot' },
  @{ Id = 'face_down'; Face = 'FaceDown'; Remote = 'B - cancel, back'; Classic = 'B - cancel, back' },
  @{ Id = 'face_left'; Face = 'FaceLeft'; Remote = '1 - button 1'; Classic = '2 - button 2' },
  @{ Id = 'face_top'; Face = 'FaceTop'; Remote = '2 - button 2'; Classic = '1 - button 1' },
  @{ Id = 'trigger_r'; Face = 'TriggerR'; Remote = 'B - cancel, back'; Classic = 'ZR - Classic ZR' },
  @{ Id = 'trigger_l'; Face = 'TriggerL'; Remote = 'Z - Nunchuk Z'; Classic = 'ZL - Classic ZL' },
  @{ Id = 'shoulder_r'; Face = 'ShoulderR'; Remote = 'Shake - super shot'; Classic = 'R - Classic R' },
  @{ Id = 'shoulder_l'; Face = 'ShoulderL'; Remote = 'C - Nunchuk C'; Classic = 'L - Classic L' },
  @{ Id = 'dpad'; Face = 'Dpad'; Remote = 'D-pad - move and menus'; Classic = 'D-pad - move and menus' },
  @{ Id = 'start'; Face = 'Start'; Remote = '+ - pause / menu'; Classic = '+ - pause / menu' },
  @{ Id = 'back'; Face = 'Back'; Remote = '- - minus'; Classic = '- - minus' },
  @{ Id = 'guide'; Face = 'Guide'; Remote = 'Home'; Classic = 'Home' }
)

# ------------------------------------------------------------------ settings

$settings = @{
  picture = '3/1'
  fullscreen = 'no'
  sound = 'yes'
  framelimit = '60'
  player1 = 'nunchuk'
  player2 = 'nunchuk'
  player3 = 'nunchuk'
  player4 = 'nunchuk'
  player1source = 'both'
  player2pad = 'yes'
  player3pad = 'yes'
  player4pad = 'yes'
  padfamily = 'auto'
}

function Read-Config {
  if (-not (Test-Path $configPath)) { return }
  foreach ($line in [IO.File]::ReadAllLines($configPath)) {
    $content = ($line -replace '#.*$', '').Trim()
    if (-not $content) { continue }
    $parts = $content -split '=', 2
    if ($parts.Count -ne 2) { continue }
    $key = $parts[0].Trim().ToLower()
    $value = $parts[1].Trim().ToLower()
    switch ($key) {
      'picture'        { if ($pictures.Value -contains $value) { $settings.picture = $value } }
      'fullscreen'     { if ($value -in 'yes', 'no') { $settings.fullscreen = $value } }
      'sound'          { if ($value -in 'yes', 'no') { $settings.sound = $value } }
      'framelimit'     { if ($frameRates.Value -contains $value) { $settings.framelimit = $value } }
      'player1'        { if ($attachValues -contains $value) { $settings.player1 = $value } }
      'player2'        { if ($attachValues -contains $value) { $settings.player2 = $value } }
      'player3'        { if ($attachValues -contains $value) { $settings.player3 = $value } }
      'player4'        { if ($attachValues -contains $value) { $settings.player4 = $value } }
      'player1source'  { if ($value -in 'kb', 'pad', 'both') { $settings.player1source = $value } }
      'player2pad'     { if ($value -in 'yes', 'no') { $settings.player2pad = $value } }
      'player3pad'     { if ($value -in 'yes', 'no') { $settings.player3pad = $value } }
      'player4pad'     { if ($value -in 'yes', 'no') { $settings.player4pad = $value } }
      'padfamily'      { if ($value -in 'auto', 'xbox', 'playstation', 'switch') { $settings.padfamily = $value } }
    }
  }
}

function Save-Config {
  $lines = @(
    '# Mario Sports Mix launcher settings. Delete this file to go back to the defaults.',
    '# picture is a scale from 1 (the Wii''s own) to 4: 1, 2, 5/2, 3/1 or 4.',
    "picture = $($settings.picture)",
    "fullscreen = $($settings.fullscreen)",
    "sound = $($settings.sound)",
    '# framelimit is WII_RECOMP_FPS_LIMIT: 60 (the game''s own), 30, or 0 for unlimited.',
    "framelimit = $($settings.framelimit)",
    '# player1source: kb (keyboard and mouse), pad (gamepad) or both.',
    "player1source = $($settings.player1source)",
    "player2pad = $($settings.player2pad)",
    "player3pad = $($settings.player3pad)",
    "player4pad = $($settings.player4pad)",
    "padfamily = $($settings.padfamily)"
  )
  for ($p = 1; $p -le 4; $p++) { $lines += "player$p = $($settings["player$p"])" }
  [IO.File]::WriteAllLines($configPath, $lines)
}

# ------------------------------------------------------------------ controllers.ini

# Sets one key in a section of the runtime's controllers.ini. The file the game writes has
# every setting commented out at its default, so a commented line is the one to fill in;
# everything else (key bindings, the other players) is left exactly as it is. The runtime
# names the line and stops on a line it can't read, which is why the value is checked here.
function Set-ControllerSetting([string]$section, [string]$key, [string]$value) {
  $lines = @()
  if (Test-Path $controllersPath) { $lines = [IO.File]::ReadAllLines($controllersPath) }
  $out = New-Object System.Collections.Generic.List[string]
  $inside = $false
  $done = $false
  foreach ($line in $lines) {
    $content = $line.Trim()
    if ($content.StartsWith('[')) {
      if ($inside -and -not $done) { $out.Add("$key = $value"); $done = $true }
      $inside = ($content -eq "[$section]")
      $out.Add($line)
      continue
    }
    if ($inside -and -not $done -and $content -match "^#?\s*$key\s*=") {
      $out.Add("$key = $value")
      $done = $true
      continue
    }
    $out.Add($line)
  }
  if ($inside -and -not $done) { $out.Add("$key = $value"); $done = $true }
  if (-not $done) { $out.Add("[$section]"); $out.Add("$key = $value") }
  [IO.File]::WriteAllLines($controllersPath, $out)
}

function Apply-Controllers {
  for ($p = 1; $p -le 4; $p++) { Set-ControllerSetting "player$p" 'attachment' $settings["player$p"] }
  # Player 1: keyboard and mouse, gamepad, or both. Players 2-4: gamepad or off.
  $p1 = 'keyboard, mouse, pad'
  if ($settings.player1source -eq 'kb') { $p1 = 'keyboard, mouse' }
  elseif ($settings.player1source -eq 'pad') { $p1 = 'pad' }
  Set-ControllerSetting 'player1' 'source' $p1
  for ($p = 2; $p -le 4; $p++) {
    $src = 'none'
    if ($settings["player${p}pad"] -eq 'yes') { $src = 'pad' }
    Set-ControllerSetting "player$p" 'source' $src
  }
}

# The key bindings as they stand in controllers.ini (or the shipped defaults only when the
# file isn't there yet: the runtime would write its own defaults then).
$script:keyValues = @{}
function Read-KeyBindings {
  foreach ($def in $keyDefs) { $script:keyValues[$def.Name] = $keyDefaults[$def.Name] }
  if (-not (Test-Path $controllersPath)) { return }
  $inside = $false
  foreach ($line in [IO.File]::ReadAllLines($controllersPath)) {
    $content = $line.Trim()
    if ($content.StartsWith('[')) { $inside = ($content -eq '[keys]'); continue }
    if (-not $inside) { continue }
    $m = [regex]::Match($content, '^([a-z_]+)\s*=\s*(.*)$')
    if ($m.Success -and $script:keyValues.ContainsKey($m.Groups[1].Value)) {
      $script:keyValues[$m.Groups[1].Value] = $m.Groups[2].Value.Trim()
    }
  }
}

function Get-KeysFor([string]$control) {
  if ($script:keyValues.ContainsKey($control)) { return $script:keyValues[$control] }
  return $keyDefaults[$control]
}

# The key a keypress is, as the name the runtime's controllers.ini takes (letters, digits,
# f1-f12, or a name such as enter, space or left_shift). $null when it isn't one of them.
function KeyToRuntimeName($keyCode) {
  $k = [int]$keyCode
  if ($k -ge [int][System.Windows.Forms.Keys]::A -and $k -le [int][System.Windows.Forms.Keys]::Z) {
    return [string][char]([int][char]'a' + ($k - [int][System.Windows.Forms.Keys]::A))
  }
  if ($k -ge [int][System.Windows.Forms.Keys]::D0 -and $k -le [int][System.Windows.Forms.Keys]::D9) {
    return [string]([int]$k - [int][System.Windows.Forms.Keys]::D0)
  }
  if ($k -ge [int][System.Windows.Forms.Keys]::F1 -and $k -le [int][System.Windows.Forms.Keys]::F12) {
    return 'f' + (1 + $k - [int][System.Windows.Forms.Keys]::F1)
  }
  $map = @{
    Up = 'up'; Down = 'down'; Left = 'left'; Right = 'right'; Enter = 'enter'; Backspace = 'backspace'
    Space = 'space'; Tab = 'tab'; Escape = 'escape'; OemMinus = 'minus'; Oemplus = 'equal'
    Oemcomma = 'comma'; OemPeriod = 'period'; OemQuestion = 'slash'; Oem1 = 'semicolon'; OemQuotes = 'apostrophe'
    OemOpenBrackets = 'left_bracket'; OemCloseBrackets = 'right_bracket'; OemPipe = 'backslash'; Oemtilde = 'grave'
    LShiftKey = 'left_shift'; RShiftKey = 'right_shift'; LControlKey = 'left_control'; RControlKey = 'right_control'
    LMenu = 'left_alt'; RMenu = 'right_alt'; Insert = 'insert'; Delete = 'delete'; Home = 'home_key'; End = 'end'
    PageUp = 'page_up'; PageDown = 'page_down'
  }
  $name = [string]$keyCode
  if ($map.ContainsKey($name)) { return $map[$name] }
  return $null
}

# A key name as a small keycap shows it.
function Format-KeyName([string]$name) {
  $n = $name.Trim().ToLower()
  switch ($n) {
    'none' { return [string][char]0x2014 }
    'up' { return [string][char]0x2191 }
    'down' { return [string][char]0x2193 }
    'left' { return [string][char]0x2190 }
    'right' { return [string][char]0x2192 }
    'enter' { return 'Enter' }
    'backspace' { return 'Bksp' }
    'space' { return 'Space' }
    'tab' { return 'Tab' }
    'escape' { return 'Esc' }
    'minus' { return '-' }
    'equal' { return '=' }
    'comma' { return ',' }
    'period' { return '.' }
    'slash' { return '/' }
    'semicolon' { return ';' }
    'apostrophe' { return "'" }
    'left_bracket' { return '[' }
    'right_bracket' { return ']' }
    'backslash' { return '\' }
    'grave' { return '`' }
    'left_shift' { return 'L Shift' }
    'right_shift' { return 'R Shift' }
    'left_control' { return 'L Ctrl' }
    'right_control' { return 'R Ctrl' }
    'left_alt' { return 'L Alt' }
    'right_alt' { return 'R Alt' }
    'insert' { return 'Ins' }
    'delete' { return 'Del' }
    'home_key' { return 'Home' }
    'end' { return 'End' }
    'page_up' { return 'PgUp' }
    'page_down' { return 'PgDn' }
  }
  if ($n.Length -eq 1) { return $n.ToUpper() }
  if ($n.Length -le 3 -and $n.StartsWith('f')) { return $n.ToUpper() }
  return $name
}

# ------------------------------------------------------------------ gamepads

# The gamepads Windows sees now, by name (the DirectInput names the registry keeps plus the
# plug-and-play names), with what family each one is so the drawing labels its buttons the
# way that pad prints them. Virtual adapters (Hyper-V, network) are left out.
function Get-Gamepads {
  $found = New-Object System.Collections.Generic.List[object]
  $seen = @{}
  $names = New-Object System.Collections.Generic.List[string]
  try {
    $base = 'HKLM:\SYSTEM\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM'
    if (Test-Path $base) {
      foreach ($key in @(Get-ChildItem $base -ErrorAction SilentlyContinue)) {
        $props = Get-ItemProperty $key.PSPath -ErrorAction SilentlyContinue
        if ($props -and $props.OEMName) { $names.Add([string]$props.OEMName) }
      }
    }
  } catch {}
  try {
    $patterns = 'xbox|dualsense|dualshock|wireless controller|pro controller|joy-?con|gamepad|game controller|8bitdo|nintendo switch'
    $not = 'hyper-v|virtual switch|extension adapter|ethernet|802\.11|wi-fi|bluetooth adapter|usb composite|usb root'
    foreach ($dev in @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -and $_.Name -match $patterns -and $_.Name -notmatch $not })) {
      $names.Add([string]$dev.Name)
    }
  } catch {}
  foreach ($name in $names) {
    $clean = $name.Trim()
    if (-not $clean -or $seen.ContainsKey($clean.ToLower())) { continue }
    $seen[$clean.ToLower()] = $true
    $found.Add(@{ Name = $clean; Family = (Get-PadFamily $clean) })
  }
  return $found
}

function Get-PadFamily([string]$name) {
  $n = $name.ToLower()
  if ($n -match 'dualsense|dualshock|wireless controller|playstation|sony|ps[45]') { return 'playstation' }
  if ($n -match 'xbox|xinput|microsoft') { return 'xbox' }
  if ($n -match 'pro controller|joy-?con|nintendo switch|nintendo') { return 'switch' }
  return 'other'
}

# Labels for a pad family: what the buttons print on that pad, by position.
function Get-FamilyLabels([string]$family) {
  if ($family -eq 'playstation') {
    return @{ Name = 'PlayStation'; FaceTop = [string][char]0x25B3; FaceRight = [string][char]0x25CB; FaceDown = [string][char]0x2715; FaceLeft = [string][char]0x25A1
      TriggerL = 'L2'; TriggerR = 'R2'; ShoulderL = 'L1'; ShoulderR = 'R1'; Start = 'Opt'; Back = 'Cre'; Guide = 'PS'; Dpad = 'D-pad' }
  }
  if ($family -eq 'switch') {
    return @{ Name = 'Switch'; FaceTop = 'X'; FaceRight = 'A'; FaceDown = 'B'; FaceLeft = 'Y'
      TriggerL = 'ZL'; TriggerR = 'ZR'; ShoulderL = 'L'; ShoulderR = 'R'; Start = '+'; Back = '-'; Guide = 'Home'; Dpad = 'D-pad' }
  }
  if ($family -eq 'other') {
    return @{ Name = 'controller'; FaceTop = 'Top'; FaceRight = 'Right'; FaceDown = 'Bottom'; FaceLeft = 'Left'
      TriggerL = 'LT'; TriggerR = 'RT'; ShoulderL = 'LB'; ShoulderR = 'RB'; Start = 'Start'; Back = 'Back'; Guide = 'Home'; Dpad = 'D-pad' }
  }
  return @{ Name = 'Xbox'; FaceTop = 'Y'; FaceRight = 'B'; FaceDown = 'A'; FaceLeft = 'X'
    TriggerL = 'LT'; TriggerR = 'RT'; ShoulderL = 'LB'; ShoulderR = 'RB'; Start = 'Menu'; Back = 'View'; Guide = 'Guide'; Dpad = 'D-pad' }
}

Read-Config
Read-KeyBindings

# ------------------------------------------------------------------ colours and drawing

$ink = [System.Drawing.Color]::FromArgb(15, 18, 26)
$panelColor = [System.Drawing.Color]::FromArgb(24, 29, 40)
$raised = [System.Drawing.Color]::FromArgb(34, 41, 56)
$raisedHot = [System.Drawing.Color]::FromArgb(47, 57, 77)
$lineColor = [System.Drawing.Color]::FromArgb(52, 62, 82)
$textColor = [System.Drawing.Color]::FromArgb(242, 245, 250)
$muted = [System.Drawing.Color]::FromArgb(154, 166, 184)
$accent = [System.Drawing.Color]::FromArgb(224, 36, 44)
$accentHot = [System.Drawing.Color]::FromArgb(255, 59, 67)
$gold = [System.Drawing.Color]::FromArgb(255, 185, 62)
$green = [System.Drawing.Color]::FromArgb(37, 194, 104)
$greenHot = [System.Drawing.Color]::FromArgb(48, 214, 120)
$chipColor = [System.Drawing.Color]::FromArgb(58, 70, 94)

$script:bodyFamily = 'Segoe UI'
$script:displayFamily = 'Segoe UI'
try {
  $installed = @((New-Object System.Drawing.Text.InstalledFontCollection).Families | ForEach-Object { $_.Name })
  if ($installed -contains 'Bahnschrift') { $script:displayFamily = 'Bahnschrift' }
  elseif ($installed -contains 'Segoe UI Semibold') { $script:displayFamily = 'Segoe UI Semibold' }
} catch {}

function New-Font([double]$size, [bool]$bold = $false, [bool]$display = $false) {
  $fam = $script:bodyFamily
  if ($display) { $fam = $script:displayFamily }
  $style = [System.Drawing.FontStyle]::Regular
  if ($bold) { $style = [System.Drawing.FontStyle]::Bold }
  return New-Object System.Drawing.Font -ArgumentList $fam, $size, $style
}

function New-RoundPath([single]$x, [single]$y, [single]$w, [single]$h, [single]$r) {
  $path = New-Object System.Drawing.Drawing2D.GraphicsPath
  if ($r -le 0 -or $w -le 1 -or $h -le 1) {
    $path.AddRectangle((New-Object System.Drawing.RectangleF -ArgumentList $x, $y, $w, $h))
    return $path
  }
  $d = [single]($r * 2)
  if ($d -gt $w) { $d = $w }
  if ($d -gt $h) { $d = $h }
  $path.AddArc($x, $y, $d, $d, 180, 90)
  $path.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
  $path.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
  $path.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
  $path.CloseFigure()
  return $path
}

function Set-Round($ctrl, [int]$radius) {
  $gp = New-RoundPath ([single]0) ([single]0) ([single]$ctrl.Width) ([single]$ctrl.Height) ([single]$radius)
  $ctrl.Region = New-Object System.Drawing.Region -ArgumentList $gp
  $gp.Dispose()
}

# ------------------------------------------------------------------ official art

# Nintendo's own Mario Sports Mix logo, cover, character art and official controller
# renders ride beside the launcher in assets\. A missing or unreadable file just leaves
# that one picture out, so the window still opens from an older copy without them.
$artDir = Join-Path $play 'assets'
$script:art = @{}
$artNames = @('msm-logo.png', 'msm-mario.png', 'msm-peach.png', 'msm-boxart.png', 'msm-icon.png',
  'pad-xbox.png', 'pad-playstation.png', 'pad-switch.png')

function Load-Art {
  foreach ($name in $artNames) {
    $img = $null
    $path = Join-Path $artDir $name
    if (Test-Path -LiteralPath $path) {
      try { $img = [System.Drawing.Image]::FromFile($path) } catch { $img = $null }
    }
    $script:art[$name] = $img
  }
}

function Get-Art([string]$name) {
  if ($script:art.ContainsKey($name)) { return $script:art[$name] }
  return $null
}

# The box an image fills inside a frame without stretching it, or $null when the art
# didn't come with this copy of the launcher.
function Get-ArtFit([string]$name, [int]$x, [int]$y, [int]$w, [int]$h) {
  $img = Get-Art $name
  if (-not $img -or $img.Width -le 0 -or $img.Height -le 0) { return $null }
  $scale = [Math]::Min($w / $img.Width, $h / $img.Height)
  $dw = [int]($img.Width * $scale)
  $dh = [int]($img.Height * $scale)
  if ($dw -lt 1 -or $dh -lt 1) { return $null }
  return @{
    Image = $img
    X = $x + [int](($w - $dw) / 2)
    Y = $y + [int](($h - $dh) / 2)
    W = $dw
    H = $dh
  }
}

function Draw-Art($g, [string]$name, [int]$x, [int]$y, [int]$w, [int]$h) {
  $fit = Get-ArtFit $name $x $y $w $h
  if (-not $fit) { return $false }
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $rect = New-Object System.Drawing.Rectangle $fit.X, $fit.Y, $fit.W, $fit.H
  $g.DrawImage($fit.Image, $rect)
  return $true
}

function Draw-ArtRounded($g, [string]$name, [int]$x, [int]$y, [int]$w, [int]$h, [int]$radius) {
  $fit = Get-ArtFit $name $x $y $w $h
  if (-not $fit) { return $false }
  $gp = New-RoundPath ([single]$fit.X) ([single]$fit.Y) ([single]$fit.W) ([single]$fit.H) ([single]$radius)
  $state = $g.Save()
  $g.SetClip($gp)
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $rect = New-Object System.Drawing.Rectangle $fit.X, $fit.Y, $fit.W, $fit.H
  $g.DrawImage($fit.Image, $rect)
  $g.Restore($state)
  $gp.Dispose()
  return $true
}

# A framed picture panel: the cover art in the sidebar, or an official controller tile.
function New-ArtPanel($parent, [int]$x, [int]$y, [int]$w, [int]$h, [string]$name, [int]$radius = 10) {
  $p = New-Object System.Windows.Forms.Panel
  $p.Location = New-Object System.Drawing.Point $x, $y
  $p.Size = New-Object System.Drawing.Size $w, $h
  $p.BackColor = $parent.BackColor
  $p.Tag = @{ Name = $name; Radius = $radius }
  $p.Add_Paint({
    param($s, $e)
    $g = $e.Graphics
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    if (Draw-ArtRounded $g ([string]$s.Tag.Name) 0 0 $s.Width $s.Height ([int]$s.Tag.Radius)) {
      $edge = New-RoundPath ([single]0.5) ([single]0.5) ([single]($s.Width - 1.5)) ([single]($s.Height - 1.5)) ([single]$s.Tag.Radius)
      $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(70, 255, 255, 255)), 1
      $g.DrawPath($pen, $edge)
      $pen.Dispose()
      $edge.Dispose()
    }
  })
  $parent.Controls.Add($p)
  return $p
}

# An official controller on a light product tile, with its family name underneath.
function New-OfficialPadTile($parent, [int]$x, [int]$y, [int]$w, [string]$name, [string]$caption) {
  $tileH = 72
  $p = New-Object System.Windows.Forms.Panel
  $p.Location = New-Object System.Drawing.Point $x, $y
  $p.Size = New-Object System.Drawing.Size $w, $tileH
  $p.BackColor = $parent.BackColor
  $p.Tag = @{ Name = $name; Caption = $caption }
  $p.Add_Paint({
    param($s, $e)
    $g = $e.Graphics
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $gp = New-RoundPath 0 0 ([single]$s.Width) ([single]54) 10
    $light = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(238, 241, 247))
    $g.FillPath($light, $gp)
    $light.Dispose()
    $state = $g.Save()
    $g.SetClip($gp)
    $null = Draw-Art $g ([string]$s.Tag.Name) 4 3 ([int]($s.Width - 8)) 48
    $g.Restore($state)
    $gp.Dispose()
    $f = New-Font 7.5 $true
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = 'Center'
    $sf.LineAlignment = 'Center'
    $br = New-Object System.Drawing.SolidBrush $muted
    $g.DrawString([string]$s.Tag.Caption, $f, $br, (New-Object System.Drawing.RectangleF 0, 56, $s.Width, 15), $sf)
    $br.Dispose()
    $sf.Dispose()
    $f.Dispose()
  })
  $parent.Controls.Add($p)
  return $p
}

Load-Art

function New-Label($parent, [int]$x, [int]$y, [string]$text, [double]$size = 10, [bool]$bold = $false, $color = $null, [bool]$display = $false) {
  $lbl = New-Object System.Windows.Forms.Label
  $lbl.Text = $text
  $lbl.AutoSize = $true
  $lbl.Location = New-Object System.Drawing.Point $x, $y
  $lbl.Font = New-Font $size $bold $display
  $lbl.BackColor = $parent.BackColor
  if ($color) { $lbl.ForeColor = $color } else { $lbl.ForeColor = $textColor }
  $parent.Controls.Add($lbl)
  return $lbl
}

function New-Card($parent, [int]$x, [int]$y, [int]$w, [int]$h, [string]$title = '', [string]$sub = '') {
  $card = New-Object System.Windows.Forms.Panel
  $card.Location = New-Object System.Drawing.Point $x, $y
  $card.Size = New-Object System.Drawing.Size $w, $h
  $card.BackColor = $panelColor
  Set-Round $card 16
  $card.Add_Paint({
    param($s, $e)
    $g = $e.Graphics
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $gp = New-RoundPath ([single]0.5) ([single]0.5) ([single]($s.Width - 1.5)) ([single]($s.Height - 1.5)) ([single]16)
    $pen = New-Object System.Drawing.Pen $lineColor, 1
    $g.DrawPath($pen, $gp)
    $pen.Dispose()
    $gp.Dispose()
  })
  $parent.Controls.Add($card)
  if ($title) { [void](New-Label $card 16 12 $title 11 $true $textColor) }
  if ($sub) { [void](New-Label $card 16 36 $sub 8.5 $false $muted) }
  return $card
}

function Update-Segmented($seg) {
  $t = $seg.Tag
  foreach ($b in $t.Buttons) {
    if ([string]$b.Tag -eq [string]$t.Selected) {
      $b.BackColor = $accent
      $b.ForeColor = [System.Drawing.Color]::White
    } else {
      $b.BackColor = $raised
      $b.ForeColor = $muted
    }
  }
}

function New-Segmented($parent, [int]$x, [int]$y, [int]$w, [int]$h, $labels, $values, [string]$selected, $onPick, $context = $null) {
  $seg = New-Object System.Windows.Forms.Panel
  $seg.Location = New-Object System.Drawing.Point $x, $y
  $seg.Size = New-Object System.Drawing.Size $w, $h
  $seg.BackColor = $raised
  Set-Round $seg 12
  $seg.Tag = @{ Labels = $labels; Values = $values; Selected = $selected; OnPick = $onPick; Context = $context; Buttons = @() }
  $n = $labels.Count
  $pad = 4
  $bw = [int](($w - (2 * $pad)) / $n)
  for ($i = 0; $i -lt $n; $i++) {
    $b = New-Object System.Windows.Forms.Button
    $b.Text = [string]$labels[$i]
    $b.Tag = [string]$values[$i]
    $b.FlatStyle = 'Flat'
    $b.FlatAppearance.BorderSize = 0
    $b.Font = New-Font 8.5 $true
    $b.Cursor = [System.Windows.Forms.Cursors]::Hand
    $b.Location = New-Object System.Drawing.Point ($pad + $i * $bw), $pad
    $b.Size = New-Object System.Drawing.Size ($bw - 2), ($h - 2 * $pad)
    $b.BackColor = $raised
    $b.ForeColor = $muted
    Set-Round $b 9
    $b.Add_Click({
      $seg2 = $this.Parent
      $seg2.Tag.Selected = [string]$this.Tag
      Update-Segmented $seg2
      if ($seg2.Tag.OnPick) { & ($seg2.Tag.OnPick) ([string]$this.Tag) $seg2.Tag.Context }
    })
    $seg.Controls.Add($b)
    $seg.Tag.Buttons += $b
  }
  Update-Segmented $seg
  $parent.Controls.Add($seg)
  return $seg
}

function New-Toggle($parent, [int]$x, [int]$y, [int]$w, [string]$label, [bool]$checked, $onChange) {
  $row = New-Object System.Windows.Forms.Panel
  $row.Location = New-Object System.Drawing.Point $x, $y
  $row.Size = New-Object System.Drawing.Size $w, 34
  $row.BackColor = $parent.BackColor
  $row.Tag = @{ Checked = $checked; OnChange = $onChange }
  $row.Add_Paint({
    param($s, $e)
    $g = $e.Graphics
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $on = [bool]$s.Tag.Checked
    $bg = $lineColor
    if ($on) { $bg = $green }
    $gp = New-RoundPath 0 8 46 22 11
    $brush = New-Object System.Drawing.SolidBrush $bg
    $g.FillPath($brush, $gp)
    $brush.Dispose()
    $gp.Dispose()
    $cx = 12
    if ($on) { $cx = 34 }
    $kb = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
    $g.FillEllipse($kb, $cx, 11, 16, 16)
    $kb.Dispose()
  })
  $row.Add_Click({
    $this.Tag.Checked = -not [bool]$this.Tag.Checked
    $this.Invalidate()
    if ($this.Tag.OnChange) { & ($this.Tag.OnChange) ([bool]$this.Tag.Checked) }
  })
  $lbl = New-Object System.Windows.Forms.Label
  $lbl.Text = $label
  $lbl.AutoSize = $true
  $lbl.Location = New-Object System.Drawing.Point 58, 6
  $lbl.Font = New-Font 9.5
  $lbl.ForeColor = $textColor
  $lbl.BackColor = $parent.BackColor
  $lbl.Tag = $row
  $lbl.Add_Click({
    $r = $this.Tag
    $r.Tag.Checked = -not [bool]$r.Tag.Checked
    $r.Invalidate()
    if ($r.Tag.OnChange) { & ($r.Tag.OnChange) ([bool]$r.Tag.Checked) }
  })
  $row.Controls.Add($lbl)
  $parent.Controls.Add($row)
  return $row
}

function New-FlatButton($parent, [int]$x, [int]$y, [int]$w, [int]$h, [string]$text, [string]$style = 'ghost') {
  $b = New-Object System.Windows.Forms.Button
  $b.Text = $text
  $b.Font = New-Font 10 $true
  $b.FlatStyle = 'Flat'
  $b.FlatAppearance.BorderSize = 0
  $b.Cursor = [System.Windows.Forms.Cursors]::Hand
  $b.Location = New-Object System.Drawing.Point $x, $y
  $b.Size = New-Object System.Drawing.Size $w, $h
  if ($style -eq 'play') {
    $b.BackColor = $green
    $b.ForeColor = [System.Drawing.Color]::White
    $b.Font = New-Font 15 $true $true
  } elseif ($style -eq 'accent') {
    $b.BackColor = $accent
    $b.ForeColor = [System.Drawing.Color]::White
  } else {
    $b.BackColor = $raised
    $b.ForeColor = $textColor
  }
  Set-Round $b 10
  $b.Tag = @{ Base = $b.BackColor; Style = $style }
  $b.Add_MouseEnter({
    if ($this.Tag.Style -eq 'play') { $this.BackColor = $greenHot }
    elseif ($this.Tag.Style -eq 'accent') { $this.BackColor = $accentHot }
    else { $this.BackColor = $raisedHot }
  })
  $b.Add_MouseLeave({ $this.BackColor = $this.Tag.Base })
  $parent.Controls.Add($b)
  return $b
}

# ------------------------------------------------------------------ the window

$form = New-Object System.Windows.Forms.Form
$form.Text = 'Mario Sports Mix'
$form.ClientSize = New-Object System.Drawing.Size -ArgumentList 1004, 672
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.BackColor = $ink
$form.Font = New-Font 10
# The game's own Mario icon as the window and taskbar icon when the art came with us.
try {
  $iconArt = Get-Art 'msm-icon.png'
  if ($iconArt) { $form.Icon = [System.Drawing.Icon]::FromHandle($iconArt.GetHicon()) }
} catch {}
$form.KeyPreview = $true
$tips = New-Object System.Windows.Forms.ToolTip
$tips.AutoPopDelay = 9000

# ----- sidebar
$sidebar = New-Object System.Windows.Forms.Panel
$sidebar.Dock = 'Left'
$sidebar.Width = 170
$sidebar.BackColor = [System.Drawing.Color]::FromArgb(11, 13, 20)
$sidebar.Add_Paint({
  param($s, $e)
  $g = $e.Graphics
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $brush = New-Object System.Drawing.SolidBrush $accent
  $gp = New-RoundPath 18 22 40 40 13
  $g.FillPath($brush, $gp)
  $brush.Dispose()
  $gp.Dispose()
  if (-not (Draw-Art $g 'msm-icon.png' 22 26 32 32)) {
    $f = New-Font 15 $true $true
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = 'Center'
    $sf.LineAlignment = 'Center'
    $tf = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
    $g.DrawString('M', $f, $tf, (New-Object System.Drawing.RectangleF 18, 22, 40, 40), $sf)
    $tf.Dispose()
    $sf.Dispose()
    $f.Dispose()
  }
  $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(30, 36, 50)), 1
  $g.DrawLine($pen, 20, 566, 150, 566)
  $pen.Dispose()
})
$form.Controls.Add($sidebar)
[void](New-Label $sidebar 68 28 'SPORTS MIX' 10.5 $true $textColor $true)
[void](New-Label $sidebar 68 46 'PC port' 8 $false $muted)

$script:navButtons = @{}
$navItems = @(
  @{ Key = 'play'; Label = 'PLAY' },
  @{ Key = 'controllers'; Label = 'CONTROLLERS' },
  @{ Key = 'controls'; Label = 'CONTROLS' }
)
$navY = 98
foreach ($item in $navItems) {
  $nb = New-Object System.Windows.Forms.Button
  $nb.Text = $item.Label
  $nb.Tag = $item.Key
  $nb.TextAlign = 'MiddleLeft'
  $nb.FlatStyle = 'Flat'
  $nb.FlatAppearance.BorderSize = 0
  $nb.Font = New-Font 10 $true
  $nb.Cursor = [System.Windows.Forms.Cursors]::Hand
  $nb.Location = New-Object System.Drawing.Point 14, $navY
  $nb.Size = New-Object System.Drawing.Size 142, 44
  $nb.BackColor = $sidebar.BackColor
  $nb.ForeColor = $muted
  $nb.Padding = New-Object System.Windows.Forms.Padding -ArgumentList 14, 0, 0, 0
  $nb.Add_Click({ Show-Page ([string]$this.Tag) })
  $sidebar.Controls.Add($nb)
  $script:navButtons[$item.Key] = $nb
  $navY += 52
}
[void](New-Label $sidebar 20 578 'Settings save by themselves.' 8 $false ([System.Drawing.Color]::FromArgb(110, 122, 142)))
[void](New-Label $sidebar 20 594 'Native PC port' 8 $true ([System.Drawing.Color]::FromArgb(110, 122, 142)))
# Nintendo's own cover, the game's face in the rail.
[void](New-ArtPanel $sidebar 16 292 138 196 'msm-boxart.png' 12)

# ----- bottom bar
$bottom = New-Object System.Windows.Forms.Panel
$bottom.Location = New-Object System.Drawing.Point 170, 614
$bottom.Size = New-Object System.Drawing.Size 834, 56
$bottom.BackColor = $ink
$form.Controls.Add($bottom)
[void](New-Label $bottom 8 18 'Enter - play    F11 - full screen in game    Esc - close this window' 8.5 $false $muted)
$closeButton = New-FlatButton $bottom 730 8 92 36 'Close' 'ghost'
$closeButton.Add_Click({ $form.Close() })

# ----- pages container
$pages = New-Object System.Windows.Forms.Panel
$pages.Location = New-Object System.Drawing.Point 178, 10
$pages.Size = New-Object System.Drawing.Size 818, 600
$pages.BackColor = $ink
$form.Controls.Add($pages)

$pagePanels = @{}
foreach ($name in @('play', 'controllers', 'controls')) {
  $p = New-Object System.Windows.Forms.Panel
  $p.Location = New-Object System.Drawing.Point 0, 0
  $p.Size = New-Object System.Drawing.Size 818, 600
  $p.BackColor = $ink
  $p.Visible = $false
  $pages.Controls.Add($p)
  $pagePanels[$name] = $p
}

# Selected family for the drawing: auto follows the first connected gamepad, else Xbox labels.
$script:detected = @()
$script:heroStatusText = 'Ready - keyboard and mouse'
$script:heroPadText = 'No controller connected'

function Get-EffectiveFamily {
  if ($settings.padfamily -ne 'auto') { return $settings.padfamily }
  foreach ($pad in $script:detected) {
    if ($pad.Family -ne 'other') { return $pad.Family }
  }
  return 'xbox'
}

# ================================================================== PLAY page
$playPage = $pagePanels['play']
$hero = New-Object System.Windows.Forms.Panel
$hero.Location = New-Object System.Drawing.Point 0, 0
$hero.Size = New-Object System.Drawing.Size 818, 168
$hero.BackColor = $panelColor
$hero.Add_Paint({
  param($s, $e)
  $g = $e.Graphics
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $rect = New-Object System.Drawing.Rectangle 0, 0, $s.Width, $s.Height
  $brush = New-Object System.Drawing.Drawing2D.LinearGradientBrush $rect, ([System.Drawing.Color]::FromArgb(214, 30, 40)), ([System.Drawing.Color]::FromArgb(72, 12, 20)), 18
  $gp = New-RoundPath 0 0 ([single]$s.Width) ([single]$s.Height) 18
  $g.FillPath($brush, $gp)
  $brush.Dispose()
  $gp.Dispose()
  $ring = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(34, 255, 200, 90)), 22
  $g.DrawEllipse($ring, ($s.Width - 320), -230, 560, 560)
  $ring.Dispose()
  $fTitle = New-Font 27 $true $true
  $fSub = New-Font 9.5
  $fStat = New-Font 8.5 $true
  $fNote = New-Font 8
  $white = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
  $soft = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 226, 226))
  $cream = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 236, 196))
  $dim = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 224, 224))
  $goldBar = New-Object System.Drawing.SolidBrush $gold
  if (Draw-Art $g 'msm-logo.png' 24 4 234 92) {
    # The official logo takes the title's place; the lines sit under it.
    $g.DrawString('Native PC port - ready to play', $fSub, $soft, 26, 98)
    $g.DrawString($script:heroStatusText, $fStat, $cream, 26, 117)
    $g.DrawString($script:heroPadText, $fStat, $cream, 26, 132)
    $g.FillRectangle($goldBar, 24, 152, 48, 3)
  } else {
    $g.FillRectangle($goldBar, 24, 148, 52, 4)
    $g.DrawString('MARIO SPORTS MIX', $fTitle, $white, 24, 12)
    $g.DrawString('Native PC port - ready to play', $fSub, $soft, 26, 68)
    $g.DrawString($script:heroStatusText, $fStat, $cream, 26, 96)
    $g.DrawString($script:heroPadText, $fStat, $cream, 26, 112)
  }
  # Official character art between the status lines and PLAY.
  $null = Draw-Art $g 'msm-peach.png' 350 12 100 148
  $null = Draw-Art $g 'msm-mario.png' 430 8 190 152
  $g.DrawString('Settings save on their own', $fNote, $dim, 650, 112)
  $white.Dispose()
  $soft.Dispose()
  $cream.Dispose()
  $dim.Dispose()
  $goldBar.Dispose()
  $fTitle.Dispose()
  $fSub.Dispose()
  $fStat.Dispose()
  $fNote.Dispose()
})
$playPage.Controls.Add($hero)
$playButton = New-FlatButton $hero 650 44 144 60 'PLAY' 'play'
$tips.SetToolTip($playButton, 'Start the game with these settings (Enter also starts)')

# Graphics card
$gfxCard = New-Card $playPage 0 180 264 200 'Graphics'
$script:gfxDesc = New-Label $gfxCard 16 42 'Recommended - as built' 8.5 $false $muted
$gfxSeg = New-Segmented $gfxCard 14 62 236 44 @('1x', '2x', '2.5x', '3x', '4x') @('1', '2', '5/2', '3/1', '4') $settings.picture {
  param($v, $c)
  $settings.picture = $v
  foreach ($p in $pictures) { if ($p.Value -eq $v) { $script:gfxDesc.Text = $p.Desc } }
  Save-Config
}
[void](New-Label $gfxCard 16 122 'Sharper, and heavier on the graphics card.' 8 $false $muted)
[void](New-Label $gfxCard 16 142 'The picture keeps the game''s own 4:3 shape.' 8 $false $muted)

# Frame rate card
$fpsCard = New-Card $playPage 276 180 252 200 'Frame rate'
$script:fpsDesc = New-Label $fpsCard 16 42 'Normal - smooth, the game''s own timing' 8.5 $false $muted
$script:fpsDesc.MaximumSize = New-Object System.Drawing.Size 220, 0
$fpsSeg = New-Segmented $fpsCard 14 62 224 44 @('60', '30', 'Unlimited') @('60', '30', '0') $settings.framelimit {
  param($v, $c)
  $settings.framelimit = $v
  foreach ($f in $frameRates) { if ($f.Value -eq $v) { $script:fpsDesc.Text = $f.Desc } }
  Save-Config
}
[void](New-Label $fpsCard 16 122 'Unlimited runs as fast as the PC can draw;' 8 $false $muted)
[void](New-Label $fpsCard 16 142 'the fps shows in the game window title.' 8 $false $muted)

# Display card
$dispCard = New-Card $playPage 540 180 278 200 'Display and sound'
$fullscreenBox = New-Toggle $dispCard 14 60 258 'Start in full screen (F11)' ($settings.fullscreen -eq 'yes') {
  param($on)
  if ($on) { $settings.fullscreen = 'yes' } else { $settings.fullscreen = 'no' }
  Save-Config
}
$soundBox = New-Toggle $dispCard 14 98 258 'Sound' ($settings.sound -eq 'yes') {
  param($on)
  if ($on) { $settings.sound = 'yes' } else { $settings.sound = 'no' }
  Save-Config
}
[void](New-Label $dispCard 16 146 'F11 or Alt+Enter switches full screen in game.' 8 $false $muted)

# Saves card (a pair of arrows picks the choice; no combo box, so the dark look holds)
if (Get-Command Get-SaveBackups -ErrorAction SilentlyContinue) {
  $saveCard = New-Card $playPage 0 392 506 150 'Saves' 'Keeps a backup of your save before it starts a new game'
  $script:saveChoices = @('current', 'fresh')
  $script:saveIndex = 0
  $script:saveText = 'Keep my current save'
  $picker = New-Object System.Windows.Forms.Panel
  $picker.Location = New-Object System.Drawing.Point 16, 62
  $picker.Size = New-Object System.Drawing.Size 322, 32
  $picker.BackColor = $raised
  Set-Round $picker 9
  $saveCard.Controls.Add($picker)
  $savePrev = New-Object System.Windows.Forms.Button
  $savePrev.Text = [string][char]0x2039
  $savePrev.FlatStyle = 'Flat'
  $savePrev.FlatAppearance.BorderSize = 0
  $savePrev.BackColor = $raised
  $savePrev.ForeColor = $textColor
  $savePrev.Font = New-Font 12 $true
  $savePrev.Cursor = [System.Windows.Forms.Cursors]::Hand
  $savePrev.Location = New-Object System.Drawing.Point 2, 1
  $savePrev.Size = New-Object System.Drawing.Size 28, 30
  $picker.Controls.Add($savePrev)
  $saveNext = New-Object System.Windows.Forms.Button
  $saveNext.Text = [string][char]0x203A
  $saveNext.FlatStyle = 'Flat'
  $saveNext.FlatAppearance.BorderSize = 0
  $saveNext.BackColor = $raised
  $saveNext.ForeColor = $textColor
  $saveNext.Font = New-Font 12 $true
  $saveNext.Cursor = [System.Windows.Forms.Cursors]::Hand
  $saveNext.Location = New-Object System.Drawing.Point 292, 1
  $saveNext.Size = New-Object System.Drawing.Size 28, 30
  $picker.Controls.Add($saveNext)
  $script:saveLabel = New-Object System.Windows.Forms.Label
  $script:saveLabel.Text = $script:saveText
  $script:saveLabel.AutoSize = $false
  $script:saveLabel.Size = New-Object System.Drawing.Size 256, 30
  $script:saveLabel.Font = New-Font 9
  $script:saveLabel.ForeColor = $textColor
  $script:saveLabel.BackColor = $raised
  $script:saveLabel.TextAlign = 'MiddleCenter'
  $script:saveLabel.AutoEllipsis = $true
  $script:saveLabel.Location = New-Object System.Drawing.Point 33, 1
  $picker.Controls.Add($script:saveLabel)
  $saveButton = New-FlatButton $saveCard 346 60 142 34 'Back up my save' 'ghost'
  $saveButton.Font = New-Font 9 $true
  $tips.SetToolTip($saveButton, 'Keeps a dated copy of the save in play\save-backups')
  $script:saveInfo = New-Label $saveCard 16 104 'No save yet - the game makes one on its first start.' 8 $false $muted

  function Update-SavePicker {
    $script:saveLabel.Text = $script:saveChoicesText[$script:saveIndex]
  }
  $script:saveChoicesText = @('Keep my current save', 'Start a new game (keeps a backup of this save)')

  function Update-SaveRows([int]$keep = 0) {
    $script:saveChoices = @('current', 'fresh')
    $script:saveChoicesText = @('Keep my current save', 'Start a new game (keeps a backup of this save)')
    foreach ($backup in @(Get-SaveBackups $play)) {
      $script:saveChoicesText += ("Go back to {0:yyyy-MM-dd HH:mm} - {1}" -f $backup.Created, $backup.Reason)
      $script:saveChoices += ('backup:' + $backup.Id)
    }
    $script:saveIndex = $keep
    if ($script:saveIndex -lt 0 -or $script:saveIndex -ge $script:saveChoices.Count) { $script:saveIndex = 0 }
    Update-SavePicker
    $state = Get-SaveSummary (Get-SavesFolder $play)
    if (-not $state.Exists -or $state.Count -eq 0) {
      $script:saveInfo.Text = 'No save yet - the game makes one on its first start.'
    } else {
      $script:saveInfo.Text = ("Current save: {0} files, last written {1:yyyy-MM-dd HH:mm}" -f $state.Count, $state.Newest)
    }
  }

  $savePrev.Add_Click({
    $script:saveIndex = ($script:saveIndex - 1 + $script:saveChoices.Count) % $script:saveChoices.Count
    Update-SavePicker
  })
  $saveNext.Add_Click({
    $script:saveIndex = ($script:saveIndex + 1) % $script:saveChoices.Count
    Update-SavePicker
  })
  $saveButton.Add_Click({
    try {
      $keep = $script:saveIndex
      $id = New-SaveBackup $play 'manual'
      if ($id) { [System.Windows.Forms.MessageBox]::Show($form, "Saved as $id", 'Mario Sports Mix') | Out-Null }
      else { [System.Windows.Forms.MessageBox]::Show($form, 'There is no save yet to back up.', 'Mario Sports Mix') | Out-Null }
      Update-SaveRows $keep
    } catch {
      [System.Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'Mario Sports Mix') | Out-Null
    }
  })
  Update-SaveRows
}

# Controls teaser card
$shortCard = New-Card $playPage 518 392 300 150 'Controls'
[void](New-Label $shortCard 16 54 'Left click = A    Right click = B' 9.5 $true $textColor)
[void](New-Label $shortCard 16 76 'W A S D move    E = A    Q = shake' 9.5 $true $textColor)
[void](New-Label $shortCard 16 98 'Gamepad: right stick aims, R shakes' 8 $false $muted)
$editControlsLink = New-FlatButton $shortCard 16 116 176 28 'Open the controls editor' 'accent'
$editControlsLink.Font = New-Font 8.5 $true
$editControlsLink.Add_Click({ Show-Page 'controls' })

# ================================================================== CONTROLLERS page
$ctlPage = $pagePanels['controllers']
[void](New-Label $ctlPage 0 2 'Controllers and players' 17 $true $textColor $true)
[void](New-Label $ctlPage 0 36 'What drives each player, what is plugged into the Wii Remote, and what is connected now.' 9 $false $muted)

$playersCard = New-Card $ctlPage 0 62 486 524 'Players'
[void](New-Label $playersCard 16 44 'PLAYER 1' 9 $true $accent $true)
[void](New-Label $playersCard 16 70 'Driven by' 9 $false $muted)
$p1Seg = New-Segmented $playersCard 100 62 370 38 @('Keyboard + mouse', 'Gamepad', 'Both') @('kb', 'pad', 'both') $settings.player1source {
  param($v, $c)
  $settings.player1source = $v
  Save-Config
  Update-Status
}
[void](New-Label $playersCard 16 116 'Wii remote type' 9 $false $muted)
$p1AttachSeg = New-Segmented $playersCard 122 108 348 38 $attachLabels $attachValues $settings.player1 {
  param($v, $c)
  $settings.player1 = $v
  Save-Config
  Sync-AttachmentSegments
  Update-SelectionInfo
}
[void](New-Label $playersCard 16 154 'The remote type sets how pad buttons map to the game - see the Controls page.' 8 $false $muted)
$divider = New-Object System.Windows.Forms.Panel
$divider.Location = New-Object System.Drawing.Point 16, 180
$divider.Size = New-Object System.Drawing.Size 454, 1
$divider.BackColor = $lineColor
$playersCard.Controls.Add($divider)
[void](New-Label $playersCard 16 190 'PLAYERS 2-4' 9 $true $accent $true)

$script:padOnSegs = @{}
$script:extraAttachSegs = @{}
for ($p = 2; $p -le 4; $p++) {
  $rowY = 214 + ($p - 2) * 84
  [void](New-Label $playersCard 16 ($rowY + 6) "Player $p" 10.5 $true $textColor)
  $onSeg = New-Segmented $playersCard 96 ($rowY) 156 36 @('Off', 'Gamepad') @('no', 'yes') $settings["player${p}pad"] {
    param($v, $c)
    $settings["player$($c.Player)pad"] = $v
    Save-Config
    Update-Status
  } @{ Player = $p }
  $script:padOnSegs[$p] = $onSeg
  $attSeg = New-Segmented $playersCard 258 ($rowY) 216 36 $attachLabels $attachValues $settings["player$p"] {
    param($v, $c)
    $settings["player$($c.Player)"] = $v
    Save-Config
  } @{ Player = $p }
  $script:extraAttachSegs[$p] = $attSeg
  [void](New-Label $playersCard 100 ($rowY + 42) 'A controller plugged in later joins as this player.' 8 $false $muted)
}
[void](New-Label $playersCard 16 470 'Keyboard and mouse play as Player 1. A gamepad joins the moment it is plugged in.' 8 $false $muted)

$padCard = New-Card $ctlPage 498 62 320 248 'Connected controllers'
$script:padListPanel = New-Object System.Windows.Forms.Panel
$script:padListPanel.Location = New-Object System.Drawing.Point 16, 46
$script:padListPanel.Size = New-Object System.Drawing.Size 288, 142
$script:padListPanel.BackColor = $panelColor
$padCard.Controls.Add($script:padListPanel)
$refreshPads = New-FlatButton $padCard 16 196 132 34 'Check again' 'ghost'
$refreshPads.Font = New-Font 9 $true
$refreshPads.Add_Click({ Refresh-Gamepads })

$howCard = New-Card $ctlPage 498 320 320 266 'How to connect a controller' 'Xbox, PlayStation, Switch, or any USB / Bluetooth pad'
$steps = @(
  '1   Plug it in by USB, or pair it over Bluetooth.',
  '2   Press a button on it so Windows sees it.',
  '3   Press "Check again" - it should show up there.',
  '4   Press PLAY - the first pad to move is P1.'
) -join [Environment]::NewLine
$stepsLabel = New-Label $howCard 16 70 $steps 9 $false $textColor
$stepsLabel.MaximumSize = New-Object System.Drawing.Size 286, 0
$howLabel = New-Label $howCard 16 146 'Buttons work by position: the right-hand face button is always A.' 8 $false $muted
$howLabel.MaximumSize = New-Object System.Drawing.Size 286, 0
# Official pictures of the three pad families, so it is clear what plugs in where.
[void](New-OfficialPadTile $howCard 16 182 88 'pad-xbox.png' 'Xbox')
[void](New-OfficialPadTile $howCard 116 182 88 'pad-playstation.png' 'PlayStation')
[void](New-OfficialPadTile $howCard 216 182 88 'pad-switch.png' 'Switch')

# ================================================================== CONTROLS page
$cKey = $pagePanels['controls']
[void](New-Label $cKey 0 2 'Controls' 17 $true $textColor $true)
[void](New-Label $cKey 0 36 'Every button in the game - change the keyboard keys, and see the controller layout for each remote type.' 9 $false $muted)

$keysCard = New-Card $cKey 0 62 414 524 'Keyboard and mouse'
$resetKeys = New-FlatButton $keysCard 294 12 104 28 'Reset keys' 'ghost'
$resetKeys.Font = New-Font 8.5 $true
$resetKeys.Add_Click({ Reset-KeyBindings })
$script:keysList = New-Object System.Windows.Forms.Panel
$script:keysList.Location = New-Object System.Drawing.Point 12, 42
$script:keysList.Size = New-Object System.Drawing.Size 390, 474
$script:keysList.BackColor = $panelColor
$script:keysList.AutoScroll = $true
$keysCard.Controls.Add($script:keysList)

$script:keyCapPanels = @{}
$script:captureControl = $null
$listY = 4
$lastGroup = ''
foreach ($def in $keyDefs) {
  if ($def.Group -ne $lastGroup) {
    [void](New-Label $script:keysList 6 $listY $def.Group.ToUpper() 8 $true $accent $true)
    $listY += 22
    $lastGroup = $def.Group
  }
  $row = New-Object System.Windows.Forms.Panel
  $row.Location = New-Object System.Drawing.Point 4, $listY
  $row.Size = New-Object System.Drawing.Size 364, 38
  $row.BackColor = $raised
  Set-Round $row 9
  $script:keysList.Controls.Add($row)
  [void](New-Label $row 10 4 $def.Label 9 $true $textColor)
  [void](New-Label $row 10 21 $def.Desc 8 $false $muted)
  $caps = New-Object System.Windows.Forms.Panel
  $caps.Location = New-Object System.Drawing.Point 184, 6
  $caps.Size = New-Object System.Drawing.Size 108, 26
  $caps.BackColor = $raised
  $row.Controls.Add($caps)
  $script:keyCapPanels[$def.Name] = $caps
  $change = New-Object System.Windows.Forms.Button
  $change.Text = 'Change'
  $change.Tag = $def.Name
  $change.FlatStyle = 'Flat'
  $change.FlatAppearance.BorderColor = $lineColor
  $change.BackColor = $raised
  $change.ForeColor = $textColor
  $change.Font = New-Font 8.5 $true
  $change.Cursor = [System.Windows.Forms.Cursors]::Hand
  $change.Location = New-Object System.Drawing.Point 296, 4
  $change.Size = New-Object System.Drawing.Size 64, 30
  Set-Round $change 8
  $change.Add_Click({ Start-KeyCapture ([string]$this.Tag) })
  $row.Controls.Add($change)
  $listY += 42
}
[void](New-Label $script:keysList 6 ($listY + 2) 'Mouse: left click = A, right click = B (always, in game).' 8 $false $muted)

function Refresh-KeyRow([string]$control) {
  $caps = $script:keyCapPanels[$control]
  $caps.Controls.Clear()
  $value = Get-KeysFor $control
  $x = 0
  foreach ($part in ($value -split ',')) {
    $k = $part.Trim()
    if (-not $k) { continue }
    $cap = New-Object System.Windows.Forms.Label
    $cap.Text = Format-KeyName $k
    $cap.AutoSize = $true
    $cap.Font = New-Font 8.5 $true
    $cap.BackColor = $chipColor
    $cap.ForeColor = $textColor
    $cap.Padding = New-Object System.Windows.Forms.Padding -ArgumentList 5, 3, 5, 3
    $cap.Location = New-Object System.Drawing.Point $x, 0
    $caps.Controls.Add($cap)
    $x += $cap.PreferredWidth + 3
    if ($x -gt 102) { break }
  }
}

foreach ($def in $keyDefs) { Refresh-KeyRow $def.Name }

function Set-ControlKey([string]$control, [string]$name) {
  $script:keyValues[$control] = $name
  Set-ControllerSetting 'keys' $control $name
  Refresh-KeyRow $control
}

function Start-KeyCapture([string]$control) {
  if ($script:captureControl) { Stop-KeyCapture }
  $script:captureControl = $control
  $script:capturePrevAccept = $form.AcceptButton
  $script:capturePrevCancel = $form.CancelButton
  $form.AcceptButton = $null
  $form.CancelButton = $null
  $caps = $script:keyCapPanels[$control]
  $caps.Controls.Clear()
  $script:captureHint = New-Object System.Windows.Forms.Label
  $script:captureHint.Text = 'Press a key...'
  $script:captureHint.AutoSize = $true
  $script:captureHint.Font = New-Font 8 $true
  $script:captureHint.ForeColor = $gold
  $script:captureHint.BackColor = $raised
  $caps.Controls.Add($script:captureHint)
  $form.ActiveControl = $null
  $form.Activate()
  $form.Focus()
}

function Stop-KeyCapture {
  if (-not $script:captureControl) { return }
  $control = $script:captureControl
  $script:captureControl = $null
  $form.AcceptButton = $script:capturePrevAccept
  $form.CancelButton = $script:capturePrevCancel
  Refresh-KeyRow $control
}

function Reset-KeyBindings {
  foreach ($def in $keyDefs) {
    $script:keyValues[$def.Name] = $keyDefaults[$def.Name]
    Set-ControllerSetting 'keys' $def.Name $keyDefaults[$def.Name]
    Refresh-KeyRow $def.Name
  }
}

# The drawing of a controller, labelled the way its family prints its buttons.
function Draw-Gamepad($g, [int]$w, [int]$h, [string]$family) {
  $lbl = Get-FamilyLabels $family
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $bodyBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(46, 56, 78))
  $edgePen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(86, 102, 134)), 2
  $darkBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(24, 29, 40))
  $btnBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(64, 78, 106))
  $hotBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(224, 36, 44))
  $txt = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
  $syms = New-Object System.Drawing.StringFormat
  $syms.Alignment = 'Center'
  $syms.LineAlignment = 'Center'
  $small = New-Font 7.5 $true
  $tiny = New-Font 6.5 $true
  # Grips first, then the body over them so the shape reads as one controller.
  $g.FillEllipse($bodyBrush, 24, 50, 86, 110)
  $g.FillEllipse($bodyBrush, ($w - 110), 50, 86, 110)
  $center = New-RoundPath 46 14 ([single]($w - 92)) ([single]86) ([single]32)
  $g.FillPath($bodyBrush, $center)
  $g.DrawPath($edgePen, $center)
  $center.Dispose()
  # Triggers behind the shoulders.
  $tl = New-RoundPath 48 0 56 14 7
  $tr = New-RoundPath ([single]($w - 104)) 0 56 14 7
  $g.FillPath($btnBrush, $tl)
  $g.FillPath($btnBrush, $tr)
  $g.DrawString($lbl.TriggerL, $tiny, $txt, (New-Object System.Drawing.RectangleF 48, 0, 56, 14), $syms)
  $g.DrawString($lbl.TriggerR, $tiny, $txt, (New-Object System.Drawing.RectangleF ($w - 104), 0, 56, 14), $syms)
  $tl.Dispose()
  $tr.Dispose()
  # Shoulders.
  $sl = New-RoundPath 48 15 56 17 8
  $sr = New-RoundPath ([single]($w - 104)) 15 56 17 8
  $g.FillPath($btnBrush, $sl)
  $g.FillPath($btnBrush, $sr)
  $g.DrawPath($edgePen, $sl)
  $g.DrawPath($edgePen, $sr)
  $g.DrawString($lbl.ShoulderL, $small, $txt, (New-Object System.Drawing.RectangleF 48, 15, 56, 17), $syms)
  $g.DrawString($lbl.ShoulderR, $small, $txt, (New-Object System.Drawing.RectangleF ($w - 104), 15, 56, 17), $syms)
  $sl.Dispose()
  $sr.Dispose()
  # Centre: guide, back and start.
  $g.FillEllipse($btnBrush, ($w / 2 - 11), 22, 22, 14)
  $g.DrawString($lbl.Guide, $tiny, $txt, (New-Object System.Drawing.RectangleF ($w / 2 - 11), 22, 22, 14), $syms)
  $bk = New-RoundPath ([single]($w / 2 - 46)) 42 30 14 7
  $st = New-RoundPath ([single]($w / 2 + 16)) 42 30 14 7
  $g.FillPath($btnBrush, $bk)
  $g.FillPath($btnBrush, $st)
  $bk.Dispose()
  $st.Dispose()
  $g.DrawString($lbl.Back, $tiny, $txt, (New-Object System.Drawing.RectangleF ($w / 2 - 46), 42, 30, 14), $syms)
  $g.DrawString($lbl.Start, $tiny, $txt, (New-Object System.Drawing.RectangleF ($w / 2 + 16), 42, 30, 14), $syms)
  # Sticks: left higher, right lower.
  $g.FillEllipse($darkBrush, 92, 66, 38, 38)
  $g.DrawEllipse($edgePen, 92, 66, 38, 38)
  $g.FillEllipse($btnBrush, 100, 74, 22, 22)
  $g.FillEllipse($darkBrush, ($w / 2 + 34), 70, 38, 38)
  $g.DrawEllipse($edgePen, ($w / 2 + 34), 70, 38, 38)
  $g.FillEllipse($btnBrush, ($w / 2 + 42), 78, 22, 22)
  # D-pad.
  $dx = 16
  $dy = 68
  $h1 = New-RoundPath $dx ($dy + 14) 44 12 5
  $v1 = New-RoundPath ($dx + 16) $dy 12 40 5
  $g.FillPath($btnBrush, $h1)
  $g.FillPath($btnBrush, $v1)
  $g.DrawPath($edgePen, $h1)
  $g.DrawPath($edgePen, $v1)
  $h1.Dispose()
  $v1.Dispose()
  # Face buttons in their diamond.
  $fx = $w - 58
  $fy = 60
  $spots = @(
    @{ Label = $lbl.FaceTop; X = $fx; Y = $fy - 22 },
    @{ Label = $lbl.FaceRight; X = $fx + 22; Y = $fy },
    @{ Label = $lbl.FaceDown; X = $fx; Y = $fy + 22 },
    @{ Label = $lbl.FaceLeft; X = $fx - 22; Y = $fy }
  )
  foreach ($sp in $spots) {
    $g.FillEllipse($hotBrush, ($sp.X - 11), ($sp.Y - 11), 22, 22)
    $g.DrawString([string]$sp.Label, $small, $txt, (New-Object System.Drawing.RectangleF ($sp.X - 11), ($sp.Y - 11), 22, 22), $syms)
  }
  $bodyBrush.Dispose()
  $edgePen.Dispose()
  $darkBrush.Dispose()
  $btnBrush.Dispose()
  $hotBrush.Dispose()
  $txt.Dispose()
  $syms.Dispose()
  $small.Dispose()
  $tiny.Dispose()
}

$padCard2 = New-Card $cKey 426 62 392 524 'Gamepad layout'
[void](New-Label $padCard2 16 42 'Wii remote type' 8.5 $false $muted)
$layoutSeg = New-Segmented $padCard2 118 36 256 36 $attachLabels $attachValues $settings.player1 {
  param($v, $c)
  $settings.player1 = $v
  Save-Config
  Sync-AttachmentSegments
  Update-SelectionInfo
}
[void](New-Label $padCard2 16 84 'Pad buttons' 8.5 $false $muted)
$familySeg = New-Segmented $padCard2 100 78 274 36 @('Auto', 'Xbox', 'PS', 'Switch') @('auto', 'xbox', 'playstation', 'switch') $settings.padfamily {
  param($v, $c)
  $settings.padfamily = $v
  Save-Config
  Update-SelectionInfo
}
$script:padDiagram = New-Object System.Windows.Forms.Panel
$script:padDiagram.Location = New-Object System.Drawing.Point 10, 120
$script:padDiagram.Size = New-Object System.Drawing.Size 368, 172
$script:padDiagram.BackColor = $panelColor
$script:padDiagram.Add_Paint({
  param($s, $e)
  $g = $e.Graphics
  $family = Get-EffectiveFamily
  $artName = ''
  if ($family -eq 'xbox') { $artName = 'pad-xbox.png' }
  elseif ($family -eq 'playstation') { $artName = 'pad-playstation.png' }
  elseif ($family -eq 'switch') { $artName = 'pad-switch.png' }
  if ($artName -and (Get-Art $artName)) {
    # The official controller picture on the same light product tile as the Controllers page.
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $gp = New-RoundPath 0 0 ([single]$s.Width) ([single]$s.Height) 12
    $tile = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(238, 241, 247))
    $g.FillPath($tile, $gp)
    $tile.Dispose()
    $state = $g.Save()
    $g.SetClip($gp)
    $null = Draw-Art $g $artName 12 8 ([int]($s.Width - 24)) ([int]($s.Height - 16))
    $g.Restore($state)
    $gp.Dispose()
  } else {
    Draw-Gamepad $g $s.Width $s.Height $family
  }
})
$padCard2.Controls.Add($script:padDiagram)
$script:padLegend = New-Object System.Windows.Forms.Panel
$script:padLegend.Location = New-Object System.Drawing.Point 12, 298
$script:padLegend.Size = New-Object System.Drawing.Size 366, 214
$script:padLegend.BackColor = $panelColor
$padCard2.Controls.Add($script:padLegend)

function Update-PadLegend {
  $script:padLegend.Controls.Clear()
  $family = Get-EffectiveFamily
  $lbl = Get-FamilyLabels $family
  $classic = ($settings.player1 -eq 'classic')
  $y = 0
  foreach ($row in $padControls) {
    $glyph = [string]$lbl[$row.Face]
    $action = $row.Remote
    if ($classic) { $action = $row.Classic }
    $chip = New-Object System.Windows.Forms.Label
    $chip.Text = $glyph
    $chip.AutoSize = $true
    $chip.Font = New-Font 7.5 $true
    $chip.BackColor = $raised
    $chip.ForeColor = $textColor
    $chip.Padding = New-Object System.Windows.Forms.Padding -ArgumentList 5, 0, 5, 0
    $chip.Location = New-Object System.Drawing.Point 0, $y
    $script:padLegend.Controls.Add($chip)
    $txt = New-Object System.Windows.Forms.Label
    $txt.Text = $action
    $txt.AutoSize = $true
    $txt.Font = New-Font 8
    $txt.ForeColor = $muted
    $txt.BackColor = $panelColor
    $txt.Location = New-Object System.Drawing.Point 84, ($y + 1)
    $script:padLegend.Controls.Add($txt)
    $y += 15
  }
  $moveTxt = 'Move (Nunchuk stick)'
  $aimTxt = 'Aim pointer; click recentres'
  if ($classic) { $moveTxt = 'Left stick (Classic)'; $aimTxt = 'Right stick (Classic)' }
  [void](New-Label $script:padLegend 0 ($y + 3) 'Left stick' 7.5 $true $textColor)
  [void](New-Label $script:padLegend 84 ($y + 3) $moveTxt 8 $false $muted)
  [void](New-Label $script:padLegend 0 ($y + 18) 'Right stick' 7.5 $true $textColor)
  [void](New-Label $script:padLegend 84 ($y + 18) $aimTxt 8 $false $muted)
}

function Sync-AttachmentSegments {
  # Keep both remote-type selectors (Controllers page and Controls page) showing one value.
  $v = $settings.player1
  if ($p1AttachSeg) { $p1AttachSeg.Tag.Selected = $v; Update-Segmented $p1AttachSeg }
  if ($layoutSeg) { $layoutSeg.Tag.Selected = $v; Update-Segmented $layoutSeg }
}

# ------------------------------------------------------------------ live updates

function Update-SelectionInfo {
  $script:padDiagram.Invalidate()
  Update-PadLegend
}

function Update-PadList {
  $script:padListPanel.Controls.Clear()
  if ($script:detected.Count -eq 0) {
    [void](New-Label $script:padListPanel 0 4 'No controller found' 10 $true $textColor)
    [void](New-Label $script:padListPanel 0 30 "Plug one in, press a button on it, then 'Check again'." 8 $false $muted)
    return
  }
  $y = 0
  foreach ($pad in $script:detected) {
    $fam = Get-FamilyLabels $pad.Family
    $chip = New-Object System.Windows.Forms.Label
    $chip.Text = $fam.Name
    $chip.AutoSize = $true
    $chip.Font = New-Font 8 $true
    $chip.BackColor = $accent
    $chip.ForeColor = [System.Drawing.Color]::White
    $chip.Padding = New-Object System.Windows.Forms.Padding -ArgumentList 5, 2, 5, 2
    $chip.Location = New-Object System.Drawing.Point 0, $y
    $script:padListPanel.Controls.Add($chip)
    $name = New-Object System.Windows.Forms.Label
    $name.Text = $pad.Name
    $name.AutoSize = $false
    $name.Size = New-Object System.Drawing.Size 196, 18
    $name.AutoEllipsis = $true
    $name.Font = New-Font 8.5
    $name.ForeColor = $textColor
    $name.BackColor = $panelColor
    $name.Location = New-Object System.Drawing.Point 90, ($y + 2)
    $script:padListPanel.Controls.Add($name)
    $y += 30
    if ($y -gt 120) { break }
  }
}

function Update-Status {
  if ($settings.player1source -eq 'kb') { $script:heroStatusText = 'Ready - keyboard and mouse' }
  elseif ($settings.player1source -eq 'pad') { $script:heroStatusText = 'Ready - gamepad' }
  else { $script:heroStatusText = 'Ready - keyboard, mouse and gamepad' }
  if ($script:detected.Count -gt 0) {
    $script:heroPadText = 'Controller: ' + $script:detected[0].Name
  } else {
    $script:heroPadText = 'No controller connected - plug one in on the Controllers page'
  }
  $script:hero.Invalidate()
}

function Refresh-Gamepads {
  $script:detected = @(Get-Gamepads)
  Update-PadList
  Update-Status
  Update-SelectionInfo
}

function Show-Page([string]$name) {
  if ($script:captureControl) { Stop-KeyCapture }
  if (-not $pagePanels.ContainsKey($name)) { $name = 'play' }
  foreach ($k in $pagePanels.Keys) { $pagePanels[$k].Visible = ($k -eq $name) }
  foreach ($k in $script:navButtons.Keys) {
    $b = $script:navButtons[$k]
    if ($k -eq $name) {
      $b.BackColor = $raised
      $b.ForeColor = [System.Drawing.Color]::White
    } else {
      $b.BackColor = $sidebar.BackColor
      $b.ForeColor = $muted
    }
  }
}

# ------------------------------------------------------------------ starting the game

function Start-Game {
  $exe = Join-Path $play 'wii-recomp.exe'
  if (-not (Test-Path $exe)) { throw "wii-recomp.exe isn't here. Run scripts\setup-windows.ps1 -Fetch first." }
  $game = Get-ChildItem (Join-Path $play 'games') -Filter '*.wrd' -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $game) { throw 'No game image in games\. Run scripts\setup-windows.ps1 -Fetch first.' }

  # The runtime's switches: WII_RECOMP_SCALE picks the picture's size, WII_RECOMP_FULLSCREEN
  # any value but 0 starts full screen, and WII_RECOMP_MUTE is read as "set at all" -- so
  # it is removed from the environment when the sound should play.
  $env:WII_RECOMP_SCALE = $settings.picture
  if ($settings.fullscreen -eq 'yes') { $env:WII_RECOMP_FULLSCREEN = '1' }
  else { Remove-Item Env:\WII_RECOMP_FULLSCREEN -ErrorAction SilentlyContinue }
  if ($settings.sound -eq 'no') { $env:WII_RECOMP_MUTE = '1' }
  else { Remove-Item Env:\WII_RECOMP_MUTE -ErrorAction SilentlyContinue }
  # The frame-rate cap and unlock (vi.c); with it set the window's title shows the fps
  # and frame time each second (gx_draw.c, window.c).
  $env:WII_RECOMP_FPS_LIMIT = $settings.framelimit

  Start-Process -FilePath $exe -ArgumentList "games\$($game.Name)" -WorkingDirectory $play
}

$playButton.Add_Click({
  try {
    if ($script:captureControl) { Stop-KeyCapture }
    Save-Config
    Apply-Controllers
    if ($script:saveChoices -and $script:saveChoices.Count -gt $script:saveIndex) {
      $choice = $script:saveChoices[$script:saveIndex]
      if ($choice -and $choice -ne 'current') { [void](Prepare-SaveForLaunch $play $choice) }
    }
    Start-Game
    $form.Close()
  } catch {
    [System.Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'Mario Sports Mix') | Out-Null
  }
})

$closeButton.Add_Click({ $form.Close() })

# The key capture: while a row says "Press a key...", the next key pressed becomes that
# binding (Esc cancels, Del clears it to none).
$form.Add_KeyDown({
  param($s, $e)
  if (-not $script:captureControl) { return }
  $e.Handled = $true
  $e.SuppressKeyPress = $true
  if ($e.KeyCode -eq [System.Windows.Forms.Keys]::Escape) { Stop-KeyCapture; return }
  if ($e.KeyCode -eq [System.Windows.Forms.Keys]::Delete) { Set-ControlKey $script:captureControl 'none'; Stop-KeyCapture; return }
  $name = KeyToRuntimeName $e.KeyCode
  if (-not $name) {
    $script:captureHint.Text = 'Not a key the game knows'
    return
  }
  Set-ControlKey $script:captureControl $name
  Stop-KeyCapture
})

# ------------------------------------------------------------------ first paint, selftest

$form.AcceptButton = $playButton
$form.CancelButton = $closeButton
foreach ($p in $pictures) { if ($p.Value -eq $settings.picture) { $script:gfxDesc.Text = $p.Desc } }
foreach ($f in $frameRates) { if ($f.Value -eq $settings.framelimit) { $script:fpsDesc.Text = $f.Desc } }
Refresh-Gamepads
Sync-AttachmentSegments
Update-SelectionInfo
Show-Page 'play'
if ($SelfTest -and $Page) { Show-Page $Page }
if ($SelfTest -and $KeyEdit) {
  $parts = $KeyEdit -split '=', 2
  if ($parts.Count -eq 2 -and $script:keyValues.ContainsKey($parts[0].Trim())) {
    Set-ControlKey $parts[0].Trim() $parts[1].Trim()
  }
}
if ($SelfTest -and ($Page -eq 'controls')) { Update-SelectionInfo }

$form.Add_Shown({
  if ($SelfTest) {
    # The picture and the summary are what the window really shows, after loading the
    # settings file, so a test can tell a broken window or a missed setting from a good one.
    # The summary goes to a file beside the picture too: output written in a form's event
    # handler doesn't reach a redirected console reliably.
    try {
      $form.Refresh()
      $bmp = New-Object System.Drawing.Bitmap -ArgumentList $form.Width, $form.Height
      $form.DrawToBitmap($bmp, (New-Object System.Drawing.Rectangle -ArgumentList 0, 0, $form.Width, $form.Height))
      if ($Shot) { $bmp.Save($Shot, [System.Drawing.Imaging.ImageFormat]::Png) }
      $bmp.Dispose()
      $players = @()
      for ($p = 1; $p -le 4; $p++) { $players += $settings["player$p"] }
      $familyShown = Get-EffectiveFamily
      $summary = "selftest: ok picture={0} framelimit={1} fullscreen={2} sound={3} players={4} size={5}x{6} p1source={7} p2on={8},{9},{10} padfamily={11} keys={12} key_a={13} page={14} art={15}" -f `
        $settings.picture, $settings.framelimit, ($settings.fullscreen -eq 'yes'), ($settings.sound -eq 'yes'),
        ($players -join ','), $form.Width, $form.Height, $settings.player1source, $settings.player2pad, $settings.player3pad,
        $settings.player4pad, $familyShown, $keyDefs.Count, (Get-KeysFor 'a'), $Page,
        @($artNames | Where-Object { $script:art[$_] }).Count
      if ($Shot) { Set-Content -LiteralPath ($Shot + '.txt') -Value $summary -Encoding ASCII }
      Write-Output $summary
    } catch {
      $failure = "selftest: fail " + $_.Exception.Message
      if ($Shot) { Set-Content -LiteralPath ($Shot + '.txt') -Value $failure -Encoding ASCII }
      Write-Output $failure
    }
    $form.Close()
  }
})

$form.ShowDialog() | Out-Null
