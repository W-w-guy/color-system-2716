"""对比度表：AC3 的单元级证据。"""
import json
import os

import pytest

from pkg.scale import build_tokens, annotate
from pkg.contrast import build, COMBOS, THRESHOLD, PASSED, FORBIDDEN
from pkg.color import hex_to_rgb, contrast_ratio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _rows():
    spec = json.load(open(os.path.join(ROOT, "spec.json"), encoding="utf-8"))
    rows = annotate(build_tokens(spec))
    return build({r["name"]: r["hex"] for r in rows})


def test_ac3_at_least_30():
    assert len(_rows()) >= 30
    assert len(COMBOS) >= 30


def test_ac3_thresholds_are_locked():
    """阈值写死在这里：正文 4.5、大字号与图形 3.0。改阈值这条会红。"""
    assert THRESHOLD["body"] == 4.5
    assert THRESHOLD["large"] == 3.0
    assert THRESHOLD["graphic"] == 3.0


def test_ac3_body_all_pass_or_forbidden():
    bad = [r["id"] for r in _rows() if r["usage"] == "body"
           and not (r["ratio"] >= 4.5 or r["verdict"] == FORBIDDEN)]
    assert bad == []


def test_ac3_large_graphic_all_pass_or_forbidden():
    bad = [r["id"] for r in _rows() if r["usage"] in ("large", "graphic")
           and not (r["ratio"] >= 3.0 or r["verdict"] == FORBIDDEN)]
    assert bad == []


def test_ac3_verdict_derived_not_hardcoded():
    for r in _rows():
        thr = 4.5 if r["usage"] == "body" else 3.0
        assert r["verdict"] == (FORBIDDEN if r["ratio"] < thr else PASSED), r["id"]


def test_ac3_ratio_recomputed_matches():
    for r in _rows():
        got = contrast_ratio(hex_to_rgb(r["fg_hex"]), hex_to_rgb(r["bg_hex"]))
        assert abs(round(got, 2) - r["ratio"]) <= 0.005, r["id"]


def test_ac3_forbidden_has_suggestion():
    for r in _rows():
        if r["verdict"] == FORBIDDEN:
            assert r["suggestion"].strip(), r["id"]


def test_ac3_forbidden_set_is_exactly_six():
    """★ 硬编码期望：禁止组合恰好这 6 组。放宽阈值会让这个集合变小，当场变红。"""
    ids = sorted(r["id"] for r in _rows() if r["verdict"] == FORBIDDEN)
    assert ids == ["C16", "C30", "C36", "C37", "C39", "C40"], ids


def test_ac3_tokens_defined():
    spec = json.load(open(os.path.join(ROOT, "spec.json"), encoding="utf-8"))
    names = {r["name"] for r in build_tokens(spec)}
    for r in _rows():
        assert r["fg_token"] in names
        assert r["bg_token"] in names
