# X-Argus：回放 S1 解回 197 字节原帧（2026-10-16）

本轮只用已经写在代码里的正向步骤，把 `9a718dee` 的回放 S1 解回 197 字节原帧。不连设备。不调用 IDA。不改 `tk_argus_pure_final.py`。不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `recover_a`。

验收样本仍是 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的 197 字节原帧，sha256-16 为 `9a718deef15be771`，原帧第 0 字节是 `0x08`。正向 S1 是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.S1_197_hex`。rand#2 是 `0x111077db`。

跑的是：

```text
.venv\Scripts\python.exe projects\tiktok\scripts\tk_argus_s1_undo.py
```

## 结论

用的是新文件 `projects/tiktok/scripts/tk_argus_s1_undo.py`。已有函数的既有调用返回的不是这条 197 字节原帧。

回放解出的帧与原帧是 **197/197**。第 0 字节是 `0x08`。比较没有失败字节。

跑了 R301-00。整段 S1 是 173 字节，seeds `34bd` 留在输入里。针 `b"1791816651"` 的次数是 **0**。0 次之后停止，没有再搜别的针，也没有搜 khronos。

`sign_argus` 没有调用，也没有修改。

这条 R301-00 的 P 来自该条 token 解出的 S1，再走同一套回退。它不是由 query 纯算出来的帧。整条 X-Argus 仍未纯算。

## 已有函数

先按现有参数调用，再决定要不要新文件。`untransform` 的参数是 `s2`。本轮没有把 S1 交给它。

`pieces_from_s1(S1)` 返回 195 字节。与原帧比较，`eq_frame` 为 False。

`s1_invert_first32(S1[:32])` 返回下标 2 到 31，共 30 字节。与原帧比较，`eq_frame` 为 False。

这两个函数解的是递推环，而且读的是最终输出。`s1_transform_full` 的收尾会覆盖 `out[0]`。环在 `i=0` 时读的是覆盖前的 `pre0`。因此它们在装填缓冲的下标 2 上和正向缓冲不同：

| 调用 | 结果 |
|---|---|
| `pieces_from_s1` 的第 0 字节，对应公式里的 `inp[2]` | `0x9a` |
| `s1_invert_first32` 的 `in[2]` | `0x9a` |
| `fill_s1` 送进 `s1_transform_full` 之前的 `buf[2]` | `0xed` |

环的中间段用的是收尾没有改写的字节。`pieces_from_s1` 对 `buf[3]` 到 `buf[195]` 是 193/193。`s1_invert_first32` 对 `buf[3]` 到 `buf[31]` 是 29/29。两段都短于 197，也都没有把原帧第 0 字节解出来。没有一组既有调用在不改参数含义的前提下得到原帧 197/197。

## 收尾可以从 S1 单独解出

正向收尾在 `tk_r260_pieces.py` 的 `s1_transform_full`：

```689:692:projects/tiktok/scripts/tk_r260_pieces.py
    pre0 = out[0]                                  # prologue 值（b354/b358 仍读到它）
    out[n - 1] = out[n - 2] ^ inp[n - 1]           # b318/b31c: out[n-1] = out[n-2] ^ in[n-1]
    s = sum(out[1:n]) & M32                        # b334-b350: R2 逐字节累加(每步 &0xFF)，末字节不加掩码
    out[0] = ((out[1] ^ pre0) + (s & 0xFF) + 0) & 0xFF   # b354-b364: (out[1]^pre0) + R2 → 低字节
```

求和发生在第 690 行已经写完 `out[n-1]` 之后，并且切片从下标 1 开始，不含当时还没覆盖的 `out[0]`。最终 S1 的 `S1[1:]` 就是这一段：下标 1 到 `n-2` 由 prologue 或递推环写成后不再改，下标 `n-1` 就是第 690 行刚写下的值。所以

```text
s = sum(S1[1:]) & M32
```

只依赖最终 S1。第 692 行再唯一解出

```text
pre0 = S1[1] ^ ((S1[0] - ((s & 0xFF) + 0)) & 0xFF)
```

这里的 `+ 0` 是第 692 行原有的项。本帧算得 `pre0=0x7a`。

第 690 行的 `out[n-2]` 是递推环写下的最终字节，收尾不再改它。因此

```text
inp[n - 1] = S1[n - 1] ^ S1[n - 2]
```

本帧 `inp[196]=0x75`。这就是 `fill_piece` 写在 `buf[196]` 的那个字节。

递推环是第 682–687 行，`i` 从 0 到 `n-4`。`i>=1` 时读的 `out[i]`、`out[i+1]`、`out[i+2]` 都落在下标 1 到 `n-2`，等于最终 S1。`i=0` 时 `out[0]` 用上面解出的 `pre0`，`out[1]` 与 `out[2]` 用最终 S1。逆运算沿用第 687 行的减一：

```text
X = B ^ ((A << 1) | (A >> 7)) ^ (i + 2)
inp[i + 2] = (out[i + 2] + X + 1) & 0xFF
```

`+ 1` 是第 687 行 `(C - X - 1)` 里那个 `- 1` 的逆，与 `s1_invert_first32` 第 705–706 行相同。下标仍是 `i+2`。这一步解出 `inp[2]` 到 `inp[n-2]`。

prologue 是第 674–680 行。此时 `a=inp[n-1]`、`b=inp[n-2]` 都已得到。`t = (~(a ^ b)) & M64` 与第 678 行相同。`0xFE` 是第 680 行原有的立即数。

```text
inp[0] = (pre0 - (t & M32)) & 0xFF
inp[1] = (S1[1] - (pre0 ^ a ^ 0xFE)) & 0xFF
```

装填缓冲的 197 个字节都由最终 S1 决定。没有丢掉的 `pre0`，也没有另补未知量。

`fill_s1` 第 39–40 行把 `fill_piece(frame[k], ks[(4*k)%32], ks[(4*k+1)%32])` 写到 `buf[n-1-k]`。回退用现成的 `invert_fill_byte`，下标与这两行相同。没有重写 `fill_piece` 的逆，也没有调用 `recover_a`。

## 回放

脚本输出：

```text
REPLAY frame_len 197 sha 9a718deef15be771 frame0 08 s1_len 197
EXISTING pieces_from_s1 len 195 eq_frame False pieces0 9a buf2 ed mid_3_to_195 193/193
EXISTING s1_invert_first32 n 30 bytes 30 eq_frame False in2 9a buf2 ed mid_3_to_31 29/29
REPLAY undo 197/197 byte0 08 pre0 7a buf196 75 first none
```

解出的第 0 字节是 `0x08`，与原帧 197/197。`pre0=0x7a`，`buf[196]=0x75`，与 `docs/ARGUS_FILL_INVERSE_GAP.md` 里这条帧已经记下的中间值相同。这两个中间值是本轮算出来的，没有写进公式当常数。

## R301-00

回放是 197/197 且第 0 字节是 `0x08` 之后，才读 R301-00。S1 取 `parse_argus` 给出的整段 `s1`，长度 173。seeds 是前两字节 `34bd`，没有先删掉。

rand#2 用这条记录的 `samples_r301` 值。它和 token 里 `head2 ‖ wvar` 的小端整数都是 `0x1eaf6319`。两个来源相同，回退只用这一个值。

同一套 `undo_s1_transform_full` 再 `invert_fill_byte` 得到 P。P 的长度是 173，与这段 S1 相同。只在 P 里搜索 `b"1791816651"`：

```text
R301-00 s1_len 173 seeds 34bd randlog 0x1eaf6319 token_rand2 0x1eaf6319
R301-00 needle 1791816651 count 0
```

次数是 0。停止。没有搜 khronos，也没有搜别的针。

## 未改动

`sign_argus` 没有调用，也没有修改。`tk_argus_pure_final.py` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。
