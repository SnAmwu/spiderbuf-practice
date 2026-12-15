# X-Argus：帧 A 上长度为 2 的字段（2026-10-16）

只测回放帧 A 上一个载荷长度恰好为 2 的字段。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不做 R301。不重测 `docs/ARGUS_FRAME_FOUR.md`。不重测长度为 1 或 4 的字段。不重测 f9。不重测 f12、f14、f17。

证据类型：对 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的 197 字节调用一次 `scripts/tk_argus_frame_fields.py` 的 `parse_message`，再按下面三条候选比较该字段的 `payload`。强度：字段号、长度和十六进制都是这一次运行的返回值。解释器是项目 `.venv` 的 `python.exe`。`fill_keystream` 用 `scripts/tk_argus_pure_final.py` 里的现成函数，没有调用 `sign_argus`。

## 帧 A

`frames_in_file("r65_writes_061324.json")` 在 `0x2200008c0` 命中 1 条。长度 197。sha256 前 16 位 `9a718deef15be771`。完整 sha256 是 `9a718deef15be771081827112f63fc96e6bb097e6ef99953f0fb2cb70c72bf15`。`parse_message` 返回 24 个顶层字段，吃完 197 字节，`encode_message` 与这 197 字节相同。

同页 khronos 是 `1791584032`，与 `docs/ARGUS_FRAME_FROM_QUERY.md`、`docs/ARGUS_FRAME_FIELDS.md` 写的这条明文一致。比较用的就是这个原文整数。该文写明这条帧的 rand#2 是 `0x111077db`。这个数只用于帧 A 的第 2、3 条。

`fill_keystream(0x111077db)` 返回 32 字节 `6948a4ec99ad3442bfb90d1671165fc626bbdbe837aa0294f110941d61915f29`。开头是 `6948`。

## 选中的字段

载荷指这一次 `parse_message` 返回的顶层 `payload`。24 个字段的 `len(payload)` 是：f1=5、f2=1、f3=5、f4=5、f5=20、f6=10、f8=17、f9=4、f10=9、f11=1、f12=5、f13=7、f14=7、f15=16、f17=5、f20=5、f21=2、f23=29、f25=1、f28=1、f29=1、f30=1、f31=5、f33=1。

长度恰好为 2 的只有 f21。`docs/ARGUS_FRAME_FIELDS.md` 给出的公式是 f12 与 f17 的 `varint(2 × khronos)`。f14 的 `SM3(query)` 前 6 字节在该文是 5/6、未闭，本轮同样排除。这三个字段的载荷长度是 5、7、5，不在长度为 2 的组里。f21 在该文是六帧同值 `846`，对拍栏是静态，没有写成 query、body、khronos 或 rand 的函数。长度恰好为 2 的字段里，排除已有公式之后，字段号最小的是 f21。没有改去测别的长度。

| 项 | 值 |
|---|---|
| 字段 | f21 |
| 偏移 | 140..144 |
| wire type | 0 |
| len(P) | 2 |
| P | `ce06` |
| `val` | 846 |

## 三条候选

比较对象是这 2 字节。第 0 字节不同即这一条失败。2 字节全同才算命中。

1. `1791584032` 的低 16 位小端是 `2067`。同一整数的 `LE32` 是 `2067c96a`，这 2 字节是它的前 2 字节。P 的第 0 字节是 `ce`，候选的第 0 字节是 `20`。第一处不同字节在下标 0。没有命中。
2. `0x111077db` 的低 16 位小端是 `db77`。同一整数的 `LE32` 是 `db771011`，这 2 字节是它的前 2 字节。P 的第 0 字节是 `ce`，候选的第 0 字节是 `db`。第一处不同字节在下标 0。没有命中。
3. `fill_keystream(0x111077db)` 的前 2 字节是 `6948`。P 的第 0 字节是 `ce`，候选的第 0 字节是 `69`。第一处不同字节在下标 0。没有命中。

三条都没有命中。没有把这三条拿到 `8248c141` 或 `9649976d` 上复核。没有做 R301。

这只是帧 A 的 f21。197 字节整段还不是从 query 纯算出来的。整条 X-Argus 仍未纯算。

## 未改动

`tk_argus_frame_fields.py` 没有改。`tk_argus_pure_final.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
