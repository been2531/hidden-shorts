#!/bin/bash
# Fast-look episode render: EEVEE 4spp, 540x960, 15 fps, nice 19 (budget <=20 min wall). Usage: blender/render_episode_eevee.sh OUTDIR
cd "$(dirname "$0")/.."; PY=/workspace/.bpyenv/bin/python; O=${1:-out/hs_001_v2_eevee/shots}; E="engine=eevee samples=4"; t0=$(date +%s)
run(){ echo "=== $(date +%T) $*"; nice -n 19 $PY "$@" 2>&1 | grep -E "frames in|Error|Traceback"; }
for m in seabed dive anchorA plough lay repair; do run blender/shot_ocean.py -- mode=$m $E out=$PWD/$O/$m; done
run blender/shot_ocean.py -- mode=anchorB $E out=$PWD/$O/anchorB
run blender/shot_fiber_macro.py -- $E out=$PWD/$O/fiber
run blender/shot_globe_cables.py -- palette=bright frames=60 $E out=$PWD/$O/globe
run blender/shot_cable_crosssection.py -- style=v2 frames=75 $E f0=1 f1=30 out=$PWD/$O/xsecA
run blender/shot_cable_crosssection.py -- style=v2 frames=75 $E f0=31 f1=75 out=$PWD/$O/xsecB
echo "=== $(date +%T) DONE wall $(( $(date +%s) - t0 )) s"
