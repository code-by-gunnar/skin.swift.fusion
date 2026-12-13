#!/usr/bin/env bash
# The installable skin zip: dist/skin.swift.fusion-<version>.zip, one skin.swift.fusion/ folder inside, for
# Kodi > Add-ons > Install from zip file. Built from the last commit (git archive), so tests, tools, docs,
# screenshots and local-only files never get in; uncommitted changes are left out (a note says so).
#
# media/ ships packed into media/Textures.xbt (Kodi's TexturePacker, built by tools/make_texturepacker.sh),
# as Kodi's own skins do: Kodi reads skin images from it before the folder. Updating the skin in use, Kodi
# unloads it until every file is written, and on the Shield ~800 loose images kept the screen grey for
# half a minute or more; packed, the zip holds a few hundred files.
set -euo pipefail
cd "$(dirname "$0")/.."

packer=.cache/TexturePacker
if [ ! -x "$packer" ]; then
	echo "error: $packer missing: run tools/make_texturepacker.sh first" >&2
	exit 1
fi

version=$(sed -n 's/.*<addon id="skin.swift.fusion" version="\([^"]*\)".*/\1/p' addon.xml)
out="$PWD/dist/skin.swift.fusion-$version.zip"
mkdir -p dist
rm -f "$out"

if ! git diff --quiet HEAD -- . || [ -n "$(git ls-files --others --exclude-standard -- addon.xml colors extras fonts language media playlists resources scripts xml)" ]; then
	echo "note: uncommitted changes are not in the zip (it is built from the last commit)" >&2
fi

staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT
git archive --format=tar --prefix=skin.swift.fusion/ HEAD \
	addon.xml LICENSE.txt changelog.txt colors extras fonts language media playlists resources scripts xml |
	tar -x -C "$staging"
# the licence of the Lucide icons the skin's textures are drawn from (tools/ is not shipped)
cp tools/lucide/LICENSE "$staging/skin.swift.fusion/LICENSE-lucide.txt"

media="$staging/skin.swift.fusion/media"
"$packer" -dupecheck -input "$media" -output "$staging/Textures.xbt" >/dev/null
rm -rf "$media"
mkdir "$media"
mv "$staging/Textures.xbt" "$media/Textures.xbt"

(cd "$staging" && zip -q -r -X "$out" skin.swift.fusion)
echo "dist/skin.swift.fusion-$version.zip"
