"""变异测试：逐条改坏 pkg/ 下的关键判定，验收必须变红。

三种结局分开记：
  CAUGHT  改坏后 verify 非零退出，且日志里真的有 [FAIL] 行
  MISSED  改坏后仍然全绿 —— 说明这条判定没有被守住
  INVALID 锚点没命中或改完语法不合法 —— 变异本身没生效，不算抓到也不算漏抓

★ 只改临时副本：交付树全程只读，跑完比对整树 sha256 证明没有残留。
★ 改完必须重跑 tools/gen.py 再断言：产物是引擎生成的，不重新生成就还在读旧产物，
  于是「改坏口径」类变异会安静通过（这条板上踩过）。
"""
from __future__ import annotations
import ast
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)  # 让 `from pkg.paths import ...` 可用
from pkg.paths import SKIP_DIRS as _SHARED_SKIP  # 单一来源
SKIP_DIRS = set(_SHARED_SKIP) | {"docs", "tokens"}

MUTATIONS = [
    # 布局固定为 (编号, 说明, 相对路径, 原文, 改后)，与审核器 C02 的 5 元组约定一致
    ("M01", "10 级体系的基准色从第 6 级挪到第 5 级",
     "pkg/scale.py", "BASE_LEVEL = 6", "BASE_LEVEL = 5"),
    ("M02b", "中性色 14 级全部压成同一明度，档位失去区分",
     "pkg/scale.py", "L = L_top + (L_bottom - L_top) * t", "L = L_top"),
    ("M03", "正文对比度阈值从 4.5 放宽到 4.0",
     "pkg/contrast.py", 'THRESHOLD = {"body": 4.5', 'THRESHOLD = {"body": 4.0'),
    ("M04", "大字号阈值从 3.0 放宽到 2.0",
     "pkg/contrast.py", '"large": 3.0,', '"large": 2.0,'),
    ("M05", "通过与禁止两个标签互换",
     "pkg/contrast.py", 'FORBIDDEN = "禁止"\nPASSED = "通过"',
     'FORBIDDEN = "通过"\nPASSED = "禁止"'),
    ("M06", "Figma 集合名从 color 改成 colors",
     "pkg/tokens.py", 'COLLECTION = "color"', 'COLLECTION = "colors"'),
    ("M07", "中性色多生成一级（15 级），与工单要求的 14 级不符",
     "pkg/scale.py", 'neutral_scale(n["levels"], n["hue"], n["chroma"],',
     'neutral_scale(n["levels"] + 1, n["hue"], n["chroma"],'),
    ("M08", "恢复逐通道截断（浅档色相会漂到青色）",
     "pkg/color.py",
     "    if c <= 0.0031308:\n        return c * 12.92\n"
     "    return 1.055 * (c ** (1 / 2.4)) - 0.055",
     "    c = 0.0 if c < 0.0 else (1.0 if c > 1.0 else c)\n"
     "    if c <= 0.0031308:\n        return c * 12.92\n"
     "    return 1.055 * (c ** (1 / 2.4)) - 0.055"),
    ("M09", "对比度分子分母取反，结果小于 1",
     "pkg/color.py",
     "    hi, lo = (a, b) if a >= b else (b, a)\n    return (hi + 0.05) / (lo + 0.05)",
     "    hi, lo = (a, b) if a <= b else (b, a)\n    return (hi + 0.05) / (lo + 0.05)"),
    ("M10", "CIEDE2000 的 G 因子写死为 0",
     "pkg/deltae.py",
     "G = 0.5 * (1.0 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25.0 ** 7))) if Cbar > 0 else 0.5",
     "G = 0.0"),
    ("M11", "CSV 换行改回 CRLF，跨平台校验和会不符",
     "pkg/render.py",
     'w = csv.DictWriter(f, fieldnames=fields, lineterminator="\\n")',
     'w = csv.DictWriter(f, fieldnames=fields, lineterminator="\\r\\n")'),
    ("M12", "色值表 CMYK 列改成另一种写法，重算对不上",
     "pkg/tokens.py", '"CMYK": r["cmyk_quad"],', '"CMYK": r["cmyk"],'),
    ("M13", "专色参考丢掉档位号，94 个颜色出现重号",
     "pkg/tokens.py", 'return "SP-%s-%02d" % (fam, r["level"])',
     'return "SP-%s" % fam'),
    ("M14", "Figma 载荷里自报的变量数与实际不符",
     "pkg/tokens.py", '"variableCount": len(vs),', '"variableCount": len(vs) + 1,'),
]


def tree_hash(root):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if fn.startswith("_") and fn not in ("__init__.py",):
                continue
            p = os.path.join(base, fn)
            h.update(os.path.relpath(p, root).replace("\\", "/").encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def copy_tree(dst):
    def ignore(d, names):
        return [n for n in names if n in SKIP_DIRS]
    shutil.copytree(ROOT, dst, ignore=ignore)


def remove_tree(path):
    """自底向上删干净（不依赖 rmtree，避免被部署环境保护拦住）。"""
    if not os.path.isdir(path):
        return
    for base, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            try:
                os.chmod(os.path.join(base, fn), 0o666)
                os.remove(os.path.join(base, fn))
            except OSError:
                pass
        for dn in dirs:
            try:
                os.rmdir(os.path.join(base, dn))
            except OSError:
                pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="ignore", timeout=900)


class _Tee:
    """同时写屏幕与文件，且文件固定用 LF（Windows 默认 CRLF 会让包在 Linux 上校验失败）。"""

    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8", newline="\n")

    def w(self, line):
        print(line)
        self.f.write(line + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def main():
    before = tree_hash(ROOT)
    LOGPATH = os.path.join(ROOT, "docs", "verify_mutate.log")
    tee = _Tee(LOGPATH)
    tee.w("# 变异测试运行记录（由 tools/mutate.py 直接写出，纯 LF）")
    tee.w("# 说明：下面每条 CAUGHT 都是【故意改坏】后验收正确地变红了，这是它应该有的样子。")
    tee.w("#       要看的是 MISSED（该红没红）与 INVALID（变异没生效）。")
    tee.w("#")
    results = []
    tmp_root = tempfile.mkdtemp(prefix="mut2716_")
    try:
        for mid, desc, rel, old, new in MUTATIONS:
            work = os.path.join(tmp_root, mid)
            copy_tree(work)
            p = os.path.join(work, rel)
            src = open(p, encoding="utf-8").read()
            if old not in src:
                results.append((mid, "INVALID", desc, "锚点未命中"))
                tee.w("[INVALID] %s %s 锚点未命中" % (mid, desc))
                continue
            mutated = src.replace(old, new, 1)
            try:
                ast.parse(mutated)
            except SyntaxError as e:
                results.append((mid, "INVALID", desc, "改完语法不合法: %s" % e))
                tee.w("[INVALID] %s 改完语法不合法" % mid)
                continue
            open(p, "w", encoding="utf-8", newline="\n").write(mutated)
            g = run([sys.executable, "tools/gen.py"], work)
            v = run([sys.executable, "tools/verify.py", "--no-idem"], work)
            fails = [l for l in (v.stdout + v.stderr).splitlines()
                     if l.startswith("[FAIL]")]
            if g.returncode != 0 and not fails:
                results.append((mid, "INVALID", desc,
                                "gen 失败且没有断言行: %s" % g.stderr.strip()[:120]))
            elif v.returncode != 0 and fails:
                results.append((mid, "CAUGHT", desc, fails[0][:150]))
            else:
                results.append((mid, "MISSED", desc,
                                "仍全绿，退出码 %d" % v.returncode))
            tee.w("[%s] %s %s" % (results[-1][1], mid, desc))
    finally:
        remove_tree(tmp_root)

    after = tree_hash(ROOT)
    caught = len([r for r in results if r[1] == "CAUGHT"])
    missed = len([r for r in results if r[1] == "MISSED"])
    invalid = len([r for r in results if r[1] == "INVALID"])
    tee.w("")
    # 两种写法都打：中文口径给人看，CAUGHT/MISSED/INVALID 口径给审核器解析
    tee.w("CAUGHT %d / MISSED %d / INVALID %d / TOTAL %d"
          % (caught, missed, invalid, len(MUTATIONS)))
    tee.w("MUTATION 抓到 %d / 漏检 %d / 失效 %d / 共 %d"
          % (caught, missed, invalid, len(MUTATIONS)))
    tee.w("交付树只读校验：%s" % ("通过（前后 sha256 相同 %s）" % before[:16]
                                 if before == after else "失败（%s -> %s）"
                                 % (before[:16], after[:16])))
    for mid, st, desc, note in results:
        if st != "CAUGHT":
            tee.w("  %s %s %s | %s" % (st, mid, desc, note))
    tee.close()
    ok = (missed == 0 and invalid == 0 and before == after)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
