#!/usr/bin/env bash
# Run a historical replay command in an isolated copy, from the repository root.
set -euo pipefail
if (($# == 0)); then
  echo "Usage: bash $0 node <historical replay script> [args...]" >&2
  exit 2
fi

scratch=$(mktemp -d /tmp/opencode/riverside-archive-XXXXXXXX)
echo "Isolated replay and outputs: $scratch"
cp -a package.json vite.config.js index.html demos node_modules "$scratch/"
mkdir -p "$scratch/assets/characters/angler-minnow-fishing/export"
cp -a assets/characters/angler-locomotion "$scratch/assets/characters/"
cp -a assets/characters/angler-minnow-fishing/runtime "$scratch/assets/characters/angler-minnow-fishing/"
cp -a assets/characters/angler-minnow-fishing/export/runtime-v2 "$scratch/assets/characters/angler-minnow-fishing/export/"

cd "$scratch"
movement=demos/angler-locomotion/movement.js
# Restore only the two promotion lines and fail closed if the old file is not exact.
sed -i \
  -e 's|export/boot-flex-02/angler-boot-flex-02\.glb|export/angler-locomotion.glb|' \
  -e 's|Keep the existing Walk support pose instead of switching to authored Idle\.|A separate sampler of the same Walk tracks holds one pose; no authored idle clip.|' \
  "$movement"
printf '%s  %s\n' f13d686592dffd2bfb917115b30c4ff9800916282fd1d8a07f9de0f70f1590a9 "$movement" | sha256sum --check
exec "$@"
