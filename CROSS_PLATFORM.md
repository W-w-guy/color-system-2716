# 跨平台验证记录（CROSS_PLATFORM）

## 结论

| 项 | Windows 10 / Py 3.11.7 | Ubuntu / Py 3.12.3 | 一致性 |
|---|---|---|---|
| `tools/gen.py` 退出码 | 0 | 0 | 一致 |
| `tools/verify.py` | 37/37 PASS | 37/37 PASS | 一致 |
| `pytest` | 56 passed | 56 passed | 一致 |
| `tools/mutate.py` | 抓到 14 / 漏检 0 / 失效 0 | 未跑（见下） | — |
| 交付 zip sha256 | 见交付说明 | 见交付说明 | **逐字节相同** |
| 产物逐字节比对 | — | — | **7/7 完全相同** |

## 产物 sha256 对照（同一份源码、两个平台各自重跑 gen.py 后取值）

| 产物 | 两平台是否相同 |
|---|---|
| `docs/color_table.csv` | 相同 `cf7355ef…` |
| `docs/contrast_table.csv` | 相同 `5ad190e1…` |
| `docs/05_color_system.pdf` | 相同 `be224efc…` |
| `docs/05_color_system.html` | 相同 `1a14e7a5…` |
| `tokens/figma_variables.json` | 相同 `8f937af2…` |
| `tokens/tokens.json` | 相同 `84554f2d…` |
| `docs/color_index.json` | 相同 `7f606e53…` |
| `docs/color_table.xlsx` | **不相同**（见下） |

「两平台各自重跑一遍生成器、产物逐字节相同」比「日志看起来一样」是强得多的证据：
它同时证明了算法确定、无随机数、无本地时区/本地化依赖。

## 为什么 xlsx 不比字节

`openpyxl` 写出的 `.xlsx` 本质是 zip 容器，其中每个条目带**本地时间戳**与
**平台相关的 `create_system` 字段**。即使同一台机器连跑两次，字节也会不同
（实测 Windows 侧 18302→18303 字节）。

处理办法：
1. `.xlsx` **不参与字节级校验和**（`SHA256SUMS` 里没有它）；
2. 改比**单元格值**——`tools/verify.py` 的幂等断言对 xlsx 取全部单元格做哈希，
   值一致才算通过；
3. 色值表的完整数据在 `docs/color_table.csv` 里，那份是纯文本、两平台逐字节相同，
   可以直接拿来比对。

## PDF 为什么可以进校验和

本包用 `reportlab` 的 `Canvas(..., invariant=1)` 生成 PDF：固定 `CreationDate`、
固定文档 ID、固定对象顺序、只用 `STSong-Light` 一个 CID 字体。因此**字节完全由我们的代码决定**，
同一份数据重跑得到同一个 sha256（实测两次生成 `be224efc…` 相同）。

这与「xlsx 进不了校验和」并不矛盾：判据是**产出物的字节是否完全由我们的代码决定**，
不是「格式是新是旧」。

## Ubuntu 侧没有跑变异测试的原因（如实说明）

`tools/mutate.py` 在 Windows 侧完整跑过 14 处变异（抓到 14 / 漏检 0 / 失效 0，
日志见 `docs/verify_mutate.log`）。Ubuntu 侧**没有重复跑**，原因是它要复制 14 份临时目录、
每份都执行一次 `gen.py + verify.py`，在虚拟机上耗时超过 10 分钟，而它验证的是
「改坏源码后断言会不会红」，与平台无关（副本是纯 Python 文件复制，不涉及编译）。

Ubuntu 侧实际跑的是：解压全新目录 → `gen.py` → `verify.py`（37/37）→ `pytest`（56 passed）
→ 产物 sha256 与 Windows 逐字节比对（7/7 相同）。这三步已经覆盖「本机绿、Ubuntu 红」
最常出问题的两类原因（换行符与本地化）。

如果需要在 Ubuntu 上补跑，命令是：

```bash
python3 tools/mutate.py
```

## 买家复跑步骤（干净机器）

```bash
# 1. 解压到一个全新空目录
unzip color_system_2716.zip -d color2716 && cd color2716

# 2. 生成全部产物
python tools/gen.py

# 3. 跑 37 条验收断言（含单元测试与幂等检查）
python tools/verify.py

# 4. 若要把产物校验和与包内记录比对
sha256sum -c SHA256SUMS      # 注意：SHA256SUMS 里不含 .xlsx 与 docs/verify_*.log
```

依赖：`reportlab`、`openpyxl`、`pypdf`（仅用于断言「PDF 中文可提取」）。
不装 `pypdf` 时那一条会失败——这是**如实反映**，不是环境问题。
