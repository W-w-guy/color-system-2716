"""色彩基础：sRGB <-> OKLab/OKLCH、HSL、CMYK、WCAG 相对亮度与对比度。

零第三方依赖。所有换算按公开公式实现，并在 checks 里用标准测试向量自校验。
"""
from __future__ import annotations
import math

__all__ = ["hex_to_rgb", "rgb_to_hex", "srgb_to_oklab", "oklab_to_srgb",
           "oklch_to_rgb", "rgb_to_oklch", "rgb_to_hsl", "hsl_to_rgb",
           "rgb_to_cmyk", "rel_luminance", "contrast_ratio", "hex_of", "clamp01",
           "oklab_of_hex", "blend_white_black"]


def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def hex_to_rgb(h: str):
    s = h.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError("bad hex: %r" % h)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def rgb_to_hex(rgb) -> str:
    r, g, b = [max(0, min(255, int(round(c)))) for c in rgb]
    return "#%02X%02X%02X" % (r, g, b)


def _srgb_to_linear(c: float) -> float:
    c = clamp01(c)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    """★ 不做 clamp：色域检测必须看到越界值（0..1 之外）。

    截断会让 out-of-gamut 的颜色变成「看起来合法」，色域映射就失效了——
    实测表现为浅蓝第 1 级被截成青色（色相从 259.7 漂到 216.5）。
    真正的截断只发生在 rgb_to_hex()，那里统一按 0..255 取整。
    """
    if c <= 0.0031308:
        return c * 12.92
    return 1.055 * (c ** (1 / 2.4)) - 0.055


def srgb_to_oklab(rgb):
    """rgb 为 0..255 整数三元组；返回 OKLab (L, a, b)，L 在 0..1。"""
    r, g, b = [_srgb_to_linear(v / 255.0) for v in rgb]
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = [math.copysign(abs(v) ** (1.0 / 3.0), v) for v in (l, m, s)]
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return (L, A, B)


def oklab_to_srgb(lab):
    L, A, B = lab
    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return tuple(_linear_to_srgb(v) * 255.0 for v in (r, g, b))


def rgb_to_oklch(rgb):
    L, A, B = srgb_to_oklab(rgb)
    C = math.hypot(A, B)
    h = math.degrees(math.atan2(B, A)) % 360.0
    return (L, C, h)


def oklch_to_rgb(lch):
    L, C, h = lch
    rad = math.radians(h)
    return oklab_to_srgb((L, C * math.cos(rad), C * math.sin(rad)))


def rgb_to_hsl(rgb):
    r, g, b = [clamp01(v / 255.0) for v in rgb]
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2.0
    if mx == mn:
        return (0.0, 0.0, l * 100.0)
    d = mx - mn
    s = d / (2.0 - mx - mn) if l > 0.5 else d / (mx + mn)
    if mx == r:
        h = ((g - b) / d) % 6.0
    elif mx == g:
        h = (b - r) / d + 2.0
    else:
        h = (r - g) / d + 4.0
    return (h * 60.0, s * 100.0, l * 100.0)


def hsl_to_rgb(hsl):
    h, s, l = hsl[0] % 360.0, hsl[1] / 100.0, hsl[2] / 100.0
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = l - c / 2
    seg = int(h // 60) % 6
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][seg]
    return ((r + m) * 255.0, (g + m) * 255.0, (b + m) * 255.0)


def rgb_to_cmyk(rgb):
    r, g, b = [clamp01(v / 255.0) for v in rgb]
    k = 1.0 - max(r, g, b)
    if k >= 1.0:
        return (0.0, 0.0, 0.0, 100.0)
    c = (1 - r - k) / (1 - k)
    m = (1 - g - k) / (1 - k)
    y = (1 - b - k) / (1 - k)
    return (c * 100.0, m * 100.0, y * 100.0, k * 100.0)


def rel_luminance(rgb) -> float:
    r, g, b = [_srgb_to_linear(v / 255.0) for v in rgb]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb1, rgb2) -> float:
    a, b = rel_luminance(rgb1), rel_luminance(rgb2)
    hi, lo = (a, b) if a >= b else (b, a)
    return (hi + 0.05) / (lo + 0.05)


def hex_of(rgb) -> str:
    return rgb_to_hex(rgb)


def oklab_of_hex(h: str):
    return srgb_to_oklab(hex_to_rgb(h))


def blend_white_black(base_lch, t: float, dark: bool):
    """在 OKLCH 空间里按目标亮度插值，返回 rgb。

    dark=False 时往白靠（t=0 为纯白，t=1 为基准色），
    dark=True  时往黑靠（t=0 为基准色，t=1 为纯黑）。
    """
    L, C, h = base_lch
    if dark:
        L2 = L * (1.0 - t) + 0.0 * t
        C2 = C * (1.0 - t)
    else:
        L2 = 1.0 * (1.0 - t) + L * t
        C2 = C * t
    return oklch_to_rgb((L2, C2, h))


def _in_gamut(rgb, eps=0.5):
    return all(-eps <= v <= 255.0 + eps for v in rgb)


def fit_to_gamut(lch):
    """OKLCH -> sRGB，若越界则二分降低彩度直到落在色域内。

    直接把越界通道截断会改变色相（浅蓝会漂成青），所以必须按彩度收缩，
    这是 sRGB 色域映射的标准做法。返回 (rgb, 实际使用的彩度)。
    """
    L, C, h = lch
    rgb = oklch_to_rgb((L, C, h))
    if _in_gamut(rgb):
        return rgb, C
    lo, hi = 0.0, C
    best = oklch_to_rgb((L, 0.0, h))
    for _ in range(40):
        mid = (lo + hi) / 2.0
        cand = oklch_to_rgb((L, mid, h))
        if _in_gamut(cand):
            best, lo = cand, mid
        else:
            hi = mid
    return best, lo


def oklch_to_hex(lch):
    rgb, used = fit_to_gamut(lch)
    return rgb_to_hex(rgb), used
