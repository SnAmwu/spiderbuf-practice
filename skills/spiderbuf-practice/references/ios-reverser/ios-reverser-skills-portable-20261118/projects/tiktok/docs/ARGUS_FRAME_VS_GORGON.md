# X-Argus：f3、f31 载荷是否出现在已有 X-Gorgon 里（2026-10-16）

只回答一件事：回放记录里已有的 `X-Gorgon`，按该字段的实际编码转成字节之后，连续字节里有没有 f3 载荷 `b4f7cbbe07`，有没有 f31 载荷 `e6ee91b207`。`bytes.find` 计次数。命中才写偏移。两次都是 0 次就停止。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不用 `tk_sign_pure` 另算一条来替代。

已关闭的比较没有重做：`docs/ARGUS_FRAME_VS_LADON.md`。本轮没有再搜 Ladon。

证据类型：字段取自已保存的回放 JSON 的 `headers`。解码是项目 `.venv` 的 `python.exe` 调用 `bytes.fromhex`。次数是对解码字节做 `bytes.find` 的命中个数；未命中时 `bytes.find` 返回 `-1`。强度：下面的字符串、长度和次数是这次读取与这次调用的结果。

## 字段在哪

同一份 `061324` 回放记录：

- `artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Gorgon"]`
- `artifacts/replay_used_20261010_061324.json` 的 `headers["X-Gorgon"]`

两处字符串相同，长度都是 52：

`840440ad0000b77e4d67f43f417937b6201f144e7f42e157ba3a`

52 个字符全部属于 `0-9a-f`，长度是偶数。按 hex 解码。

## 解码

hex 解码得到 26 字节：

`840440ad0000b77e4d67f43f417937b6201f144e7f42e157ba3a`

这 26 字节再做 hex 编码，得到上面那条 52 字符字符串。

## 两次 find

搜索范围就是这 26 字节。针各 5 字节。

| 次 | 载荷 | 针 | `bytes.find` | 次数 | 偏移 |
|---|---|---|---|---|---|
| 1 | f3 | `b4f7cbbe07` | -1 | 0 | 无 |
| 2 | f31 | `e6ee91b207` | -1 | 0 | 无 |

两次都是 0 次。没有偏移。

## 未做

两次都是 0 次，所以没有再取别的切片，没有换另一条回放，没有用 `tk_sign_pure` 另造一条 X-Gorgon。

## 未改动

没有改代码。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
