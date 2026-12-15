# X-Argus：226 字节是否作为连续子串出现在 242 字节里（2026-10-16）

只判断一件事：`artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex` 解出的字节，是否作为连续子串出现在 `artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Argus"]` 按标准 base64 解码后的字节里。

先核对两边长度是 226 和 242。不是就停止。是的话只用 `bytes.find`。命中 0 次就停止，不换别的对齐方式。不把结果解释成封装公式。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。`docs/ARGUS_FRAME_F6_SUM.md` 里的 `197 + 87` 没有改。

证据类型：项目 `.venv` 的 `python.exe` 用 `json` 读上述两个文件。226 字节用 `bytes.fromhex`。242 字节用标准库 `base64.b64decode(..., validate=True)`。子串用 `bytes.find`，再从每个下一字节起重复 `find` 计次数。强度：下表是这次调用的返回值。

## 长度

`argus_blob226_hex` 是字符串，长度 452，没有空白，长度是偶数。`bytes.fromhex` 得到 226 字节。开头 8 字节是 `db7778254058d310`，末尾 8 字节是 `28ca8b1ff1d43a6d`。

`X-Argus` 是字符串，长度 324，含 `+`、`/` 和末尾一个 `=`。按标准 base64 解码得到 242 字节。`base64.b64encode` 再编码，与原文相同。原文是：

`23dPyxQbu5QymlcQhFYEmRgavEc01DJtCQ5tOG1LNUQdgkX4NfqnQ5/NWPfmZXmRhSscazqVKyrTyN2MLkv1SHfR/ifIYBJ64skbaNaMJxlin4sotdK6iU0OON6QzxoSb4wHzGWlhUWQRmOz7M1oDT5SaXDYxDlkDqfaxDX9fbhpXyDdfDLwCPRWX7A1CkcrwrJTSJUv7ZG0lUqDbaqnIANLnBEer/e+0/8Yd1qeetmWInvGjVGOfFYV8Y22FVQyeoP2LbeIkyzQzCmMLs5TcDB8bLM6LL6FwkVPpU85q2nKalmz/jHXF32ROSQImBANLXM=`

| 来源 | 解码 | 字节数 |
|---|---|---:|
| `replay_degenerate.argus_blob226_hex` | `bytes.fromhex` | 226 |
| `headers["X-Argus"]` | 标准 base64 | 242 |

两边分别是 226 和 242。核对通过，继续 `find`。

## find

在 242 字节上查找这 226 字节。`bytes.find` 返回 `-1`。从偏移 0 起，每命中一次就把起点加 1 再找，命中次数是 0。

0 次。本轮在这里停止。没有偏移。前面有多少字节、后面有多少字节都没有计算。没有换别的对齐方式。

## 未改动

没有改代码。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
