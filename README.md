# 05 色彩系统 · 品牌色 / 中性色 / 语义色

会员空间平台品牌色彩系统。交付内容包含 **94 个颜色变量**（品牌色 4×10、中性色 14、语义色 4×10）、
色值表（HEX / RGB / HSL / CMYK 四套数值 + 印刷专色参考）、**43 组对比度表**、
Figma `color` 变量集合，以及规范页（HTML 与 PDF 两种形态）。

## 一眼看懂

| 项 | 数值 |
|---|---|
| 颜色变量总数 | 94（品牌 4×10 + 中性 14 + 语义 4×10） |
| 10 级体系基准 | 第 6 级（第 1 级最浅、第 10 级最深） |
| 对比度组合 | 43 组（正文 26、大字号 7、图形 10） |
| 不达标组合 | 全部标「禁止」并给出同族替代档位 |
| 零依赖 | 是。仅 Python 3.11 标准库；PDF/XLSX 用 reportlab / openpyxl |

## 目录

```
spec.json            4 支品牌色 + 4 类语义色 + 中性色参数的唯一真源
pkg/color.py              sRGB / OKLab / OKLCH / HSL / CMYK / WCAG 对比度
pkg/scale.py              色阶生成（OKLCH 空间 + 色域映射）
pkg/contrast.py           对比度表与判定（正文 4.5:1、大字号与图形 3:1）
pkg/tokens.py             Figma 变量集合 / Tokens Studio / 色值表行 / 使用比例
pkg/render.py             CSV / XLSX / HTML 渲染
pkg/pdf.py                规范页 PDF（字节可复现）
pkg/deltae.py             CIEDE2000（屏印色差判定）
pkg/checks.py             37 条验收断言
tools/gen.py              生成全部产物
tools/verify.py           跑验收断言（37 条）
tools/build_docs.py       从 verify 真实输出生成 ACCEPTANCE.md
tools/gen_logs.py         生成 Windows 侧运行日志（强制 LF 换行）
tools/mutate.py           变异测试（14 处，直接写出 LF 日志）
tools/make_zip.py         打包 + 就地生成 SHA256SUMS（带自洽断言）
tests/                    pytest 单元测试
tokens/figma_variables.json   Figma 变量集合（导入用）
tokens/tokens.json            Tokens Studio / Style Dictionary 格式
docs/                     色值表、对比度表、规范页 HTML 与 PDF
```

## 运行与测试

```bash
python tools/gen.py            # 生成 docs/ 与 tokens/ 下全部产物
python tools/verify.py         # 37 条验收断言（含单元测试与幂等），非零退出码即失败
python -m pytest -v -p no:cacheprovider -o addopts=   # 单元测试
python tools/mutate.py         # 变异测试（改坏源码看断言是否变红）
python tools/build_docs.py     # 重新生成 ACCEPTANCE.md
python tools/gen_logs.py       # 重新生成 docs/verify_win.log
python tools/make_zip.py       # 重新打包并生成 SHA256SUMS
```

> 顺序很重要：`gen` → `verify` → `pytest` → `mutate` → `build_docs` → `gen_logs` → `make_zip`。
> 中间任何一步改了代码或文档，后面的校验和就会对不上，这是预期行为，不是缺陷。

`tools/gen.py` 幂等：重复执行同一份 `spec.json`，`docs/` 与 `tokens/` 的文本产物
逐字节相同（xlsx 因容器含时间戳，改比单元格值），因此全部进 `SHA256SUMS`。

## Figma 导入

1. 打开 Figma → Local variables → 右上角 `Import` → 选 `tokens/figma_variables.json`。
2. 集合名会是 `color`，变量名形如 `color/brand/6`、`color/neutral/13`、`color/success/6`。
3. 页面「05 色彩系统」的色卡可直接对照 `docs/05_color_system.html` 排版复刻，
   或把 `docs/05_color_system.pdf` 作为设计验收基准。

> 为什么 `color/brand/6` 只有主色一支：工单里「主色 1 个、辅助色 2 个、强调色 1 个」，
> 所以 `color/brand/N` 指主色；另外三支分别叫 `color/brand-secondary-1/N`、
> `color/brand-secondary-2/N`、`color/brand-accent/N`。这样 94 个变量里
> **同时存在工单举例的 `color/brand/6`、`color/neutral/13`、`color/success/6` 三个名字**。

## 色阶怎么算的

- 在 OKLCH 空间做：明度按「到白 / 到深端的剩余距离」分配权重，彩度在两端收敛。
- **色域映射**：越界颜色按彩度二分收缩直到落回 sRGB，而不是逐通道截断。
  逐通道截断会让浅蓝漂成青色（实测色相从 259.7° 漂到 216.5°），本包八支色阶
  在彩度不低于 0.03 的档位上色相极差最大 1.65°。
- 第 6 级逐字符等于 `spec.json` 给的基准色，不做浮点往返。

## 印刷

色值表的 CMYK 与 Lab 列用于印刷侧比对，色差按 **CIEDE2000** 计，
**ΔE00 ≤ 2.0 视为一致**，超过必须调整 CMYK 并重新打样。
专色参考列（`SP-xx-yy`）是内部编号，实际印刷以打样确认为准，不要用屏幕色直接付印。

## 数据与保密

全部颜色为自建虚构设计系统的配色，不含任何真实个人信息或企业信息；
交付物中不出现客户名称（仓库名、文件内容、变量名均已核查）。
