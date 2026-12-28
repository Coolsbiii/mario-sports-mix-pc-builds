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
PIPE_PATH="$HERE/smoke/control"
export WII_RECOMP_CONTROL="$PIPE_PATH"

# The game gets a hard 280 s ceiling (SIGKILL 10 s later if it ignores SIGTERM).
timeout -k 10 280s bash -c 'cd play && exec ./wii-recomp "games/'"$ID"'.wrd"' > smoke/run.log 2>&1 &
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
  sleep 2
  echo "pointer 0.47 -0.39" >&9
  sleep 3
  echo "shot $HERE/smoke/shot-13.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-14.ppm" >&9
  # Exhibition player-count screen: pointer onto the 1P tile, click A. The game clamps its
  # cursor at the screen's inner edge and the dots travel further per unit than the tile,
  # so come from the middle and stop at -0.32 (cursor lands inside the tile, not at its edge).
  sleep 2
  echo "pointer 0.0 -0.36" >&9
  sleep 2
  echo "pointer -0.32 -0.36" >&9
  sleep 3
  echo "shot $HERE/smoke/shot-15.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 5
  echo "shot $HERE/smoke/shot-16.ppm" >&9
  # Single Player matchup screen: pointer onto "2 on 2" (top right button), click A.
  sleep 2
  echo "pointer 0.34 -0.30" >&9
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
  echo "pointer -0.30 0.10" >&9
  sleep 3
  echo "shot $HERE/smoke/shot-20.ppm" >&9
  sleep 2
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-21.ppm" >&9
  # Try the other ways the character screen could want the pick: a held press, a
  # click nearer the middle of the tile, D-pad focus + A, and the Mii button.
  echo "hold a" >&9
  sleep 1
  echo "release a" >&9
  sleep 3
  echo "shot $HERE/smoke/shot-22.ppm" >&9
  echo "pointer 0.0 0.10" >&9
  sleep 1
  echo "pointer -0.34 0.14" >&9
  sleep 2
  echo "shot $HERE/smoke/shot-23.ppm" >&9
  sleep 1
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-24.ppm" >&9
  echo "press right" >&9
  sleep 1
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-25.ppm" >&9
  echo "pointer 0.0 0.40" >&9
  sleep 1
  echo "pointer 0.02 0.55" >&9
  sleep 2
  echo "shot $HERE/smoke/shot-26.ppm" >&9
  sleep 1
  echo "press a" >&9
  sleep 4
  echo "shot $HERE/smoke/shot-27.ppm" >&9
  sleep 1
  echo "press b" >&9
  sleep 3
  echo "shot $HERE/smoke/shot-28.ppm" >&9
) &
WRITER_PID=$!

wait "$GAME_PID" || true
kill "$WRITER_PID" 2>/dev/null || true

echo "--- run log highlights:"
grep -E "drive:|title |running from|vi:|panic|fatal|crash|stop:" smoke/run.log | head -20 || true
echo "--- last lines:"
tail -n 8 smoke/run.log || true
for ppm in smoke/shot-*.ppm; do
  [ -f "$ppm" ] && python3 scripts/ppm2png.py "$ppm"
done
SHOTS=$(ls smoke/shot-*.png 2>/dev/null | wc -l)
echo "Screenshots written: $SHOTS"
[ "$SHOTS" -gt 0 ]
