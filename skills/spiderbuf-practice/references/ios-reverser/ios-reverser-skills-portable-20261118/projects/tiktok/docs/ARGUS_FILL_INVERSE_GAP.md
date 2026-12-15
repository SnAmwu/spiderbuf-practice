# X-Argus：fill_s1 第 0 字节没有现成逆（2026-10-16）

本轮只解释回放帧 `9a718dee` 上，`fill_s1` 的返回值与 `recover_a` 在第 0 字节为什么对不上。正向 197/197、`out[0]=0x05`、`recover_a` 给出的 `P[0]=0x62`、原帧 `[0]=0x08` 沿用 `docs/ARGUS_REPLAY_ROUNDTRIP.md`。不连设备。不调用 IDA。不改已有脚本。不新建逆函数。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不解 R301。不重跑 ASCII 针。

原帧仍是 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的 197 字节，sha256-16 为 `9a718deef15be771`。rand#2 是 `0x111077db`。下面的中间字节是用现有函数在这一条上算出的。

## 第 0 字节

`fill_keystream(0x111077db)` 的前两字节是 `ks[0]=0x69`、`ks[1]=0x48`。原帧 `[0]=0x08`。

### fill_s1 与 fill_piece

`tk_argus_device_fill_check.fill_s1` 对 `k` 从 0 到 `n-1` 各做一次装填。`k=0` 在循环里，没有跳过。

`A`、`B` 由调用处取，不是 `fill_piece` 自己算下标：

- `A = ks[(4 * k) % 32]`
- `B = ks[(4 * k + 1) % 32]`

`k=0` 时下标是 0 和 1，即 `0x69` 与 `0x48`。写出位置是 `buf[n - 1 - k]`。第 0 个帧字节因此落在 `buf[196]`，不落在 `buf[0]`。

`tk_argus_pure_final.fill_piece` 的返回是 `(~(v ^ A)) & 0xFF`。这一步异或的对象是 `A`，然后按位取反。本帧 `fill_piece(0x08, 0x69, 0x48) = 0x75`，与 `buf[196]` 相同。

`fill_s1` 返回的是 `tk_r260_pieces.s1_transform_full(buf)`，不是这块 `buf`。

### s1_transform_full 写出的第 0 字节

`s1_transform_full` 的递推环是 `for i in range(n - 3)`，写入 `out[i + 2]`，也就是 `out[2]` 到 `out[195]`。环内不写 `out[0]`。

`out[0]` 先由 prologue 写成 `pre0`，epilogue 再覆盖成：

```text
out[0] = ((out[1] ^ pre0) + (sum(out[1:]) & 0xFF)) & 0xFF
```

本帧 `pre0=0x7a`，`out[1]=0x88`，累加低字节 `0x13`，所以返回值第 0 字节是 `0x05`。这个字节不再用 keystream 下标 0 和 1 当 `A/B`。

同一段 epilogue 把末字节写成 `out[195] ^ inp[196]`。本帧环结束时 `out[195]=0xfd`，`inp[196]` 就是上面的 `0x75`，`0xfd ^ 0x75 = 0x88`。返回值第 196 字节是 `0x88`。相对 `fill_piece` 的写出，末字节多了一次与 `0xfd` 的异或。

### recover_a 与 invert_fill_byte

`tk_argus_invert_ascii.recover_a` 同样让 `k` 从 0 走到 `n-1`，`k=0` 不跳过。`A/B` 下标仍是 `(4 * k) % 32` 与 `(4 * k + 1) % 32`。`k=0` 的 `A/B` 还是 keystream 下标 0 和 1。

它读的字节是 `buf[n - 1 - k]`。`k=0` 读输入的最后一个字节，不读输入的第 0 字节。函数注释写的是和 `fill_s1` 里 `buf[n - 1 - k] = fill_piece(...)` 那一块缓冲互逆；`fill_s1` 实际返回的是这块缓冲再经过 `s1_transform_full` 之后的字节。

`invert_fill_byte` 的第一步是 `(out ^ A ^ 0xFF) & 0xFF`。这是 `fill_piece` 末步 `~(v ^ A)` 的逆：与 `A` 异或一次，与 `0xFF` 异或一次。把装填结果 `0x75` 配上 `0x69`、`0x48` 送进去，得到 `0x08`。

把 `fill_s1` 的 197 字节返回值送进 `recover_a` 时，`k=0` 读到的是 `0x88`。`invert_fill_byte` 没有先去掉 `0xfd` 那一次异或。本轮算出的 `P[0]=0x62`。原帧第 0 字节是 `0x08`。第 0 字节不同，后面的字节没有再计数。

## 候选

在 `projects/tiktok/scripts` 里找现成函数：输入是一段 S1 和 rand#2，返回长度与帧相同，然后只对这一条做 `候选(fill_s1 的 197 字节, 0x111077db)` 与原帧比较。第 0 字节不同就停，不调参。

调用形状为 `(字节串, rand#2) -> 与输入等长的字节串` 的，只有 `fill_s1` 和 `recover_a`。`fill_s1` 的第一参是帧。`recover_a` 已在 `docs/ARGUS_REPLAY_ROUNDTRIP.md` 里用这条 `fill_s1` 输出对过，第 0 字节是 `0x62` 对 `0x08`。本轮不把它再当新候选。

下列函数没有送测。输入或输出长度对不上，没有补参数去凑：

| 函数 | 不送测的原因 |
|---|---|
| `pieces_from_s1` | 只有 S1，没有 rand#2；长度是 `len(s1) - 2` |
| `transform` / `untransform` / `s1_transform_full` / `s1_transform` | 没有 rand#2 |
| `frame_from` / `pieces_from_frame` | 没有 rand#2 |
| `s1_invert_first32` | 没有 rand#2；只给出下标 2 到 31 |
| `envelope` | 返回 base64 token，长度不是 197 |
| `argus_pure` | 还要 footer 与 rand#3，返回的是 token |
| `invert_fill_byte` | 单字节，参数是 `out, A, B` |
| `decA` / `decB` / `decC` | 只有 `buf`，没有 rand#2 |

本轮测试的候选：没有。没有 197/197。

## 未改动

已有脚本没有改。没有新的逆函数。`sign_argus` 没有调用，也没有修改。这条回放帧仍不是由 query 生成的。整条 X-Argus 仍未纯算。
