"""生成全部交付产物。一条命令从零产出 docs/ 与 tokens/ 下的所有文件。

用法：python tools/gen.py
"""
from __future__ import annotations
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.scale import build_tokens, annotate          # noqa: E402
from pkg.contrast import build as build_contrast     # noqa: E402
from pkg.tokens import (figma_variables, tokens_studio,   # noqa: E402
                        color_table_rows, dump_json)
from pkg.render import write_csv, write_xlsx, render_html  # noqa: E402
from pkg.pdf import render_pdf                       # noqa: E402

COLOR_FIELDS = ["变量名", "族", "分组", "级", "HEX", "RGB", "HSL", "CMYK",
                "专色参考", "Lab", "OKLCH", "基准色"]
CONTRAST_FIELDS = ["id", "usage", "fg_token", "fg_hex", "bg_token", "bg_hex",
                   "ratio", "threshold", "verdict", "scene", "suggestion"]


def load_spec():
    with open(os.path.join(ROOT, "spec.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    spec = load_spec()
    rows = annotate(build_tokens(spec))
    index = {r["name"]: r["hex"] for r in rows}
    crows = build_contrast(index)
    ct = color_table_rows(rows)

    docs = os.path.join(ROOT, "docs")
    tokens = os.path.join(ROOT, "tokens")
    os.makedirs(docs, exist_ok=True)
    os.makedirs(tokens, exist_ok=True)

    dump_json(os.path.join(tokens, "figma_variables.json"), figma_variables(rows))
    dump_json(os.path.join(tokens, "tokens.json"), tokens_studio(rows))
    dump_json(os.path.join(docs, "color_index.json"),
              {r["name"]: r["hex"] for r in rows})

    write_csv(os.path.join(docs, "color_table.csv"), ct, COLOR_FIELDS)
    write_csv(os.path.join(docs, "contrast_table.csv"), crows, CONTRAST_FIELDS)
    write_xlsx(os.path.join(docs, "color_table.xlsx"),
               [("色值表", ct, COLOR_FIELDS), ("对比度表", crows, CONTRAST_FIELDS)])
    render_html(os.path.join(docs, "05_color_system.html"), rows, crows)
    pages = render_pdf(os.path.join(docs, "05_color_system.pdf"), rows, crows)

    print("variables=%d colors=%d contrast=%d pdf_pages=%d"
          % (len(rows), len(ct), len(crows), pages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
