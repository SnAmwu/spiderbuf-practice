# X-Argus：帧 A 的一个字段（2026-10-16）

只测回放帧 A 上一个字段的载荷。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不做 R301。不新增第 4 条候选。

证据类型：对 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的 197 字节调用一次 `scripts/tk_argus_frame_fields.py` 的 `parse_message`，再按下面三条候选比较该字段的 `payload`。强度：字段号、长度和十六进制都是这一次运行的返回值。解释器是项目 `.venv` 的 `python.exe`。

## 帧 A

`frames_in_file("r65_writes_061324.json")` 在 `0x2200008c0` 命中 1 条。长度 197。sha256 前 16 位 `9a718deef15be771`。`parse_message` 返回 24 个字段，吃完 197 字节，`encode_message` 与这 197 字节相同。

同页 khronos 是 `1791584032`，与 `docs/ARGUS_FRAME_FROM_QUERY.md` 写的这条明文一致。该文写明这条帧的 body 是 16 个 `0x00`，rand#2 是 `0x111077db`。这两项都在，没有改用别的帧。

`tk_argus_pure_final.fill_keystream(0x111077db)` 返回 32 字节，开头是 `6948a4ec`。

## 选中的字段

已有公式或已否过、本轮不测的是 f12、f17、f14，以及把未定字节整段按 keystream 循环铺满。其余字段里，文档没有把它们写成 query、body、khronos、rand 的函数。

`payload` 长度最短是 1。长度为 1 的字段是 f2 `02`、f11 `01`、f25 `04`、f28 `0a`、f29 `12`、f30 `08`、f33 `04`。字段号最小的是 f2。

| 项 | 值 |
|---|---|
| 字段 | f2 |
| 偏移 | 6..8 |
| wire type | 0 |
| len(P) | 1 |
| P | `02` |
| `val` | 2 |

## 三条候选

比较对象只是这 1 字节。全部字节相同才算命中。

1. len(P) 不是 4。这条跳过。没有候选 hex，也没有差异下标。
2. len(P) 不是 4。这条跳过。没有候选 hex，也没有差异下标。
3. `fill_keystream` 的前 1 字节是 `69`。P 的第 0 字节是 `02`。第一处不同字节在下标 0。没有命中。len(P) 不大于 32，没有做循环铺。

三条都没有命中。没有第 4 条。没有做 R301。

这只是帧 A 的 f2。197 字节整段还不是从 query 纯算出来的。整条 X-Argus 仍未纯算。

## 未改动

`tk_argus_frame_fields.py` 没有改。`tk_argus_pure_final.py` 没有改。`tk_sm3.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
