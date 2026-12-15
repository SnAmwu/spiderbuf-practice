# X-Argus：同一条记录上的齐全输入（2026-10-16）

本轮只数一件事：有多少条记录同时具备 query 原文、body 原始字节、khronos、rand#2、rand#3，并且这五项都在同一条记录上，另外还有一条完整 X-Argus。header 或 argus blob 都算完整 X-Argus。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不生成 token。没有再测 `head2_of_rand2`。

rand#2 是同一次 `randlog` 里第 2 次 `fn=rand`。rand#3 是紧跟着的下一次 `fn=rand`，中间不能插别的条目。`null`、缺失、以及 `sign` 的 `null` 参数都不算 body。Ladon 材料里名为 `body` 的 32 字节密文块不是请求 body。不能把不同文件里的字段拼成一条。

证据类型：直接读 `projects/tiktok/artifacts` 与 `projects/tiktok/docs` 里已点名的 JSON。`docs` 下的 JSON 只有 `AWEBuildInfo.json` 与 `cicd_commit_logs.json`，都不是签名记录。artifacts 里带 `"body"` 键的 JSON 已逐个看过。小于 8MB、文本里出现 `argus`、`randlog` 或 `"body"` 的 JSON 按记录拆开核对。`9a718dee` 的两份重放 JSON 整份读了顶层字段和 `randlog`。R301 的 18 条 `recs` 逐条看了 `params`。大于 8MB 的重放页没有 `"body"` 键，没有把页上的 0 当成 body。

## 齐全条数

**1 条。** 少于 3。离线材料里齐全记录少于 3，不能在不借字段的前提下做 3 条 holdout。

| 文件 | 哪一条 | khronos | rand#2 |
|---|---|---:|---|
| `artifacts/replay_snap_20261010_061324.json` | `9a718dee` 这一次签名。`replay_used_20261010_061324.json` 是同一次，不另计 | 1791584032 | `0x111077db` |

## `9a718dee`

按本轮给定，这条算齐，并已在文件里对上 query、khronos、两次 `rand` 和 X-Argus。

`replay_snap_20261010_061324.json` 的 `url` 在 `?` 之后是 `aid=1233&count=10`。顶层没有 `body` 键，也没有 `params`。body 用本轮给定的 16 个 `0x00`，不从别的签名搬。`headers["X-Khronos"]` 是 `1791584032`。`headers["X-Argus"]` 长 324 个 base64 字符，解码 242 字节。

`randlog` 9 条。`fn=rand` 在下标 4、5、6、7、8。第 2 次在下标 5，`r` 是 `0x111077db`。下标 6 仍是 `fn=rand`，`r` 是 `0x502cd39d`，中间没有别的条目。rand#3 是 `0x502cd39d`。

`replay_used_20261010_061324.json` 的 `headers["X-Khronos"]`、`X-Argus` 长度，以及下标 5、6 的两次 `rand`，与上面这份相同。它没有顶层 `url`，也没有 `body` 键。这是同一次签名的另一份落盘，不算第二条。

## R301

`artifacts/r301_argus_session_20261012_225026.json` 顶层只有 `recs`，18 条。本轮读了每条的 `params`，没有沿用「body 是空字节」的旧写法。

16 条的 `params` 是 `null`：下标 0–6 与 8–16。这不是 body 字节。

下标 7 与 17 的 `params` 是 `{"offset": "0", "source_type": "1"}`。这是两个字符串字段，不是 body 的原始字节。

18 条都没有 `body` 键。因此 18 条都不算齐全，尽管其中 17 条有 query、khronos、相邻的 rand#2/rand#3 和非空 `X-Argus`。下标 9 的 `randlog` 还是空列表。

## 其余已点名 JSON

下面这些都缺同一条记录上的 body 原始字节，没有计入：

- `arx_device_calls_20261010_094134.json`、`arx_device_calls2_20261010_122133.json`：有 query、khronos、`randlog` 和 `X-Argus`，没有 body 字段。
- `ladon_diff_20261010_121258.json`、`ladon_diff_20261010_121553.json`：有 khronos、`randlog` 和 `X-Argus`，记录上没有 query，也没有 body。
- `oracle_pairs_20261009_193052.json`、`r310_scenedump_20261013_*.json`：`params` 是 `null` 或 `offset`/`source_type` 字典，没有 `randlog`。
- `harvest_dataset.json`：token 键是 `X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`、`parsed`，没有 query，没有 body，没有 `randlog`。
- `r219_header_samples.json`、`r201_randassign.json`、`r327_dataset.json`：有 Argus 或 khronos，没有同一条上的 query 原文、body 字节和 `fn=rand` 的 rand#2/rand#3。`r327` 参数里的 `null` 不算 body。
- `live_sign_io_once.json`、`live_sign_io_mcp.json`：`body` 是 `null`。
- `tk_ladon_table.json`、`r246_harvest.json`、`r238_body_battery.json`、`r248_e2e_reuse.json`：名为 `body` 的值是 64 个十六进制字符的 Ladon 块，同一对象上没有 query、`randlog` 和 X-Argus。
- `r102b_iowatch.json`：`"t": "body"` 是单元内存，不是请求 body，旁边没有 query、khronos、`randlog` 和 X-Argus。

## 未改动

已有脚本没有改。`sign_argus` 没有调用。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。

## 同记录 Argus 与 body 再搜（2026-10-16）

本轮只在 `projects/tiktok` 的 json、md、txt、log 里找同一条记录：既有 X-Argus 或 argus blob，又有 body 的原始字节。`null`、缺失、小字典、R301 的 `params` 都不算。名为 `body` 的 64 个十六进制字符仍是 Ladon 块，不是请求 body。排除 `replay_snap_20261010_061324.json` 与 `replay_used_20261010_061324.json`。不读 Mach-O、id0，不读大于 20MB 的文件（81 个因体积跳过，没有打开）。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不生成 token。

**新找到 1 条。** 少于 2 条。这一条有 khronos，没有 `fn=rand`，不是齐全样本。加上已知的 `9a718dee`，齐全样本仍然是 1 条，少于 3。

| 文件 | 哪一条 | body 长度 | khronos 且至少两次 `fn=rand` |
|---|---|---:|---|
| `artifacts/tiktok需求.MD` | 第二个 JSON 对象。`path` 为 `/aweme/v1/commit/follow/user/`，`x-khronos` 为 `1791190352` | 86 | 否。`x-khronos` 在同一对象里；该文件没有 `fn=rand` |

`body` 是同一对象上的表单字符串，86 字节，不是 `null`，也不是 64 位十六进制。同一文件的第一个 JSON 对象有 `x-argus`，没有 `body` 键，不计入。`9a718dee` 仍是唯一齐全样本。

## 同对象五项再核（2026-10-16）

本轮只认同一对象里同时有这五项：query 或带 query 的 url、原始 body 字节、khronos、rand#2 与 rand#3、完整 X-Argus。body 必须是该对象上的 hex 或字节数组。`null`、缺失、以及只有 `offset`/`source_type` 的对象都不算。不从别的文件借，也不把对象外给定的 16 个 `0x00` 写进这条记录。`projects/tiktok/capture` 下 json 为 0。`projects/tiktok/artifacts` 下 1462 个 json 已按键扫过。上文点名的文件仍在。

**齐全条数：0。** 上一节的 1 条在这个标准下不成立。没有新的齐全记录。已有脚本没有改。没有生成 token。

`artifacts/replay_snap_20261010_061324.json` 整份是一个对象。`url` 为 `https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10`。`headers["X-Khronos"]` 为 `1791584032`。`headers["X-Argus"]` 长 324 个 base64 字符。`randlog` 9 条，`fn=rand` 在下标 4–8。第 2 次在下标 5，`r` 为 `0x111077db`。第 3 次在下标 6，`r` 为 `0x502cd39d`。该对象没有 `body`、`query`、`params`。五项里缺 body。`replay_used_20261010_061324.json` 仍是同一次的另一份落盘，不另计。

其余候选也缺项，没有凑成齐全记录：

| 文件 | 记录怎么认 | 同一对象里有什么 |
|---|---|---|
| `artifacts/r301_argus_session_20261012_225026.json` | `recs` 下标 0–17 | 多数有 url query、khronos、相邻 rand#2/rand#3、X-Argus。`params` 为 `null` 或只有 `offset`/`source_type`。缺 body |
| `artifacts/arx_device_calls_20261010_094134.json`、`arx_device_calls2_20261010_122133.json` | 带 `url`、`headers`、`randlog` 的对象 | 有 query url、khronos、randlog、X-Argus。缺 body |
| `artifacts/live_sign_io_mcp.json`、`live_sign_io_once.json` | 顶层对象 | 键在。`query`、`body`、`khronos`、`rand2`、`rand3` 为 `null`。mcp 的 `X-Argus` 也是 `null` |
| `artifacts/harvest_20261015_123641_v79h260/report.json` 及同批 `harvest_*/report.json` | `tokens[]` 里每个对象 | 有 `X-Khronos` 和完整 `X-Argus`。缺 query、body、rand#2、rand#3 |
| `artifacts/r313_combo_20261013_165500.json` 及 `r313_combo_*`、`r315_arxrva_*`、`r318_arx_*` | 带 `X-Argus` 与 `randlog` 的对象 | 有 khronos、randlog、X-Argus。缺 query/url 和 body |
| `artifacts/vm_re/h48_m1_corpus.json` | 数组里每个对象 | 只有 `rand3`，以及 pieces/head8/tail。缺 query、body、khronos、rand#2、完整 X-Argus |
| `artifacts/vm_re/h29_log_tokens.json` | 数组里每个对象 | 有 `rand3` 和 `ts`。缺 query、body、rand#2、完整 X-Argus |
| `artifacts/m1_head8_table.json`、`head8_table.json` | 数组里每个对象 | 有 `rand2` 和 `kh`。`rand3` 为 `null` 或没有该键。缺 query、body、rand#3、完整 token |
