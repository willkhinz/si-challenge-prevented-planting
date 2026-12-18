#!/bin/sh
# Render a film scene in short Blender runs, so memory stays green.
#
# Cycles' footprint grows by about 80-100 MB a frame over a long animation here, on top of about 13 GB for the world
# scene itself (seen Dec 18: 50 GB by frame 490 in one run on a 32 GB Mac, swap nearly full), so each run renders
# CHUNK frames and exits (40: peaks near 16 GB). Frames already on disk are skipped, so it can be stopped and started
# again at any time. A watchdog checks macOS memory pressure every 5 s and stops Blender (and this script) if it
# leaves green.
#
#   scripts/film_scene/render_chunks.sh world|county FIRST_FRAME LAST_FRAME [CHUNK] [extra args for the scene]
SCENE=$1; F0=$2; F1=$3; CHUNK=${4:-40}
[ $# -ge 4 ] && shift 4 || shift $#
ROOT=/Users/whinz/SI
FILM=$ROOT/data/interim/arbiter_video_v2/film
OUT=$FILM/$SCENE
LOG=$FILM/${SCENE}_render.log
mkdir -p "$OUT"
f=$F0
while [ "$f" -le "$F1" ]; do
  while [ "$f" -le "$F1" ] && [ -f "$(printf "%s/f%04d.png" "$OUT" "$f")" ]; do f=$((f + 1)); done
  [ "$f" -gt "$F1" ] && break
  e=$((f + CHUNK - 1)); [ "$e" -gt "$F1" ] && e=$F1
  lvl=$(sysctl -n kern.memorystatus_vm_pressure_level)
  if [ "$lvl" != "1" ]; then echo "memory pressure level $lvl before frames $f-$e: not starting"; exit 3; fi
  a=$(python3 -c "print($f / 30)"); b=$(python3 -c "print($e / 30)")
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \
    -P "$ROOT/scripts/film_scene/$SCENE.py" -- --samples 64 --from "$a" --to "$b" "$@" >> "$LOG" 2>&1 &
  bp=$!
  peak=""
  while kill -0 "$bp" 2>/dev/null; do
    sleep 5
    peak=$(top -l 1 -pid "$bp" -stats mem 2>/dev/null | grep -E '^[0-9.]+[KMGB]' | tail -1)
    if [ "$(sysctl -n kern.memorystatus_vm_pressure_level)" != "1" ]; then
      sleep 5
      lvl=$(sysctl -n kern.memorystatus_vm_pressure_level)
      if [ "$lvl" != "1" ]; then
        kill "$bp"; wait "$bp" 2>/dev/null
        echo "memory pressure level $lvl during frames $f-$e (Blender at $peak): stopped"; exit 3
      fi
    fi
  done
  wait "$bp" || { echo "Blender failed on frames $f-$e (see $LOG)"; exit 2; }
  echo "frames $f-$e done (Blender at $peak near the end)"
  f=$((e + 1))
done
echo "$SCENE: frames $F0-$F1 all rendered"
