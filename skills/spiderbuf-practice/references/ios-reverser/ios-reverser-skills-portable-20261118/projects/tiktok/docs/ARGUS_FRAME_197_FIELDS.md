# X-Argus：两段 197 字节明文的登记字段（2026-10-16）

本轮只核对事先登记的字段。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不新写 protobuf 解析器。不按字节滑动对齐。不做 R301-00。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

字段号只采用 `projects/tiktok/scripts/tk_argus_frame_fields.py` 的 `parse_message` 从缓冲第 0 字节读出的结果。`docs/ARGUS_FRAME_FROM_QUERY.md` 抽明文用的是同文件的 `frames_in_file`；那个函数在页窗口里换起点。本轮两段缓冲都已经定在第 0 字节，所以调用 `parse_message`。

证据类型：对两条已经按既有路径取出的 197 字节缓冲，各调用一次现成 `parse_message`。强度：下面的长度、字段号、载荷和停止位置都是这一次运行的返回值。提取器没有返回的字段没有补值。整条 X-Argus 仍未从 query 纯算出来。

## 两条缓冲

A 来自 `tk_argus_s1_undo.load_replay()`，也就是 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0`。

B 来自 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[1]`。`samples_r301()` 给出的名字是 `R301-01`。`pay` 用 `tk_argus_pure_final` 里已经写出的 `aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`。送进 undo 的是整段 `untransform(pay[9:-18])`。undo 用 `tk_argus_s1_undo.frame_from_s1` 的第一返回值。rand#2 是该条 `randlog` 里 `fn == "rand"` 的第 2 次，并与同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数核对。名为 `s1` 的 189 字节字段没有送进 undo。

| 缓冲 | 长度 | 第 0 字节 | 身份 |
|---|---:|---|---|
| A | 197 | `0x08` | sha256-16 `9a718deef15be771` |
| B | 197 | `0x08` | 路径标记与 `docs/ARGUS_UNDO_ON_FULL.md` 的 R301-01 一致 |

A 的前 16 字节是 `08d2a4808204100218b4f7cbbe072204`。B 的前 16 字节是 `0836e618b82e5d8a635c0eb6f919e684`。

B 的路径标记：`raw` 226，`pay` 224，`untransform(pay[9:-18])` 长 197、第 0 字节 `0x64`，`parse_argus` 的 `s2` 与 `pay[9:-18]` 相同，rand#2 `0x7007cc35`，`pre0` `0xcb`，undo 结果长 197。`X-Khronos` 是 `1791816652`。`url` 在 `?` 之后是 `aid=1233&count=10`。

这些门禁都对上，才调用 `parse_message`。解释器是项目 `.venv` 的 `python.exe`。

## SM3 前 6 字节

`tk_sm3.sm3(b"aid=1233&count=10")` 的前 6 字节是 `5f88e41a6cec`。完整摘要是 `5f88e41a6cec9015a9ef722afaaaa78d64e48095f9952f4bf81cfde9d17074d0`。

登记的 f14 字节因此是 `7206` 接这 6 字节，即 `72065f88e41a6cec`。

`f12_f17_payload(1791816652)` 返回 `98cfe7ac0d`。对应整数是 `2 × 1791816652 = 3583633304`。这个 khronos 来自 R301-01，没有改用 A 的 khronos。

## A 上的字段号

`parse_message(A)` 返回 24 个字段，吃完 197 字节，`encode_message` 与 A 逐字节相同。

字段号是：1、2、3、4、5、6、8、9、10、11、12、13、14、15、17、20、21、23、25、28、29、30、31、33。

登记项在 A 上的提取器输出：

| 字段 | 偏移 | wire type | 线字节 `buf[start:end]` | `payload` | `val` |
|---|---|---:|---|---|---|
| f14 | 101..109 | 2 | `72065f88e41a6cec` | `065f88e41a6cec` | `5f88e41a6cec` |
| f12 | 87..93 | 0 | `60c09ccbac0d` | `c09ccbac0d` | 3583168064 |
| f17 | 126..133 | 0 | `8801c09ccbac0d` | `c09ccbac0d` | 3583168064 |

A 的 f14 线字节与 `72065f88e41a6cec` 相同。这只说明提取器在 A 上切出的就是文档已经认定的那段。B 的对照见下一节。

A 的 f12、f17 载荷是 `c09ccbac0d`。`docs/ARGUS_FRAME_FIELDS.md` 与 `docs/ARGUS_FRAME_FROM_QUERY.md` 认定这两个字段的载荷是 `varint(2×khronos)`。本轮拿来对照 B 的 varint 仍是上一节的 `98cfe7ac0d`，不是 A 的这 5 字节。

## B 上的字段号

`parse_message(B)` 只返回 1 个字段，吃掉 2 字节。`encode_message` 的结果是 `0836`，长度 2，与这 197 字节不同。

| 字段 | 偏移 | wire type | 线字节 | `payload` | `val` |
|---|---|---:|---|---|---|
| f1 | 0..2 | 0 | `0836` | `36` | 54 |

停在偏移 2。同一文件的 `_read_varint` 从这里读出的 key 是 3174，字段号 396，wire type 6。`parse_message` 现有的停止条件包含字段号大于 80，所以没有再追加字段。

B 的返回里没有 f14，没有 f12，没有 f17。

## 登记对照

1. f14。A 上有这个字段，线字节是 `72065f88e41a6cec`。B 上没有 f14。没有 B 的同名字段可与 `72065f88e41a6cec` 比较，也没有第 0 字节可判。结果是没抽到。
2. f12。A 上有这个字段，wire type 是 0。文档认定载荷是 `varint(2×khronos)`。B 上没有 f12。没有把 B 的任何字节与 `98cfe7ac0d` 比较。结果是没抽到。
3. f17。A 上有这个字段，载荷与 A 的 f12 相同。B 上没有 f17。同样没有与 `98cfe7ac0d` 比较。结果是没抽到。

三条都没有命中。没有改用别的字段号。没有做 R301-00。没有改 `sign_argus`。

这三条即使将来都对上，也只是 B 的字段观察。197 字节整段还不是从 query 纯算出来的。本轮没有对上。

## 未改动

`tk_argus_frame_fields.py` 没有改。`tk_argus_s1_undo.py` 没有改。`tk_argus_pure_final.py` 没有改。`tk_sm3.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
