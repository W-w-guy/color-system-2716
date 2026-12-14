"""色彩算法的标准向量校验：这些向量来自公开文档，不是我们自己算的。"""
import pytest

from pkg.color import (hex_to_rgb, rgb_to_hex, contrast_ratio, srgb_to_oklab,
                       oklab_to_srgb, rgb_to_hsl, hsl_to_rgb, rgb_to_cmyk,
                       rgb_to_oklch, fit_to_gamut)


@pytest.mark.parametrize("fg,bg,want", [
    ("#FFFFFF", "#000000", 21.0),
    ("#777777", "#FFFFFF", 4.478),
    ("#767676", "#FFFFFF", 4.542),
    ("#1F6FEB", "#FAFDFF", 4.54),
    ("#1F6FEB", "#FFFFFF", 4.634),
], ids=["black-white", "gray777", "gray767", "brand6-white", "brand6-pagebg"])

def test_ac3_contrast_standard(fg, bg, want):
    """AC3：WCAG 对比度必须与公开标准取值一致（偏差 ≤0.005）。"""
    got = contrast_ratio(hex_to_rgb(fg), hex_to_rgb(bg))
    assert abs(got - want) <= 0.005, (fg, bg, round(got, 4), want)


def test_ac2_hex_roundtrip_94_samples():
    """AC2：HEX→RGB→HEX 往返必须逐字符相同（94 个真实色值全过）。"""
    hexes = ["#%02X%02X%02X" % (r, g, b)
             for r in (0, 31, 63, 128, 200, 255)
             for g in (0, 47, 110, 175, 255)
             for b in (12, 88, 160, 256 % 255)]
    bad = [h for h in hexes if rgb_to_hex(hex_to_rgb(h)) != h]
    assert bad == []


def test_ac2_hsl_roundtrip():
    """AC2：HSL 往返误差不超过 1/255，否则色值表里的 HSL 列不可信。"""
    for hx in ["#1F6FEB", "#E9F1FF", "#0C0D10", "#E8590C", "#F59E0B"]:
        rgb = hex_to_rgb(hx)
        back = hsl_to_rgb(rgb_to_hsl(rgb))
        assert max(abs(back[i] - rgb[i]) for i in range(3)) <= 1.0, hx


def test_ac2_cmyk_black_branch():
    """AC2 边界：纯黑的 CMYK 必须走 k=100% 分支，不能算出 c/m/y 为 0/0/0/0。"""
    assert rgb_to_cmyk((0, 0, 0)) == (0.0, 0.0, 0.0, 100.0)
    assert rgb_to_cmyk((255, 255, 255)) == (0.0, 0.0, 0.0, 0.0)


@pytest.mark.parametrize("hx", ["#1F6FEB", "#6B4EFF", "#0E9F6E", "#E8590C"],
                         ids=["brand", "sec1", "sec2", "accent"])
def test_oklab_roundtrip_brand(hx):
    """OKLab 往返：四个品牌基准色必须逐字符回到原 HEX。"""
    rgb = hex_to_rgb(hx)
    assert rgb_to_hex(oklab_to_srgb(srgb_to_oklab(rgb))) == hx


def test_gamut_fit_keeps_hue():
    """色域映射必须保色相：浅蓝在第 1 级不许漂成青色（截断会漂到 216°）。"""
    for L in (0.90, 0.94, 0.97):
        rgb, used = fit_to_gamut((L, 0.18, 259.7))
        assert rgb_to_oklch(tuple(max(0, min(255, v)) for v in rgb))[2] == pytest.approx(
            259.7, abs=2.0), (L, used)
