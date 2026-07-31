"""
明日方舟风格主题 v7.0 - PRTS战术终端
增强版 - 基于完整UI指南重构

核心原则：
1. CSS变量 - PRTS色彩系统
2. clip-path - 斜切模板
3. 伪元素 - 边框+装饰
4. cubic-bezier - 机械动效
5. Glitch + 悬停突变
6. 数据可视化 - 进度条/图表风格
7. 状态指示器 - 扫描线/脉冲
"""
from typing import Union, List, Optional
from html import escape
import streamlit as st

from src.utils.score_format import (
    discogs_score_is_release_bound,
    platform_score_text,
    score_number,
    score_payload_is_usable,
)


THEME_CSS = """
<style>
/* ============================================================
   PRTS 战术终端前端开发约束体系 v8.0
   ============================================================ */

/* 1. 全局CSS变量基座 */
:root {
    /* 基础环境层 - 模拟物理终端硬件面板 */
    --prts-surface-0: #08090B;
    --prts-surface-1: #121419;
    --prts-surface-2: #1D222A;
    --prts-surface-3: #2A3038;
    --prts-surface-glass: rgba(18, 20, 25, 0.88);

    /* 战术指令色 - 发光二极管与全息投影 */
    --prts-brand-rhodes: #016D8D;
    --prts-accent-warning: #FFC53D;
    --prts-accent-danger: #E53935;
    --prts-accent-success: #8FC342;
    --prts-accent-info: #00C3FF;

    /* 全息排版系统 */
    --prts-text-primary: #F4F5F8;
    --prts-text-secondary: #9E9E9E;
    --prts-text-disabled: #555555;
    --prts-line-subtle: rgba(244, 245, 248, 0.08);
    --prts-line-strong: rgba(244, 245, 248, 0.18);
    --prts-focus-ring: 0 0 0 2px rgba(255, 197, 61, 0.3), 0 0 18px rgba(255, 197, 61, 0.18);
    --prts-shadow-hard: 5px 5px 0 0 rgba(0, 0, 0, 0.72);
    --prts-shadow-blue: 0 0 0 1px rgba(0, 195, 255, 0.18), 8px 8px 0 rgba(0, 0, 0, 0.45);
    --prts-motion-snap: cubic-bezier(0.19, 1, 0.22, 1);

    /* 字体 */
    --prts-font-hud: 'IBM Plex Mono', 'JetBrains Mono', 'SFMono-Regular', monospace;
    --prts-font-display: 'Barlow', 'Inter', 'Noto Sans SC', sans-serif;
    --prts-font-body: 'Inter', 'Noto Sans SC', 'Microsoft YaHei', sans-serif;

    /* 切角参数 */
    --prts-corner-sm: 8px;
    --prts-corner-md: 16px;
    --prts-corner-lg: 32px;

    /* 别名 */
    --bg-base: var(--prts-surface-1);
    --bg-secondary: var(--prts-surface-0);
    --accent-warn: var(--prts-accent-warning);
    --accent-med: var(--prts-accent-info);
    --accent-success: var(--prts-accent-success);
    --accent-danger: var(--prts-accent-danger);
    --text-main: var(--prts-text-primary);
    --text-muted: var(--prts-text-secondary);
    --border: #343A45;
}

/* 基础重置 */
.stApp {
    background: var(--prts-surface-0) !important;
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-body) !important;
}

.stApp::before {
    content: '';
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    background-image:
        linear-gradient(rgba(255,255,255,0.032) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,0.032) 1px, transparent 1px),
        linear-gradient(118deg, transparent 0%, transparent 62%, rgba(255, 197, 61, 0.045) 62.2%, transparent 63%),
        repeating-linear-gradient(135deg, transparent 0, transparent 26px, rgba(0, 195, 255, 0.035) 26px, rgba(0, 195, 255, 0.035) 27px);
    background-size: 34px 34px, 34px 34px, 100% 100%, 220px 220px;
}

.stApp::after {
    content: '';
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    background: repeating-linear-gradient(
        0deg,
        rgba(255,255,255,0.025) 0,
        rgba(255,255,255,0.025) 1px,
        transparent 1px,
        transparent 5px
    );
    mix-blend-mode: screen;
    opacity: 0.45;
}

.main .block-container,
[data-testid="stSidebar"] > div {
    position: relative;
    z-index: 1;
}

/* 隐藏原生元素 */
[data-testid="stToolbar"],
.stDeployButton,
footer {
    display: none !important;
}

[data-testid="stHeader"],
[data-testid="stDecoration"] {
    background: transparent !important;
    display: none !important;
}

.main .block-container {
    max-width: 1480px !important;
    padding: 1.6rem 2rem 4rem !important;
}

/* ============================================================
   2. 几何切角 - clip-path模板
   ============================================================ */

/* 模板A: 左上/右下斜切 */
.ak-card {
    background: var(--prts-surface-1) !important;
    border: none !important;
    margin: 12px 0 !important;
    padding: 20px !important;
    position: relative;
    /* 切角: 左上8px, 右下8px */
    clip-path: polygon(
        var(--prts-corner-sm) 0,
        100% 0,
        100% calc(100% - var(--prts-corner-sm)),
        calc(100% - var(--prts-corner-sm)) 100%,
        0 100%,
        0 var(--prts-corner-sm)
    );
    box-shadow: 6px 6px 0 0 rgba(0,0,0,0.6) !important;
    transition: transform 200ms cubic-bezier(0.19, 1, 0.22, 1),
                box-shadow 200ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

.ak-card > * {
    position: relative;
    z-index: 1;
}

.ak-card:empty,
.mount-scan:empty {
    display: none !important;
    margin: 0 !important;
    padding: 0 !important;
    border: 0 !important;
    box-shadow: none !important;
}

/* 伪元素边框 */
.ak-card::before {
    content: '';
    position: absolute;
    inset: 0;
    clip-path: polygon(
        var(--prts-corner-sm) 0,
        100% 0,
        100% calc(100% - var(--prts-corner-sm)),
        calc(100% - var(--prts-corner-sm)) 100%,
        0 100%,
        0 var(--prts-corner-sm)
    );
    background-image: linear-gradient(var(--prts-surface-1), var(--prts-surface-1)),
                      linear-gradient(135deg, var(--prts-accent-warning) 0%, transparent 100%);
    background-origin: border-box;
    background-clip: content-box, border-box;
    border: none;
    pointer-events: none;
}

.ak-card:hover {
    transform: translateX(8px) !important;
    box-shadow: 10px 6px 0 0 rgba(0,0,0,0.6) !important;
}

/* ============================================================
   3. 主标题 - 大型斜切面板
   ============================================================ */

.ak-title {
    font-family: var(--prts-font-display);
    font-size: 1.8rem;
    font-weight: 700;
    color: var(--prts-text-primary);
    text-align: center;
    letter-spacing: 0.25em;
    text-transform: uppercase;
    padding: 16px 48px;
    margin: 12px auto;
    background: var(--prts-surface-1);
    position: relative;
    /* 大切角 */
    clip-path: polygon(
        var(--prts-corner-md) 0,
        100% 0,
        100% calc(100% - var(--prts-corner-md)),
        calc(100% - var(--prts-corner-md)) 100%,
        0 100%,
        0 var(--prts-corner-md)
    );
}

/* 顶部警示线 */
.ak-title::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 3px;
    background: repeating-linear-gradient(
        -45deg,
        var(--prts-accent-warning),
        var(--prts-accent-warning) 8px,
        var(--prts-surface-0) 8px,
        var(--prts-surface-0) 16px
    );
    background-size: 22.6px 100%;
    animation: stripe-flow 1s linear infinite;
}

@keyframes stripe-flow {
    0% { background-position: 0 0; }
    100% { background-position: 22.6px 0; }
}

/* 角落装饰符 */
.ak-title::after {
    content: '◆';
    position: absolute;
    right: 20px;
    top: 50%;
    transform: translateY(-50%);
    color: var(--prts-accent-warning);
    font-size: 0.8rem;
    text-shadow: 0 0 10px var(--prts-accent-warning);
}

/* ============================================================
   4. 按钮 - 平行四边形 + 悬停突变
   ============================================================ */

.stButton > button,
.stDownloadButton > button {
    background: var(--prts-surface-1) !important;
    border: 2px solid var(--border) !important;
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-display) !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
    font-size: 0.78rem !important;
    line-height: 1.25 !important;
    min-height: 44px !important;
    padding: 10px 18px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 8px !important;
    text-align: center !important;
    white-space: normal !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    touch-action: manipulation !important;
    /* 斜切 */
    clip-path: polygon(
        12px 0,
        100% 0,
        calc(100% - 12px) 100%,
        0 100%
    ) !important;
    box-shadow: 4px 4px 0 0 var(--border) !important;
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

/* 悬停 - 颜色突变 + 位移 */
.stButton > button:hover,
.stDownloadButton > button:hover {
    background: var(--prts-surface-2) !important;
    border-color: var(--prts-accent-warning) !important;
    color: var(--prts-accent-warning) !important;
    transform: translateX(4px) !important;
    box-shadow: 6px 4px 0 0 var(--prts-accent-warning) !important;
    letter-spacing: 0.1em !important;
}

/* 主按钮 */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #2a2520, #1a1815) !important;
    border-color: var(--prts-accent-warning) !important;
    color: var(--prts-accent-warning) !important;
}

.stButton > button[kind="primary"]:hover {
    background: var(--prts-accent-warning) !important;
    color: var(--prts-surface-0) !important;
}

/* 点击 - Glitch效果 */
.stButton > button:active,
.stDownloadButton > button:active {
    animation: glitch 80ms steps(2) !important;
}

@keyframes glitch {
    0%   { transform: translateX(4px); text-shadow: -3px 0 var(--prts-accent-info), 3px 0 var(--prts-accent-danger); }
    25%  { transform: translateX(6px); text-shadow: 3px 0 var(--prts-accent-warning), -3px 0 var(--prts-accent-info); }
    50%  { transform: translateX(4px); text-shadow: -2px 0 var(--prts-accent-danger); }
    75%  { transform: translateX(2px); }
    100% { transform: translateX(4px); text-shadow: none; }
}

/* ============================================================
   5. 输入框 - 聚焦展开发光下划线
   ============================================================ */

.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    background: var(--prts-surface-glass) !important;
    border: none !important;
    border-bottom: 2px solid var(--border) !important;
    color: var(--prts-text-primary) !important;
    padding: 12px 16px !important;
    font-size: 0.95rem !important;
    clip-path: polygon(0 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%) !important;
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-bottom-color: var(--prts-accent-warning) !important;
    box-shadow: 0 4px 12px rgba(255, 197, 61, 0.2) !important;
    outline: none !important;
}

.stTextInput > div > div > input:focus::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 50%;
    width: 0;
    height: 2px;
    background: var(--prts-accent-warning);
    animation: underline-expand 300ms ease-out forwards;
}

@keyframes underline-expand {
    from { width: 0; left: 50%; }
    to { width: 100%; left: 0; }
}

.stTextInput > div > div > input::placeholder,
.stTextArea > div > div > textarea::placeholder {
    color: var(--prts-text-secondary) !important;
    font-style: italic;
}

/* ============================================================
   6. 选择框
   ============================================================ */

.stSelectbox > div > div {
    background: var(--prts-surface-glass) !important;
    border: 2px solid var(--border) !important;
    clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 10px 100%, 0 calc(100% - 10px)) !important;
}

.stSelectbox [data-baseweb="select"] li {
    background: var(--prts-surface-1) !important;
    color: var(--prts-text-primary) !important;
}

.stSelectbox [data-baseweb="select"] li:hover {
    background: var(--prts-surface-2) !important;
    color: var(--prts-accent-warning) !important;
}

/* 多数据源选择 - 避免 Streamlit 默认白底破坏暗色信息面板 */
.stMultiSelect [data-baseweb="select"] {
    background: var(--prts-surface-glass) !important;
    border: 2px solid var(--border) !important;
    color: var(--prts-text-primary) !important;
    min-height: 44px !important;
    clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 10px 100%, 0 calc(100% - 10px)) !important;
    box-shadow: inset 0 0 0 1px rgba(0, 195, 255, 0.04) !important;
}

.stMultiSelect [data-baseweb="select"] > div {
    color: var(--prts-text-primary) !important;
    background: transparent !important;
}

.stMultiSelect [data-baseweb="tag"] {
    background: rgba(0, 195, 255, 0.13) !important;
    border: 1px solid rgba(0, 195, 255, 0.38) !important;
    border-radius: 0 !important;
    color: var(--prts-accent-info) !important;
    margin: 3px !important;
    max-width: calc(100% - 8px) !important;
    clip-path: polygon(6px 0, 100% 0, calc(100% - 6px) 100%, 0 100%) !important;
}

.stMultiSelect [data-baseweb="tag"] span {
    color: var(--prts-accent-info) !important;
    font-family: var(--prts-font-hud) !important;
    font-size: 0.62rem !important;
    line-height: 1.25 !important;
    white-space: normal !important;
    overflow-wrap: anywhere !important;
}

.stMultiSelect input,
.stMultiSelect svg {
    color: var(--prts-text-primary) !important;
    fill: var(--prts-text-secondary) !important;
}

/* 滑块 - 采集数量/详情深度 */
.stSlider [data-baseweb="slider"] > div {
    color: var(--prts-accent-warning) !important;
}

.stSlider [data-baseweb="slider"] [role="slider"],
[data-testid="stSlider"]
[role="group"] > [data-rac][data-orientation="horizontal"] > [data-rac] {
    background: var(--prts-accent-warning) !important;
    border: 2px solid var(--prts-surface-0) !important;
    box-shadow: 0 0 10px rgba(255, 197, 61, 0.45) !important;
}

/*
 * Streamlit 1.59+ uses a React Aria slider whose whole track captures touch
 * gestures. On coarse pointers the page must keep vertical scrolling, while
 * the thumb remains the only place that can start a value change.
 */
@media (hover: none) and (pointer: coarse) {
    [data-testid="stSlider"]
    [role="group"][data-rac][data-orientation="horizontal"] {
        pointer-events: none !important;
        touch-action: pan-y !important;
    }

    [data-testid="stSlider"]
    [role="group"] > [data-rac][data-orientation="horizontal"] {
        pointer-events: none !important;
        touch-action: pan-y !important;
    }

    [data-testid="stSlider"]
    [role="group"] > [data-rac][data-orientation="horizontal"] > [data-rac] {
        pointer-events: auto !important;
        touch-action: pan-y !important;
        position: relative;
        z-index: 2;
    }

    /* React Aria keeps a visually hidden range input inside the thumb. Its
       default layout box can extend far beyond the visible circle; pin a
       44px accessible hit target to the thumb so dragging still works without
       turning the rest of the track into an accidental control. */
    [data-testid="stSlider"]
    [role="group"] > [data-rac][data-orientation="horizontal"] > [data-rac]
    input[type="range"] {
        pointer-events: auto !important;
        touch-action: pan-y !important;
        position: absolute !important;
        left: 50% !important;
        top: 50% !important;
        width: 44px !important;
        height: 44px !important;
        margin: 0 !important;
        transform: translate(-50%, -50%) !important;
        opacity: 0 !important;
        clip: auto !important;
        clip-path: none !important;
    }

    [data-testid="stSlider"]
    [role="group"] > [data-rac][data-orientation="horizontal"] > [data-rac]::before {
        content: "";
        position: absolute;
        inset: -16px;
        border-radius: 50%;
        background: transparent;
    }

    /* Compatibility with older BaseWeb-backed Streamlit sliders. */
    [data-testid="stSlider"] [data-baseweb="slider"] {
        pointer-events: none !important;
        touch-action: pan-y !important;
    }

    [data-testid="stSlider"] [data-baseweb="slider"] [role="slider"] {
        pointer-events: auto !important;
        touch-action: pan-y !important;
    }
}

[data-testid="stSlider"]
[role="group"] > [data-rac][data-orientation="horizontal"] > [data-rac]:focus-within,
[data-testid="stSlider"] [data-baseweb="slider"] [role="slider"]:focus-visible {
    outline: 3px solid var(--prts-accent-info) !important;
    outline-offset: 4px !important;
}

/* 上传器 - 本地数据导入 */
[data-testid="stFileUploader"] section {
    background: rgba(30, 30, 30, 0.78) !important;
    border: 2px dashed var(--border) !important;
    clip-path: polygon(
        0 var(--prts-corner-sm), var(--prts-corner-sm) 0,
        100% 0, 100% calc(100% - var(--prts-corner-sm)),
        calc(100% - var(--prts-corner-sm)) 100%, 0 100%
    ) !important;
    transition: border-color 180ms cubic-bezier(0.19, 1, 0.22, 1),
                background 180ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

[data-testid="stFileUploader"] section:hover {
    border-color: var(--prts-accent-warning) !important;
    background: rgba(255, 197, 61, 0.08) !important;
}

/* ============================================================
   7. 选项卡
   ============================================================ */

.stTabs [data-baseweb="tab-list"] {
    background: transparent !important;
    border: none !important;
    gap: 0 !important;
}

.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    border: none !important;
    color: var(--prts-text-secondary) !important;
    padding: 12px 28px !important;
    font-family: var(--prts-font-display) !important;
    text-transform: uppercase !important;
    letter-spacing: 0.15em !important;
    font-size: 0.75rem !important;
    clip-path: polygon(
        0 0, calc(100% - 10px) 0, 100% 10px,
        100% 100%, 10px 100%, 0 calc(100% - 10px)
    ) !important;
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

.stTabs [data-baseweb="tab"]:hover {
    color: var(--prts-text-primary) !important;
    background: var(--prts-surface-1) !important;
}

.stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: var(--prts-surface-1) !important;
    color: var(--prts-accent-warning) !important;
    border-bottom: 3px solid var(--prts-accent-warning) !important;
}

.stTabs [data-baseweb="tab-panel"] {
    background: var(--prts-surface-1) !important;
    border: none !important;
    padding: 24px !important;
}

/* ============================================================
   8. 侧边栏 - 战术终端
   ============================================================ */

[data-testid="stSidebar"] {
    background: var(--prts-surface-0) !important;
    border-right: 3px solid var(--prts-surface-2) !important;
}

/* ============================================================
   9. 指标卡片 - HUD风格
   ============================================================ */

.ak-metric {
    background: var(--prts-surface-1);
    padding: 16px;
    position: relative;
    clip-path: polygon(
        0 0, calc(100% - 12px) 0, 100% 12px,
        100% 100%, 12px 100%, 0 calc(100% - 12px)
    );
    box-shadow: 4px 4px 0 0 rgba(0,0,0,0.5);
}

/* 序列号 */
.ak-metric::before {
    content: attr(data-serial);
    position: absolute;
    top: 4px;
    right: 12px;
    font-family: var(--prts-font-hud);
    font-size: 0.55rem;
    color: var(--prts-text-secondary);
    letter-spacing: 0.15em;
}

/* 顶部装饰线 */
.ak-metric::after {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    width: 40%;
    height: 3px;
    background: var(--prts-accent-warning);
}

/* ============================================================
   10. 分隔线 - 扫描式
   ============================================================ */

.ak-divider {
    height: 2px;
    background: linear-gradient(90deg,
        transparent 0%, var(--border) 20%,
        var(--prts-accent-warning) 50%,
        var(--border) 80%, transparent 100%
    );
    margin: 24px 0;
    position: relative;
    overflow: hidden;
}

.ak-divider::before {
    content: '';
    position: absolute;
    top: 0;
    left: -30%;
    width: 30%;
    height: 100%;
    background: linear-gradient(90deg, transparent, var(--prts-accent-warning), transparent);
    animation: scan 2s ease-in-out infinite;
}

@keyframes scan {
    0%   { left: -30%; }
    100% { left: 130%; }
}

/* ============================================================
   11. 数据表格 - 战术面板
   ============================================================ */

.stDataFrame {
    background: var(--prts-surface-0) !important;
    border: 2px solid var(--border) !important;
    clip-path: polygon(
        0 var(--prts-corner-sm), var(--prts-corner-sm) 0,
        100% 0, 100% calc(100% - var(--prts-corner-sm)),
        calc(100% - var(--prts-corner-sm)) 100%, 0 100%
    ) !important;
}

.stDataFrame thead {
    background: var(--prts-surface-2) !important;
}

.stDataFrame th {
    color: var(--prts-accent-warning) !important;
    font-family: var(--prts-font-hud) !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.15em !important;
    font-size: 0.7rem !important;
    border-bottom: 2px solid var(--prts-accent-warning) !important;
    padding: 12px !important;
}

.stDataFrame td {
    border-color: var(--border) !important;
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-hud) !important;
    font-size: 0.8rem !important;
}

.stDataFrame tbody tr:hover {
    background: rgba(255, 197, 61, 0.1) !important;
}

/* ============================================================
   12. 提示框
   ============================================================ */

.stAlert {
    clip-path: polygon(
        0 0, calc(100% - 8px) 0, 100% 8px,
        100% 100%, 8px 100%, 0 calc(100% - 8px)
    ) !important;
}

.stAlert.info    { background: rgba(0, 195, 255, 0.1) !important; border-left: 4px solid var(--prts-accent-info) !important; }
.stAlert.success { background: rgba(143, 195, 66, 0.1) !important; border-left: 4px solid var(--prts-accent-success) !important; }
.stAlert.warning { background: rgba(255, 197, 61, 0.1) !important; border-left: 4px solid var(--prts-accent-warning) !important; }

/* ============================================================
   13. 折叠面板
   ============================================================ */

.streamlit-expanderHeader {
    background: var(--prts-surface-1) !important;
    border: 2px solid var(--border) !important;
    color: var(--prts-text-primary) !important;
    clip-path: polygon(
        0 0, calc(100% - 10px) 0, 100% 10px,
        100% 100%, 10px 100%, 0 calc(100% - 10px)
    ) !important;
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1) !important;
}

.streamlit-expanderHeader:hover {
    border-color: var(--prts-accent-warning) !important;
    color: var(--prts-accent-warning) !important;
}

.streamlit-expanderContent {
    background: var(--prts-surface-0) !important;
    border: 2px solid var(--border) !important;
    border-top: none !important;
}

[data-testid="stExpander"] details summary {
    background: var(--prts-surface-1) !important;
    border: 2px solid var(--border) !important;
    color: var(--prts-text-primary) !important;
    min-height: 42px !important;
    font-family: var(--prts-font-display) !important;
    font-weight: 600 !important;
    clip-path: polygon(
        0 0, calc(100% - 10px) 0, 100% 10px,
        100% 100%, 10px 100%, 0 calc(100% - 10px)
    ) !important;
}

[data-testid="stExpander"] details summary:hover {
    border-color: var(--prts-accent-warning) !important;
    color: var(--prts-accent-warning) !important;
}

[data-testid="stExpanderDetails"] {
    background: transparent !important;
    border: 0 !important;
}

[data-baseweb="popover"],
[data-baseweb="menu"] {
    background: var(--prts-surface-1) !important;
    color: var(--prts-text-primary) !important;
    border: 1px solid var(--border) !important;
}

[data-baseweb="popover"] li,
[data-baseweb="menu"] li {
    background: var(--prts-surface-1) !important;
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-body) !important;
}

[data-baseweb="popover"] li:hover,
[data-baseweb="menu"] li:hover {
    background: var(--prts-surface-2) !important;
    color: var(--prts-accent-warning) !important;
}

/* ============================================================
   14. Radio按钮组
   ============================================================ */

.stRadio [data-testid="stRadio"] > label {
    background: var(--prts-surface-glass);
    border: 2px solid var(--border);
    padding: 10px 16px;
    margin: 6px 0;
    color: var(--prts-text-secondary);
    clip-path: polygon(
        0 0, calc(100% - 8px) 0, 100% 8px,
        100% 100%, 8px 100%, 0 calc(100% - 8px)
    );
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1);
    font-size: 0.85rem;
}

.stRadio [data-testid="stRadio"] > label:hover {
    border-color: var(--prts-accent-warning);
    color: var(--prts-accent-warning);
}

/* ============================================================
   15. 下载按钮
   ============================================================ */

.stDownloadButton > button {
    background: var(--prts-surface-1) !important;
    border: 2px solid var(--prts-accent-success) !important;
    color: var(--prts-accent-success) !important;
    clip-path: polygon(
        0 0, calc(100% - 8px) 0, 100% 8px,
        100% 100%, 8px 100%, 0 calc(100% - 8px)
    ) !important;
}

/* ============================================================
   16. 滚动条
   ============================================================ */

::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: var(--prts-surface-0); }
::-webkit-scrollbar-thumb { background: var(--prts-surface-2); }
::-webkit-scrollbar-thumb:hover { background: var(--prts-accent-warning); }

/* ============================================================
   17. Markdown
   ============================================================ */

[data-testid="stMarkdownContainer"] h2 {
    font-family: var(--prts-font-display);
    color: var(--prts-text-primary) !important;
    font-size: 1rem;
    text-transform: uppercase;
    letter-spacing: 0.2em;
}

[data-testid="stMarkdownContainer"] p {
    color: var(--prts-text-secondary) !important;
}

/* ============================================================
   18. 序列号文字
   ============================================================ */

.serial-text {
    font-family: var(--prts-font-hud);
    font-size: 0.6rem;
    color: var(--prts-text-secondary);
    letter-spacing: 0.2em;
    text-transform: uppercase;
}

/* ============================================================
   19. 状态标签
   ============================================================ */

.status-badge {
    display: inline-block;
    padding: 4px 12px;
    font-family: var(--prts-font-hud);
    font-size: 0.65rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.15em;
    clip-path: polygon(8px 0, 100% 0, calc(100% - 8px) 100%, 0 100%);
}

.status-badge.success { background: rgba(143, 195, 66, 0.2); color: var(--prts-accent-success); }
.status-badge.warning { background: rgba(255, 197, 61, 0.2); color: var(--prts-accent-warning); }
.status-badge.info { background: rgba(0, 195, 255, 0.2); color: var(--prts-accent-info); }
.status-badge.danger { background: rgba(229, 57, 53, 0.2); color: var(--prts-accent-danger); }

/* ============================================================
   20. 挂载动画
   ============================================================ */

@keyframes mount-in {
    0%   { opacity: 0; transform: translateX(-20px); }
    50%  { opacity: 1; transform: translateX(4px); }
    100% { opacity: 1; transform: translateX(0); }
}

.mount-scan {
    animation: mount-in 300ms cubic-bezier(0.19, 1, 0.22, 1) forwards;
}

/* ============================================================
   21. 进度条 - HUD风格 (新增)
   ============================================================ */

.ak-progress {
    background: var(--prts-surface-2);
    height: 8px;
    position: relative;
    overflow: hidden;
    clip-path: polygon(
        0 0, calc(100% - 4px) 0, 100% 4px,
        100% 100%, 4px 100%, 0 calc(100% - 4px)
    );
}

.ak-progress-bar {
    height: 100%;
    background: linear-gradient(90deg, var(--prts-accent-warning), var(--prts-accent-info));
    transition: width 500ms cubic-bezier(0.19, 1, 0.22, 1);
    position: relative;
}

.ak-progress-bar::after {
    content: '';
    position: absolute;
    right: 0;
    top: 0;
    width: 4px;
    height: 100%;
    background: var(--prts-text-primary);
    animation: pulse-glow 1s ease-in-out infinite;
}

@keyframes pulse-glow {
    0%, 100% { opacity: 1; box-shadow: 0 0 4px var(--prts-text-primary); }
    50% { opacity: 0.5; box-shadow: 0 0 8px var(--prts-text-primary); }
}

/* ============================================================
   22. 专辑卡片 - 媒体展示 (新增)
   ============================================================ */

.ak-album-card {
    background: var(--prts-surface-1);
    border: 1px solid var(--border);
    padding: 16px;
    position: relative;
    clip-path: polygon(
        0 0, calc(100% - 16px) 0, 100% 16px,
        100% 100%, 16px 100%, 0 calc(100% - 16px)
    );
    transition: all 200ms cubic-bezier(0.19, 1, 0.22, 1);
}

.ak-album-card:hover {
    border-color: var(--prts-accent-warning);
    transform: translateY(-4px);
}

.ak-album-card::before {
    content: attr(data-index);
    position: absolute;
    top: 8px;
    left: 8px;
    font-family: var(--prts-font-hud);
    font-size: 0.6rem;
    color: var(--prts-accent-warning);
    opacity: 0.7;
}

/* 评分显示 */
.ak-score {
    font-family: var(--prts-font-hud);
    font-size: 1.4rem;
    font-weight: 700;
    color: var(--prts-accent-warning);
    text-shadow: 0 0 10px rgba(255, 197, 61, 0.3);
}

.ak-market-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 9px;
    margin: 3px 5px 0 0;
    background: rgba(0, 195, 255, 0.1);
    border: 1px solid rgba(0, 195, 255, 0.38);
    color: var(--prts-accent-info);
    font-family: var(--prts-font-hud);
    font-size: 0.62rem;
    letter-spacing: 0.08em;
    clip-path: polygon(5px 0, 100% 0, calc(100% - 5px) 100%, 0 100%);
}

.ak-fact-check {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
    margin: 12px 0;
}

.ak-fact-check-cell {
    padding: 10px 12px;
    background: rgba(8, 9, 11, 0.76);
    border: 1px solid var(--prts-line-subtle);
    clip-path: polygon(8px 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%, 0 8px);
}

.ak-fact-label {
    font-family: var(--prts-font-hud);
    color: var(--prts-text-secondary);
    font-size: 0.6rem;
    letter-spacing: 0.12em;
}

.ak-fact-value {
    margin-top: 6px;
    font-family: var(--prts-font-hud);
    color: var(--prts-text-primary);
    font-size: 0.86rem;
}

.ak-fact-value.pass { color: var(--prts-accent-success); }
.ak-fact-value.review { color: var(--prts-accent-warning); }
.ak-fact-value.fail { color: var(--prts-accent-danger); }
.ak-fact-value.pending { color: var(--prts-text-secondary); }

.ak-fact-hint {
    margin-top: 4px;
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.62rem;
    line-height: 1.35;
    letter-spacing: 0.06em;
    overflow-wrap: anywhere;
}

.ak-fact-alerts {
    display: grid;
    gap: 8px;
    margin: 10px 0 12px;
}

.ak-fact-alert {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: start;
    gap: 8px;
    padding: 9px 11px;
    background: rgba(8, 9, 11, 0.8);
    border-left: 3px solid var(--prts-line-strong);
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.65rem;
    line-height: 1.5;
    overflow-wrap: anywhere;
}

.ak-fact-alert.review {
    border-left-color: var(--prts-accent-warning);
    background: rgba(255, 197, 61, 0.07);
}

.ak-fact-alert.fail {
    border-left-color: var(--prts-accent-danger);
    background: rgba(229, 57, 53, 0.08);
}

.ak-fact-alert-tag {
    color: var(--prts-text-primary);
    font-weight: 700;
    letter-spacing: 0.1em;
}

.ak-fact-alert-code {
    color: var(--prts-text-secondary);
}

/* ============================================================
   23. 脉冲动画 - 状态指示 (新增)
   ============================================================ */

@keyframes pulse {
    0% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.5; transform: scale(1.1); }
    100% { opacity: 1; transform: scale(1); }
}

.pulse-indicator {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    animation: pulse 2s ease-in-out infinite;
}

.pulse-indicator.success { background: var(--prts-accent-success); }
.pulse-indicator.warning { background: var(--prts-accent-warning); }
.pulse-indicator.danger { background: var(--prts-accent-danger); }

/* ============================================================
   24. 扫描线效果 (新增)
   ============================================================ */

.scanline-overlay {
    position: relative;
    overflow: hidden;
}

.scanline-overlay::after {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: repeating-linear-gradient(
        0deg,
        transparent,
        transparent 2px,
        rgba(0, 0, 0, 0.1) 2px,
        rgba(0, 0, 0, 0.1) 4px
    );
    pointer-events: none;
}

/* ============================================================
   25. 列表项 - 曲目列表 (新增)
   ============================================================ */

.ak-track-item {
    display: flex;
    align-items: center;
    padding: 8px 12px;
    background: var(--prts-surface-0);
    border-bottom: 1px solid var(--border);
    font-family: var(--prts-font-hud);
    font-size: 0.8rem;
    transition: all 150ms ease;
}

.ak-track-item:hover {
    background: var(--prts-surface-2);
    padding-left: 16px;
}

.ak-track-number {
    width: 30px;
    color: var(--prts-text-secondary);
    font-size: 0.7rem;
}

.ak-track-title {
    flex: 1;
    color: var(--prts-text-primary);
}

.ak-track-duration {
    color: var(--prts-text-secondary);
    font-size: 0.7rem;
}

/* ============================================================
   26. 标签云 (新增)
   ============================================================ */

.ak-tag {
    display: inline-block;
    padding: 4px 10px;
    background: var(--prts-surface-2);
    border: 1px solid var(--border);
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.65rem;
    letter-spacing: 0.1em;
    clip-path: polygon(4px 0, 100% 0, calc(100% - 4px) 100%, 0 100%);
    transition: all 150ms ease;
}

.ak-tag:hover {
    background: var(--prts-accent-warning);
    color: var(--prts-surface-0);
    border-color: var(--prts-accent-warning);
}

.ak-tag.genre {
    background: rgba(0, 195, 255, 0.1);
    border-color: var(--prts-accent-info);
    color: var(--prts-accent-info);
}

/* ============================================================
   27. 数据对比条 (新增)
   ============================================================ */

.ak-compare-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 0;
}

.ak-compare-label {
    width: 80px;
    font-family: var(--prts-font-hud);
    font-size: 0.7rem;
    color: var(--prts-text-secondary);
}

.ak-compare-track {
    flex: 1;
    height: 16px;
    background: var(--prts-surface-2);
    position: relative;
}

.ak-compare-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--prts-accent-warning), var(--prts-accent-info));
    transition: width 600ms cubic-bezier(0.19, 1, 0.22, 1);
}

.ak-compare-value {
    width: 60px;
    font-family: var(--prts-font-hud);
    font-size: 0.8rem;
    color: var(--prts-accent-warning);
    text-align: right;
}

/* ============================================================
   28. 采集摘要 - 数据终端面板
   ============================================================ */

.ak-scrape-summary {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(92px, 1fr));
    gap: 10px;
    margin: 12px 0 18px;
}

.ak-summary-cell {
    position: relative;
    min-height: 76px;
    padding: 12px 14px;
    background: rgba(13, 13, 13, 0.88);
    border: 1px solid var(--border);
    clip-path: polygon(
        0 0, calc(100% - 10px) 0, 100% 10px,
        100% 100%, 10px 100%, 0 calc(100% - 10px)
    );
    overflow: hidden;
}

.ak-summary-cell::before {
    content: attr(data-code);
    position: absolute;
    top: 6px;
    right: 8px;
    font-family: var(--prts-font-hud);
    font-size: 0.55rem;
    color: var(--prts-text-disabled);
    letter-spacing: 0.16em;
}

.ak-summary-label {
    font-family: var(--prts-font-hud);
    color: var(--prts-text-secondary);
    font-size: 0.62rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    white-space: nowrap;
}

.ak-summary-value {
    margin-top: 10px;
    font-family: var(--prts-font-hud);
    color: var(--prts-text-primary);
    font-size: 1.35rem;
    font-weight: 700;
}

.ak-summary-value.warn { color: var(--prts-accent-warning); }
.ak-summary-value.info { color: var(--prts-accent-info); }
.ak-summary-value.good { color: var(--prts-accent-success); }

.ak-source-strip {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin: 10px 0;
}

.ak-source-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    background: rgba(0, 195, 255, 0.08);
    border: 1px solid rgba(0, 195, 255, 0.45);
    color: var(--prts-accent-info);
    font-family: var(--prts-font-hud);
    font-size: 0.64rem;
    letter-spacing: 0.12em;
    clip-path: polygon(6px 0, 100% 0, calc(100% - 6px) 100%, 0 100%);
}

.ak-terminal-console {
    margin: 10px 0;
    padding: 10px 12px;
    background: #050505;
    border-left: 3px solid var(--prts-accent-warning);
    font-family: var(--prts-font-hud);
    color: var(--prts-text-secondary);
    font-size: 0.72rem;
    line-height: 1.65;
    clip-path: polygon(0 0, calc(100% - 8px) 0, 100% 8px, 100% 100%, 0 100%);
}

.ak-terminal-line::before {
    content: '>';
    color: var(--prts-accent-warning);
    margin-right: 8px;
}

.ak-detail-ribbon {
    position: relative;
    margin: 12px 0;
    padding: 8px 12px;
    background: repeating-linear-gradient(
        -45deg,
        rgba(255, 197, 61, 0.22),
        rgba(255, 197, 61, 0.22) 10px,
        rgba(13, 13, 13, 0.88) 10px,
        rgba(13, 13, 13, 0.88) 20px
    );
    border: 1px solid rgba(255, 197, 61, 0.42);
    font-family: var(--prts-font-hud);
    color: var(--prts-accent-warning);
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
}

.ak-health-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
    margin: 12px 0;
}

.ak-health-card {
    position: relative;
    min-height: 96px;
    padding: 12px;
    background: rgba(13, 13, 13, 0.78);
    border: 1px solid var(--border);
    clip-path: polygon(
        0 0, calc(100% - 10px) 0, 100% 10px,
        100% 100%, 10px 100%, 0 calc(100% - 10px)
    );
}

.ak-health-card.good { border-color: rgba(143, 195, 66, 0.55); }
.ak-health-card.warn { border-color: rgba(255, 197, 61, 0.55); }
.ak-health-card.info { border-color: rgba(0, 195, 255, 0.5); }

.ak-health-name {
    font-family: var(--prts-font-display);
    color: var(--prts-text-primary);
    font-size: 0.86rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
}

.ak-health-route {
    margin-top: 8px;
    font-family: var(--prts-font-hud);
    color: var(--prts-text-secondary);
    font-size: 0.62rem;
    letter-spacing: 0.1em;
}

.ak-health-status {
    position: absolute;
    right: 10px;
    bottom: 8px;
    font-family: var(--prts-font-hud);
    font-size: 0.62rem;
    color: var(--prts-accent-warning);
}

.ak-quality-bars {
    margin: 12px 0;
    display: grid;
    gap: 8px;
}

.ak-quality-row {
    display: grid;
    grid-template-columns: 86px 1fr 46px;
    align-items: center;
    gap: 10px;
    font-family: var(--prts-font-hud);
    font-size: 0.66rem;
    color: var(--prts-text-secondary);
}

.ak-quality-track {
    height: 10px;
    background: rgba(255,255,255,0.08);
    overflow: hidden;
    clip-path: polygon(0 0, calc(100% - 4px) 0, 100% 4px, 100% 100%, 4px 100%, 0 calc(100% - 4px));
}

.ak-quality-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--prts-accent-info), var(--prts-accent-warning));
}

/* ============================================================
   29. PRTS v8 信息架构层 - 导航、章节、绑定状态
   ============================================================ */

.prts-sidebar-brand {
    position: relative;
    padding: 16px 14px 14px;
    margin: 4px 0 12px;
    background:
        linear-gradient(135deg, rgba(255, 197, 61, 0.12), transparent 28%),
        linear-gradient(180deg, rgba(255,255,255,0.045), rgba(255,255,255,0.01));
    border: 1px solid var(--prts-line-strong);
    clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px);
    box-shadow: var(--prts-shadow-hard);
    overflow: hidden;
}

.prts-sidebar-brand::before {
    content: attr(data-code);
    position: absolute;
    top: 7px;
    right: 10px;
    font-family: var(--prts-font-hud);
    font-size: 0.52rem;
    color: var(--prts-text-disabled);
    letter-spacing: 0.18em;
}

.prts-sidebar-mark {
    display: grid;
    grid-template-columns: 36px 1fr;
    align-items: center;
    gap: 10px;
}

.prts-sidebar-icon {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    background: var(--prts-accent-warning);
    color: var(--prts-surface-0);
    font-family: var(--prts-font-display);
    font-weight: 800;
    clip-path: polygon(8px 0, 100% 0, calc(100% - 8px) 100%, 0 100%);
}

.prts-sidebar-title {
    color: var(--prts-text-primary);
    font-family: var(--prts-font-display);
    font-size: 0.98rem;
    font-weight: 700;
    letter-spacing: 0.08em;
}

.prts-sidebar-subtitle {
    margin-top: 3px;
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.58rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
}

.prts-workflow-rail {
    display: grid;
    gap: 8px;
    margin: 10px 0 14px;
}

.prts-flow-step {
    display: grid;
    grid-template-columns: 24px 1fr auto;
    align-items: center;
    gap: 8px;
    min-height: 34px;
    padding: 7px 9px;
    background: rgba(18, 20, 25, 0.72);
    border: 1px solid var(--prts-line-subtle);
    clip-path: polygon(7px 0, 100% 0, 100% calc(100% - 7px), calc(100% - 7px) 100%, 0 100%, 0 7px);
}

.prts-flow-step[data-tone="success"] { border-color: rgba(143, 195, 66, 0.42); }
.prts-flow-step[data-tone="warning"] { border-color: rgba(255, 197, 61, 0.45); }
.prts-flow-step[data-tone="info"] { border-color: rgba(0, 195, 255, 0.35); }

.prts-flow-index {
    color: var(--prts-text-disabled);
    font-family: var(--prts-font-hud);
    font-size: 0.58rem;
}

.prts-flow-label {
    color: var(--prts-text-primary);
    font-family: var(--prts-font-hud);
    font-size: 0.66rem;
    letter-spacing: 0.11em;
}

.prts-flow-state {
    color: var(--prts-accent-warning);
    font-family: var(--prts-font-hud);
    font-size: 0.55rem;
    letter-spacing: 0.12em;
}

.prts-section-title {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 12px;
    margin: 16px 0 12px;
    color: var(--prts-text-primary);
    font-family: var(--prts-font-display);
    font-size: 0.95rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
}

.prts-section-title::before,
.prts-section-title::after {
    content: "";
    height: 1px;
    background: linear-gradient(90deg, var(--prts-accent-warning), transparent);
}

.prts-section-title::after {
    background: linear-gradient(90deg, transparent, var(--prts-line-strong));
}

.prts-section-code {
    color: var(--prts-text-disabled);
    font-family: var(--prts-font-hud);
    font-size: 0.58rem;
    letter-spacing: 0.16em;
}

.prts-section-caption {
    margin: -6px 0 10px;
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.64rem;
    letter-spacing: 0.08em;
}

.prts-bound-album {
    position: relative;
    margin: 8px 0 14px;
    padding: 13px 14px 12px;
    background:
        linear-gradient(90deg, rgba(0, 195, 255, 0.13), transparent 38%),
        rgba(8, 9, 11, 0.78);
    border: 1px solid rgba(0, 195, 255, 0.34);
    clip-path: polygon(12px 0, 100% 0, 100% calc(100% - 12px), calc(100% - 12px) 100%, 0 100%, 0 12px);
    overflow: hidden;
}

.prts-bound-album::before {
    content: attr(data-code);
    position: absolute;
    right: 10px;
    top: 7px;
    color: var(--prts-text-disabled);
    font-family: var(--prts-font-hud);
    font-size: 0.52rem;
    letter-spacing: 0.16em;
}

.prts-bound-kicker {
    color: var(--prts-accent-info);
    font-family: var(--prts-font-hud);
    font-size: 0.58rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
}

.prts-bound-title {
    margin-top: 5px;
    color: var(--prts-text-primary);
    font-family: var(--prts-font-display);
    font-size: 1.05rem;
    font-weight: 700;
    letter-spacing: 0.08em;
}

.prts-bound-meta {
    margin-top: 5px;
    color: var(--prts-text-secondary);
    font-family: var(--prts-font-hud);
    font-size: 0.64rem;
    letter-spacing: 0.08em;
}

.prts-command-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 10px;
    margin: 12px 0;
}

.prts-data-row {
    display: grid;
    grid-template-columns: 76px 1fr auto;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    background: rgba(8, 9, 11, 0.76);
    border-bottom: 1px solid var(--prts-line-subtle);
    font-family: var(--prts-font-hud);
    font-size: 0.72rem;
}

.prts-scroll-panel {
    max-height: 460px;
    overflow: auto;
    border: 1px solid var(--prts-line-subtle);
    background: rgba(8, 9, 11, 0.64);
    clip-path: polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px);
}

[data-testid="stSidebar"] .stButton > button {
    justify-content: flex-start !important;
    width: 100% !important;
    margin: 3px 0 !important;
    min-height: 38px !important;
    background: rgba(18, 20, 25, 0.72) !important;
    box-shadow: none !important;
    border-color: var(--prts-line-subtle) !important;
}

[data-testid="stSidebar"] .stButton > button:hover {
    transform: translateX(6px) !important;
    background: rgba(255, 197, 61, 0.1) !important;
}

.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.stTextInput input:focus-visible,
.stTextArea textarea:focus-visible,
.stSelectbox [data-baseweb="select"]:focus-within,
.stMultiSelect [data-baseweb="select"]:focus-within {
    outline: none !important;
    box-shadow: var(--prts-focus-ring) !important;
}

.stTextInput label,
.stTextArea label,
.stSelectbox label,
.stMultiSelect label,
.stSlider label,
.stRadio label,
[data-testid="stFileUploader"] label {
    color: var(--prts-text-secondary) !important;
    font-family: var(--prts-font-hud) !important;
    font-size: 0.68rem !important;
    letter-spacing: 0.1em !important;
}

[data-testid="stMetric"] {
    background: transparent !important;
}

[data-testid="stMetricLabel"] p {
    color: var(--prts-text-secondary) !important;
    font-family: var(--prts-font-hud) !important;
    font-size: 0.66rem !important;
    letter-spacing: 0.12em !important;
}

[data-testid="stMetricValue"] {
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-hud) !important;
}

[data-testid="stMarkdownContainer"] h3 {
    color: var(--prts-text-primary) !important;
    font-family: var(--prts-font-display) !important;
    font-size: 0.98rem !important;
    letter-spacing: 0.08em !important;
}

@media (max-width: 900px) {
    .ak-scrape-summary {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

@media (max-width: 720px) {
    .main .block-container {
        padding: 1rem 0.85rem 3rem !important;
    }

    .ak-card {
        padding: 15px !important;
        margin: 10px 0 !important;
    }

    .prts-section-title {
        grid-template-columns: 1fr auto;
        gap: 8px;
        font-size: 0.82rem;
    }

    .prts-section-title::before {
        display: none;
    }

    .prts-bound-title {
        font-size: 0.9rem;
    }

    .ak-quality-row {
        grid-template-columns: 66px 1fr 38px;
        gap: 7px;
    }

    .ak-fact-check {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px;
    }

    .ak-fact-check-cell {
        min-width: 0;
        padding: 9px 10px;
    }

    .ak-fact-value {
        font-size: 0.8rem;
        overflow-wrap: anywhere;
    }

    .ak-fact-alert {
        grid-template-columns: 1fr;
        gap: 4px;
        padding: 9px 10px;
    }

    .ak-compare-bar {
        grid-template-columns: 1fr;
        align-items: start;
        gap: 6px;
    }

    .stButton > button,
    .stDownloadButton > button {
        min-height: 42px !important;
        padding: 9px 14px !important;
        letter-spacing: 0.1em !important;
    }

    [data-testid="stSidebar"] .stButton {
        display: none !important;
    }
}

@media (max-width: 560px) {
    .ak-scrape-summary {
        grid-template-columns: 1fr;
    }

    .ak-title {
        font-size: 1.15rem;
        padding: 14px 24px;
        letter-spacing: 0.12em;
    }
}

@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation-duration: 1ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 1ms !important;
    }
}
</style>
"""


def apply_theme():
    """应用PRTS战术终端主题"""
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def title(text: str, subtitle: str = ""):
    """大型斜切标题"""
    serial = f"SYS-{abs(hash(text)) % 100000:05d}"
    st.markdown(f"""
    <div class="ak-title" data-serial="{serial}">{text}</div>
    {f'<div class="serial-text" style="text-align:center;margin:10px 0 20px;">{subtitle}</div>' if subtitle else ''}
    """, unsafe_allow_html=True)


def card(content_func=None, *args, **kwargs):
    """斜切卡片"""
    if content_func:
        with st.container():
            st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
            content_func(*args, **kwargs)
            st.markdown('</div>', unsafe_allow_html=True)


def metric_card(label: str, value, delta: str = ""):
    """HUD风格指标卡"""
    serial = f"MTR-{abs(hash(label)) % 1000:03d}"
    st.markdown(f'<div class="ak-metric" data-serial="{serial}">', unsafe_allow_html=True)
    st.metric(label=label, value=value, delta=delta)
    st.markdown('</div>', unsafe_allow_html=True)


def divider():
    """扫描式分隔线"""
    st.markdown('<div class="ak-divider"></div>', unsafe_allow_html=True)


def serial_label(text: str):
    """序列号装饰"""
    st.markdown(f'<span class="serial-text">{text}</span>', unsafe_allow_html=True)


def status_badge(text: str, status: str = "info"):
    """状态标签"""
    st.markdown(f'<span class="status-badge {status}">{text}</span>', unsafe_allow_html=True)


def sidebar_brand(title_text: str = "音乐播客生成器", subtitle: str = "PODCAST OPS TERMINAL v8.0"):
    """侧边栏品牌终端头。"""
    st.markdown(f"""
    <div class="prts-sidebar-brand" data-code="PRTS-AUD-008">
        <div class="prts-sidebar-mark">
            <div class="prts-sidebar-icon">MP</div>
            <div>
                <div class="prts-sidebar-title">{escape(title_text)}</div>
                <div class="prts-sidebar-subtitle">{escape(subtitle)}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def workflow_rail(items: List[dict]):
    """紧凑工作流状态轨道。"""
    parts = ['<div class="prts-workflow-rail">']
    for index, item in enumerate(items, 1):
        label = escape(str(item.get("label", "")))
        state = escape(str(item.get("state", "")))
        tone = escape(str(item.get("tone", "info")))
        parts.append(
            f'<div class="prts-flow-step" data-tone="{tone}">'
            f'<div class="prts-flow-index">{index:02d}</div>'
            f'<div class="prts-flow-label">{label}</div>'
            f'<div class="prts-flow-state">{state}</div>'
            '</div>'
        )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def section_header(text: str, code: str = "", caption: str = ""):
    """PRTS章节标题，保持页面扫描节奏。"""
    code_text = code or f"SEC-{abs(hash(text)) % 1000:03d}"
    caption_html = (
        f'<div class="prts-section-caption">{escape(caption)}</div>'
        if caption else ""
    )
    st.markdown(
        f'<div class="prts-section-title">'
        f'<span>{escape(text)}</span>'
        f'<span></span>'
        f'<span class="prts-section-code">{escape(code_text)}</span>'
        f'</div>{caption_html}',
        unsafe_allow_html=True,
    )


def bound_album_panel(album):
    """显示当前绑定到生成器的专辑。"""
    if not album:
        return

    genres = " / ".join([escape(str(g)) for g in getattr(album, "genres", [])[:3]]) or "数据源未提供风格"
    scores = getattr(album, "scores", {}) or {}
    score_bits = []
    for platform, data in [
        (platform, data) for platform, data in scores.items()
        if str(platform).lower() != "metacritic"
    ][:3]:
        score = data.get("score", "")
        if score != "":
            score_bits.append(platform_score_text(platform, data, include_count=False))
    popularity = getattr(album, "popularity", {}) or {}
    if popularity:
        score_bits.append(f"TREND {float(popularity.get('trend_score', 0) or 0):.0f}")
    score_line = " · ".join(score_bits) if score_bits else "数据源未提供评分"
    title_value = escape(_display_value(getattr(album, "title", ""), "未命名专辑"))
    artist_value = escape(_display_value(getattr(album, "artist", ""), "未知艺术家"))

    st.markdown(f"""
    <div class="prts-bound-album" data-code="GEN-LINK">
        <div class="prts-bound-kicker">CURRENT ALBUM BINDING</div>
        <div class="prts-bound-title">{artist_value} — {title_value}</div>
        <div class="prts-bound-meta">{genres}</div>
        <div class="prts-bound-meta">{escape(score_line)}</div>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# 新增UI组件
# ============================================================

def score_percentage(score: float, max_score: float = 10) -> float:
    """把不同平台评分统一转换成0-100宽度。"""
    try:
        score_value = float(score)
        max_value = float(max_score)
    except (TypeError, ValueError):
        return 0.0
    if max_value <= 0:
        return 0.0
    return round(min(100.0, max(0.0, (score_value / max_value) * 100)), 2)


def _display_value(value, fallback: str = "数据源未提供") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned in {"", "Unknown", "unknown", "待查", "未知", "N/A"}:
            return fallback
        return cleaned
    if isinstance(value, list):
        cleaned_items = [str(item).strip() for item in value if str(item).strip()]
        return "、".join(cleaned_items) if cleaned_items else fallback
    return str(value)


def album_card(album_data: dict, index: int = 1):
    """专辑卡片组件"""
    title_text = escape(_display_value(album_data.get("title"), "未命名专辑"))
    artist = escape(_display_value(album_data.get("artist"), "未知艺术家"))
    score = album_data.get("score", 0) or 0
    genres = album_data.get("genres", [])
    trend_score = album_data.get("trend_score", 0) or 0
    relevance_score = album_data.get("relevance_score", 0) or 0
    completeness_score = album_data.get("completeness_score", 0) or 0
    metric_value = trend_score if trend_score else score
    metric_label = "TREND" if trend_score else "SCORE"
    genre_html = " ".join([f'<span class="ak-tag genre">{escape(str(g))}</span>' for g in genres[:3]])

    st.markdown(f'''
    <div class="ak-album-card" data-index="No.{index:03d}">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;">
            <div>
                <div style="font-size:1.1rem;font-weight:600;color:var(--prts-text-primary);">{title_text}</div>
                <div style="color:var(--prts-text-secondary);font-size:0.85rem;margin-top:4px;">{artist}</div>
            </div>
            <div style="text-align:right;">
                <div class="ak-score">{float(metric_value):.1f}</div>
                <div class="serial-text">{metric_label}</div>
            </div>
        </div>
        <div style="margin-top:12px;">
            {genre_html}
        </div>
        <div style="margin-top:10px;">
            <span class="ak-market-chip">MATCH {float(relevance_score):.0f}</span>
            <span class="ak-market-chip">READY {float(completeness_score):.0f}</span>
        </div>
    </div>
    ''', unsafe_allow_html=True)


def progress_bar(value: float, max_value: float = 100, label: str = ""):
    """HUD风格进度条"""
    percentage = score_percentage(value, max_value)
    st.markdown(f'''
    <div style="margin:12px 0;">
        {f'<div class="serial-text" style="margin-bottom:6px;">{label}</div>' if label else ''}
        <div class="ak-progress">
            <div class="ak-progress-bar" style="width:{percentage}%"></div>
        </div>
    </div>
    ''', unsafe_allow_html=True)


def score_compare(scores: dict):
    """评分对比组件"""
    html = '<div style="margin:16px 0;">'
    for platform, data in scores.items():
        if str(platform).lower() == "metacritic":
            continue
        if not score_payload_is_usable(platform, data):
            unavailable = "版本未绑定，暂不采用" if str(platform).casefold() == "discogs" else "评分无效，暂不采用"
            html += '''
            <div class="ak-compare-bar">
                <div class="ak-compare-label">{label}</div>
                <div class="ak-compare-track"></div>
                <div class="ak-compare-value">{unavailable}</div>
            </div>
            '''.format(label=escape(str(platform).upper()), unavailable=escape(unavailable))
            continue
        score = data.get("score", 0)
        max_score = data.get("max", 5.0 if platform.lower() in {"rym", "discogs"} else 10.0)
        percentage = score_percentage(score, max_score)
        value_text = score_number(score, 2)

        html += f'''
        <div class="ak-compare-bar">
            <div class="ak-compare-label">{platform.upper()}</div>
            <div class="ak-compare-track">
                <div class="ak-compare-fill" style="width:{percentage}%"></div>
            </div>
            <div class="ak-compare-value">{value_text}</div>
        </div>
        '''
    html += '</div>'

    st.markdown(html, unsafe_allow_html=True)


def track_list(tracks: List[dict]):
    """曲目列表组件"""
    html = '<div style="background:var(--prts-surface-0);border:1px solid var(--border);">'
    for i, track in enumerate(tracks, 1):
        title = escape(_display_value(track.get("title"), "未命名曲目"))
        duration = escape(_display_value(track.get("duration"), ""))
        html += f'''
        <div class="ak-track-item">
            <span class="ak-track-number">{i:02d}</span>
            <span class="ak-track-title">{title}</span>
            <span class="ak-track-duration">{duration}</span>
        </div>
        '''
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


def pulse_indicator(status: str = "success"):
    """脉冲状态指示器"""
    st.markdown(f'<span class="pulse-indicator {status}"></span>', unsafe_allow_html=True)


def tag_cloud(tags: List[str], tag_type: str = "default"):
    """标签云组件"""
    class_name = "genre" if tag_type == "genre" else ""
    html = '<div style="display:flex;flex-wrap:wrap;gap:8px;">'
    for tag in tags:
        html += f'<span class="ak-tag {class_name}">{tag}</span>'
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# 新增播客口播专用组件
# ============================================================

def podcast_highlight_card(title: str, content: str, tags: List[str] = None):
    """播客口播亮点卡片"""
    tags_html = ""
    if tags:
        tags_html = '<div style="margin-top:12px;">' + " ".join([f'<span class="ak-tag">{t}</span>' for t in tags]) + '</div>'

    st.markdown(f'''
    <div class="ak-album-card">
        <div style="font-size:1.1rem;font-weight:600;color:var(--prts-text-primary);margin-bottom:8px;">{title}</div>
        <div style="color:var(--prts-text-secondary);font-size:0.9rem;line-height:1.6;">{content[:200]}{'...' if len(content) > 200 else ''}</div>
        {tags_html}
    </div>
    ''', unsafe_allow_html=True)


def score_display_platform(
    platform: str,
    score: float,
    max_score: float = 10,
    count: int = 0,
    payload: Optional[dict] = None,
):
    """单平台评分展示"""
    score_payload = dict(payload or {})
    score_payload.setdefault("score", score)
    score_payload.setdefault("max", max_score)
    score_payload.setdefault("count", count)
    if not score_payload_is_usable(platform, score_payload):
        unavailable = "版本未绑定，暂不采用" if platform.casefold() == "discogs" else "评分无效，暂不采用"
        st.markdown(
            '<div style="margin:8px 0;color:var(--prts-accent-warning);font-size:0.78rem;">'
            f'{escape(platform.upper())} · {escape(unavailable)}</div>',
            unsafe_allow_html=True,
        )
        return
    percentage = score_percentage(score, max_score)

    platform_names = {
        "rym": "RYM",
        "discogs": "Discogs",
        "pitchfork": "Pitchfork",
        "aoty": "AOTY",
    }
    display_name = platform_names.get(platform.lower(), platform.upper())
    ratio_text = platform_score_text(
        platform,
        score_payload,
        include_count=False,
    ).split("：", 1)[-1]

    st.markdown(f'''
    <div style="display:flex;align-items:center;gap:12px;margin:8px 0;">
        <div style="width:60px;font-family:var(--prts-font-hud);font-size:0.7rem;color:var(--prts-text-secondary);">{display_name}</div>
        <div style="flex:1;height:12px;background:var(--prts-surface-2);position:relative;">
            <div style="height:100%;width:{percentage}%;background:linear-gradient(90deg, var(--prts-accent-warning), var(--prts-accent-info));transition:width 500ms;"></div>
        </div>
        <div style="width:112px;font-family:var(--prts-font-hud);font-size:0.9rem;color:var(--prts-accent-warning);text-align:right;">{ratio_text}{f'<span style="font-size:0.6rem;color:var(--prts-text-secondary);"> ({count})</span>' if count else ''}</div>
    </div>
    ''', unsafe_allow_html=True)


def album_info_grid(album: 'AlbumMetadata'):
    """专辑信息网格"""
    popularity = getattr(album, "popularity", {}) or {}

    cols = st.columns(3)
    with cols[0]:
        st.markdown("**📅 发行信息**")
        st.write(f"日期: {_display_value(album.release_date)}")
        st.write(f"地区: {_display_value(album.release_region)}")
        st.write(f"厂牌: {_display_value(album.label)}")
        st.write(f"格式: {_display_value(album.format_types, '数据源未提供')}")

    with cols[1]:
        st.markdown("**🎵 音乐信息**")
        st.write(f"风格: {_display_value(album.genres[:3] if album.genres else album.styles[:3])}")
        st.write(f"语言: {_display_value(album.language, '数据源未提供')}")
        st.write(f"时长: {_display_value(album.duration)}")
        st.write(f"曲目: {album.track_count or len(album.tracks) or '数据源未提供'}")

    with cols[2]:
        st.markdown("**📊 评分数据**")
        if album.scores:
            for platform, data in album.scores.items():
                if str(platform).lower() == "metacritic":
                    continue
                st.write(platform_score_text(platform, data).replace("：", ": ", 1))
        else:
            st.write("暂无评分数据")

        if popularity:
            st.write(f"趋势: {float(popularity.get('trend_score', 0) or 0):.1f}")
            st.write(f"匹配: {float(popularity.get('relevance_score', 0) or 0):.1f}")
            st.write(f"完整度: {float(popularity.get('completeness_score', 0) or 0):.1f}")


def track_list_enhanced(tracks: List[dict], max_show: int = 12, highlight_indices: List[int] = None):
    """增强型曲目列表 - 支持高亮和展开"""
    if not tracks:
        st.info("暂无曲目数据")
        return

    highlight_indices = highlight_indices or []

    html = '''
    <div style="background:var(--prts-surface-0);border:1px solid var(--border);max-height:400px;overflow-y:auto;">
    '''

    for i, track in enumerate(tracks[:max_show]):
        is_highlight = i in highlight_indices
        bg_color = "rgba(255, 197, 61, 0.1)" if is_highlight else "transparent"
        border_left = "3px solid var(--prts-accent-warning)" if is_highlight else "none"

        title = escape(_display_value(track.get("title"), "未命名曲目"))
        duration = escape(_display_value(track.get("duration"), ""))
        position = track.get("position") or (i + 1)

        try:
            pos_str = f"{int(position):02d}"
        except (ValueError, TypeError):
            pos_str = str(position)

        highlight_marker = " ⭐" if is_highlight else ""

        html += f'''
        <div style="display:flex;align-items:center;padding:10px 12px;border-bottom:1px solid var(--border);background:{bg_color};border-left:{border_left};transition:all 150ms ease;">
            <span style="width:32px;color:var(--prts-text-secondary);font-size:0.7rem;">{pos_str}</span>
            <span style="flex:1;color:var(--prts-text-primary);font-size:0.85rem;">{title}{highlight_marker}</span>
            <span style="color:var(--prts-text-secondary);font-size:0.7rem;">{duration}</span>
        </div>
        '''

    if len(tracks) > max_show:
        html += f'''
        <div style="padding:12px;text-align:center;color:var(--prts-text-secondary);font-size:0.8rem;">
            ... 还有 {len(tracks) - max_show} 首曲目
        </div>
        '''

    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


def chart_positions_display(positions: List[dict]):
    """榜单成绩展示"""
    if not positions:
        return

    html = '<div style="display:flex;flex-wrap:wrap;gap:8px;margin:8px 0;">'
    for p in positions[:6]:
        chart = p.get("chart", "")
        position = p.get("position", "")
        if chart and position:
            html += f'<span class="status-badge info">{chart} #{position}</span>'
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


def personnel_display(personnel: dict):
    """制作人员展示"""
    if not personnel:
        return

    st.markdown("**🎛️ 制作团队**")

    groups = [
        ("production", "制作"),
        ("engineering", "工程"),
        ("mixing", "混音"),
        ("mastering", "母带"),
        ("extra_artists", "合作乐手"),
    ]

    for key, label in groups:
        members = personnel.get(key, [])
        if members:
            if isinstance(members, list):
                st.write(f"**{label}**: {', '.join(members[:4])}")
            else:
                st.write(f"**{label}**: {members}")


def review_quotes_display(reviews: List[dict]):
    """媒体评价展示"""
    if not reviews:
        return

    st.markdown("**📰 媒体评价**")

    for r in reviews[:3]:
        source = r.get("source", "")
        quote = r.get("quote", "")

        if quote:
            # 截取关键部分
            short_quote = quote[:150] + "..." if len(quote) > 150 else quote
            st.markdown(f"> *\"{short_quote}\"*")
            st.caption(f"— {source}")
            st.markdown("")


def podcast_script_editor(default_content: str = "", height: int = 500):
    """播客脚本编辑器"""
    return st.text_area(
        "📝 脚本内容",
        value=default_content,
        height=height,
        label_visibility="collapsed",
        placeholder="在此编辑你的播客脚本...\n\n建议：\n- 使用 ## 标题划分章节\n- 保留资料依据与信息源边界\n- 缺失事实请标记为数据源未提供，不要补写",
    )


def collection_progress(current: int, total: int, label: str = "采集进度"):
    """采集进度指示器"""
    percentage = min(100, (current / total) * 100) if total > 0 else 0

    st.markdown(f'''
    <div style="margin:12px 0;">
        <div style="display:flex;justify-content:space-between;margin-bottom:6px;">
            <span class="serial-text">{label}</span>
            <span class="serial-text">{current}/{total}</span>
        </div>
        <div class="ak-progress">
            <div class="ak-progress-bar" style="width:{percentage}%"></div>
        </div>
    </div>
    ''', unsafe_allow_html=True)


def scrape_summary_panel(summary: dict, errors: Optional[List[str]] = None):
    """采集任务摘要面板"""
    summary = summary or {}
    errors = errors or []
    cells = [
        ("ALBUMS", summary.get("album_count", 0), "warn"),
        ("SRC", summary.get("requested_source_count", len(summary.get("sources", []))), "info"),
        ("READY", f"{summary.get('completeness_percent', 0)}%", "warn"),
        ("TREND", f"{summary.get('avg_trend_score', 0)}", "info"),
        ("MATCH", f"{summary.get('avg_relevance_score', 0)}", "good"),
        ("CONF", f"{summary.get('avg_score_confidence', 0)}", "warn"),
        ("TIME", f"{summary.get('elapsed_seconds', 0)}s", "info"),
    ]

    parts = ['<div class="ak-scrape-summary">']
    for index, (label, value, tone) in enumerate(cells, 1):
        parts.append(
            f'<div class="ak-summary-cell" data-code="SCN-{index:02d}">'
            f'<div class="ak-summary-label">{escape(str(label))}</div>'
            f'<div class="ak-summary-value {tone}">{escape(str(value))}</div>'
            '</div>'
        )
    parts.append('</div>')

    sources = summary.get("sources", []) or ["unknown"]
    platforms = summary.get("score_platforms", []) or ["no-score"]
    engine = summary.get("normalized_engine", "auto")
    parts.append('<div class="ak-source-strip">')
    parts.append(f'<span class="ak-source-pill">ENGINE::{escape(str(engine).upper())}</span>')
    for source in sources:
        parts.append(f'<span class="ak-source-pill">SRC::{escape(str(source).upper())}</span>')
    for platform in platforms:
        parts.append(f'<span class="ak-source-pill">RATE::{escape(str(platform).upper())}</span>')
    for source in summary.get("research_only_sources", []) or []:
        parts.append(f'<span class="ak-source-pill">REF::{escape(str(source).upper())}</span>')
    parts.append('</div>')

    if summary.get("detail_enriched", 0):
        parts.append('<div class="ak-detail-ribbon">DETAIL PASS COMPLETE / TRACKLIST AND LABEL FIELDS ENRICHED</div>')

    if summary.get("top_trend_album"):
        parts.append(
            f'<div class="ak-terminal-console">'
            f'<div class="ak-terminal-line">TREND LEADER::{escape(str(summary.get("top_trend_album")))}</div>'
            '</div>'
        )

    if summary.get("query_raw"):
        parts.append('<div class="ak-terminal-console">')
        parts.append(
            f'<div class="ak-terminal-line">QUERY::{escape(str(summary.get("query_raw")))}'
            f' → {escape(str(summary.get("query_normalized")))}</div>'
        )
        for source in summary.get("source_diagnostics", []) or []:
            recovery = "RECOVERY" if source.get("recovery_used") else "PRIMARY"
            parts.append(
                f'<div class="ak-terminal-line">{escape(str(source.get("source", "unknown")).upper())}'
                f'::{recovery} / {escape(str(source.get("elapsed_seconds", 0)))}s / '
                f'{escape(str(source.get("primary_candidate_count", 0)))}+'
                f'{escape(str(source.get("recovery_candidate_count", 0)))} candidates</div>'
            )
        parts.append('</div>')

    if errors:
        parts.append('<div class="ak-terminal-console">')
        for error in errors[:4]:
            parts.append(f'<div class="ak-terminal-line">{escape(str(error))}</div>')
        if len(errors) > 4:
            parts.append(f'<div class="ak-terminal-line">... {len(errors) - 4} more warnings</div>')
        parts.append('</div>')

    st.markdown("".join(parts), unsafe_allow_html=True)


def source_health_panel():
    """平台采集路径状态面板。"""
    from src.scrapers.source_catalog import source_options_by_group

    routes = []
    for group, profiles in source_options_by_group().items():
        for profile in profiles:
            if profile.can_scrape:
                tone = "good" if profile.route_status in {"open-api", "api-detail"} else "info"
            elif profile.requires_auth:
                tone = "warn"
            else:
                tone = "info"
            routes.append((profile.label, f"{group} / {profile.route_status}", profile.source_type.upper(), tone))

    parts = ['<div class="ak-health-grid">']
    for name, route, status, tone in routes:
        parts.append(
            f'<div class="ak-health-card {tone}">'
            f'<div class="ak-health-name">{escape(name)}</div>'
            f'<div class="ak-health-route">{escape(route)}</div>'
            f'<div class="ak-health-status">{escape(status)}</div>'
            '</div>'
        )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def quality_vector_panel(summary: dict):
    """采集数据质量向量。"""
    summary = summary or {}
    total = max(1, int(summary.get("album_count", 0) or 0))
    values = [
        ("SCORES", (summary.get("with_scores", 0) / total) * 100),
        ("TRACKS", (summary.get("with_tracks", 0) / total) * 100),
        ("LABELS", (summary.get("with_label", 0) / total) * 100),
        ("READY", float(summary.get("completeness_percent", 0) or 0)),
        ("TREND", float(summary.get("avg_trend_score", 0) or 0)),
        ("MATCH", float(summary.get("avg_relevance_score", 0) or 0)),
    ]
    parts = ['<div class="ak-quality-bars">']
    for label, value in values:
        width = score_percentage(value, 100)
        parts.append(
            '<div class="ak-quality-row">'
            f'<div>{escape(label)}</div>'
            f'<div class="ak-quality-track"><div class="ak-quality-fill" style="width:{width}%"></div></div>'
            f'<div>{width:.0f}%</div>'
            '</div>'
        )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def fact_check_panel(report: dict):
    """生成稿自检摘要。"""
    report = report or {}
    quality = report.get("quality", {}) or {}
    if not isinstance(quality, dict):
        quality = {}

    def report_value(key: str, default=None):
        value = report.get(key)
        return value if value is not None else quality.get(key, default)

    def number(value, default=None):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def items(value):
        if value in (None, ""):
            return []
        if isinstance(value, (list, tuple, set)):
            return [str(item) for item in value if str(item).strip()]
        return [str(value)]

    status = str(report.get("status", "pending") or "pending").casefold()
    status_class = status if status in {"pass", "review", "fail"} else "pending"

    quality_score = number(report_value("quality_score"))
    quality_status = str(quality.get("status", "") or "").casefold()
    if quality_status in {"pass", "fail"}:
        quality_class = quality_status
    elif quality_score is None:
        quality_class = "pending"
    else:
        quality_class = "pass" if quality_score >= 80 else "review" if quality_score >= 60 else "fail"

    duplicate_count = report_value("duplicate_count")
    if duplicate_count is None:
        duplicate_count = len(items(quality.get("duplicate_sentences"))) + len(
            items(quality.get("near_duplicate_pairs"))
        )
    duplicate_number = int(number(duplicate_count, 0) or 0)

    similarity = number(report_value("max_section_similarity"))
    p95 = number(report_value("sentence_length_p95"))
    placeholder_count = int(number(report.get("placeholder_count"), 0) or 0)

    cells = [
        ("STATUS", status.upper(), status_class, "结果状态"),
        (
            "QUALITY",
            "—" if quality_score is None else f"{quality_score:.0f}",
            quality_class,
            "综合质量 / 100",
        ),
        ("DUP", duplicate_number, "pass" if duplicate_number == 0 else "fail", "重复与近重复"),
        (
            "SIM",
            "—" if similarity is None else f"{similarity * 100:.0f}%",
            "pending" if similarity is None else "pass" if similarity <= 0.55 else "fail",
            "板块最高相似度",
        ),
        (
            "P95",
            "—" if p95 is None else f"{p95:.0f}字",
            "pending" if p95 is None else "pass" if p95 <= 70 else "fail",
            "句长 95 分位",
        ),
        (
            "PLACEHOLDERS",
            placeholder_count,
            "pass" if placeholder_count == 0 else "fail",
            "占位符命中",
        ),
        (
            "SOURCE BOUND",
            "YES" if report.get("source_bound") else "NO",
            "pass" if report.get("source_bound") else "fail",
            "来源约束",
        ),
        ("CHARS", report.get("character_count", 0), "", "稿件字符"),
    ]
    parts = ['<div class="ak-fact-check">']
    for label, value, value_class, hint in cells:
        parts.append(
            '<div class="ak-fact-check-cell">'
            f'<div class="ak-fact-label">{escape(str(label))}</div>'
            f'<div class="ak-fact-value {value_class}">{escape(str(value))}</div>'
            f'<div class="ak-fact-hint">{escape(str(hint))}</div>'
            '</div>'
        )
    parts.append('</div>')

    warning_labels = {
        "rym_rating_unavailable": "RYM 评分当前不可用",
        "charts_unverified": "榜单成绩尚未核验",
        "track_analysis_evidence_missing": "曲目分析证据不足",
        "analysis_evidence_missing": "缺少可支撑分析的背景、乐评或逐曲证据",
        "source_evidence_missing": "稿件尚未绑定可核验来源",
    }
    review_warnings = items(report.get("review_warnings"))
    banned_hits = items(report_value("banned_pattern_hits", []))
    if review_warnings or banned_hits:
        parts.append('<div class="ak-fact-alerts">')
        for warning in review_warnings:
            warning_text = warning_labels.get(warning, "需要人工复核")
            parts.append(
                '<div class="ak-fact-alert review">'
                '<span class="ak-fact-alert-tag">REVIEW</span>'
                f'<span>{escape(warning_text)} '
                f'<span class="ak-fact-alert-code">[{escape(warning)}]</span></span>'
                '</div>'
            )
        for hit in banned_hits:
            parts.append(
                '<div class="ak-fact-alert fail">'
                '<span class="ak-fact-alert-tag">AI PATTERN</span>'
                f'<span>检测到需改写的 AI 句式 '
                f'<span class="ak-fact-alert-code">[{escape(hit)}]</span></span>'
                '</div>'
            )
        parts.append('</div>')

    blocked = items(report.get("blocked_fragments"))
    missing = items(report.get("missing_required"))
    if blocked or missing:
        parts.append('<div class="ak-terminal-console">')
        if blocked:
            parts.append(f'<div class="ak-terminal-line">BLOCKED::{escape(", ".join(blocked))}</div>')
        if missing:
            parts.append(f'<div class="ak-terminal-line">MISSING::{escape(", ".join(missing))}</div>')
        parts.append('</div>')

    st.markdown("".join(parts), unsafe_allow_html=True)
