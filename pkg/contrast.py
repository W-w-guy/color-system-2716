"""对比度表：文字色 × 背景色的常用组合。

判定口径（写死为常量，变异测试会改它们）：
  - 正文（body）：不低于 4.5:1
  - 大字号（large，≥18pt 或 ≥14pt 加粗）：不低于 3:1
  - 图形与界面元素（graphic）：不低于 3:1
不达标的组合一律标「禁止」，并给出同族里可用的替代档位。
"""
from __future__ import annotations
from .color import hex_to_rgb, contrast_ratio

THRESHOLD = {"body": 4.5, "large": 3.0, "graphic": 3.0}
FORBIDDEN = "禁止"
PASSED = "通过"

# (用途, 前景 token, 背景 token, 场景说明)
COMBOS = [
    ("body",    "color/neutral/13", "color/neutral/1",  "正文 → 页面主背景"),
    ("body",    "color/neutral/13", "color/neutral/2",  "正文 → 卡片背景"),
    ("body",    "color/neutral/12", "color/neutral/1",  "次要正文 → 页面主背景"),
    ("body",    "color/neutral/12", "color/neutral/2",  "次要正文 → 卡片背景"),
    ("body",    "color/neutral/11", "color/neutral/1",  "说明文字 → 页面主背景"),
    ("body",    "color/neutral/11", "color/neutral/2",  "说明文字 → 卡片背景"),
    ("body",    "color/neutral/10", "color/neutral/1",  "占位提示 → 页面主背景"),
    ("body",    "color/neutral/1",  "color/neutral/13", "正文 → 深色页头"),
    ("body",    "color/neutral/1",  "color/neutral/12", "正文 → 深色卡片"),
    ("body",    "color/neutral/2",  "color/neutral/12", "次要正文 → 深色卡片"),
    ("body",    "color/brand/7",    "color/neutral/1",  "链接文字 → 页面主背景"),
    ("body",    "color/brand/8",    "color/neutral/1",  "链接按下态 → 页面主背景"),
    ("body",    "color/brand/8",    "color/neutral/2",  "链接按下态 → 卡片背景"),
    ("body",    "color/success/7",  "color/neutral/1",  "成功提示文字 → 页面主背景"),
    ("body",    "color/error/7",    "color/neutral/1",  "错误提示文字 → 页面主背景"),
    ("body",    "color/info/7",     "color/neutral/1",  "信息提示文字 → 页面主背景"),
    ("body",    "color/warning/8",  "color/neutral/1",  "警告文字（深档）→ 页面主背景"),
    ("body",    "color/brand-accent/8", "color/neutral/1", "强调文字 → 页面主背景"),
    ("body",    "color/neutral/1",  "color/brand/8",    "反白正文 → 主色深底"),
    ("body",    "color/neutral/1",  "color/error/8",    "反白正文 → 错误深底"),
    ("body",    "color/neutral/1",  "color/success/8",  "反白正文 → 成功深底"),
    ("body",    "color/neutral/1",  "color/brand-secondary-1/8", "反白正文 → 辅助色 1 深底"),
    ("body",    "color/neutral/13", "color/neutral/3",  "正文 → 斑马纹浅底"),
    ("body",    "color/neutral/13", "color/neutral/4",  "正文 → 选中行底色"),
    ("large",   "color/brand/6",    "color/neutral/1",  "一级标题 → 页面主背景"),
    ("large",   "color/neutral/13", "color/neutral/1",  "二级标题 → 页面主背景"),
    ("large",   "color/neutral/9",  "color/neutral/1",  "辅助大标题 → 页面主背景"),
    ("large",   "color/neutral/1",  "color/brand/7",    "反白大标题 → 主色底色"),
    ("large",   "color/neutral/2",  "color/neutral/10", "反白大标题 → 中性深底"),
    ("large",   "color/warning/6",  "color/neutral/1",  "警示大标题 → 页面主背景"),
    ("large",   "color/error/6",    "color/neutral/1",  "错误大标题 → 页面主背景"),
    ("graphic", "color/brand/6",    "color/neutral/1",  "主按钮填充 → 页面主背景"),
    ("graphic", "color/brand/6",    "color/neutral/2",  "主按钮填充 → 卡片背景"),
    ("graphic", "color/success/6",  "color/neutral/1",  "成功图标 → 页面主背景"),
    ("graphic", "color/error/6",    "color/neutral/1",  "错误图标 → 页面主背景"),
    ("graphic", "color/info/6",     "color/neutral/1",  "信息图标 → 页面主背景"),
    ("graphic", "color/warning/6",  "color/neutral/1",  "警告图标 → 页面主背景"),
    ("graphic", "color/brand-accent/6", "color/neutral/1", "强调图标 → 页面主背景"),
    ("graphic", "color/neutral/4",  "color/neutral/1",  "分隔线与边框 → 页面主背景"),
    ("graphic", "color/neutral/5",  "color/neutral/1",  "输入框边框 → 页面主背景"),
    ("graphic", "color/neutral/13", "color/neutral/3",  "深色描边 → 浅色块"),
    ("graphic", "color/brand/6",    "color/neutral/13", "主色图标 → 深色底"),
    ("body",    "color/neutral/9",  "color/neutral/1",  "弱化文字 → 页面主背景"),
]


def build(index):
    """index: {token_name: hex}。返回对比度表行。"""
    rows = []
    for i, (usage, fg, bg, scene) in enumerate(COMBOS, 1):
        fh, bh = index[fg], index[bg]
        ratio = contrast_ratio(hex_to_rgb(fh), hex_to_rgb(bh))
        thr = THRESHOLD[usage]
        ok = ratio >= thr
        rows.append({
            "id": "C%02d" % i,
            "usage": usage,
            "fg_token": fg, "fg_hex": fh,
            "bg_token": bg, "bg_hex": bh,
            "ratio": round(ratio, 2),
            "threshold": thr,
            "verdict": PASSED if ok else FORBIDDEN,
            "scene": scene,
            "suggestion": "" if ok else suggest(index, usage, fg, bh, thr),
        })
    return rows


def suggest(index, usage, fg, bg_hex, thr):
    """同族里换一档：往深/往浅找第一个达标的档位。"""
    parts = fg.split("/")
    family, level = "/".join(parts[:-1]), int(parts[-1])
    base_ratio = contrast_ratio(hex_to_rgb(index[fg]), hex_to_rgb(bg_hex))
    upward = base_ratio < 1.0  # 背景比前景亮 -> 应该往前景更深的档走
    order = list(range(level + 1, 15)) if not upward else list(range(level - 1, 0, -1))
    for lv in order:
        cand = "%s/%d" % (family, lv)
        if cand not in index:
            continue
        r = contrast_ratio(hex_to_rgb(index[cand]), hex_to_rgb(bg_hex))
        if r >= thr:
            return "改用 %s（%.2f:1）" % (cand, r)
    return "同族无可用档位，请更换背景色"
