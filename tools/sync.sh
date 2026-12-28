#!/bin/sh
# Copies the standalone mods into plex-layout/, which needs them. The standalone folders are the
# source: edit those, then run this before committing.
set -eu
cd "$(dirname "$0")/.."
for m in agent-board agent-snapshots wrapping-tabs session-names agent-profiles move-tab; do
  rm -rf "plex-layout/mods/$m"
  mkdir -p "plex-layout/mods/$m"
  # Copy the mod's files, leaving out caches and the type files Herdr writes.
  (cd "$m/mods/$m" && find . -type f ! -path '*/__pycache__/*' ! -name '*.d.ts' ! -name 'jsconfig.json' ! -name '.DS_Store' -print) |
    while read -r f; do mkdir -p "plex-layout/mods/$m/$(dirname "$f")"; cp -p "$m/mods/$m/$f" "plex-layout/mods/$m/$f"; done
done
echo "synced into plex-layout/mods"
