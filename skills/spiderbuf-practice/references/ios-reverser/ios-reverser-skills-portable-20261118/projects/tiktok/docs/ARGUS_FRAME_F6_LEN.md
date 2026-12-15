# X-Argus：f15 内层字段 6 是否等于 URL 长度（2026-10-16）

只回答一件事：回放 061324、khronos `1791584032` 上，f15 内层字段 6 的 varint 值 284，是否等于这一次请求的三个字节长度之一。三个长度是整个 URL、path、query。path 不含 scheme/host，含开头的 `/`，不含 query。query 不含 `?`。三个都不是就停止。不把 288 拿来凑。不加常数。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。

证据类型：URL 原文是项目 `.venv` 的 `python.exe` 用 `json` 读 `artifacts/replay_snap_20261010_061324.json` 顶层 `url` 的返回值。path 与 query 是同一次进程里 `urllib.parse.urlsplit` 切开的结果。三个长度是这段 ASCII 原文的 UTF-8 字节数。强度：下表是这次读到的原文和字节数。字段 6 的值 284、载荷 `9c02` 取自 `docs/ARGUS_FRAME_F15_INNER.md` 里 khronos `1791584032` 的字段 6。query 用本轮给定的 `aid=1233&count=10`（17 字节）核对。

## 读到的 URL

文件是 `artifacts/replay_snap_20261010_061324.json`。顶层 `url` 原文是：

`https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10`

同一文件 `headers["X-Khronos"]` 是 `1791584032`。整段 URL 是 ASCII，没有 fragment。`artifacts/replay_used_20261010_061324.json` 的文本里没有 `url`。这一次的 URL 只来自上面这份快照。

## 三个长度

| 段 | 字节原文 | 字节数 |
|---|---|---:|
| 整个 URL | `https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10` | 87 |
| path | `/aweme/v1/user/follower/list/` | 29 |
| query | `aid=1233&count=10` | 17 |

query 与已知 `aid=1233&count=10` 逐字节相同。已知串的字节数是 17。核对通过。

## 与 284 比较

| 段 | 字节数 | 等于 284 |
|---|---:|---|
| 整个 URL | 87 | 否 |
| path | 29 | 否 |
| query | 17 | 否 |

三个长度都不等于 284。本轮在这里停止。没有用 khronos `1791584222` 上的 288。没有加常数。284 没有命中，所以没有去看 `9649976d` 那条有没有自己的 URL，也没有借用 061324 的 URL。

## 未改动

`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。

## 三个签名头解码后的字节数之和（2026-10-16）

上一节的整个 URL 87、path 29、query 17 没有重算。本轮只读同一份 `artifacts/replay_snap_20261010_061324.json` 的 `headers` 里已经存在的 `X-Gorgon`、`X-Ladon`、`X-Argus`。按各自编码解码成字节，写下三个长度以及三者之和，只判断这个和是否等于 284。

证据类型：三个字符串是项目 `.venv` 的 `python.exe` 用 `json` 读该文件 `headers` 的返回值。`X-Gorgon` 用 `bytes.fromhex`。`X-Ladon` 与 `X-Argus` 用标准库 `base64.b64decode`，`validate=True`。长度是解码结果的 `len`。和是这三个 `len` 相加。强度：下表是这次调用的返回值。

### 读到的字符串与编码

`X-Gorgon` 长度 52，字符都属于 `0-9a-f`，长度是偶数，按 hex 解码：

`840440ad0000b77e4d67f43f417937b6201f144e7f42e157ba3a`

解码 26 字节。再做 hex 编码，与上面这串相同。

`X-Ladon` 长度 48，含 `+`，没有 `-` 或 `_`，长度可被 4 整除，按标准 base64 解码：

`ihH5LiAgnkKMGnoz1K1uvE95FYG2+oiZxAr1GenLCW2OOeZg`

解码 36 字节。`base64.b64encode` 再编码，与上面这串相同。

`X-Argus` 长度 324，含 `+`、`/` 和末尾一个 `=`，按标准 base64 解码：

`23dPyxQbu5QymlcQhFYEmRgavEc01DJtCQ5tOG1LNUQdgkX4NfqnQ5/NWPfmZXmRhSscazqVKyrTyN2MLkv1SHfR/ifIYBJ64skbaNaMJxlin4sotdK6iU0OON6QzxoSb4wHzGWlhUWQRmOz7M1oDT5SaXDYxDlkDqfaxDX9fbhpXyDdfDLwCPRWX7A1CkcrwrJTSJUv7ZG0lUqDbaqnIANLnBEer/e+0/8Yd1qeetmWInvGjVGOfFYV8Y22FVQyeoP2LbeIkyzQzCmMLs5TcDB8bLM6LL6FwkVPpU85q2nKalmz/jHXF32ROSQImBANLXM=`

解码 242 字节。`base64.b64encode` 再编码，与上面这串相同。

### 三个长度与和

| 头 | 编码 | 解码字节数 |
|---|---|---:|
| X-Gorgon | hex | 26 |
| X-Ladon | 标准 base64 | 36 |
| X-Argus | 标准 base64 | 242 |
| 三者之和 | | 304 |

304 不等于 284。本轮在这里停止。没有再加别的头。没有把 288 当成成功。

## 未改动（本轮）

没有改代码。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只追加这一节。
