#!/bin/sh
# Build REM Lab Studio.app (Apple silicon) from the Electron runtime in node_modules.
#
#   sh tools/package-mac.sh [目标文件夹]     (default: out/ next to this code)
#
# The app is assembled in the target folder itself, which may be on the exFAT
# external drive: there extended attributes become ._ files, which are
# removed before signing and again after (codesign leaves only
# com.apple.provenance in them). The app keeps its data in a 「REM Lab Studio
# 数据」 folder beside it, if there is one. A zip of the app is written to
# out/ as well.
# Ad-hoc signed, for this Mac; macOS asks for the camera again after every
# rebuild because the signature changes.
set -eu

HERE=$(cd "$(dirname "$0")/.." && pwd)
PLAYER="$HERE/../01_Player"
ELECTRON="$HERE/node_modules/electron/dist/Electron.app"
DEST_DIR=${1:-"$HERE/out"}
NAME="REM Lab Studio"
FILE="REMLab-Studio"   # ASCII, for file names
APP="$DEST_DIR/$NAME.app"
WORK="$DEST_DIR/.$NAME.app.building"
VERSION=$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$HERE/package.json" | head -1)

[ -d "$ELECTRON" ] || { echo "没有 Electron 运行时：先在 06_Desktop 里运行 npm install 和 npx install-electron" >&2; exit 1; }
for page in index.html Live.html; do
  [ -f "$PLAYER/$page" ] || { echo "缺少 01_Player/$page" >&2; exit 1; }
done
if pgrep -f "$APP/Contents/MacOS/" >/dev/null 2>&1; then
  echo "$NAME 正在运行，先从菜单栏图标退出再打包" >&2; exit 1
fi

# 哥伦比娅: the website's build of her page and the files it loads
# (build/site). Built here unless REMLAB_DESKTOP_SITE names an already built
# site to take it from.
if [ -n "${REMLAB_DESKTOP_SITE:-}" ]; then
  python3 "$HERE/tools/prepare-columbina.py" --dist "$REMLAB_DESKTOP_SITE"
else
  python3 "$HERE/tools/prepare-columbina.py"
fi
[ -f "$HERE/build/site/columbina/index.html" ] || { echo "没有生成哥伦比娅的页面" >&2; exit 1; }

mkdir -p "$DEST_DIR"
rm -rf "$WORK"
# --norsrc --noextattr: leave exFAT's ._ files and quarantine flags behind.
ditto --norsrc --noextattr "$ELECTRON" "$WORK"
R="$WORK/Contents/Resources"
rm -f "$R/default_app.asar" "$R/electron.icns"

mkdir -p "$R/app/page" "$R/app/bar" "$R/app/assets" "$R/player"
for f in package.json main.js preload.js self-check.js; do ditto --norsrc --noextattr "$HERE/$f" "$R/app/$f"; done
for f in page/desktop.js page/desktop.css bar/bar.html bar/bar.css bar/bar.js bar/preload.js \
         assets/trayTemplate.png assets/trayTemplate@2x.png assets/avatar-sandrone.png assets/avatar-columbina.png; do
  ditto --norsrc --noextattr "$HERE/$f" "$R/app/$f"
done
ditto --norsrc --noextattr "$HERE/assets/AppIcon.icns" "$R/AppIcon.icns"
ditto --norsrc --noextattr "$PLAYER/index.html" "$R/player/index.html"
ditto --norsrc --noextattr "$PLAYER/Live.html" "$R/player/Live.html"
ditto --norsrc --noextattr "$HERE/build/site" "$R/player/site"

PLIST="$WORK/Contents/Info.plist"
set_key() { /usr/libexec/PlistBuddy -c "Delete :$1" "$PLIST" >/dev/null 2>&1 || true; /usr/libexec/PlistBuddy -c "Add :$1 $2 $3" "$PLIST"; }
set_key CFBundleName string "$NAME"
set_key CFBundleDisplayName string "$NAME"
# The identifier stays what it was when the app was called 桑多涅, so macOS
# keeps its camera permission and login item across the rename.
set_key CFBundleIdentifier string "com.remlab.sandrone-desktop"
set_key CFBundleShortVersionString string "$VERSION"
set_key CFBundleVersion string "$VERSION"
set_key CFBundleIconFile string "AppIcon"
set_key LSUIElement bool true
set_key LSApplicationCategoryType string "public.app-category.entertainment"
set_key NSCameraUsageDescription string "REM Lab Studio 用摄像头识别你的面部、身体和双手，让桌面上的角色跟着你动。画面只在这台 Mac 上处理，不保存、不上传。"
set_key NSMicrophoneUsageDescription string "REM Lab Studio 目前不使用麦克风。"

# exFAT keeps extended attributes in ._ files, which ditto copies as plain
# files; signing refuses them.
find "$WORK" -name '._*' -delete
xattr -cr "$WORK"
codesign --force --deep --sign - "$WORK" >/dev/null
find "$WORK" -name '._*' -delete
codesign --verify --deep --strict "$WORK"

case "$APP" in *.app) rm -rf "$APP" ;; esac
mv "$WORK" "$APP"
touch "$APP"   # let Finder and Launch Services pick up the new icon

mkdir -p "$HERE/out"
ZIP="$HERE/out/$FILE-$VERSION-mac-arm64.zip"
rm -f "$ZIP"
ditto -c -k --norsrc --noextattr --keepParent "$APP" "$ZIP"
find "$HERE/out" -name '._*' -delete 2>/dev/null || true

echo "应用：$APP ($(du -sh "$APP" | cut -f1))"
echo "压缩包：$ZIP ($(du -sh "$ZIP" | cut -f1))"
