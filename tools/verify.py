"""验收入口：跑完 pkg.checks 的全部断言，非零退出码即失败。

用法：
    python tools/verify.py            # 常规
    python tools/verify.py --no-idem  # 跳过幂等那一步（调试用）
"""
from __future__ import annotations
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg import checks  # noqa: E402


def main(argv):
    checks.RESULTS.clear()
    checks.run_checks()
    checks.structural_checks()
    checks.pytest_check()
    if "--no-idem" not in argv:
        checks.idempotent_check()
    passed, total = checks.summary()
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
