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

ICD=$(ls /usr/share/vulkan/icd.d/lvp_icd*.json 2>/dev/null | head -1 || true)
[ -n "$ICD" ] && export VK_ICD_FILENAMES="$ICD"

export WII_RECOMP_MUTE=1
export WII_RECOMP_SCALE=1
# Per-second activity (including the pictures that reached the screen: the frame rate) and
# the runtime's own frame-rate log, so the run leaves a real fps number beside the shots.
export WII_RECOMP_ACTIVITY=1
export WII_RECOMP_FPS_LOG=1
PIPE_PATH="$HERE/smoke/control"
export WII_RECOMP_CONTROL="$PIPE_PATH"

# The game gets a hard 360 s ceiling (SIGKILL 10 s later if it ignores SIGTERM); the script
# normally ends it earlier with the console's power button.
timeout -k 10 360s bash -c 'cd play && exec ./wii-recomp "games/'"$ID"'.wrd"' > smoke/run.log 2>&1 &
GAME_PID=$!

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
  sleep 3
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
  sleep 3
  echo "shot $HERE/smoke/shot-15.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-16.ppm" >&9
  # Single Player matchup screen: pointer onto "2 on 2" (top right button), click A.
  sleep 2
  echo "pointer 0.48 -0.30" >&9
  sleep 3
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
  sleep 3
  echo "shot $HERE/smoke/shot-20.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-21.ppm" >&9
  # Mario is locked in on Select Character. The game now fills the three CPU slots on its
  # own, one card at a time, then cuts to the VS screen and loads the match. Keep pressing
  # A to skip any prompt and take a picture every 4 s through all of it.
  for n in $(seq 22 40); do
    sleep 2
    echo "press a" >&9
    sleep 2
    echo "shot $HERE/smoke/shot-$n.ppm" >&9
  done
  # In the match: run, shoot, let go — then the activity log has a real frame rate.
  sleep 2
  echo "hold right" >&9
  echo "stick 0.8 0.0" >&9
  echo "nunchuk stick 0.8 0.0" >&9
  sleep 2
  echo "press a" >&9
  sleep 1
  echo "shot $HERE/smoke/shot-41.ppm" >&9
  sleep 1
  echo "press a" >&9
  sleep 1
  echo "shot $HERE/smoke/shot-42.ppm" >&9
  sleep 2
  echo "release right" >&9
  echo "stick 0.0 0.0" >&9
  echo "nunchuk stick 0.0 0.0" >&9
  echo "press a" >&9
  sleep 1
  echo "shot $HERE/smoke/shot-43.ppm" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-44.ppm" >&9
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

echo "--- run log highlights:"
grep -E "drive:|title |running from|vi:|panic|fatal|crash|stop:" smoke/run.log | head -20 || true
echo "--- last lines:"
tail -n 8 smoke/run.log || true
for ppm in smoke/shot-*.ppm; do
  [ -f "$ppm" ] && python3 scripts/ppm2png.py "$ppm"
done
# Frame rate from the runtime's per-second activity lines: "N to screen" is the pictures
# that reached the screen that second. The number is for the software Vulkan driver this
# headless test runs on, not a GPU.
grep -aE "^second [0-9]+:" smoke/run.log > smoke/activity.txt || true
awk '/^second [0-9]+:/ { n=-1; for (i=1; i<=NF; i++) if ($i=="to" && $(i+1)=="screen") n=$(i-1); if (n>=0) { s+=n; c++; if (c==1 || n<min) min=n; if (n>max) max=n } } END { if (c) printf "frames shown per second: avg %.1f, min %d, max %d over %d s\n", s/c, min, max, c; else print "no per-second activity lines in the log" }' smoke/activity.txt | tee smoke/fps.txt
grep -aiE "fps" smoke/run.log | tail -5 >> smoke/fps.txt || true
echo "--- frame rate:"
cat smoke/fps.txt
SHOTS=$(ls smoke/shot-*.png 2>/dev/null | wc -l)
echo "Screenshots written: $SHOTS"
[ "$SHOTS" -gt 0 ]
