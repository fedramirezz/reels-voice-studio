#!/usr/bin/env bash
# One-time setup for the animation pipeline: Blender as a Python module + free assets.
#   ./animation/setup.sh        (from the repo root, or run it from animation/)
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}
# bpy wheels need the matching Python (bpy 5.x -> Python 3.13). Check: python3 --version
if [ ! -d .venv ]; then "$PY" -m venv .venv; fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q bpy numpy requests
.venv/bin/python -c "import bpy; print('Blender', bpy.app.version_string)"

# MakeHuman base mesh, skeleton, skin weights and body-shape targets (all CC0)
MH=https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data
mkdir -p .cache/makehuman/targets .cache/fonts
fetch() { [ -s "$2" ] || curl -fsSL -o "$2" "$1"; }
fetch $MH/3dobjs/base.obj .cache/makehuman/base.obj
fetch $MH/rigs/default.mhskel .cache/makehuman/default.mhskel
fetch $MH/rigs/default_weights.mhw .cache/makehuman/default_weights.mhw
for t in universal-male-young-averagemuscle-averageweight universal-male-young-maxmuscle-averageweight \
         universal-male-young-averagemuscle-maxweight caucasian-male-young african-male-young asian-male-young; do
  fetch $MH/targets/macrodetails/$t.target .cache/makehuman/targets/$t.target
done
fetch $MH/targets/macrodetails/proportions/male-young-averagemuscle-averageweight-idealproportions.target \
      .cache/makehuman/targets/male-young-averagemuscle-averageweight-idealproportions.target
# Caption font (SIL Open Font License)
fetch https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf .cache/fonts/Anton-Regular.ttf
command -v ffmpeg >/dev/null || echo "!! install ffmpeg (brew install ffmpeg)"
echo "ready: .venv/bin/python render.py pilot1_sneeze --still"
