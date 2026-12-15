# X-Argus：parse_argus 没有 fill_s1 的返回值字段（2026-10-16）

本轮只回答一件事：设备 token 经过 `parse_argus` 之后，返回字典里哪个字段等于 `fill_s1` 的返回值。不连设备。不调用 IDA。不改 `tk_argus_pure_final.py`。不改 `sign_argus`。不改 `tk_argus_s1_undo.py`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

## 结论

没有这样的字段。

`tk_argus_s1_undo.py` 的回放验收本轮重跑过。undo 后仍是 **197/197**，第 0 字节是 `0x08`。

因为没有字段，R301-00 与 R301-01 都没有取输入，没有调用 undo，没有两条 P。三根针没有搜索，所以本轮没有匹配次数。没有按偏移去试 `S1[2:]`、`pieces`、`head8` 或 `tail`。

## fill_s1 返回什么

`fill_s1` 在 `tk_argus_device_fill_check.py`。它先按地址逆序把 `fill_piece` 写入缓冲，返回值是这段缓冲经过 `s1_transform_full` 之后的字节：

```34:41:projects/tiktok/scripts/tk_argus_device_fill_check.py
def fill_s1(frame, rand2):
    """已成立的 061324 重放排法：每个帧字节一次，写出按地址逆序，再进 S1 机。"""
    ks = fill_keystream(rand2)
    n = len(frame)
    buf = bytearray(n)
    for k in range(n):
        buf[n - 1 - k] = fill_piece(frame[k], ks[(4 * k) % 32], ks[(4 * k + 1) % 32])
    return s1_transform_full(bytes(buf))
```

`s1_transform_full` 在 `tk_r260_pieces.py`。收尾覆盖 `out[0]`，然后返回 `bytes(out)`：

```688:693:projects/tiktok/scripts/tk_r260_pieces.py
    # ---- epilogue（b310-b364）----
    pre0 = out[0]                                  # prologue 值（b354/b358 仍读到它）
    out[n - 1] = out[n - 2] ^ inp[n - 1]           # b318/b31c: out[n-1] = out[n-2] ^ in[n-1]
    s = sum(out[1:n]) & M32                        # b334-b350: R2 逐字节累加(每步 &0xFF)，末字节不加掩码
    out[0] = ((out[1] ^ pre0) + (s & 0xFF) + 0) & 0xFF   # b354-b364: (out[1]^pre0) + R2 → 低字节
    return bytes(out)
```

回放材料是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.S1_197_hex`。本轮 `load_replay()` 读到长度 197，第 0 字节 `0x05`。这与 `docs/ARGUS_REPLAY_ROUNDTRIP.md` 已记下的 `fill_s1` 输出第 0 字节 `0x05` 相同。这个字节是上面第 692 行写下的收尾字节。

## parse_argus 实际返回的字段

`tk_argus_s1_undo.py` 入口导入的是 `tk_argus_pure_final.parse_argus`。这个函数不调用 `fill_s1`，也不调用 `s1_transform_full`。

```223:237:projects/tiktok/scripts/tk_argus_pure_final.py
def parse_argus(token_b64) -> dict:
    """反解全组件（诊断/取证）。pieces 族由 token 长推断。"""
    raw = base64.b64decode(token_b64)
    pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])
    r3f, tail18 = pay[:9], pay[-18:]
    s2 = pay[9:-18]
    pieces_len = len(s2) - 8 - 2            # |S2| - head8 - seeds
    head8, s1 = fwd_of_s2(s2)
    x, wvar, y, L = split_tail(tail18)
    return {'raw_len': len(raw), 'head2': raw[:2], 'rand3field': r3f,
            'rand3_le': int.from_bytes(r3f[1:5], 'little'), 'rr3_tail': r3f[5:9],
            's2': s2, 'head8': head8, 's1': s1, 'seeds': s1[:2],
            'pieces': pieces_from_s1(s1), 'pieces_len': pieces_len,
            'tail18': tail18, 'tail_x': x, 'wvar': wvar, 'tail_y': y, 'tail_L': L,
            'family_marker': FAMILY_MARKER.get(pieces_len)}
```

`fwd_of_s2` 把解开的前向字节切成两段：

```119:121:projects/tiktok/scripts/tk_argus_pure_final.py
def fwd_of_s2(s2: bytes):
    fwd = untransform(s2)
    return fwd[:8], fwd[8:]
```

返回字典里每个字段的取值表达式如下。右列是该表达式调用的函数。

| 字段 | 取值表达式 | 来源函数 |
|---|---|---|
| `raw_len` | `len(raw)` | `base64.b64decode` |
| `head2` | `raw[:2]` | 同上 |
| `rand3field` | `pay[:9]` | `aes_cbc_decrypt` 后切片 |
| `rand3_le` | `int.from_bytes(r3f[1:5], 'little')` | 同上 |
| `rr3_tail` | `r3f[5:9]` | 同上 |
| `s2` | `pay[9:-18]` | 同上 |
| `head8` | `untransform(s2)[:8]` | `fwd_of_s2` |
| `s1` | `untransform(s2)[8:]` | `fwd_of_s2` |
| `seeds` | `s1[:2]` | 取 `s1` 前两字节 |
| `pieces` | `pieces_from_s1(s1)` | R69 的 `pieces_from_s1` |
| `pieces_len` | `len(s2) - 8 - 2` | 长度算术 |
| `tail18` | `pay[-18:]` | 切片 |
| `tail_x` | `split_tail(tail18)[0]` | `split_tail` |
| `wvar` | `split_tail(tail18)[1]` | `split_tail` |
| `tail_y` | `split_tail(tail18)[2]` | `split_tail` |
| `tail_L` | `split_tail(tail18)[3]` | `split_tail` |
| `family_marker` | `FAMILY_MARKER.get(pieces_len)` | 族表 |

同文件开头把 token 里的 S1 写成 R69 形式：`S1 = [seed0, seed1] ‖ expand(pieces)`。正向构造函数是 `s1_from_pieces`。它把 `seeds` 放进输出前两字节，后面按 R69 递推填写，返回前不调用 `s1_transform_full`：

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

`sign_argus` 在缺 `s1` 时走的也是 `s1_from_pieces`，参数是 `pieces` 与 `seeds`，或 `pieces_from_frame(frame, state)` 再加 `seeds`。函数体里没有 `fill_s1`。

`tk_argus_device_fill_check.control` 把两边分成两个变量：`pred = fill_s1(frame, 0x111077DB)`，`dev = parse_argus(real["argus_b64"])["s1"]`。通过条件要求 `pred == replay_s1`。它不要求 `pred == dev`。

`tk_argus_pure_draft.parse_argus` 同样不调用 `fill_s1`。它的 `w4, s1 = fwd_of_s2(s2)`，`s1` 仍是 `untransform(s2)[8:]`，`pieces` 仍是 `pieces_from_s1(s1)`。草稿多出来的名字是 `w4` 和 `footer`，取值也不是 `s1_transform_full` 的返回值。undo 入口用的是终版 `tk_argus_pure_final.parse_argus`。

因此名为 `s1` 的字段是 `untransform(pay[9:-18])[8:]`。`seeds` 是它的前两字节。`pieces` 是对这段字节做 R69 逆推。这三个表达式都不是 `fill_s1` 的 `return s1_transform_full(bytes(buf))`。

## undo 入口读的是两段不同的字节

回放路径不经过 `parse_argus`。`load_replay` 读的是 `replay_degenerate.S1_197_hex`：

```91:99:projects/tiktok/scripts/tk_argus_s1_undo.py
def load_replay():
    text = open(os.path.join(ART, "r65_writes_061324.json"), encoding="utf-8").read()
    hits = [h for h in frames_in_text(text) if h.get("ok") and h.get("va") == FRAME_VA]
    if len(hits) != 1:
        raise RuntimeError("0x2200008c0 可编码帧 %d 条，期望 1" % len(hits))
    frame = hits[0]["frame"]
    real = json.load(open(os.path.join(ART, "r43_real_fourpiece.json"), encoding="utf-8"))
    s1 = bytes.fromhex(real["replay_degenerate"]["S1_197_hex"])
    return frame, s1
```

`r301()` 读的是 `parse_argus(token)["s1"]`。`docs/ARGUS_S1_UNDO.md` 已记下那次 R301-00 的这段长度 173，前两字节是 seeds `34bd`。本轮没有再执行 `r301()`，也没有再对那段字节搜针。

## 回放

只调用了 `load_replay()` 和 `replay()`。命令是项目 `.venv` 的 `python.exe`。输出：

```text
LOADED frame_len 197 frame0 08 s1_len 197 s1_0 05
REPLAY frame_len 197 sha 9a718deef15be771 frame0 08 s1_len 197
EXISTING pieces_from_s1 len 195 eq_frame False pieces0 9a buf2 ed mid_3_to_195 193/193
EXISTING s1_invert_first32 n 30 bytes 30 eq_frame False in2 9a buf2 ed mid_3_to_31 29/29
REPLAY undo 197/197 byte0 08 pre0 7a buf196 75 first none
REPLAY_RETURN OK len 197 byte0 08 eq True
```

原帧 sha256-16 仍是 `9a718deef15be771`。undo 结果与原帧逐字节相同，197/197。解出的第 0 字节是 `0x08`。

## R301 与三根针

没有执行。两条 P 的长度和第 0 字节都没有测。ASCII khronos、khronos 小端 uint32、`SM3(query)[:8]` 都没有搜。query 是否为 `aid=1233&count=10` 也没有查，因为没有进入取字段这一步。

## 未改动

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。`tk_argus_s1_undo.py` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
