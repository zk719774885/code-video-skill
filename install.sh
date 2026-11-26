#!/usr/bin/env bash
# code-video 一键安装（macOS / Linux / Git Bash）：bash install.sh [--lemo] [--remotion] [--hyperframes] [--video-home DIR]
set -e
SKILL="$(cd "$(dirname "$0")" && pwd)"; VIDEO_HOME="$HOME/claude-video"; R=0; HF=0; LEMO_FLAG=0
while [ $# -gt 0 ]; do case "$1" in --lemo) LEMO_FLAG=1;; --remotion) R=1;; --hyperframes) HF=1;; --video-home) VIDEO_HOME="$2"; shift;; esac; shift; done
for c in node python3 ffmpeg; do command -v $c >/dev/null || { [ $c = python3 ] && command -v python >/dev/null && continue; echo "缺少 $c，请先安装"; exit 1; }; done
PY=$(command -v python3 || command -v python)
echo "▶ Python 依赖 numpy scipy Pillow"; $PY -m pip install --quiet numpy scipy Pillow
echo "▶ sy-styles-20 依赖与浏览器内核"; (cd "$SKILL/engines/sy-styles-20" && npm install --silent && npx --yes playwright install chromium)
mkdir -p "$VIDEO_HOME"
if [ $R = 1 ]; then echo "▶ Remotion（>3 人营利公司商用需购买 Company License）"; (cd "$VIDEO_HOME" && [ -d remotion-studio ] || npx -y create-video@latest --yes --blank remotion-studio); npx -y skills add remotion-dev/skills -g -y -a claude-code; fi
if [ $HF = 1 ]; then echo "▶ HyperFrames"; (cd "$VIDEO_HOME" && [ -d hyperframes-studio ] || npx -y hyperframes@latest init hyperframes-studio --example blank --non-interactive); npx -y hyperframes@latest skills update; fi
if [ $LEMO_FLAG = 1 ]; then
  echo "▶ lemo-opuscar 2.0 风格库（99 种完整风格 + 98 种提示词，代码 MIT）"
  L="$VIDEO_HOME/lemo-opuscar"
  if [ ! -d "$L" ]; then git clone --depth 1 https://github.com/lemomo-ai/lemo-opuscar "$L"; else git -C "$L" pull --ff-only; fi
  (cd "$L" && npm install --no-audit --no-fund --loglevel=error && node node_modules/playwright-core/cli.js install chromium-headless-shell && ([ -x .venv/bin/python ] || $PY -m venv .venv) && .venv/bin/python -m pip install --quiet -r requirements.txt && sh tools/fetch.sh hdri)
  echo "export LEMO=\"$L\"" >> "$HOME/.bashrc" 2>/dev/null || true
fi
echo "export SY_STYLES=\"$SKILL/engines/sy-styles-20\"" >> "$HOME/.bashrc" 2>/dev/null || true
echo "✔ 完成。引擎：$SKILL/engines/sy-styles-20；视频项目建议放在 $VIDEO_HOME"
