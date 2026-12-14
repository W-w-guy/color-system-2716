"""注入测试：往【产物】里注入缺陷，验收必须变红。

与 mutate.py 的分工：
  mutate.py  改【引擎】，跑 gen 让产物跟上，验「口径被改坏时断言会不会红」
  inject.py  改【产物】，**不能重跑 gen**（否则注入被自己覆盖），验「产物坏了会不会被发现」

★ 为什么必须有字节级注入：
  「文本交付件纯 LF / 无 CR」这条断言，用文本层注入是验不动的——
  Python 的 universal newlines 会把 \r\n 归一成 \n，读进来再写回去就变 LF，
  断言永远看不到 CR，于是这条断言恒真、跨平台一致性等于没验（板上 C03，实测踩过）。
  所以下面 I06 用 open(...,"wb") 直接写 b"\r\n"。

★ 三种结局分开记：CAUGHT / MISSED / INVALID（注入没生效，既不记抓也不记漏）。
★ 只改临时副本，跑完比对交付树 sha256 前后相同。
"""
from __future__ import annotations
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.paths import SKIP_DIRS  # noqa: E402

# (编号, 说明, 注入函数(work_dir) -> bool 是否真的改了字节)
def _write_bytes(rel, data):
    def f(work):
        p = os.path.join(work, rel)
        old = open(p, "rb").read()
        if old == data:
            return False
        open(p, "wb").write(data)
        return True
    return f


def _replace_text(rel, old_s, new_s):
    def f(work):
        p = os.path.join(work, rel)
        b = open(p, "rb").read()
        old_b, new_b = old_s.encode("utf-8"), new_s.encode("utf-8")
        if old_b not in b:
            return False
        open(p, "wb").write(b.replace(old_b, new_b, 1))
        return True
    return f


def _drop_file(rel):
    def f(work):
        p = os.path.join(work, rel)
        if not os.path.exists(p):
            return False
        os.remove(p)
        return True
    return f


def _truncate_file(rel, keep=40):
    def f(work):
        p = os.path.join(work, rel)
        if not os.path.exists(p):
            return False
        b = open(p, "rb").read()
        if len(b) <= keep:
            return False
        open(p, "wb").write(b[:keep])
        return True
    return f


def _crlf_inject(rel):
    """字节级把 LF 全换成 CRLF——文本层注入做不到这件事。"""
    def f(work):
        p = os.path.join(work, rel)
        b = open(p, "rb").read()
        nb = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        if nb == b:
            return False
        open(p, "wb").write(nb)
        return True
    return f


INJECTIONS = [
    ("I01", "删掉 figma_variables.json", _drop_file("tokens/figma_variables.json")),
    ("I02", "把色值表截成 40 字节（空壳交付）", _truncate_file("docs/color_table.csv")),
    ("I03", "把 CSV 里某个 HEX 改掉一位", _replace_text(
        "docs/color_table.csv", "#1F6FEB", "#1F6FEC")),
    ("I04", "把对比度表的「禁止」改成「通过」", _replace_text(
        "docs/contrast_table.csv", "禁止", "通过")),
    ("I05", "把 Figma 变量的 COLor 类型改成 STRING", _replace_text(
        "tokens/figma_variables.json", '"resolvedType": "COLOR"', '"resolvedType": "STRING"')),
    ("I06", "把色值表 CSV 字节级改成 CRLF（文本层注入验不动这条）", _crlf_inject("docs/color_table.csv")),
    ("I07", "删掉 README.md", _drop_file("README.md")),
    ("I08", "把 tokens.json 里 brand/6 的值改掉", _replace_text(
        "tokens/tokens.json", '"#1F6FEB"', '"#1F6FEC"')),
    ("I09", "删掉 contrast_table.csv", _drop_file("docs/contrast_table.csv")),
    ("I10", "把 color_index.json 里某个值改掉", _replace_text(
        "docs/color_index.json", '"color/brand/6": "#1F6FEB"', '"color/brand/6": "#123456"')),
]


def tree_hash(root):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            # 本工具自己的运行日志会写进 docs/，不算交付树被污染
            if fn in ("verify_inject.log",):
                continue
            p = os.path.join(base, fn)
            h.update(os.path.relpath(p, root).replace("\\", "/").encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def _remove_tree(path):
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


def main():
    before = tree_hash(ROOT)
    logp = os.path.join(ROOT, "docs", "verify_inject.log")
    f = open(logp, "w", encoding="utf-8", newline="\n")

    def w(line):
        print(line)
        f.write(line + "\n")
        f.flush()

    w("# 注入测试运行记录（由 tools/inject.py 直接写出，纯 LF）")
    w("# 每条 CAUGHT = 产物被改坏后验收正确地变红了，这是它应该有的样子；")
    w("# 要看的是 MISSED（该红没红）与 INVALID（注入没生效）。")
    w("#")
    results = []
    tmp = tempfile.mkdtemp(prefix="inj2716_")
    try:
        for iid, desc, fn in INJECTIONS:
            work = os.path.join(tmp, iid)
            shutil.copytree(ROOT, work,
                            ignore=shutil.ignore_patterns(*sorted(SKIP_DIRS)))
            changed = False
            try:
                changed = fn(work)
            except Exception as e:
                results.append((iid, "INVALID", desc, "注入抛错 %s" % repr(e)[:80]))
                w("[INVALID] %s %s（注入抛错）" % (iid, desc))
                continue
            if not changed:
                results.append((iid, "INVALID", desc, "一个字节都没改到"))
                w("[INVALID] %s %s（注入未生效）" % (iid, desc))
                continue
            # ★ 不能跑 gen：注入改的就是产物，跑 gen 会把注入覆盖掉
            v = subprocess.run([sys.executable, "tools/verify.py", "--no-idem"],
                               cwd=work, capture_output=True, text=True,
                               encoding="utf-8", errors="ignore", timeout=900)
            fails = [l for l in (v.stdout + v.stderr).splitlines()
                     if l.startswith("[FAIL]")]
            if v.returncode != 0 and fails:
                results.append((iid, "CAUGHT", desc, fails[0][:140]))
            else:
                results.append((iid, "MISSED", desc, "仍全绿"))
            w("[%s] %s %s" % (results[-1][1], iid, desc))
    finally:
        _remove_tree(tmp)

    after = tree_hash(ROOT)
    caught = len([r for r in results if r[1] == "CAUGHT"])
    missed = len([r for r in results if r[1] == "MISSED"])
    invalid = len([r for r in results if r[1] == "INVALID"])
    w("")
    w("INJECT SUMMARY  抓到 %d/%d，未抓 %d，失效 %d"
      % (caught, len(INJECTIONS), missed, invalid))
    w("CAUGHT %d / MISSED %d / INVALID %d / TOTAL %d"
      % (caught, missed, invalid, len(INJECTIONS)))
    w("INJECT 抓到 %d / 漏检 %d / 失效 %d / 共 %d"
      % (caught, missed, invalid, len(INJECTIONS)))
    w("交付树只读校验：%s" % ("通过（前后 sha256 相同 %s）" % before[:16]
                             if before == after else "失败"))
    for iid, st, desc, note in results:
        if st != "CAUGHT":
            w("  %s %s %s | %s" % (st, iid, desc, note))
    f.close()
    return 0 if (missed == 0 and invalid == 0 and before == after) else 1


if __name__ == "__main__":
    sys.exit(main())
