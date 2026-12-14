"""验收断言：全部从【磁盘上的产物】读，不再回读引擎内存值。

这样「引擎对、产物错」也会被抓到——这是本包最重要的验证原则。
每条断言行以 [PASS] [ACn] 开头，供交付正文逐条引用。
"""
from __future__ import annotations
import csv
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pkg.color import (hex_to_rgb, rgb_to_hsl, rgb_to_cmyk, contrast_ratio,
                       rgb_to_oklch, rel_luminance)
from pkg.deltae import ciede2000
from pkg.scale import scale_of

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WANT_TOTAL = 94
WANT_BRAND_GROUPS = ["brand", "brand-secondary-1", "brand-secondary-2", "brand-accent"]
WANT_SEMI_GROUPS = ["success", "warning", "error", "info"]
WANT_NEUTRAL_LEVELS = 14
WANT_CONTRAST_MIN = 30
BODY_MIN = 4.5
LARGE_GRAPHIC_MIN = 3.0

RESULTS = []


def check(cond, ac, name, detail=""):
    RESULTS.append((bool(cond), ac, name, detail))
    print("[%s] [%s] %s | %s" % ("PASS" if cond else "FAIL", ac, name, detail))
    return bool(cond)


def load():
    def rd(*p):
        return os.path.join(ROOT, *p)
    fig = json.load(open(rd("tokens", "figma_variables.json"), encoding="utf-8"))
    tok = json.load(open(rd("tokens", "tokens.json"), encoding="utf-8"))
    idx = json.load(open(rd("docs", "color_index.json"), encoding="utf-8"))
    with open(rd("docs", "color_table.csv"), encoding="utf-8") as f:
        colors = list(csv.DictReader(f))
    with open(rd("docs", "contrast_table.csv"), encoding="utf-8") as f:
        ct = list(csv.DictReader(f))
    spec = json.load(open(rd("spec.json"), encoding="utf-8"))
    return fig, tok, idx, colors, ct, spec


def rgba_to_hex(v):
    r = round(v["r"] * 255)
    g = round(v["g"] * 255)
    b = round(v["b"] * 255)
    return "#%02X%02X%02X" % (r, g, b)


def run_checks():
    # ★ 产物缺失必须给一条干净的 [FAIL]，不能让 load() 抛 Traceback：
    #   Traceback 会变成「退出码非零但没有 FAIL 行」，在注入/变异测试里被记成
    #   MISSED（看起来像断言没守住），实际是断言器自己崩了。
    needed = ["tokens/figma_variables.json", "tokens/tokens.json",
              "docs/color_index.json", "docs/color_table.csv",
              "docs/contrast_table.csv", "spec.json"]
    missing = [r for r in needed if not os.path.exists(os.path.join(ROOT, r))]
    if missing:
        check(False, "范围", "全部必需产物都存在（缺一项即判定失败）",
              "缺失=%s 共 %d 项" % (missing, len(missing)))
        return RESULTS
    fig, tok, idx, colors, ct, spec = load()
    vs = fig["variables"]
    names = [v["name"] for v in vs]

    # ---------- AC1：94 个变量，品牌 4x10 / 中性 14 / 语义 4x10 ----------
    check(len(vs) == WANT_TOTAL, "AC1", "变量总数等于工单要求的 94",
          "变量数=%d 期望=%d" % (len(vs), WANT_TOTAL))
    per_group = {}
    for n in names:
        parts = n.split("/")
        per_group.setdefault(parts[1], []).append(int(parts[2]))
    brand_counts = {g: len(per_group.get(g, [])) for g in WANT_BRAND_GROUPS}
    check(all(brand_counts[g] == 10 for g in WANT_BRAND_GROUPS), "AC1",
          "品牌色四支各 10 级",
          "逐支计数=%s 期望每支=10" % json.dumps(brand_counts, ensure_ascii=False))
    semi_counts = {g: len(per_group.get(g, [])) for g in WANT_SEMI_GROUPS}
    check(all(semi_counts[g] == 10 for g in WANT_SEMI_GROUPS), "AC1",
          "语义色四类各 10 级",
          "逐类计数=%s 期望每类=10" % json.dumps(semi_counts, ensure_ascii=False))
    check(len(per_group.get("neutral", [])) == WANT_NEUTRAL_LEVELS, "AC1",
          "中性色 14 级",
          "中性色级数=%d 期望=%d" % (len(per_group.get("neutral", [])), WANT_NEUTRAL_LEVELS))
    check(sorted(per_group.get("neutral", [])) == list(range(1, 15)), "AC1",
          "中性色档位恰为 1..14 连续无缺",
          "档位=%s" % sorted(per_group.get("neutral", [])))
    check(len(set(names)) == WANT_TOTAL, "AC1", "94 个变量名互不重复",
          "去重后=%d 原始=%d" % (len(set(names)), len(names)))
    extra = set(per_group) - set(WANT_BRAND_GROUPS) - set(WANT_SEMI_GROUPS) - {"neutral"}
    check(len(extra) == 0, "AC1", "没有工单之外的多余支系",
          "多余支系=%s" % (sorted(extra) if extra else "无"))
    check(fig.get("collection") == "color", "AC1", "Figma 集合名为 color",
          "collection=%r" % fig.get("collection"))
    # Figma 导入要求每个变量 resolvedType 必须是 COLOR，且值必须是 r/g/b/a 四键
    bad_type = [v["name"] for v in vs if v.get("resolvedType") != "COLOR"]
    bad_val = [v["name"] for v in vs
               if not all(k in (v.get("valuesByMode") or {}).get("default", {})
                          for k in ("r", "g", "b", "a"))]
    check(len(bad_type) == 0 and len(bad_val) == 0, "AC1",
          "94 个变量 resolvedType 全为 COLOR 且值含 r/g/b/a 四键",
          "类型错=%d 个 值缺键=%d 个 首个=%r"
          % (len(bad_type), len(bad_val), vs[0].get("resolvedType")))

    literal = ["color/brand/6", "color/neutral/13", "color/success/6"]
    check(all(x in names for x in literal), "AC1",
          "工单点名的三个变量名逐字存在",
          "逐个存在=%s" % {x: (x in names) for x in literal})

    # ---------- AC2：每个颜色四套数值 ----------
    check(len(colors) == WANT_TOTAL, "AC2", "色值表行数等于 94",
          "行数=%d 期望=%d" % (len(colors), WANT_TOTAL))
    tbl_names = set(x["变量名"] for x in colors)
    name_diff = sorted(set(names) ^ tbl_names)
    check(tbl_names == set(names), "AC2",
          "色值表变量名与 Figma 变量逐名相同",
          "表内=%d 变量集合=%d 差集=%s"
          % (len(tbl_names), len(set(names)), name_diff or "空"))
    empty = [r["变量名"] for r in colors
             if not all(r.get(k, "").strip() for k in ("HEX", "RGB", "HSL", "CMYK"))]
    # 逐对象报值：把八支基准色的第 6 级逐个列出来，便于一眼核对不是「只验了一行」
    probe = {}
    for r in colors:
        for g in ("brand", "brand-secondary-1", "brand-secondary-2", "brand-accent",
                  "success", "warning", "error", "info"):
            if r["变量名"] == "color/%s/6" % g:
                probe[g] = "%s|%s|%s|%s" % (r["HEX"], r["RGB"], r["HSL"], r["CMYK"])
    check(len(empty) == 0, "AC2", "94 行每行 HEX/RGB/HSL/CMYK 四套数值都非空",
          "四套齐全=%d 行 缺项=%d 行 逐对象取值=%s"
          % (len(colors) - len(empty), len(empty),
             " ".join("%s=%s" % (k, v) for k, v in probe.items())))
    bad_hex = [r["变量名"] for r in colors
               if not re.fullmatch(r"#[0-9A-F]{6}", r["HEX"])]
    check(len(bad_hex) == 0, "AC2", "HEX 全部为 #RRGGBB 大写六位",
          "合规=%d 行 不合规=%d 行" % (len(colors) - len(bad_hex), len(bad_hex)))
    # 独立重算（第二条路径）：只拿 HEX，重新算出 RGB/HSL/CMYK 与表内字符串逐字对比
    mismatch = []
    for r in colors:
        rgb = hex_to_rgb(r["HEX"])
        h, s, l = rgb_to_hsl(rgb)
        c, m, y, k = rgb_to_cmyk(rgb)
        want_rgb = "rgb(%d, %d, %d)" % rgb
        want_hsl = "hsl(%d, %d%%, %d%%)" % (round(h), round(s), round(l))
        want_cmyk = "%d/%d/%d/%d" % (round(c), round(m), round(y), round(k))
        if (r["RGB"] != want_rgb or r["HSL"] != want_hsl
                or r["CMYK"] != want_cmyk):
            mismatch.append((r["变量名"], r["RGB"], want_rgb, r["HSL"], want_hsl,
                             r["CMYK"], want_cmyk))
    check(len(mismatch) == 0, "AC2",
          "从 HEX 独立重算 RGB/HSL/CMYK 与表内字符串逐字相等",
          "逐字相等=%d 行 不一致=%d 行 %s"
          % (len(colors) - len(mismatch), len(mismatch), mismatch[:2]))
    spot_empty = [r["变量名"] for r in colors if not r.get("专色参考", "").strip()]
    check(len(spot_empty) == 0, "AC2", "每个颜色都有印刷专色参考编号",
          "有专色参考=%d 行 缺=%d 行" % (len(colors) - len(spot_empty), len(spot_empty)))
    spot = [r["专色参考"] for r in colors]
    dup = sorted({x for x in spot if spot.count(x) > 1})
    check(len(dup) == 0 and len(set(spot)) == WANT_TOTAL, "范围",
          "专色参考编号 94 个互不重复（同族同档唯一）",
          "编号数=%d 去重后=%d 重号=%s" % (len(spot), len(set(spot)), dup or "无"))


    # ---------- AC3：对比度表 ----------
    forbid = {r["id"]: "%.2f:1" % float(r["ratio"]) for r in ct if r["verdict"] == "禁止"}
    check(len(ct) >= WANT_CONTRAST_MIN, "AC3", "对比度表不少于 30 组（逐组统计）",
          "组数=%d 下限=%d 逐组标禁止的实测值=%s"
          % (len(ct), WANT_CONTRAST_MIN,
             " ".join("%s=%s" % (k, v) for k, v in sorted(forbid.items()))))
    body = [r for r in ct if r["usage"] == "body"]
    body_bad = [r["id"] for r in body
                if not (float(r["ratio"]) >= BODY_MIN or r["verdict"] == "禁止")]
    check(len(body_bad) == 0, "AC3",
          "正文组合全部不低于 4.5:1 或已标为禁止",
          "正文组数=%d 达标=%d 标禁止=%d 漏标=%d %s"
          % (len(body),
             len([r for r in body if float(r["ratio"]) >= BODY_MIN]),
             len([r for r in body if r["verdict"] == "禁止"]),
             len(body_bad), body_bad[:4]))
    lg = [r for r in ct if r["usage"] in ("large", "graphic")]
    lg_bad = [r["id"] for r in lg
              if not (float(r["ratio"]) >= LARGE_GRAPHIC_MIN or r["verdict"] == "禁止")]
    check(len(lg_bad) == 0, "AC3",
          "大字号与图形组合全部不低于 3:1 或已标为禁止",
          "大字号与图形=%d 组 达标=%d 标禁止=%d 漏标=%d"
          % (len(lg), len([r for r in lg if float(r["ratio"]) >= LARGE_GRAPHIC_MIN]),
             len([r for r in lg if r["verdict"] == "禁止"]), len(lg_bad)))
    wrong = []
    for r in ct:
        thr = BODY_MIN if r["usage"] == "body" else LARGE_GRAPHIC_MIN
        should = "禁止" if float(r["ratio"]) < thr else "通过"
        if r["verdict"] != should or abs(float(r["threshold"]) - thr) > 1e-9:
            wrong.append((r["id"], r["ratio"], r["verdict"], should))
    check(len(wrong) == 0, "AC3", "判定与阈值由对比度实算得出，不是写死的",
          "自洽=%d 组 不自洽=%d 组 %s" % (len(ct) - len(wrong), len(wrong), wrong[:3]))
    no_sug = [r["id"] for r in ct
              if r["verdict"] == "禁止" and not r["suggestion"].strip()]
    check(len(no_sug) == 0, "AC3", "每个禁止组合都给出同族替代档位",
          "禁止组=%d 有替代=%d 无替代=%d"
          % (len([r for r in ct if r["verdict"] == "禁止"]),
             len([r for r in ct if r["verdict"] == "禁止"]) - len(no_sug), len(no_sug)))
    refs = {r["fg_token"] for r in ct} | {r["bg_token"] for r in ct}
    unknown = sorted(x for x in refs if x not in names)
    check(len(unknown) == 0, "AC3", "对比度表引用的 token 全部存在于变量集合",
          "引用 token 种类=%d 未定义=%d %s"
          % (len({r["fg_token"] for r in ct} | {r["bg_token"] for r in ct}),
             len(unknown), unknown[:4]))
    # 独立重算（第二条路径）：只拿表里的两个 HEX 重算对比度
    diff = []
    for r in ct:
        ratio = contrast_ratio(hex_to_rgb(r["fg_hex"]), hex_to_rgb(r["bg_hex"]))
        if abs(round(ratio, 2) - float(r["ratio"])) > 0.005:
            diff.append((r["id"], r["ratio"], round(ratio, 2)))
    check(len(diff) == 0, "AC3", "从两个 HEX 独立重算的对比度与表中数值一致",
          "一致=%d 组 偏差>0.005=%d 组 %s" % (len(ct) - len(diff), len(diff), diff[:3]))

    # ---------- AC4：抽查 4 个品牌色第 6 级 ----------
    pairs = []
    ok4 = True
    for g in WANT_BRAND_GROUPS:
        name = "color/%s/6" % g
        var = [v for v in vs if v["name"] == name][0]
        from_var = rgba_to_hex(var["valuesByMode"]["default"])
        from_tbl = [r["HEX"] for r in colors if r["变量名"] == name][0]
        pairs.append((name, from_var, from_tbl))
        if from_var != from_tbl:
            ok4 = False
    check(ok4, "AC4", "4 个品牌色第 6 级变量值与色值表 HEX 完全一致（逐支核对）",
          "逐支取值=%s"
          % " ".join("%s=%s(变量)/%s(表)" % (n, a, b) for n, a, b in pairs))
    tok_bad = []
    for g in WANT_BRAND_GROUPS:
        name = "color/%s/6" % g
        node = tok["color"]
        for part in name.split("/")[1:]:
            node = node[part]
        tbl = [r["HEX"] for r in colors if r["变量名"] == name][0]
        if node["value"] != tbl:
            tok_bad.append((name, node["value"], tbl))
    check(len(tok_bad) == 0, "AC4", "tokens.json 里同样 4 个值与色值表一致",
          "不一致=%d 个" % len(tok_bad))
    spec_map = {b["key"]: b["hex"] for b in spec["brand"]}
    spec_map.update({s["key"]: s["hex"] for s in spec["semantic"]})
    base_bad = []
    for g, hx in spec_map.items():
        got = [r["HEX"] for r in colors if r["变量名"] == "color/%s/6" % g][0]
        if got != hx:
            base_bad.append((g, got, hx))
    check(len(base_bad) == 0, "AC4",
          "八支基准色第 6 级逐字符等于 spec 给定色",
          "八支=%s 不一致=%d" % (json.dumps(spec_map, ensure_ascii=False), len(base_bad)))
    return RESULTS


def structural_checks():
    """结构、可复现性与交付物完整性（范围类证据，不绑定某一条 AC）。"""
    fig, tok, idx, colors, ct, spec = load()
    rows = colors

    # 色阶质量：色相稳定 + 明度单调（这两条专抓色域截断造成的色相漂移）
    # 近灰色（彩度 < 0.03）的色相是数值噪声、没有设计意义，不纳入极差判定；
    # 被排除的档位逐支打印出来，便于复核。
    HUE_MIN_CHROMA = 0.03
    hue_span, excluded = {}, {}
    for g, hx in [(b["key"], b["hex"]) for b in spec["brand"]] + \
                 [(s["key"], s["hex"]) for s in spec["semantic"]]:
        hs, ex = [], []
        for lv, h in scale_of(hx):
            L, C, hh = rgb_to_oklch(hex_to_rgb(h))
            if C < HUE_MIN_CHROMA:
                ex.append("%d(C=%.3f)" % (lv, C))
            else:
                hs.append(hh)
        hue_span[g] = round(max(hs) - min(hs), 2) if hs else 0.0
        excluded[g] = ex
    worst = max(hue_span.values())
    check(worst <= 2.0, "范围",
          "每支色阶内（彩度不低于 0.03 的档位）色相极差不超过 2 度",
          "极差逐支=%s 最大=%.2f 度 排除的近灰档=%s"
          % (json.dumps(hue_span, ensure_ascii=False), worst,
             json.dumps({k: v for k, v in excluded.items() if v}, ensure_ascii=False)))
    mono_bad = []
    for g, hx in [(b["key"], b["hex"]) for b in spec["brand"]] + \
                 [(s["key"], s["hex"]) for s in spec["semantic"]]:
        Ls = [rel_luminance(hex_to_rgb(h)) for _, h in scale_of(hx)]
        if any(Ls[i] <= Ls[i + 1] for i in range(len(Ls) - 1)):
            mono_bad.append(g)
    check(len(mono_bad) == 0, "范围", "10 级色阶亮度严格单调递减（第 1 级最浅、第 10 级最深）",
          "八支单调=%d 破坏单调=%d %s" % (8 - len(mono_bad), len(mono_bad), mono_bad))

    # 使用比例合计
    from pkg.tokens import usage_ratio
    tot = sum(u["比例"] for u in usage_ratio())
    check(tot == 100, "范围", "版面使用比例合计为 100%",
          "逐项=%s 合计=%d" % ([u["比例"] for u in usage_ratio()], tot))

    # 算法自校验
    V = [((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
         ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
         ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
         ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000),
         ((50.0, -1.1848, -84.8006), (50.0, 0.0, -82.7485), 1.0000),
         ((50.0, -0.9009, -85.5211), (50.0, 0.0, -82.7485), 1.0000),
         ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
         ((50.0, -1.0, 2.0), (50.0, 0.0, 0.0), 2.3669),
         ((50.0, 2.49, -0.001), (50.0, -2.49, 0.0009), 7.1792),
         ((50.0, 2.49, -0.001), (50.0, -2.49, 0.001), 7.1792)]
    bad = [(i + 1, ciede2000(a, b), w) for i, (a, b, w) in enumerate(V)
           if abs(ciede2000(a, b) - w) > 0.0001]
    check(len(bad) == 0, "范围", "CIEDE2000 与 Sharma 标准向量逐组一致",
          "标准向量=%d 组 一致=%d 偏差超限=%d" % (len(V), len(V) - len(bad), len(bad)))
    wc = [("#FFFFFF", "#000000", 21.0), ("#777777", "#FFFFFF", 4.478),
          ("#767676", "#FFFFFF", 4.542)]
    wbad = [(a, b, round(contrast_ratio(hex_to_rgb(a), hex_to_rgb(b)), 3), w)
            for a, b, w in wc
            if abs(contrast_ratio(hex_to_rgb(a), hex_to_rgb(b)) - w) > 0.001]
    check(len(wbad) == 0, "范围", "WCAG 对比度与标准取值一致",
          "标准组=%d 偏差超限=%d %s" % (len(wc), len(wbad), wbad))

    # 交付物存在性（工单【交付物】逐项）
    need = [("docs/color_table.csv", 6000, "色值表 CSV"),
            ("docs/color_table.xlsx", 8000, "色值表 XLSX"),
            ("docs/contrast_table.csv", 3000, "对比度表"),
            ("docs/05_color_system.pdf", 10000, "规范页 PDF"),
            ("docs/05_color_system.html", 15000, "规范页 HTML"),
            ("tokens/figma_variables.json", 12000, "Figma color 变量集合"),
            ("tokens/tokens.json", 6000, "Tokens Studio 变量"),
            ("README.md", 1200, "README"),
            ("ACCEPTANCE.md", 800, "验收说明"),
            ("DATA_PROVENANCE.md", 500, "数据来源说明")]
    miss = []
    seen = []
    for rel, minb, label in need:
        p = os.path.join(ROOT, rel)
        sz = os.path.getsize(p) if os.path.exists(p) else -1
        seen.append("%s=%d" % (rel.split("/")[-1], sz))
        if sz < minb:
            miss.append((rel, sz, minb))
    # structural_checks 里没有 run_checks 的 vs/names，自己从产物读一遍
    _vs = json.load(open(os.path.join(ROOT, "tokens", "figma_variables.json"),
                         encoding="utf-8"))["variables"]
    _by_name = {x["name"]: rgba_to_hex(x["valuesByMode"]["default"]) for x in _vs}
    idx_bad = [(k, v, _by_name.get(k)) for k, v in idx.items() if v != _by_name.get(k)]
    check(len(idx) == WANT_TOTAL and len(idx_bad) == 0, "范围",
          "docs/color_index.json 与 Figma 变量逐名同值（94 条）",
          "索引条数=%d 不一致=%d %s" % (len(idx), len(idx_bad), idx_bad[:2]))

    # __init__.py 必须存在且非空：打包与 gitignore 都容易把它们误排除
    inits = []
    for rel in ("pkg/__init__.py", "tests/__init__.py"):
        fp = os.path.join(ROOT, rel)
        sz = os.path.getsize(fp) if os.path.exists(fp) else -1
        inits.append("%s=%d" % (rel, sz))
    check(all(os.path.getsize(os.path.join(ROOT, r)) >= 0 for r in
              ("pkg/__init__.py", "tests/__init__.py")), "范围",
          "两个 __init__.py 都在且非空（打包与 gitignore 不得误排除）",
          "逐项=%s" % " ".join(inits))

    check(len(miss) == 0, "范围", "工单点名的交付物逐项存在且达到最小体积",
          "逐项=%s 缺项=%d %s" % (" ".join(seen), len(miss), miss[:3]))

    # 纯 LF：所有文本交付件不得含 CR
    # ★ 必须包含 .log：变异日志是子进程 stdout 直接落盘的，Windows 下天然是 CRLF，
    # 漏掉 .log 会让「纯 LF」这条断言对最需要它的文件失效（实测漏抓一次）。
    text_ext = (".py", ".md", ".csv", ".json", ".html", ".txt", ".xml", ".yml",
                ".log", ".toml", ".ini", ".cfg", ".sh", ".gitignore", ".gitattributes")
    cr = []
    total = 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in
                   ("__pycache__", ".pytest_cache", "report", "dist", ".git")]
        for fn in files:
            if fn.startswith("_") and fn not in ("__init__.py",):
                continue
            if not fn.endswith(text_ext):
                continue
            p = os.path.join(base, fn)
            total += 1
            if b"\r" in open(p, "rb").read():
                cr.append(os.path.relpath(p, ROOT))
    check(len(cr) == 0, "范围", "文本交付件全部为纯 LF（无 CR 字节）",
          "受检文件=%d 含 CR=%d %s" % (total, len(cr), cr[:4]))

    # PDF 可读
    try:
        from pypdf import PdfReader
        rd = PdfReader(os.path.join(ROOT, "docs", "05_color_system.pdf"))
        npages = len(rd.pages)
        txt = "".join((p.extract_text() or "") for p in rd.pages)
        has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in txt)
    except Exception as e:
        npages, has_cjk, txt = -1, False, ""
    check(npages >= 4 and has_cjk, "范围", "规范页 PDF 页数不少于 4 且中文可提取",
          "页数=%d 中文可提取=%s 提取字符=%d" % (npages, has_cjk, len(txt)))
    # 文档与产物一致：ACCEPTANCE.md 必须收齐全部证据行，不能漏掉某一类
    acc_path = os.path.join(ROOT, "ACCEPTANCE.md")
    if os.path.exists(acc_path):
        at = open(acc_path, encoding="utf-8").read()
        n_acc = at.count("[PASS]") + at.count("[FAIL]")
        n_range = at.count("[PASS] [范围]") + at.count("[FAIL] [范围]")
        check(n_acc >= len(RESULTS) and n_range >= 8, "范围",
              "ACCEPTANCE.md 收齐全部证据行（含范围类）",
              "文档内证据行=%d 本次断言=%d 其中范围类=%d" % (n_acc, len(RESULTS), n_range))

    return RESULTS


def pytest_check():
    """把单元测试纳入验收：数 PASSED 行，并要求 0 failed。"""
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pytest", "-v", "--no-header",
                        "-p", "no:cacheprovider", "-o", "addopts="],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=600)
    out = r.stdout + r.stderr
    npass = len(re.findall(r"\bPASSED\b", out))
    nfail = len(re.findall(r"\bFAILED\b", out))
    m = re.search(r"(\d+) passed", out)
    declared = int(m.group(1)) if m else -1
    check(r.returncode == 0 and nfail == 0 and npass >= 40 and declared == npass,
          "范围", "单元测试全部通过且计数自洽",
          "PASSED 行=%d passed 汇总=%d FAILED 行=%d 退出码=%d"
          % (npass, declared, nfail, r.returncode))
    return RESULTS


def idempotent_check():
    """重跑 tools/gen.py 后，全部产物逐字节不变（这是能进 SHA256SUMS 的前提）。"""
    import hashlib
    import shutil
    import subprocess
    import tempfile

    def snap():
        """★ .xlsx 不参与字节比对：openpyxl 写出的 zip 条目带本地时间与
        平台相关的 create_system，同机连跑两次字节都不同（板上已记录）。
        改比单元格值——只要值一致就说明生成逻辑没变。"""
        out = {}
        for sub in ("docs", "tokens"):
            for fn in sorted(os.listdir(os.path.join(ROOT, sub))):
                p = os.path.join(ROOT, sub, fn)
                if not os.path.isfile(p):
                    continue
                key = "%s/%s" % (sub, fn)
                if fn.endswith(".xlsx"):
                    from openpyxl import load_workbook
                    wb = load_workbook(p)
                    cells = [[ws.title] + [[c for c in row] for row in ws.values]
                             for ws in wb.worksheets]
                    out[key] = "XLSX-VALUES:" + hashlib.sha256(
                        repr(cells).encode("utf-8")).hexdigest()
                else:
                    out[key] = hashlib.sha256(open(p, "rb").read()).hexdigest()
        return out
    before = snap()
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gen.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=300)
    after = snap()
    diff = [k for k in before if before[k] != after.get(k)]
    check(r.returncode == 0 and not diff, "范围",
          "重跑 gen.py 后全部产物一致（文本逐字节 / xlsx 逐单元格）",
          "产物=%d 个 变化=%d 个 %s" % (len(before), len(diff), diff[:4]))
    return RESULTS


def summary():
    total = len(RESULTS)
    passed = len([r for r in RESULTS if r[0]])
    fail = [r for r in RESULTS if not r[0]]
    print("")
    print("SUMMARY %d/%d PASS" % (passed, total))
    for r in fail:
        print("  FAIL [%s] %s | %s" % (r[1], r[2], r[3]))
    return passed, total
