# X-Argus：f15 第 1 字节到末尾交给现成 parse_message（2026-10-16）

只回答一件事：两段 f15 去掉第 0 字节后的 15 字节，现成 `tk_argus_frame_fields.parse_message` 是否吃完。吃完则列出函数返回的字段号、wire type、载荷 hex。不连设备。不调用 IDA。不改已有脚本。不新写解析器。不改 `sign_argus`。不改字段边界。不换起点。不把末尾改成 5 字节或 3 字节。

已证实的末尾 4 字节对照仍以 `docs/ARGUS_FRAME_F15_TAIL.md` 为准：1791584032 的末尾 4 字节是 `9ccbac0d`，1791584222 的末尾 4 字节是 `9fcbac0d`。整段 f15 仍没有公式。本轮不重测末尾长度。

证据类型：对 `docs/ARGUS_FRAME_VARY_VARINT.md` 已写出的两段 f15 hex，各丢掉第 0 字节后，调用 `projects/tiktok/scripts/tk_argus_frame_fields.py` 的 `parse_message`。解释器是项目 `.venv\Scripts\python.exe`。强度：下表是该函数这次返回的 `(fields, consumed)`。没有重抽帧。

## 输入

两段第 0 字节都是 `0f`，整段都是 16 字节。交给 `parse_message` 的是第 1 字节到末尾，各 15 字节。

| khronos | 整段 f15 | 交给 parse_message 的 15 字节 |
|---:|---|---|
| 1791584032 | `0f084210042002309c0238929ccbac0d` | `084210042002309c0238929ccbac0d` |
| 1791584222 | `0f083a1006200230a002388c9fcbac0d` | `083a1006200230a002388c9fcbac0d` |

## 返回值

`parse_message` 实际返回 `(fields, consumed)`。元组里没有停止原因。

| khronos | 输入长度 | consumed | 吃完 |
|---:|---:|---:|---|
| 1791584032 | 15 | 15 | 是 |
| 1791584222 | 15 | 15 | 是 |

两条都吃完。没有停下，所以没有停止偏移。

## 1791584032 的字段

`fields` 共 5 项。wire type 是返回里的 `wt`。载荷 hex 是返回里的 `payload`。`start`、`end` 是返回里的原边界。

| 字段号 | wire type | 载荷 hex | start | end |
|---:|---:|---|---:|---:|
| 1 | 0 | `42` | 0 | 2 |
| 2 | 0 | `04` | 2 | 4 |
| 4 | 0 | `02` | 4 | 6 |
| 6 | 0 | `9c02` | 6 | 9 |
| 7 | 0 | `929ccbac0d` | 9 | 15 |

## 1791584222 的字段

`fields` 共 5 项。列与上表相同，都是这次返回值。

| 字段号 | wire type | 载荷 hex | start | end |
|---:|---:|---|---:|---:|
| 1 | 0 | `3a` | 0 | 2 |
| 2 | 0 | `06` | 2 | 4 |
| 4 | 0 | `02` | 4 | 6 |
| 6 | 0 | `a002` | 6 | 9 |
| 7 | 0 | `8c9fcbac0d` | 9 | 15 |

## 边界

这只说明这两段 15 字节能被现成 `parse_message` 当一层消息读完：`consumed` 等于输入长度。没有改字段边界。没有换起点。没有把末尾改成 5 字节或 3 字节。第 0 字节 `0f` 没有进入这次解析。f15 整段仍没有公式。这里不声称 f15 已纯算。

## 未改动

`sign_argus` 没有改。已有脚本没有改。没有新写解析器。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
