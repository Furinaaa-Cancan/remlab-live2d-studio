#!/usr/bin/env bash
# Run from the repository root. Only check project files tracked by Git.
set -euo pipefail

recordings=$(git ls-files -- '02_Source/tracking_tests/raw*.json' '02_Source/tracking_tests/video/**')
if [[ -n "$recordings" ]]; then
  echo "Remove local tracking recordings from the PR. See 02_Source/tracking_tests/.gitignore." >&2
  exit 1
fi

git ls-files -z -- '02_Source/*.py' | xargs -0 python3 -m py_compile
git ls-files -z -- '02_Source/*.js' '02_Source/*.cjs' '02_Source/*.mjs' '01_Player/player.cjs' |
  xargs -0 -n 1 node --check
# The desktop app's build and release scripts (06_Desktop/tools/).
git ls-files -z -- '06_Desktop/tools/*.sh' | xargs -0 -n 1 bash -n
