#!/usr/bin/env bash
# From any directory. Recreates results in unique scratch; never overwrites a pin.
set -euo pipefail
R=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
A=$(cd -- "$R/../.." && pwd)
D="$A/source/rough-pull-sleeve-pressure"
B="$A/source/rough-pull-v3d/wrist-corrected-base.blend"
H="$A/source/rough-pull-hood-compression/angler-minnow-rough-pull-hood-compression.blend"
C="${1:-$D/pull-sleeve-pressure-study.blend}"
S=$(mktemp -d /tmp/opencode/pull-sleeve-replay.XXXXXXXX)
printf 'Scratch: %s\n' "$S"
export OPENBLAS_NUM_THREADS=1
run() { blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 1 "$@"; }
run --python "$D/apply_pressure.py" -- --output "$S/rebuilt.blend" > "$S/apply.log" 2>&1
if [[ "$C" == "--rebuilt" ]]; then C="$S/rebuilt.blend"; fi
sha256sum "$B" "$H" "$C" > "$S/inputs.sha256"
for role in wrist_base sleeve_pressure hood_only_study; do
    run --python "$R/measure_pressure.py" -- --scratch "$S/audit" --role "$role" --candidate "$C" \
        > "$S/audit-$role.log" 2>&1
done
run --python "$R/measure_pressure.py" -- --scratch "$S/audit" --report "$S/metrics.json"
run --python "$R/measure_pressure.py" -- --scratch "$S/audit" --candidate "$C" \
    --ablation --report "$S/ablation.json"
run "$B" --python "$R/stills_pressure.py" -- "$S/stills" --render wrist_base > "$S/render-wrist.log" 2>&1
run "$C" --python "$R/stills_pressure.py" -- "$S/stills" --render sleeve_pressure > "$S/render-sleeve.log" 2>&1
run "$H" --python "$R/stills_pressure.py" -- "$S/stills" --render hood_only_study > "$S/render-hood.log" 2>&1
python3 "$R/stills_pressure.py" "$S/stills" --pack "$S"
F=(259.6875 269.5 285.25 288.65625)
run "$B" --python "$R/stills_pressure.py" -- "$S/stills" --render wrist_base \
    --frames "${F[@]}" > "$S/worst-wrist.log" 2>&1
run "$C" --python "$R/stills_pressure.py" -- "$S/stills" --render sleeve_pressure \
    --frames "${F[@]}" > "$S/worst-sleeve.log" 2>&1
run "$H" --python "$R/stills_pressure.py" -- "$S/stills" --render hood_only_study \
    --frames "${F[@]}" > "$S/worst-hood.log" 2>&1
python3 "$R/stills_pressure.py" "$S/stills" --pack "$S" --frames "${F[@]}" --prefix extrema-
sha256sum --check "$S/inputs.sha256"
