# X-Argus：返回 bytes 的函数清点

只读 `projects/tiktok/scripts/*.py`。不连设备，不改 `.py`，不打开 `replay_snap_20261009_231541.json`，不对返回值试算。

证据是源码静态清点：452 个文件都能解析。看的是 `def` / `async def`（含嵌套）。形参名按标识符精确匹配；出现 `s1`、`pieces`、`head8`、`tail`、`tail18`、`frame`、`state`、`stream`、`s2`、`seeds` 之一就排除。`tail18` 与 `tail` 分开计，所以 `x_bytes` 这种名字仍留在表里。

函数要留下，必须至少有一条显式 `return`，而且每条显式 `return` 的值都是 `bytes` 或 `bytearray`。只 `raise`、返回 `None`、元组、字典、整数或字符串的不收入。`while True` 不会被当成落到末尾的 `None`。有一条路径原样返回未标注形参时，只有该形参在同函数里被放进 `bytearray()` 或按下标读写、并且另一条路径已经返回 `bytes`，才把两条路径都算成 `bytes`。

因此不在表里的例子：`rd`（`tk_r149_handlers.py`）还会 `return None`；`eval_material`（`tk_r242_battery5.py`）另一条路径是调用传入的 `H`；`emit` 的形参有 `stream` 和 `frame`；`s1_from_pieces` 的形参有 `pieces` 和 `seeds`；`sign_argus` 自己的形参含 `s1`、`head8`、`tail18` 等。赋值给 `s1` / `head8` / `tail18` 的右值里没有 `(lambda ...)()`。

返回长度：「是（N 字节）」是返回式能数清的固定长度；「否」是长度随参数或输入缓冲区变化。下面几处返回式已读过，把原先没数清的长度改成固定：`enc_block` / `enc_block_le` 是 4 个 `to_bytes(4)`；`_sm3` 是 8 个 `pack('>I')`；`ks32_of` 调用的 `ks32` 是两段 16 字节相接；`h32_of` 把断言为 10 字节的 khronos 与 22 字节 `PLAIN_SUF` 拼成 32 字节再和 32 字节 keystream 异或；`seed_from_r4` 是 8 字节摘要的 hex 再 `encode`，16 字节。这些都没有运行。

## 1. 已分类的局部纯函数

`rand3field`、`head2_of_rand2`、`wvar_of_rand2`、`fill_keystream`，以及名为 `aes_cbc_encrypt`、`aes_cbc_decrypt`、`aes_encrypt_block`、`aes_decrypt_block` 的 AES 封装。它们返回的是 9 字节域、2 字节头、2 字节 wvar、32 字节 keystream 或 AES 分组/CBC 密文。不是整段 s1、整段 head8 或整段 tail18 的生产者。


| 函数 | 文件 | 行号 | 形参 | 返回长度是否固定 |
|---|---|---:|---|---|
| `aes_cbc_encrypt` | `tk_argus_pure_draft.py` | 73 | `key, iv, data` | 否 |
| `aes_cbc_decrypt` | `tk_argus_pure_draft.py` | 78 | `key, iv, data` | 否 |
| `rand3field` | `tk_argus_pure_draft.py` | 166 | `rand3, count=10` | 是（9 字节） |
| `head2_of_rand2` | `tk_argus_pure_draft.py` | 175 | `rand2` | 是（2 字节） |
| `aes_cbc_encrypt` | `tk_argus_pure_final.py` | 66 | `key, iv, data` | 否 |
| `aes_cbc_decrypt` | `tk_argus_pure_final.py` | 70 | `key, iv, data` | 否 |
| `fill_keystream` | `tk_argus_pure_final.py` | 81 | `rand2` | 是（32 字节） |
| `head2_of_rand2` | `tk_argus_pure_final.py` | 156 | `rand2` | 是（2 字节） |
| `wvar_of_rand2` | `tk_argus_pure_final.py` | 160 | `rand2` | 是（2 字节） |
| `rand3field` | `tk_argus_pure_final.py` | 165 | `rand3, count=10` | 是（9 字节） |
| `aes_decrypt_block` | `tk_r44_aes_decrypt.py` | 10 | `block, w, nr` | 是（16 字节） |
| `aes_cbc_decrypt` | `tk_r44_aes_decrypt.py` | 46 | `key, iv, data` | 否 |
| `aes_encrypt_block` | `tk_r44_aes_verify.py` | 43 | `block, w, nr` | 是（16 字节） |
| `aes_cbc_encrypt` | `tk_r44_aes_verify.py` | 67 | `key, iv, data` | 否 |


## 2. 其余函数


| 函数 | 文件 | 行号 | 形参 | 返回长度是否固定 |
|---|---|---:|---|---|
| `encode_varint` | `tk_argus_frame_fields.py` | 43 | `n` | 否 |
| `f12_f17_payload` | `tk_argus_frame_fields.py` | 57 | `khronos` | 否 |
| `encode_message` | `tk_argus_frame_fields.py` | 120 | `fields` | 否 |
| `read_named_page` | `tk_argus_frame_known.py` | 77 | `name, page_va` | 否 |
| `recover_a` | `tk_argus_invert_ascii.py` | 57 | `buf, rand2` | 否 |
| `le4` | `tk_argus_payload_census.py` | 49 | `n` | 是（4 字节） |
| `le4` | `tk_argus_pieces_diff.py` | 31 | `n` | 是（4 字节） |
| `_transform` | `tk_argus_pure.py` | 35 | `fwd` | 否 |
| `transform` | `tk_argus_pure_draft.py` | 107 | `fwd` | 否 |
| `envelope` | `tk_argus_pure_draft.py` | 192 | `payload, rand2` | 否 |
| `sm3` | `tk_argus_pure_draft.py` | 217 | `data` | 是（32 字节） |
| `transform` | `tk_argus_pure_final.py` | 103 | `fwd` | 否 |
| `build_tail` | `tk_argus_pure_final.py` | 180 | `wvar, x_bytes, y_bytes` | 是（18 字节） |
| `envelope` | `tk_argus_pure_final.py` | 218 | `payload, rand2` | 否 |
| `deg_tail` | `tk_argus_pure_final.py` | 361 | `deg` | 否 |
| `_b` | `tk_argus_s1_from_rand.py` | 36 | `n` | 是（1 字节） |
| `bswap32` | `tk_argus_s1_from_rand.py` | 84 | `buf` | 是（32 字节） |
| `undo_fill` | `tk_argus_s1_undo.py` | 63 | `buf, rand2` | 否 |
| `Mem.rd` | `tk_arx_pure.py` | 55 | `self, addr, n` | 否 |
| `ks32_of` | `tk_ladon_pure_final.py` | 36 | `r4_raw` | 是（32 字节） |
| `h32_of` | `tk_ladon_pure_final.py` | 41 | `r4_raw, khronos` | 是（32 字节） |
| `G_from_ks` | `tk_ladon_pure_final.py` | 53 | `ks` | 否 |
| `decA` | `tk_r158_blobs.py` | 26 | `buf` | 否 |
| `decB` | `tk_r158_blobs.py` | 40 | `buf` | 否 |
| `decC` | `tk_r158_blobs.py` | 55 | `buf` | 否 |
| `decA` | `tk_r161_blob241.py` | 26 | `buf` | 否 |
| `rebase_page` | `tk_r166_replay.py` | 43 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r169_replay.py` | 39 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r188_replay.py` | 39 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r191_replay.py` | 39 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r193_replay.py` | 39 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r195_replay.py` | 39 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r198_replay.py` | 39 | `page_vm, buf` | 否 |
| `dec_block` | `tk_r213_dec_build.py` | 124 | `blk16` | 是（16 字节） |
| `rebase_page` | `tk_r220_machinereplay.py` | 50 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r221_smokereplay.py` | 46 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r222_midreplay.py` | 53 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r223_fnreplay.py` | 45 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r225_corereplay.py` | 45 | `page_vm, buf` | 否 |
| `sso` | `tk_r225_corereplay.py` | 565 | `s` | 是（24 字节） |
| `tree_node` | `tk_r225_corereplay.py` | 571 | `left, right, parent, black, key, val` | 是（80 字节） |
| `rebase_page` | `tk_r225_vminit.py` | 38 | `page_vm, buf` | 否 |
| `rebase_page` | `tk_r231_corereplay.py` | 52 | `page_vm, buf` | 否 |
| `body_of` | `tk_r238_body_battery.py` | 18 | `h32_hex, khronos` | 否 |
| `body_of` | `tk_r242_battery5.py` | 22 | `h32_hex, khronos` | 否 |
| `body_of` | `tk_r246_harvest.py` | 43 | `h32_hex, khronos` | 否 |
| `body_of` | `tk_r250_table_build.py` | 21 | `h32_hex, khronos` | 否 |
| `sm3x` | `tk_r258c_gbattery.py` | 53 | `data, iv=None, T=None, wkey=None, wmode=None, ff=True` | 是（32 字节） |
| `hmac_sm3` | `tk_r258c_gbattery.py` | 108 | `key, msg, block=64` | 是（32 字节） |
| `bswap_words` | `tk_r258c_gbattery.py` | 118 | `b` | 否 |
| `b64d` | `tk_r258c_gbattery.py` | 128 | `s` | 否 |
| `build.fn` | `tk_r258c_gbattery.py` | 410 | `p, tn=tn, form=form, e=en, ff=ff` | 是（32 字节） |
| `struct_analysis.fw` | `tk_r258c_gbattery.py` | 624 | `b` | 否 |
| `build_arx_rows.xorin` | `tk_r258c_gbattery.py` | 712 | `k96, r4, o` | 否 |
| `build_arx_rows.fn2` | `tk_r258c_gbattery.py` | 771 | `p, sn=sn, sf=sf, kf=kf, table=table` | 是（32 字节） |
| `_sm3` | `tk_r258e_g_emul.py` | 690 | `data` | 是（32 字节） |
| `s1_transform` | `tk_r260_pieces.py` | 631 | `inp, out_seed=None` | 否 |
| `s1_transform_full` | `tk_r260_pieces.py` | 666 | `inp` | 否 |
| `enc_block` | `tk_r264_g_pure.py` | 160 | `blk16, RK` | 是（16 字节） |
| `dec_block` | `tk_r264_g_pure.py` | 189 | `blk16, RK` | 是（16 字节） |
| `build_ek` | `tk_r264_g_pure.py` | 235 | `key16` | 否 |
| `build_dk_region` | `tk_r264_g_pure.py` | 239 | `key16` | 否 |
| `chain_step` | `tk_r264_g_pure.py` | 253 | `blk16, RK_dk` | 是（16 字节） |
| `ks32` | `tk_r264_g_pure.py` | 258 | `key16, seed16` | 是（32 字节） |
| `seed_from_r4` | `tk_r264_g_pure.py` | 267 | `r4` | 是（16 字节） |
| `enc_block` | `tk_r264_ks_study.py` | 92 | `blk16, RK` | 是（16 字节） |
| `enc_block_le` | `tk_r264_ks_study.py` | 102 | `blk16, RK` | 是（16 字节） |
| `ks_of_rec` | `tk_r264_ks_study.py` | 448 | `rec` | 否 |
| `dec_block` | `tk_r264_ks_study.py` | 568 | `blk16, RK` | 是（16 字节） |
| `xor_diff` | `tk_r330_corr.py` | 90 | `a, b` | 否 |
| `xor` | `tk_r334_statediff.py` | 37 | `a, b` | 否 |
| `image` | `tk_r42_ladon.py` | 20 | `lo, hi, label` | 否 |
| `L32` | `tk_r48_hash32_v2.py` | 13 | `v` | 是（4 字节） |
| `cbc_mac` | `tk_r48_ladonhash.py` | 32 | `k, iv, d` | 否 |
| `L32` | `tk_r48_md5.py` | 14 | `v` | 是（4 字节） |
| `pieces_of` | `tk_r68_formula.py` | 16 | `out, n` | 否 |
| `pieces_of` | `tk_r69_formula.py` | 17 | `out` | 否 |
| `blkI` | `tk_r98_strscan.py` | 26 | `src` | 否 |
| `blkK` | `tk_r98_strscan.py` | 45 | `src` | 否 |
| `blkJ` | `tk_r98_strscan.py` | 67 | `src` | 否 |
| `RSP._frame` | `tk_rsp_client.py` | 23 | `self, payload` | 否 |
| `sm3` | `tk_sm3.py` | 15 | `data` | 是（32 字节） |
| `run_unicorn.depatch` | `tk_unicorn_replay.py` | 87 | `page, data` | 否 |
| `run_unicorn.rd` | `tk_unicorn_replay.py` | 439 | `a, n` | 否 |


## 3. 有没有被用作整段 s1、head8 或 tail18

没有。

`sign_argus` 有两处。`tk_argus_pure_final.py` 252–256 行只在调用方已经给出 `pieces` 和 `seeds` 时调用 `s1_from_pieces`；256 行是同一调用或 `None`。`head8` 和 `tail18` 仍是形参。267 行 `wvar_of_rand2(rand2)` 的结果放进 `w`，用来和 `tail18` 里切出的 2 字节比较，不是整段 tail18。284 行 `envelope(...)` 的结果是整条 base64 token。`tk_argus_pure_draft.py` 的 `sign_argus` 同样只从 `s1_from_pieces` 得到 s1，返回值也是 `envelope` 的 token。`s1_from_pieces` 不在这次清点里。

同文件以及这两个 `sign_argus` 里，没有把清点内函数的返回值整段赋给 `s1`、`head8` 或 `tail18`，也没有把它整段放进这三个关键字。见到的赋值要么是 `bytes.fromhex`，要么是元组拆包（`fwd_of_s2`、`s1_of_payload` 返回的是元组，不在清点里），要么是 numpy 的 `astype` / `concatenate`。

清点里容易看成这三段、但不是的函数：

| 函数 | 位置 | 为何不算 |
|---|---|---|
| `build_tail` | `tk_argus_pure_final.py` 180 | 成功返回时是 18 字节，因为长度不是 18 就 `raise`。`x_bytes`、`y_bytes` 是入参。全目录没有调用。`ARGUS_HEAD8_TAIL_PURE.md` 已写明 `x_bytes` 原样拼进 tail18 |
| `s1_transform` | `tk_r260_pieces.py` 631 | 形参是 `inp`、`out_seed`。返回与 `inp` 等长的数组。同文件没有把它赋给 `s1`。`ARGUS_SEEDS_PURE.md` 已写明它返回整段数组，不是两字节 seeds |
| `s1_transform_full` | `tk_r260_pieces.py` 666 | 形参是 `inp`。同文件 563 行赋给 `out`，827 行赋给 `res` 后再切 32 字节去比 Ladon 的 `G`。没有传给 `sign_argus`。同一份 seeds 文档已记录它 |
| `transform` / `_transform` | `tk_argus_pure_final.py` 103，`tk_argus_pure_draft.py` 107，`tk_argus_pure.py` 35 | 返回与 `fwd` 等长的 S2 字节，不是 s1、head8 或 tail18 |
| `envelope` | 两处 pure 文件 | `sign_argus` 把它的返回值当作整条 token |
| `deg_tail` | `tk_argus_pure_final.py` 361 | 拼的是 `1011` 加材料里的 footer 十六进制，长度随该字段变化，不是 18 字节 tail18 |
| `pieces_of` | `tk_r68_formula.py` 16，`tk_r69_formula.py` 17 | 返回的是 pieces。造出 s1 的 `out_of` 形参含 `pieces` 和 `seeds`，不在本表 |

## 4. 比较

没有。未打开 `replay_snap_20261009_231541.json`，未比较第 0 字节，未运行上表里的函数。

未改代码。

这不是纯算交付。

