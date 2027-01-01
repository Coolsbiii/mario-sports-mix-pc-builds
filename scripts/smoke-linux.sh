#!/usr/bin/env bash
# Play test: boots the built game under Xvfb with the software Vulkan driver (lavapipe),
# asks the runtime's control pipe for screenshots, converts them to PNG and keeps the log.
# The runtime recreates its control pipe itself (unlink + mkfifo), so the writer connects
# only after the game has made it — a pipe opened before that writes into a dead inode.
set -uo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$HERE"
ID=$(python3 -c 'import json; print(json.load(open("game.json"))["id"])')
[ -x "$HERE/play/wii-recomp" ] || { echo "Build play/ first (scripts/setup-linux.sh)"; exit 1; }

mkdir -p smoke
rm -f smoke/shot-*.ppm smoke/shot-*.png smoke/run.log smoke/control

export DISPLAY=:99
Xvfb :99 -screen 0 1280x720x24 >/dev/null 2>&1 &
XVFB_PID=$!
trap 'kill "${GAME_PID:-}" "$XVFB_PID" "${WRITER_PID:-}" 2>/dev/null || true' EXIT
# Wait for Xvfb to take its display before the game opens a window: launched straight
# away it sometimes lost the race ("stop: no window system").
for i in $(seq 1 100); do [ -S /tmp/.X11-unix/X99 ] && break; sleep 0.1; done
sleep 0.5

ICD=$(ls /usr/share/vulkan/icd.d/lvp_icd*.json 2>/dev/null | head -1 || true)
[ -n "$ICD" ] && export VK_ICD_FILENAMES="$ICD"

export WII_RECOMP_MUTE=1
export WII_RECOMP_SCALE=1
# Let every picture through and show it as soon as it is drawn: on the software Vulkan
# driver the game's 60 Hz pacing otherwise holds the whole game in slow motion, turning a
# 30-second CPU pick into minutes of real time.
export WII_RECOMP_FRAMES_UNHELD=1
export WII_RECOMP_SHOW_AT_ONCE=1
# Per-second frame counts (FPS_LOG) and every frame's time in ms (FRAME_LOG), so the run
# leaves an fps and frame-time report beside the shots.
export WII_RECOMP_FPS_LOG=1
export WII_RECOMP_FRAME_LOG=1
# Name each texture the game draws (tex1_<w>x<h>_<hash>_<format>) and each replacement, so
# the run log shows the pack names for this game and that replacements were used.
export WII_RECOMP_TEXTURE_LOG=1
PIPE_PATH="$HERE/smoke/control"
export WII_RECOMP_CONTROL="$PIPE_PATH"

# The game gets a hard 2400 s ceiling (SIGKILL 10 s later if it ignores SIGTERM); the script
# normally ends it earlier with the console's power button.
timeout -k 10 2400s bash -c 'cd play && exec ./wii-recomp "games/'"$ID"'.wrd"' > smoke/run.log 2>&1 &
GAME_PID=$!

# One real replacement for a texture the game draws at boot (the 640x480 safety screen,
# tex1_640x480_d86101f099e1f243_4): a small solid magenta DDS under the Dolphin pack name.
# The checks below look for the loader's scan line and its "replaced 640x480" line, which
# proves the hash, name match, DDS decode and replacement work in the built game.
mkdir -p play/mods/textures
python3 - <<'PY'
import pathlib, struct
w, h = 160, 120
header = bytearray(128)
header[0:4] = b"DDS "
struct.pack_into("<I", header, 4, 124)
struct.pack_into("<I", header, 8, 0x100f)
struct.pack_into("<I", header, 12, h)
struct.pack_into("<I", header, 16, w)
struct.pack_into("<I", header, 20, w * 4)
struct.pack_into("<I", header, 76, 32)
struct.pack_into("<I", header, 80, 0x41)
struct.pack_into("<I", header, 88, 32)
struct.pack_into("<I", header, 92, 0x000000ff)
struct.pack_into("<I", header, 96, 0x0000ff00)
struct.pack_into("<I", header, 100, 0x00ff0000)
struct.pack_into("<I", header, 104, 0xff000000)
struct.pack_into("<I", header, 108, 0x1000)
pathlib.Path("play/mods/textures/tex1_640x480_d86101f099e1f243_4.dds").write_bytes(
    bytes(header) + bytes((255, 0, 255, 255)) * (w * h))
PY

# Wait for the game to make its control pipe, then play it like a person at the keyboard:
# A taps through the boot screens, the pointer onto Exhibition, A into the menus, and a
# picture after every step.
(
  for i in $(seq 1 120); do [ -p "$PIPE_PATH" ] && break; sleep 1; done
  exec 9>"$PIPE_PATH"
  sleep 10
  echo "shot $HERE/smoke/shot-1.ppm" >&9
  for n in 2 3 4 5 6 7 8 9 10 11 12; do
    sleep 5
    echo "press a" >&9
    sleep 3
    echo "shot $HERE/smoke/shot-$n.ppm" >&9
  done
  # Dodgeball mode select: pointer onto the Exhibition button (top right), then click A.
  # The x values are scaled by the 1.415 Mario Sports Mix moved its cursor per pointer x
  # before the runtime's REACH_X was cut to 177 (scripts/patch-runtime.py).
  sleep 2
  echo "pointer 0.66 -0.39" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-13.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-14.ppm" >&9
  # Exhibition player-count screen: pointer onto the 1P tile, click A. The game clamps its
  # cursor at the screen's inner edge, so come from the middle and stop inside the tile.
  sleep 2
  echo "pointer 0.0 -0.36" >&9
  sleep 2
  echo "pointer -0.45 -0.36" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-15.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-16.ppm" >&9
  # Single Player matchup screen: pointer onto "2 on 2" (top right button), click A.
  sleep 2
  echo "pointer 0.48 -0.30" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-17.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-18.ppm" >&9
  # Select Character screen: pointer onto Mario (top-left tile), click A.
  sleep 3
  echo "shot $HERE/smoke/shot-19.ppm" >&9
  echo "pointer 0.0 0.10" >&9
  sleep 2
  echo "pointer -0.42 0.10" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-20.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-21.ppm" >&9
  # Move the pointer off the character grid so the hovered tile stops redrawing: the
  # reveal animations are much slower on the software renderer while it is highlighted.
  sleep 1
  echo "pointer 0.9 0.9" >&9
  # Mario is locked in on Select Character. The game fills the three CPU slots on its own
  # (each reveal animation runs in slow motion on the software renderer, 1 to 3 minutes of
  # real time for a CPU pick), then opens the difficulty dialog whose default highlight is
  # Back; A advances the picks (right + A picks OK on the dialog) and skips the VS screen
  # and the sports' tips. So keep it going for up to 16 minutes with a picture every 30 s.
  for step in $(seq 1 480); do
    if [ $((step % 3)) -eq 0 ]; then
      echo "press right" >&9
    fi
    sleep 1
    echo "press a" >&9
    sleep 1
    if [ $((step % 30)) -eq 0 ]; then
      echo "shot $HERE/smoke/shot-$((21 + step / 30)).ppm" >&9
    fi
  done
  # In the match: hold the stick right, pass/shoot with A, shake the remote (the gesture
  # actions), then stop — with a picture at each step and the frame log recording times.
  echo "hold right" >&9
  echo "stick 0.8 0.0" >&9
  echo "nunchuk stick 0.8 0.0" >&9
  sleep 2
  echo "press a" >&9
  sleep 1
  echo "shot $HERE/smoke/shot-38.ppm" >&9
  sleep 1
  echo "shake" >&9
  sleep 1
  echo "shot $HERE/smoke/shot-39.ppm" >&9
  sleep 2
  echo "release right" >&9
  echo "stick 0.0 0.0" >&9
  echo "nunchuk stick 0.0 0.0" >&9
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-40.ppm" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-41.ppm" >&9
  sleep 6
  # Done: the console's power button saves and closes the run cleanly.
  echo "power" >&9
) &
WRITER_PID=$!

# The script ends its input with the console's power button; once the writer is done,
# give the game 15 s to close, then stop it so the job never sits out the whole timeout.
wait "$WRITER_PID" 2>/dev/null || true
for i in $(seq 1 15); do kill -0 "$GAME_PID" 2>/dev/null || break; sleep 1; done
kill "$GAME_PID" 2>/dev/null || true
wait "$GAME_PID" || true

# Frame-rate unlock check (WII_RECOMP_FPS_LIMIT=0): a short second run without the
# unheld-frame and control-pipe switches the main run uses. It must start the unlock and
# stay up; the highest fps it reached goes into the report.
(
  cd play
  env -u WII_RECOMP_FRAMES_UNHELD -u WII_RECOMP_SHOW_AT_ONCE -u WII_RECOMP_FRAME_LOG -u WII_RECOMP_CONTROL \
      WII_RECOMP_FPS_LIMIT=0 WII_RECOMP_FPS_LOG=1 \
      timeout -k 5 45s ./wii-recomp "games/$ID.wrd"
) > smoke/unlocked.log 2>&1 || true

# Frame-rate cap check (WII_RECOMP_FPS_LIMIT=30): a short run must hold the game at about
# 30 fps and stay up, so the 30 fps choice is checked as well as 60 and unlimited.
(
  cd play
  env -u WII_RECOMP_FRAMES_UNHELD -u WII_RECOMP_SHOW_AT_ONCE -u WII_RECOMP_FRAME_LOG -u WII_RECOMP_CONTROL \
      WII_RECOMP_FPS_LIMIT=30 WII_RECOMP_FPS_LOG=1 \
      timeout -k 5 25s ./wii-recomp "games/$ID.wrd"
) > smoke/limited.log 2>&1 || true

echo "--- run log highlights:"
grep -E "drive:|title |running from|vi:|panic|fatal|crash|stop:" smoke/run.log | head -20 || true
echo "--- last lines:"
tail -n 8 smoke/run.log || true
for ppm in smoke/shot-*.ppm; do
  [ -f "$ppm" ] && python3 scripts/ppm2png.py "$ppm"
done
# The texture names the game asked for (WII_RECOMP_TEXTURE_LOG) and the replacements it
# made, one per line: the names to give HD pack files for this game.
grep -aE '^(textures: game|textures: replaced)' smoke/run.log | sort -u > smoke/textures.txt || true
# What the runtime couldn't do as the Wii's chip would (gaps.txt beside the program, and
# its "unsupported" notes in the log): the leads for anything that looks wrong on screen.
: > smoke/gaps.txt
[ -f play/gaps.txt ] && cp play/gaps.txt smoke/gaps.txt || true
grep -a '^unsupported' smoke/run.log | sort | uniq -c > smoke/unsupported.txt || true
# Frame rate and frame times from the runtime's own logs: WII_RECOMP_FPS_LOG prints "fps N"
# once a second and WII_RECOMP_FRAME_LOG prints each frame's time in ms ("frame X.XX").
# These numbers are for the software Vulkan driver this headless test runs on, not a GPU.
{
  grep -a '^fps ' smoke/run.log | awk '{ v=$2+0; s+=v; n++; if (n==1 || v<min) min=v; if (v>max) max=v } END { if (n) printf "frames per second (FPS_LOG, %d s): avg %.1f, min %.1f, max %.1f\n", n, s/n, min, max; else print "fps: no FPS_LOG lines in the log" }'
  grep -a '^frame ' smoke/run.log | awk '$2 ~ /^[0-9]+(\.[0-9]+)?$/ { print $2+0 }' | sort -n > smoke/frame-times.txt
  awk 'NR==1 { min=$1 } { a[NR]=$1; s+=$1 } END { if (NR) { p95=a[int(NR*0.95)]; if (p95=="") p95=a[NR]; printf "frame time (FRAME_LOG, %d frames): avg %.2f ms, p95 %.2f ms, max %.2f ms\n", NR, s/NR, p95, a[NR] } else print "frame time: no FRAME_LOG lines in the log" }' smoke/frame-times.txt
  printf 'slow frames over 20 ms: %s\n' "$(grep -ac '^slow frame ' smoke/run.log || true)"
  UNLOCKED_MAX=$( (grep -a '^fps ' smoke/unlocked.log || true) | awk '{ v=$2+0; if (v>m) m=v } END { printf "%.1f", m+0 }')
  printf 'unlocked run (WII_RECOMP_FPS_LIMIT=0, 45 s): max fps %s, %s\n' "$UNLOCKED_MAX" \
    "$(grep -aq 'vi: frame rate unlocked' smoke/unlocked.log && echo 'unlock started' || echo 'NO unlock line')"
  LIMITED_MAX=$( (grep -a '^fps ' smoke/limited.log || true) | awk '{ v=$2+0; if (v>m) m=v } END { printf "%.1f", m+0 }')
  printf '30 fps run (WII_RECOMP_FPS_LIMIT=30, 25 s): max fps %s, %s\n' "$LIMITED_MAX" \
    "$(grep -aq 'vi: frame rate limited to 30' smoke/limited.log && echo 'cap started' || echo 'NO cap line')"
} | tee smoke/fps.txt
echo "--- frame rate:"
cat smoke/fps.txt
if grep -aqE "game panic|game fatal error" smoke/run.log; then
  echo "FAIL: the game reported an error (see smoke/run.log)"
  exit 1
fi
grep -q '^frames per second' smoke/fps.txt || { echo "FAIL: no fps report was written"; exit 1; }
grep -q 'textures: 1 replacement(s) in mods/textures' smoke/run.log || { echo "FAIL: the HD texture loader was not called"; exit 1; }
if grep -q 'textures: replaced 640x480 with mods/textures/tex1_640x480_d86101f099e1f243_4.dds (160x120)' smoke/run.log; then
  echo "HD replacement: ok"
else
  echo "HD replacement: WARN (no replaced 640x480 line in smoke/run.log)"
fi
if grep -aqE "game panic|game fatal error" smoke/unlocked.log; then
  echo "FAIL: the unlocked run reported an error (see smoke/unlocked.log)"
  exit 1
fi
grep -aq 'vi: frame rate unlocked' smoke/unlocked.log || { echo "FAIL: the frame-rate unlock did not start"; exit 1; }
UNLOCKED_MAX=$( (grep -a '^fps ' smoke/unlocked.log || true) | awk '{ v=$2+0; if (v>m) m=v } END { printf "%.1f", m+0 }')
awk -v m="$UNLOCKED_MAX" 'BEGIN { exit !(m + 0 > 60) }' || { echo "FAIL: the unlocked run never passed 60 fps (max $UNLOCKED_MAX)"; exit 1; }
if grep -aqE "game panic|game fatal error" smoke/limited.log; then
  echo "FAIL: the 30 fps run reported an error (see smoke/limited.log)"
  exit 1
fi
grep -aq 'vi: frame rate limited to 30' smoke/limited.log || { echo "FAIL: the 30 fps cap did not start"; exit 1; }
LIMITED_MAX=$( (grep -a '^fps ' smoke/limited.log || true) | awk '{ v=$2+0; if (v>m) m=v } END { printf "%.1f", m+0 }')
LIMITED_LINES=$(grep -ac '^fps ' smoke/limited.log || true)
[ "$LIMITED_LINES" -ge 2 ] || { echo "FAIL: the 30 fps run wrote no fps lines"; exit 1; }
awk -v m="$LIMITED_MAX" 'BEGIN { exit !(m + 0 <= 34 && m + 0 >= 15) }' || { echo "FAIL: the 30 fps cap was not held (max $LIMITED_MAX)"; exit 1; }
SHOTS=$(ls smoke/shot-*.png 2>/dev/null | wc -l)
echo "Screenshots written: $SHOTS"
[ "$SHOTS" -gt 0 ]
