# X-Argus：回放 token 的 head8、seeds、s1 切片（2026-10-16）

本轮只核对 `artifacts/r43_real_fourpiece.json` 里 `replay_degenerate` 这一条已保存回放 token 的三个切片。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不改 XOR 周期。不搜 khronos。不做 R301。不改切片起点。不拿 `pieces`、`tail`、`frame` 凑结果。

解释器是项目 `.venv` 的 `python.exe`。解析用 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `parse_argus`。`untransform`、`aes_cbc_decrypt`、`K_ARGUS`、`IV_ARGUS` 来自同一文件。

## 切法

样本是 `replay_degenerate.argus_blob226_hex` 的全部 226 字节。`parse_argus` 第一行是 `base64.b64decode`，所以先把这 226 字节整段做 base64，没有删字节。

`U` 的切法与 `parse_argus` 源码里这一行相同：`s2 = pay[9:-18]`，再 `untransform`。没有另选偏移。

```223:234:projects/tiktok/scripts/tk_argus_pure_final.py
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
```

```108:121:projects/tiktok/scripts/tk_argus_pure_final.py
def untransform(s2: bytes) -> bytes:
    n = len(s2)
    return bytes(s2[n - 1 - j] ^ MASK[(n - 1 - j) & 3] for j in range(n))


def s2_of(s1: bytes, head8: bytes) -> bytes:
    if len(head8) != 8:
        raise ValueError('head8 须 8B')
    return transform(head8 + s1)


def fwd_of_s2(s2: bytes):
    fwd = untransform(s2)
    return fwd[:8], fwd[8:]
```

测得 `raw` 226 字节，`pay` 224 字节，`pay[9:-18]` 197 字节。`parse_argus` 返回的 `s2` 与这次独立算出的 `pay[9:-18]` 相同。`U = untransform(pay[9:-18])`。

## U 与 S1_197

`replay_degenerate.S1_197_hex` 长度 197，第 0 字节 `0x05`。`U` 长度 197，第 0 字节 `0x05`。两边全等，所以继续做下面三项。

`U` 与 `S1_197_hex` 的 hex：

```text
0588833b18896837173f8538222a6ce8d3504dc6c88bd36f8e3fbe4dcf750656463027e49277628e1d89069310f8948644972f7de822dc79cd18b4cc16ae6fe3d046d8e445e8ce14d5f2125e13e66f2c66f4eb4f65dbf004e5b584f31928b595fd5a71517097931ae9a9260a3ccd1bd0131f5863ca68703e1cbd0def8a96c942dd5b1876df2a4682d473710204e7ec0d5957dc4f2f12be1b4f69d9bbcb7dbc18233e548fee6fcdd873f685d6597516c0587c1f0b600d1f12b01e217175f53c6cadb4c7fd88
```

## 三项

比较只用 `parse_argus` 返回的 `head8`、`seeds`、`s1`，对 `U[0:8]`、`U[8:10]`、`U[8:]`。

### 1. head8 与 U[0:8]

两边都是 8 字节。全等。

```text
parse_argus head8  0588833b18896837
U[0:8]             0588833b18896837
```

### 2. seeds 与 U[8:10]

两边都是 2 字节。全等。

```text
parse_argus seeds  173f
U[8:10]            173f
```

### 3. s1 与 U[8:]

两边都是 189 字节，第 0 字节 `0x17`。全等。

```text
parse_argus s1  173f8538222a6ce8d3504dc6c88bd36f8e3fbe4dcf750656463027e49277628e1d89069310f8948644972f7de822dc79cd18b4cc16ae6fe3d046d8e445e8ce14d5f2125e13e66f2c66f4eb4f65dbf004e5b584f31928b595fd5a71517097931ae9a9260a3ccd1bd0131f5863ca68703e1cbd0def8a96c942dd5b1876df2a4682d473710204e7ec0d5957dc4f2f12be1b4f69d9bbcb7dbc18233e548fee6fcdd873f685d6597516c0587c1f0b600d1f12b01e217175f53c6cadb4c7fd88
U[8:]           173f8538222a6ce8d3504dc6c88bd36f8e3fbe4dcf750656463027e49277628e1d89069310f8948644972f7de822dc79cd18b4cc16ae6fe3d046d8e445e8ce14d5f2125e13e66f2c66f4eb4f65dbf004e5b584f31928b595fd5a71517097931ae9a9260a3ccd1bd0131f5863ca68703e1cbd0def8a96c942dd5b1876df2a4682d473710204e7ec0d5957dc4f2f12be1b4f69d9bbcb7dbc18233e548fee6fcdd873f685d6597516c0587c1f0b600d1f12b01e217175f53c6cadb4c7fd88
```

## 结论

设备 token 的 `head8` 与 `seeds` 是 `fill_s1` 输出的切片。`head8` 是这 197 字节的 `[0:8]`，`seeds` 是 `[8:10]`。`parse_argus` 的 `s1` 是同一缓冲的 `[8:]`，189 字节。

本轮没有重跑 `fill_s1`。`U` 与已保存的 `S1_197_hex` 全等。`docs/ARGUS_REPLAY_ROUNDTRIP.md` 已记下：这条回放帧经 `fill_s1(原帧, 0x111077db)` 与 `S1_197_hex` 是 197/197，第 0 字节 `0x05`。`docs/ARGUS_REPLAY_S1_IDENTITY.md` 已记下：`S1_197_hex` 是已保存的 `fill_s1` 返回值。

纯算仍要先生成进入 `fill_s1` 的帧。这不是交付，因为帧还不能从 query、body、khronos、rand 生成，也没有 3 条 holdout token。

证据类型：对同一份已保存回放对象做离线逐字节对照。强度：这一对 197 字节缓冲，以及从它切出的 8、2、189 字节，全等是确定性结果。没有外推到别的 token。

## 未改动

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。

## R301-00 与 R301-01

本轮只核对 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`，即 R301-00、R301-01。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不生成帧。不重跑上一节的回放 token。切片起点仍是 `pay[9:-18]`。没有做其它记录。

解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`untransform`、`aes_cbc_decrypt`、`K_ARGUS`、`IV_ARGUS` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。token 是各条 `sign.headers["X-Argus"]`。

`U` 与上一节相同：`raw = base64.b64decode(token)`，`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`，`s2 = pay[9:-18]`，`U = untransform(s2)`。两条上 `parse_argus` 返回的 `s2` 都与这次独立算出的 `pay[9:-18]` 相同。

### R301-00（recs[0]）

`raw` 210 字节，`pay` 208 字节，`pay[9:-18]` 181 字节，`U` 181 字节。`pay` 尾部 `pay[-18:]` 是 18 字节，不在 `U` 里。

#### 1. head8 与 U[0:8]

两边都是 8 字节，第 0 字节 `0x00`。全等。

```text
parse_argus head8  0083cef325fb2152
U[0:8]             0083cef325fb2152
```

#### 2. seeds 与 U[8:10]

两边都是 2 字节。全等。

```text
parse_argus seeds  34bd
U[8:10]            34bd
```

#### 3. s1 与 U[8:]

两边都是 173 字节，第 0 字节 `0x34`。全等。

### R301-01（recs[1]）

`raw` 226 字节，`pay` 224 字节，`pay[9:-18]` 197 字节，`U` 197 字节。`pay` 尾部 `pay[-18:]` 是 18 字节，不在 `U` 里。

#### 1. head8 与 U[0:8]

两边都是 8 字节，第 0 字节 `0x64`。全等。

```text
parse_argus head8  648147cfbc721bdb
U[0:8]             648147cfbc721bdb
```

#### 2. seeds 与 U[8:10]

两边都是 2 字节。全等。

```text
parse_argus seeds  086f
U[8:10]            086f
```

#### 3. s1 与 U[8:]

两边都是 189 字节，第 0 字节 `0x08`。全等。

### 这两条的结论

两条的三项都全等。

这两条设备 token 的 `head8` 和 `seeds` 也是 fill 输出的切片。`head8` 是 `U[0:8]`，`seeds` 是 `U[8:10]`。`parse_argus` 的 `s1` 是同一缓冲的 `U[8:]`。上一节已经记下回放 token 上这段 `U` 与已保存的 `fill_s1` 返回值全等。本轮没有重跑 `fill_s1`。

纯算要生成的是进入 `fill_s1` 的帧，外加 `pay` 尾部那截不在 `U` 里的 tail。两条的 tail 都是 `pay[-18:]`，18 字节。`sign_argus` 没有改。这不是 3 条 holdout 交付。

证据类型：对这两份已保存设备 token 做离线逐字节对照。强度：这两条上 head8、seeds，以及 s1 与 `U[8:]` 的全等是确定性结果。没有外推到其它记录。本轮没有生成帧。

### 未改动（本轮）

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只在这份文档追加本节。

## pay 最后 18 字节与 split_tail

本轮只核对上一节那句「tail 在 `pay[-18:]`」是不是逐字节成立。样本三条：`artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex`，以及 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不生成帧。不生成 tail。不改拼回顺序。

解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`split_tail`、`build_tail`、`aes_cbc_decrypt`、`K_ARGUS`、`IV_ARGUS` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。`tk_argus_tail_xy.py` 没有把 X、wvar、Y、L 拼回字节串的函数。拼回用的是 `build_tail`。

回放 token 与本文第一节相同：226 字节整段做 base64，再交给 `parse_argus`。R301 两条的 token 是 `sign.headers["X-Argus"]`。`pay` 由 `aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])` 独立算出。raw tail 取 `pay[-18:]`。

`split_tail` 返回 `(x_bytes, wvar, y_bytes, L)`。`build_tail` 已经采用的拼回是 `x_bytes + wvar + y_bytes + bytes([L])`，其中 `L = len(y_bytes) + 1`。本轮调用的就是这个函数。

```180:190:projects/tiktok/scripts/tk_argus_pure_final.py
def build_tail(wvar: bytes, x_bytes: bytes, y_bytes: bytes) -> bytes:
    """tail18 = X ‖ wvar(2) ‖ Y ‖ [L]，L = |Y|+1 = 16-|X|（族标记 == wvar 到末尾的字节数，21/21 验证）。
    X/Y 为随签材料（未定式，见 [M4]）。族由 |X| 决定：0→203族, 7→171族, 14→187族。"""
    if len(wvar) != 2:
        raise ValueError('wvar 须 2B')
    L = len(y_bytes) + 1
    if len(x_bytes) + 2 + len(y_bytes) + 1 != 18:
        raise ValueError('tail 长度须 18')
    if L != 16 - len(x_bytes):
        raise ValueError('X/Y 不满足 marker 不变式（L=%d, 16-|X|=%d）' % (L, 16 - len(x_bytes)))
    return x_bytes + wvar + y_bytes + bytes([L])
```

三条的 `pay[-18:]` 长度都是 18。`parse_argus` 返回的 `tail18`、`tail_x`、`wvar`、`tail_y`、`tail_L` 与对这份 `pay[-18:]` 调用 `split_tail` 的结果相同。`build_tail` 的返回值与这 18 字节逐字节相同。

### replay_degenerate

18/18。两边都是：

```text
ff7ffeffff7ffeff10110105165b6cb0f908
```

`|X|=8`，`wvar=1011`，`|Y|=7`，`L=0x08`。

### R301-00（recs[0]）

18/18。两边都是：

```text
fa874bfffa074baf1ef9e79c71c410405609
```

`|X|=7`，`wvar=af1e`，`|Y|=8`，`L=0x09`。

### R301-01（recs[1]）

18/18。两边都是：

```text
806cda6546a488ffffc788ff7fc70770c702
```

`|X|=14`，`wvar=0770`，`|Y|=1`，`L=0x02`。

### 这三条的结论

三条都是 18/18，没有第一处差异。`pay` 最后 18 字节就是 `split_tail` 切开、再由 `build_tail` 按上面的顺序拼回的那一段。

纯算仍要生成进入 `fill_s1` 的帧，以及这 18 字节里尚未由 rand#2 决定的部分。本轮没有生成帧，也没有生成这 18 字节。`sign_argus` 没有改。这不是 3 条 holdout 交付。

证据类型：对这三份已保存 token 做离线逐字节对照。强度：这三份 `pay[-18:]` 与 `build_tail` 拼回全等是确定性结果。没有外推到其它记录。

### 未改动（tail 核对）

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只在这份文档追加本节。
