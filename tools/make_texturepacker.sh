#!/usr/bin/env bash
# Builds Kodi's TexturePacker (Kodi 21 "Omega" source) into .cache/TexturePacker, for tools/build.sh to pack
# media/ into media/Textures.xbt, as Kodi's own skins ship. Needs Homebrew: cmake pkgconf lzo libpng giflib jpeg-turbo.
# Run once; re-running rebuilds it.
set -euo pipefail
cd "$(dirname "$0")/.."

cache=.cache
src=$cache/kodi-omega
mkdir -p "$cache"
if [ ! -d "$src" ]; then
	git clone -q --depth 1 --branch Omega --filter=blob:none --sparse https://github.com/xbmc/xbmc.git "$src"
	git -C "$src" sparse-checkout set tools/depends/native/TexturePacker xbmc/guilib xbmc/utils xbmc/filesystem cmake
fi

# Omega's GIF decoder checks for giflib 5 exactly; giflib 6 (Homebrew's) has the same API as 5.1.
gif="$src/tools/depends/native/TexturePacker/src/decoder/GifHelper.cpp"
sed -i '' -e 's/#if GIFLIB_MAJOR == 5 \&\& GIFLIB_MINOR >= 1/#if GIFLIB_MAJOR > 5 || (GIFLIB_MAJOR == 5 \&\& GIFLIB_MINOR >= 1)/' \
	-e 's/#if GIFLIB_MAJOR == 5$/#if GIFLIB_MAJOR >= 5/' "$gif"

brew=$(brew --prefix)
rm -rf "$cache/tp-build"
cmake -S "$src/tools/depends/native/TexturePacker/src" -B "$cache/tp-build" -DCMAKE_BUILD_TYPE=Release \
	-DKODI_SOURCE_DIR="$PWD/$src" \
	-DCMAKE_PREFIX_PATH="$brew;$brew/opt/jpeg-turbo;$brew/opt/lzo" \
	-DSYSTEM_DEFINES="-DTARGET_POSIX -DTARGET_DARWIN -DTARGET_DARWIN_OSX" >/dev/null
cmake --build "$cache/tp-build" -j8 >/dev/null
cp "$cache/tp-build/TexturePacker" "$cache/TexturePacker"
echo "$cache/TexturePacker"
