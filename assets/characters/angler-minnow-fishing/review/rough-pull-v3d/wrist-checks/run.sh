#!/usr/bin/env bash
# Run from the repository root. Only the newly allocated scratch directory is written.
set -euo pipefail
A=assets/characters/angler-minnow-fishing
D=$A/review/rough-pull-v3d/wrist-checks
Q=$A/review/rough-pull-v3c/integrated-checks
C0=$A/source/rough-pull-v3d/wrist-corrected-base.blend
R=$A/source/rough-pull-v3c/rounded-thumb-base.blend
V=$A/source/rough-pull-v3c/angler-minnow-rough-pull-v3c-study.blend
S=$(mktemp -d /tmp/opencode/wrist-audit.XXXXXXXX)
echo "$S"
C=$S/wrist-corrected-base.blend
cp -p "$C0" "$C"
sha256sum "$C0" "$R" "$V" "$C" > "$S/sha-before.txt"
sha256sum -c "$D/inputs.sha256"
cmp "$C0" "$C"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
run() {
  local name=$1 threads=$2 script=$3 ec=0
  shift 3
  blender -b --factory-startup -t "$threads" --python-exit-code 1 --python "$script" -- "$@" \
    > "$S/$name.log" 2>&1 || ec=$?
  printf 'exit=%s\n' "$ec" >> "$S/$name.log"
  printf '%s exit=%s\n' "$name" "$ec"
  return "$ec"
}
rc=0
run audit 4 "$D/audit.py" "$S/audit.json" "$C" "$R" "$V" || rc=1
run fine 2 "$Q/fine.py" "$S/fine.json" "$C" "$R" "$V" || rc=1
run grip 3 "$Q/quick.py" "$S/grip.json" "$C" "$V" "$R" || rc=1
gate=0
python3 "$D/replay_gate.py" "$S/fine.json" "$S/grip.json" "$Q/quick.json" > "$S/replay_gate.log" || { gate=$?; rc=1; }
printf 'replay_gate exit=%s\n' "$gate" | tee -a "$S/replay_gate.log"
sha256sum -c "$S/sha-before.txt" | tee "$S/sha-after.log"
exit "$rc"
