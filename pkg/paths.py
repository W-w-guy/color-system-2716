"""打包 / 变异 / 日志工具共用的排除清单。

★ 单一来源：make_zip.py、mutate.py、gen_logs.py 一律 import 这里的常量，
  不许各写一份——同一份规则写两处必然漂移（板上 C01 判据，已复发三次）。
"""
from __future__ import annotations

SKIP_DIRS = frozenset({
    "__pycache__", ".pytest_cache", ".hypothesis", ".mypy_cache",
    ".ruff_cache", ".git", "dist", "report", "_frames",
})
KEEP_NAMES = frozenset({"__init__.py", "__main__.py"})
TEXT_EXT = (".py", ".md", ".csv", ".json", ".html", ".txt", ".xml", ".yml",
            ".log", ".toml", ".ini", ".cfg", ".sh", ".gitignore", ".gitattributes")


def is_private(name: str) -> bool:
    """下划线开头视为本地私有件，但 __init__.py / __main__.py 例外。"""
    return name.startswith("_") and name not in KEEP_NAMES
