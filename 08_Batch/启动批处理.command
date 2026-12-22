#!/bin/zsh
# Finder may start with a different PATH than a development shell.
cd -- "${0:A:h}" || exit 1
for py in .venv/bin/python3 ../.venv/bin/python3 "${commands[python3]}" /usr/local/bin/python3 /opt/homebrew/bin/python3; do
    [[ -x "$py" ]] || continue
    if "$py" -c 'import importlib.util as u, sys
modules = "numpy PIL psd_tools cv2 scipy playwright torch transformers".split()
sys.exit(not (sys.version_info >= (3, 11) and all(map(u.find_spec, modules))))'; then
        exec "$py" server.py "$@"
    fi
done
print -u2 "未找到已安装批处理依赖的 Python 3.11+。请先按 08_Batch 的说明安装 requirements.txt 中的依赖和 Chromium。"
exit 1
