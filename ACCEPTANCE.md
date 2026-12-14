# 验收说明（ACCEPTANCE）

本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，
下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。

复跑：`python tools/gen.py && python tools/verify.py`

【验收证据（四元组）】

AC1 原文：Figma 的 color 变量集合共 94 个变量：品牌色 4 × 10、中性色 14、语义色 4 × 10
判定方式：按 Figma 变量集合逐条数：总数为 94；四支品牌色各 10 级、中性色 1..14 连续 14 级、四类语义色各 10 级；94 个变量名互不重复且没有工单之外的支系。另用「变量名集合 与 色值表变量名集合 互为子集」做第二条独立核对，并逐字确认工单举例的 color/brand/6、color/neutral/13、color/success/6 三个名字都存在。反向对照：若把某支品牌色只生成 9 级，逐支计数那条必须变红，而不是总数从 94 变成 93 就放过。
复核命令：python tools/verify.py   （逐条看 [AC1] 行；或 python -m pytest -v -k ac1）
实际输出原文：
[PASS] [AC1] 变量总数等于工单要求的 94 | 变量数=94 期望=94
[PASS] [AC1] 品牌色四支各 10 级 | 逐支计数={"brand": 10, "brand-secondary-1": 10, "brand-secondary-2": 10, "brand-accent": 10} 期望每支=10
[PASS] [AC1] 语义色四类各 10 级 | 逐类计数={"success": 10, "warning": 10, "error": 10, "info": 10} 期望每类=10
[PASS] [AC1] 中性色 14 级 | 中性色级数=14 期望=14
[PASS] [AC1] 中性色档位恰为 1..14 连续无缺 | 档位=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
[PASS] [AC1] 94 个变量名互不重复 | 去重后=94 原始=94
[PASS] [AC1] 没有工单之外的多余支系 | 多余支系=无
[PASS] [AC1] Figma 集合名为 color | collection='color'
[PASS] [AC1] 94 个变量 resolvedType 全为 COLOR 且值含 r/g/b/a 四键 | 类型错=0 个 值缺键=0 个 首个='COLOR'
[PASS] [AC1] 工单点名的三个变量名逐字存在 | 逐个存在={'color/brand/6': True, 'color/neutral/13': True, 'color/success/6': True}

AC2 原文：色值表中每个颜色都有 HEX、RGB、HSL、CMYK 四套数值
判定方式：路径一：直接读 docs/color_table.csv，逐行断言 HEX/RGB/HSL/CMYK 四个字段都非空、HEX 合 ^#[0-9A-F]{6}$。路径二（不同源）：只取该行 HEX，用 pkg/color.py 重新算出 rgb()/hsl()/cmyk() 三个字符串，与表里既有字符串逐字相等——表里那三列不是从这里生成的，所以两条路径一旦有一边换算写错就会当场对不上。压边界：纯黑与纯白（CMYK 的 k=100% 分支）、浅档（第 1 级 C≈0.02）都在 94 行里。反向对照：若把 HSL 的百分比符号漏掉，逐字相等那条必须变红，而不是只看非空就算过。
复核命令：python tools/verify.py   （逐条看 [AC2] 行；或 python -m pytest -v -k ac2）
实际输出原文：
[PASS] [AC2] 色值表行数等于 94 | 行数=94 期望=94
[PASS] [AC2] 色值表变量名与 Figma 变量逐名相同 | 表内=94 变量集合=94 差集=空
[PASS] [AC2] 94 行每行 HEX/RGB/HSL/CMYK 四套数值都非空 | 四套齐全=94 行 缺项=0 行 逐对象取值=brand=#1F6FEB|rgb(31, 111, 235)|hsl(216, 84%, 52%)|87/53/0/8 brand-secondary-1=#6B4EFF|rgb(107, 78, 255)|hsl(250, 100%, 65%)|58/69/0/0 brand-secondary-2=#0E9F6E|rgb(14, 159, 110)|hsl(160, 84%, 34%)|91/0/31/38 brand-accent=#E8590C|rgb(232, 89, 12)|hsl(21, 90%, 48%)|0/62/95/9 success=#16A34A|rgb(22, 163, 74)|hsl(142, 76%, 36%)|87/0/55/36 warning=#F59E0B|rgb(245, 158, 11)|hsl(38, 92%, 50%)|0/36/96/4 error=#DC2626|rgb(220, 38, 38)|hsl(0, 72%, 51%)|0/83/83/14 info=#0EA5E9|rgb(14, 165, 233)|hsl(199, 89%, 48%)|94/29/0/9
[PASS] [AC2] HEX 全部为 #RRGGBB 大写六位 | 合规=94 行 不合规=0 行
[PASS] [AC2] 从 HEX 独立重算 RGB/HSL/CMYK 与表内字符串逐字相等 | 逐字相等=94 行 不一致=0 行 []
[PASS] [AC2] 每个颜色都有印刷专色参考编号 | 有专色参考=94 行 缺=0 行

AC3 原文：对比度表不少于 30 组，正文组合全部不低于 4.5:1 或已标为禁止
判定方式：路径一：数对比度表行数并逐组判：正文组 ratio ≥ 4.5 或 verdict = 禁止；大字号与图形组 ratio ≥ 3.0 或 verdict = 禁止。路径二（不同源）：只取该组的两个 HEX，用 WCAG 相对亮度公式重新算对比度，与表里 ratio 列比对，偏差 > 0.005 即失败。另断言「verdict 与 threshold 是由 ratio 实算出来的」：逐组核对 verdict 当且仅当 ratio < 阈值时为禁止，防止把判定写死成一列常量。压边界：43 组里有 6 组落在阈值下方并被标禁止（如 color/info/7 配白底 4.32:1、color/neutral/4 配白底 1.89:1），这 6 组必须都给出同族替代档位且替代档位自身达标。反向对照：把正文阈值从 4.5 改成 4.0，则 4.32:1 那组会从「禁止」变「通过」，「正文组合全部不低于 4.5:1 或已标为禁止」这条必须变红。
复核命令：python tools/verify.py   （逐条看 [AC3] 行；或 python -m pytest -v -k ac3）
实际输出原文：
[PASS] [AC3] 对比度表不少于 30 组（逐组统计） | 组数=43 下限=30 逐组标禁止的实测值=C16=4.32:1 C30=2.10:1 C36=2.71:1 C37=2.10:1 C39=1.89:1 C40=2.39:1
[PASS] [AC3] 正文组合全部不低于 4.5:1 或已标为禁止 | 正文组数=25 达标=24 标禁止=1 漏标=0 []
[PASS] [AC3] 大字号与图形组合全部不低于 3:1 或已标为禁止 | 大字号与图形=18 组 达标=13 标禁止=5 漏标=0
[PASS] [AC3] 判定与阈值由对比度实算得出，不是写死的 | 自洽=43 组 不自洽=0 组 []
[PASS] [AC3] 每个禁止组合都给出同族替代档位 | 禁止组=6 有替代=6 无替代=0
[PASS] [AC3] 对比度表引用的 token 全部存在于变量集合 | 引用 token 种类=26 未定义=0 []
[PASS] [AC3] 从两个 HEX 独立重算的对比度与表中数值一致 | 一致=43 组 偏差>0.005=0 组 []

AC4 原文：抽查 4 个品牌色第 6 级，变量值与色值表 HEX 完全一致
判定方式：路径一：从 tokens/figma_variables.json 里取 4 个品牌色的 color/<支>/6，把 Figma 的 0..1 浮点 RGBA 四舍五入回 #RRGGBB。路径二（不同源）：从 docs/color_table.csv 里取同名的 HEX 列。两者逐字符比对（不是比数值近似）。再补两条：tokens.json 里同样的 4 个值也要一致；八支基准色（4 品牌 + 4 语义）的第 6 级要逐字符等于 data/spec.json 给的原始色。反向对照：把某个变量值的手改一位十六进制，第一条必须变红；只比「值差不多」不比逐字符是抓不到这种一位错的。
复核命令：python tools/verify.py   （逐条看 [AC4] 行；或 python -m pytest -v -k ac4）
实际输出原文：
[PASS] [AC4] 4 个品牌色第 6 级变量值与色值表 HEX 完全一致（逐支核对） | 逐支取值=color/brand/6=#1F6FEB(变量)/#1F6FEB(表) color/brand-secondary-1/6=#6B4EFF(变量)/#6B4EFF(表) color/brand-secondary-2/6=#0E9F6E(变量)/#0E9F6E(表) color/brand-accent/6=#E8590C(变量)/#E8590C(表)
[PASS] [AC4] tokens.json 里同样 4 个值与色值表一致 | 不一致=0 个
[PASS] [AC4] 八支基准色第 6 级逐字符等于 spec 给定色 | 八支={"brand": "#1F6FEB", "brand-secondary-1": "#6B4EFF", "brand-secondary-2": "#0E9F6E", "brand-accent": "#E8590C", "success": "#16A34A", "warning": "#F59E0B", "error": "#DC2626", "info": "#0EA5E9"} 不一致=0

## 范围类证据（非 AC，属交付物完整性）

复核命令：python tools/verify.py   （看 [范围] 行）
实际输出原文：
[PASS] [范围] 专色参考编号 94 个互不重复（同族同档唯一） | 编号数=94 去重后=94 重号=无
[PASS] [范围] 每支色阶内（彩度不低于 0.03 的档位）色相极差不超过 2 度 | 极差逐支={"brand": 0.74, "brand-secondary-1": 0.86, "brand-secondary-2": 0.86, "brand-accent": 1.3, "success": 0.55, "warning": 1.65, "error": 0.87, "info": 0.87} 最大=1.65 度 排除的近灰档={"brand": ["1(C=0.021)"], "brand-secondary-1": ["1(C=0.021)"], "brand-accent": ["1(C=0.019)"], "warning": ["1(C=0.017)"], "error": ["1(C=0.021)"], "info": ["1(C=0.017)"]}
[PASS] [范围] 10 级色阶亮度严格单调递减（第 1 级最浅、第 10 级最深） | 八支单调=8 破坏单调=0 []
[PASS] [范围] 版面使用比例合计为 100% | 逐项=[62, 14, 12, 7, 4, 1] 合计=100
[PASS] [范围] CIEDE2000 与 Sharma 标准向量逐组一致 | 标准向量=10 组 一致=10 偏差超限=0
[PASS] [范围] WCAG 对比度与标准取值一致 | 标准组=3 偏差超限=0 []
[PASS] [范围] docs/color_index.json 与 Figma 变量逐名同值（94 条） | 索引条数=94 不一致=0 []
[PASS] [范围] 两个 __init__.py 都在且非空（打包与 gitignore 不得误排除） | 逐项=pkg/__init__.py=10 tests/__init__.py=0
[PASS] [范围] 工单点名的交付物逐项存在且达到最小体积 | 逐项=color_table.csv=13772 color_table.xlsx=18303 contrast_table.csv=4914 05_color_system.pdf=15202 05_color_system.html=28507 figma_variables.json=27561 tokens.json=9805 README.md=4877 ACCEPTANCE.md=10004 DATA_PROVENANCE.md=2873 缺项=0 []
[PASS] [范围] 文本交付件全部为纯 LF（无 CR 字节） | 受检文件=39 含 CR=0 []
[PASS] [范围] 规范页 PDF 页数不少于 4 且中文可提取 | 页数=4 中文可提取=True 提取字符=5204
[PASS] [范围] ACCEPTANCE.md 收齐全部证据行（含范围类） | 文档内证据行=40 本次断言=37 其中范围类=14
[PASS] [范围] 单元测试全部通过且计数自洽 | PASSED 行=56 passed 汇总=56 FAILED 行=0 退出码=0
[PASS] [范围] 重跑 gen.py 后全部产物一致（文本逐字节 / xlsx 逐单元格） | 产物=12 个 变化=0 个 []

## 变异测试

复核命令：python tools/mutate.py
说明：逐条改坏 `pkg/` 下的关键判定，断言必须变红；改坏后源码会被还原，
并在前后比对交付树 sha256 以证明没有残留。实际输出见 `docs/verify_mutate.log`。
