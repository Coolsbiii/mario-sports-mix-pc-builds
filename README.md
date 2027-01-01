# Mario Sports Mix — native PC builds (public CI twin)

Public build and play-test harness for the Mario Sports Mix native PC port. The source of
truth is the private repo `Coolsbiii/mario-sports-mix-pc`; this twin carries the same
scripts and is public so GitHub Actions runs free (the private repo's minutes are blocked).

**Downloads**

- **Windows build**: the [`latest` release](../../releases/tag/latest) —
  `mario-sports-mix-pc-windows.zip` (single zip, LZMA — open with 7-Zip or WinRAR). Extract,
  then run `play\Play.bat`.
- **Play-test screenshots**: the [`playtest` release](../../releases/tag/playtest) —
  `shot-N.png` from a headless boot (Xvfb + lavapipe) of the built Linux game, taken through
  the runtime's control pipe: boot, Exhibition, Single Player, 2 on 2, Select Character with
  Mario picked, the CPU picks, the difficulty dialog, the VS screen, the match and shots in
  it. `fps.txt` holds the frame rate and frame times the run showed (`WII_RECOMP_FPS_LOG` /
  `WII_RECOMP_FRAME_LOG`: avg/min/max fps, avg/p95/max ms, slow frames; software Vulkan, not
  a GPU).
- **Mouse and keyboard prompts**: the build applies `scripts/apply-mod.py` to the extracted
  disc before translating it, redrawing the game's own Wii button icons (the `B` badge on
  menu buttons, the tutorial and how-to-play button textures and the icon fonts the HUD and
  messages use) as the PC key that does the job: A is the left mouse button, B the right,
  and the keyboard for the rest (see `scripts/controllers.ini`). The files are repacked with
  `n.exe` from MSM-Deluxe-Tools. The launcher's **Controls** page (and `launch.sh`'s
  Controls help) lists both the keyboard/mouse and controller bindings; the motion actions
  ("shake the Wii Remote": super shots, recovering balance) are **Q** on the keyboard and
  the **R shoulder** on a controller.
- **HD texture packs**: drop a Dolphin-style texture pack's PNG or DDS files in
  `play/mods/textures/` (any folder layout — the archive.org RMKE01 pack keeps its own
  folders of `.dds` files) and they replace the game's textures at draw time, at any picture
  size; a texture with no matching file keeps the game's own. `play/HD-TEXTURES.txt` explains
  installing the RMKE01 HD texture pack (archive.org item `rmke-01`). With
  `WII_RECOMP_TEXTURE_LOG=1` the log names every texture the game draws as
  `tex1_<w>x<h>_<hash>_<format>` and every replacement it made. Built from
  `runtime-extra/hd_textures.c` and `stb_image.h`, hooked into the runtime's gx_texture.c by
  `scripts/patch-runtime.py`; `saves.yml` tests the hash, DDS decode and replacement path.
- **Frame rate**: the launcher's Frame rate setting (and `WII_RECOMP_FPS_LIMIT=30|60|0`
  for hand runs: 60 is the game's own timing, 30 halves it, 0 unlocks it so the game's
  frame loop runs as fast as the PC draws, audio and input left on their real-time
  clocks). While the setting is on the window's title shows the fps and frame time in ms
  each second. `vi.c`, `gx_fifo.c`, `gx_draw.c` and `window.c` are patched by
  `scripts/patch-runtime.py`; the play test also boots 45 s unlocked and 25 s capped at
  30 fps, and reports each run's highest fps in `fps.txt` (the 30 fps cap must hold).
- **First time?** Double-click `play\Play.bat` (or `play\Launch.bat`): one dark window
  opens with Nintendo's own Mario Sports Mix logo, key art and cover, the big **PLAY**
  button, a **Controllers** page and a **Controls** page. Mouse and keyboard already work.
  On **Controllers** pick what drives each player (keyboard + mouse, gamepad, or both),
  the Wii remote type, and check which pads Windows sees (official pictures of the Xbox,
  PlayStation and Switch pads sit on the page); on **Controls** every game button is
  listed with its key: press **Change** and the next key pressed becomes the binding (Esc
  cancels, Del clears it), and the gamepad drawing shows the layout for the chosen remote
  type and pad family (Xbox, PlayStation, Switch or auto-detected) - pad buttons map by
  position, so every controller works. The Windows job checks the launcher in real Windows
  PowerShell 5.1 and publishes pictures of every page to `playtest` (`launcher.png`,
  `launcher-settings.png`, `launcher-controllers.png`, `launcher-controls.png`).
- **Save backups, restore and slots**: the launcher (`Launch.bat` / `launch.sh`) has Save
  data rows: it lists the game's saves, backs them up with timestamps into
  `play/save-backups/`, restores any backup, and starts from a chosen backup or from a fresh
  Wii-style save. The current save is always backed up and checked before it is replaced or
  reset. From the command line: `scripts/saves-cli.ps1` (Windows) or `scripts/saves.py`
  (Linux). The saves folder is the runtime's own: `play/saves/`, or `WII_RECOMP_SAVES` when
  set. `saves.yml` runs `scripts/test-saves.sh` on both tools.

**What runs here**

- `linux`: builds the game from the USA disc (RMKE01, SHA-1 checked) at 3x render scale,
  boots it headless, plays it into a match with screenshots and prints the frame rate. The
  same run replaces one boot texture from a Dolphin-named DDS in `play/mods/textures` and
  checks the log shows it replaced, publishes `textures.txt` (the game's texture pack
  names) and `gaps.txt`/`unsupported.txt` (what the runtime didn't do as the Wii's chip
  would), then boots 45 s unlocked (`WII_RECOMP_FPS_LIMIT=0`) and reports the highest fps
  it reached in `fps.txt` (`unlocked.log` keeps that run's log).
- `windows`: builds the Windows game (MSYS2 CLANG64 + clang + the `-D_FILE_OFFSET_BITS=64`
  patch for the >2 GB `.wrd`), uploads the artifact and publishes the single zip.
- `wine`: boots the Windows exe under Wine + lavapipe as an extra smoke test.

No game data is committed here; the CI-built releases contain the game's data because the
build is made from the disc. GPL-3.0; credits in `CREDITS.md`.

**Ollie watch (every 15 minutes)**

`.github/workflows/ollie-watch.yml` runs `scripts/ollie-watch.py` on a 15-minute cron. It never
touches the build itself: it reads the newest `build.yml` run, re-dispatches it when it died
before getting a runner, reads the play-test log and screenshots and the `latest` release when a
run finishes, and keeps the picture in the open issue **Ollie watch** (commenting only when the
run state changes, so each finish or re-dispatch is one notification). The same text is
published to the rolling `watch` release as `status.md` and `status.json` for anything that
cannot read issues.
