#!/bin/sh
# Build the installer: REMLab-Studio-<version>-mac-arm64.dmg (an ASCII name:
# GitHub drops other characters from release file names) with the app, a link to
# Applications and the install notes (dmg/安装说明.txt).
#
#   sh tools/make-dmg.sh [REM Lab Studio.app] [输出文件夹]
#       (default: out/REM Lab Studio.app, written to out/)
#
# hdiutil's working image and temporary files go in the output folder, not
# the system temporary folder, so nothing is written to the Mac's own disk
# when the output folder is on an external drive.
set -eu

HERE=$(cd "$(dirname "$0")/.." && pwd)
NAME="REM Lab Studio"
APP=${1:-"$HERE/out/$NAME.app"}
OUT=${2:-"$HERE/out"}
VERSION=$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$HERE/package.json" | head -1)
DMG="$OUT/REMLab-Studio-$VERSION-mac-arm64.dmg"

[ -d "$APP" ] || { echo "没有 $APP：先运行 sh tools/package-mac.sh" >&2; exit 1; }
codesign --verify --deep --strict "$APP" || { echo "$APP 的签名不完整" >&2; exit 1; }

mkdir -p "$OUT"
TMP="$OUT/.dmg-tmp"
rm -rf "$TMP"; mkdir -p "$TMP"
VOL=""
# On any exit: detach the working image if it is still mounted, drop the temporaries.
cleanup() { if [ -n "$VOL" ] && [ -d "$VOL" ]; then hdiutil detach -quiet -force "$VOL" || true; fi; rm -rf "$TMP"; }
trap cleanup EXIT

# Lay the volume out in a writable image first, so the app gets normal
# permissions (an exFAT folder has none to copy: everything would be
# owner-only and other accounts on the Mac could not open the app).
RW="$TMP/rw.sparseimage"
TMPDIR="$TMP/" hdiutil create -quiet -size 1g -type SPARSE -fs HFS+ -volname "$NAME $VERSION" "$RW"
VOL=$(hdiutil attach -nobrowse -noautoopen "$RW" | awk -F'\t' '/\/Volumes\// {print $NF}' | tail -1)
[ -n "$VOL" ] || { echo "临时映像挂载失败" >&2; exit 1; }
ditto --norsrc --noextattr "$APP" "$VOL/$NAME.app"
find "$VOL" -name '._*' -delete
chmod -R u+rwX,go+rX,go-w "$VOL/$NAME.app"
ln -s /Applications "$VOL/Applications"
cp "$HERE/dmg/安装说明.txt" "$VOL/安装说明.txt" && chmod 644 "$VOL/安装说明.txt"
codesign --verify --deep --strict "$VOL/$NAME.app"
hdiutil detach -quiet "$VOL" || { sleep 3; hdiutil detach -quiet -force "$VOL"; }
VOL=""

rm -f "$DMG"
TMPDIR="$TMP/" hdiutil convert -quiet "$RW" -format ULMO -o "$DMG"
find "$OUT" -maxdepth 1 -name '._*' -delete 2>/dev/null || true

# Check the image: it mounts, the app in it is complete and signed.
# Mounted where macOS puts disk images (/Volumes); a mount point cannot be
# on an exFAT volume.
MNT=$(hdiutil attach -readonly -nobrowse -noautoopen "$DMG" | awk -F'\t' '/\/Volumes\// {print $NF}' | tail -1)
[ -n "$MNT" ] || { echo "安装包挂载失败" >&2; exit 1; }
ok=0
[ -d "$MNT/$NAME.app" ] && [ -L "$MNT/Applications" ] && [ -f "$MNT/安装说明.txt" ] && \
  codesign --verify --deep --strict "$MNT/$NAME.app" && ok=1
hdiutil detach -quiet "$MNT" || hdiutil detach -quiet -force "$MNT"
[ "$ok" = 1 ] || { echo "安装包内容不完整" >&2; exit 1; }

find "$OUT" -maxdepth 1 -name '._*' -delete 2>/dev/null || true
( cd "$OUT" && shasum -a 256 "$(basename "$DMG")" )
echo "安装包：$DMG ($(du -h "$DMG" | cut -f1))"
