# X-Argus：f15 末尾 4 字节与 2×khronos varint 末尾 4 字节（2026-10-16）

只回答一件事：f15 载荷的最后 4 字节，是否等于该 khronos 的 2× varint 的最后 4 字节。两个 khronos 都要这 4 字节全同才算成立。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不重跑 `parse_message`。不重跑 `encode_varint`。不改用最后 5 字节或最后 3 字节。不对 f3、f31 做同样的末尾比较。

整段比较已经在 `docs/ARGUS_FRAME_VARY_VARINT.md` 关闭：f3、f15、f31 的整段载荷都不是 khronos 的 varint，也不是 2×khronos 的 varint。本轮不重开整段比较。

证据类型：f15 载荷与两段 2× varint 都取自 `docs/ARGUS_FRAME_VARY_VARINT.md` 已写出的 hex。强度：下表字节是把这些 hex 按每 2 个字符切成 1 字节后，取各自最后 4 字节的原文。没有重抽帧，没有重跑解析。

## 用上的 hex

| khronos | 2× varint | f15 载荷 |
|---:|---|---|
| 1791584032 | `c09ccbac0d` | `0f084210042002309c0238929ccbac0d` |
| 1791584222 | `bc9fcbac0d` | `0f083a1006200230a002388c9fcbac0d` |

2× varint 各 10 个十六进制字符，5 字节。f15 载荷各 32 个十六进制字符，16 字节。比较窗口固定为各自最后 4 字节。

## 末尾 4 字节

khronos `1791584032`：2× varint `c0 9c cb ac 0d` 的最后 4 字节是 `9c cb ac 0d`。f15 `0f 08 42 10 04 20 02 30 9c 02 38 92 9c cb ac 0d` 的最后 4 字节是 `9c cb ac 0d`。

| 字节序 | f15 末尾 | 2× varint 末尾 | 相同 |
|---:|---|---|---|
| 0 | `9c` | `9c` | 是 |
| 1 | `cb` | `cb` | 是 |
| 2 | `ac` | `ac` | 是 |
| 3 | `0d` | `0d` | 是 |

khronos `1791584222`：2× varint `bc 9f cb ac 0d` 的最后 4 字节是 `9f cb ac 0d`。f15 `0f 08 3a 10 06 20 02 30 a0 02 38 8c 9f cb ac 0d` 的最后 4 字节是 `9f cb ac 0d`。

| 字节序 | f15 末尾 | 2× varint 末尾 | 相同 |
|---:|---|---|---|
| 0 | `9f` | `9f` | 是 |
| 1 | `cb` | `cb` | 是 |
| 2 | `ac` | `ac` | 是 |
| 3 | `0d` | `0d` | 是 |

两个 khronos 都是 4 字节全同。这一项成立。

## 边界

这只是 f15 末尾 4 字节与已知 2×khronos varint 末尾 4 字节相同。f15 整段仍没有公式。整段载荷仍然不是这条 varint。没有改用最后 5 字节。没有改用最后 3 字节。没有对 f3、f31 做末尾比较。

## 未改动

`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
