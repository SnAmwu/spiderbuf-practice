# X-Argus：f3、f31 载荷是否出现在已有 X-Ladon 里（2026-10-16）

只回答一件事：回放记录里已有的 `X-Ladon`，标准 base64 解码之后，连续字节里有没有 f3 载荷 `b4f7cbbe07`，有没有 f31 载荷 `e6ee91b207`。`bytes.find` 计次数。命中才写偏移。两次都是 0 次就停止。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不另算一条 Ladon。

已关闭的比较没有重做：`docs/ARGUS_FRAME_SIGNKEY_SM3.md`。本轮没有再算 SM3。

证据类型：字段取自已保存的回放 JSON。解码是项目 `.venv` 的 `python.exe` 调用标准库 `base64.b64decode`。次数是对解码字节做 `bytes.find` 的返回。强度：下面的字符串、长度和次数是这次读取与这次调用的结果。

## 字段在哪

`artifacts/r43_real_fourpiece.json` 的 `replay_degenerate` 键是 `ladon_b64`、`argus_blob226_hex`、`S1_197_hex`、`S2_205_hex`、`rand3field`、`cff_footer8`、`gorgon_replay`。这里没有键 `X-Ladon`。

同一份文件的 `session` 是 `061324`。同一次回放记录是：

- `artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Ladon"]`
- `artifacts/replay_used_20261010_061324.json` 的 `headers["X-Ladon"]`

两处字符串相同，长度都是 48：

`ihH5LiAgnkKMGnoz1K1uvE95FYG2+oiZxAr1GenLCW2OOeZg`

`r43_real_fourpiece.json` 顶层 `ladon_b64` 与这串相同。顶层键名是 `ladon_b64`。本轮搜索用的是上面两份回放里的键 `X-Ladon`。

## 解码

标准 base64 解码得到 36 字节：

`8a11f92e20209e428c1a7a33d4ad6ebc4f791581b6fa8899c40af519e9cb096d8e39e660`

这 36 字节与同一份 `r43_real_fourpiece.json` 里已有的 `ladon36_hex` 相同。

## 两次 find

搜索范围就是这 36 字节。针各 5 字节。

| 次 | 载荷 | 针 | 次数 | 偏移 |
|---|---|---|---|---|
| 1 | f3 | `b4f7cbbe07` | 0 | 无 |
| 2 | f31 | `e6ee91b207` | 0 | 无 |

两次都是 0 次。没有偏移。

## 未做

两次都是 0 次，所以没有拆这 36 字节里的 h32，没有再取别的切片，没有换另一条回放，没有用纯算另造一条 X-Ladon。

## 未改动

没有改代码。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
