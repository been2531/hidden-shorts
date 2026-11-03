#!/bin/bash
# Low-priority sequential preview renders for hs_001 v2 (Shorts Manager keeps CPU priority).
cd "$(dirname "$0")/.." ; PY=/workspace/.bpyenv/bin/python; O=$PWD/out/hs_001_v2/shots
for spec in "$@"; do
  script=${spec%%:*}; mode=${spec#*:}
  echo "=== $(date +%T) $spec"
  if [ "$script" = ocean ]; then nice -n 19 $PY blender/shot_ocean.py -- mode=$mode out=$O/$mode 2>&1 | grep -E "frames in|Error|Traceback"
  else nice -n 19 $PY blender/$script.py -- $mode 2>&1 | grep -E "frames in|Error|Traceback"; fi
done
echo "=== $(date +%T) QUEUE DONE"
