#!/usr/bin/env bash
# Usage: ./stills.sh <outdir> <frame> [frame ...]   (bundles once, then renders each frame as a JPEG + a contact sheet)
set -euo pipefail
cd "$(dirname "$0")"
OUT=$1; shift
B=${REMOTION_BROWSER:-}
GL=${GL:-swangle}
npx remotion bundle src/index.ts --out-dir build --log=error >/dev/null
mkdir -p "$OUT"
for f in "$@"; do
  npx remotion still build Demo "$OUT/f_$(printf %04d "$f").jpg" --frame="$f" --gl="$GL" ${B:+--browser-executable=$B} --image-format=jpeg --log=error ${PROPS:+--props="$PROPS"}
done
ls "$OUT"/f_*.jpg | head -12 | sed 's/^/-i /' | tr '\n' ' ' > /tmp/rvs_inputs
n=$(ls "$OUT"/f_*.jpg | head -12 | wc -l)
ffmpeg -hide_banner -loglevel error -y $(cat /tmp/rvs_inputs) -filter_complex "$(for i in $(seq 0 $((n-1))); do printf '[%d]scale=270:480[v%d];' $i $i; done)$(for i in $(seq 0 $((n-1))); do printf '[v%d]' $i; done)xstack=inputs=$n:layout=$(python3 -c "
n=$n; c=min(n,6); print('|'.join(f'{(i%c)*270}_{(i//c)*480}' for i in range(n)))")" "$OUT/sheet.jpg"
echo "$OUT/sheet.jpg"
