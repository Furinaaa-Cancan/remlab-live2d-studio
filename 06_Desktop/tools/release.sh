#!/usr/bin/env bash
# Release the desktop app from a Mac where the gh command is logged in.
#
#   bash tools/release.sh bump 0.2.2
#       After writing 「## 0.2.2」 in CHANGELOG.md: set the version in
#       package.json and package-lock.json. Commit them with the change and
#       merge the PR as usual.
#   bash tools/release.sh tag 0.2.2
#       Once main on GitHub is at 0.2.2: tag it desktop-v0.2.2. GitHub then
#       builds, self-checks and drafts the release (desktop-release.yml).
#   bash tools/release.sh publish 0.2.2 [--latest] [--check-only] [--no-camera]
#       Wait for that build, download the draft and check it here: checksum,
#       signature, version and the full self-check with a camera clip
#       (REMLAB_DESKTOP_FAKE_CAMERA=clip.y4m; GitHub has no clip with a face
#       to use). All passing, publish it. --latest marks it Latest (by default
#       the web player's release keeps that); --check-only stops before
#       publishing; --no-camera skips the camera part of the self-check.
#   bash tools/release.sh install [0.2.2] FOLDER
#       Download a published version (the newest when left out), check it and
#       put its REM Lab Studio.app in FOLDER, replacing the one there. The
#       data folder beside it is left alone (「REM Lab Studio 数据」, or
#       「桑多涅数据」 from before the rename, which the app still uses). A
#       桑多涅.app from 0.2 stays where it is: remove it yourself.
#
# Downloads and self-check results go in build/release/ (git-ignored, next
# to this code) and are removed when all is well.
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
ROOT=$(git -C "$HERE" rev-parse --show-toplevel)
REPO=${REMLAB_DESKTOP_REPO:-Furinaaa-Cancan/remlab-live2d-studio}
NAME="REM Lab Studio"
MOUNT=""

die() { echo "$*" >&2; exit 1; }
detach() { if [[ -n $MOUNT && -d $MOUNT ]]; then hdiutil detach -quiet -force "$MOUNT" || true; fi; MOUNT=""; }
trap detach EXIT
version_ok() { [[ ${1:-} =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "版本号写成 0.2.2 这样"; }
json_version() { node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>console.log(JSON.parse(s).version))'; }

# Download the installer of a release into $2, check its checksum, mount it
# and print the app's path. Runs in $(…), so the caller sets MOUNT from the
# path it prints.
fetch() {
  local tag=$1 dir=$2
  rm -rf "$dir"; mkdir -p "$dir"
  gh release download "$tag" --repo "$REPO" --dir "$dir" --pattern '*.dmg' --pattern SHA256SUMS.txt
  (cd "$dir" && shasum -a 256 -c SHA256SUMS.txt >&2) || die "$tag 的安装包和 SHA256SUMS.txt 对不上"
  local dmg; dmg=$(ls "$dir"/*.dmg)
  local mount; mount=$(hdiutil attach -nobrowse -readonly "$dmg" | awk -F'\t' '/\/Volumes\//{print $NF}' | tail -1)
  [[ -d "$mount/$NAME.app" ]] || { hdiutil detach -quiet -force "$mount" || true; die "安装包里没有 $NAME.app"; }
  echo "$mount/$NAME.app"
}
# The app is signed and is the version expected.
app_ok() {
  local app=$1 version=$2 got
  codesign --verify --deep --strict "$app" || die "$app 的签名不完整"
  got=$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$app/Contents/Info.plist")
  [[ $got == "$version" ]] || die "$app 的版本是 $got，不是 $version"
}

bump() {
  local v=${1:-}; version_ok "$v"
  sh "$HERE/tools/release-notes.sh" "$v" > /dev/null
  (cd "$HERE" && npm version "$v" --no-git-tag-version --allow-same-version > /dev/null)
  echo "package.json、package-lock.json 的版本改成了 $v。和这次的修改一起提交、开 PR；合并后运行 bash tools/release.sh tag $v"
}

tag() {
  local v=${1:-}; version_ok "$v"
  local t="desktop-v$v" main
  git -C "$ROOT" fetch -q origin main
  main=$(git -C "$ROOT" show origin/main:06_Desktop/package.json | json_version)
  [[ $main == "$v" ]] || die "GitHub 上 main 的版本是 $main，不是 $v：先把改版本号的 PR 合并"
  git -C "$ROOT" show origin/main:06_Desktop/CHANGELOG.md | grep -qx "## $v" || die "GitHub 上 main 的 CHANGELOG.md 里没有「## $v」"
  git -C "$ROOT" ls-remote --exit-code --tags origin "refs/tags/$t" > /dev/null && die "GitHub 上已经有 $t 这个标签"
  git -C "$ROOT" rev-parse -q --verify "refs/tags/$t" > /dev/null && die "本地已经有 $t 这个标签（git tag -d $t 后再来）"
  git -C "$ROOT" tag -a "$t" -m "$NAME · Mac 桌面版 $v" origin/main
  git -C "$ROOT" push -q origin "$t"
  echo "打好 $t（$(git -C "$ROOT" rev-parse --short "$t^{commit}")）。GitHub 在打包、自检、出草稿，约 5 分钟；然后运行 bash tools/release.sh publish $v"
}

publish() {
  local v="" latest=false check_only=false camera=true arg
  for arg in "$@"; do
    case $arg in
      --latest) latest=true ;; --check-only) check_only=true ;; --no-camera) camera=false ;;
      -*) die "不认识 $arg" ;; *) v=$arg ;;
    esac
  done
  version_ok "$v"
  local t="desktop-v$v" work="$HERE/build/release/$v" run app passed total
  if $camera; then
    [[ -f ${REMLAB_DESKTOP_FAKE_CAMERA:-} ]] || die "摄像头自检要一段 .y4m 视频：REMLAB_DESKTOP_FAKE_CAMERA=视频路径（或者加 --no-camera 跳过这部分）"
  fi

  for _ in $(seq 1 30); do
    run=$(gh run list --repo "$REPO" --workflow desktop-release.yml --branch "$t" --limit 1 --json databaseId --jq '.[0].databaseId // empty')
    [[ -n $run ]] && break; sleep 10
  done
  [[ -n ${run:-} ]] || die "GitHub 上没有 $t 的打包记录：先运行 bash tools/release.sh tag $v"
  echo "等 GitHub 打包、自检（https://github.com/$REPO/actions/runs/$run）…"
  gh run watch "$run" --repo "$REPO" --exit-status --interval 20 > /dev/null ||
    die "GitHub 打包或自检没通过：gh run view $run --repo $REPO --log-failed"
  [[ $(gh release view "$t" --repo "$REPO" --json isDraft --jq .isDraft) == true ]] || $check_only || die "$t 已经公开发布了"

  echo "下载草稿核对…"
  app=$(fetch "$t" "$work"); MOUNT=$(dirname "$app")
  app_ok "$app" "$v"
  echo "跑自检（几分钟；会弹出她的窗口，但不接收真实鼠标，电脑可以照常用）…"
  if $camera; then
    REMLAB_DESKTOP_CHECK_DIR="$work/check" REMLAB_DESKTOP_FAKE_CAMERA="$REMLAB_DESKTOP_FAKE_CAMERA" "$app/Contents/MacOS/Electron" --self-check > "$work/self-check.log" 2>&1 || true
  else
    REMLAB_DESKTOP_CHECK_DIR="$work/check" "$app/Contents/MacOS/Electron" --self-check > "$work/self-check.log" 2>&1 || true
  fi
  detach
  read -r passed total < <(node -e 'const c=require(process.argv[1]).checks;console.log(c.filter(x=>x.ok).length,c.length)' "$work/check/report.json" 2>/dev/null || echo "0 0")
  if [[ $total == 0 || $passed != "$total" ]]; then
    grep -E '^失败' "$work/self-check.log" >&2 || true
    die "自检 $passed/$total 通过，没有发布。记录在 $work"
  fi
  echo "自检 $total 项全部通过$($camera || echo '（没有检查摄像头）')。"
  if $check_only; then echo "--check-only：没有发布。"; rm -rf "$work"; return; fi

  gh release edit "$t" --repo "$REPO" --draft=false --latest="$latest" > /dev/null
  curl -fsSL "https://github.com/$REPO/releases/download/$t/SHA256SUMS.txt" | cmp -s - "$work/SHA256SUMS.txt" ||
    die "发布了，但不登录下载的 SHA256SUMS.txt 和草稿里的不一样，去 GitHub 上看一下"
  rm -rf "$work"
  echo "已发布：https://github.com/$REPO/releases/tag/$t"
}

install() {
  local v="" dir=""
  if [[ $# -ge 2 ]]; then v=$1; dir=$2; else dir=${1:-}; fi
  [[ -n $dir ]] || die "用法：bash tools/release.sh install [版本] 文件夹"
  [[ -d $dir ]] || die "没有文件夹 $dir"
  dir=$(cd "$dir" && pwd)
  if [[ -z $v ]]; then
    v=$(gh release list --repo "$REPO" --exclude-drafts --limit 50 --json tagName --jq '[.[] | select(.tagName | startswith("desktop-v"))][0].tagName // empty')
    [[ -n $v ]] || die "GitHub 上还没有公开发布的桌面版"
    v=${v#desktop-v}
  fi
  version_ok "$v"
  pgrep -f "$dir/$NAME.app/Contents/MacOS/" > /dev/null 2>&1 && die "$NAME 正在运行，先从菜单栏图标退出"
  local work="$HERE/build/release/install-$v" app new="$dir/.$NAME.app.installing" old="$dir/.$NAME.app.old"
  echo "下载 $v…"
  app=$(fetch "desktop-v$v" "$work"); MOUNT=$(dirname "$app")
  app_ok "$app" "$v"
  rm -rf "$new" "$old"
  # The external drive (exFAT) turns extended attributes into ._ files,
  # which the signature check refuses: copy without them.
  ditto --noextattr --noqtn "$app" "$new"
  find "$new" -name '._*' -delete
  app_ok "$new" "$v"
  detach
  [[ -d "$dir/$NAME.app" ]] && mv "$dir/$NAME.app" "$old"
  mv "$new" "$dir/$NAME.app"
  rm -rf "$old" "$work"
  touch "$dir/$NAME.app"
  echo "已装好 $v：$dir/$NAME.app"
}

cmd=${1:-}; shift || true
case $cmd in
  bump) bump "$@" ;;
  tag) tag "$@" ;;
  publish) publish "$@" ;;
  install) install "$@" ;;
  *) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
