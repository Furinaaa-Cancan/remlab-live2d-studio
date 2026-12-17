# 提交改动 · Contributing

从最新的 `main` 创建分支，外部贡献者先 fork。向本仓库的 `main` 提 PR，说明问题、改法和验证结果。涉及交互时，请注明测试了哪位角色、使用什么输入、如何复现。请阅读[使用许可](LICENSE.md)，个人录像、跟踪原始数据和校准档案留在本地。

Start a branch from the latest `main` in your fork. Open a PR against this repository’s `main` with the problem, change and verification steps. For interaction changes, include the character, input and steps to reproduce. Read the [license](LICENSE.md) and keep recordings, raw tracking data and calibration profiles local.

## 本地验证 · Local checks

在仓库根目录用 Bash、Python 3.13 和 Node.js 22 运行。先用 `git add` 把要提交的新源文件加入 Git，语法检查只扫描 Git 跟踪的文件。

Run from the repository root with Bash, Python 3.13 and Node.js 22. Stage new source files before the syntax check so Git includes them.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements-tools.txt
python3 -m playwright install --only-shell chromium
npm ci --prefix 02_Source/tracking_tests --ignore-scripts --no-audit --no-fund

bash 02_Source/tracking_tests/check_source.sh
python3 02_Source/portal.py --hands
npm test --prefix 02_Source/tracking_tests

out="$(mktemp -d)"
python3 02_Source/site_capture.py --dist "$out/dist"
(
  set -e
  for check in 02_Source/tracking_tests/check_*.cjs; do
    node "$check" "$out/dist"
  done
  python3 02_Source/tracking_tests/check_live_web.py --synthetic "$out/dist"
)
```

`portal.py --hands` 重建本地测试用的 `Handcap.html`。网页使用已提交的 `Live.html` 和 `Columbina.html`。若改动需要更新离线播放器，请参阅[构建与验证](00_Start/Build.md)。CI 使用 Chromium 的合成摄像头测试采集、重试、暂停、恢复与双角色切换。识别真人表情、姿态的检查和依赖 `raw*.json` 的两个测试在本地单独运行。

`portal.py --hands` rebuilds the local test player. Pages uses the committed `Live.html` and `Columbina.html`. See [Build and checks](00_Start/Build.md) if the standalone player needs updating. CI tests capture, retries, pause, resume and character switching with Chromium’s synthetic camera. Face and pose recognition from recordings and the two tests requiring `raw*.json` run separately on local data.

## 审核与合并 · Review and merge

第一次从 fork 提交时，可能需要维护者先允许 Actions 运行。查看 PR 的 **Checks**，先修复失败的步骤，再推送到原分支。**PR checks** 汇总源码、追踪测试和网页测试的结果。准备好后将草稿标为可审核，等待仓库所有者审核。PR 不会发布网站。

The first run from a fork may need maintainer approval. Open **Checks**, fix any failures and push to the same branch. **PR checks** requires the source, tracking and site jobs to pass. Mark your draft ready for review when finished and wait for the repository owner’s review. PRs never deploy the site.
