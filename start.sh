#!/bin/bash
# 音乐播客生成器 - 启动脚本 v3.0

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "🎙️ 音乐播客生成器"
echo "=================="
echo "📍 启动中..."
echo ""

# 激活虚拟环境
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
elif [ -f "venv/Scripts/activate.bat" ]; then
    source venv/Scripts/activate
fi

# 使用虚拟环境里的 streamlit
VENV_STREAMLIT="$SCRIPT_DIR/venv/bin/streamlit"
SYSTEM_STREAMLIT="streamlit"

if [ -f "$VENV_STREAMLIT" ]; then
    echo "✅ 使用虚拟环境"
    "$VENV_STREAMLIT" run src/main.py \
        --server.port 7860 \
        --server.headless false \
        --browser.gatherUsageStats false
else
    echo "⚠️ 使用系统 Python"
    $SYSTEM_STREAMLIT run src/main.py \
        --server.port 7860 \
        --server.headless false \
        --browser.gatherUsageStats false
fi

