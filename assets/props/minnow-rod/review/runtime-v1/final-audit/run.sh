#!/usr/bin/env bash
# From repository root. The report directory must not contain previous JSONs
# if reproducing scripts that deliberately refuse to overwrite outputs.
set -eu
P=assets/props/minnow-rod
A=assets/characters/angler-minnow-fishing
D=$P/review/runtime-v1/final-audit
R=$P/review/runtime-v1/build
S=$P/source/runtime-v1
solo=$P/export/runtime-v1/minnow-rod.glb
eq=$A/export/runtime-v1/angler-minnow-fishing.glb
X=${AUDIT_SCRATCH:-$(mktemp -d /dev/shm/minnow-final.XXXXXX)}
export TMPDIR="$X"
mkdir -p "$X/views" "$X/report"
# Run component commands as observed; inventory and midgrid exit 2 on measured failures.
run() { label=$1; shift; rc=0; "$@" > "$X/report/$label.log" 2>&1 || rc=$?; printf '\nExit %d\n' "$rc" >> "$X/report/$label.log"; }
B() { blender -b --factory-startup -t 4 --python-exit-code 1 --python "$@"; }
run pins-before sha256sum -c "$D/pins.sha256"
npm install --prefix "$X" --ignore-scripts --no-audit --no-fund gltf-validator@2.0.0-dev.3.10
cp "$D/spec.cjs" "$X/report/"
run spec node "$X/report/spec.cjs" "$X/node_modules/gltf-validator" "$solo" "$eq"
rc=0; python3 "$D/inventory.py" "$solo" "$eq" > "$X/report/inventory.json" || rc=$?; echo "$rc" > "$X/report/inventory.log"
run verify B "$S/verify.py" -- "$solo" "$eq" "$X/report/verify.json"
run trajectory B "$S/trajectory.py" -- "$eq" "$X/report/trajectory.json"
run midgrid B "$D/midgrid.py" -- "$eq" "$X/report/midgrid.json"
run cast_confirm B "$D/cast_confirm.py" -- "$eq" "$X/report/cast_confirm.json"
run pull_confirm B "$D/pull_confirm.py" -- "$solo" "$eq" "$X/report/pull_confirm.json"
run render B "$R/anchor_views.py" -- "$X/ref" --render
cp "$R/anchors.json" "$X/views/anchors.json"
cmp "$X/views/anchors.json" "$X/ref/anchors.json"
run engine node "$R/engine_check.mjs" "$X/views" "$solo" "$eq"
run compare python3 "$R/compare.py" "$X/ref" "$X/views" "$X/report"
run pins-after sha256sum -c "$D/pins.sha256"
printf '%s\n' "$X/report"
