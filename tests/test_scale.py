"""色阶与变量集合：AC1 的单元级证据。"""
import json
import os

import pytest

from pkg.scale import scale_of, neutral_scale, build_tokens, annotate, BASE_LEVEL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = json.load(open(os.path.join(ROOT, "spec.json"), encoding="utf-8"))


def test_ac1_total_is_94():
    rows = build_tokens(SPEC)
    assert len(rows) == 94


@pytest.mark.parametrize("key", [b["key"] for b in SPEC["brand"]],
                         ids=[b["key"] for b in SPEC["brand"]])
def test_ac1_brand_each_10(key):
    rows = [r for r in build_tokens(SPEC) if r["group"] == key]
    assert [r["level"] for r in rows] == list(range(1, 11))


def test_ac1_neutral_14():
    rows = [r for r in build_tokens(SPEC) if r["group"] == "neutral"]
    assert [r["level"] for r in rows] == list(range(1, 15))


@pytest.mark.parametrize("key", [s["key"] for s in SPEC["semantic"]],
                         ids=[s["key"] for s in SPEC["semantic"]])
def test_ac1_semantic_each_10(key):
    rows = [r for r in build_tokens(SPEC) if r["group"] == key]
    assert len(rows) == 10


@pytest.mark.parametrize("hx", ["#1F6FEB", "#6B4EFF", "#0E9F6E", "#E8590C",
                                "#16A34A", "#F59E0B", "#DC2626", "#0EA5E9"],
                         ids=["brand", "sec1", "sec2", "accent",
                              "success", "warning", "error", "info"])
def test_ac4_level6_equals_base(hx):
    """AC4：第 6 级必须逐字符等于给定基准色（不做浮点往返）。"""
    s = scale_of(hx)
    assert dict(s)[BASE_LEVEL] == hx


def test_scale_lightness_monotonic():
    for hx in ("#1F6FEB", "#F59E0B", "#0E9F6E"):
        vals = [int(h[1:3], 16) + int(h[3:5], 16) + int(h[5:7], 16)
                for _, h in scale_of(hx)]
        assert vals == sorted(vals, reverse=True), hx


def test_scale_hue_stable():
    """排除彩度 <0.03 的近灰档后，色相极差必须 ≤ 2°。"""
    from pkg.color import hex_to_rgb, rgb_to_oklch
    for hx in ("#1F6FEB", "#F59E0B", "#0EA5E9"):
        hs = [rgb_to_oklch(hex_to_rgb(h))[2]
              for _, h in scale_of(hx)
              if rgb_to_oklch(hex_to_rgb(h))[1] >= 0.03]
        assert max(hs) - min(hs) <= 2.0, hx


def test_neutral_levels_unique():
    vals = [h for _, h in neutral_scale()]
    assert len(set(vals)) == 14


def test_ac2_annotate_four_sets():
    rows = annotate(build_tokens(SPEC))
    for r in rows:
        for k in ("hex", "rgb", "hsl", "cmyk"):
            assert r[k].strip(), (r["name"], k)
