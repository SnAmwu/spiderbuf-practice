# X-Argus：seeds 是否已有纯算函数

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `s1_from_pieces`、`sign_argus`、`parse_argus`。对照仓库里已有 `.py` 函数签名。不连设备，不打开 IDA，不改 `.py`，不调用 `parse_argus`，不读 snap。

## 1. s1 前两字节就是 seeds

`s1_from_pieces`（129–136）要求 `seeds` 为 2 字节，然后：

```129:136:projects/tiktok/scripts/tk_argus_pure_final.py
def s1_from_pieces(pieces: bytes, seeds: bytes) -> bytes:
    if len(seeds) != 2:
        raise ValueError('seeds 须 2B')
    n = len(pieces) + 2
    out = bytearray(seeds) + bytearray(n - 2)
    for i in range(2, n):
        out[i] = (pieces[i - 2] - _x_of(out, i) - 1) & 0xff
    return bytes(out)
```

`bytearray(seeds)` 写入 `out[0]`、`out[1]`。从 `i = 2` 起才用 `pieces`。返回的 s1 前两字节就是传入的 seeds，没有第二套写入。

`sign_argus`（240–260）把 `seeds` 当关键字入参。252–256 行只在调用方已经给出 `seeds` 时把它交给 `s1_from_pieces`。258 行在 `frame`/`state` 建链但没有 `seeds` 时记缺材料。245–248 行把 `rand2`/`rand3` 划给 head2、wvar、rand3field，并写明 `url`/`params`/`khronos`/`r4` 不参与装配。`sign_argus` 不从这些参数算出 seeds。

`parse_argus`（223–234）的切法：

- 225：`base64.b64decode(token_b64)` → `raw`
- 226：`aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])` → `pay`
- 227–228：`s2 = pay[9:-18]`（去掉前 9 字节 rand3field 与末 18 字节 tail18）
- 229：`pieces_len = len(s2) - 8 - 2`，注释写明这 2 字节是 seeds
- 230：`head8, s1 = fwd_of_s2(s2)`
- 234：`'seeds': s1[:2]`

`fwd_of_s2`（119–121）返回 `untransform(s2)` 的 `fwd[:8]` 与 `fwd[8:]`。seeds 就是后者的前两字节，即 s1 的字节 0 和字节 1。来源是 token 解开的 s1，不是 query、body、khronos、rand2 或 rand3。

`tk_argus_khronos_varint.py` 的 `payload_of`（61–62）只断言 `parsed['s1'][:2] == parsed['seeds']`，不另算 seeds。

## 2. 没有只吃允许输入并返回这两字节的已有函数

允许输入只认 query、body、khronos、rand2、rand3、已写明常量或低维整数。返回值必须就是这两个 seeds 字节。仓库 `.py` 里没有这样的函数。

看过、但不符合的已有函数：

| 函数 | 位置 | 为何不算 |
|---|---|---|
| `seeds_of_pieces` | `tk_argus_pure_draft.py` 247–250 | 参数是 `pieces` 与 `prologue_args`。函数体 `raise NotImplementedError`，不返回字节 |
| `s1_from_pieces` / `out_of` | `tk_argus_pure_final.py` 129–136；`tk_r69_formula.py` 20–24 | 吃进 seeds，返回整段 s1 |
| `parse_argus` | `tk_argus_pure_final.py` 223–237 | 参数是 token；返回字典，其中 `seeds` 来自 `s1[:2]` |
| `sign_argus` | `tk_argus_pure_final.py` 240–260 | seeds 是入参；返回值是 base64 token |
| `head2_of_rand2` / `wvar_of_rand2` | `tk_argus_pure_final.py` 156–162 | 各返回 rand2 的 2 字节，文件把它们命名为 head2、wvar，与 seeds 分列 |
| `s1_transform` | `tk_r260_pieces.py` 631–648 | `out_seed` 是入参，写入 `out[0]`、`out[1]`；返回整段 `out` |
| `s1_transform_full` | `tk_r260_pieces.py` 666–693 | 参数是 `inp` 字节数组。prologue 用 `inp` 下标写 `out[0]`、`out[1]`，epilogue 再改 `out[0]`。返回整段数组，不是两字节 seeds |
| `seed_from_r4` | `tk_r264_g_pure.py` 267–269 | 参数是 `r4`，返回 MD5 的 16 个 ASCII hex 字符，属于 Ladon，不是 Argus 的 2 字节 seeds |

## 3. 比较

没有。未取 `replay_snap_20261009_231541.json`，未跑项目 venv。

未改代码。

这不是纯算交付，因为这两个 seeds 字节仍是 token 里 s1 的前两字节，或调用方传入的会话材料。
