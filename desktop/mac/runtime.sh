#!/bin/sh
# Fetch the upstream Wine runtime only. No vendor game files or assets.
set -eu
umask 077
cd "$(dirname "$0")/../.."
mkdir -p JX2-Desktop/Mac
cd JX2-Desktop/Mac
test ! -e Runtime || { echo 'Runtime already installed.' >&2; exit 1; }
work=$(mktemp -d "$PWD/wine-XXXXXX")
trap 'rm -rf "$work"' EXIT
archive="$work/wine.tar.xz"
if [ "$#" -gt 0 ]; then
  cp "$1" "$archive"
else
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --retry 2 \
    https://github.com/Gcenx/macOS_Wine_builds/releases/download/11.23/wine-devel-11.23-macos-x64.tar.xz \
    -o "$archive"
fi
printf '%s  %s\n' 65b8b5c9a3efce2c9048e3f1210d2e16800266fd641b4ed608a74332fad23a40 "$archive" | shasum -a 256 -c -
mkdir "$work/runtime"
tar -xf "$archive" -C "$work/runtime"
"$work/runtime/Wine Devel.app/Contents/Resources/wine/bin/wine" --version
mv "$work/runtime" Runtime
