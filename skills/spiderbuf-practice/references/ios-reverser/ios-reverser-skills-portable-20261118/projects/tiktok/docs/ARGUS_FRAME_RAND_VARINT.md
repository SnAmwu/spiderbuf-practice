# X-Argus：帧 9a718dee 的 f3、f31 与两段 rand 的 varint（2026-10-16）

只回答一件事：khronos `1791584032` 这一条回放上，f3 载荷 `b4f7cbbe07` 与 f31 载荷 `e6ee91b207`，是否分别等于 `varint(rand#2)` 或 `varint(rand#3)`。四次比较都要整段相同才算命中。第 0 字节不同即该次失败。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。没有重做已关闭的 khronos varint 比较，也没有重做已关闭的 SM3 比较。

证据类型：两段 varint 是项目 `.venv` 的 `python.exe` 调用 `projects/tiktok/scripts/tk_argus_frame_fields.py` 里已有 `encode_varint` 的返回值。`tk_argus_frame_known.py` 引用的就是这个函数。本轮导入后调用，没有改那个文件，也没有执行它的 `main`。强度：下表 hex 是这次调用的返回值。f3、f31 载荷取自 `docs/ARGUS_FRAME_VARY_VARINT.md` 里 khronos `1791584032` 的对应行。rand#2、rand#3 取自同一条回放：`docs/ARGUS_COMPLETE_INPUTS.md` 与 `docs/ARGUS_REPLAY_TAIL_RAND3.md` 写出的 `0x111077db`、`0x502cd39d`。

## 自测

同一 `encode_varint` 对 `1791584032` 返回 `a0cea5d606`，对 `2 × 1791584032` 返回 `c09ccbac0d`。这两段与 `docs/ARGUS_FRAME_VARY_VARINT.md` 已写的值相同。自测通过。本轮没有拿这两段再去比 f3、f31。

## 两段 varint

编码是 protobuf unsigned varint：低 7 位一组，后面还有数据时该字节最高位置 1。输入是整数本身。

| 段 | 整数 | varint | 长度 | 第 0 字节 |
|---|---|---|---:|---|
| rand#2 | `0x111077db` | `dbefc18801` | 5 | `db` |
| rand#3 | `0x502cd39d` | `9da7b38105` | 5 | `9d` |

## 四次比较

f3 载荷是 `b4f7cbbe07`，长度 5，第 0 字节是 `b4`。f31 载荷是 `e6ee91b207`，长度 5，第 0 字节是 `e6`。四次两边长度都是 5，比较整段。

| 次 | 字段 | 对照 | 载荷第 0 字节 | varint 第 0 字节 | 整段 |
|---|---|---|---|---|---|
| 1 | f3 | varint(rand#2) | `b4` | `db` | 失败 |
| 2 | f3 | varint(rand#3) | `b4` | `9d` | 失败 |
| 3 | f31 | varint(rand#2) | `e6` | `db` | 失败 |
| 4 | f31 | varint(rand#3) | `e6` | `9d` | 失败 |

四次第 0 字节都不同。没有一次整段命中。

## 未做

四次都失败，所以没有改用别的整数，没有做第二帧，没有测 khronos `1791584222`。`docs/ARGUS_FRAME_VARY_VARINT.md` 已经写明这两段载荷不是 khronos 或 2×khronos 的 varint，本轮没有重比。`docs/ARGUS_FRAME_RAND_SM3.md` 已经写明这两段载荷不是 SM3(LE32(rand)) 的前 5 字节，本轮没有重算。tag 已在 `docs/ARGUS_FRAME_F3_F31_TAG.md` 核对，本轮没有再比 tag。

## 未改动

本轮没有成立的 f3 或 f31 载荷公式。这里比的只是这两个字段的载荷与这两段 varint，不是整条 token。`sign_argus` 没有改。`tk_argus_frame_known.py` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
