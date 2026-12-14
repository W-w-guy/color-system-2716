"""导出四种形态：Figma 变量集合 JSON、Tokens Studio tokens.json、
色值表 CSV/XLSX 的行模型、印刷专色参考。

Figma 变量集合名必须叫 color（工单要求），变量名形如 color/brand/6。
"""
from __future__ import annotations
import json
from .color import hex_to_rgb, rgb_to_oklch
from .deltae import srgb_to_lab

COLLECTION = "color"
SPOT_TOLERANCE_DE00 = 2.0


def _rgba(hx):
    r, g, b = hex_to_rgb(hx)
    return {"r": round(r / 255.0, 6), "g": round(g / 255.0, 6),
            "b": round(b / 255.0, 6), "a": 1.0}


def figma_variables(rows):
    """Figma Variables 导入载荷：集合名 color，逐变量带 COLOR 值。"""
    vs = []
    for r in rows:
        vs.append({
            "name": r["name"],
            "resolvedType": "COLOR",
            "description": "%s 第 %d 级" % (r["label"], r["level"]),
            "valuesByMode": {"default": _rgba(r["hex"])},
            "codeSyntax": {"WEB": "var(--%s)" % r["name"].replace("/", "-")},
        })
    return {
        "collection": COLLECTION,
        "modes": [{"modeId": "default", "name": "Default"}],
        "variableCount": len(vs),
        "variables": vs,
    }


def tokens_studio(rows):
    """Tokens Studio / Style Dictionary 可读的嵌套格式。"""
    root = {"color": {}}
    for r in rows:
        node = root["color"]
        parts = r["name"].split("/")[1:]
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = {"value": r["hex"], "type": "color",
                           "$description": "%s 第 %d 级" % (r["label"], r["level"])}
    return root


def spot_ref(r):
    """印刷专色参考代号：同族同一档位数一致的内部编号，打样时以本表 Lab 为准。"""
    fam = {"brand": "BR", "brand-secondary-1": "B2", "brand-secondary-2": "B3",
           "brand-accent": "AC", "neutral": "NE", "success": "SU", "warning": "WA",
           "error": "ER", "info": "IN"}[r["group"]]
    return "SP-%s-%02d" % (fam, r["level"])


def lab_of_hex(hx):
    return srgb_to_lab(hex_to_rgb(hx))


def color_table_rows(rows):
    """色值表：每条一行，四套数值 + 专色参考 + Lab。"""
    out = []
    for r in rows:
        lab = lab_of_hex(r["hex"])
        L, C, h = rgb_to_oklch(hex_to_rgb(r["hex"]))
        out.append({
            "变量名": r["name"],
            "族": r["family"],
            "分组": r["label"],
            "级": r["level"],
            "HEX": r["hex"],
            "RGB": r["rgb"],
            "HSL": r["hsl"],
            "CMYK": r["cmyk_quad"],
            "专色参考": spot_ref(r),
            "Lab": "%.2f,%.2f,%.2f" % lab,
            "OKLCH": "%.4f %.4f %.1f" % (L, C, h),
            "基准色": "是" if r["is_base"] else "",
        })
    return out


def usage_ratio():
    """版面面积建议比例（百分比，合计 100）。"""
    return [
        {"类别": "中性色（背景、分割线、边框）", "比例": 62, "说明": "大面积承载，保证阅读舒适"},
        {"类别": "中性色（正文与标题文字）", "比例": 14, "说明": "文字本身也计入中性色"},
        {"类别": "品牌主色 color/brand/*", "比例": 12, "说明": "主按钮、导航选中、关键数据"},
        {"类别": "语义色 color/{success,warning,error,info}/*", "比例": 7, "说明": "仅状态提示，不做装饰"},
        {"类别": "辅助色 color/brand-secondary-*/*", "比例": 4, "说明": "图表系列、次级强调"},
        {"类别": "强调色 color/brand-accent/*", "比例": 1, "说明": "单个 CTA 或提醒标记，硬上限"},
    ]


def dump_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
