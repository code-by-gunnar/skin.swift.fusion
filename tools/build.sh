#!/usr/bin/env bash
# The installable skin zip: dist/skin.swift.fusion-<version>.zip, one skin.swift.fusion/ folder inside, for
# Kodi > Add-ons > Install from zip file. Built from the last commit (git archive), so tests, tools, docs,
# screenshots and local-only files never get in; uncommitted changes are left out (a note says so).
set -euo pipefail
cd "$(dirname "$0")/.."

version=$(sed -n 's/.*<addon id="skin.swift.fusion" version="\([^"]*\)".*/\1/p' addon.xml)
out="dist/skin.swift.fusion-$version.zip"
mkdir -p dist
rm -f "$out"

if ! git diff --quiet HEAD -- . || [ -n "$(git ls-files --others --exclude-standard -- addon.xml colors extras fonts language media playlists resources scripts xml)" ]; then
	echo "note: uncommitted changes are not in the zip (it is built from the last commit)" >&2
fi

git archive --format=zip --prefix=skin.swift.fusion/ -o "$out" HEAD \
	addon.xml LICENSE.txt changelog.txt colors extras fonts language media playlists resources scripts xml

# the licence of the Lucide icons the skin's textures are drawn from (tools/ is not shipped)
staging=$(mktemp -d)
mkdir -p "$staging/skin.swift.fusion"
cp tools/lucide/LICENSE "$staging/skin.swift.fusion/LICENSE-lucide.txt"
(cd "$staging" && zip -q "$OLDPWD/$out" skin.swift.fusion/LICENSE-lucide.txt)
rm -rf "$staging"

echo "$out"
