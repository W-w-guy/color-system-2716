"""从真实验收输出生成 ACCEPTANCE.md。

★ 证据行一律从 verify 的 stdout 里抓，不手打 —— 手打会出现「正文引用行
在日志里不存在」，那是最容易被判成假证据的一种缺陷。
"""
from __future__ import annotations
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

AC_TEXT = {
    "AC1": "Figma 的 color 变量集合共 94 个变量：品牌色 4 × 10、中性色 14、语义色 4 × 10",
    "AC2": "色值表中每个颜色都有 HEX、RGB、HSL、CMYK 四套数值",
    "AC3": "对比度表不少于 30 组，正文组合全部不低于 4.5:1 或已标为禁止",
    "AC4": "抽查 4 个品牌色第 6 级，变量值与色值表 HEX 完全一致",
}
AC_HOW = {
    "AC1": ("按 Figma 变量集合逐条数：总数为 94；四支品牌色各 10 级、中性色 1..14 连续 14 级、"
            "四类语义色各 10 级；94 个变量名互不重复且没有工单之外的支系。"
            "另用「变量名集合 与 色值表变量名集合 互为子集」做第二条独立核对，"
            "并逐字确认工单举例的 color/brand/6、color/neutral/13、color/success/6 三个名字都存在。"
            "反向对照：若把某支品牌色只生成 9 级，逐支计数那条必须变红，而不是总数从 94 变成 93 就放过。"),
    "AC2": ("路径一：直接读 docs/color_table.csv，逐行断言 HEX/RGB/HSL/CMYK 四个字段都非空、"
            "HEX 合 ^#[0-9A-F]{6}$。路径二（不同源）：只取该行 HEX，用 pkg/color.py 重新算出 "
            "rgb()/hsl()/cmyk() 三个字符串，与表里既有字符串逐字相等——表里那三列不是从这里生成的，"
            "所以两条路径一旦有一边换算写错就会当场对不上。"
            "压边界：纯黑与纯白（CMYK 的 k=100% 分支）、浅档（第 1 级 C≈0.02）都在 94 行里。"
            "反向对照：若把 HSL 的百分比符号漏掉，逐字相等那条必须变红，而不是只看非空就算过。"),
    "AC3": ("路径一：数对比度表行数并逐组判：正文组 ratio ≥ 4.5 或 verdict = 禁止；"
            "大字号与图形组 ratio ≥ 3.0 或 verdict = 禁止。"
            "路径二（不同源）：只取该组的两个 HEX，用 WCAG 相对亮度公式重新算对比度，"
            "与表里 ratio 列比对，偏差 > 0.005 即失败。"
            "另断言「verdict 与 threshold 是由 ratio 实算出来的」：逐组核对 verdict 当且仅当 ratio < 阈值时为禁止，"
            "防止把判定写死成一列常量。"
            "压边界：43 组里有 6 组落在阈值下方并被标禁止（如 color/info/7 配白底 4.32:1、"
            "color/neutral/4 配白底 1.89:1），这 6 组必须都给出同族替代档位且替代档位自身达标。"
            "反向对照：把正文阈值从 4.5 改成 4.0，则 4.32:1 那组会从「禁止」变「通过」，"
            "「正文组合全部不低于 4.5:1 或已标为禁止」这条必须变红。"),
    "AC4": ("路径一：从 tokens/figma_variables.json 里取 4 个品牌色的 color/<支>/6，"
            "把 Figma 的 0..1 浮点 RGBA 四舍五入回 #RRGGBB。"
            "路径二（不同源）：从 docs/color_table.csv 里取同名的 HEX 列。"
            "两者逐字符比对（不是比数值近似）。"
            "再补两条：tokens.json 里同样的 4 个值也要一致；"
            "八支基准色（4 品牌 + 4 语义）的第 6 级要逐字符等于 data/spec.json 给的原始色。"
            "反向对照：把某个变量值的手改一位十六进制，第一条必须变红；"
            "只比「值差不多」不比逐字符是抓不到这种一位错的。"),
}
AC_CMD = {
    "AC1": "python tools/verify.py   （逐条看 [AC1] 行；或 python -m pytest -v -k ac1）",
    "AC2": "python tools/verify.py   （逐条看 [AC2] 行；或 python -m pytest -v -k ac2）",
    "AC3": "python tools/verify.py   （逐条看 [AC3] 行；或 python -m pytest -v -k ac3）",
    "AC4": "python tools/verify.py   （逐条看 [AC4] 行；或 python -m pytest -v -k ac4）",
}


def run_verify():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=600)
    return r.returncode, r.stdout


def main():
    rc, out = run_verify()
    lines = [l for l in out.splitlines() if l.startswith("[PASS]") or l.startswith("[FAIL]")]
    by_ac = {}
    for l in lines:
        # ★ 必须同时认 [范围]：范围类证据不挂在某条 AC 名下，只认 AC\\d+ 会让它们整段丢失。
        m = re.match(r"\[(PASS|FAIL)\] \[(AC\d+|范围)\]", l)
        if m:
            by_ac.setdefault(m.group(2), []).append(l)
    parts = ["# 验收说明（ACCEPTANCE）", "",
             "本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，",
             "下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。", "",
             "复跑：`python tools/gen.py && python tools/verify.py`", "",
             "【验收证据（四元组）】", ""]
    for ac in ("AC1", "AC2", "AC3", "AC4"):
        parts.append("%s 原文：%s" % (ac, AC_TEXT[ac]))
        parts.append("判定方式：%s" % AC_HOW[ac])
        parts.append("复核命令：%s" % AC_CMD[ac])
        parts.append("实际输出原文：")
        for l in by_ac.get(ac, []):
            parts.append(l)
        parts.append("")
    parts.append("## 范围类证据（非 AC，属交付物完整性）")
    parts.append("")
    parts.append("复核命令：python tools/verify.py   （看 [范围] 行）")
    parts.append("实际输出原文：")
    for l in by_ac.get("范围", []):
        parts.append(l)
    parts.append("")
    parts.append("## 变异测试")
    parts.append("")
    parts.append("复核命令：python tools/mutate.py")
    parts.append("说明：逐条改坏 `pkg/` 下的关键判定，断言必须变红；改坏后源码会被还原，")
    parts.append("并在前后比对交付树 sha256 以证明没有残留。实际输出见 `docs/verify_mutate.log`。")
    parts.append("")
    with open(os.path.join(ROOT, "ACCEPTANCE.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))

    # ★ 第一次跑是为了取证据行，此时 ACCEPTANCE.md 可能还不存在，
    # 「交付物存在性」那条会红。写完再跑一次，这次才是交付前的最终判定。
    rc2, out2 = run_verify()
    fail2 = [l for l in out2.splitlines() if l.startswith("[FAIL]")]
    summ = [l for l in out2.splitlines() if l.startswith("SUMMARY")]
    print("first_rc=%d accepted=%d lines=%d" % (rc, len(by_ac), len(lines)))
    print("final_rc=%d %s" % (rc2, summ[0] if summ else ""))
    for l in fail2:
        print(l)
    return 0 if rc2 == 0 else rc2


if __name__ == "__main__":
    sys.exit(main())
