# Mario Sports Mix launcher: one clear window with a big PLAY button, then the game with
# the chosen settings. The settings are kept in launcher.ini beside this script; the
# controller attachments are written into controllers.ini, so nothing is hand-edited.
# The defaults work out of the box: 3x (how the build was made), windowed, sound on,
# 60 fps (the game's own timing), a Nunchuk on every remote, mouse and keyboard on player 1.
# -SelfTest [-Shot <png>] opens the window, saves a picture of it, prints what the window
# shows and closes without starting the game (CI's launcher check uses this).
param([switch]$SelfTest, [string]$Shot = '')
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

# Graphics quality: a scale the runtime accepts, from 1 (the Wii's own) to 4, or a
# fraction such as 5/2 (gx_draw.c's WII_RECOMP_SCALE). The labels say what they mean.
$pictures = @(
  @{ Label = '4x - sharpest (needs a fast GPU)'; Value = '4' },
  @{ Label = '3x - recommended (as built)'; Value = '3/1' },
  @{ Label = '2.5x - lighter'; Value = '5/2' },
  @{ Label = '2x - fast'; Value = '2' },
  @{ Label = '1x - Wii size (fastest)'; Value = '1' }
)
# Frame rate: the runtime's WII_RECOMP_FPS_LIMIT (vi.c). 60 is the game's own timing; 0
# unlocks the frame rate so the game runs as fast as the PC draws, with the fps and frame
# time shown in the window's title each second (gx_draw.c, window.c).
$frameRates = @(
  @{ Label = '60 fps - normal (smooth)'; Value = '60' },
  @{ Label = '30 fps - power saver'; Value = '30' },
  @{ Label = 'Unlimited - max speed'; Value = '0' }
)
# Each player's remote: the attachment written into controllers.ini, and its plain name.
$attachValues = @('nunchuk', 'none', 'classic')
$attachLabels = @('Wii Remote + Nunchuk', 'Wii Remote only', 'Classic Controller')

$settings = @{
  picture = '3/1'
  fullscreen = 'no'
  sound = 'yes'
  framelimit = '60'
  player1 = 'nunchuk'
  player2 = 'nunchuk'
  player3 = 'nunchuk'
  player4 = 'nunchuk'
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
      'picture'    { if ($pictures.Value -contains $value) { $settings.picture = $value } }
      'fullscreen' { if ($value -in 'yes', 'no') { $settings.fullscreen = $value } }
      'sound'      { if ($value -in 'yes', 'no') { $settings.sound = $value } }
      'framelimit' { if ($frameRates.Value -contains $value) { $settings.framelimit = $value } }
      'player1'    { if ($attachValues -contains $value) { $settings.player1 = $value } }
      'player2'    { if ($attachValues -contains $value) { $settings.player2 = $value } }
      'player3'    { if ($attachValues -contains $value) { $settings.player3 = $value } }
      'player4'    { if ($attachValues -contains $value) { $settings.player4 = $value } }
    }
  }
}

function Save-Config {
  $lines = @(
    '# Mario Sports Mix launcher settings. Delete this file to go back to the defaults.',
    "# picture is a scale from 1 (the Wii's own) to 4: 1, 2, 5/2, 3/1 or 4.",
    "picture = $($settings.picture)",
    "fullscreen = $($settings.fullscreen)",
    "sound = $($settings.sound)",
    "# framelimit is WII_RECOMP_FPS_LIMIT: 60 (the game's own), 30, or 0 for unlimited.",
    "framelimit = $($settings.framelimit)"
  )
  for ($p = 1; $p -le 4; $p++) { $lines += "player$p = $($settings["player$p"])" }
  [IO.File]::WriteAllLines($configPath, $lines)
}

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
}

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

# ------------------------------------------------------------------ the window

# Colours and fonts in one place so the window looks the same everywhere.
$ink = [System.Drawing.Color]::FromArgb(34, 42, 56)
$muted = [System.Drawing.Color]::FromArgb(96, 108, 128)
$paper = [System.Drawing.Color]::FromArgb(245, 246, 250)
$white = [System.Drawing.Color]::FromArgb(255, 255, 255)
$red = [System.Drawing.Color]::FromArgb(196, 22, 28)
$green = [System.Drawing.Color]::FromArgb(24, 128, 56)
$greenHot = [System.Drawing.Color]::FromArgb(30, 150, 68)
$line = [System.Drawing.Color]::FromArgb(222, 226, 236)

function New-Font([double]$size, [bool]$bold = $false) {
  $style = if ($bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
  return New-Object System.Drawing.Font -ArgumentList 'Segoe UI', $size, $style
}

function New-Combo([int]$width) {
  $box = New-Object System.Windows.Forms.ComboBox
  $box.DropDownStyle = 'DropDownList'
  $box.FlatStyle = 'Flat'
  $box.Width = $width
  $box.Font = New-Font 10
  # The caller adds the items first: setting SelectedIndex on an empty combo throws
  # ("Value of '0' is not valid for 'SelectedIndex'") and the launcher never opens.
  return $box
}

function Select-ComboValue($box, $values, [string]$selected) {
  if ($box.Items.Count -gt 0) { $box.SelectedIndex = 0 }
  for ($i = 0; $i -lt $values.Count; $i++) {
    if ($values[$i] -eq $selected) { $box.SelectedIndex = $i }
  }
}

function New-Section([string]$title, [int]$x, [int]$y, [int]$width, [int]$height) {
  $box = New-Object System.Windows.Forms.GroupBox
  $box.Text = $title
  $box.Font = New-Font 10 $true
  $box.ForeColor = $ink
  $box.BackColor = $white
  $box.Location = New-Object System.Drawing.Point -ArgumentList $x, $y
  $box.Size = New-Object System.Drawing.Size -ArgumentList $width, $height
  return $box
}

function New-Grid {
  $grid = New-Object System.Windows.Forms.TableLayoutPanel
  $grid.ColumnCount = 2
  $grid.AutoSize = $true
  $grid.AutoSizeMode = 'GrowAndShrink'
  $grid.Location = New-Object System.Drawing.Point -ArgumentList 14, 26
  return $grid
}

function Add-GridRow($table, [string]$text, $control) {
  $row = $table.RowCount
  $table.RowCount = $row + 1
  $label = New-Object System.Windows.Forms.Label
  $label.Text = $text
  $label.AutoSize = $true
  $label.Font = New-Font 10
  $label.ForeColor = $ink
  $label.Margin = New-Object System.Windows.Forms.Padding -ArgumentList 0, 8, 14, 4
  $control.Margin = New-Object System.Windows.Forms.Padding -ArgumentList 0, 4, 0, 4
  $table.Controls.Add($label, 0, $row)
  $table.Controls.Add($control, 1, $row)
}

function Add-GridWide($table, $control) {
  $row = $table.RowCount
  $table.RowCount = $row + 1
  $control.Margin = New-Object System.Windows.Forms.Padding -ArgumentList 0, 4, 0, 4
  $table.Controls.Add($control, 0, $row)
  $table.SetColumnSpan($control, 2)
}

Read-Config

$form = New-Object System.Windows.Forms.Form
$form.Text = 'Mario Sports Mix'
$form.ClientSize = New-Object System.Drawing.Size -ArgumentList 780, 656
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.BackColor = $paper
$form.Font = New-Font 10
$tips = New-Object System.Windows.Forms.ToolTip
$tips.AutoPopDelay = 8000

# The banner: the game's name and what it is.
$header = New-Object System.Windows.Forms.Panel
$header.Dock = 'Top'
$header.Height = 86
$header.BackColor = $red
$titleLabel = New-Object System.Windows.Forms.Label
$titleLabel.Text = 'MARIO SPORTS MIX'
$titleLabel.Font = New-Font 24 $true
$titleLabel.ForeColor = $white
$titleLabel.Location = New-Object System.Drawing.Point -ArgumentList 22, 12
$titleLabel.AutoSize = $true
$subtitleLabel = New-Object System.Windows.Forms.Label
$subtitleLabel.Text = 'Native PC port - mouse and keyboard work right away, no setup needed'
$subtitleLabel.Font = New-Font 10.5
$subtitleLabel.ForeColor = [System.Drawing.Color]::FromArgb(255, 224, 224)
$subtitleLabel.Location = New-Object System.Drawing.Point -ArgumentList 25, 56
$subtitleLabel.AutoSize = $true
$header.Controls.Add($titleLabel)
$header.Controls.Add($subtitleLabel)

# Bottom strip: the few keys anyone needs at hand, always visible.
$helpPanel = New-Object System.Windows.Forms.Panel
$helpPanel.Dock = 'Bottom'
$helpPanel.Height = 62
$helpPanel.BackColor = [System.Drawing.Color]::FromArgb(232, 244, 234)
$helpLabel = New-Object System.Windows.Forms.Label
$helpLabel.Dock = 'Fill'
$helpLabel.Padding = New-Object System.Windows.Forms.Padding -ArgumentList 18, 6, 18, 4
$helpLabel.Font = New-Font 9.5
$helpLabel.ForeColor = [System.Drawing.Color]::FromArgb(28, 86, 44)
$helpLabel.Text = (@(
  'Mouse aims  |  Left click = A (pass, shoot)  |  Right click = B (back)  |  W A S D = move  |  Q = shake (super shot)',
  'E = A  |  Backspace = B  |  F11 = full screen  |  Gamepad: right stick aims, R = shake.  All keys: "All controls..."'
) -join [Environment]::NewLine)

# Footer: the big PLAY button and the two small ones.
$footer = New-Object System.Windows.Forms.Panel
$footer.Dock = 'Bottom'
$footer.Height = 84
$footer.BackColor = $white
$edge = New-Object System.Windows.Forms.Panel
$edge.Dock = 'Top'
$edge.Height = 1
$edge.BackColor = $line
$footer.Controls.Add($edge)

$playButton = New-Object System.Windows.Forms.Button
$playButton.Text = 'PLAY'
$playButton.Font = New-Font 16 $true
$playButton.FlatStyle = 'Flat'
$playButton.FlatAppearance.BorderSize = 0
$playButton.BackColor = $green
$playButton.ForeColor = $white
$playButton.Cursor = [System.Windows.Forms.Cursors]::Hand
$playButton.Location = New-Object System.Drawing.Point -ArgumentList 532, 16
$playButton.Size = New-Object System.Drawing.Size -ArgumentList 232, 54
$tips.SetToolTip($playButton, 'Start the game with the choices above (Enter also starts)')

$controlsButton = New-Object System.Windows.Forms.Button
$controlsButton.Text = 'All controls...'
$controlsButton.Font = New-Font 10
$controlsButton.FlatStyle = 'Flat'
$controlsButton.FlatAppearance.BorderColor = $line
$controlsButton.BackColor = $paper
$controlsButton.ForeColor = $ink
$controlsButton.Cursor = [System.Windows.Forms.Cursors]::Hand
$controlsButton.Location = New-Object System.Drawing.Point -ArgumentList 18, 22
$controlsButton.Size = New-Object System.Drawing.Size -ArgumentList 150, 42
$tips.SetToolTip($controlsButton, 'Every keyboard, mouse and controller binding')

$closeButton = New-Object System.Windows.Forms.Button
$closeButton.Text = 'Close'
$closeButton.Font = New-Font 10
$closeButton.FlatStyle = 'Flat'
$closeButton.FlatAppearance.BorderColor = $line
$closeButton.BackColor = $paper
$closeButton.ForeColor = $ink
$closeButton.Location = New-Object System.Drawing.Point -ArgumentList 180, 22
$closeButton.Size = New-Object System.Drawing.Size -ArgumentList 90, 42

$footNote = New-Object System.Windows.Forms.Label
$footNote.Text = 'Choices are saved for next time.'
$footNote.Font = New-Font 9
$footNote.ForeColor = $muted
$footNote.AutoSize = $true
$footNote.Location = New-Object System.Drawing.Point -ArgumentList 292, 36

$footer.Controls.Add($playButton)
$footer.Controls.Add($controlsButton)
$footer.Controls.Add($closeButton)
$footer.Controls.Add($footNote)

# The body sits between them, with fixed spots so nothing overlaps.
$body = New-Object System.Windows.Forms.Panel
$body.Dock = 'Fill'
$body.BackColor = $paper

# ----- Graphics and speed
$quick = New-Section 'Graphics and speed' 14 10 372 196
$quickGrid = New-Grid

$pictureBox = New-Combo 200
foreach ($option in $pictures) { [void]$pictureBox.Items.Add($option.Label) }
Select-ComboValue $pictureBox $pictures.Value $settings.picture
$tips.SetToolTip($pictureBox, 'Higher is sharper and heavier on the graphics card')

$frameRateBox = New-Combo 200
foreach ($option in $frameRates) { [void]$frameRateBox.Items.Add($option.Label) }
Select-ComboValue $frameRateBox $frameRates.Value $settings.framelimit
$tips.SetToolTip($frameRateBox, 'Unlimited runs as fast as the PC can draw; the fps shows in the game window title')

$fullscreenBox = New-Object System.Windows.Forms.CheckBox
$fullscreenBox.Text = 'Start in full screen  (F11 switches in the game)'
$fullscreenBox.AutoSize = $true
$fullscreenBox.Font = New-Font 10
$fullscreenBox.ForeColor = $ink
$fullscreenBox.Checked = ($settings.fullscreen -eq 'yes')

$soundBox = New-Object System.Windows.Forms.CheckBox
$soundBox.Text = 'Sound'
$soundBox.AutoSize = $true
$soundBox.Font = New-Font 10
$soundBox.ForeColor = $ink
$soundBox.Checked = ($settings.sound -eq 'yes')

Add-GridRow $quickGrid 'Graphics quality' $pictureBox
Add-GridRow $quickGrid 'Frame rate' $frameRateBox
Add-GridWide $quickGrid $fullscreenBox
Add-GridWide $quickGrid $soundBox
$quick.Controls.Add($quickGrid)

# ----- Saves
if (Get-Command Get-SaveBackups -ErrorAction SilentlyContinue) {
  $saveBox = New-Section 'Saves' 14 216 372 200
  $saveGrid = New-Grid
  $script:saveChoices = @()
  $script:saveCombo = New-Combo 230
  $script:saveInfo = New-Object System.Windows.Forms.Label
  $script:saveInfo.AutoSize = $false
  $script:saveInfo.Size = New-Object System.Drawing.Size -ArgumentList 320, 38
  $script:saveInfo.Font = New-Font 9
  $script:saveInfo.ForeColor = $muted

  $saveButton = New-Object System.Windows.Forms.Button
  $saveButton.Text = 'Back up my save'
  $saveButton.AutoSize = $true
  $saveButton.FlatStyle = 'Flat'
  $saveButton.FlatAppearance.BorderColor = $line
  $saveButton.BackColor = $paper
  $saveButton.ForeColor = $ink
  $saveButton.Cursor = [System.Windows.Forms.Cursors]::Hand
  $tips.SetToolTip($saveButton, 'Keeps a dated copy of the save in play\save-backups')

  function Update-SaveRows([int]$keep = 0) {
    $script:saveChoices = @('current', 'fresh')
    $script:saveCombo.Items.Clear()
    [void]$script:saveCombo.Items.Add('Keep my current save')
    [void]$script:saveCombo.Items.Add('Start a new game (keeps a backup of this save)')
    foreach ($backup in @(Get-SaveBackups $play)) {
      [void]$script:saveCombo.Items.Add(("Go back to {0:yyyy-MM-dd HH:mm} - {1} ({2} files)" -f $backup.Created, $backup.Reason, $backup.FileCount))
      $script:saveChoices += ('backup:' + $backup.Id)
    }
    if ($keep -lt 0 -or $keep -ge $script:saveCombo.Items.Count) { $keep = 0 }
    $script:saveCombo.SelectedIndex = $keep
    $state = Get-SaveSummary (Get-SavesFolder $play)
    if (-not $state.Exists -or $state.Count -eq 0) {
      $script:saveInfo.Text = 'No save yet - the game makes one on its first start.'
    } else {
      $script:saveInfo.Text = ("Current save: {0} files, last written {1:yyyy-MM-dd HH:mm}" -f $state.Count, $state.Newest)
    }
  }

  $saveButton.Add_Click({
    try {
      $keep = $script:saveCombo.SelectedIndex
      $id = New-SaveBackup $play 'manual'
      if ($id) { [System.Windows.Forms.MessageBox]::Show($form, "Saved as $id", 'Mario Sports Mix') | Out-Null }
      else { [System.Windows.Forms.MessageBox]::Show($form, 'There is no save yet to back up.', 'Mario Sports Mix') | Out-Null }
      Update-SaveRows $keep
    } catch {
      [System.Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'Mario Sports Mix') | Out-Null
    }
  })

  Update-SaveRows
  Add-GridRow $saveGrid 'Start from' $script:saveCombo
  Add-GridRow $saveGrid '' $saveButton
  Add-GridRow $saveGrid '' $script:saveInfo
  $saveBox.Controls.Add($saveGrid)
  $body.Controls.Add($saveBox)
}

# ----- Remotes and controllers
$remotes = New-Section 'Players and controllers' 398 10 368 406
$remoteGrid = New-Grid
$remoteNote = New-Object System.Windows.Forms.Label
$remoteNote.AutoSize = $false
$remoteNote.Size = New-Object System.Drawing.Size -ArgumentList 320, 56
$remoteNote.Font = New-Font 9
$remoteNote.ForeColor = $muted
$remoteNote.Text = (@(
  'Keyboard and mouse always play as Player 1.',
  'A plugged-in gamepad (Xbox, PlayStation, Switch) joins as Player 1 too, or as the next player: up to 4 can play.'
) -join [Environment]::NewLine)
$noteRow = $remoteGrid.RowCount
$remoteGrid.RowCount = $noteRow + 1
$remoteGrid.Controls.Add($remoteNote, 0, $noteRow)
$remoteGrid.SetColumnSpan($remoteNote, 2)
$script:playerBoxes = @()
for ($p = 1; $p -le 4; $p++) {
  $box = New-Combo 200
  foreach ($label in $attachLabels) { [void]$box.Items.Add($label) }
  Select-ComboValue $box $attachValues $settings["player$p"]
  $script:playerBoxes += $box
  Add-GridRow $remoteGrid "Player $p" $box
}
$remotes.Controls.Add($remoteGrid)

$body.Controls.Add($quick)
$body.Controls.Add($remotes)

$form.Controls.Add($body)
$form.Controls.Add($helpPanel)
$form.Controls.Add($footer)
$form.Controls.Add($header)
$helpPanel.Controls.Add($helpLabel)

$playButton.Add_Click({
  try {
    $settings.picture = $pictures[$pictureBox.SelectedIndex].Value
    $settings.fullscreen = if ($fullscreenBox.Checked) { 'yes' } else { 'no' }
    $settings.sound = if ($soundBox.Checked) { 'yes' } else { 'no' }
    $settings.framelimit = $frameRates[$frameRateBox.SelectedIndex].Value
    for ($p = 1; $p -le 4; $p++) {
      $settings["player$p"] = $attachValues[$script:playerBoxes[$p - 1].SelectedIndex]
    }
    Save-Config
    Apply-Controllers
    if ($script:saveCombo) {
      $choice = $script:saveChoices[$script:saveCombo.SelectedIndex]
      if ($choice -and $choice -ne 'current') { [void](Prepare-SaveForLaunch $play $choice) }
    }
    Start-Game
    $form.Close()
  } catch {
    [System.Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'Mario Sports Mix') | Out-Null
  }
})

$closeButton.Add_Click({ $form.Close() })

$controlsButton.Add_Click({
  $text = @(
    'Keyboard and mouse (always ready for Player 1)',
    '  Mouse                    Aim / pointer',
    '  Left click or E/Enter    A: confirm, pass, shoot',
    '  Right click or Backspace B: cancel, back',
    '  W A S D or arrows        Move',
    '  Q                        Shake the remote: super shot, recover balance',
    '  1 / 2                    Buttons 1 and 2',
    '  = / -                    Plus / minus',
    '  H                        Home',
    '  C / Z                    Nunchuk C / Z',
    '  X, C, Z, V               Classic Controller L, R, ZL, ZR',
    '  F2 / F3                  Next attachment / MotionPlus',
    '  Space                    Balance Board',
    '  F11 or Alt+Enter         Full screen',
    '',
    'Gamepad (Xbox, PlayStation, Switch, any SDL3 controller)',
    '  Left stick               Move',
    '  Right stick              Aim (click the right stick to recenter)',
    '  Right face button        A: confirm, pass, shoot',
    '  Bottom face or ZR        B: cancel, back',
    '  R shoulder               Shake the remote: super shot, recover balance',
    '  Left / top face          Buttons 1 / 2',
    '  L shoulder / ZL          Nunchuk C / Z',
    '  D-pad                    D-pad',
    '  Start / Back             Plus / minus',
    '  Guide / Home             Home',
    '',
    'Every key can be changed in play\controllers.ini.'
  ) -join [Environment]::NewLine
  [System.Windows.Forms.MessageBox]::Show($form, $text, 'Mario Sports Mix controls') | Out-Null
})

$form.AcceptButton = $playButton
$form.CancelButton = $closeButton

$form.Add_Shown({
  $playButton.Focus()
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
      foreach ($box in $script:playerBoxes) { $players += $attachValues[$box.SelectedIndex] }
      $summary = "selftest: ok picture={0} framelimit={1} fullscreen={2} sound={3} players={4} size={5}x{6}" -f `
        $pictures[$pictureBox.SelectedIndex].Value, $frameRates[$frameRateBox.SelectedIndex].Value, $fullscreenBox.Checked, $soundBox.Checked,
        ($players -join ','), $form.Width, $form.Height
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
