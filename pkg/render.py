"""渲染：色值表 CSV/XLSX、对比度表 CSV/XLSX、规范页 HTML、规范页 PDF。

所有文本文件一律 newline="\n"（跨平台校验和必须逐字节一致）；
csv 显式 lineterminator="\n"（csv 模块默认写 \r\n，会让 Linux 上 sha256 不符）。
"""
from __future__ import annotations
import csv
import os
from xml.sax.saxutils import escape

from .tokens import color_table_rows, usage_ratio


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def write_xlsx(path, sheets):
    """sheets: [(sheet_name, rows, fields)]"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    first = True
    for name, rows, fields in sheets:
        ws = wb.active if first else wb.create_sheet()
        ws.title = name
        first = False
        ws.append(list(fields))
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F6FEB")
            c.alignment = Alignment(horizontal="center")
        for r in rows:
            ws.append([r.get(k, "") for k in fields])
        widths = {}
        for i, k in enumerate(fields, 1):
            m = max([len(str(k))] + [len(str(r.get(k, ""))) for r in rows])
            widths[i] = min(34, max(9, m + 2))
        for i, w_ in widths.items():
            ws.column_dimensions[chr(64 + i)].width = w_
        ws.freeze_panes = "A2"
    wb.save(path)


def _swatch_group(title, members, per_row=10):
    out = ['<section><h3>%s</h3><div class="grid">' % escape(title)]
    for r in members:
        fg = "#FFFFFF" if _lum(r["hex"]) < 0.5 else "#111315"
        out.append(
            '<div class="sw"><div class="chip" style="background:%s;color:%s">'
            '<b>%d</b><span>%s</span></div>'
            '<div class="meta">%s</div></div>'
            % (r["hex"], fg, r["level"], r["hex"], escape(r["name"])))
    out.append("</div></section>")
    return "".join(out)


def _lum(hx):
    from .color import hex_to_rgb, rel_luminance
    return rel_luminance(hex_to_rgb(hx))


def render_html(path, rows, contrast_rows):
    groups = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)
    titles = [("brand", "品牌色 · 主色（color/brand/1-10）"),
              ("brand-secondary-1", "品牌色 · 辅助色 1（color/brand-secondary-1/1-10）"),
              ("brand-secondary-2", "品牌色 · 辅助色 2（color/brand-secondary-2/1-10）"),
              ("brand-accent", "品牌色 · 强调色（color/brand-accent/1-10）"),
              ("neutral", "中性色（color/neutral/1-14）"),
              ("success", "语义色 · 成功（color/success/1-10）"),
              ("warning", "语义色 · 警告（color/warning/1-10）"),
              ("error", "语义色 · 错误（color/error/1-10）"),
              ("info", "语义色 · 信息（color/info/1-10）")]
    parts = ["""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>05 色彩系统</title><style>
*{box-sizing:border-box}body{margin:0;padding:28px 32px;background:#FAFDFF;color:#1A1C1E;
font:14px/1.6 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 10px;padding-bottom:6px;
border-bottom:2px solid #E4E7EB}h3{font-size:13px;margin:16px 0 8px;color:#4A4C4F;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(10,1fr);gap:6px}
.sw .chip{border-radius:6px;padding:8px 6px;display:flex;flex-direction:column;
align-items:center;gap:2px;font-size:11px;line-height:1.25;min-height:62px;justify-content:center}
.sw .chip b{font-size:13px}.sw .meta{font-size:10px;color:#5B5E61;margin-top:3px;
word-break:break-all;text-align:center}
table{border-collapse:collapse;width:100%;font-size:12px;margin-top:8px}
th,td{border:1px solid #D0D2D6;padding:5px 7px;text-align:left}
th{background:#E4E7EB;font-weight:600}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.no{color:#DC2626;font-weight:600}.ok{color:#0E9F6E}
.bar{display:flex;height:34px;border-radius:6px;overflow:hidden;margin:10px 0}
.bar>div{display:flex;align-items:center;justify-content:center;font-size:11px;color:#fff}
.hint{background:#FFF6EB;border-left:3px solid #F59E0B;padding:10px 12px;margin:12px 0;font-size:12.5px}
.frame{border:1px solid #D0D2D6;border-radius:8px;padding:14px;background:#fff;margin-top:10px}
.frame .hdr{display:flex;gap:10px;align-items:center;margin-bottom:12px}
.btn{background:#1F6FEB;color:#fff;border-radius:6px;padding:7px 14px;font-size:12.5px}
.btn.g{background:#0E9F6E}.btn.o{background:#E8590C}
.tag{font-size:11.5px;padding:3px 9px;border-radius:99px;background:#E9F1FF;color:#0253C3}
</style></head><body>"""]
    parts.append("<h1>05 色彩系统</h1>")
    parts.append('<p>共 %d 个颜色变量，Figma 集合名 <code>color</code>；'
                 '第 6 级为基准色。对比度表 %d 组。</p>' % (len(rows), len(contrast_rows)))
    for key, title in titles:
        if key in groups:
            parts.append(_swatch_group(title, groups[key]))
    parts.append("<h2>对比度表</h2>")
    parts.append('<div class="hint">正文组合不低于 4.5:1；大字号与图形不低于 3:1。'
                 '不达标的组合标「禁止」，并给出同族可用替代档位。以下数值由 '
                 'WCAG 相对亮度公式实算，可用 tools/gen.py 复跑。</div>')
    parts.append("<table><tr><th>编号</th><th>用途</th><th>前景</th><th>背景</th>"
                 "<th>对比度</th><th>阈值</th><th>判定</th><th>场景</th><th>替代</th></tr>")
    for r in contrast_rows:
        cls = "ok" if r["verdict"] == "通过" else "no"
        parts.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                     "<td class=n>%.2f:1</td><td class=n>%.1f</td>"
                     "<td class=%s>%s</td><td>%s</td><td>%s</td></tr>"
                     % (r["id"], r["usage"], escape(r["fg_token"]), escape(r["bg_token"]),
                        r["ratio"], r["threshold"], cls, r["verdict"],
                        escape(r["scene"]), escape(r["suggestion"])))
    parts.append("</table>")
    parts.append("<h2>版面使用比例</h2>")
    colours = ["#E4E7EB", "#D0D2D6", "#1F6FEB", "#F59E0B", "#6B4EFF", "#E8590C"]
    parts.append('<div class="bar">')
    for (u, c) in zip(usage_ratio(), colours):
        fc = "#1A1C1E" if c in ("#E4E7EB", "#D0D2D6") else "#fff"
        parts.append('<div style="background:%s;color:%s;flex:%d">%d%%</div>'
                     % (c, fc, u["比例"], u["比例"]))
    parts.append("</div><table><tr><th>类别</th><th>比例</th><th>说明</th></tr>")
    for u in usage_ratio():
        parts.append("<tr><td>%s</td><td class=n>%d%%</td><td>%s</td></tr>"
                     % (escape(u["类别"]), u["比例"], escape(u["说明"])))
    parts.append("</table>")
    parts.append("<h2>示范版面</h2><div class=\"frame\">"
                 "<div class=\"hdr\"><b>会员空间 · 资源看板</b>"
                 "<span class=\"tag\">本周新增 12</span></div>"
                 "<div style=\"display:flex;gap:10px\">"
                 "<span class=\"btn\">发布需求</span>"
                 "<span class=\"btn g\">确认对接</span>"
                 "<span class=\"btn o\">立即报名</span></div>"
                 "<p style=\"color:#4A4C4F;margin:12px 0 0\">中性色占 76% 承载大面积阅读；"
                 "主色 12% 只落在主按钮与选中态；语义色 7% 仅用于状态提示；"
                 "强调色硬上限 1%，本版面只用在「立即报名」一处。</p></div>")
    parts.append("</body></html>")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))
