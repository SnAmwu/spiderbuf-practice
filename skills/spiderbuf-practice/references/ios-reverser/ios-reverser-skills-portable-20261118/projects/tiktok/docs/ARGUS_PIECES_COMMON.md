# pieces 跨日公共前后缀（2026-10-15）

## 结论

本轮不再要求第三个日历日。从 `20261014` 取两个 X-Argus 集合不同的 harvest 目录，从 `20261015` 取一个目录，各 1 条 `len(pieces)=459` 且互不相同的 X-Argus。公共前缀 0 字节，公共后缀 0 字节。两者都短于 8 字节，不标候选常量，不写常量 hex。取样和字节核对见文末「两日三目录」。

整条 token 仍未纯算。没有由 query、body、khronos、显式 rand#2、rand#3 逐字节生成的未见真 token。

上一轮因为当时要求至少 3 个不同日期，而 harvest 报告只有 `20261014` 与 `20261015`，所以没有计算。下面的清点仍是那一次的目录统计。

## 清点

材料是 `artifacts/harvest_*/report.json`。`pieces` 用 `scripts/tk_argus_pure_final.py` 的 `parse_argus`，长度取 `len(pieces)`。这个长度与返回值里的 `pieces_len`、报告里已存的 `parsed.pieces_len` 逐条相同。

| 日期 | `report.json` | 可解析 token | pieces=459 | 其它长度 |
|---|---:|---:|---:|---|
| 20261014 | 101 | 232 | 209 | 283 有 21 条，299 有 2 条 |
| 20261015 | 159 | 567 | 567 | 无 |

解析失败 0。两列长度不一致 0。与报告内存的 `parsed.pieces_len` 不一致 0。

`harvest_20261014_024340_h4` 目录没有 `report.json`。`harvest_dataset.json` 有 262 条记录，日期仍是 20261014 共 103 条、20261015 共 159 条。比目录里的 `report.json` 多出的两条也在 20261014：

| 记录名 | 来源 | token 条数 |
|---|---|---:|
| `harvest_20261014_012017_seed25155` | `artifacts/tk20/tkdump_25155.log` | 1 |
| `harvest_20261014_h4_offline_h4` | `artifacts/harvest_20261014_024340_h4/.tkd` | 3 |

报告里 799 条 token 的 `X-Khronos` 换到 Asia/Shanghai 后，232 条落在 20261014，567 条落在 20261015。没有落到第三天。

`artifacts/r246_harvest.json` 是 2026-10-12 的 r4/body 对，里面没有 X-Argus。20261013 的 r3xx JSON 也不是 `harvest_*/report.json`。这两类都没有拿来补第三天。

## 上一轮停点

上一轮没有计算公共前缀或公共后缀，因为当时要求第三个日期，而第三个日期不存在。没有加第 4、第 5 条日期核对。

按目录名，每个已有日期的第一份含 pieces=459 的 `report.json` 当时只用来核对解析：

| 日期 | 文件 | 报告下标 | 日志 | 轮次 | khronos | `len(pieces)` |
|---|---|---:|---|---:|---:|---:|
| 20261014 | `artifacts/harvest_20261014_014357_h2/report.json` | 0 | `.tkd/tkdump.log` 第 18 行；轮标记在第 12 行 | 0 | 1791911977 | 459 |
| 20261015 | `artifacts/harvest_20261015_000232_h103/report.json` | 0 | `.tkd/tkdump.log` 第 13749 行；轮标记在第 13678 行，pid 52879 | 0 | 1791993758 | 459 |

`h103` 的 `tokens[0]` 是这份报告去重后留下的第一条，不是日志里更早、已经进过数据集的那些 X-Argus。上一轮没有使用 `harvest_20261015_123641_v79h260`。本轮也没有使用它。上一轮没有拿上表两条 pieces 做公共前后缀；本轮使用了 `h2` 的 `tokens[0]` 和 `h103` 的 `tokens[0]`，并另加 `harvest_20261014_031407_h5` 的 `tokens[0]`。

## 交付

query、body、khronos、显式 rand#2、rand#3 没有独立产生一条 token。整条 X-Argus 纯算未交付。未改 README。未改 `sign_argus`。未连设备。

## 两日三目录

取样规则：`artifacts/harvest_<日期>_*/report.json`，目录名升序。20261014 先跳过 `tokens` 为空的目录，再跳过与已选目录 X-Argus 集合完全相同的目录。每个入选目录只取报告顺序里第一条同时满足四点的记录：`tk_argus_pure_final.parse_argus` 的 `len(pieces)` 为 459、返回值里的 `pieces_len` 为 459、报告已存的 `parsed.pieces_len` 为 459、这条 X-Argus 字符串还没入选。20261015 用同一规则取 1 个目录。

20261014 按这个规则跳过两份：

| 目录 | 原因 |
|---|---|
| `harvest_20261014_012031_val1` | `tokens` 为空 |
| `harvest_20261014_021358_h3` | 12 条 X-Argus 与 `harvest_20261014_014357_h2` 逐条相同 |

入选三条。`h5` 的这条 X-Argus 不在 `h2` 的 12 条里面。三条 sha256 互不相同，三条 pieces 也互不相同。`h103` 是 20261015 按目录名排序的第一份 `report.json`。

| 日期 | 目录 | 下标 | khronos | sha256(X-Argus) | `len(pieces)` |
|---|---|---:|---:|---|---:|
| 20261014 | `harvest_20261014_014357_h2` | 0 | 1791911977 | `49e30c0d130319c2d054780ef202fb7d76a153644080c5549a5666c913015fce` | 459 |
| 20261014 | `harvest_20261014_031407_h5` | 0 | 1791917123 | `b749ed3dc3e01796244a02e05cca7aa7a5332f2f278e8098e0233a5d15022a44` | 459 |
| 20261015 | `harvest_20261015_000232_h103` | 0 | 1791993758 | `b1bf9b63acd0dcb911e819aa80e771aa638e5f1a6bb6d802c90787f9c4c8a9bd` | 459 |

三份 pieces 的最长公共前缀是 0 字节，最长公共后缀是 0 字节。三对两两比较的前缀和后缀也都是 0。首字节分别是 `2b`、`85`、`01`，末字节分别是 `a2`、`7a`、`d3`。没有长度达到 8 的公共段，所以不把任何 hex 标成候选常量。

这三条报告记录的字段只有 `X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`、`parsed`，没有 query，也没有 body。`sign_argus` 仍要求 pieces 或等价会话材料，url、params、khronos 不参与装配。本轮只比较了这三条 pieces 的两端，没有从 query、body、khronos、显式 rand#2、rand#3 生成整条 token，也没有未见真 token 的逐字节对拍。整条 X-Argus 纯算未交付。
