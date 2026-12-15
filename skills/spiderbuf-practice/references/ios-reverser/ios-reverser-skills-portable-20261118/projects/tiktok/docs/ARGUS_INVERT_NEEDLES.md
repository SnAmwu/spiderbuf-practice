# X-Argus：逆变换输出中的连续字节（2026-10-16）

没有现成逆函数。

本轮只在 `projects/tiktok/scripts/tk_argus_pure_final.py` 里找 fill 逆变换：函数名含 invert、unfill、undo、recover 一类，并且函数体使用 `fill_keystream` 或 rand#2。找到才用各自的 rand#2 得到字节串 P，再搜连续针。该文件里没有这样的函数，所以停在查找，没有自己实现逆变换。

## 查找

该文件里的函数是：`fill_keystream`、`transform`、`untransform`、`s2_of`、`fwd_of_s2`、`_x_of`、`s1_from_pieces`、`pieces_from_s1`、`frame_from`、`pieces_from_frame`、`head2_of_rand2`、`wvar_of_rand2`、`rand3field`、`tail_marker_of`、`build_tail`、`split_tail`、`check_tail_marker`、`assemble_payload`、`envelope`、`parse_argus`、`sign_argus`、`_load`、`samples_old`、`samples_r301`、`t0_internals`、`t1_replay_degenerate`、`deg_tail`、`t2_old_sessions`、`t3_r301_all`、`t4_length_law_and_tail`、`t5_frame_state_relation`、`t6_key96_slot`、`fill_piece`、`pieces_byte_chain`、`t7_m2_chain_trace_check`、`t8_fill_piece_trace`、`t9_fill_keystream`、`demo`。

这些名字都不含 invert、unfill、undo、recover。`fill_keystream(rand2)` 是正向 32 字节 keystream。`fill_piece` 是正向单字节装填。`untransform` 反的是 S2 的逆序异或 mask，不读 `fill_keystream`，也不收 rand#2。

同仓库 `scripts/tk_argus_invert_ascii.py` 另有 `invert_fill_byte` 与 `recover_a`，后者调用 `fill_keystream`。它们不在 `tk_argus_pure_final.py`。`docs/ARGUS_INVERT_ASCII.md` 写明反解式没有放进该文件。本轮没有调用这两个函数。

## 未进入的搜索

P 没有算出。R301-00 与 R301-01 都没有 `len(P)`。

下面四根针都没有搜索，因此没有偏移，也没有记成 0 次：

- ASCII 十进制 khronos（`b"1791816651"`、`b"1791816652"`）
- rand#2 小端 4 字节（`0x1eaf6319`、`0x7007cc35`）
- rand#3 小端 4 字节（`0x0c930e0c`、`0x0fefe509`）
- `SM3(query)[:8]`

样本文件 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]` 没有为取 query 而打开。query 是否存在本轮未知，没有用别的 query 顶替。

`sign_argus` 没有调用。`pieces`、`head8`、`tail`、`frame` 没有写回纯算输入。脚本、Skills、memory、`CLAUDE.md`、`AGENTS.md` 都没有改。没有连设备，没有调用 IDA。

## 已有逆函数与两条针（2026-10-16）

可调用实现在 `projects/tiktok/scripts/tk_argus_invert_ascii.py`。对整段缓冲调用的是 `recover_a(buf, rand2)`。它内部对每个字节调用同文件的 `invert_fill_byte(out, A, B)`。`A/B` 来自已有 `fill_keystream(rand2)` 的 `(4k) mod 32` 与 `(4k+1) mod 32`。输入的 `buf` 是 token 经 `parse_argus` 得到的 S1，不是明文 `a`；输出才是 `fill_piece` 之前的字节串。文档里的公式没有誊成新代码。`sign_argus` 没有调用。已有脚本没有改。

只用 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。传入的 rand#2 是 R301-00 `0x1eaf6319`、R301-01 `0x7007cc35`。这两条 randlog 里 `fn=rand` 的第 2、3 次与给定的 rand#2、rand#3 相同。`P = recover_a(S1, rand2)`。

| 签 | len(P) |
|---|---:|
| R301-00 | 173 |
| R301-01 | 189 |

连续搜索只记第一次偏移。`bytes.find` 返回 -1 时记 0 次，不记成偏移 0。

| 针 | R301-00 | R301-01 |
|---|---|---|
| ASCII khronos：`b"1791816651"` / `b"1791816652"` | 0 次 | 0 次 |
| rand#2 小端 4 字节 | 0 次 | 0 次 |
| rand#3 小端 4 字节：`0x0c930e0c` / `0x0fefe509` | 0 次 | 0 次 |
| `SM3(query)[:8]` | 0 次 | 0 次 |

这两条 JSON 没有名为 `query` 的字段，`params` 是 null。query 原文在本条 `url` 的 `?` 之后。两条各自都是 `aid=1233&count=10`，没有用别的样本顶替。`tk_sm3.sm3` 的前 8 字节都是 `5f88e41a6cec9015`。没有在 `P` 里搜 ASCII `1233`、`466012054` 或 `varint(2×khronos)`。

四根针都是 0 次，没有相同的正偏移可以对照。`P` 来自该条 token 的 S1 逆变换，不是纯算输入。

## khronos 小端、无符号 varint 与 rand 十进制 ASCII（2026-10-16）

仍用 `tk_argus_invert_ascii.recover_a`。`P = recover_a(parse_argus(token) 的 S1, 该条 rand#2)`。样本仍是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。rand#2 仍是 R301-00 `0x1eaf6319`、R301-01 `0x7007cc35`。khronos 仍是 `1791816651`、`1791816652`。rand#3 仍是 `0x0c930e0c`、`0x0fefe509`。这两条 `fn=rand` 的第 2、3 次与上述 rand#2、rand#3 相同，`X-Khronos` 也与上述 khronos 相同。

| 签 | len(P) |
|---|---:|
| R301-00 | 173 |
| R301-01 | 189 |

与上一节相同，所以在这两条 `P` 里做连续搜索，只取 `bytes.find` 的第一次偏移。返回 -1 时记 0 次，不记成偏移 0。没有搜 ASCII khronos、rand 小端 4 字节、`SM3(query)[:8]`、ASCII `1233`、`466012054` 或 `varint(2×khronos)`。

无符号 varint 按标准 7-bit 组：低 7 位在前，后面还有组时该字节最高位置 1，最后一组最高位为 0。编码的是 khronos 数值本身。

R301-00，`1791816651`：

| 组 | 低 7 位 | 写出 |
|---|---|---|
| 0 | `0x4b` | `cb` |
| 1 | `0x67` | `e7` |
| 2 | `0x33` | `b3` |
| 3 | `0x56` | `d6` |
| 4 | `0x06` | `06` |

字节序列 `cbe7b3d606`。按同一规则解回 `1791816651`。

R301-01，`1791816652`：最低组低 7 位是 `0x4c`，写出 `cc`，其余四组与上表相同。字节序列 `cce7b3d606`。解回 `1791816652`。

| 针 | R301-00 字节 | R301-01 字节 | 第一次偏移 |
|---|---|---|---|
| khronos 小端 uint32 | `cbf3cc6a` | `ccf3cc6a` | 两条都是 0 次 |
| khronos 无符号 varint | `cbe7b3d606` | `cce7b3d606` | 两条都是 0 次 |
| rand#2 十进制 ASCII，无 `0x`、无前导零 | `514810649` = `353134383130363439` | `1879559221` = `31383739353539323231` | 两条都是 0 次 |
| rand#3 十进制 ASCII，无 `0x`、无前导零 | `210963980` = `323130393633393830` | `267379977` = `323637333739393737` | 两条都是 0 次 |

四根针在两条上都是 0 次，没有相同的正偏移。因此没有做 XOR，没有搜非连续字节，没有打开 R301-15/16/17，没有改代码。`sign_argus` 没有调用。`P` 仍来自该条 token 的 S1，不是纯算输入。整条 X-Argus 仍不是纯算交付。
