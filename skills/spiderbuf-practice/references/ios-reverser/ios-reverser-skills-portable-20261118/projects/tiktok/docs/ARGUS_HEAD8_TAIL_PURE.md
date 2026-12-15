# X-Argus：head8 与 tail X[0] 是否已有纯算函数

只读 `projects/tiktok/scripts` 里已经写好的函数。允许输入只认 query、body、khronos、rand2、rand3、已写明常量或低维整数。不连设备，不改 `.py`，不新造公式。

## 1. head8

没有。

返回值必须就是 8 字节 head8。`head2_of_rand2` 只返回 2 字节，不算。没有拿 snap 去比这 8 字节。

看过、但不符合的已有函数：

| 函数 | 位置 | 为何不算 |
|---|---|---|
| `head2_of_rand2` | `tk_argus_pure_final.py` 156–157；`tk_argus_pure_draft.py` 175–177 | 参数是 `rand2`。返回 `LE(rand#2)[:2]`，2 字节 |
| `fwd_of_s2` | `tk_argus_pure_final.py` 119–121 | 返回 `untransform(s2)` 的 `fwd[:8]` 与 `fwd[8:]`。第一段是 8 字节，调用方把它叫做 head8。参数是 `s2`，不是 query、body、khronos、rand2、rand3 |
| `s2_of` | `tk_argus_pure_final.py` 113–116 | `head8` 是入参，且长度必须是 8。返回 `transform(head8 + s1)` |
| `parse_argus` | `tk_argus_pure_final.py` 223–234 | 参数是 token。230 行 `head8, s1 = fwd_of_s2(s2)`，`s2 = pay[9:-18]`。返回字典 |
| `sign_argus` / `assemble_payload` | `tk_argus_pure_final.py` 211–212、240–263 | `head8` 是必填材料。261 行缺 `head8` 就记入缺材料。返回值是 token 或 payload |
| `derive_w4_wvar_footer` | `tk_argus_pure_draft.py` 253–255 | 函数体 `raise NotImplementedError`，不返回字节。同文件 `s2_of`（119–123）要求的 `w4` 是 4 字节 |
| `fwd_of_s2` | `tk_argus_pure_draft.py` 126–132 | 参数是 `s2`。返回的是 4 字节 `w4` 与 `s1`，两半 4 字节不一致就抛错 |
| `frame_derivable_fields` | `tk_argus_pure_draft.py` 223–231 | 参数含 query、body、khronos。返回字典，键是 `f12`、`f17`、`f13`、`f14`，不是 head8 |
| `comps_of` | `tk_r313_combo.py` 43–51；`tk_r311_findbuf.py` 42–50 | 参数是 token。`head8` 来自解开的 `fwd[:8]`。返回字典 |
| `fill_keystream` | `tk_argus_pure_final.py` 81–90 | 参数是 `rand2`。返回 32 字节，不是 8 字节 head8 |

文件头 29–30 行、38 行写明 head8 未闭，`sign_argus` 不从 url、params、khronos 算出它。

## 2. tail 的 X[0]

没有。

`determined_ab_ff`（`tk_argus_tail_xy.py` 66–110）对 `L=0x01` 不写下标 0–6。`_xlen`（48–52）给出 `|X| = 16 - L`。`L=0x01` 时 `|X|=15`，走进 86–95 行：`s = 15 - 8 = 7`，`r = 7 & 3 = 3`。第一份下标是 7、8、9、10；第二份下标是 11、12、14（跳过局部下标 2，即 13）。返回列表里没有下标 0。

同一函数在 `|X|` 为 7、6 或更短时会 `add(0, 0)`（97、103、108–109 行）。那仍是 `determined_ab_ff`，而且这三支在 `L=0x01` 不会执行。

同目录里没有另一支已写函数，只吃允许输入，并给 X 的下标 0 赋值。因此没有取 `replay_snap_20261009_231541.json`，没有比第一字节，没有跑项目 venv。

看过、但不符合的已有函数：

| 函数 | 位置 | 为何不算 |
|---|---|---|
| `a_byte` / `b_byte` | `tk_argus_tail_xy.py` 31–40 | 参数是 `w0`。各返回 1 个字节，不选下标 |
| `optional_flip_index` | `tk_argus_tail_xy.py` 54–63 | 只返回下标。`|X|>=8` 时是 `(xlen - 8) + 6`；`L=0x01` 时为 13。不返回字节 |
| `build_tail` | `tk_argus_pure_final.py` 180–190 | `x_bytes` 是入参。原样拼进 tail18 |
| `split_tail` | `tk_argus_pure_final.py` 193–201 | 参数是 `tail18`。按下标切片，不从允许输入算出 X[0] |
| `emit` | `tk_argus_tail_src.py` 32–38 | 参数是 `stream`、`frame`、`n`。文件头写明输入是同轮 streamA 和 4 字节 frame。调用处 `n = len(s2) + |X|`，X 是返回值里 `len(s2)` 之后的那一段，返回值的下标 0 不是 X[0] |

## 3. 比较

没有。未取 `replay_snap_20261009_231541.json`，未跑项目 venv。

未改代码。

这不是纯算交付。
