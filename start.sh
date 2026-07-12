#!/bin/bash
# 音乐播客生成器 - 启动脚本 v3.0

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "🎙️ 音乐播客生成器"
echo "=================="
echo "📍 启动中..."
echo ""

# 激活可移植环境；旧的 venv/ 仅作本地历史，不应跨设备复用
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

VENV_PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ -x "$VENV_PYTHON" ]; then
    echo "✅ 使用 .venv"
    "$VENV_PYTHON" -m streamlit run src/main.py \
        --server.port 7860 \
        --server.headless false \
        --browser.gatherUsageStats false
else
    echo "⚠️ 未找到 .venv，使用系统 Python"
    python3 -m streamlit run src/main.py \
        --server.port 7860 \
        --server.headless false \
        --browser.gatherUsageStats false
fi
