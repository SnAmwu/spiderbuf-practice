# X-Argus：回放 token 的 s1 与 fill_s1 返回值（2026-10-16）

本轮只比较 `artifacts/r43_real_fourpiece.json` 里已经保存的 `replay_degenerate`。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不新切 `S1[2:]`、`pieces`、`head8`、`tail`。不 XOR。不换样本。不对 R301 取 P。

这不是纯算交付。下面的全等只说明这一份已保存回放对象上的字节身份。

## 结论

token 里名为 `s1` 的字段，与 `fill_s1` 的已保存返回值，不是同一段。

`parse_argus` 返回的 `s1` 长度 189，第 0 字节 `0x17`。`replay_degenerate.S1_197_hex` 长度 197，第 0 字节 `0x05`。两边不全等。

同一解析过程里的 `untransform(pay[9:-18])` 整段（含开头 8 字节）长度 197，第 0 字节 `0x05`，与 `S1_197_hex` 全等。

本轮没有重跑 `fill_s1`。`fill_s1` 的返回值仍指 `docs/ARGUS_S1_UNDO_FIELD.md` 已核对的那段 `S1_197_hex`。

证据类型：对同一份已保存对象做离线逐字节对照。强度：这一对字节串的全等与不全等是确定性结果。没有统计不全等那一对里还有多少字节相同。没有外推到别的 token。

## 对象里与 X-Argus / S1 / frame 有关的字段

`replay_degenerate` 的键和字节长度如下。长度按 hex 或 base64 解码后的字节数。没有把这些数组的全文写进本文。

| 字段 | 字节长度 | 和本轮的关系 |
|---|---:|---|
| `argus_blob226_hex` | 226 | 完整原始 X-Argus |
| `S1_197_hex` | 197 | 已保存的 `fill_s1` 返回值 |
| `S2_205_hex` | 205 | 同对象里的 S2，本轮没有拿来比 |
| `rand3field` | 9 | 同对象里的 rand3 字段，本轮没有拿来比 |
| `cff_footer8` | 8 | 同对象里的 footer，本轮没有拿来比 |

没有名为 `frame` 的字段。没有名为 `argus_b64` 或 `X-Argus` 的字段。

同对象里还有 `ladon_b64`（解码 4 字节）和 `gorgon_replay`（26 字节）。这两个不是 X-Argus、S1 或 frame，没有参加比较。

父对象上的 `argus_b64` 没有读入这次比较。没有到别的 json 里另找 token。

## 比较

完整 token 用的是 `argus_blob226_hex` 的全部 226 字节。`parse_argus` 的第一行是 `base64.b64decode`，所以先对这 226 字节整段做 base64，没有删字节，也没有另切 token。

命令是项目 `.venv` 的 `python.exe`，只导入 `tk_argus_pure_final`。`parse_argus` 正常返回了字典。返回的 `s1` 与下面按同一函数体算出的 `s1` 相同；返回的 `s2` 与 `pay[9:-18]` 相同。

`pay` 是函数体里的那一个变量：`raw = base64.b64decode(token_b64)`，`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`。测得 `raw` 226 字节，`pay` 224 字节。切片仍是代码里已有的 `pay[9:-18]`，没有改。

```223:231:projects/tiktok/scripts/tk_argus_pure_final.py
def parse_argus(token_b64) -> dict:
    """反解全组件（诊断/取证）。pieces 族由 token 长推断。"""
    raw = base64.b64decode(token_b64)
    pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])
    r3f, tail18 = pay[:9], pay[-18:]
    s2 = pay[9:-18]
    pieces_len = len(s2) - 8 - 2            # |S2| - head8 - seeds
    head8, s1 = fwd_of_s2(s2)
```

```108:121:projects/tiktok/scripts/tk_argus_pure_final.py
def untransform(s2: bytes) -> bytes:
    n = len(s2)
    return bytes(s2[n - 1 - j] ^ MASK[(n - 1 - j) & 3] for j in range(n))
# ...
def fwd_of_s2(s2: bytes):
    fwd = untransform(s2)
    return fwd[:8], fwd[8:]
```

输出：

```text
S1_197 len 197 byte0 05
parse s1 len 189 byte0 17 eq False
untransform(pay[9:-18]) len 197 byte0 05 eq True
```

`s1` 与 `S1_197_hex` 不全等，才做了上面这一次整段比较。整段与 `S1_197_hex` 全等，所以没有进入「两段都不全等」之后的动作。没有 XOR，没有换样本，没有新的切片。

## 未改动

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
