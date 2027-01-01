#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/../.."
app="$PWD/JX2 Immortal.app"
test ! -e "$app" || { echo 'An app already exists. Move it first to preserve it.' >&2; exit 1; }
scratch=$(mktemp -d "${TMPDIR:-/tmp}/JX2Mac-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
bundle="$scratch/JX2 Immortal.app"
mkdir -p "$bundle/Contents/MacOS" "$bundle/Contents/Resources"
cat desktop/mac/Info.plist > "$bundle/Contents/Info.plist"
plutil -lint "$bundle/Contents/Info.plist"
xcrun clang -mmacosx-version-min=12.0 -arch x86_64 -fobjc-arc -Wall -Werror -O2 \
  -framework Cocoa desktop/mac/Bridge.m -o "$bundle/Contents/MacOS/JX2Mac"
codesign --sign - --timestamp=none "$bundle"
codesign --verify --strict "$bundle"
mv "$bundle" "$app"
echo "Built $app"
