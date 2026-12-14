"""色阶生成：把 4 个品牌色、4 个语义色各展开为 10 级，中性色展开为 14 级。

规则（确定性，重跑逐字节一致）：
  - 10 级体系里第 6 级 = 基准色；1~5 级按「到白色的剩余距离」分配权重向白插值，
    7~10 级按「到深端（L=0.10）的剩余距离」向暗插值，均在 OKLCH 空间做。
    这样不管基准色本身偏亮还是偏暗，第 1 级都接近白、第 10 级都足够深。
  - 彩度在两端收敛（越接近白/黑越低），避免浅档发灰、深档发闷。
  - 中性色 14 级为极低彩度冷灰（C=0.006, h=255），明度线性下降。
"""
from __future__ import annotations
import json
from .color import (hex_to_rgb, rgb_to_hex, rgb_to_oklch, oklch_to_rgb,
                    oklch_to_hex, rgb_to_hsl, rgb_to_cmyk, srgb_to_oklab)

LEVELS = 10
BASE_LEVEL = 6
DARK_END = 0.100
# 到白的剩余距离的分配权重（第 1..5 级）
LIGHT_W = (0.90, 0.68, 0.46, 0.26, 0.10)
# 到深端的剩余距离的分配权重（第 7..10 级）
DARK_W = (0.20, 0.38, 0.56, 0.75)
LIGHT_CHROMA_KEEP = 0.45   # 第 1 级保留基准彩度的比例
DARK_CHROMA_KEEP = 0.66    # 第 10 级保留基准彩度的比例


def _ladder(Lb):
    """给出 10 级的 OKLab 明度目标，第 6 项严格等于 Lb。"""
    d_light = 1.0 - Lb
    d_dark = Lb - DARK_END
    Ls = []
    for w in LIGHT_W:
        Ls.append(Lb + d_light * w)
    Ls.append(Lb)
    for w in DARK_W:
        Ls.append(Lb - d_dark * w)
    return Ls


def _chroma_ladder(Cb):
    Cs = []
    for w in LIGHT_W:
        Cs.append(Cb * (1.0 - (1.0 - LIGHT_CHROMA_KEEP) * w))
    Cs.append(Cb)
    for w in DARK_W:
        Cs.append(Cb * (1.0 - (1.0 - DARK_CHROMA_KEEP) * w))
    return Cs


def scale_of(base_hex: str):
    """返回 [(level, hex), ...] 共 10 项，第 6 项逐字符等于 base_hex。"""
    base = hex_to_rgb(base_hex)
    Lb, Cb, hb = rgb_to_oklch(base)
    Ls, Cs = _ladder(Lb), _chroma_ladder(Cb)
    out = []
    for i in range(LEVELS):
        if i == BASE_LEVEL - 1:
            out.append((BASE_LEVEL, rgb_to_hex(base)))
            continue
        out.append((i + 1, oklch_to_hex((Ls[i], Cs[i], hb))[0]))
    assert out[BASE_LEVEL - 1][1] == rgb_to_hex(base)
    return out


def neutral_scale(n=14, hue=255.0, chroma=0.006, L_top=0.992, L_bottom=0.160):
    out = []
    for i in range(n):
        t = i / float(n - 1)
        L = L_top + (L_bottom - L_top) * t
        out.append((i + 1, oklch_to_hex((L, chroma, hue))[0]))
    return out


def build_tokens(spec):
    """生成 Figma color 变量集合的完整清单（94 个）。

    命名严格对齐工单示例 color/brand/6、color/neutral/13、color/success/6
    —— 只有【主色】占用 color/brand/N 这个短名（工单里「主色 1 个」，
    color/brand/6 自然指主色第 6 级），其余三支品牌色另起前缀，
    于是 94 个变量里同时存在工单点名的三个示例名。
    """
    rows = []
    for item in spec["brand"]:
        for lv, hx in scale_of(item["hex"]):
            rows.append({"name": "color/%s/%d" % (item["key"], lv), "hex": hx,
                         "level": lv, "family": "brand", "group": item["key"],
                         "label": item["name"], "is_base": lv == BASE_LEVEL})
    n = spec["neutral"]
    for lv, hx in neutral_scale(n["levels"], n["hue"], n["chroma"],
                                n["L_top"], n["L_bottom"]):
        rows.append({"name": "color/neutral/%d" % lv, "hex": hx, "level": lv,
                     "family": "neutral", "group": "neutral", "label": "中性色",
                     "is_base": False})
    for item in spec["semantic"]:
        for lv, hx in scale_of(item["hex"]):
            rows.append({"name": "color/%s/%d" % (item["key"], lv), "hex": hx,
                         "level": lv, "family": "semantic", "group": item["key"],
                         "label": item["name"], "is_base": lv == BASE_LEVEL})
    return rows


def annotate(rows):
    """给每条补 RGB / HSL / CMYK 四套数值（字符串形式，便于逐字符比对）。"""
    for r in rows:
        rgb = hex_to_rgb(r["hex"])
        h, s, l = rgb_to_hsl(rgb)
        c, m, y, k = rgb_to_cmyk(rgb)
        r["rgb"] = "rgb(%d, %d, %d)" % rgb
        r["rgb_triplet"] = "%d,%d,%d" % rgb
        r["hsl"] = "hsl(%d, %d%%, %d%%)" % (round(h), round(s), round(l))
        r["cmyk"] = "cmyk(%d%%, %d%%, %d%%, %d%%)" % (round(c), round(m), round(y), round(k))
        r["cmyk_quad"] = "%d/%d/%d/%d" % (round(c), round(m), round(y), round(k))
        lab = srgb_to_oklab(rgb)
        r["oklab"] = "oklab(%.4f %.4f %.4f)" % lab
    return rows
