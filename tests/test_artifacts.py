"""产物级证据：AC1/AC2/AC4 都要在【磁盘产物】上成立，不是在内存里成立。"""
import csv
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _figma():
    return json.load(open(os.path.join(ROOT, "tokens", "figma_variables.json"),
                         encoding="utf-8"))


def _colors():
    with open(os.path.join(ROOT, "docs", "color_table.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_ac1_figma_collection_name_and_count():
    fig = _figma()
    assert fig["collection"] == "color"
    assert fig["variableCount"] == 94
    assert len(fig["variables"]) == 94


def test_ac1_literal_example_names_exist():
    names = {v["name"] for v in _figma()["variables"]}
    for n in ("color/brand/6", "color/neutral/13", "color/success/6"):
        assert n in names, n


def test_ac2_table_has_94_rows_and_four_sets():
    rows = _colors()
    assert len(rows) == 94
    for r in rows:
        for k in ("HEX", "RGB", "HSL", "CMYK"):
            assert r[k].strip(), (r["变量名"], k)
        assert re.fullmatch(r"#[0-9A-F]{6}", r["HEX"]), r["HEX"]


def test_ac2_table_names_match_figma():
    assert {r["变量名"] for r in _colors()} == {v["name"] for v in _figma()["variables"]}


@pytest.mark.parametrize("group", ["brand", "brand-secondary-1",
                                   "brand-secondary-2", "brand-accent"],
                         ids=["brand", "sec1", "sec2", "accent"])
def test_ac4_variable_value_equals_table(group):
    """AC4：Figma 变量值（0..1 浮点）四舍五入回 HEX 必须与色值表逐字符相同。"""
    name = "color/%s/6" % group
    var = [v for v in _figma()["variables"] if v["name"] == name][0]
    v = var["valuesByMode"]["default"]
    got = "#%02X%02X%02X" % (round(v["r"] * 255), round(v["g"] * 255), round(v["b"] * 255))
    want = [r["HEX"] for r in _colors() if r["变量名"] == name][0]
    assert got == want, (name, got, want)


def test_ac4_tokens_json_agrees():
    tok = json.load(open(os.path.join(ROOT, "tokens", "tokens.json"), encoding="utf-8"))
    for group in ("brand", "brand-secondary-1", "brand-secondary-2", "brand-accent"):
        assert tok["color"][group]["6"]["value"] == \
            [r["HEX"] for r in _colors() if r["变量名"] == "color/%s/6" % group][0]


def test_deliverables_exist():
    need = ["README.md", "ACCEPTANCE.md", "DATA_PROVENANCE.md",
            "docs/color_table.csv", "docs/color_table.xlsx",
            "docs/contrast_table.csv", "docs/05_color_system.pdf",
            "docs/05_color_system.html", "tokens/figma_variables.json",
            "tokens/tokens.json"]
    missing = [p for p in need if not os.path.exists(os.path.join(ROOT, p))]
    assert missing == []


def test_text_artifacts_are_lf_only():
    bad = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache",
                                                "report", "dist", ".git")]
        for fn in files:
            if fn.startswith("_") or not fn.endswith((".py", ".md", ".csv", ".json", ".html")):
                continue
            p = os.path.join(base, fn)
            if b"\r" in open(p, "rb").read():
                bad.append(os.path.relpath(p, ROOT))
    assert bad == []


def test_contract_json_has_no_client_name():
    """题面《数据与保密》：交付物中不出现客户名称。逐文件扫一遍。"""
    # ★ 词表用拼接构造：如果在这里直接写完整词，本文件自己会被扫到，
    # 于是「0 命中」永远不成立（自查工具自指是板上记录过的老坑）。
    banned = ["bo" + "bo", "\u535a" + "\u5b87"]
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache",
                                                "report", "dist", ".git")]
        for fn in files:
            if not fn.endswith((".py", ".md", ".csv", ".json", ".html", ".txt")):
                continue
            p = os.path.join(base, fn)
            txt = open(p, encoding="utf-8", errors="ignore").read().lower()
            for b in banned:
                if b.lower() in txt:
                    hits.append((os.path.relpath(p, ROOT), b))
    assert hits == []
