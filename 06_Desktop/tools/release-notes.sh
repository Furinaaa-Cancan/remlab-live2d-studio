#!/bin/sh
# Print the GitHub release notes for one version: dmg/发布说明.md with its
# links pointing at the tag desktop-v<version>, and the version's part of
# CHANGELOG.md under 「这一版改了什么」, just before 「### 安装」. Fails
# when CHANGELOG.md has no part for the version, so no release goes out
# without saying what changed. Used by the release workflow and
# tools/release.sh.
#
#   sh tools/release-notes.sh 0.2.2
set -eu

HERE=$(cd "$(dirname "$0")/.." && pwd)
VERSION=${1:?用法：sh tools/release-notes.sh 版本号}
TAG="desktop-v$VERSION"

# The lines under 「## <version>」 up to the next 「## 」, blank lines
# trimmed at both ends.
CHANGES=$(awk -v v="$VERSION" '
  /^## / { if (on) exit; on = ($2 == v); next }
  on { line[++n] = $0 }
  END {
    s = 1; while (s <= n && line[s] ~ /^[[:space:]]*$/) s++
    e = n; while (e >= s && line[e] ~ /^[[:space:]]*$/) e--
    for (i = s; i <= e; i++) print line[i]
  }' "$HERE/CHANGELOG.md")
[ -n "$CHANGES" ] || { echo "CHANGELOG.md 里没有「## $VERSION」这一段：先写这一版改了什么" >&2; exit 1; }

sed "s|/blob/main/|/blob/$TAG/|g; s|/tree/main/|/tree/$TAG/|g" "$HERE/dmg/发布说明.md" |
  CHANGES="$CHANGES" awk '
    function changes() { print "### 这一版改了什么"; print ""; print ENVIRON["CHANGES"]; print ""; done = 1 }
    /^### 安装/ && !done { changes() }
    { print }
    END { if (!done) { print ""; changes() } }'
