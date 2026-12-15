# X-Argus：帧 9a718dee 的 f3、f31 与两段 rand 的 SM3（2026-10-16）

只回答一件事：khronos `1791584032` 这一条回放上，f3 载荷 `b4f7cbbe07` 与 f31 载荷 `e6ee91b207`，是否分别等于 `SM3(LE32(rand#2))` 或 `SM3(LE32(rand#3))` 的前 5 字节。四次比较都要 5 字节全同才算命中。第 0 字节不同即该次失败。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。没有再算 khronos 的 SM3。

证据类型：摘要是项目 `.venv` 的 `python.exe` 调用 `projects/tiktok/scripts/tk_sm3.py` 的 `sm3` 的返回值。强度：下表 hex 是这次调用的返回值。f3、f31 载荷取自 `docs/ARGUS_FRAME_VARY_VARINT.md` 里 khronos `1791584032` 的对应行。rand#2、rand#3 取自同一条回放：`docs/ARGUS_COMPLETE_INPUTS.md` 与 `docs/ARGUS_REPLAY_TAIL_RAND3.md` 写出的 `0x111077db`、`0x502cd39d`。

## 自测

`sm3(b"abc")` 为 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`，与 `tk_sm3.py` 里写的标准测试向量相同。自测通过。

## 两段输入

rand#2 是 `0x111077db`。`LE32` 是 `db771011`。本轮 `sm3` 的输入就是这 4 字节。

rand#3 是 `0x502cd39d`。`LE32` 是 `9dd32c50`。本轮 `sm3` 的输入就是这 4 字节。

| 段 | 输入 | 完整摘要 | 前 5 字节 | 第 0 字节 |
|---|---|---|---|---|
| rand#2 | `db771011` | `446e27b8a600ec9fbe7abec135c3e3cd251f219d6826c3c5fc1f4940c0e6d399` | `446e27b8a6` | `44` |
| rand#3 | `9dd32c50` | `71863d75b38eed9517ad81f66692eba7cb67c3a0d651056996c4b7589a601492` | `71863d75b3` | `71` |

## 四次比较

f3 载荷是 `b4f7cbbe07`，第 0 字节是 `b4`。f31 载荷是 `e6ee91b207`，第 0 字节是 `e6`。

| 次 | 字段 | 对照 | 载荷第 0 字节 | 摘要第 0 字节 | 5 字节 |
|---|---|---|---|---|---|
| 1 | f3 | SM3(LE32(rand#2)) | `b4` | `44` | 失败 |
| 2 | f3 | SM3(LE32(rand#3)) | `b4` | `71` | 失败 |
| 3 | f31 | SM3(LE32(rand#2)) | `e6` | `44` | 失败 |
| 4 | f31 | SM3(LE32(rand#3)) | `e6` | `71` | 失败 |

四次第 0 字节都不同。没有一次 5 字节全同。

## 未做

四次都失败，所以没有改用别的输入，没有做第二帧，没有测 khronos `1791584222`。没有再算 khronos 的 SM3。`docs/ARGUS_FRAME_F3_SM3.md` 已经写明 f3 载荷不是 SM3(khronos 文本) 或 SM3(LE32 khronos) 的前 5 字节，本轮没有重算。没有把缺 body 的 R301 算作齐全。

## 未改动

本轮没有成立的 f3 或 f31 载荷公式。这里比的只是这两个字段的 5 字节载荷，不是整条 token，也不是 3 条 token。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
