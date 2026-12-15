# X-Argus：f3、f15、f31 与两条 khronos varint（2026-10-16）

只回答一件事：f3、f15、f31 的写出载荷，是否等于该 khronos 的 protobuf unsigned varint，或等于该 khronos 乘 2 的 protobuf unsigned varint。两个 khronos 都要命中同一段类型，该字段才成立。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不加第三条编码。不测 f13。不重测 f25。不重跑 `parse_message`。不现拆帧。

证据类型：载荷 hex 取自 `docs/ARGUS_FRAME_VARY_SPLIT.md`，并与 `docs/ARGUS_FRAME_CONST_FIELDS.md` 同一字段的 hex 对照，两处相同。两段 varint 是项目 `.venv` 的 `python.exe` 调用 `scripts/tk_argus_frame_fields.py` 里已有 `encode_varint` 的返回值。强度：载荷是文档原文；varint hex 是这次调用的返回值。乘 2 的两段与 `docs/ARGUS_FRAME_FROM_QUERY.md` 已写的 `c09ccbac0d`、`bc9fcbac0d` 相同。没有重抽帧。

## 用上的载荷

第 1 类里本轮只测 f3、f15、f31。f25 已在 `docs/ARGUS_FRAME_F25.md` 否定。f13 是第 2 类，两条相同 khronos 的载荷已经不同，本轮不动。

`9a718dee` 与 `8248c141` 的 khronos 都是 `1791584032`，这三个字段的载荷相同，下表每个 khronos 只列一行。`9649976d` 的 khronos 是 `1791584222`。

| 字段 | khronos | 载荷 |
|---|---:|---|
| f3 | 1791584032 | `b4f7cbbe07` |
| f3 | 1791584222 | `a0efe5a206` |
| f15 | 1791584032 | `0f084210042002309c0238929ccbac0d` |
| f15 | 1791584222 | `0f083a1006200230a002388c9fcbac0d` |
| f31 | 1791584032 | `e6ee91b207` |
| f31 | 1791584222 | `8e85beee01` |

f3、f31 的 hex 各 10 个字符，解码为 5 字节。f15 的 hex 各 32 个字符，解码为 16 字节。`ARGUS_FRAME_VARY_SPLIT.md` 的长度列把 f15 写成 15，与这 32 个字符不一致。比较用写出的整段 hex。

## 两段 varint

段 1 是该 khronos 的 protobuf unsigned varint。段 2 是该 khronos 乘 2 的 protobuf unsigned varint。编码是已有 `encode_varint`：低 7 位一组，后面还有数据时该字节最高位置 1。

| khronos | 段 1 `encode_varint(khronos)` | 乘 2 | 段 2 `encode_varint(2 × khronos)` |
|---:|---|---:|---|
| 1791584032 | `a0cea5d606` | 3583168064 | `c09ccbac0d` |
| 1791584222 | `decfa5d606` | 3583168444 | `bc9fcbac0d` |

两段都是 5 字节。`2 × 1791584032` 与 `2 × 1791584222` 的十进制与 `docs/ARGUS_FRAME_FIELDS.md` 已写的 `3583168064`、`3583168444` 相同。

## 比较

载荷与某一段全部字节相同才算该段命中。第 0 字节不同即该段失败。只在一个 khronos 上相同不算。

| 字段 | khronos | 载荷第 0 字节 | 段 1 第 0 字节 | 段 1 | 段 2 第 0 字节 | 段 2 |
|---|---:|---|---|---|---|---|
| f3 | 1791584032 | `b4` | `a0` | 失败 | `c0` | 失败 |
| f3 | 1791584222 | `a0` | `de` | 失败 | `bc` | 失败 |
| f15 | 1791584032 | `0f` | `a0` | 失败 | `c0` | 失败 |
| f15 | 1791584222 | `0f` | `de` | 失败 | `bc` | 失败 |
| f31 | 1791584032 | `e6` | `a0` | 失败 | `c0` | 失败 |
| f31 | 1791584222 | `8e` | `de` | 失败 | `bc` | 失败 |

六行的段 1 与段 2 都在第 0 字节失败。f3、f15、f31 都没有在两个 khronos 上命中同一段类型。三个字段都不成立。

没有移位。没有改用小端。没有做 R301。没有改代码。

## 未改动

f3、f15、f31 仍只是这三帧上的字段，不是整条 token。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
