"""规范页 PDF：色卡、对比度表、使用比例与示范版面。

★ 用 Canvas(invariant=1)：固定 CreationDate 与文档 ID，同一份数据重跑字节完全一致，
  这样才能进 SHA256SUMS（否则每次生成都变，买家一校验就 mismatch）。
"""
from __future__ import annotations
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from .color import hex_to_rgb, rel_luminance
from .tokens import usage_ratio

FONT = "STSong-Light"
W, H = A4


def _hex2rgb01(hx):
    r, g, b = hex_to_rgb(hx)
    return (r / 255.0, g / 255.0, b / 255.0)


def _font():
    try:
        pdfmetrics.registerFont(UnicodeCIDFont(FONT))
    except Exception:
        pass
    return FONT


def render_pdf(path, rows, contrast_rows):
    f = _font()
    c = canvas.Canvas(path, pagesize=A4, invariant=1)
    c.setTitle("05 色彩系统")
    c.setAuthor("delivery")
    c.setSubject("color system spec")
    page = [1]

    def head(title):
        c.setFont(f, 16)
        c.setFillColorRGB(0.10, 0.11, 0.12)
        c.drawString(46, H - 52, title)
        c.setStrokeColorRGB(0.82, 0.85, 0.87)
        c.setLineWidth(0.8)
        c.line(46, H - 60, W - 46, H - 60)
        c.setFont(f, 8.5)
        c.setFillColorRGB(0.42, 0.44, 0.47)
        c.drawRightString(W - 46, H - 52, "第 %d 页" % page[0])
        c.setFillColorRGB(0.10, 0.11, 0.12)

    def newpage(title):
        if page[0] > 1:
            c.showPage()
        page[0] += 1
        head(title)

    def swatch_row(members, y, per_row=10, size=44, gap=6):
        x0 = 46
        for i, r in enumerate(members):
            col = i % per_row
            row = i // per_row
            x = x0 + col * (size + gap)
            yy = y - row * (size + 26)
            c.setFillColorRGB(*_hex2rgb01(r["hex"]))
            c.rect(x, yy - size, size, size, stroke=0, fill=1)
            lum = rel_luminance(hex_to_rgb(r["hex"]))
            c.setFillColorRGB(0.10, 0.11, 0.12) if lum > 0.5 else c.setFillColorRGB(1, 1, 1)
            c.setFont(f, 9)
            c.drawCentredString(x + size / 2, yy - size + 18, str(r["level"]))
            c.setFont(f, 6.2)
            c.drawCentredString(x + size / 2, yy - size + 8, r["hex"])
            c.setFillColorRGB(0.36, 0.38, 0.41)
            c.setFont(f, 6.0)
            c.drawCentredString(x + size / 2, yy - size - 8, r["name"].replace("color/", ""))
            c.setFillColorRGB(0.10, 0.11, 0.12)
        return y - ((len(members) + per_row - 1) // per_row) * (size + 26)

    # 第 1 页：品牌色
    newpage("05 色彩系统 · 品牌色")
    c.setFont(f, 9)
    c.setFillColorRGB(0.36, 0.38, 0.41)
    c.drawString(46, H - 78, "共 %d 个颜色变量，Figma 集合名 color；10 级体系里第 6 级为基准色。"
                              % len(rows))
    c.setFillColorRGB(0.10, 0.11, 0.12)
    y = H - 100
    for key, label in [("brand", "主色 color/brand/1-10"),
                       ("brand-secondary-1", "辅助色 1 color/brand-secondary-1/1-10"),
                       ("brand-secondary-2", "辅助色 2 color/brand-secondary-2/1-10"),
                       ("brand-accent", "强调色 color/brand-accent/1-10")]:
        c.setFont(f, 10.5)
        c.drawString(46, y, label)
        y -= 12
        mem = [r for r in rows if r["group"] == key]
        y = swatch_row(mem, y - 4)
        y -= 16

    # 第 2 页：中性色 + 语义色
    newpage("05 色彩系统 · 中性色与语义色")
    y = H - 90
    c.setFont(f, 10.5)
    c.drawString(46, y, "中性色 color/neutral/1-14（文字、边框、分割线与背景）")
    mem = [r for r in rows if r["group"] == "neutral"]
    y = swatch_row(mem, y - 16, per_row=14, size=32, gap=5)
    y -= 26
    for key, label in [("success", "成功 color/success/1-10"),
                       ("warning", "警告 color/warning/1-10"),
                       ("error", "错误 color/error/1-10"),
                       ("info", "信息 color/info/1-10")]:
        c.setFont(f, 10.5)
        c.drawString(46, y, label)
        y -= 12
        mem = [r for r in rows if r["group"] == key]
        y = swatch_row(mem, y - 4)
        y -= 14

    # 第 3 页：对比度表
    newpage("对比度表（正文 ≥ 4.5:1，大字号与图形 ≥ 3:1）")
    c.setFont(f, 9)
    c.setFillColorRGB(0.36, 0.38, 0.41)
    c.drawString(46, H - 78, "共 %d 组；不达标一律标「禁止」并给出同族替代档位。"
                              % len(contrast_rows))
    c.setFillColorRGB(0.10, 0.11, 0.12)
    cols = [(46, "编号"), (86, "用途"), (140, "前景 token"), (258, "背景 token"),
            (372, "对比度"), (416, "阈值"), (452, "判定"), (500, "替代档位")]
    y = H - 96
    c.setFont(f, 8)
    c.setFillColorRGB(0.90, 0.92, 0.94)
    c.rect(44, y - 4, W - 88, 14, stroke=0, fill=1)
    c.setFillColorRGB(0.10, 0.11, 0.12)
    for x, t in cols:
        c.drawString(x, y, t)
    y -= 16
    for r in contrast_rows:
        if y < 70:
            c.showPage()
            page[0] += 1
            head("对比度表（续）")
            y = H - 96
            c.setFont(f, 8)
            for x, t in cols:
                c.drawString(x, y, t)
            y -= 16
        c.setFont(f, 7.6)
        c.drawString(46, y, r["id"])
        c.drawString(86, y, r["usage"])
        c.drawString(140, y, r["fg_token"].replace("color/", ""))
        c.drawString(258, y, r["bg_token"].replace("color/", ""))
        c.drawRightString(408, y, "%.2f:1" % r["ratio"])
        c.drawRightString(444, y, "%.1f" % r["threshold"])
        if r["verdict"] == "通过":
            c.setFillColorRGB(0.06, 0.62, 0.43)
        else:
            c.setFillColorRGB(0.86, 0.15, 0.15)
        c.drawString(452, y, r["verdict"])
        c.setFillColorRGB(0.10, 0.11, 0.12)
        sug = r["suggestion"].replace("改用 color/", "")
        c.drawString(500, y, sug[:34])
        y -= 12.2

    # 第 4 页：使用比例 + 示范版面 + 屏印说明
    newpage("版面使用比例与示范")
    y = H - 92
    x = 46
    total_w = W - 92
    palette = [(0.89, 0.91, 0.93), (0.82, 0.85, 0.87), (0.12, 0.44, 0.92),
               (0.96, 0.62, 0.04), (0.42, 0.31, 1.00), (0.91, 0.35, 0.05)]
    for u, col in zip(usage_ratio(), palette):
        bw = total_w * u["比例"] / 100.0
        c.setFillColorRGB(*col)
        c.rect(x, y - 18, bw, 18, stroke=0, fill=1)
        if u["比例"] >= 5:
            dark = sum(col) / 3 < 0.6
            c.setFillColorRGB(1, 1, 1) if dark else c.setFillColorRGB(0.10, 0.11, 0.12)
            c.setFont(f, 7.5)
            c.drawCentredString(x + bw / 2, y - 13, "%d%%" % u["比例"])
        x += bw
    y -= 30
    c.setFillColorRGB(0.10, 0.11, 0.12)
    c.setFont(f, 8.4)
    for u in usage_ratio():
        c.drawString(46, y, "· %s：%d%%　%s" % (u["类别"], u["比例"], u["说明"]))
        y -= 13
    y -= 8
    c.setFont(f, 11)
    c.drawString(46, y, "示范版面")
    y -= 16
    c.setStrokeColorRGB(0.82, 0.85, 0.87)
    c.rect(46, y - 116, W - 92, 116, stroke=1, fill=0)
    c.setFont(f, 9.5)
    c.drawString(58, y - 20, "会员空间 · 资源看板")
    c.setFont(f, 7.6)
    c.setFillColorRGB(0.29, 0.30, 0.31)
    c.drawString(58, y - 34, "本周新增 12 条资源 · 待对接 4 条")
    bx = 58
    for label, col in [("发布需求", (0.12, 0.44, 0.92)), ("确认对接", (0.06, 0.62, 0.43)),
                       ("立即报名", (0.91, 0.35, 0.05))]:
        c.setFillColorRGB(*col)
        c.roundRect(bx, y - 62, 66, 18, 3, stroke=0, fill=1)
        c.setFillColorRGB(1, 1, 1)
        c.setFont(f, 8)
        c.drawCentredString(bx + 33, y - 56, label)
        bx += 76
    c.setFillColorRGB(0.29, 0.30, 0.31)
    c.setFont(f, 7.4)
    c.drawString(58, y - 80, "中性色 76% 承载大面积阅读；主色 12% 只落在主按钮与选中态；")
    c.drawString(58, y - 92, "语义色 7% 仅用于状态提示；强调色硬上限 1%，本版面只用在一处。")
    y -= 132
    c.setFillColorRGB(0.10, 0.11, 0.12)
    c.setFont(f, 11)
    c.drawString(46, y, "屏幕色与印刷色的偏差处理")
    y -= 15
    c.setFont(f, 8.2)
    for line in [
        "1) 屏幕侧以 sRGB 为准，本表 HEX / RGB / HSL 均为 sRGB 值；Figma 变量直接落 HEX。",
        "2) 印刷侧用 CMYK 四色值换算为 Lab，与本表 Lab 列比对，色差按 CIEDE2000 计。",
        "3) 判定口径：ΔE00 ≤ %.1f 视为一致；> %.1f 必须调整 CMYK 并重新打样，直到达标。"
        % (2.0, 2.0),
        "4) 专色参考列（SP-xx-yy）是内部编号，实际印刷以打样确认为准，不用屏幕色直接付印。",
        "5) 同色在不同纸基上会有偏移，浅档（1~3 级）最敏感，浅档颜色建议只用屏幕与数码印刷。",
    ]:
        c.drawString(46, y, line)
        y -= 13
    c.showPage()
    c.save()
    return page[0]
