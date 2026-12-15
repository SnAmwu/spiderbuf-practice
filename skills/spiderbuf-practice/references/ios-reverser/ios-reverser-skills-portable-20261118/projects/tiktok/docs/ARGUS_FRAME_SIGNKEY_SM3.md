# X-Argus：帧 9a718dee 的 f3、f31 与 sign_key 的 SM3（2026-10-16）

只回答一件事：khronos `1791584032` 这一条回放上，f3 载荷 `b4f7cbbe07` 与 f31 载荷 `e6ee91b207`，是否分别等于 `SM3(sign_key)` 或 `SM3(sign_key ‖ db771011)` 的前 5 字节。四次比较都要 5 字节全同才算命中。第 0 字节不同即该次失败。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。

已关闭的比较没有重做：这两段载荷不是 khronos 或 rand 的 varint，也不是 `SM3(LE32(rand))` 或 `SM3(khronos)` 的前 5 字节。

证据类型：摘要是项目 `.venv` 的 `python.exe` 调用 `projects/tiktok/scripts/tk_sm3.py` 的 `sm3` 的返回值。`sign_key` 是同一次进程从 `projects/tiktok/scripts/tk_argus_pure_final.py` 导入的已有常量 `SIGN_KEY`，没有另写一串。强度：下表 hex 是这次调用的返回值。f3、f31 载荷取自 `docs/ARGUS_FRAME_VARY_VARINT.md` 里 khronos `1791584032` 的对应行。rand#2 取自同一条回放：`docs/ARGUS_COMPLETE_INPUTS.md` 与 `docs/ARGUS_REPLAY_TAIL_RAND3.md` 写出的 `0x111077db`，其小端 4 字节是 `db771011`。

## 自测

`sm3(b"abc")` 为 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`，与 `tk_sm3.py` 里写的标准测试向量相同。自测通过。

## 两段输入

导入的 `SIGN_KEY` 长度 32。字节是 `b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433`。

rand#2 是 `0x111077db`。同一进程里 `to_bytes(4, "little")` 得到 `db771011`。第二段输入是这 32 字节后面接这 4 字节，共 36 字节。

| 段 | 输入 | 完整摘要 | 前 5 字节 | 第 0 字节 |
|---|---|---|---|---|
| sign_key | 导入的 `SIGN_KEY`，32 字节 | `2615cab8138c439d40154b2792a942760268e14cea400346c28bd727705b05b1` | `2615cab813` | `26` |
| sign_key ‖ db771011 | 上述 32 字节接 `db771011`，36 字节 | `51bc35e9627d13b01993a3701ae5c40831b56b0fdcba851f9ff69dac32312a49` | `51bc35e962` | `51` |

## 四次比较

f3 载荷是 `b4f7cbbe07`，第 0 字节是 `b4`。f31 载荷是 `e6ee91b207`，第 0 字节是 `e6`。

| 次 | 字段 | 对照 | 载荷第 0 字节 | 摘要第 0 字节 | 5 字节 |
|---|---|---|---|---|---|
| 1 | f3 | SM3(sign_key) | `b4` | `26` | 失败 |
| 2 | f31 | SM3(sign_key) | `e6` | `26` | 失败 |
| 3 | f3 | SM3(sign_key ‖ db771011) | `b4` | `51` | 失败 |
| 4 | f31 | SM3(sign_key ‖ db771011) | `e6` | `51` | 失败 |

四次第 0 字节都不同。没有一次 5 字节全同。

## 未做

四次都失败，所以没有取摘要的其它偏移，没有做第二帧，没有测 khronos `1791584222`。没有改代码。

## 未改动

本轮没有成立的 f3 或 f31 载荷公式。这里比的只是这两个字段的 5 字节载荷，不是整条 token，也不是 3 条 token。`tk_argus_pure_final.py` 没有改。`tk_argus_frame_known.py` 没有改。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
