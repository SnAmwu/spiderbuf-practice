# X-Argus：整段 untransform 解回后的两根 P（2026-10-16）

本轮只使用代码里已经写出的整段缓冲 `untransform(pay[9:-18])`。不取 `[8:]`。不把名为 `s1` 的字段、`pieces`、`head8`、`tail` 送进 undo。不试其它偏移。不连设备。不调用 IDA。不改 `tk_argus_pure_final.py`。不改 `tk_argus_s1_undo.py`。不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

`docs/ARGUS_S1_UNDO_FIELD.md` 与 `docs/ARGUS_REPLAY_S1_IDENTITY.md` 的已写结论保持不动。本轮回放门禁是对同一份已保存对象再测一次，通过后才处理 R301 的两条 token。

证据类型：对已保存回放对象和两条已保存 token 做离线逐字节对照，再在解出的 P 上做连续字节搜索。强度：全等、197/197，以及下面列出的次数，都是这一次运行的确定性结果。0 次只说明该连续字节串在该条 P 里没有出现。没有外推到其它 token。P 来自 token 上的这段缓冲，再经现成的 `frame_from_s1`。整条 X-Argus 仍未纯算。

## 结论

回放门禁通过。

`argus_blob226_hex` 按 `parse_argus` 的 pay 切法得到的 `untransform(pay[9:-18])` 长 197，第 0 字节 `0x05`，与 `S1_197_hex` 全等。对这段调用 `frame_from_s1`，回到原帧 **197/197**，第 0 字节 `0x08`。

随后只处理 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。两条 P 是：

| 记录 | P 的长度 | P 的第 0 字节 |
|---|---:|---|
| R301-00（`recs[0]`） | 181 | `0xef` |
| R301-01（`recs[1]`） | 197 | `0x08` |

三根连续针在两条 P 上的次数都是 0。0 次之后没有加针，没有 XOR，没有打开 holdout，没有改 `sign_argus`。

## 调用的函数

解释器是项目 `.venv` 的 `python.exe`。没有执行 `tk_argus_s1_undo.py` 的 `r301()`。那个函数读的是 `parse_argus(...)["s1"]`，本轮不用那段。

undo 用同文件现成的 `frame_from_s1`。连续搜索用同文件现成的 `count_needle`。pay 与 `untransform` 用 `tk_argus_pure_final` 里已经写出的函数。`parse_argus` 只用来核对 `s2 == pay[9:-18]`，以及用 `head2 ‖ wvar` 核对 rand#2。送进 `frame_from_s1` 的第一个参数是整段 `untransform(pay[9:-18])`。

```108:110:projects/tiktok/scripts/tk_argus_pure_final.py
def untransform(s2: bytes) -> bytes:
    n = len(s2)
    return bytes(s2[n - 1 - j] ^ MASK[(n - 1 - j) & 3] for j in range(n))
```

```226:228:projects/tiktok/scripts/tk_argus_pure_final.py
    pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])
    r3f, tail18 = pay[:9], pay[-18:]
    s2 = pay[9:-18]
```

```73:75:projects/tiktok/scripts/tk_argus_s1_undo.py
def frame_from_s1(s1, rand2):
    buf, pre0 = undo_s1_transform_full(s1)
    return undo_fill(buf, rand2), buf, pre0
```

```128:136:projects/tiktok/scripts/tk_argus_s1_undo.py
def count_needle(hay, needle):
    found = []
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return found
        found.append(i)
        start = i + 1
```

`count_needle` 第一次 `find` 返回 -1 时，列表是空的，次数记 0。没有把空结果记成偏移 0。

## 回放门禁

材料是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate`。`argus_blob226_hex` 解码为 226 字节，整段做 base64 后再交给与 `parse_argus` 相同的第一行 `base64.b64decode`。测得 `raw` 226 字节，`pay` 224 字节。切片是 `pay[9:-18]`。

原帧来自 `tk_argus_s1_undo.load_replay()`，也就是 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的那一帧。rand#2 用同文件常量 `RAND2_REPLAY = 0x111077db`。

```text
GATE raw 226 pay 224 full 197 full0 05 eq_S1 True
FRAME len 197 sha 9a718deef15be771 frame0 08 saved_eq True
UNDO eq 197/197 got_len 197 got0 08 identical True pre0 7a rand2 111077db
GATE_UNDO OK
```

`load_replay()` 读到的 `S1_197_hex` 与这次整段全等。原帧 sha256-16 是 `9a718deef15be771`。undo 结果与原帧逐字节相同。解出的第 0 字节是 `0x08`。`pre0` 是 `0x7a`。

同一轮还核对了 `parse_argus` 的 `s2` 与 `pay[9:-18]` 相同。名为 `s1` 的字段长 189，第 0 字节 `0x17`，与 `S1_197_hex` 不全等。这与 `docs/ARGUS_REPLAY_S1_IDENTITY.md` 已写的结果相同。本轮没有把这 189 字节送进 undo。

门禁两项都通过，才进入下面两条。

## 两条 token 的整段与 P

文件里有 18 条 `recs`。本轮只取下标 0 和 1。token 是各条 `sign.headers["X-Argus"]`。pay 切法与上面相同。

rand#2 是该条 `randlog` 里 `fn == "rand"` 的第 2 次（下标 1）。`frame_from_s1` 必须有这个参数，`undo_fill` 用它生成 keystream。两条都有 5 次 `rand`。这个整数与同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数相同，才调用 undo。两条都相同：R301-00 是 `0x1eaf6319`，R301-01 是 `0x7007cc35`。

| 记录 | raw | pay | 整段长度 | 整段第 0 字节 | rand#2 | P 长度 | P 第 0 字节 | pre0 |
|---|---:|---:|---:|---|---|---:|---|---|
| R301-00 | 210 | 208 | 181 | `0x00` | `0x1eaf6319` | 181 | `0xef` | `0x3a` |
| R301-01 | 226 | 224 | 197 | `0x64` | `0x7007cc35` | 197 | `0x08` | `0xcb` |

`pay` 长度等于 `9 + 整段 + 18`。`parse_argus` 的 `s2` 与 `pay[9:-18]` 相同，整段等于 `untransform(s2)`。同一次 parse 里名为 `s1` 的字段，R301-00 长 173，R301-01 长 189。送进 undo 的长度是 181 与 197。

R301-01 的 P 第 0 字节也是 `0x08`，长度也是 197。它的 undo 输入第 0 字节是 `0x64`。回放整段第 0 字节是 `0x05`。这里只记下各自测到的字节，没有把这条 P 与回放原帧逐字节比较。

## 三根连续针

只在上面两条 P 上搜索。针是连续字节串。

ASCII khronos 使用本轮指定的字节。两条的 `X-Khronos` 与指定字节相同：R301-00 是 `1791816651`，R301-01 是 `1791816652`。

khronos 小端 uint32 是这两个整数的 4 字节小端。R301-00 搜的是 `cbf3cc6a`。R301-01 搜的是 `ccf3cc6a`。

两条 `url` 在 `?` 之后的 query 都是 `aid=1233&count=10`，与指定字符串全等，所以没有跳过 SM3。`params` 是 null，query 取自该条 `url`。SM3 用 `projects/tiktok/scripts/tk_sm3.py` 的 `sm3`。先核 `sm3(b"abc")`，得到 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`，与该文件里的测试向量相同。`sm3(b"aid=1233&count=10")[:8]` 是 `5f88e41a6cec9015`。两条 query 相同，所以这 8 字节相同，各在自己的 P 里搜一次。

| 记录 | 针 | 搜到的字节 | 次数 | 偏移 |
|---|---|---|---:|---|
| R301-00 | ASCII khronos | `1791816651` | 0 | 无 |
| R301-00 | khronos 小端 uint32 | `cbf3cc6a` | 0 | 无 |
| R301-00 | `SM3(query)[:8]` | `5f88e41a6cec9015` | 0 | 无 |
| R301-01 | ASCII khronos | `1791816652` | 0 | 无 |
| R301-01 | khronos 小端 uint32 | `ccf3cc6a` | 0 | 无 |
| R301-01 | `SM3(query)[:8]` | `5f88e41a6cec9015` | 0 | 无 |

六次搜索的 `count_needle` 返回都是空列表。

六次都是 0。没有加第四根针。没有 XOR。没有读 R301-15、R301-16、R301-17。没有调用 `sign_argus`，也没有修改它。

## 未改动

`tk_argus_pure_final.py` 没有改。`tk_argus_s1_undo.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
